"""Local tool for a reviewed box edit. No generated code, remote calls or autonomous writes."""
import json
from dataclasses import dataclass
from math import isclose

from .geometry import AXES, dimensions_mm, finite
from .jobs import box
from .project import Actor, index

TOOL = {
    "name": "forge.box.resize/v1", "purpose": "preview an edit to one definition",
    "input": "definitionId, axis, finite value with length unit, expected revision, optional volume request id",
    "output": "preview receipt with digest and invalidations, then a committed receipt",
    "permission": "dimension only, separate host confirmation of identical preview",
    "cost": "one local validation and graph refresh per phase",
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
class Proposal:
    project: str
    expected: int
    operation: str
    target: str
    axis: str
    value: float
    unit: str
    evidence: str | None = None

    def _request(self, project, jobs):
        state = project.snapshot()
        doc = volume_doc(state, self.target)
        if self.evidence is not None:
            current = jobs.current(doc) if jobs else None
            if not current or current["request_id"] != self.evidence:
                raise ValueError("obsolete volume evidence")
        return dict(project=self.project, expected=self.expected, id=self.operation,
                    ops=[dict(op="dimension", id=self.target, axis=self.axis,
                              value=self.value, unit=self.unit)])

    def preview(self, project, jobs=None):
        request = self._request(project, jobs)
        receipt = project.preview(_AGENT, request)
        return dict(tool=TOOL["name"], request=request, evidence=self.evidence, receipt=receipt)


def approve(project, proposal, preview, *, reviewer, jobs=None):
    """Called by the trusted host after review, never exposed as a model tool."""
    if "approve" not in reviewer.grants or reviewer.proposal_only:
        raise PermissionError("human approval required")
    request = proposal._request(project, jobs)
    if (preview["request"] != request or preview["evidence"] != proposal.evidence
            or preview["tool"] != TOOL["name"]):
        raise ValueError("proposal changed")
    return project.confirm(_AGENT, request, reviewer=reviewer, receipt=preview["receipt"])


def from_design(state, target, result, axis):
    """Map a successful design_workflow primitive to a single proposed parameter."""
    design = result["design"]
    if (result["status"] != "review_required" or design["status"] != "success"
            or design["spec"]["shape"] != "box" or axis not in AXES
            or any(design["spec"].get("features", {}).values())):
        raise ValueError("unsupported AI design")
    size = finite(design["spec"][axis])
    if not isclose(size, result["analysis"]["bounding_box_mm"][dict(zip(AXES, "xyz"))[axis]]):
        raise ValueError("design mismatch")
    return Proposal(state["id"], state["revision"], result["design_id"], target, axis, size, "mm")
