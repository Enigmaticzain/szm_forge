"""MEC-04 rigid-body / point-mass dynamics: free fall & nonlinear pendulum (WP5/WP6)."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Tuple

from .contracts import (
    ConservationCheck,
    FieldSummary,
    QualityMetrics,
    SolveContext,
)
from .errors import FailureCode, SolverError

STANDARD_GRAVITY_M_S2 = 9.80665  # ISO 80000-3 / BIPM standard gravity g_n
MAX_TIME_STEPS = 500_000


def _step_grid(duration: float, dt: float) -> Tuple[int, float]:
    if dt <= 0.0 or duration <= 0.0:
        raise SolverError(FailureCode.OUT_OF_RANGE, "duration and dt must be > 0")
    n = int(math.ceil(duration / dt - 1e-12))
    if n < 1:
        n = 1
    if n > MAX_TIME_STEPS:
        raise SolverError(
            FailureCode.RESOURCE_LIMIT,
            f"Requested {n} time steps exceeds lightweight limit {MAX_TIME_STEPS}; increase dt",
            details={"steps": n, "max_steps": MAX_TIME_STEPS},
        )
    return n, duration / n if abs(n * dt - duration) <= 1e-12 * max(duration, dt) else dt


def rk4_step(f, t: float, y: List[float], dt: float) -> List[float]:
    k1 = f(t, y)
    y2 = [yi + 0.5 * dt * k for yi, k in zip(y, k1)]
    k2 = f(t + 0.5 * dt, y2)
    y3 = [yi + 0.5 * dt * k for yi, k in zip(y, k2)]
    k3 = f(t + 0.5 * dt, y3)
    y4 = [yi + dt * k for yi, k in zip(y, k3)]
    k4 = f(t + dt, y4)
    return [
        yi + (dt / 6.0) * (a + 2.0 * b + 2.0 * c + d)
        for yi, a, b, c, d in zip(y, k1, k2, k3, k4)
    ]


def solve_free_fall(
    inp: Mapping[str, Any],
    ctx: SolveContext,
    *,
    integrator: str,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    y0 = inp["initial_position"]
    v0 = inp["initial_velocity"]
    a = inp["acceleration"]  # signed, m/s^2 (e.g. -9.80665 for +y upward)
    duration = inp["duration"]
    dt_req = inp["time_step"]
    n, dt = _step_grid(duration, dt_req)
    if a == 0.0 and v0 == 0.0:
        # Trivial stationary case is still valid, energy scale falls back to 1.
        pass

    analytic_y = y0 + v0 * duration + 0.5 * a * duration * duration
    analytic_v = v0 + a * duration

    def specific_energy(y: float, v: float) -> float:
        # Potential -a*y so total mechanical energy is invariant under constant acceleration a.
        return 0.5 * v * v - a * y

    e0 = specific_energy(y0, v0)
    e_scale = max(abs(e0), abs(0.5 * analytic_v * analytic_v), abs(a * (abs(y0) + abs(analytic_y))), 1.0)

    y, v = y0, v0
    t = 0.0
    max_drift = 0.0
    ts = [0.0]
    ys = [y0]
    check_every = max(1, n // 200)

    if integrator == "semi_implicit_euler":
        for step in range(1, n + 1):
            if step % check_every == 0 or step == n:
                ctx.update(step / n, "integrate_sie")
            h = min(dt, duration - t)
            v = v + a * h
            y = y + v * h
            t += h
            max_drift = max(max_drift, abs(specific_energy(y, v) - e0))
            if step % check_every == 0 or step == n:
                ts.append(t)
                ys.append(y)
        # Theoretical SIE position error for constant acceleration: -0.5 * a * h * T.
        # Specific energy oscillates within |a * v_peak * h| + 0.5*a^2*h^2.
        v_peak = max(abs(v0), abs(analytic_v)) + abs(a) * dt
        drift_bound = abs(a) * v_peak * dt + 0.5 * a * a * dt * dt + 1e-12 * e_scale
        tol_rel = 1e-10
    elif integrator == "rk4":
        def rhs(_t: float, state: List[float]) -> List[float]:
            return [state[1], a]

        state = [y0, v0]
        for step in range(1, n + 1):
            if step % check_every == 0 or step == n:
                ctx.update(step / n, "integrate_rk4")
            h = min(dt, duration - t)
            state = rk4_step(rhs, t, state, h)
            t += h
            max_drift = max(max_drift, abs(specific_energy(state[0], state[1]) - e0))
            if step % check_every == 0 or step == n:
                ts.append(t)
                ys.append(state[0])
        y, v = state
        # Constant-acceleration ODE is polynomial degree <= 2: RK4 is exact to roundoff.
        drift_bound = 1e-10 * e_scale
        tol_rel = 1e-11
    else:  # pragma: no cover - guarded by registry
        raise SolverError(FailureCode.INVALID_INPUT, f"Unknown integrator {integrator}")

    pos_err = abs(y - analytic_y)
    vel_err = abs(v - analytic_v)
    kinematic_scale = max(abs(analytic_y), abs(y0) + abs(v0) * duration + 0.5 * abs(a) * duration * duration, 1e-12)
    if integrator == "rk4":
        pos_bound = tol_rel * kinematic_scale + 1e-12
        vel_bound = tol_rel * max(abs(analytic_v), abs(v0) + abs(a) * duration, 1e-12) + 1e-12
    else:
        # Exact leading truncation term for SIE: |y_h(T) - y(T)| = 0.5 * |a| * dt * T.
        pos_bound = 0.5 * abs(a) * dt * duration + tol_rel * kinematic_scale + 1e-12
        vel_bound = tol_rel * max(abs(analytic_v), 1.0) + 1e-12

    conservation = [
        ConservationCheck(
            "position_vs_closed_form",
            pos_err,
            "m",
            pos_bound,
            pos_err <= pos_bound,
            "Integrated final position vs y0 + v0*T + 0.5*a*T^2",
        ),
        ConservationCheck(
            "velocity_vs_closed_form",
            vel_err,
            "m/s",
            vel_bound,
            vel_err <= vel_bound,
            "Integrated final velocity vs v0 + a*T",
        ),
        ConservationCheck(
            "specific_mechanical_energy_drift",
            max_drift,
            "J/kg",
            drift_bound,
            max_drift <= drift_bound,
            f"{integrator} truncation/roundoff energy drift bound",
        ),
    ]
    outputs = {
        "final_position": y,
        "final_velocity": v,
        "analytic_position": analytic_y,
        "analytic_velocity": analytic_v,
        "position_error": pos_err,
        "velocity_error": vel_err,
        "steps": n,
    }
    quality = QualityMetrics(
        converged=all(c.passed for c in conservation),
        iterations=n,
        residual_norm=max_drift,
        residual_unit="J/kg",
        time_step_s=dt,
        conservation=conservation,
    )
    fields = {
        "position_history": FieldSummary(
            name="position_history",
            unit="m",
            values=ys,
            coordinates=[[ti] for ti in ts],
            coordinate_unit="s",
        )
    }
    return outputs, quality, fields


# Cantilever / pendulum series coefficients: T = T0 * (1 + 1/16 a^2 + 11/3072 a^4 + 173/737280 a^6)
def pendulum_period_series(length: float, gravity: float, amplitude_rad: float) -> float:
    t0 = 2.0 * math.pi * math.sqrt(length / gravity)
    a2 = amplitude_rad * amplitude_rad
    return t0 * (1.0 + a2 / 16.0 + (11.0 / 3072.0) * a2 ** 2 + (173.0 / 737280.0) * a2 ** 3)


def solve_pendulum_rk4(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    L = inp["length"]
    g = inp["gravity"]
    th0 = inp["initial_angle"]
    om0 = inp["initial_angular_velocity"]
    duration = inp["duration"]
    dt_req = inp["time_step"]
    if abs(th0) >= math.pi - 1e-6:
        raise SolverError(FailureCode.OUT_OF_RANGE, "|initial_angle| must be < pi (inverted separatrix excluded)")
    # Check total energy stays below the separatrix E_sep = 2 g L (no full rotations for series validity).
    e0 = 0.5 * (L * om0) ** 2 + g * L * (1.0 - math.cos(th0))
    if e0 >= 2.0 * g * L:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            "Pendulum energy exceeds separatrix (full rotation); period series and oscillation fixture do not apply",
        )
    wn = math.sqrt(g / L)
    if wn * dt_req > 0.5:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"time_step too coarse: sqrt(g/L)*dt = {wn * dt_req:.3f} > 0.5 (need >= ~13 steps/period)",
        )
    n, dt = _step_grid(duration, dt_req)

    def energy(th: float, om: float) -> float:
        return 0.5 * (L * om) ** 2 + g * L * (1.0 - math.cos(th))

    def rhs(_t: float, s: List[float]) -> List[float]:
        return [s[1], -(g / L) * math.sin(s[0])]

    e_scale = max(e0, 1e-6 * g * L)
    # Dimensional RK4 accumulated drift estimate: C * E * (wn*T) * (wn*dt)^4, C=0.2 conservative.
    drift_bound = max(1e-11 * g * L, 0.2 * e_scale * (wn * duration) * (wn * dt) ** 4)

    s = [th0, om0]
    t = 0.0
    max_drift = 0.0
    ts = [0.0]
    ths = [th0]
    check_every = max(1, n // 250)
    for step in range(1, n + 1):
        if step % check_every == 0 or step == n:
            ctx.update(step / n, "integrate_pendulum_rk4")
        h = min(dt, duration - t)
        s = rk4_step(rhs, t, s, h)
        t += h
        max_drift = max(max_drift, abs(energy(s[0], s[1]) - e0))
        if not all(math.isfinite(v) for v in s):
            raise SolverError(FailureCode.NOT_CONVERGED, "Pendulum integration diverged (non-finite state)")
        if step % check_every == 0 or step == n:
            ts.append(t)
            ths.append(s[0])

    t_small = 2.0 * math.pi / wn
    t_series = pendulum_period_series(L, g, abs(th0))
    warnings: List[str] = []
    if abs(th0) > 1.0 or abs(om0) > 1e-12:
        warnings.append(
            "nonlinear_period_series assumes zero initial angular velocity and |theta0| <= 1 rad; "
            "outside this range use integrated zero-crossings."
        )
    small_angle_rel = abs(t_series - t_small) / t_small
    conservation = [
        ConservationCheck(
            "pendulum_energy_drift",
            max_drift,
            "J/kg",
            drift_bound,
            max_drift <= drift_bound,
            "Max |E(t) - E(0)| for conservative theta'' = -(g/L) sin(theta)",
        )
    ]
    outputs = {
        "final_angle": s[0],
        "final_angular_velocity": s[1],
        "small_angle_period": t_small,
        "nonlinear_period_series": t_series,
        "initial_energy_specific": e0,
        "max_energy_drift_specific": max_drift,
        "steps": n,
    }
    quality = QualityMetrics(
        converged=all(c.passed for c in conservation),
        iterations=n,
        residual_norm=max_drift,
        residual_unit="J/kg",
        time_step_s=dt,
        conservation=conservation,
        warnings=warnings,
    )
    fields = {
        "angle_history": FieldSummary(
            name="angle_history",
            unit="rad",
            values=ths,
            coordinates=[[ti] for ti in ts],
            coordinate_unit="s",
        )
    }
    return outputs, quality, fields
