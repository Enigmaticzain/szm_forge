"""Plan 04 high-level physics simulation facade for API adapters & CLI (WP2/WP3/WP10).

Adapters (e.g. FastAPI routes once Plan 00/Plan 01 contracts land) should depend on
`PhysicsSimulationService` rather than calling solver math directly on request threads.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

from .benchmarks import (
    BenchmarkOutcome,
    get_benchmark_suite,
    run_all_benchmarks,
    run_benchmark,
    summarize_outcomes,
)
from .cases import CaseComparison, CaseStore, SavedCase
from .contracts import CapabilityStatus, SolverResult, ToleranceSpec, ValidationTier
from .errors import FailureCode, SolverError
from .jobs import JobManager, ResourcePolicy, utc_now, validate_revision
from .registry import SolverRegistry


class PhysicsSimulationService:
    """Combines registry validation, bounded async execution, saved cases & benchmarks."""

    def __init__(
        self,
        state_dir: os.PathLike[str] | str,
        *,
        registry: Optional[SolverRegistry] = None,
        policy: Optional[ResourcePolicy] = None,
        revision_provider: Optional[Callable[[], str]] = None,
        resource_probe=None,
    ) -> None:
        from . import get_default_registry

        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.registry = registry or get_default_registry()
        self.jobs = JobManager(
            self.registry,
            self.state_dir,
            policy=policy,
            revision_provider=revision_provider,
            resource_probe=resource_probe,
        )
        self.cases = CaseStore(self.registry, self.state_dir)

    def list_capabilities(self, *, include_unavailable: bool = True) -> List[Dict[str, Any]]:
        status = None if include_unavailable else CapabilityStatus.AVAILABLE
        return [d.to_dict() for d in self.registry.list_descriptors(status=status)]

    def describe_solver(self, solver_id: str) -> Dict[str, Any]:
        return self.registry.get_descriptor(solver_id).to_dict()

    def validate(self, solver_id: str, inputs: Mapping[str, Any]) -> Dict[str, Any]:
        desc, normalized, estimate = self.registry.validate_and_estimate(solver_id, inputs)
        return {
            "ok": True,
            "solver_id": solver_id,
            "solver_version": desc.version,
            "normalized_inputs_si": normalized,
            "resource_estimate": estimate.to_dict(),
            "assumptions": list(desc.assumptions),
            "applicability_range": desc.applicability_range,
            "limitations": list(desc.limitations),
            "validation_tier": int(desc.validation_tier),
            "disclaimer": "Validation checks schema, units and ranges only; it does not run the solver or certify safety.",
        }

    def submit(
        self,
        solver_id: str,
        inputs: Mapping[str, Any],
        *,
        source_revision: str,
        job_id: Optional[str] = None,
        allow_untracked: bool = False,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        return self.jobs.submit(
            solver_id,
            inputs,
            source_revision=source_revision,
            job_id=job_id,
            allow_untracked=allow_untracked,
            metadata=metadata,
        )

    def get_job(self, job_id: str, *, current_revision: Optional[str] = None) -> Dict[str, Any]:
        return self.jobs.get_status(job_id, current_revision=current_revision)

    def cancel_job(self, job_id: str, *, reason: str = "Cancelled by user", if_terminal: str = "raise") -> Dict[str, Any]:
        return self.jobs.cancel(job_id, reason=reason, if_terminal=if_terminal)

    def get_result(self, job_id: str, *, require_revision: Optional[str] = None) -> SolverResult:
        return self.jobs.get_result(job_id, require_revision=require_revision)

    def solve_and_wait(
        self,
        solver_id: str,
        inputs: Mapping[str, Any],
        *,
        source_revision: str,
        timeout: Optional[float] = 60.0,
        require_current: bool = True,
        allow_untracked: bool = False,
    ) -> SolverResult:
        status = self.submit(solver_id, inputs, source_revision=source_revision, allow_untracked=allow_untracked)
        final = self.jobs.wait(status["job_id"], timeout=timeout)
        if final["state"] in ("QUEUED", "RUNNING"):
            self.jobs.cancel(status["job_id"], reason=f"Timed out after {timeout}s", if_terminal="noop")
            raise SolverError(FailureCode.NOT_CONVERGED, f"Job {status['job_id']} timed out after {timeout}s")
        return self.jobs.get_result(
            status["job_id"],
            require_revision=source_revision if require_current else None,
        )

    def refine_beam_root_stress(
        self, inputs: Mapping[str, Any], *, source_revision: str, max_elements: int = 512,
    ) -> List[SolverResult]:
        """Run bounded mesh doubling and preserve each job, including rejected coarse fields.

        Return the sequence only when the last curvature stress meets the EXP-0241
        budget. Individual equilibrium results remain inspectable by job ID.
        """
        from .beam import MAX_BEAM_STATIC_ELEMENTS
        from .units import require_int

        solver = "beam.cantilever.fe_static"
        snapshot = self.registry.get_descriptor(solver).validate_inputs(inputs)
        limit = require_int(max_elements, "max_elements", min_value=snapshot["element_count"],
                            max_value=MAX_BEAM_STATIC_ELEMENTS)
        history: List[SolverResult] = []
        while True:
            if self.jobs.revision_provider and self.jobs.revision_provider() != source_revision:
                raise SolverError(FailureCode.STALE_REVISION, "Source changed during mesh refinement")
            result = self.solve_and_wait(solver, snapshot, source_revision=source_revision)
            if self.jobs.revision_provider and self.jobs.revision_provider() != source_revision:
                raise SolverError(FailureCode.STALE_REVISION, "Source changed during mesh refinement")
            history.append(result)
            evidence = result.quality.field_accuracy["recovered_root_stress"]
            if evidence["accepted"]:
                return history
            next_count = evidence["next_element_count"]
            if next_count is None or snapshot["element_count"] >= limit:
                raise SolverError(FailureCode.NOT_CONVERGED, "Root stress accuracy budget unmet",
                                  details={"job_ids": [r.job_id for r in history]})
            snapshot = dict(snapshot, element_count=min(next_count, limit))

    # ── Saved cases (WP10) ──
    def save_case(
        self,
        case_id: str,
        solver_id: str,
        inputs: Mapping[str, Any],
        *,
        source_revision: str,
        name: Optional[str] = None,
        description: str = "",
        tags: Optional[List[str]] = None,
        overwrite: bool = False,
        allow_untracked: bool = False,
    ) -> SavedCase:
        return self.cases.save(
            case_id,
            solver_id,
            inputs,
            source_revision=source_revision,
            name=name,
            description=description,
            tags=tags,
            overwrite=overwrite,
            allow_untracked=allow_untracked,
        )

    def run_case(
        self,
        case_id: str,
        *,
        source_revision: Optional[str] = None,
        timeout: Optional[float] = 60.0,
        record_baseline: bool = False,
        tolerances: Optional[Mapping[str, ToleranceSpec]] = None,
    ) -> Dict[str, Any]:
        case = self.cases.load(case_id)
        revision = source_revision if source_revision is not None else case.source_revision
        validate_revision(revision, allow_untracked=(revision.lower() == "untracked"))
        result = self.solve_and_wait(
            case.solver_id,
            case.normalized_inputs,
            source_revision=revision,
            timeout=timeout,
            require_current=True,
            allow_untracked=(revision.lower() == "untracked"),
        )
        if record_baseline:
            self.cases.set_baseline(case_id, result, tolerances=tolerances)
        comparison = self.cases.compare(case_id, result, current_revision=revision)
        return {"case": self.cases.load(case_id).to_dict(), "result": result.to_dict(), "comparison": comparison.to_dict()}

    def compare_result(self, case_id: str, result: SolverResult, *, current_revision: Optional[str] = None) -> CaseComparison:
        return self.cases.compare(case_id, result, current_revision=current_revision)

    # ── Benchmarks (WP4/WP5) ──
    def run_benchmarks(
        self,
        *,
        tier: Optional[ValidationTier] = None,
        benchmark_id: Optional[str] = None,
        source_revision: str = "benchmark-suite",
    ) -> Dict[str, Any]:
        if benchmark_id is not None:
            matches = [c for c in get_benchmark_suite() if c.benchmark_id == benchmark_id]
            if not matches:
                raise SolverError(FailureCode.INVALID_INPUT, f"Unknown benchmark_id {benchmark_id!r}")
            outcomes: List[BenchmarkOutcome] = [run_benchmark(matches[0], self.registry, source_revision=source_revision)]
        elif tier is not None:
            outcomes = [
                run_benchmark(c, self.registry, source_revision=source_revision)
                for c in get_benchmark_suite()
                if c.tier == tier
            ]
        else:
            outcomes = run_all_benchmarks(self.registry, source_revision=source_revision)
        return {
            "generated_utc": utc_now(),
            "summary": summarize_outcomes(outcomes),
            "manifests": [c.manifest_dict() for c in get_benchmark_suite()],
            "outcomes": [o.to_dict() for o in outcomes],
        }

    def shutdown(self) -> None:
        self.jobs.shutdown(cancel_running=True, wait=True)

    def __enter__(self) -> "PhysicsSimulationService":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.shutdown()
