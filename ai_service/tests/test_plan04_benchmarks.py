"""Plan 04 WP4/WP5/WP10 benchmark suite + negative-control (fail-visibly) tests."""
from __future__ import annotations

import json

import pytest

from solvers import FailureCode, SolverError, create_default_registry
from solvers.benchmarks import (
    evaluate_outcome,
    get_benchmark_suite,
    run_all_benchmarks,
    run_benchmark,
    sha256_json,
    summarize_outcomes,
)
from solvers.contracts import ValidationTier


@pytest.fixture(scope="module")
def suite():
    return get_benchmark_suite()


def test_fixture_metadata_completeness(suite):
    assert len(suite) >= 18
    domains = {c.domain for c in suite}
    assert {"mechanism", "linear_statics", "modal", "rigid_body", "electrical", "thermal", "fluids"} <= domains
    tiers = {c.tier for c in suite}
    assert {ValidationTier.ANALYTICAL_BENCHMARK, ValidationTier.REFERENCE_BENCHMARK, ValidationTier.CONVERGENCE_ROBUSTNESS} <= tiers

    for case in suite:
        assert case.benchmark_id and case.version
        assert case.exact_inputs, case.benchmark_id
        assert case.references, case.benchmark_id
        assert case.error_metric.strip(), case.benchmark_id
        assert case.applicability.strip(), case.benchmark_id
        ref_keys = {r.key for r in case.references}
        assert set(case.tolerances.keys()) <= ref_keys
        for r in case.references:
            assert r.unit and r.source and r.citation
        for spec in case.tolerances.values():
            assert len(spec.rationale) >= 20, case.benchmark_id
        if case.refinement is not None:
            assert case.refinement.order_rationale.strip()
            assert set(case.refinement.error_keys) <= set(case.tolerances.keys())


def test_all_benchmarks_pass_and_are_deterministic(suite):
    reg = create_default_registry()
    first = run_all_benchmarks(reg, source_revision="rev-abc-123")
    summary = summarize_outcomes(first)
    assert summary["failed"] == 0, [o.failures for o in first if not o.passed]
    assert summary["all_passed"] is True
    assert summary["total"] == len(suite)
    assert "does NOT certify" in summary["certification_disclaimer"]

    second = run_all_benchmarks(reg, source_revision="rev-abc-123")
    # Provenance input digests & reference checks must be bit-for-bit deterministic.
    def strip_ts(provs):
        return [{k: v for k, v in p.items() if k != "created_utc"} for p in provs]

    for a, b in zip(first, second):
        assert a.passed == b.passed
        assert strip_ts(a.provenance) == strip_ts(b.provenance)
        assert [p["input_sha256"] for p in a.provenance] == [p["input_sha256"] for p in b.provenance]
        assert all(p["source_revision"] == "rev-abc-123" for p in a.provenance)
        assert a.checks == b.checks
        if a.refinement_result:
            assert a.refinement_result["series"] == b.refinement_result["series"]


@pytest.mark.parametrize("case_idx", range(len(get_benchmark_suite())))
def test_every_benchmark_fails_visibly_on_perturbed_observation(suite, case_idx):
    case = suite[case_idx]
    reg = create_default_registry()
    clean = run_benchmark(case, reg)
    assert clean.passed

    # Perturb first tolerance-gated quantity well outside its declared bound.
    key = next(iter(case.tolerances))
    chk = next(c for c in clean.checks if c["quantity"] == key)
    delta = max(10.0 * chk["bound"], 1e-6)
    perturbed = run_benchmark(case, reg, perturb_observed={key: chk["observed"] + delta})
    assert perturbed.passed is False
    assert perturbed.negative_control is True
    assert any(key in f for f in perturbed.failures)


def test_wrong_order_and_nonmonotonic_refinement_fail_visibly(suite):
    case = next(c for c in suite if c.benchmark_id == "MEC-03-SPRING-MASS-RK4-REFINEMENT")
    # 2nd-order errors instead of 4th-order -> order gate fails.
    bad_order = evaluate_outcome(
        case,
        observed={"displacement_error": 0.0, "velocity_error": 0.0},
        errors={"displacement_error": 0.0, "velocity_error": 0.0},
        refinement_errors={"displacement_error": [1e-4, 2.5e-5, 6.25e-6, 1.5625e-6]},
    )
    assert bad_order.passed is False
    assert any("observed order" in f for f in bad_order.failures)

    non_mono = evaluate_outcome(
        case,
        observed={"displacement_error": 0.0, "velocity_error": 0.0},
        errors={"displacement_error": 0.0, "velocity_error": 0.0},
        refinement_errors={"displacement_error": [1e-6, 5e-6, 1e-8, 1e-9]},
    )
    assert non_mono.passed is False
    assert any("non-monotonic" in f for f in non_mono.failures)


def test_conservation_failure_propagates_to_benchmark_failure(suite):
    case = next(c for c in suite if c.benchmark_id == "ELEC-01-VOLTAGE-DIVIDER-SPICE-SIGN")
    out = evaluate_outcome(
        case,
        observed={"node_2_voltage": 8.0, "v1_branch_current": -0.004, "resistor_dissipation": 0.048, "kcl_residual": 0.0},
        errors={},
        conservation=[{"name": "tellegen_power_balance", "value": 1e-3, "tolerance": 1e-12, "passed": False}],
    )
    assert out.passed is False
    assert any("tellegen_power_balance" in f for f in out.failures)


def test_realistic_solver_regressions_break_benchmarks(suite):
    """Inject two real historical SZM Forge bug patterns into scratch registries via public API."""
    from solvers.registry import SolverRegistry

    # Bug 1: CalculiXModalSolver.cpp:481 — mode_coeffs[i] * base_freq instead of lambda^2.
    source_reg = create_default_registry()
    desc = source_reg.get_descriptor("beam.cantilever.fe_modal")

    from solvers.beam import solve_cantilever_fe_modal

    def modal_with_linear_mode_scaling(inp, ctx):
        outputs, quality, fields = solve_cantilever_fe_modal(inp, ctx)
        bad = dict(outputs)
        bad["first_frequency"] = outputs["first_frequency"] * 1.1  # hardcoded geometry bug (L=0.1 instead of L=1.0)
        bad["frequencies"] = [bad["first_frequency"]] + [outputs["frequencies"][0] * (1.0 + 0.05 * i) for i in range(1, len(outputs["frequencies"]))]
        quality.converged = True
        quality.conservation = ()
        return bad, quality, fields

    reg = SolverRegistry()
    reg.register(desc, modal_with_linear_mode_scaling)
    modal_case = next(c for c in suite if c.benchmark_id == "MOD-01-CANTILEVER-BLEVINS-PUBLISHED")
    res = run_benchmark(modal_case, reg)
    assert res.passed is False

    # Bug 2: LinearSolver.cpp:185 — silently substitute E=200 GPa regardless of requested material.
    from solvers.beam import solve_cantilever_analytic

    bdesc = source_reg.get_descriptor("beam.cantilever.analytic")

    def buggy_material(inp, ctx):
        forced = {**inp, "youngs_modulus": 200e9}
        return solve_cantilever_analytic(forced, ctx)

    reg2 = SolverRegistry()
    reg2.register(bdesc, buggy_material)
    eb_case = next(c for c in suite if c.benchmark_id == "MEC-02-CANTILEVER-TIP-EB")
    res = run_benchmark(eb_case, reg2)
    assert res.passed is False
    assert any("tip_deflection" in f for f in res.failures)


def test_large_deflection_linearity_gate():
    reg = create_default_registry()
    # 1 m long, 20 mm wide x 10 mm tall strip under 2 kN -> delta_tip/L > 0.25 -> OUT_OF_RANGE.
    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "beam.cantilever.analytic",
            {"length": 1.0, "width": 0.02, "height": 0.01, "youngs_modulus": 210e9, "poisson_ratio": 0.3, "tip_force": -2000.0},
        )
    assert exc.value.code == FailureCode.OUT_OF_RANGE


def test_manifest_and_outcomes_are_strict_json_serializable(suite):
    reg = create_default_registry()
    manifests = [c.manifest_dict() for c in suite]
    encoded = json.dumps({"manifests": manifests, "results": [o.to_dict() for o in run_all_benchmarks(reg)]}, allow_nan=False)
    assert len(encoded) > 10_000
    digest_a = sha256_json(manifests)
    digest_b = sha256_json([c.manifest_dict() for c in get_benchmark_suite()])
    assert digest_a == digest_b
