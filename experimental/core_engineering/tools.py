"""Local tool for a reviewed box edit. No generated code, remote calls or autonomous writes."""
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from math import prod
from uuid import UUID

from ai_service.solvers.contracts import sha256_snapshot

from .geometry import AXES, convert, dimensions_mm, finite
from .jobs import box
from .project import Actor, index

TOOL = {
    "name": "forge.box.resize/v1", "purpose": "preview an edit to one definition",
    "input": "definitionId, axis, finite value with length unit, expected revision, optional volume request id",
    "output": "preview receipt with digest and invalidations, then a committed receipt",
    "permission": "dimension only, separate host reviewer with dimension and approve grants",
    "cost": "optional design workflow, detached preview, revalidation and commit",
    "changes": "one authored parameter, all linked occurrences see new dimensions",
    "failure": "throw on missing target, stale evidence, stale revision, wrong unit or invalid solid",
    "audit": "project audit binds actor, operation id, digest and resulting revision",
    "rollback": "owner undo",
}
_AGENT = Actor(TOOL["name"], frozenset({"dimension"}), proposal_only=True)


def volume_doc(snapshot, target):
    definition = index(snapshot["parts"]["definitions"], "definitionId")[target]
    # Namespace the job queue by project and definition, including arbitrary Unicode IDs.
    namespace = json.dumps([snapshot["id"], target], separators=(",", ":"))
    return box(namespace, snapshot["revision"], dimensions_mm(definition))


@dataclass(frozen=True)
class DesignTarget:
    """Selected by the host before generation. Never parse a target or grants from model output."""
    project: str
    revision: int
    definition: str
    axis: str
    minimum_mm: float
    maximum_mm: float
    snapshot_digest: str

    @classmethod
    def bind(cls, state, definition, axis, *, minimum_mm, maximum_mm):
        if axis not in AXES or not 0 < finite(minimum_mm) <= finite(maximum_mm) < 2**53:
            raise ValueError("invalid axis or host dimension limits")
        dimensions_mm(index(state["parts"]["definitions"], "definitionId")[definition])
        return cls(state["id"], state["revision"], definition, axis, minimum_mm, maximum_mm,
                   sha256_snapshot(state))

    def _geometry(self, state, value_mm):
        if (state["id"] != self.project or state["revision"] != self.revision
                or sha256_snapshot(state) != self.snapshot_digest):
            raise ValueError("stale or divergent design target")
        if not self.minimum_mm <= finite(value_mm) <= self.maximum_mm:
            raise ValueError("outside host dimension limits")
        target = index(state["parts"]["definitions"], "definitionId")[self.definition]
        before = dimensions_mm(target)
        after = tuple(value_mm if a == self.axis else size for a, size in zip(AXES, before))
        if not 0 < finite(prod(after)):
            raise ValueError("invalid proposed solid")
        return target, before, after

    def propose(self, project, *, value, unit):
        """Opt-in legacy workflow. Supply a typed length, never a free-form write command."""
        if unit not in ("mm", "cm", "m", "in"):
            raise ValueError("explicit length unit required")
        state = project.snapshot()
        _, _, dims = self._geometry(state, convert(value, unit, "mm"))
        # The legacy parser assumes unspecified dimensions and defaults to steel.
        # Generate three explicit dimensions and ignore all material hints.
        prompt = " x ".join(format(Decimal(str(n)), "f") + " mm" for n in dims) + " box"
        from design_workflow import run_design_workflow
        output = run_design_workflow(prompt, include_toolpath_preview=False)
        proposal = from_design(state, self.definition, output, self.axis, binding=self)
        if proposal.value != dims[AXES.index(self.axis)]:
            raise ValueError("generated dimension differs from request")
        self._geometry(project.snapshot(), proposal.value)
        return proposal


@dataclass(frozen=True)
class Proposal:
    project: str
    expected: int
    operation: str
    target: str
    axis: str
    value: float
    unit: str
    evidence: str | None = None
    binding: DesignTarget | None = None
    generated: tuple[str, float] | None = None

    def _request(self, project, jobs):
        state = project.snapshot()
        doc = volume_doc(state, self.target)
        if self.evidence is not None:
            current = jobs.current(doc) if jobs else None
            if not current or current["request_id"] != self.evidence:
                raise ValueError("obsolete volume evidence")
        request = dict(project=self.project, expected=self.expected, id=self.operation,
                       ops=[dict(op="dimension", id=self.target, axis=self.axis,
                                 value=self.value, unit=self.unit)])
        impact = None
        if self.binding is not None or self.generated is not None:
            if self.binding is None or self.generated != (self.operation, self.value):
                raise ValueError("generated identity or dimension changed")
            b = self.binding
            if (self.project, self.expected, self.target, self.axis, self.unit) != (
                    b.project, b.revision, b.definition, b.axis, "mm"):
                raise ValueError("proposal disagrees with host target")
            definition, before, after = b._geometry(state, self.value)
            impact = dict(
                source_digest=b.snapshot_digest, shape_revision=definition["shapeRevision"],
                limits_mm=[b.minimum_mm, b.maximum_mm], axes=list(AXES),
                before_mm=list(before), after_mm=list(after),
                volume_before_mm3=prod(before), volume_after_mm3=prod(after),
                retained_material=definition["material"],
                linked_instances=[r["instanceId"] for r in state["parts"]["occurrences"]
                                  if r["definitionId"] == self.target],
                limitation="Ideal box dimensions only. Review mates and loads separately.",
            )
        return request, impact

    def preview(self, project, jobs=None):
        request, impact = self._request(project, jobs)
        receipt = project.preview(_AGENT, request)
        reviewed = dict(tool=TOOL["name"], request=request, evidence=self.evidence, receipt=receipt)
        if impact is not None:
            reviewed["impact"] = impact
        return reviewed


def approve(project, proposal, preview, *, reviewer, jobs=None, cancelled=None):
    """Trusted host retains the typed proposal and confirms exactly the reviewed impact."""
    if not {"dimension", "approve"} <= reviewer.grants or reviewer.proposal_only:
        raise PermissionError("host approval and dimension grant required")
    if type(proposal) is not Proposal:
        raise ValueError("typed resize proposal required")
    current = proposal.preview(project, jobs)

    def reviewed(data):
        # Preview time varies. An idempotent retry can already carry the reviewer.
        receipt = {k: v for k, v in data["receipt"].items() if k not in ("time", "approvedBy")}
        return sha256_snapshot(dict(data, receipt=receipt))

    if reviewed(preview) != reviewed(current):
        raise ValueError("proposal changed")
    return project.confirm(_AGENT, current["request"], reviewer=reviewer, receipt=current["receipt"],
                           cancelled=cancelled)


def from_design(state, target, result, axis, *, binding=None):
    """Map a validated workflow box to one same-project, single-axis proposal."""
    try:
        design, analysis = result["design"], result["analysis"]
        spec, geometry = design["spec"], design["geometry"]
        identity = str(UUID(result["design_id"]))
        if (result["status"] != "review_required" or design["status"] != "success"
                or design["validation_findings"] != [] or analysis["status"] != "preliminary"
                or spec["shape"] != "box" or geometry["type"] != "box" or axis not in AXES
                or any(flag is not False for flag in spec["features"].values())
                or any(row.get(k, "mm") != "mm" for row in (spec, design, geometry, analysis)
                       for k in ("unit", "units"))):
            raise ValueError("unsupported AI design")
        sizes = tuple(finite(spec[a]) for a in AXES)
        # The direct legacy adapter must also refuse implicit dimensions.
        # Its only input grammar is three explicit values in millimetres.
        token = r"([0-9]+(?:\.[0-9]+)?)\s*"
        prompt = re.fullmatch((token + r"(?:mm\s*)?[x×]\s*") * 2
                              + token + r"mm\s+box", design["prompt"], re.I)
        if (not prompt or spec["prompt"] != design["prompt"]
                or tuple(map(float, prompt.groups())) != sizes):
            raise ValueError("explicit millimetre dimensions required")
        nominal = finite(prod(sizes))
        if min(round(n, 4) for n in sizes) <= 0 or round(nominal, 4) <= 0:
            raise ValueError("invalid AI dimensions")
        # The existing workflow rounds its analysis to four decimal places.
        # Compare at that precision and check the full unrounded render geometry.
        if (tuple(finite(geometry[a]) for a in ("width", "depth", "height")) != sizes
                or tuple(finite(analysis["bounding_box_mm"][a]) for a in "xyz")
                != tuple(round(n, 4) for n in sizes)
                or finite(analysis["nominal_volume_mm3"]) != round(nominal, 4)):
            raise ValueError("design measurement mismatch")
    except (AttributeError, TypeError, KeyError, OverflowError) as exc:
        raise ValueError("malformed AI box") from exc
    size = sizes[AXES.index(axis)]
    if binding is None:
        binding = DesignTarget.bind(state, target, axis, minimum_mm=size, maximum_mm=size)
    if binding.definition != target or binding.axis != axis or binding._geometry(state, size)[2] != sizes:
        raise ValueError("design changes unselected dimensions")
    return Proposal(state["id"], state["revision"], identity, target, axis, size, "mm",
                    binding=binding, generated=(identity, size))
