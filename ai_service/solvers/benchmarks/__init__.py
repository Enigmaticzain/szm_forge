"""Plan 04 WP4/WP5/WP10 reproducible engineering benchmark suite.

Each BenchmarkCase stores:
  - exact SI inputs & solver_id
  - reference values with explicit provenance (closed form / published table /
    independent high-precision Decimal(50) or DOP853+Richardson reference)
  - canonical units & error metric formula
  - fixture version & solver version
  - applicability range & assumptions
  - justified per-quantity ToleranceSpec (abs_tol, rel_tol, rationale)
  - optional mesh/time-step RefinementStudy (expected order range, monotonicity)

A benchmark NEVER reports passed=True if any tolerance, conservation, freshness,
or convergence-order gate fails. `evaluate_outcome()` also accepts injected
`observed_override` values so negative-control tests prove failures are visible.
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from ..contracts import (
    SOLVER_CONTRACT_VERSION,
    SolverResult,
    ToleranceCheck,
    ToleranceSpec,  # noqa: F401 (re-exported for fixture modules)
    ValidationTier,
)
from ..errors import SolverError
from ..registry import SolverRegistry

BENCHMARK_SUITE_VERSION = "1.0.0"


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256_json(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ReferenceValue:
    key: str
    value: float
    unit: str
    source: str
    citation: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "unit": self.unit,
            "source": self.source,
            "citation": self.citation,
        }


@dataclass(frozen=True)
class RefinementStudy:
    control_field: str
    levels: Tuple[float, ...]  # ordered coarse -> fine in control_field value
    error_keys: Tuple[str, ...]  # keys into evaluator-returned error mapping gated for order
    expected_order: Tuple[float, float]
    h_unit: str
    asymptotic_start: Mapping[str, int] = field(default_factory=dict)
    require_monotonic: bool = True
    order_rationale: str = ""

    def __post_init__(self) -> None:
        if len(self.levels) < 3:
            raise ValueError("RefinementStudy needs >= 3 levels for observed convergence order")
        if not self.error_keys:
            raise ValueError("RefinementStudy requires >= 1 error key")
        lo, hi = self.expected_order
        if lo > hi:
            raise ValueError("expected_order must be (min, max)")

    def element_sizes(self) -> List[float]:
        if self.control_field in ("element_count", "__duration_over_steps__"):
            return [1.0 / float(n) for n in self.levels]
        return [float(v) for v in self.levels]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "control_field": self.control_field,
            "levels": list(self.levels),
            "error_keys": list(self.error_keys),
            "expected_order": list(self.expected_order),
            "h_unit": self.h_unit,
            "asymptotic_start": dict(self.asymptotic_start),
            "require_monotonic": self.require_monotonic,
            "order_rationale": self.order_rationale,
        }


@dataclass(frozen=True)
class BenchmarkCase:
    benchmark_id: str
    version: str
    tier: ValidationTier
    solver_id: str
    title: str
    domain: str
    exact_inputs: Mapping[str, Any]
    references: Tuple[ReferenceValue, ...]
    tolerances: Mapping[str, ToleranceSpec]
    error_metric: str
    applicability: str
    evaluator_key: str = "direct"
    assumptions: Tuple[str, ...] = ()
    refinement: Optional[RefinementStudy] = None

    def manifest_dict(self) -> Dict[str, Any]:
        return {
            "benchmark_id": self.benchmark_id,
            "version": self.version,
            "tier": int(self.tier),
            "tier_name": self.tier.name,
            "solver_id": self.solver_id,
            "title": self.title,
            "domain": self.domain,
            "exact_inputs": dict(self.exact_inputs),
            "references": [r.to_dict() for r in self.references],
            "tolerances": {k: v.to_dict() for k, v in self.tolerances.items()},
            "error_metric": self.error_metric,
            "applicability": self.applicability,
            "assumptions": list(self.assumptions),
            "evaluator_key": self.evaluator_key,
            "refinement": self.refinement.to_dict() if self.refinement else None,
        }

    def manifest_sha256(self) -> str:
        return sha256_json(self.manifest_dict())


@dataclass
class BenchmarkOutcome:
    benchmark_id: str
    fixture_version: str
    suite_version: str
    solver_id: str
    solver_version: str
    tier: int
    passed: bool
    checks: List[Dict[str, Any]] = field(default_factory=list)
    conservation: List[Dict[str, Any]] = field(default_factory=list)
    refinement_result: Optional[Dict[str, Any]] = None
    provenance: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    failures: List[str] = field(default_factory=list)
    wall_time_s: float = 0.0
    negative_control: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "benchmark_id": self.benchmark_id,
            "fixture_version": self.fixture_version,
            "suite_version": self.suite_version,
            "contract_version": SOLVER_CONTRACT_VERSION,
            "solver_id": self.solver_id,
            "solver_version": self.solver_version,
            "tier": self.tier,
            "passed": self.passed,
            "checks": self.checks,
            "conservation": self.conservation,
            "refinement_result": self.refinement_result,
            "provenance": self.provenance,
            "warnings": self.warnings,
            "failures": self.failures,
            "wall_time_s": self.wall_time_s,
            "negative_control": self.negative_control,
        }


# Evaluator: (case, solver_result, reference_map) -> (observed_map, error_map)
Evaluator = Callable[[BenchmarkCase, SolverResult, Mapping[str, float]], Tuple[Dict[str, float], Dict[str, float]]]
_EVALUATORS: Dict[str, Evaluator] = {}


def register_evaluator(key: str) -> Callable[[Evaluator], Evaluator]:
    def deco(fn: Evaluator) -> Evaluator:
        _EVALUATORS[key] = fn
        return fn

    return deco


@register_evaluator("direct")
def _eval_direct(
    case: BenchmarkCase, result: SolverResult, refs: Mapping[str, float]
) -> Tuple[Dict[str, float], Dict[str, float]]:
    observed = {r.key: float(result.outputs[r.key]) for r in case.references}
    errors = {k: observed[k] - refs[k] for k in observed}
    return observed, errors


@register_evaluator("field_max_abs")
def _eval_field_max_abs(
    case: BenchmarkCase, result: SolverResult, refs: Mapping[str, float]
) -> Tuple[Dict[str, float], Dict[str, float]]:
    field_name = str(case.exact_inputs.get("__benchmark_field__", "temperature_profile"))
    values = result.fields[field_name].values
    err = max(abs(v - refs[f"x_{i}"]) for i, v in enumerate(values))
    return {"max_field_error": err}, {"max_field_error": err}


def _check_single_error_series(
    key: str, hs: Sequence[float], errors: Sequence[float], study: RefinementStudy
) -> Tuple[Dict[str, Any], List[str]]:
    fails: List[str] = []
    if len(errors) != len(hs):
        return {"error_key": key, "passed": False}, [f"{key}: error count {len(errors)} != level count {len(hs)}"]
    if any((not math.isfinite(e)) or e < 0 for e in errors):
        return {"error_key": key, "passed": False, "errors": list(errors)}, [f"{key}: non-finite/negative error {errors}"]

    if study.require_monotonic:
        for i, (e_c, e_f) in enumerate(zip(errors[:-1], errors[1:])):
            if e_f > e_c:
                fails.append(
                    f"{key}: non-monotonic error level {i}->{i+1} ({e_c:.4e} -> {e_f:.4e})"
                )
    orders: List[Optional[float]] = []
    for e_c, e_f, h_c, h_f in zip(errors[:-1], errors[1:], hs[:-1], hs[1:]):
        if e_c > 0.0 and e_f > 0.0:
            orders.append(math.log(e_c / e_f) / math.log(h_c / h_f))
        else:
            orders.append(None)
            fails.append(f"{key}: zero error prevents log-ratio order estimation ({list(errors)})")

    start = int(study.asymptotic_start.get(key, 0))
    if start >= len(orders):
        fails.append(f"{key}: asymptotic_start {start} >= available pairs {len(orders)}")
    asym_orders = [o for o in orders[start:] if o is not None]
    lo, hi = study.expected_order
    for idx, p in enumerate(asym_orders, start=start):
        if not (lo <= p <= hi):
            fails.append(
                f"{key}: observed order p={p:.4f} at pair {idx}->{idx+1} outside expected [{lo}, {hi}]"
            )
    mean_p = sum(asym_orders) / len(asym_orders) if asym_orders else float("nan")
    return {
        "error_key": key,
        "errors": list(errors),
        "pairwise_orders": orders,
        "asymptotic_start": start,
        "mean_asymptotic_order": mean_p,
        "passed": not fails,
    }, fails


def _check_refinement(
    study: RefinementStudy, error_series: Mapping[str, Sequence[float]]
) -> Tuple[Dict[str, Any], List[str]]:
    hs = study.element_sizes()
    fails: List[str] = []
    for a, b in zip(hs[:-1], hs[1:]):
        if not a > b > 0:
            fails.append("Refinement levels must strictly decrease element size h from coarse to fine")
            break
    series_results = {}
    for key in study.error_keys:
        if key not in error_series:
            fails.append(f"Refinement error key {key!r} not produced by evaluator")
            continue
        res, kfails = _check_single_error_series(key, hs, error_series[key], study)
        series_results[key] = res
        fails.extend(kfails)
    lo, hi = study.expected_order
    payload = {
        "control_field": study.control_field,
        "levels": list(study.levels),
        "h": hs,
        "h_unit": study.h_unit,
        "series": series_results,
        "expected_order": [lo, hi],
        "order_rationale": study.order_rationale,
        "passed": not fails,
    }
    return payload, fails


def evaluate_outcome(
    case: BenchmarkCase,
    *,
    observed: Mapping[str, float],
    errors: Mapping[str, float],
    conservation: Sequence[Mapping[str, Any]] = (),
    refinement_errors: Optional[Mapping[str, Sequence[float]]] = None,
    solver_version: str = "1.0.0",
    provenance: Sequence[Mapping[str, Any]] = (),
    warnings: Sequence[str] = (),
    negative_control: bool = False,
) -> BenchmarkOutcome:
    """Pure gate evaluator — shared by live runs and negative-control verification."""
    refs = {r.key: r.value for r in case.references}
    ref_units = {r.key: r.unit for r in case.references}
    checks: List[Dict[str, Any]] = []
    failures: List[str] = []

    if set(observed.keys()) != set(case.tolerances.keys()):
        failures.append(
            f"Observed keys {sorted(observed)} do not match tolerance keys {sorted(case.tolerances)}"
        )
    for key, spec in case.tolerances.items():
        if key not in refs:
            failures.append(f"Tolerance key {key!r} has no ReferenceValue")
            continue
        obs = float(observed.get(key, float("nan")))
        try:
            chk = spec.check(obs, refs[key])
        except Exception:
            chk = ToleranceCheck(False, float("inf"), None, max(spec.abs_tol, spec.rel_tol * abs(refs[key])))
        entry = {
            "quantity": key,
            "unit": ref_units[key],
            "observed": obs,
            "reference": refs[key],
            "signed_error": float(errors.get(key, obs - refs[key])),
            **chk.to_dict(),
        }
        checks.append(entry)
        if not chk.passed:
            failures.append(
                f"{key}: |{obs:.10g} - {refs[key]:.10g}| = {chk.abs_error:.4e} {ref_units[key]} "
                f"> max(abs_tol={spec.abs_tol:.4e}, rel_tol={spec.rel_tol:.4e}*|ref|)"
            )

    cons_list = [dict(c) for c in conservation]
    for c in cons_list:
        if not c.get("passed", False):
            failures.append(f"Conservation gate failed: {c.get('name')} ({c.get('value')} > {c.get('tolerance')})")

    ref_payload: Optional[Dict[str, Any]] = None
    if case.refinement is not None:
        if refinement_errors is None:
            failures.append("Refinement study required but no refinement errors supplied")
        else:
            ref_payload, rfails = _check_refinement(case.refinement, refinement_errors)
            failures.extend(rfails)

    return BenchmarkOutcome(
        benchmark_id=case.benchmark_id,
        fixture_version=case.version,
        suite_version=BENCHMARK_SUITE_VERSION,
        solver_id=case.solver_id,
        solver_version=solver_version,
        tier=int(case.tier),
        passed=not failures,
        checks=checks,
        conservation=cons_list,
        refinement_result=ref_payload,
        provenance=[dict(p) for p in provenance],
        warnings=list(warnings),
        failures=failures,
        negative_control=negative_control,
    )


def run_benchmark(
    case: BenchmarkCase,
    reg: SolverRegistry,
    *,
    source_revision: str = "benchmark-suite",
    perturb_observed: Optional[Mapping[str, float]] = None,
) -> BenchmarkOutcome:
    t_start = time.perf_counter()
    try:
        evaluator = _EVALUATORS[case.evaluator_key]
    except KeyError:
        return BenchmarkOutcome(
            benchmark_id=case.benchmark_id,
            fixture_version=case.version,
            suite_version=BENCHMARK_SUITE_VERSION,
            solver_id=case.solver_id,
            solver_version="unknown",
            tier=int(case.tier),
            passed=False,
            failures=[f"Unknown evaluator_key {case.evaluator_key!r}"],
        )

    refs = {r.key: r.value for r in case.references}
    all_conservation: List[Dict[str, Any]] = []
    all_provenance: List[Dict[str, Any]] = []
    all_warnings: List[str] = []
    failures: List[str] = []
    solver_version = reg.get_descriptor(case.solver_id).version

    def solve(inputs: Mapping[str, Any]) -> SolverResult:
        return reg.solve_sync(case.solver_id, inputs, source_revision=source_revision, job_id=case.benchmark_id)

    try:
        if case.refinement is None:
            res = solve(case.exact_inputs)
            observed, errors = evaluator(case, res, refs)
            all_conservation.extend(c.to_dict() for c in res.quality.conservation)
            all_provenance.append(res.provenance.to_dict())
            all_warnings.extend(res.quality.warnings)
            ref_errors = None
        else:
            study = case.refinement
            observed = {}
            errors = {}
            ref_err_lists: Dict[str, List[float]] = {}
            for level in study.levels:
                inp = {k: v for k, v in case.exact_inputs.items() if not k.startswith("__")}
                if study.control_field == "element_count":
                    inp[study.control_field] = int(level)
                elif study.control_field == "__duration_over_steps__":
                    period = float(case.exact_inputs["__target_period__"])
                    inp["duration"] = period
                    inp["time_step"] = period / float(level)
                else:
                    inp[study.control_field] = float(level)
                res = solve(inp)
                obs_i, _ = evaluator(case, res, refs)
                all_conservation.extend(c.to_dict() for c in res.quality.conservation)
                all_provenance.append(res.provenance.to_dict())
                all_warnings.extend(res.quality.warnings)
                for k, v in obs_i.items():
                    ref_err_lists.setdefault(k, []).append(v)
                observed = obs_i  # finest level is compared against scalar tolerances
                errors = {k: observed[k] - refs[k] for k in observed if k in refs}
            ref_errors = ref_err_lists
    except SolverError as exc:
        return BenchmarkOutcome(
            benchmark_id=case.benchmark_id,
            fixture_version=case.version,
            suite_version=BENCHMARK_SUITE_VERSION,
            solver_id=case.solver_id,
            solver_version=solver_version,
            tier=int(case.tier),
            passed=False,
            conservation=all_conservation,
            provenance=all_provenance,
            warnings=all_warnings,
            failures=[f"SolverError {exc.code.value}: {exc.message}"],
            wall_time_s=time.perf_counter() - t_start,
        )

    neg = perturb_observed is not None
    if perturb_observed:
        observed = {**observed, **perturb_observed}
        errors = {k: observed[k] - refs[k] for k in observed if k in refs}
    outcome = evaluate_outcome(
        case,
        observed=observed,
        errors=errors,
        conservation=all_conservation,
        refinement_errors=ref_errors,
        solver_version=solver_version,
        provenance=all_provenance,
        warnings=sorted(set(all_warnings)),
        negative_control=neg,
    )
    outcome.failures = failures + outcome.failures
    outcome.passed = not outcome.failures
    outcome.wall_time_s = time.perf_counter() - t_start
    return outcome


def get_benchmark_suite() -> List[BenchmarkCase]:
    from .fixtures import build_fixtures

    return build_fixtures()


def run_all_benchmarks(reg: SolverRegistry, *, source_revision: str = "benchmark-suite") -> List[BenchmarkOutcome]:
    return [run_benchmark(c, reg, source_revision=source_revision) for c in get_benchmark_suite()]


def summarize_outcomes(outcomes: Sequence[BenchmarkOutcome]) -> Dict[str, Any]:
    passed = sum(1 for o in outcomes if o.passed)
    by_tier: Dict[str, Dict[str, int]] = {}
    for o in outcomes:
        tname = ValidationTier(o.tier).name
        slot = by_tier.setdefault(tname, {"total": 0, "passed": 0, "failed": 0})
        slot["total"] += 1
        slot["passed" if o.passed else "failed"] += 1
    return {
        "suite_version": BENCHMARK_SUITE_VERSION,
        "contract_version": SOLVER_CONTRACT_VERSION,
        "total": len(outcomes),
        "passed": passed,
        "failed": len(outcomes) - passed,
        "all_passed": passed == len(outcomes),
        "by_tier": by_tier,
        "total_wall_time_s": sum(o.wall_time_s for o in outcomes),
        "platform": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "machine": platform.machine(),
            "system": platform.system(),
        },
        "certification_disclaimer": (
            "Verification evidence against declared mathematical/numerical references only. "
            "Passing tiers 1-4 does NOT certify structural safety, code compliance (ASME/Eurocode/AGMA), "
            "material traceability, or fitness for a particular real-world installation."
        ),
    }
