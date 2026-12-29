"""Authoritative Plan 04 solver registry with strict input/output quality gates."""
from __future__ import annotations

import math
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from .contracts import (
    CancellationToken,
    CapabilityStatus,
    FieldSummary,
    QualityMetrics,
    SolveContext,
    SolverDescriptor,
    SolverDomain,
    SolverProvenance,
    SolverResult,
    SOLVER_CONTRACT_VERSION,
    ValidationTier,
    default_runtime,
    sha256_snapshot,
    utc_now_iso,
)
from .errors import FailureCode, SolverError

# Handler returns (outputs, quality, fields). Raises SolverError on any failure.
SolverHandler = Callable[[Mapping[str, Any], SolveContext], Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]]


class SolverRegistry:
    """Registry of narrow, separately validated solver capabilities.

    - Duplicate IDs are rejected (prevents silent override of validated entries).
    - `UNAVAILABLE` entries require no handler and always raise their declared
      failure code (`UNSUPPORTED_CAPABILITY` or `SOLVER_UNAVAILABLE`).
    - `AVAILABLE`/`EXPERIMENTAL` entries pass through input schema/unit validation,
      output schema/finiteness checks, and a convergence/conservation quality gate
      before any `SolverResult` is constructed.
    """

    def __init__(self) -> None:
        self._entries: Dict[str, Tuple[SolverDescriptor, Optional[SolverHandler]]] = {}

    def register(self, descriptor: SolverDescriptor, handler: Optional[SolverHandler] = None) -> SolverDescriptor:
        if descriptor.solver_id in self._entries:
            raise ValueError(f"Solver {descriptor.solver_id!r} is already registered; bump version explicitly")
        if descriptor.status == CapabilityStatus.UNAVAILABLE:
            if handler is not None:
                raise ValueError(f"Unavailable solver {descriptor.solver_id} cannot register an executable handler")
        elif handler is None:
            raise ValueError(f"Available solver {descriptor.solver_id} requires a handler")
        self._entries[descriptor.solver_id] = (descriptor, handler)
        return descriptor

    def __contains__(self, solver_id: str) -> bool:
        return solver_id in self._entries

    def __len__(self) -> int:
        return len(self._entries)

    def get_descriptor(self, solver_id: str) -> SolverDescriptor:
        if solver_id not in self._entries:
            raise SolverError(
                FailureCode.UNSUPPORTED_CAPABILITY,
                f"Unknown solver {solver_id!r}",
                details={"known_solvers": sorted(self._entries)},
            )
        return self._entries[solver_id][0]

    def list_descriptors(
        self,
        *,
        domain: Optional[SolverDomain] = None,
        status: Optional[CapabilityStatus] = None,
    ) -> List[SolverDescriptor]:
        out = []
        for desc, _ in sorted(self._entries.values(), key=lambda item: item[0].solver_id):
            if domain is not None and desc.domain != domain:
                continue
            if status is not None and desc.status != status:
                continue
            out.append(desc)
        return out

    def validate_and_estimate(self, solver_id: str, raw_inputs: Mapping[str, Any]):
        desc = self.get_descriptor(solver_id)
        if desc.status == CapabilityStatus.UNAVAILABLE:
            raise SolverError(
                desc.unavailable_code,
                f"{solver_id}: {desc.unavailable_reason}",
                details={"solver_id": solver_id, "domain": desc.domain.value},
            )
        normalized = desc.validate_inputs(raw_inputs)
        estimate = desc.estimate_resources(normalized)
        return desc, normalized, estimate

    def solve_sync(
        self,
        solver_id: str,
        raw_inputs: Mapping[str, Any],
        *,
        source_revision: str = "untracked",
        job_id: Optional[str] = None,
        cancel_token: Optional[CancellationToken] = None,
        progress: Optional[Callable[[float, str], None]] = None,
        _prevalidated: Optional[Mapping[str, Any]] = None,
    ) -> SolverResult:
        if not isinstance(source_revision, str) or not source_revision:
            raise SolverError(FailureCode.INVALID_INPUT, "source_revision must be a non-empty string", field="source_revision")
        if _prevalidated is not None:
            desc = self.get_descriptor(solver_id)
            if desc.status == CapabilityStatus.UNAVAILABLE:
                raise SolverError(desc.unavailable_code, desc.unavailable_reason or "Solver unavailable")
            normalized = dict(_prevalidated)
        else:
            desc, normalized, _ = self.validate_and_estimate(solver_id, raw_inputs)
        handler = self._entries[solver_id][1]
        if handler is None:  # defensive; register() enforces this
            raise SolverError(FailureCode.SOLVER_UNAVAILABLE, f"No handler bound for {solver_id}")

        ctx = SolveContext(cancel_token, progress)
        ctx.update(0.0, "validated_inputs")
        started = time.perf_counter()
        try:
            outputs, quality, fields = handler(normalized, ctx)
        except SolverError:
            raise
        except Exception as exc:  # never leak a success-shaped partial on internal bugs
            raise SolverError(
                FailureCode.SOLVER_INTERNAL_ERROR,
                f"{solver_id} raised an unexpected {type(exc).__name__}: {exc}",
            ) from exc
        wall = time.perf_counter() - started
        ctx.update(1.0, "postprocess")

        units = desc.validate_outputs(outputs)
        if not isinstance(quality, QualityMetrics):
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, "Handler must return QualityMetrics")
        if not quality.converged:
            raise SolverError(
                FailureCode.NOT_CONVERGED,
                f"{solver_id} did not converge (residual={quality.residual_norm})",
                details={"iterations": quality.iterations, "residual_norm": quality.residual_norm},
            )
        failed_conservation = [c.name for c in quality.conservation if not c.passed]
        if failed_conservation:
            raise SolverError(
                FailureCode.OUTPUT_VALIDATION_FAILED,
                f"{solver_id} violated conservation checks: {failed_conservation}",
                details={"failed_checks": failed_conservation},
            )
        for fname, fsum in (fields or {}).items():
            if not isinstance(fsum, FieldSummary):
                raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"Field {fname} must be FieldSummary")
            if fname not in units and fname not in {f.name for f in desc.input_fields}:
                # Field names may mirror an output (checked against output spec) or be an auxiliary profile;
                # unit compatibility is enforced when names match an output.
                pass
            elif fname in units and units[fname] != fsum.unit:
                raise SolverError(
                    FailureCode.OUTPUT_VALIDATION_FAILED,
                    f"Field {fname} unit {fsum.unit} does not match declared output unit {units[fname]}",
                )

        warnings = list(quality.warnings)
        if desc.status == CapabilityStatus.EXPERIMENTAL:
            warnings.insert(0, "EXPERIMENTAL solver: not qualified for production engineering decisions.")
        quality.warnings = warnings

        snapshot = {k: normalized[k] for k in sorted(normalized)}
        provenance = SolverProvenance(
            solver_id=desc.solver_id,
            solver_version=desc.version,
            contract_version=SOLVER_CONTRACT_VERSION,
            method=desc.method,
            runtime=default_runtime(),
            created_utc=utc_now_iso(),
            input_sha256=sha256_snapshot(snapshot),
            source_revision=source_revision,
        )
        return SolverResult(
            solver_id=desc.solver_id,
            job_id=job_id,
            outputs=dict(outputs),
            units=units,
            provenance=provenance,
            input_snapshot=snapshot,
            assumptions=list(desc.assumptions),
            quality=quality,
            validation_tier=int(desc.validation_tier),
            benchmark_ids=list(desc.benchmark_ids),
            fields=dict(fields or {}),
            limitations=list(desc.limitations),
            wall_time_s=wall,
        )


# --- Optional external real-binary engines (12.003) ---------------------------
# Distribution binaries (Gmsh / CalculiX / ngspice) are an optional local/CI
# profile: the base editor and every built-in solver must keep working when
# they are absent. Availability is therefore a probe that reports, never
# raises, and is exposed to the job/capability surface by the bridge.

EXTERNAL_ENGINES: Tuple[str, ...] = ("gmsh", "ccx", "ngspice")

_VERSION_PROBES: Dict[str, Tuple[str, ...]] = {
    "gmsh": ("-version",),
    "ccx": ("-v",),
    "ngspice": ("--version",),
}


def external_engine_capabilities(which=None, runner=None) -> Dict[str, Dict[str, Any]]:
    """Probe optional external solver executables without ever raising.

    Returns ``{engine: {available, executable, version}}`` for gmsh, ccx and
    ngspice. A missing or unresponsive binary is reported as unavailable
    (``version=None``); callers must treat that as an optional-profile gap,
    not as a failure of the base editor. ``ccx -v`` exits nonzero on some
    versions while still printing its version, so output is accepted
    regardless of exit code.
    """
    import shutil
    import subprocess

    which = which or shutil.which
    runner = runner or subprocess.run
    out: Dict[str, Dict[str, Any]] = {}
    for name in EXTERNAL_ENGINES:
        exe = which(name)
        if not exe:
            out[name] = {"available": False, "executable": None, "version": None}
            continue
        version: Optional[str] = None
        try:
            proc = runner(
                [exe, *_VERSION_PROBES[name]],
                capture_output=True, text=True, timeout=10, check=False,
            )
            text = "\n".join(
                line.strip()
                for line in ((proc.stdout or "") + "\n" + (proc.stderr or "")).splitlines()
                if line.strip()
            )
            version = text.splitlines()[0] if text else None
        except Exception:  # probe failure == unavailable, never an exception
            version = None
        out[name] = {"available": True, "executable": exe, "version": version}
    return out
