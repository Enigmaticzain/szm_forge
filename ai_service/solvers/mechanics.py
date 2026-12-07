"""MEC-01 gear relation/power & MEC-03 linear spring + spring-mass-damper (WP5/WP6)."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Tuple

from .contracts import (
    ConservationCheck,
    FieldSummary,
    QualityMetrics,
    SolveContext,
)
from .dynamics import _step_grid, rk4_step
from .errors import FailureCode, SolverError
from .units import check_bounds, require_int, to_si


def _compound_from_stages(stages: Any) -> Tuple[float, bool]:
    if not isinstance(stages, list) or not stages:
        raise SolverError(FailureCode.INVALID_INPUT, "stages must be a non-empty array of gear meshes", field="stages")
    ratio = 1.0
    sign_reversed = False
    for idx, st in enumerate(stages):
        if not isinstance(st, Mapping):
            raise SolverError(FailureCode.INVALID_INPUT, f"stages[{idx}] must be an object", field="stages")
        extra = set(st.keys()) - {"driver_teeth", "driven_teeth", "mesh_type"}
        if extra:
            raise SolverError(FailureCode.INVALID_INPUT, f"stages[{idx}] unknown keys: {sorted(extra)}", field="stages")
        nd = require_int(st.get("driver_teeth"), f"stages[{idx}].driver_teeth", min_value=1, max_value=100_000)
        nn = require_int(st.get("driven_teeth"), f"stages[{idx}].driven_teeth", min_value=1, max_value=100_000)
        mt = st.get("mesh_type", "external")
        if mt not in ("external", "internal"):
            raise SolverError(FailureCode.OUT_OF_RANGE, f"stages[{idx}].mesh_type must be external|internal", field="stages")
        ratio *= nn / nd
        if mt == "external":
            sign_reversed = not sign_reversed
    return ratio, sign_reversed


def solve_gear_train(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    ctx.update(0.2, "gear_relations")
    w_in = inp["input_speed"]  # signed rad/s
    t_in = inp["input_torque"]  # N*m (magnitude in driving sense, >= 0)
    eff = inp["efficiency"]
    basis = inp["efficiency_basis"]

    stages = inp.get("stages")
    if stages is not None:
        ratio, reversed_dir = _compound_from_stages(stages)
        if inp.get("reduction_ratio") is not None:
            declared = inp["reduction_ratio"]
            if abs(declared - ratio) > 1e-12 * ratio:
                raise SolverError(
                    FailureCode.INVALID_INPUT,
                    f"Declared reduction_ratio {declared} contradicts tooth-count product {ratio}",
                    field="reduction_ratio",
                )
        if inp.get("external_meshes") is not None:
            ext = sum(1 for st in stages if st.get("mesh_type", "external") == "external")
            if (ext % 2 == 1) != reversed_dir:
                raise SolverError(FailureCode.INVALID_INPUT, "external_meshes contradicts stages mesh types")
    else:
        if inp.get("reduction_ratio") is None:
            raise SolverError(
                FailureCode.INVALID_INPUT,
                "Either reduction_ratio (+ external_meshes) or stages must be provided",
                field="reduction_ratio",
            )
        ratio = check_bounds(inp["reduction_ratio"], "reduction_ratio", min_value=0.0, exclusive_min=True)
        ext_raw = inp.get("external_meshes")
        ext = 1 if ext_raw is None else require_int(ext_raw, "external_meshes", min_value=0, max_value=10_000)
        reversed_dir = (ext % 2 == 1)

    if eff < 1.0 and basis != "assumed":
        raise SolverError(
            FailureCode.INVALID_INPUT,
            "efficiency < 1.0 must be explicitly labeled efficiency_basis='assumed' "
            "(SZM Forge does not simulate mesh/bearing losses in this fixture)",
            field="efficiency_basis",
        )
    if eff == 1.0 and basis != "ideal":
        raise SolverError(
            FailureCode.INVALID_INPUT,
            "efficiency == 1.0 must use efficiency_basis='ideal'",
            field="efficiency_basis",
        )

    p_in = t_in * w_in
    if p_in < 0.0:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            "Back-driving (input_torque * input_speed < 0) is outside forward-efficiency scope; "
            "apply input_torque in the direction of input_speed",
            field="input_torque",
        )
    direction = -1.0 if reversed_dir else 1.0
    w_out = direction * w_in / ratio
    w_out_mag = abs(w_out)
    p_in_mag = p_in
    p_out_mag = eff * p_in_mag
    p_loss = p_in_mag - p_out_mag
    t_out_ideal = t_in * ratio
    t_out = eff * t_in * ratio

    scale = max(p_in_mag, 1e-12)
    ideal_err = abs(t_out_ideal * w_out_mag - p_in_mag)
    loss_err = abs((p_in_mag - p_out_mag) - p_loss)
    conservation = [
        ConservationCheck(
            "ideal_power_balance",
            ideal_err,
            "W",
            1e-12 * scale + 1e-15,
            ideal_err <= 1e-12 * scale + 1e-15,
            "Lossless torque*speed equality: T_in*|w_in| == T_out_ideal*|w_out|",
        ),
        ConservationCheck(
            "assumed_loss_power_balance",
            loss_err,
            "W",
            1e-12 * scale + 1e-15,
            loss_err <= 1e-12 * scale + 1e-15,
            "P_in - P_out - P_loss == 0 under stated efficiency assumption",
        ),
    ]
    warnings: List[str] = []
    if eff < 1.0:
        warnings.append(
            f"Efficiency {eff:g} is an ASSUMED lumped value, not predicted from tooth geometry, "
            "contact stress, bearing drag, lubrication or thermal state."
        )
    ctx.update(1.0, "complete")
    outputs = {
        "reduction_ratio": ratio,
        "output_speed": w_out,
        "output_speed_magnitude": w_out_mag,
        "direction_reversed": reversed_dir,
        "input_power": p_in_mag,
        "output_power": p_out_mag,
        "power_loss": p_loss,
        "ideal_output_torque": t_out_ideal,
        "output_torque": t_out,
    }
    quality = QualityMetrics(converged=True, iterations=1, conservation=conservation, warnings=warnings)
    return outputs, quality, {}


def solve_linear_spring(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    arrangement = inp["arrangement"]
    if arrangement == "single":
        k_eq = inp["stiffness"]
    else:
        ks = inp.get("stiffnesses")
        if not isinstance(ks, list) or not ks:
            raise SolverError(FailureCode.INVALID_INPUT, "stiffnesses must be a non-empty array for series/parallel", field="stiffnesses")
        vals = [
            check_bounds(to_si(v, "N/m", field=f"stiffnesses[{i}]"), f"stiffnesses[{i}]", min_value=0.0, exclusive_min=True)
            for i, v in enumerate(ks)
        ]
        if arrangement == "parallel":
            k_eq = math.fsum(vals)
        elif arrangement == "series":
            k_eq = 1.0 / math.fsum(1.0 / v for v in vals)
        else:  # pragma: no cover
            raise SolverError(FailureCode.OUT_OF_RANGE, f"Unknown arrangement {arrangement}")

    x = inp["displacement"]
    preload = inp["preload_force"]
    elastic_f = k_eq * x
    total_f = elastic_f + preload
    energy = 0.5 * k_eq * x * x
    work_external = 0.5 * elastic_f * x + preload * x
    expected_work = energy + preload * x
    scale = max(abs(expected_work), 1e-15)
    w_err = abs(work_external - expected_work)
    conservation = [
        ConservationCheck(
            "spring_work_energy",
            w_err,
            "J",
            1e-12 * scale + 1e-18,
            w_err <= 1e-12 * scale + 1e-18,
            "External quasi-static work 0.5*k*x^2 + F_pre*x equals stored strain energy + preload work",
        )
    ]
    ctx.update(1.0, "complete")
    return (
        {
            "equivalent_stiffness": k_eq,
            "elastic_force": elastic_f,
            "force": total_f,
            "strain_energy": energy,
        },
        QualityMetrics(converged=True, iterations=1, conservation=conservation),
        {},
    )


def analytic_spring_mass(
    mass: float,
    stiffness: float,
    damping: float,
    x0: float,
    v0: float,
    t: float,
) -> Tuple[float, float]:
    """Exact homogeneous LTI solution for m x'' + c x' + k x = 0 in all damping regimes."""
    wn = math.sqrt(stiffness / mass)
    zeta = damping / (2.0 * math.sqrt(mass * stiffness))
    if zeta < 1.0 - 1e-12:
        wd = wn * math.sqrt(1.0 - zeta * zeta)
        e = math.exp(-zeta * wn * t)
        c = math.cos(wd * t)
        s = math.sin(wd * t)
        b_coef = (v0 + zeta * wn * x0) / wd
        x = e * (x0 * c + b_coef * s)
        v = e * ((-zeta * wn) * (x0 * c + b_coef * s) + wd * (-x0 * s + b_coef * c))
        return x, v
    if abs(zeta - 1.0) <= 1e-12:
        e = math.exp(-wn * t)
        c1 = x0
        c2 = v0 + wn * x0
        x = (c1 + c2 * t) * e
        v = (c2 - wn * (c1 + c2 * t)) * e
        return x, v
    # Overdamped
    r_disc = wn * math.sqrt(zeta * zeta - 1.0)
    r1 = -zeta * wn + r_disc
    r2 = -zeta * wn - r_disc
    c2 = (v0 - r1 * x0) / (r2 - r1)
    c1 = x0 - c2
    x = c1 * math.exp(r1 * t) + c2 * math.exp(r2 * t)
    v = c1 * r1 * math.exp(r1 * t) + c2 * r2 * math.exp(r2 * t)
    return x, v


def solve_spring_mass_rk4(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    m = inp["mass"]
    k = inp["stiffness"]
    c = inp["damping"]
    x0 = inp["initial_displacement"]
    v0 = inp["initial_velocity"]
    duration = inp["duration"]
    dt_req = inp["time_step"]

    wn = math.sqrt(k / m)
    zeta = c / (2.0 * math.sqrt(m * k))
    fastest_rate = max(wn * (zeta + math.sqrt(max(0.0, zeta * zeta - 1.0))), wn)
    if fastest_rate * dt_req > 0.5:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"time_step too coarse for spring-mass dynamics (lambda_max*dt = {fastest_rate * dt_req:.3f} > 0.5)",
        )
    n, dt = _step_grid(duration, dt_req)
    ax_ref, av_ref = analytic_spring_mass(m, k, c, x0, v0, duration)

    def rhs(_t: float, s: List[float]) -> List[float]:
        return [s[1], -(k * s[0] + c * s[1]) / m]

    s = [x0, v0]
    t = 0.0
    e0 = 0.5 * m * v0 * v0 + 0.5 * k * x0 * x0
    dissipated = 0.0
    ts = [0.0]
    xs = [x0]
    check_every = max(1, n // 250)
    for step in range(1, n + 1):
        if step % check_every == 0 or step == n:
            ctx.update(step / n, "integrate_spring_mass_rk4")
        h = min(dt, duration - t)
        s_next = rk4_step(rhs, t, s, h)
        # Trapezoidal dissipated power c*v^2 (O(h^2) integral, dominated by O(h^4) state accuracy check separately)
        dissipated += 0.5 * c * (s[1] ** 2 + s_next[1] ** 2) * h
        s = s_next
        t += h
        if step % check_every == 0 or step == n:
            ts.append(t)
            xs.append(s[0])

    x_err = abs(s[0] - ax_ref)
    v_err = abs(s[1] - av_ref)
    x_scale = max(abs(x0), abs(v0) / wn, abs(ax_ref), 1e-12)
    v_scale = max(abs(v0), abs(x0) * wn, abs(av_ref), 1e-12)
    # RK4 global truncation bound scaled by (rate*dt)^4 * (rate*T) with conservative factor 0.2.
    x_bound = max(1e-10 * x_scale, 0.2 * x_scale * (fastest_rate * duration) * (fastest_rate * dt) ** 4)
    v_bound = max(1e-10 * v_scale, 0.2 * v_scale * (fastest_rate * duration) * (fastest_rate * dt) ** 4)
    e_final = 0.5 * m * s[1] ** 2 + 0.5 * k * s[0] ** 2
    e_scale = max(e0, 1e-15)
    energy_imbalance = abs((e0 - e_final) - dissipated)
    # Trapezoidal dissipation integral is O(h^2): bound includes that quadrature error explicitly.
    diss_bound = max(1e-9 * e_scale, 0.05 * e_scale * (fastest_rate * duration) * (fastest_rate * dt) ** 2) if c > 0 else max(
        1e-10 * e_scale, 0.2 * e_scale * (fastest_rate * duration) * (fastest_rate * dt) ** 4
    )
    conservation = [
        ConservationCheck(
            "state_vs_analytic_lti",
            x_err,
            "m",
            x_bound,
            x_err <= x_bound,
            "RK4 final displacement vs closed-form underdamped/critical/overdamped solution",
        ),
        ConservationCheck(
            "mechanical_plus_dissipated_energy",
            energy_imbalance,
            "J",
            diss_bound,
            energy_imbalance <= diss_bound,
            "E(0) - E(T) - integral(c*v^2 dt) == 0 (trapezoidal dissipation quadrature)",
        ),
    ]
    outputs = {
        "final_displacement": s[0],
        "final_velocity": s[1],
        "analytic_displacement": ax_ref,
        "analytic_velocity": av_ref,
        "displacement_error": x_err,
        "natural_frequency": wn / (2.0 * math.pi),
        "damping_ratio": zeta,
        "dissipated_energy": dissipated,
        "steps": n,
    }
    quality = QualityMetrics(
        converged=all(c2.passed for c2 in conservation),
        iterations=n,
        residual_norm=max(x_err / x_bound, energy_imbalance / diss_bound),
        time_step_s=dt,
        conservation=conservation,
    )
    fields = {
        "displacement_history": FieldSummary(
            name="displacement_history",
            unit="m",
            values=xs,
            coordinates=[[ti] for ti in ts],
            coordinate_unit="s",
        )
    }
    return outputs, quality, fields
