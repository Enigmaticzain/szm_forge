"""Plan 04 WP5/WP6 reference solver unit & independent cross-check tests."""
from __future__ import annotations

import math

import pytest

from solvers import FailureCode, SolverError, create_default_registry
from solvers.beam import _assemble_hermite_beam, cantilever_beta_l, rect_properties


@pytest.fixture()
def reg():
    return create_default_registry()


def test_free_fall_rk4_exact_and_sie_first_order(reg):
    T = 2.0
    g = -9.80665
    y_exact = 100.0 + 0.5 * g * T * T
    v_exact = g * T
    rk = reg.solve_sync(
        "dynamics.free_fall.rk4",
        {"initial_position": 100.0, "duration": T, "time_step": 0.05},
    )
    assert rk.outputs["final_position"] == pytest.approx(y_exact, abs=1e-11)
    assert rk.outputs["final_velocity"] == pytest.approx(v_exact, abs=1e-12)

    sie = reg.solve_sync(
        "dynamics.free_fall.semi_implicit_euler",
        {"initial_position": 100.0, "duration": T, "time_step": 0.05},
    )
    # SIE position error equals 0.5*|a|*dt*T exactly for constant acceleration (telescoping sum).
    expected_err = 0.5 * abs(g) * 0.05 * T
    assert sie.outputs["position_error"] == pytest.approx(expected_err, rel=1e-11)
    assert sie.outputs["final_velocity"] == pytest.approx(v_exact, abs=1e-12)

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("dynamics.free_fall.rk4", {"duration": 100.0, "time_step": 1e-5})
    assert exc.value.code == FailureCode.RESOURCE_LIMIT


def test_pendulum_small_angle_period_and_separatrix_guard(reg):
    L = 1.0
    g = 9.80665
    t0 = 2.0 * math.pi * math.sqrt(L / g)
    res = reg.solve_sync(
        "dynamics.pendulum.rk4",
        {"length": L, "initial_angle": 0.01, "duration": t0, "time_step": 1e-3},
    )
    assert res.outputs["small_angle_period"] == pytest.approx(t0, rel=1e-14)
    # After one period, angle returns to theta0 within cubic amplitude correction O(theta0^2) * theta0.
    assert res.outputs["final_angle"] == pytest.approx(0.01, abs=2e-6)
    assert res.outputs["max_energy_drift_specific"] < 1e-11

    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "dynamics.pendulum.rk4",
            {"length": L, "initial_angle": 0.1, "initial_angular_velocity": 10.0, "duration": 1.0, "time_step": 1e-3},
        )
    assert exc.value.code == FailureCode.OUT_OF_RANGE

    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "dynamics.pendulum.rk4",
            {"length": L, "initial_angle": 0.1, "duration": 1.0, "time_step": 1.0},
        )
    assert exc.value.code == FailureCode.OUT_OF_RANGE


def test_gearbox_plan10_batch_a_fixture_and_efficiency_gate(reg):
    res = reg.solve_sync(
        "mechanism.gear_train.analytic",
        {
            "input_speed": {"value": 1440.0, "unit": "rpm"},
            "input_torque": 10.0,
            "stages": [
                {"driver_teeth": 20, "driven_teeth": 40, "mesh_type": "external"},
                {"driver_teeth": 16, "driven_teeth": 48, "mesh_type": "external"},
            ],
            "efficiency": 0.95,
            "efficiency_basis": "assumed",
        },
    )
    out = res.outputs
    assert out["reduction_ratio"] == pytest.approx(6.0, rel=1e-15)
    assert out["direction_reversed"] is False
    assert out["output_speed_magnitude"] == pytest.approx(240.0 * 2.0 * math.pi / 60.0, rel=1e-12)
    assert out["input_power"] == pytest.approx(1507.9644737231006, rel=1e-9)
    assert out["output_power"] == pytest.approx(1432.5662500369456, rel=1e-9)
    assert out["output_torque"] == pytest.approx(57.0, rel=1e-9)
    assert out["ideal_output_torque"] == pytest.approx(60.0, rel=1e-9)
    assert any("ASSUMED" in w for w in res.quality.warnings)

    # Unlabeled efficiency < 1 must fail visibly.
    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "mechanism.gear_train.analytic",
            {"input_speed": 100.0, "input_torque": 10.0, "reduction_ratio": 6.0, "efficiency": 0.95},
        )
    assert exc.value.code == FailureCode.INVALID_INPUT and exc.value.field == "efficiency_basis"

    # Contradictory declared ratio vs tooth counts must fail.
    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "mechanism.gear_train.analytic",
            {
                "input_speed": 100.0,
                "input_torque": 10.0,
                "reduction_ratio": 5.0,
                "stages": [{"driver_teeth": 20, "driven_teeth": 40}],
            },
        )
    assert exc.value.code == FailureCode.INVALID_INPUT


def test_spring_single_series_parallel_and_preload(reg):
    single = reg.solve_sync("mechanism.spring.linear", {"stiffness": 1000.0, "displacement": 0.02})
    assert single.outputs["force"] == pytest.approx(20.0, rel=1e-12)
    assert single.outputs["strain_energy"] == pytest.approx(0.2, rel=1e-12)

    series = reg.solve_sync(
        "mechanism.spring.linear",
        {"arrangement": "series", "stiffnesses": [1000.0, 2000.0], "displacement": 0.03, "preload_force": 5.0},
    )
    assert series.outputs["equivalent_stiffness"] == pytest.approx(2000.0 / 3.0, rel=1e-12)
    assert series.outputs["elastic_force"] == pytest.approx(20.0, rel=1e-12)
    assert series.outputs["force"] == pytest.approx(25.0, rel=1e-12)
    assert series.outputs["strain_energy"] == pytest.approx(0.3, rel=1e-12)

    par = reg.solve_sync(
        "mechanism.spring.linear",
        {"arrangement": "parallel", "stiffnesses": [{"value": 1.0, "unit": "kN/m"}, 2000.0], "displacement": -0.01},
    )
    assert par.outputs["equivalent_stiffness"] == pytest.approx(3000.0, rel=1e-12)
    assert par.outputs["force"] == pytest.approx(-30.0, rel=1e-12)

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("mechanism.spring.linear", {"displacement": 0.01})
    assert exc.value.code == FailureCode.INVALID_INPUT


def test_spring_mass_all_damping_regimes_against_scipy(reg):
    base = {"mass": 2.0, "stiffness": 500.0, "initial_displacement": 0.05, "initial_velocity": -0.1, "duration": 0.8, "time_step": 5e-4}
    wn = math.sqrt(500.0 / 2.0)
    crit_c = 2.0 * math.sqrt(2.0 * 500.0)
    try:
        import numpy as np
        from scipy.integrate import solve_ivp
    except ImportError:
        solve_ivp = None

    for damping in (0.0, 2.0, crit_c, 3.0 * crit_c):
        res = reg.solve_sync("dynamics.spring_mass.rk4", {**base, "damping": damping})
        out = res.outputs
        assert out["displacement_error"] < 1e-8
        assert out["final_displacement"] == pytest.approx(out["analytic_displacement"], abs=1e-8)
        assert out["final_velocity"] == pytest.approx(out["analytic_velocity"], abs=1e-7)
        if solve_ivp is not None:
            sol = solve_ivp(
                lambda t, y: [y[1], -(500.0 * y[0] + damping * y[1]) / 2.0],
                (0.0, 0.8),
                [0.05, -0.1],
                method="DOP853",
                rtol=1e-12,
                atol=1e-14,
            )
            assert out["final_displacement"] == pytest.approx(float(sol.y[0, -1]), abs=1e-9)
            assert out["final_velocity"] == pytest.approx(float(sol.y[1, -1]), abs=1e-8)


def test_cantilever_analytic_point_udl_and_deep_beam_guard(reg):
    geom = {"length": 1.0, "width": 0.05, "height": 0.02, "youngs_modulus": 210e9, "poisson_ratio": 0.3}
    eb = reg.solve_sync("beam.cantilever.analytic", {**geom, "tip_force": -1000.0})
    I = 0.05 * 0.02 ** 3 / 12.0
    assert eb.outputs["tip_deflection"] == pytest.approx(-1000.0 / (3.0 * 210e9 * I), rel=1e-12)
    assert eb.outputs["max_bending_stress"] == pytest.approx(300e6, rel=1e-12)

    ts = reg.solve_sync("beam.cantilever.analytic", {**geom, "tip_force": -1000.0, "theory": "timoshenko"})
    G = 210e9 / (2.0 * 1.3)
    shear = -1000.0 * 1.0 / ((5.0 / 6.0) * G * (0.05 * 0.02))
    assert ts.outputs["shear_deflection"] == pytest.approx(shear, rel=1e-12)
    assert ts.outputs["tip_deflection"] == pytest.approx(eb.outputs["tip_deflection"] + shear, rel=1e-12)

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("beam.cantilever.analytic", {**geom, "length": 0.04, "tip_force": -10.0})
    assert exc.value.code == FailureCode.OUT_OF_RANGE


def test_cantilever_fe_static_reactions_and_superconvergence(reg):
    geom = {"length": 1.2, "width": 0.04, "height": 0.02, "youngs_modulus": 200e9, "poisson_ratio": 0.3}
    for n in (1, 4, 16):
        res = reg.solve_sync(
            "beam.cantilever.fe_static",
            {**geom, "tip_force": -300.0, "distributed_load": -1500.0, "element_count": n, "display_scale": 10.0},
        )
        out = res.outputs
        assert out["tip_deflection"] == pytest.approx(out["analytic_tip_deflection"], rel=1e-9)
        assert out["reaction_force"] == pytest.approx(300.0 + 1500.0 * 1.2, rel=1e-9)
        assert out["reaction_moment"] == pytest.approx(300.0 * 1.2 + 0.5 * 1500.0 * 1.2 ** 2, rel=1e-9)
        assert res.fields["deflection_profile"].display_scale == 10.0


def test_cantilever_modal_roots_match_blevins_and_scipy(reg):
    # Published Blevins Table 8.1 roots (15-digit reference).
    published = [1.875104068711961, 4.694091132974174, 7.854757438237613, 10.995540734875467]
    for idx, ref in enumerate(published, start=1):
        assert cantilever_beta_l(idx) == pytest.approx(ref, abs=1e-13)

    try:
        import numpy as np
        import scipy.linalg as sla
    except ImportError:
        return
    L, b, h, E, rho = 0.8, 0.03, 0.01, 70e9, 2700.0
    A, I, _ = rect_properties(b, h)
    K, M = _assemble_hermite_beam(L, E, I, 6, density=rho, area=A)
    res = reg.solve_sync(
        "beam.cantilever.fe_modal",
        {"length": L, "width": b, "height": h, "youngs_modulus": E, "density": rho, "element_count": 6, "num_modes": 4},
    )
    w2 = sla.eigh(np.array(K), np.array(M), eigvals_only=True)
    f_scipy = np.sqrt(w2[:4]) / (2.0 * np.pi)
    assert np.allclose(res.outputs["frequencies"], f_scipy, rtol=1e-10, atol=1e-10)
    # Consistent-mass FE overestimates exact EB frequencies (variational upper bound).
    assert all(f >= ex for f, ex in zip(res.outputs["frequencies"], res.outputs["exact_frequencies"]))


def test_mna_divider_bridge_current_source_and_singularities(reg):
    div = reg.solve_sync(
        "electrical.mna.dc",
        {
            "components": [
                {"name": "V1", "type": "voltage_source", "node1": 1, "node2": 0, "value": 12.0},
                {"name": "R1", "type": "resistor", "node1": 1, "node2": 2, "value": 1000.0},
                {"name": "R2", "type": "resistor", "node1": 2, "node2": 0, "value": 2000.0},
            ]
        },
    )
    assert div.outputs["node_voltages"]["2"] == pytest.approx(8.0, rel=1e-12)
    # SPICE convention: positive i(V1) flows + terminal -> - terminal inside source;
    # V1 delivers 48 mW so i(V1) = -4 mA (absorbed power = 12 * (-4 mA) = -48 mW).
    assert div.outputs["voltage_source_currents"]["V1"] == pytest.approx(-0.004, rel=1e-12)
    assert div.outputs["resistor_dissipation"] == pytest.approx(0.048, rel=1e-12)
    assert div.outputs["source_delivered_power"] == pytest.approx(0.048, rel=1e-12)

    # Unbalanced Wheatstone bridge: V(2)-V(3) analytic formula.
    Vs, R1, R2, R3, R4, Rg = 10.0, 100.0, 200.0, 300.0, 100.0, 500.0
    # Thevenin across nodes 2 (R1-R2 divider) and 3 (R3-R4 divider):
    vth = Vs * (R2 / (R1 + R2) - R4 / (R3 + R4))
    rth = (R1 * R2) / (R1 + R2) + (R3 * R4) / (R3 + R4)
    vg_exact = vth * Rg / (rth + Rg)
    bridge = reg.solve_sync(
        "electrical.mna.dc",
        {
            "components": [
                {"name": "V1", "type": "voltage_source", "node1": 1, "node2": 0, "value": Vs},
                {"name": "R1", "type": "resistor", "node1": 1, "node2": 2, "value": R1},
                {"name": "R2", "type": "resistor", "node1": 2, "node2": 0, "value": R2},
                {"name": "R3", "type": "resistor", "node1": 1, "node2": 3, "value": R3},
                {"name": "R4", "type": "resistor", "node1": 3, "node2": 0, "value": R4},
                {"name": "Rg", "type": "resistor", "node1": 2, "node2": 3, "value": Rg},
            ]
        },
    )
    vg = bridge.outputs["node_voltages"]["2"] - bridge.outputs["node_voltages"]["3"]
    assert vg == pytest.approx(vg_exact, rel=1e-11, abs=1e-13)

    # Current source I1 from ground (0) into node 1 injects +2 mA -> V1 = +10 V.
    cs = reg.solve_sync(
        "electrical.mna.dc",
        {
            "components": [
                {"name": "I1", "type": "current_source", "node1": 0, "node2": 1, "value": 0.002},
                {"name": "R1", "type": "resistor", "node1": 1, "node2": 0, "value": 5000.0},
            ]
        },
    )
    assert cs.outputs["node_voltages"]["1"] == pytest.approx(10.0, rel=1e-12)

    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "electrical.mna.dc",
            {"components": [{"name": "I1", "type": "current_source", "node1": 0, "node2": 1, "value": 1.0}]},
        )
    assert exc.value.code == FailureCode.SINGULAR_SYSTEM

    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "electrical.mna.dc",
            {
                "components": [
                    {"name": "V1", "type": "voltage_source", "node1": 1, "node2": 0, "value": 5.0},
                    {"name": "V2", "type": "voltage_source", "node1": 1, "node2": 0, "value": 3.0},
                ]
            },
        )
    assert exc.value.code == FailureCode.SINGULAR_SYSTEM


def test_thermal_dirichlet_generation_and_unanchored_singularity(reg):
    # Dirichlet left T0=300 K, adiabatic right, uniform generation q_vol: exact quadratic T(x).
    L, A, k, qv, T0 = 0.2, 0.005, 40.0, 5e4, 300.0
    res = reg.solve_sync(
        "thermal.conduction_1d.steady_fv",
        {
            "length": L,
            "area": A,
            "conductivity": k,
            "volumetric_heat": qv,
            "left_bc": {"type": "dirichlet", "temperature": T0},
            "right_bc": {"type": "adiabatic"},
            "element_count": 40,
        },
    )
    expected_tip = T0 + qv * L * L / (2.0 * k)
    assert res.outputs["max_temperature"] == pytest.approx(expected_tip, rel=1e-10)
    # Generated power qv*A*L = 50 W exits through the fixed-temperature left end: Q_in = -50 W.
    assert res.outputs["left_heat_in"] == pytest.approx(-qv * A * L, rel=1e-10)
    assert res.outputs["energy_imbalance"] < 1e-9

    with pytest.raises(SolverError) as exc:
        reg.solve_sync(
            "thermal.conduction_1d.steady_fv",
            {
                "length": L,
                "area": A,
                "conductivity": k,
                "left_bc": {"type": "adiabatic"},
                "right_bc": {"type": "heat_flux", "heat_flux_in": 100.0},
            },
        )
    assert exc.value.code == FailureCode.SINGULAR_SYSTEM


def test_pipe_pressure_loss_regimes_and_brentq_crosscheck(reg):
    # Laminar water in 10 mm tube: Q = 1e-5 m^3/s -> Re ~ 1270 (laminar).
    lam = reg.solve_sync(
        "fluids.pipe.darcy_weisbach",
        {"length": 2.0, "diameter": 0.01, "volumetric_flow": 1e-5, "density": 998.2, "dynamic_viscosity": 1.002e-3},
    )
    dp_exact = 128.0 * 1.002e-3 * 2.0 * 1e-5 / (math.pi * 0.01 ** 4)
    assert lam.outputs["flow_regime"] == "laminar"
    assert lam.outputs["pressure_drop"] == pytest.approx(dp_exact, rel=1e-12)
    assert lam.outputs["reynolds_number"] < 2300.0

    # Colebrook rough pipe cross-checked independently via scipy.optimize.brentq.
    rough_inp = {"length": 50.0, "diameter": 0.1, "volumetric_flow": 0.03, "density": 1000.0, "dynamic_viscosity": 1e-3, "roughness": 1e-4}
    rough = reg.solve_sync("fluids.pipe.darcy_weisbach", rough_inp)
    re = rough.outputs["reynolds_number"]
    assert re > 4000.0
    try:
        from scipy.optimize import brentq
    except ImportError:
        brentq = None
    if brentq is not None:
        f_ref = brentq(lambda f: 1.0 / math.sqrt(f) + 2.0 * math.log10(1e-4 / (3.7 * 0.1) + 2.51 / (re * math.sqrt(f))), 0.005, 0.1, xtol=1e-15)
        assert rough.outputs["darcy_friction_factor"] == pytest.approx(f_ref, rel=1e-12)

    # Transition rejected by default, explicit interpolation warns.
    # Pick Q so Re ~ 3000: Q = Re * mu * pi * D / (4 * rho)
    q_trans = 3000.0 * 1e-3 * math.pi * 0.1 / (4.0 * 1000.0)
    trans_inp = {**rough_inp, "volumetric_flow": q_trans}
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("fluids.pipe.darcy_weisbach", trans_inp)
    assert exc.value.code == FailureCode.OUT_OF_RANGE
    interp = reg.solve_sync("fluids.pipe.darcy_weisbach", {**trans_inp, "transition_policy": "linear_interpolate"})
    assert any("APPROXIMATE" in w for w in interp.quality.warnings)

    with pytest.raises(SolverError) as exc:
        reg.solve_sync("fluids.pipe.darcy_weisbach", {**rough_inp, "turbulent_correlation": "blasius"})
    assert exc.value.code == FailureCode.OUT_OF_RANGE


def test_unavailable_capabilities_are_separate_and_explicit(reg):
    expected = {
        "structural.fatigue.sn": FailureCode.UNSUPPORTED_CAPABILITY,
        "structural.nonlinear.material_plasticity": FailureCode.UNSUPPORTED_CAPABILITY,
        "mechanics.contact.friction": FailureCode.UNSUPPORTED_CAPABILITY,
        "structural.geometric.large_deflection": FailureCode.UNSUPPORTED_CAPABILITY,
        "fluids.cfd.navier_stokes_3d": FailureCode.SOLVER_UNAVAILABLE,
        "thermal.transient_3d.radiation": FailureCode.UNSUPPORTED_CAPABILITY,
        "coupled.thermo_mechanical.loss_to_heat": FailureCode.UNSUPPORTED_CAPABILITY,
    }
    for sid, code in expected.items():
        with pytest.raises(SolverError) as exc:
            reg.solve_sync(sid, {})
        assert exc.value.code == code
        d = exc.value.to_dict()
        assert d["ok"] is False and "outputs" not in d
