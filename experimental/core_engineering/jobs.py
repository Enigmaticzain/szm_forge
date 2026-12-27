"""Single-coordinator publication adapter for the existing Plan 04 queue and CAD registry.

The project owner supplies a *fresh* document at delivery and on every read.
Only current() grants use. History and the worker's SUCCEEDED flag are evidence.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from math import isfinite, prod
from pathlib import Path
from sys import float_info
from tempfile import TemporaryDirectory
from threading import RLock
from uuid import uuid4

from ai_service.solvers import (
    CapabilityStatus, FailureCode, FieldSpec, JobManager, QualityMetrics,
    SOLVER_CONTRACT_VERSION, SolverDescriptor, SolverDomain, SolverError,
    create_default_registry,
)
from ai_service.solvers.contracts import canonical_json, sha256_snapshot
from ai_service.solvers.jobs import atomic_write_json, read_json_object, utc_now
from cad_service.result_validity import (
    ResultRequestRegistry, StaleResultError, capture_result_request, document_fingerprints, result_is_current,
)

VOLUME = "core.box.volume"
BEAM = "beam.cantilever.fe_static"
_AXES = ("length", "width", "height")


def box(project_id: str, revision: int, dimensions_mm) -> dict:
    """One CAD document per project in the reference workflow."""
    return {
        "schema_version": 3, "id": project_id, "revision": revision,
        "unit": "mm", "coordinate_frame": "definition-local",
        "spec": {"kind": "box", **dict(zip(_AXES, dimensions_mm, strict=True))},
    }


@dataclass(frozen=True)
class Cantilever:
    """Explicit load case for the existing local-frame clamped beam idealization."""
    tip_force_n: float
    distributed_load_n_m: float
    elements: int
    mesh_revision: str


def _volume(inputs, context):
    context.update(0.5, "box product")
    return {"volume": prod(inputs[axis] for axis in _AXES)}, QualityMetrics(True), {}


def _registry():
    registry = create_default_registry()
    registry.register(SolverDescriptor(
        solver_id=VOLUME, version="1.0.0", domain=SolverDomain.RIGID_BODY,
        capability="box volume", method="rectangular prism product",
        status=CapabilityStatus.EXPERIMENTAL,
        input_fields=tuple(FieldSpec(axis, "m", min_value=0, exclusive_min=True) for axis in _AXES),
        output_fields=(FieldSpec("volume", "m^3"),),
        assumptions=("Solid orthogonal cuboid with no cuts or voids",),
    ), _volume)
    return registry


def _snapshot(registry, doc, case):
    """Build a detached, typed input projection. Never pass the project to a worker."""
    fingerprints = document_fingerprints(doc)
    spec = doc["spec"]
    if (doc.get("unit") != "mm" or doc.get("coordinate_frame") != "definition-local"
            or spec.get("kind") != "box" or set(spec) != {"kind", *_AXES}):
        raise ValueError("requires a definition-local solid box in mm")
    inputs = {axis: {"value": spec[axis], "unit": "mm"} for axis in _AXES}
    kind, solver, deps, mesh = "volume", VOLUME, ("geometry",), None
    if case is not None:
        if not isinstance(case, Cantilever):
            raise SolverError(FailureCode.UNSUPPORTED_CAPABILITY, "unsupported load case")
        if not isinstance(case.mesh_revision, str) or not case.mesh_revision.strip():
            raise ValueError("mesh revision required")
        if type(case.elements) is not int:
            raise ValueError("explicit mesh element count required")
        material = doc.get("material_properties")
        if not isinstance(material, dict) or not material.get("source") or not doc.get("material_id"):
            raise ValueError("explicit material and source required")
        inputs.update(
            youngs_modulus={"value": material.get("youngs_modulus_pa"), "unit": "Pa"},
            poisson_ratio=material.get("poisson_ratio"),
            tip_force={"value": case.tip_force_n, "unit": "N"},
            distributed_load={"value": case.distributed_load_n_m, "unit": "N/m"},
            element_count=case.elements,
        )
        kind, solver, deps = BEAM, BEAM, ("geometry", "material")
        mesh = {"generator": "uniform-hermite-1d", "length_mm": spec["length"],
                "elements": case.elements, "revision": case.mesh_revision}
    desc, normalized, _ = registry.validate_and_estimate(solver, inputs)
    numerical = {
        "kind": kind, "solver_id": solver, "solver_version": desc.version,
        "contract": SOLVER_CONTRACT_VERSION, "settings_si": normalized,
        "mesh_id": sha256_snapshot(mesh) if mesh else None,
        "boundary_conditions": list(desc.boundary_conditions),
        "dependencies": {key: fingerprints[key] for key in deps},
    }
    return {
        **numerical, "mesh": mesh, "project_id": doc["id"], "input_revision": doc["revision"],
        "geometry_revision": fingerprints["geometry"], "material_revision": fingerprints["material"],
        "cache_key": sha256_snapshot([doc["id"], numerical]),
        "snapshot_id": sha256_snapshot([doc["id"], doc["revision"], numerical]),
    }


def _extract(desc, job, raw):
    """Recheck the stored worker envelope before projecting scalar results."""
    provenance, quality = raw["provenance"], raw["quality"]
    inputs, values = job["settings_si"], raw["outputs"]
    if (raw["ok"] is not True or raw["job_id"] != job["job_id"]
            or raw["solver_id"] != desc.solver_id or raw["validity"] != "current"
            or provenance["solver_id"] != desc.solver_id
            or provenance["solver_version"] != job["solver_version"]
            or provenance["contract_version"] != job["contract"]
            or provenance["source_revision"] != job["snapshot_id"]
            or provenance["input_sha256"] != sha256_snapshot(inputs)
            or sha256_snapshot(raw["input_snapshot"]) != provenance["input_sha256"]
            or desc.validate_outputs(values) != raw["units"]):
        raise ValueError("invalid result envelope")
    if quality["converged"] is not True or any(c["passed"] is not True for c in quality["conservation"]):
        raise SolverError(FailureCode.NOT_CONVERGED, "worker failed quality checks")
    if desc.solver_id == VOLUME:
        converted = values["volume"] * 1e9
        if (not isfinite(converted) or converted <= 0
                or values["volume"] != prod(inputs[k] for k in _AXES)):
            raise ValueError("invalid volume")
        return {"volume_mm3": converted, "units": "mm^3"}
    count = inputs["element_count"]
    checks = {check["name"]: check for check in quality["conservation"]}
    expected_checks = {"discrete_force_equilibrium", "discrete_moment_equilibrium", "nodal_tip_deflection_vs_eb"}
    if (quality["element_count"] != count or set(checks) != expected_checks
            or any(abs(c["value"]) > c["tolerance"] for c in checks.values())):
        raise ValueError("incomplete mesh evidence")
    # Check the published scalar independently of the persisted convergence flag.
    length = inputs["length"]
    rigidity = inputs["youngs_modulus"] * inputs["width"] * inputs["height"] ** 3 / 12
    expected = (inputs["tip_force"] * length**3 / 3 + inputs["distributed_load"] * length**4 / 8) / rigidity
    # Match the conditioning-aware acceptance limit of solve_cantilever_fe_static.
    tip = values["tip_deflection"]
    bound = max(1e-10 * abs(expected), 1e-15 * length,
                8 * float_info.epsilon * count**4 * max(abs(tip), abs(expected)))
    if abs(tip - expected) > bound:
        raise ValueError("failed bending check")
    return {"tip_deflection": values["tip_deflection"], "units": "m"}


class Jobs:
    """One local owner per dedicated worker directory. Cache is session-local."""

    def __init__(self, root: Path | None = None):
        self._temporary = TemporaryDirectory() if root is None else None
        self._registry = _registry()
        self._workers = JobManager(self._registry, self._temporary.name if self._temporary else root)
        self._requests = ResultRequestRegistry()
        self._lock = RLock()
        self._tokens = {}
        self._history = {}
        self._published = {}
        for status in self._workers.list_jobs():
            jid = status["job_id"]
            path = self._delivery(jid)
            if path.exists():
                item = read_json_object(path)
            else:
                # Crash after durable queue submission, before the delivery journal.
                item = read_json_object(path.with_name("request.json"))["metadata"]
            if type(item.get("version")) is not int or item["version"] != 1 or item["job_id"] != jid:
                raise ValueError("unsupported delivery record")
            self._history[jid] = item
            if item["state"] == "running":
                self._finish(jid, "interrupted", "session_closed")
            elif item["state"] == "completed":
                self._finish(jid, "archived", "session_closed")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._workers.shutdown()
        if self._temporary:
            self._temporary.cleanup()

    def _delivery(self, jid):
        return self._workers.jobs_dir / jid / "delivery.json"

    def capabilities(self):
        return [self._registry.get_descriptor(name).to_dict() for name in (VOLUME, BEAM)]

    def history(self):
        with self._lock:
            return deepcopy(list(self._history.values()))

    def progress(self, jid):
        with self._lock:
            return {"delivery": self._history[jid]["state"], "worker": self._workers.get_status(jid)}

    def start(self, doc: dict, case: Cantilever | None = None, *, reuse=False) -> str:
        doc = deepcopy(doc)
        with self._lock:
            snap = _snapshot(self._registry, doc, case)
            if reuse and (hit := self.current(doc, case)):
                return hit["request_id"]
            jid = uuid4().hex
            item = {
                **snap, "version": 1, "job_id": jid, "state": "running",
                "started_utc": utc_now(), "finished_utc": None, "reason": None,
                "verification": "pending", "output": None, "output_id": None,
                "log": ["created", "validating", "queued", "running"],
            }
            # Validate before supplanting a live request. Resource denial must leave it intact.
            request = capture_result_request(
                doc, snap["kind"], request_id=jid, dependencies=tuple(snap["dependencies"]),
            )
            status = self._workers.submit(
                snap["solver_id"], snap["settings_si"], job_id=jid,
                source_revision=snap["snapshot_id"], metadata=item,
            )
            item["resource_estimate"] = status["resource_estimate"]
            atomic_write_json(self._delivery(jid), item)
            self._history[jid] = item
            self._tokens[jid] = self._requests.begin(
                doc, request.kind, request_id=jid, dependencies=request.dependencies,
            )
            return jid

    def _finish(self, jid, state, reason=None, **extra):
        old = self._history[jid]
        item = {
            **old, **extra, "state": state, "reason": reason,
            "log": old["log"] + [state], "finished_utc": old["finished_utc"] or utc_now(),
            "verification": "checked" if state == "completed" else "historical",
        }
        atomic_write_json(self._delivery(jid), item)
        self._history[jid] = item
        if token := self._tokens.pop(jid, None):
            self._requests.cancel(token.document_id, token.kind, jid)
        return deepcopy(item)

    def _stop(self, jid, state, reason):
        item = self._history[jid]
        item["log"].append("cancelling")
        self._workers.cancel(jid, if_terminal="noop")
        return self._finish(jid, state, reason)

    def cancel(self, jid):
        with self._lock:
            if self._history[jid]["state"] == "running":
                return self._stop(jid, "cancelled", "cancel_requested")
            return deepcopy(self._history[jid])

    def archive(self, jid):
        with self._lock:
            item = self._history[jid]
            if item["state"] == "running":
                raise ValueError("cancel before archiving")
            return self._finish(jid, "archived", item["reason"])

    def complete(self, jid, doc: dict, case: Cantilever | None = None, *, timeout=30.0):
        """Consume at most one delivery. Pass a callable for a fresh read after waiting."""
        with self._lock:
            if self._history[jid]["state"] != "running":
                return deepcopy(self._history[jid])
        status = self._workers.wait(jid, timeout=timeout)
        with self._lock:
            item = self._history[jid]
            if item["state"] != "running":
                return deepcopy(item)
            if status["state"] in {"QUEUED", "RUNNING"}:
                return self._stop(jid, "timed_out", "wait_deadline")
            if status.get("cancel_requested"):
                return self._finish(jid, "cancelled", "worker_cancelled")
            if status["state"] != "SUCCEEDED":
                return self._finish(jid, "failed", status["error"]["code"])
            try:
                desc = self._registry.get_descriptor(item["solver_id"])
                raw = read_json_object(self._delivery(jid).with_name("result.json"))
                output = _extract(desc, item, raw)
                evidence = {
                    "output": output, "output_id": sha256_snapshot(output),
                    "quality": raw["quality"], "provenance": raw["provenance"],
                    "worker_wall_s": raw["wall_time_s"],
                }
                canonical_json(evidence)  # reject non-finite worker metadata before publishing
            except SolverError as exc:
                return self._finish(jid, "failed", exc.code.value)
            except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
                return self._finish(jid, "failed", "malformed_output")
            current = deepcopy(doc() if callable(doc) else doc)
            try:
                snap = _snapshot(self._registry, current, case)
            except (KeyError, TypeError, ValueError, SolverError):
                return self._finish(jid, "invalidated", "invalid_current_inputs", **evidence)
            token = self._tokens[jid]
            if snap["cache_key"] != item["cache_key"] and current["revision"] == item["input_revision"]:
                return self._finish(jid, "invalidated", "dependencies_changed", **evidence)
            try:
                record = self._requests.publish(current, token, output)
            except StaleResultError as exc:
                state = "superseded" if exc.reason in {"request_not_active", "request_superseded"} else "invalidated"
                return self._finish(jid, state, exc.reason, **evidence)
            result = self._finish(jid, "completed", **evidence)
            self._published[token.document_id, token.kind] = record
            return result

    def current(self, doc: dict, case: Cantilever | None = None):
        """Return a detached CAD record only after checking both validity contracts."""
        with self._lock:
            snap = _snapshot(self._registry, doc, case)
            record = self._published.get((doc["id"], snap["kind"]))
            if not record or not result_is_current(doc, record):
                return None
            item = self._history[record["request_id"]]
            if (item["state"] != "completed" or item["cache_key"] != snap["cache_key"]
                    or item["output_id"] != sha256_snapshot(record["value"])):
                return None
            return deepcopy(record)
