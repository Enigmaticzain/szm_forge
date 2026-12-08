"""Plan 04 WP5/WP10 frozen benchmark fixtures (exact inputs, references, justified tolerances).

Reference provenance policy:
- closed_form / exact_rational: algebraic formula evaluated independently (and
  cross-checked with 50-digit Python `decimal` where transcendental).
- decimal50_root: 50-digit `decimal` Newton evaluation (Colebrook-White, Blevins
  roots, fin hyperbolics, AGM elliptic integral) — independent of float64 linalg.
- published_table: Blevins (1979) Table 8.1; Roark's Formulas for Stress and
  Strain Table 8.1 (1a/3a); Incropera & DeWitt Table 3.4 Case B; Colebrook (1939).
- independent_numerical: scipy.integrate.solve_ivp(DOP853, rtol=1e-13,
  atol=1e-15, max_step=0.05) cross-checked against 4th-order Richardson
  extrapolation of dt=0.01 / 0.005 (agreement < 2e-11 rad).
"""
from __future__ import annotations

import math
from typing import Dict, List, Mapping, Tuple

from ..beam import cantilever_beta_l, rect_properties
from ..contracts import SolverResult, ToleranceSpec, ValidationTier
from ..mechanics import analytic_spring_mass
from ..thermal import fin_exact_temperatures
from . import BenchmarkCase, ReferenceValue, RefinementStudy, register_evaluator

ROUND_TOL = ToleranceSpec(
    abs_tol=1e-12,
    rel_tol=1e-12,
    rationale="Pure float64 algebraic evaluation (<= 10 ops): <= 10 ulp (~2e-15 rel); 1e-12 gives 500x roundoff margin while catching unit/sign errors.",
)


# ── Custom evaluators (return observed dict including error quantities) ──


@register_evaluator("beam_static_errors")
def _eval_beam_static(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    o = res.outputs
    L = case.exact_inputs["length"]
    P = case.exact_inputs["tip_force"]
    q = case.exact_inputs["distributed_load"]
    obs = {
        "tip_rel_error": abs(o["tip_deflection"] - o["analytic_tip_deflection"]) / abs(o["analytic_tip_deflection"]),
        "root_stress_rel_error": abs(o["root_stress_error"]) / o["analytic_root_stress"],
        "reaction_force_rel_error": abs(o["reaction_force"] + (P + q * L)) / abs(P + q * L),
        "reaction_moment_rel_error": abs(o["reaction_moment"] + (P * L + 0.5 * q * L * L)) / abs(P * L + 0.5 * q * L * L),
    }
    return obs, obs


@register_evaluator("spring_mass_errors")
def _eval_spring_mass(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    o = res.outputs
    v_err = abs(o["final_velocity"] - o["analytic_velocity"])
    obs = {
        "displacement_error": o["displacement_error"],
        "velocity_error": v_err,
    }
    return obs, obs


@register_evaluator("free_fall_errors")
def _eval_free_fall(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    o = res.outputs
    obs = {"position_error": o["position_error"], "velocity_error": o["velocity_error"]}
    return obs, obs


@register_evaluator("pendulum_state_error")
def _eval_pendulum_state(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    th_err = abs(res.outputs["final_angle"] - refs["final_angle_ref"])
    obs = {
        "final_angle": res.outputs["final_angle"],
        "angle_error": th_err,
        "energy_drift": res.outputs["max_energy_drift_specific"],
    }
    return obs, obs


@register_evaluator("pendulum_period_return")
def _eval_pendulum_return(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    o = res.outputs
    th0 = case.exact_inputs["initial_angle"]
    return_err = abs(o["final_angle"] - th0)
    elliptic_ref = refs["elliptic_period_ref"]
    series_vs_elliptic = abs(o["nonlinear_period_series"] - elliptic_ref) / elliptic_ref
    obs = {
        "period_return_angle_error": return_err,
        "series_period": o["nonlinear_period_series"],
        "series_vs_elliptic_rel_gap": series_vs_elliptic,
        "energy_drift": o["max_energy_drift_specific"],
    }
    return obs, obs


@register_evaluator("modal_errors")
def _eval_modal_errors(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    o = res.outputs
    f, ex = o["frequencies"], o["exact_frequencies"]
    obs = {
        "mode1_rel_error": abs(f[0] - ex[0]) / ex[0],
        "mode2_rel_error": abs(f[1] - ex[1]) / ex[1],
        "exact_f1_root_error": abs(ex[0] - refs["blevins_f1"]) / refs["blevins_f1"],
    }
    return obs, obs


@register_evaluator("wheatstone_bridge")
def _eval_wheatstone(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    nv = res.outputs["node_voltages"]
    obs = {
        "bridge_voltage": nv["2"] - nv["3"],
        "kcl_residual": res.outputs["max_kcl_residual"],
    }
    return obs, {k: obs[k] - refs[k] for k in obs}


@register_evaluator("fin_profile_and_heat")
def _eval_fin(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    inp = case.exact_inputs
    n = res.quality.element_count or inp["element_count"]
    L = inp["length"]
    xs = [i * L / n for i in range(n + 1)]
    exact = fin_exact_temperatures(
        xs, L, inp["conductivity"], inp["area"], inp["perimeter"],
        inp["side_convection_coeff"], inp["left_bc"]["temperature"], inp["ambient_temperature"],
    )
    temps = res.fields["temperature_profile"].values
    linf = max(abs(a - b) for a, b in zip(temps, exact))
    base_heat_err = abs(res.outputs["left_heat_in"] - refs["left_heat_in_ref"])
    obs = {
        "profile_linf_error": linf,
        "base_heat_error": base_heat_err,
        "left_heat_in": res.outputs["left_heat_in"],
    }
    return obs, obs


@register_evaluator("voltage_divider")
def _eval_divider(case: BenchmarkCase, res: SolverResult, refs: Mapping[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    o = res.outputs
    obs = {
        "node_2_voltage": o["node_voltages"]["2"],
        "v1_branch_current": o["voltage_source_currents"]["V1"],
        "resistor_dissipation": o["resistor_dissipation"],
        "kcl_residual": o["max_kcl_residual"],
    }
    return obs, {k: obs[k] - refs[k] for k in obs}


# Precomputed exact LTI values for MEC-03 refinement (also recomputed independently in tests).
_SM_X1, _SM_V1 = analytic_spring_mass(1.5, 800.0, 3.0, 0.04, -0.2, 1.0)
_STEEL_A, _STEEL_I, _ = rect_properties(0.05, 0.02)
_BLEVINS_F1 = cantilever_beta_l(1) ** 2 * math.sqrt(210e9 * _STEEL_I / (7850.0 * _STEEL_A)) / (2.0 * math.pi * 1.0 ** 2)


def build_fixtures() -> List[BenchmarkCase]:
    cases: List[BenchmarkCase] = [
        # ── MEC-01 Gear train ──
        BenchmarkCase(
            benchmark_id="MEC-01-GEAR-IDEAL",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="mechanism.gear_train.analytic",
            title="Plan 10 Batch A ideal 6:1 single external gear mesh (1440 rpm, 10 N*m)",
            domain="mechanism",
            exact_inputs={
                "input_speed": 1440.0 * 2.0 * math.pi / 60.0,
                "input_torque": 10.0,
                "reduction_ratio": 6.0,
                "external_meshes": 1,
                "efficiency": 1.0,
                "efficiency_basis": "ideal",
            },
            references=(
                ReferenceValue("output_speed_magnitude", 240.0 * 2.0 * math.pi / 60.0, "rad/s", "exact_rational", "w_out = w_in / 6 = 240 rpm"),
                ReferenceValue("output_torque", 60.0, "N*m", "closed_form", "Lossless power: T_out = 6 * T_in"),
                ReferenceValue("output_power", 10.0 * 1440.0 * 2.0 * math.pi / 60.0, "W", "closed_form", "P = T_in * w_in"),
            ),
            tolerances={k: ROUND_TOL for k in ("output_speed_magnitude", "output_torque", "output_power")},
            error_metric="|observed - reference|",
            applicability="Forward driving, lossless rigid mesh; no tooth stress or efficiency prediction",
        ),
        BenchmarkCase(
            benchmark_id="MEC-01-GEAR-ASSUMED-LOSS",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="mechanism.gear_train.analytic",
            title="Plan 10 Batch A compound 20:40 + 16:48 external stages with assumed eta=0.95",
            domain="mechanism",
            exact_inputs={
                "input_speed": 1440.0 * 2.0 * math.pi / 60.0,
                "input_torque": 10.0,
                "stages": [
                    {"driver_teeth": 20, "driven_teeth": 40, "mesh_type": "external"},
                    {"driver_teeth": 16, "driven_teeth": 48, "mesh_type": "external"},
                ],
                "efficiency": 0.95,
                "efficiency_basis": "assumed",
            },
            references=(
                ReferenceValue("output_speed_magnitude", 240.0 * 2.0 * math.pi / 60.0, "rad/s", "exact_rational", "(40/20)*(48/16) = 6; two external meshes preserve sign"),
                ReferenceValue("output_torque", 57.0, "N*m", "closed_form", "T_out = 0.95 * 6 * 10 = 57 N*m (assumed efficiency)"),
                ReferenceValue("output_power", 1432.5662500369456, "W", "decimal50", "0.95 * 10 * 48*pi"),
                ReferenceValue("power_loss", 75.39822368615503, "W", "decimal50", "0.05 * 480*pi"),
            ),
            tolerances={k: ROUND_TOL for k in ("output_speed_magnitude", "output_torque", "output_power", "power_loss")},
            error_metric="|observed - reference|",
            applicability="Loss figure is ASSUMED (eta=0.95), not simulated; arithmetic power balance only",
            assumptions=("Assumed lumped efficiency 0.95 must emit solver warning",),
        ),
        # ── MEC-02 Cantilever beam ──
        BenchmarkCase(
            benchmark_id="MEC-02-CANTILEVER-TIP-EB",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="beam.cantilever.analytic",
            title="Steel rectangular cantilever with downward 1 kN tip load (Euler-Bernoulli)",
            domain="linear_statics",
            exact_inputs={
                "length": 1.0, "width": 0.05, "height": 0.02,
                "youngs_modulus": 210e9, "poisson_ratio": 0.3,
                "tip_force": -1000.0, "theory": "euler_bernoulli",
            },
            references=(
                ReferenceValue("tip_deflection", -1.0 / 21.0, "m", "exact_rational", "Roark Table 8.1 (1a): -P L^3/(3 E I), EI = 7000 N*m^2 -> -1/21 m"),
                ReferenceValue("max_bending_stress", 300e6, "Pa", "exact_rational", "sigma = M c / I = 1000 * 0.01 / (1/30000000) = 300 MPa"),
                ReferenceValue("root_bending_moment", -1000.0, "N*m", "exact_rational", "M(0) = P * L"),
            ),
            tolerances={k: ROUND_TOL for k in ("tip_deflection", "max_bending_stress", "root_bending_moment")},
            error_metric="|observed - reference|",
            applicability="L/h = 50 (slender); |delta|/L = 4.76% (< 5% linearity advisory threshold); elastic steel",
            assumptions=("Nominal E=210 GPa assumed linear elastic; yield/factor-of-safety NOT evaluated",),
        ),
        BenchmarkCase(
            benchmark_id="MEC-02-CANTILEVER-UDL-TIMOSHENKO",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="beam.cantilever.analytic",
            title="Aluminum square cantilever under UDL including Timoshenko shear deflection",
            domain="linear_statics",
            exact_inputs={
                "length": 0.5, "width": 0.04, "height": 0.04,
                "youngs_modulus": 70e9, "poisson_ratio": 0.33,
                "distributed_load": -4000.0, "theory": "timoshenko",
            },
            references=(
                ReferenceValue("tip_deflection", -0.0021068839285714286, "m", "decimal50", "Roark/Timoshenko UDL: qL^4/(8EI) + qL^2/(2 kappa G A), kappa=5/6"),
                ReferenceValue("bending_deflection", -0.0020926339285714284, "m", "decimal50", "q L^4 / (8 E I)"),
                ReferenceValue("shear_deflection", -1.425e-05, "m", "decimal50", "q L^2 / (2 * (5/6) * G * A)"),
                ReferenceValue("max_bending_stress", 46875000.0, "Pa", "exact_rational", "|q| L^2/2 * (h/2) / I = 46.875 MPa"),
            ),
            tolerances={k: ROUND_TOL for k in ("tip_deflection", "bending_deflection", "shear_deflection", "max_bending_stress")},
            error_metric="|observed - reference|",
            applicability="L/h = 12.5; shear deflection is 0.68% of bending deflection",
        ),
        BenchmarkCase(
            benchmark_id="MEC-02-FE-STATIC-REFINEMENT",
            version="1.0.0",
            tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            solver_id="beam.cantilever.fe_static",
            title="Hermite cubic FE static refinement: exact nodal tip/reactions + O(h^2) root stress recovery",
            domain="linear_statics",
            exact_inputs={
                "length": 1.0, "width": 0.04, "height": 0.02,
                "youngs_modulus": 200e9, "poisson_ratio": 0.3,
                "tip_force": -300.0, "distributed_load": -2000.0,
            },
            references=(
                ReferenceValue("tip_rel_error", 0.0, "-", "closed_form", "Hermite cubic nodal displacements are superconvergent (exact for EB)"),
                ReferenceValue("root_stress_rel_error", 0.0, "-", "closed_form", "Element-end curvature error ~ h^2/24 vanishes as O(h^2)"),
                ReferenceValue("reaction_force_rel_error", 0.0, "-", "closed_form", "Discrete equilibrium R_y = |P + qL| = 2300 N"),
                ReferenceValue("reaction_moment_rel_error", 0.0, "-", "closed_form", "Discrete equilibrium M_0 = |PL + qL^2/2| = 1300 N*m"),
            ),
            tolerances={
                "tip_rel_error": ToleranceSpec(abs_tol=1e-9, rel_tol=0.0, rationale="Superconvergent nodal tip: roundoff amplified by ke~EI/h^3 at N=32 stays < 1e-11 rel; 1e-9 catches assembly errors."),
                "reaction_force_rel_error": ToleranceSpec(abs_tol=1e-8, rel_tol=0.0, rationale="Clamped reaction recovery multiplies roundoff by EI/h^3 (~1.75e8 N/m); observed 6.4e-12 rel at N=32."),
                "reaction_moment_rel_error": ToleranceSpec(abs_tol=1e-8, rel_tol=0.0, rationale="Same roundoff amplification through h_e * ke ~ EI/h^2."),
                "root_stress_rel_error": ToleranceSpec(abs_tol=1.5e-4, rel_tol=0.0, rationale="Analytical bound h^2/(24)*(qL^2/2)/M0 = 1.282e-4 at N=32; 1.5e-4 bound + O(h^2) order gate."),
            },
            error_metric="relative error vs exact Euler-Bernoulli closed form",
            applicability="1D Hermite beam N in {2,4,8,16,32}; demonstrates nodal superconvergence vs stress discretization error",
            evaluator_key="beam_static_errors",
            refinement=RefinementStudy(
                control_field="element_count",
                levels=(2, 4, 8, 16, 32),
                error_keys=("root_stress_rel_error",),
                expected_order=(1.9, 2.1),
                h_unit="normalized h/L = 1/N",
                order_rationale="C1 cubic Hermite reproduces w''' at O(h) and nodal curvature w'' at O(h^2); under constant UDL w''''=q/EI the exact nodal curvature defect is h^2 q/(24 M_root).",
            ),
        ),
        # ── MEC-03 Spring & spring-mass-damper ──
        BenchmarkCase(
            benchmark_id="MEC-03-SPRING-PARALLEL-SI-MIXED-UNITS",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="mechanism.spring.linear",
            title="Parallel springs (1 kN/m + 2000 N/m) compressed 10 mm",
            domain="linear_statics",
            exact_inputs={
                "arrangement": "parallel",
                "stiffnesses": [{"value": 1.0, "unit": "kN/m"}, 2000.0],
                "displacement": {"value": -10.0, "unit": "mm"},
            },
            references=(
                ReferenceValue("equivalent_stiffness", 3000.0, "N/m", "exact_rational", "k_eq = k1 + k2"),
                ReferenceValue("force", -30.0, "N", "exact_rational", "F = k_eq * x"),
                ReferenceValue("strain_energy", 0.15, "J", "exact_rational", "U = 0.5 k x^2"),
            ),
            tolerances={k: ROUND_TOL for k in ("equivalent_stiffness", "force", "strain_energy")},
            error_metric="|observed - reference| after canonical SI conversion",
            applicability="Tests WP4 unit normalization (kN/m -> N/m, mm -> m) alongside Hooke's law",
        ),
        BenchmarkCase(
            benchmark_id="MEC-03-SPRING-MASS-RK4-REFINEMENT",
            version="1.0.0",
            tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            solver_id="dynamics.spring_mass.rk4",
            title="Underdamped spring-mass-damper RK4 time-step refinement vs exact LTI solution",
            domain="rigid_body",
            exact_inputs={
                "mass": 1.5, "stiffness": 800.0, "damping": 3.0,
                "initial_displacement": 0.04, "initial_velocity": -0.2, "duration": 1.0,
            },
            references=(
                ReferenceValue("displacement_error", 0.0, "m", "closed_form", f"Exact x(1) = {_SM_X1!r} m via exp(-zeta wn t)(A cos wd t + B sin wd t)"),
                ReferenceValue("velocity_error", 0.0, "m/s", "closed_form", f"Exact v(1) = {_SM_V1!r} m/s"),
            ),
            tolerances={
                "displacement_error": ToleranceSpec(abs_tol=3e-9, rel_tol=0.0, rationale="RK4 O(dt^4) truncation at dt=1.25e-3 s is 1.982e-9 m (Observed); 3e-9 m bound + order gate."),
                "velocity_error": ToleranceSpec(abs_tol=1.5e-7, rel_tol=0.0, rationale="Velocity scales by wn ~ 23.09 s^-1; observed 9.16e-8 m/s at finest dt."),
            },
            error_metric="|x_RK4(T) - x_exact_LTI(T)|",
            applicability="zeta = 0.0707, wn = 23.094 rad/s, wn*dt <= 0.231",
            evaluator_key="spring_mass_errors",
            refinement=RefinementStudy(
                control_field="time_step",
                levels=(0.01, 0.005, 0.0025, 0.00125),
                error_keys=("displacement_error",),
                expected_order=(3.7, 4.3),
                h_unit="s",
                order_rationale="Classical explicit RK4 has local truncation error O(dt^5) and global error O(dt^4) for smooth LTI ODE.",
            ),
        ),
        # ── MEC-04 Free fall & pendulum ──
        BenchmarkCase(
            benchmark_id="MEC-04-FREEFALL-RK4-EXACT",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="dynamics.free_fall.rk4",
            title="Projectile vertical motion with initial upward velocity under standard gravity",
            domain="rigid_body",
            exact_inputs={"initial_position": 100.0, "initial_velocity": 3.0, "acceleration": -9.80665, "duration": 2.5, "time_step": 0.05},
            references=(
                ReferenceValue("final_position", 76.85421875, "m", "exact_rational", "y0 + v0*T + 0.5*a*T^2 = 100 + 7.5 - 30.64578125"),
                ReferenceValue("final_velocity", -21.516625, "m/s", "exact_rational", "v0 + a*T = 3 - 24.516625"),
            ),
            tolerances={
                "final_position": ToleranceSpec(abs_tol=1e-11, rel_tol=0.0, rationale="RK4 integrates quadratic position and linear velocity exactly up to ~50-step float accumulation (~1e-13 m)."),
                "final_velocity": ToleranceSpec(abs_tol=1e-12, rel_tol=0.0, rationale="50 float additions of a*dt accumulate < 50 ulp ~ 2e-13 m/s."),
            },
            error_metric="|integrated - closed_form|",
            applicability="Constant acceleration point mass",
        ),
        BenchmarkCase(
            benchmark_id="MEC-04-FREEFALL-SIE-REFINEMENT",
            version="1.0.0",
            tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            solver_id="dynamics.free_fall.semi_implicit_euler",
            title="Semi-implicit Euler (existing RigidBody family) 1st-order position convergence",
            domain="rigid_body",
            exact_inputs={"initial_position": 50.0, "initial_velocity": 2.0, "acceleration": -9.80665, "duration": 1.5},
            references=(
                ReferenceValue("position_error", 0.0, "m", "closed_form", "Exact SIE global position defect = 0.5*|a|*dt*T"),
                ReferenceValue("velocity_error", 0.0, "m/s", "closed_form", "SIE velocity update v_{n+1} = v_n + a*dt is exact for constant acceleration"),
            ),
            tolerances={
                "position_error": ToleranceSpec(abs_tol=0.037, rel_tol=0.0, rationale="Exact truncation defect at dt=0.005 s is 0.0367749 m; NOT zero — proves 1st-order behavior."),
                "velocity_error": ToleranceSpec(abs_tol=1e-12, rel_tol=0.0, rationale="Constant-acceleration velocity sum over 300 steps accumulates < 1e-13 m/s roundoff."),
            },
            error_metric="|y_SIE(T) - (y0 + v0*T + 0.5*a*T^2)|",
            applicability="Honest O(dt) characterization; must never be labeled RK4 in UI or docs",
            evaluator_key="free_fall_errors",
            refinement=RefinementStudy(
                control_field="time_step",
                levels=(0.04, 0.02, 0.01, 0.005),
                error_keys=("position_error",),
                expected_order=(0.95, 1.05),
                h_unit="s",
                order_rationale="Semi-implicit (symplectic) Euler has O(dt) global position error while conserving a shadow Hamiltonian; velocity for constant a is exact.",
            ),
        ),
        BenchmarkCase(
            benchmark_id="MEC-04-PENDULUM-ELLIPTIC-PERIOD-RETURN",
            version="1.0.0",
            tier=ValidationTier.REFERENCE_BENCHMARK,
            solver_id="dynamics.pendulum.rk4",
            title="Nonlinear pendulum integrated over exact AGM elliptic period returns to initial amplitude",
            domain="rigid_body",
            exact_inputs={
                "__target_period__": 2.021879548130386,
                "length": 1.0,
                "gravity": 9.80665,
                "initial_angle": 0.35,
                "initial_angular_velocity": 0.0,
            },
            references=(
                ReferenceValue("elliptic_period_ref", 2.021879548130386, "s", "decimal50", "T = 4 sqrt(L/g) K(sin^2(th0/2)) via 50-digit arithmetic-geometric mean (informational ref)"),
                ReferenceValue("period_return_angle_error", 0.0, "rad", "closed_form", "Periodic conservative orbit returns to th0=0.35 after exact K(k) period"),
                ReferenceValue("series_period", 2.0218795402110237, "s", "closed_form", "6th-order amplitude series T0*(1 + a^2/16 + 11a^4/3072 + 173a^6/737280)"),
                ReferenceValue("series_vs_elliptic_rel_gap", 3.9177196e-09, "-", "decimal50", "O(a^8) series truncation residual (informational + upper-bounded)"),
                ReferenceValue("energy_drift", 0.0, "J", "closed_form", "Max |E(t)-E(0)| over full period"),
            ),
            tolerances={
                "period_return_angle_error": ToleranceSpec(abs_tol=2e-11, rel_tol=0.0, rationale="N=800 RK4 steps over exact period gives 4.60e-13 rad (Observed); 2e-11 rad allows >40x roundoff/platform margin."),
                "series_period": ToleranceSpec(abs_tol=1e-13, rel_tol=1e-13, rationale="Direct polynomial evaluation in float64."),
                "series_vs_elliptic_rel_gap": ToleranceSpec(abs_tol=1e-8, rel_tol=0.0, rationale="Documents 3.92e-9 (3.9 ppm) series truncation at 0.35 rad; must stay below 1e-8."),
                "energy_drift": ToleranceSpec(abs_tol=1e-9, rel_tol=0.0, rationale="RK4 secular energy drift over 800 steps < 2e-10 J/kg (Observed)."),
            },
            error_metric="|theta(T_exact) - theta_0| and series-vs-elliptic gap",
            applicability="Zero initial angular velocity, th0 = 0.35 rad (~20 deg); N<=800 avoids float64 roundoff floor at ~1e-14 rad",
            evaluator_key="pendulum_period_return",
            refinement=RefinementStudy(
                control_field="__duration_over_steps__",
                levels=(50, 100, 200, 400, 800),
                error_keys=("period_return_angle_error",),
                expected_order=(4.8, 5.2),
                h_unit="normalized dt/T = 1/N",
                order_rationale="Observed O(dt^5) superconvergence at the symmetric turning point (theta'=0): time-reversible RK4's O(dt^4) phase-shift term cancels in theta(T)-theta0 (measured p=4.998..5.000 over 4 doublings); generic non-turning times are O(dt^4).",
            ),
        ),
        BenchmarkCase(
            benchmark_id="MEC-04-PENDULUM-RK4-STATE-REFINEMENT",
            version="1.0.0",
            tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            solver_id="dynamics.pendulum.rk4",
            title="Nonlinear pendulum state at T=2.0 s vs independent DOP853 + Richardson reference",
            domain="rigid_body",
            exact_inputs={"length": 1.0, "gravity": 9.80665, "initial_angle": 0.35, "duration": 2.0},
            references=(
                ReferenceValue("final_angle_ref", 0.3491954140069435, "rad", "independent_numerical", "SciPy DOP853 (rtol=1e-13, atol=1e-15, max_step=0.05) == Richardson RK4(0.01,0.005) within 1.5e-11 rad"),
                ReferenceValue("final_angle", 0.3491954140069435, "rad", "independent_numerical", "Same independent trajectory reference"),
                ReferenceValue("angle_error", 0.0, "rad", "independent_numerical", "|theta_RK4(2.0) - theta_ref|"),
                ReferenceValue("energy_drift", 0.0, "J", "closed_form", "Specific mechanical energy drift"),
            ),
            tolerances={
                "final_angle": ToleranceSpec(abs_tol=1e-11, rel_tol=0.0, rationale="Finest dt=0.0025 RK4 vs DOP853 error is 4.81e-12 rad (Observed); 1e-11 rad gives 2x margin."),
                "angle_error": ToleranceSpec(abs_tol=1e-11, rel_tol=0.0, rationale="Same finest-level RK4 truncation bound (4.81e-12 rad at dt=0.0025)."),
                "energy_drift": ToleranceSpec(abs_tol=1e-10, rel_tol=0.0, rationale="dt=0.0025 energy drift ~ 3.2e-12 J/kg (Observed 5.2e-11 at dt=0.005)."),
            },
            error_metric="|theta_RK4(T=2.0) - theta_DOP853_Richardson|",
            applicability="dt in {0.02, 0.01, 0.005, 0.0025} s; order gated on dt<=0.01 (asymptotic regime)",
            evaluator_key="pendulum_state_error",
            refinement=RefinementStudy(
                control_field="time_step",
                levels=(0.02, 0.01, 0.005, 0.0025),
                error_keys=("angle_error",),
                expected_order=(3.9, 4.4),
                h_unit="s",
                asymptotic_start={"angle_error": 1},
                order_rationale="Smooth pendulum ODE away from separatrix obeys RK4 O(dt^4) asymptotic convergence; opposing O(dt^6) term makes coarse-mesh pairwise rates approach 4 from above (4.52 -> 4.36 -> 4.22 -> 4.13), so order gate starts at dt=0.01 s while monotonicity holds across all levels.",
            ),
        ),
        # ── MOD-01 Vibration / Modal (separate capability entry) ──
        BenchmarkCase(
            benchmark_id="MOD-01-CANTILEVER-BLEVINS-PUBLISHED",
            version="1.0.0",
            tier=ValidationTier.REFERENCE_BENCHMARK,
            solver_id="beam.cantilever.fe_modal",
            title="Published Blevins Table 8.1 cantilever root vs consistent-mass FE (N=16)",
            domain="modal",
            exact_inputs={"length": 1.0, "width": 0.05, "height": 0.02, "youngs_modulus": 210e9, "density": 7850.0, "element_count": 16, "num_modes": 3},
            references=(
                ReferenceValue("exact_first_frequency", _BLEVINS_F1, "Hz", "published_table", "Blevins (1979) Table 8.1: beta1*L = 1.875104068711961 (also matched by 50-digit Decimal root)"),
                ReferenceValue("first_frequency", _BLEVINS_F1, "Hz", "published_table", "FE N=16 overestimates exact f1 by 1.306e-7 rel (variational upper bound)"),
            ),
            tolerances={
                "exact_first_frequency": ToleranceSpec(abs_tol=1e-12, rel_tol=1e-13, rationale="Closed-form root Newton solve converges to < 1e-15 rel against published 15-digit Blevins constant."),
                "first_frequency": ToleranceSpec(abs_tol=1e-9, rel_tol=1.5e-7, rationale="Declared N=16 mesh discretization error is 1.306e-7 rel; gate ensures mesh resolution is honored."),
            },
            error_metric="|f_FE - f_Blevins| / f_Blevins",
            applicability="Undamped uniform EB cantilever; damping ratio is NOT predicted",
        ),
        BenchmarkCase(
            benchmark_id="MOD-01-CANTILEVER-FE-REFINEMENT",
            version="1.0.0",
            tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            solver_id="beam.cantilever.fe_modal",
            title="Consistent-mass Hermite FE modal mesh refinement (modes 1 & 2)",
            domain="modal",
            exact_inputs={"length": 1.0, "width": 0.05, "height": 0.02, "youngs_modulus": 210e9, "density": 7850.0, "num_modes": 2},
            references=(
                ReferenceValue("blevins_f1", _BLEVINS_F1, "Hz", "published_table", "Blevins Table 8.1 exact f1"),
                ReferenceValue("mode1_rel_error", 0.0, "-", "published_table", "(f1_FE - f1_exact)/f1_exact"),
                ReferenceValue("mode2_rel_error", 0.0, "-", "published_table", "(f2_FE - f2_exact)/f2_exact, beta2*L = 4.694091132974175"),
                ReferenceValue("exact_f1_root_error", 0.0, "-", "published_table", "Root solver accuracy vs Blevins"),
            ),
            tolerances={
                "mode1_rel_error": ToleranceSpec(abs_tol=7e-9, rel_tol=0.0, rationale="At N=32 consistent-mass O(h^4) error is 6.014e-9 (Observed); 7e-9 bound + order gate."),
                "mode2_rel_error": ToleranceSpec(abs_tol=4e-7, rel_tol=0.0, rationale="At N=32 mode-2 error is 3.209e-7 (Observed); 4e-7 bound + asymptotic order gate."),
                "exact_f1_root_error": ToleranceSpec(abs_tol=1e-13, rel_tol=0.0, rationale="Newton root evaluation roundoff only."),
            },
            error_metric="relative frequency error vs exact EB characteristic roots",
            applicability="N in {4,8,16,32}; mode 2 order gated on N=8..32 (coarse N=4 is pre-asymptotic)",
            evaluator_key="modal_errors",
            refinement=RefinementStudy(
                control_field="element_count",
                levels=(4, 8, 16, 32),
                error_keys=("mode1_rel_error", "mode2_rel_error"),
                expected_order=(3.7, 4.6),
                h_unit="normalized h/L = 1/N",
                asymptotic_start={"mode2_rel_error": 1},
                order_rationale="Consistent-mass Hermite beam eigenvalues converge from above at O(h^4); finite-N O(h^6) terms yield transient pairwise p up to ~4.44 for mode 1 (approaching 4.0 as N->inf) and pre-asymptotic p~2.86 at N=4 for mode 2.",
            ),
        ),
        # ── ELEC-01 Kirchhoff circuits ──
        BenchmarkCase(
            benchmark_id="ELEC-01-VOLTAGE-DIVIDER-SPICE-SIGN",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="electrical.mna.dc",
            title="12 V source with 1 kOhm / 2 kOhm series divider (SPICE source-current sign & power balance)",
            domain="electrical",
            exact_inputs={
                "components": [
                    {"name": "V1", "type": "voltage_source", "node1": 1, "node2": 0, "value": 12.0},
                    {"name": "R1", "type": "resistor", "node1": 1, "node2": 2, "value": {"value": 1.0, "unit": "kohm"}},
                    {"name": "R2", "type": "resistor", "node1": 2, "node2": 0, "value": 2000.0},
                ]
            },
            references=(
                ReferenceValue("node_2_voltage", 8.0, "V", "exact_rational", "V2 = 12 * 2000/(1000+2000)"),
                ReferenceValue("v1_branch_current", -0.004, "A", "exact_rational", "SPICE passive sign convention: i(V1) flows + to - inside source; delivering 48 mW -> -4 mA"),
                ReferenceValue("resistor_dissipation", 0.048, "W", "exact_rational", "I^2 (R1+R2) = (4 mA)^2 * 3 kOhm"),
                ReferenceValue("kcl_residual", 0.0, "A", "closed_form", "Post-solved branch KCL at every non-ground node"),
            ),
            tolerances={
                "node_2_voltage": ROUND_TOL,
                "v1_branch_current": ROUND_TOL,
                "resistor_dissipation": ROUND_TOL,
                "kcl_residual": ToleranceSpec(abs_tol=1e-15, rel_tol=0.0, rationale="2x2 float LU on 3 unknowns yields ~1e-19 A residual; 1e-15 A is 1000x margin."),
            },
            error_metric="|observed - reference|",
            applicability="Lumped linear DC resistive network; tests kohm unit conversion",
            evaluator_key="voltage_divider",
        ),
        BenchmarkCase(
            benchmark_id="ELEC-01-WHEATSTONE-THEVENIN",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="electrical.mna.dc",
            title="Unbalanced Wheatstone bridge verified by independent Thevenin equivalent",
            domain="electrical",
            exact_inputs={
                "components": [
                    {"name": "V1", "type": "voltage_source", "node1": 1, "node2": 0, "value": 10.0},
                    {"name": "R1", "type": "resistor", "node1": 1, "node2": 2, "value": 100.0},
                    {"name": "R2", "type": "resistor", "node1": 2, "node2": 0, "value": 200.0},
                    {"name": "R3", "type": "resistor", "node1": 1, "node2": 3, "value": 300.0},
                    {"name": "R4", "type": "resistor", "node1": 3, "node2": 0, "value": 100.0},
                    {"name": "Rg", "type": "resistor", "node1": 2, "node2": 3, "value": 500.0},
                ]
            },
            references=(
                ReferenceValue("bridge_voltage", 250.0 / 77.0, "V", "exact_rational", "V_th = 25/6 V, R_th = 425/3 Ohm -> V_g = V_th*Rg/(R_th+Rg) = 250/77 V"),
                ReferenceValue("kcl_residual", 0.0, "A", "closed_form", "Independent branch-current KCL residual"),
            ),
            tolerances={
                "bridge_voltage": ROUND_TOL,
                "kcl_residual": ToleranceSpec(abs_tol=1e-15, rel_tol=0.0, rationale="Well-conditioned 4-DOF MNA LU roundoff ~ 1e-17 A."),
            },
            error_metric="|(V2 - V3)_MNA - V_g_Thevenin|",
            applicability="Coupled multi-loop network without grounded midpoint (tests full nodal coupling)",
            evaluator_key="wheatstone_bridge",
        ),
        # ── THM-01 Steady conduction & fin ──
        BenchmarkCase(
            benchmark_id="THM-01-PLANE-WALL-SERIES-RESISTANCE",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="thermal.conduction_1d.steady_fv",
            title="1D slab with fixed hot face and convective cold face (series thermal resistance)",
            domain="thermal",
            exact_inputs={
                "length": 0.1, "area": 0.01, "conductivity": 50.0, "element_count": 40,
                "left_bc": {"type": "dirichlet", "temperature": {"value": 100.0, "unit": "degC"}},
                "right_bc": {"type": "convection", "h": 20.0, "fluid_temperature": {"value": 20.0, "unit": "degC"}},
            },
            references=(
                ReferenceValue("left_heat_in", 80.0 / 5.2, "W", "exact_rational", "Q = A dT / (L/k + 1/h) = 0.01*80/(0.002 + 0.05) = 15.384615... W INTO domain at hot face"),
                ReferenceValue("right_heat_in", -80.0 / 5.2, "W", "exact_rational", "Signed heat INTO domain at cold face = -Q (heat rejected to 293.15 K fluid); sum = 0"),
                ReferenceValue("min_temperature", 370.0730769230769, "K", "exact_rational", "T_cold = 293.15 + Q/(h*A) = 293.15 + 15.384615/(0.2) = 370.073077 K"),
            ),
            tolerances={
                "left_heat_in": ToleranceSpec(abs_tol=1e-9, rel_tol=1e-11, rationale="Exact nodal linear profile; Thomas tridiagonal roundoff over 41 nodes ~ 1e-12 W."),
                "right_heat_in": ToleranceSpec(abs_tol=1e-9, rel_tol=1e-11, rationale="Same linear-profile exactness."),
                "min_temperature": ToleranceSpec(abs_tol=1e-10, rel_tol=0.0, rationale="Nodal FV is exact for linear steady conduction without source/side loss."),
            },
            error_metric="|observed - reference| (affine degC -> K conversion verified)",
            applicability="Constant k, zero generation, zero side convection",
        ),
        BenchmarkCase(
            benchmark_id="THM-01-FIN-INCROPERA-REFINEMENT",
            version="1.0.0",
            tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            solver_id="thermal.conduction_1d.steady_fv",
            title="Circular pin fin with insulated tip (Incropera Table 3.4 Case B) mesh refinement",
            domain="thermal",
            exact_inputs={
                "length": 0.1,
                "area": math.pi * 0.004 ** 2 / 4.0,
                "perimeter": math.pi * 0.004,
                "conductivity": 200.0,
                "side_convection_coeff": 25.0,
                "ambient_temperature": 293.15,
                "left_bc": {"type": "dirichlet", "temperature": 373.15},
                "right_bc": {"type": "adiabatic"},
            },
            references=(
                ReferenceValue("left_heat_in_ref", 1.8138273669361665, "W", "decimal50", "Incropera Table 3.4 Case B: q_f = sqrt(h P k A) * theta_b * tanh(mL), mL = 1.118034"),
                ReferenceValue("profile_linf_error", 0.0, "K", "decimal50", "max_i |T_FV(x_i) - T_exact_fin(x_i)|; midpoint exact T = 347.98497186525153 K"),
                ReferenceValue("base_heat_error", 0.0, "W", "decimal50", "|Q_left_FV - q_f_exact|"),
                ReferenceValue("left_heat_in", 1.8138273669361665, "W", "decimal50", "Finest-level recovered base heat input"),
            ),
            tolerances={
                "profile_linf_error": ToleranceSpec(abs_tol=1e-4, rel_tol=0.0, rationale="At N=160, 2nd-order FV L_inf error is 8.673e-5 K (Observed); 1e-4 K bound + O(h^2) order gate."),
                "base_heat_error": ToleranceSpec(abs_tol=1.1e-5, rel_tol=0.0, rationale="At N=160, half-cell Fourier base-flux recovery error is 9.286e-6 W (Observed)."),
                "left_heat_in": ToleranceSpec(abs_tol=1.1e-5, rel_tol=0.0, rationale="Matches base_heat_error discretization bound."),
            },
            error_metric="L_inf nodal temperature error (K) and base heat rate error (W)",
            applicability="Biot h*(A/P)/k = 25*0.001/200 = 1.25e-4 << 1 (1D fin assumption valid); mL = 1.118",
            evaluator_key="fin_profile_and_heat",
            refinement=RefinementStudy(
                control_field="element_count",
                levels=(10, 20, 40, 80, 160),
                error_keys=("profile_linf_error", "base_heat_error"),
                expected_order=(1.9, 2.1),
                h_unit="normalized dx/L = 1/N",
                order_rationale="Node-centered conservative FV with half-cell boundary volumes is 2nd-order accurate for smooth m^2 fin ODE and boundary flux recovery.",
            ),
        ),
        # ── FLU-01 Pipe pressure loss ──
        BenchmarkCase(
            benchmark_id="FLU-01-POISEUILLE-LAMINAR-EXACT",
            version="1.0.0",
            tier=ValidationTier.ANALYTICAL_BENCHMARK,
            solver_id="fluids.pipe.darcy_weisbach",
            title="Laminar water flow in 10 mm circular tube (exact Hagen-Poiseuille Navier-Stokes)",
            domain="fluids",
            exact_inputs={"length": 2.0, "diameter": 0.01, "volumetric_flow": 1e-5, "density": 998.2, "dynamic_viscosity": 1.002e-3},
            references=(
                ReferenceValue("pressure_drop", 128.0 * 1.002e-3 * 2.0 * 1e-5 / (math.pi * 0.01 ** 4), "Pa", "closed_form", "Exact laminar Navier-Stokes: dp = 128 mu L Q / (pi D^4)"),
                ReferenceValue("darcy_friction_factor", 64.0 / (4.0 * 998.2 * 1e-5 / (math.pi * 0.01 * 1.002e-3)), "-", "closed_form", "f_D = 64 / Re"),
            ),
            tolerances={k: ROUND_TOL for k in ("pressure_drop", "darcy_friction_factor")},
            error_metric="|observed - reference|",
            applicability="Re = 1271.9 < 2300 (fully developed laminar, entrance length ~ 0.05 Re D = 0.64 m < L=2 m)",
        ),
        BenchmarkCase(
            benchmark_id="FLU-01-COLEBROOK-DECIMAL50-SMOOTH-RE1E5",
            version="1.0.0",
            tier=ValidationTier.REFERENCE_BENCHMARK,
            solver_id="fluids.pipe.darcy_weisbach",
            title="Smooth turbulent pipe at Re = 1e5 vs 50-digit Colebrook-White root",
            domain="fluids",
            exact_inputs={
                "length": 10.0, "diameter": 0.05,
                "volumetric_flow": 1e5 * 1e-3 * math.pi * 0.05 / (4.0 * 1000.0),
                "density": 1000.0, "dynamic_viscosity": 1e-3, "roughness": 0.0,
                "turbulent_correlation": "colebrook",
            },
            references=(
                ReferenceValue("reynolds_number", 100000.0, "-", "exact_rational", "Re = 4 rho Q / (pi D mu)"),
                ReferenceValue("darcy_friction_factor", 0.017989773084273838, "-", "decimal50_root", "Colebrook (1939) / Nikuradse smooth turbulent regime: 50-digit Decimal Newton root"),
            ),
            tolerances={
                "reynolds_number": ROUND_TOL,
                "darcy_friction_factor": ToleranceSpec(abs_tol=1e-13, rel_tol=1e-12, rationale="Bracketed Newton algebraic residual < 1e-13 on x=1/sqrt(f) -> ~1e-14 on f_D; distinct from ~5-10% empirical physical scatter."),
            },
            error_metric="|f_D_solver - f_D_decimal50|",
            applicability="Algebraic verification of implicit correlation root only; physical correlation accuracy ~ +/-5%",
        ),
        BenchmarkCase(
            benchmark_id="FLU-01-COLEBROOK-DECIMAL50-ROUGH-RE1E6",
            version="1.0.0",
            tier=ValidationTier.REFERENCE_BENCHMARK,
            solver_id="fluids.pipe.darcy_weisbach",
            title="Rough turbulent pipe Re = 1e6, eps/D = 1e-3 vs 50-digit Colebrook-White root",
            domain="fluids",
            exact_inputs={
                "length": 50.0, "diameter": 0.1,
                "volumetric_flow": 1e6 * 1e-3 * math.pi * 0.1 / (4.0 * 1000.0),
                "density": 1000.0, "dynamic_viscosity": 1e-3, "roughness": 1e-4,
                "turbulent_correlation": "colebrook",
            },
            references=(
                ReferenceValue("reynolds_number", 1000000.0, "-", "exact_rational", "Re = 4 rho Q / (pi D mu)"),
                ReferenceValue("darcy_friction_factor", 0.019943465840476866, "-", "decimal50_root", "Colebrook-White rough-pipe root (Haaland init vs 50-digit Decimal root)"),
            ),
            tolerances={
                "reynolds_number": ROUND_TOL,
                "darcy_friction_factor": ToleranceSpec(abs_tol=1e-13, rel_tol=1e-12, rationale="Verifies Haaland+Newton converges to true Colebrook root (explicit Haaland alone differs by ~1e-3 rel)."),
            },
            error_metric="|f_D_solver - f_D_decimal50|",
            applicability="Fully rough/transitionally rough turbulent regime eps/D = 0.001",
        ),
        BenchmarkCase(
            benchmark_id="FLU-01-BLASIUS-RANGE-RE1E4",
            version="1.0.0",
            tier=ValidationTier.REFERENCE_BENCHMARK,
            solver_id="fluids.pipe.darcy_weisbach",
            title="Blasius smooth-pipe correlation at Re = 1e4 (range-checked empirical fit)",
            domain="fluids",
            exact_inputs={
                "length": 5.0, "diameter": 0.025,
                "volumetric_flow": 1e4 * 1.002e-3 * math.pi * 0.025 / (4.0 * 998.2),
                "density": 998.2, "dynamic_viscosity": 1.002e-3, "roughness": 0.0,
                "turbulent_correlation": "blasius",
            },
            references=(
                ReferenceValue("reynolds_number", 10000.0, "-", "exact_rational", "Re = 4 rho Q / (pi D mu)"),
                ReferenceValue("darcy_friction_factor", 0.03164, "-", "published_table", "Blasius (1913): f_D = 0.3164 Re^-0.25 = 0.03164 exactly at Re=1e4"),
            ),
            tolerances={
                "reynolds_number": ROUND_TOL,
                "darcy_friction_factor": ToleranceSpec(abs_tol=1e-13, rel_tol=1e-12, rationale="Direct power evaluation; solver also emits warning quantifying +2.45% Blasius-vs-Colebrook discrepancy."),
            },
            error_metric="|f_D - 0.3164 Re^-0.25|",
            applicability="Smooth pipe 4000 < Re <= 1e5 only",
        ),
    ]
    ids = [c.benchmark_id for c in cases]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Duplicate benchmark IDs in fixtures")
    return cases
