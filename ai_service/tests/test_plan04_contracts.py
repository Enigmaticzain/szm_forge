"""Plan 04 WP2/WP4 contract, unit, linear-algebra, and registry gate tests."""
from __future__ import annotations

import math

import pytest

from solvers import (
    CancellationToken,
    CapabilityStatus,
    ConservationCheck,
    FailureCode,
    FieldSpec,
    FieldSummary,
    QualityMetrics,
    Quantity,
    SolverDescriptor,
    SolverDomain,
    SolverError,
    SolverRegistry,
    SolverResult,
    ToleranceSpec,
    ValidationTier,
    convert_value,
    to_si,
)
from solvers.linalg import (
    cholesky_solve,
    cholesky_spd,
    generalized_spd_eigh,
    jacobi_eigh,
    lu_solve,
    matvec,
    thomas_solve,
)


# ── Units & numeric bounds ───────────────────────────────────────────────────

def test_si_conversions_and_affine_temperature():
    assert convert_value(25.0, "mm", "m") == pytest.approx(0.025, rel=1e-15)
    assert convert_value(210.0, "GPa", "Pa") == pytest.approx(210e9, rel=1e-15)
    assert convert_value(250.0, "MPa", "Pa") == pytest.approx(250e6, rel=1e-15)
    assert convert_value(1.0, "in", "mm") == pytest.approx(25.4, rel=1e-15)
    assert convert_value(1440.0, "rpm", "rad/s") == pytest.approx(1440.0 * 2 * math.pi / 60.0, rel=1e-15)
    assert convert_value(20.0, "degC", "K") == pytest.approx(293.15, rel=1e-15)
    assert convert_value(293.15, "K", "degC") == pytest.approx(20.0, rel=1e-15)
    assert convert_value(15.0, "degC_delta", "K") == pytest.approx(15.0, rel=1e-15)
    assert convert_value(150.0, "L/min", "m^3/s") == pytest.approx(0.0025, rel=1e-15)
    assert convert_value(1.0, "cP", "Pa*s") == pytest.approx(1e-3, rel=1e-15)
    assert Quantity(50.0, "mm^4").to_si().value == pytest.approx(50e-12, rel=1e-15)
    assert to_si({"value": 100.0, "unit": "kN"}, "N") == pytest.approx(1e5, rel=1e-15)


def test_cyclic_hz_is_not_angular_rad_per_s():
    with pytest.raises(SolverError) as exc:
        convert_value(60.0, "Hz", "rad/s")
    assert exc.value.code == FailureCode.UNITS_MISMATCH
    assert convert_value(60.0, "rpm", "rad/s") == pytest.approx(2.0 * math.pi, rel=1e-15)


def test_unit_mismatch_absolute_vs_delta_and_nonfinite():
    with pytest.raises(SolverError) as exc:
        convert_value(1.0, "MPa", "m")
    assert exc.value.code == FailureCode.UNITS_MISMATCH

    with pytest.raises(SolverError) as exc:
        convert_value(20.0, "degC", "degC_delta")
    assert exc.value.code == FailureCode.UNITS_MISMATCH

    with pytest.raises(SolverError) as exc:
        convert_value(1.0, "furlong", "m")
    assert exc.value.code == FailureCode.UNITS_MISMATCH

    for bad in (float("nan"), float("inf"), float("-inf"), True, "10"):
        with pytest.raises(SolverError) as exc:
            to_si(bad, "m")
        assert exc.value.code == FailureCode.INVALID_INPUT


# ── Tolerance policy ─────────────────────────────────────────────────────────

def test_tolerance_spec_max_abs_rel_rule():
    tol = ToleranceSpec(abs_tol=1e-6, rel_tol=1e-3, rationale="unit test rule")
    assert tol.check(100.0 + 0.05, 100.0).passed  # bound = max(1e-6, 0.1) = 0.1
    assert not tol.check(100.0 + 0.2, 100.0).passed
    assert tol.check(5e-7, 0.0).passed  # zero expected uses abs_tol
    assert tol.check(5e-7, 0.0).rel_error is None
    with pytest.raises(ValueError):
        ToleranceSpec(1e-6, 1e-6, "")


# ── Pure-Python linear algebra + independent numpy/scipy cross-checks ────────

def test_lu_solve_and_singularity_detection():
    A = [[4.0, 1.0, 2.0], [1.0, 3.0, -1.0], [2.0, -1.0, 5.0]]
    b = [7.0, 3.0, 6.0]
    x, info = lu_solve(A, b)
    assert info.residual_inf < 1e-14
    assert info.condition_inf_estimate is not None and 1.0 <= info.condition_inf_estimate < 10.0
    for ax, bx in zip(matvec(A, x), b):
        assert ax == pytest.approx(bx, rel=1e-13, abs=1e-13)

    # Mixed-unit MNA-like scaling: 1e12 ohm (1e-12 S) + ideal voltage source is NOT singular.
    mna = [[1e-12, 1.0], [1.0, 0.0]]
    xm, infom = lu_solve(mna, [0.0, 5.0])
    assert xm[0] == pytest.approx(5.0, rel=1e-12)
    assert xm[1] == pytest.approx(-5e-12, rel=1e-10, abs=1e-24)
    assert infom.residual_inf < 1e-24

    with pytest.raises(SolverError) as exc:
        lu_solve([[1.0, 2.0], [2.0, 4.0]], [1.0, 2.0])
    assert exc.value.code == FailureCode.SINGULAR_SYSTEM

    try:
        import numpy as np
    except ImportError:
        return
    xn = np.linalg.solve(np.array(A), np.array(b))
    assert np.max(np.abs(np.array(x) - xn)) < 1e-13
    assert info.condition_inf_estimate == pytest.approx(float(np.linalg.cond(np.array(A), np.inf)), rel=1e-10)


def test_cholesky_and_thomas_solver():
    S = [[4.0, 2.0], [2.0, 3.0]]
    x, info = cholesky_solve(S, [2.0, 1.0])
    assert info.residual_inf < 1e-14
    assert x[0] == pytest.approx(0.5, rel=1e-13)
    assert x[1] == pytest.approx(0.0, abs=1e-13)

    with pytest.raises(SolverError) as exc:
        cholesky_spd([[1.0, 2.0], [2.0, 1.0]])  # eigenvalues 3, -1 -> not SPD
    assert exc.value.code == FailureCode.SINGULAR_SYSTEM

    xt, tinfo = thomas_solve([-1.0, -1.0], [2.0, 2.0, 2.0], [-1.0, -1.0], [1.0, 0.0, 1.0])
    assert tinfo.residual_inf < 1e-14
    assert xt == pytest.approx([1.0, 1.0, 1.0], rel=1e-13)


def test_jacobi_and_generalized_spd_eigh_against_scipy():
    K = [
        [6.0, -2.0, 0.0],
        [-2.0, 5.0, -1.0],
        [0.0, -1.0, 4.0],
    ]
    M = [
        [2.0, 0.3, 0.0],
        [0.3, 2.5, 0.2],
        [0.0, 0.2, 3.0],
    ]
    vals, vecs, info = generalized_spd_eigh(K, M)
    assert all(v > 0 for v in vals)
    assert vals == sorted(vals)
    # M-orthonormality and generalized eigen-residual
    for i in range(3):
        kx = matvec(K, vecs[i])
        mx = matvec(M, vecs[i])
        for kxi, mxi in zip(kx, mx):
            assert kxi == pytest.approx(vals[i] * mxi, rel=1e-11, abs=1e-11)
        for j in range(3):
            mxj = matvec(M, vecs[j])
            dot = sum(a * b for a, b in zip(vecs[i], mxj))
            assert dot == pytest.approx(1.0 if i == j else 0.0, abs=1e-12)

    svals, svecs, _ = jacobi_eigh(K)
    assert all(a <= b for a, b in zip(svals, svals[1:]))
    for lam, vec in zip(svals, svecs):
        assert sum(c * c for c in vec) == pytest.approx(1.0, rel=1e-13)

    try:
        import numpy as np
        import scipy.linalg as sla
    except ImportError:
        pytest.skip("scipy/numpy not installed; stdlib residual checks already passed")
    ref = sla.eigh(np.array(K), np.array(M), eigvals_only=True)
    assert np.max(np.abs(np.array(vals) - ref) / ref) < 1e-12
    ref_std = np.linalg.eigvalsh(np.array(K))
    assert np.max(np.abs(np.array(svals) - ref_std) / ref_std) < 1e-12


# ── Field summary & deformed comparison (WP9) ────────────────────────────────

def test_field_summary_extrema_and_deformed_scale():
    fs = FieldSummary(
        name="von_mises_stress",
        unit="MPa",
        values=[10.0, 120.0, 45.0],
        coordinates=[[0.0, 0.0, 0.0], [0.5, 0.0, 0.0], [1.0, 0.0, 0.0]],
        undeformed=[[0.0, 0.0, 0.0], [0.5, 0.0, 0.0], [1.0, 0.0, 0.0]],
        displacements=[[0.0, 0.0, 0.0], [0.0, -1e-4, 0.0], [0.0, -2e-4, 0.0]],
        display_scale=50.0,
    )
    assert fs.unit == "Pa"
    assert fs.max_value == 120.0 and fs.max_location == [0.5, 0.0, 0.0]
    assert fs.min_location == [0.0, 0.0, 0.0]
    assert fs.deformed[2][1] == pytest.approx(-2e-4 * 50.0, rel=1e-12)
    assert any("magnification" in w.lower() for w in fs.warnings)
    summary_only = fs.to_dict(include_samples=False)
    assert "values" not in summary_only and summary_only["count"] == 3

    with pytest.raises(SolverError) as exc:
        FieldSummary(
            name="bad",
            unit="m",
            values=[1.0, 2.0],
            undeformed=[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]],
            displacements=[[0.0, 0.1, 0.0], [0.0, 0.2, 0.0]],
            deformed=[[0.0, 0.1, 0.0], [0.0, 999.0, 0.0]],
            display_scale=1.0,
        )
    assert exc.value.code == FailureCode.OUTPUT_VALIDATION_FAILED


# ── Registry gates, provenance & freshness ───────────────────────────────────

def _make_registry() -> SolverRegistry:
    reg = SolverRegistry()

    def good_handler(inp, ctx):
        ctx.update(0.5, "halfway")
        delta = inp["force"] / inp["stiffness"]
        energy = 0.5 * inp["stiffness"] * delta * delta
        work = inp["force"] * delta
        return (
            {"displacement": delta, "strain_energy": energy},
            QualityMetrics(
                converged=True,
                iterations=1,
                conservation=[
                    ConservationCheck(
                        "work_energy",
                        abs(work - 2.0 * energy),
                        "J",
                        1e-12 * max(1.0, abs(work)),
                        True,
                    )
                ],
            ),
            {},
        )

    reg.register(
        SolverDescriptor(
            solver_id="test.spring",
            version="1.0.0",
            domain=SolverDomain.LINEAR_STATICS,
            capability="spring_1d",
            method="hooke",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("force", "N", min_value=0.0),
                FieldSpec("stiffness", "N/m", min_value=0.0, exclusive_min=True),
                FieldSpec("note", "-", required=False, default="default", kind="str"),
            ),
            output_fields=(
                FieldSpec("displacement", "m"),
                FieldSpec("strain_energy", "J"),
            ),
            assumptions=("Linear elastic Hookean spring",),
            limitations=("No yielding or buckling",),
            validation_tier=ValidationTier.ANALYTICAL_BENCHMARK,
            benchmark_ids=("MEC-03",),
        ),
        good_handler,
    )
    reg.register(
        SolverDescriptor(
            solver_id="test.unavailable.fatigue",
            version="0.0.0",
            domain=SolverDomain.FATIGUE,
            capability="fatigue_sn",
            method="none",
            status=CapabilityStatus.UNAVAILABLE,
            input_fields=(),
            output_fields=(),
            unavailable_reason="No validated S-N curve provenance or mean-stress fixture yet",
        )
    )
    return reg


def test_registry_validates_units_schema_and_provenance():
    reg = _make_registry()
    progress = []
    res = reg.solve_sync(
        "test.spring",
        {"force": {"value": 2.0, "unit": "kN"}, "stiffness": {"value": 50.0, "unit": "N/mm"}},
        source_revision="rev-7",
        progress=lambda f, s: progress.append((f, s)),
    )
    assert res.outputs["displacement"] == pytest.approx(0.04, rel=1e-12)
    assert res.units == {"displacement": "m", "strain_energy": "J"}
    assert res.input_snapshot == {"force": 2000.0, "stiffness": 50000.0, "note": "default"}
    assert len(res.provenance.input_sha256) == 64
    assert res.provenance.source_revision == "rev-7"
    assert [p[0] for p in progress] == sorted(p[0] for p in progress)
    assert progress[-1][0] == 1.0

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.spring", {"force": 1.0, "stiffness": 10.0, "surprise": 3})
    assert exc.value.code == FailureCode.INVALID_INPUT

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.spring", {"force": 1.0})
    assert exc.value.code == FailureCode.INVALID_INPUT and exc.value.field == "stiffness"

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.spring", {"force": 1.0, "stiffness": 0.0})
    assert exc.value.code == FailureCode.OUT_OF_RANGE

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.spring", {"force": {"value": 1.0, "unit": "MPa"}, "stiffness": 10.0})
    assert exc.value.code == FailureCode.UNITS_MISMATCH


def test_registry_unavailable_duplicate_and_bad_handlers_never_return_success():
    reg = _make_registry()
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.unavailable.fatigue", {})
    assert exc.value.code == FailureCode.UNSUPPORTED_CAPABILITY
    assert exc.value.to_dict()["ok"] is False
    assert "outputs" not in exc.value.to_dict()

    with pytest.raises(SolverError) as exc:
        reg.get_descriptor("does.not.exist")
    assert exc.value.code == FailureCode.UNSUPPORTED_CAPABILITY

    with pytest.raises(ValueError):
        reg.register(reg.get_descriptor("test.spring"), lambda i, c: ({}, QualityMetrics(True), {}))

    base = reg.get_descriptor("test.spring")
    from dataclasses import replace

    bad_desc = replace(base, solver_id="test.bad_output")
    reg.register(bad_desc, lambda i, c: ({"displacement": float("nan")}, QualityMetrics(True), {}))
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.bad_output", {"force": 1.0, "stiffness": 1.0})
    assert exc.value.code in (FailureCode.OUTPUT_VALIDATION_FAILED, FailureCode.INVALID_INPUT)

    nc_desc = replace(base, solver_id="test.nonconverged")
    reg.register(
        nc_desc,
        lambda i, c: ({"displacement": 0.1, "strain_energy": 0.05}, QualityMetrics(converged=False, residual_norm=1e-2), {}),
    )
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.nonconverged", {"force": 1.0, "stiffness": 1.0})
    assert exc.value.code == FailureCode.NOT_CONVERGED

    cons_desc = replace(base, solver_id="test.bad_conservation")
    reg.register(
        cons_desc,
        lambda i, c: (
            {"displacement": 0.1, "strain_energy": 0.05},
            QualityMetrics(converged=True, conservation=[ConservationCheck("energy", 5.0, "J", 1e-6, False)]),
            {},
        ),
    )
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.bad_conservation", {"force": 1.0, "stiffness": 1.0})
    assert exc.value.code == FailureCode.OUTPUT_VALIDATION_FAILED


def test_cancellation_token_and_result_freshness_roundtrip():
    reg = _make_registry()
    tok = CancellationToken()
    tok.cancel("test stop")
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("test.spring", {"force": 10.0, "stiffness": 100.0}, cancel_token=tok)
    assert exc.value.code == FailureCode.CANCELLED

    res = reg.solve_sync("test.spring", {"force": 10.0, "stiffness": 100.0}, source_revision="rev-A")
    res.require_current("rev-A")
    assert res.validity == "current"
    with pytest.raises(SolverError) as exc:
        res.require_current("rev-B")
    assert exc.value.code == FailureCode.STALE_REVISION
    assert res.validity == "stale"
    # Idempotent warning
    res.evaluate_freshness("rev-B")
    assert sum("rerun required" in w for w in res.quality.warnings) == 1

    restored = SolverResult.from_dict(res.to_dict())
    assert restored.to_dict() == res.to_dict()
    assert restored.provenance.input_sha256 == res.provenance.input_sha256

    res2 = reg.solve_sync("test.spring", {"force": 20.0, "stiffness": 100.0}, source_revision="rev-A")
    assert res2.provenance.input_sha256 != res.provenance.input_sha256
