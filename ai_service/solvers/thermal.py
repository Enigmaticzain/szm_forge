"""THM-01 steady 1D conduction / convective fin via conservative node-centered FV (WP5/WP6).

Governing equation on 0 <= x <= L:
    d/dx (k A dT/dx) + q_vol * A - h_side * P_ext * (T - T_amb) = 0

Node-centered finite volumes at x_i = i*dx (i = 0..N):
- Interior nodes: full cell volume A*dx, side area P_ext*dx.
- Boundary nodes 0 and N: half-cell volume A*dx/2, side area P_ext*dx/2, plus end BC flux.
Summing all N+1 discrete nodal balances telescopes interior face fluxes exactly,
giving machine-precision global energy conservation and 2nd-order O(dx^2) accuracy
for Dirichlet, Neumann, and Robin end conditions.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Tuple

from .contracts import ConservationCheck, FieldSummary, QualityMetrics, SolveContext
from .errors import FailureCode, SolverError
from .linalg import thomas_solve
from .units import check_bounds, to_si

MAX_THERMAL_NODES = 20_001


def parse_thermal_bc(raw: Any, name: str) -> Dict[str, float | str]:
    if not isinstance(raw, Mapping):
        raise SolverError(FailureCode.INVALID_INPUT, f"{name} must be an object", field=name)
    kind = raw.get("type")
    if kind == "adiabatic":
        if set(raw.keys()) - {"type"}:
            raise SolverError(FailureCode.INVALID_INPUT, f"{name} adiabatic takes no extra keys", field=name)
        return {"type": "heat_flux", "q_in": 0.0}
    if kind == "dirichlet":
        if set(raw.keys()) - {"type", "temperature"}:
            raise SolverError(FailureCode.INVALID_INPUT, f"{name} dirichlet unknown keys", field=name)
        t = check_bounds(to_si(raw.get("temperature"), "K", field=f"{name}.temperature"), f"{name}.temperature", min_value=0.0)
        return {"type": "dirichlet", "temperature": t}
    if kind == "heat_flux":
        if set(raw.keys()) - {"type", "heat_flux_in"}:
            raise SolverError(FailureCode.INVALID_INPUT, f"{name} heat_flux unknown keys", field=name)
        q = to_si(raw.get("heat_flux_in"), "W/(m^2)", field=f"{name}.heat_flux_in")
        return {"type": "heat_flux", "q_in": q}
    if kind == "convection":
        if set(raw.keys()) - {"type", "h", "fluid_temperature"}:
            raise SolverError(FailureCode.INVALID_INPUT, f"{name} convection unknown keys", field=name)
        h = check_bounds(to_si(raw.get("h"), "W/(m^2*K)", field=f"{name}.h"), f"{name}.h", min_value=0.0, exclusive_min=True)
        tf = check_bounds(
            to_si(raw.get("fluid_temperature"), "K", field=f"{name}.fluid_temperature"),
            f"{name}.fluid_temperature",
            min_value=0.0,
        )
        return {"type": "convection", "h": h, "fluid_temperature": tf}
    raise SolverError(
        FailureCode.UNSUPPORTED_CAPABILITY,
        f"{name}.type {kind!r} unsupported (use dirichlet | heat_flux | convection | adiabatic)",
        field=name,
    )


def fin_exact_temperatures(
    xs: List[float],
    length: float,
    k: float,
    area: float,
    perimeter: float,
    h_side: float,
    t_base: float,
    t_amb: float,
    *,
    tip_h: float = 0.0,
) -> List[float]:
    """Exact constant-property fin solution for Dirichlet base T(0)=t_base and convective/insulated tip.

    theta(x) = theta_b * [cosh(m*(L-x)) + (h_tip/(m*k))*sinh(m*(L-x))]
                        / [cosh(m*L)       + (h_tip/(m*k))*sinh(m*L)]
    Evaluated in numerically stable exp form to avoid overflow when m*L is large.
    """
    if h_side == 0.0 or perimeter == 0.0:
        if tip_h > 0.0:
            raise ValueError("Use series-resistance closed form when h_side == 0 and tip_h > 0")
        return [t_base for _ in xs]
    m = math.sqrt(h_side * perimeter / (k * area))
    beta = tip_h / (m * k)
    theta_b = t_base - t_amb

    def denom_val(y: float) -> float:
        # cosh(y) + beta*sinh(y) = 0.5 * ((1+beta) e^y + (1-beta) e^-y)
        return 0.5 * ((1.0 + beta) * math.exp(y) + (1.0 - beta) * math.exp(-y))

    # Normalize by exp(m*L) to avoid overflow: ratio = [(1+b) e^{-m x} + (1-b) e^{-m(2L-x)}] / [(1+b) + (1-b) e^{-2mL}]
    b1 = 1.0 + beta
    b2 = 1.0 - beta
    denom = b1 + b2 * math.exp(-2.0 * m * length)
    out = []
    for x in xs:
        num = b1 * math.exp(-m * x) + b2 * math.exp(-m * (2.0 * length - x))
        out.append(t_amb + theta_b * (num / denom))
    return out


def solve_conduction_1d_steady(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    L = inp["length"]
    A = inp["area"]
    P_ext = inp["perimeter"]
    k = inp["conductivity"]
    q_vol = inp["volumetric_heat"]
    h_side = inp["side_convection_coeff"]
    t_amb = inp["ambient_temperature"]
    n = inp["element_count"]
    if n + 1 > MAX_THERMAL_NODES:
        raise SolverError(FailureCode.RESOURCE_LIMIT, f"element_count+1 > {MAX_THERMAL_NODES}")
    left = parse_thermal_bc(inp["left_bc"], "left_bc")
    right = parse_thermal_bc(inp["right_bc"], "right_bc")

    anchored = (
        left["type"] in ("dirichlet", "convection")
        or right["type"] in ("dirichlet", "convection")
        or (h_side > 0.0 and P_ext > 0.0)
    )
    if not anchored:
        net_in = A * (float(left.get("q_in", 0.0)) + float(right.get("q_in", 0.0))) + q_vol * A * L
        raise SolverError(
            FailureCode.SINGULAR_SYSTEM,
            "Pure Neumann/adiabatic boundaries with no side convection leave steady temperature "
            f"undetermined (net heat input {net_in:.6g} W); add a Dirichlet or convection anchor",
            details={"net_heat_input_w": net_in},
        )

    dx = L / n
    G = k * A / dx
    size = n + 1
    lower = [0.0] * (size - 1)
    diag = [0.0] * size
    upper = [0.0] * (size - 1)
    rhs = [0.0] * size
    fixed: Dict[int, float] = {}

    for i in range(size):
        cell_frac = 0.5 if (i == 0 or i == n) else 1.0
        vol = A * dx * cell_frac
        side_area = P_ext * dx * cell_frac
        c_side = h_side * side_area
        gen = q_vol * vol
        d = c_side
        r = gen + c_side * t_amb
        if i > 0:
            lower[i - 1] = -G
            d += G
        if i < n:
            upper[i] = -G
            d += G
        if i == 0:
            if left["type"] == "dirichlet":
                fixed[0] = float(left["temperature"])
            elif left["type"] == "heat_flux":
                r += float(left["q_in"]) * A
            elif left["type"] == "convection":
                hb = float(left["h"])
                d += hb * A
                r += hb * A * float(left["fluid_temperature"])
        if i == n:
            if right["type"] == "dirichlet":
                fixed[n] = float(right["temperature"])
            elif right["type"] == "heat_flux":
                r += float(right["q_in"]) * A
            elif right["type"] == "convection":
                hb = float(right["h"])
                d += hb * A
                r += hb * A * float(right["fluid_temperature"])
        diag[i] = d
        rhs[i] = r

    # Eliminate Dirichlet columns in two order-independent passes:
    # lower[j] = A[j+1][j] (row j+1, col j); upper[j] = A[j][j+1] (row j, col j+1).
    # Pass 1: move A[neighbor][idx] * T_fixed to RHS of each non-fixed neighbor.
    for idx, tval in fixed.items():
        if idx > 0 and (idx - 1) not in fixed:
            rhs[idx - 1] -= upper[idx - 1] * tval
        if idx < n and (idx + 1) not in fixed:
            rhs[idx + 1] -= lower[idx] * tval
    # Pass 2: zero every coupling into/out of fixed nodes and impose identity rows.
    for idx, tval in fixed.items():
        if idx > 0:
            upper[idx - 1] = 0.0
            lower[idx - 1] = 0.0
        if idx < n:
            lower[idx] = 0.0
            upper[idx] = 0.0
        diag[idx] = 1.0
        rhs[idx] = tval

    ctx.update(0.3, "solve_tridiagonal_fv")
    temps, info = thomas_solve(lower, diag, upper, rhs)
    ctx.update(0.8, "energy_balance")

    # Post-solve boundary heat flows INTO the domain (W) from Fourier law + half-cell generation/side loss.
    def end_heat_in(i: int, bc: Mapping[str, Any]) -> float:
        if bc["type"] == "dirichlet":
            # Balance on half-cell i: Q_in_end + G*(T_neigh - T_i) + gen_half + side_half = 0
            neigh = 1 if i == 0 else n - 1
            half_vol = 0.5 * A * dx
            side_half = h_side * (0.5 * P_ext * dx) * (t_amb - temps[i])
            gen_half = q_vol * half_vol
            cond_to_neigh = G * (temps[neigh] - temps[i])
            return -(cond_to_neigh + gen_half + side_half)
        if bc["type"] == "heat_flux":
            return float(bc["q_in"]) * A
        return float(bc["h"]) * A * (float(bc["fluid_temperature"]) - temps[i])

    q_left_in = end_heat_in(0, left)
    q_right_in = end_heat_in(n, right)
    q_gen_total = q_vol * A * L
    # Exact discrete side loss (sum of half/full cell side transfers); also report integral.
    side_loss = math.fsum(
        h_side * P_ext * dx * (0.5 if (i == 0 or i == n) else 1.0) * (temps[i] - t_amb)
        for i in range(size)
    )
    imbalance = (q_left_in + q_right_in + q_gen_total) - side_loss
    q_scale = max(abs(q_left_in) + abs(q_right_in) + abs(q_gen_total) + abs(side_loss), 1e-12)
    energy_tol = max(1e-10, 1e-9 * q_scale)

    conservation = [
        ConservationCheck(
            "steady_thermal_energy_balance",
            abs(imbalance),
            "W",
            energy_tol,
            abs(imbalance) <= energy_tol,
            "Q_left_in + Q_right_in + Q_generated - Q_side_convection == 0",
        )
    ]
    outputs = {
        "max_temperature": max(temps),
        "min_temperature": min(temps),
        "left_heat_in": q_left_in,
        "right_heat_in": q_right_in,
        "generated_power": q_gen_total,
        "side_convection_loss": side_loss,
        "energy_imbalance": abs(imbalance),
        "temperatures": temps,
    }
    quality = QualityMetrics(
        converged=all(c.passed for c in conservation),
        iterations=info.iterations,
        residual_norm=info.residual_inf,
        residual_unit="W",
        element_count=n,
        conservation=conservation,
    )
    xs = [i * dx for i in range(size)]
    fields = {
        "temperature_profile": FieldSummary(
            name="temperature_profile",
            unit="K",
            values=temps,
            coordinates=[[x, 0.0, 0.0] for x in xs],
            coordinate_unit="m",
        )
    }
    ctx.update(1.0, "complete")
    return outputs, quality, fields
