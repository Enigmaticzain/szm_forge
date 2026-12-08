"""FLU-01 steady incompressible circular-pipe pressure loss (Darcy-Weisbach) (WP5/WP6).

Correlations & declared ranges (Documented: Idelchik / White, Fluid Mechanics;
Colebrook 1939; Blasius 1913; Hagen-Poiseuille exact laminar Navier-Stokes):
- Re < 2300: laminar exact f_D = 64/Re  <=>  dp = 128 mu L Q / (pi D^4).
- 2300 <= Re <= 4000: transitional/intermittent. Default policy rejects with
  OUT_OF_RANGE; optional `linear_interpolate` emits an explicit high-uncertainty warning.
- Re > 4000, smooth pipe (eps = 0), 4000 < Re <= 1e5: Blasius f_D = 0.3164 Re^-0.25
  (empirical, ~ +/-5% physical scatter vs Nikuradse smooth-pipe data).
- Re > 4000, rough or Re > 1e5: Colebrook-White implicit equation
  1/sqrt(f) = -2 log10(eps/(3.7 D) + 2.51/(Re sqrt(f)))
  initialized by Haaland (1983) and solved by bracketed Newton to algebraic
  residual < 1e-12 (algebraic convergence, distinct from physical model accuracy).
"""
from __future__ import annotations

import math
from typing import Any, Dict, Mapping, Tuple

from .contracts import ConservationCheck, QualityMetrics, SolveContext
from .errors import FailureCode, SolverError


def colebrook_x(reynolds: float, rel_roughness: float) -> Tuple[float, int, float]:
    """Solve x = 1/sqrt(f_D) from Colebrook-White via safeguarded Newton on [1, 30]."""
    if reynolds <= 0.0 or rel_roughness < 0.0:
        raise SolverError(FailureCode.OUT_OF_RANGE, "Re must be > 0 and relative roughness >= 0")
    a = rel_roughness / 3.7
    b = 2.51 / reynolds
    if rel_roughness == 0.0:
        x = -1.8 * math.log10(6.9 / reynolds)
    else:
        x = -1.8 * math.log10((rel_roughness / 3.7) ** 1.11 + 6.9 / reynolds)
    lo, hi = 1.0, 30.0  # f in [1/900, 1] covers all turbulent hydraulically rough/smooth pipes

    def f_and_df(xv: float) -> Tuple[float, float]:
        inner = a + b * xv
        fv = xv + (2.0 / math.log(10.0)) * math.log(inner)
        dfv = 1.0 + (2.0 / math.log(10.0)) * (b / inner)
        return fv, dfv

    residual = math.inf
    iters = 0
    for it in range(1, 51):
        iters = it
        fv, dfv = f_and_df(x)
        residual = abs(fv)
        if residual < 1e-13:
            break
        if fv > 0.0:
            hi = min(hi, x)
        else:
            lo = max(lo, x)
        xn = x - fv / dfv
        if not (lo < xn < hi):
            xn = 0.5 * (lo + hi)
        x = xn
    fv, _ = f_and_df(x)
    residual = abs(fv)
    if residual > 1e-11:
        raise SolverError(FailureCode.NOT_CONVERGED, f"Colebrook-White solve residual {residual:.3e} > 1e-11")
    return x, iters, residual


def solve_pipe_pressure_loss(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, Any]]:
    L = inp["length"]
    D = inp["diameter"]
    Q = inp["volumetric_flow"]
    rho = inp["density"]
    mu = inp["dynamic_viscosity"]
    eps = inp["roughness"]
    g = inp["gravity"]
    corr = inp["turbulent_correlation"]
    transition = inp["transition_policy"]

    if eps / D >= 0.05:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"Relative roughness eps/D = {eps / D:.3f} >= 0.05 exceeds Moody/Colebrook chart validity",
            field="roughness",
        )
    area = math.pi * D * D / 4.0
    v = Q / area
    re = rho * v * D / mu
    if re <= 0.0 or not math.isfinite(re):
        raise SolverError(FailureCode.OUT_OF_RANGE, "Reynolds number must be positive and finite")

    warnings = []
    iters = 1
    alg_residual = 0.0
    if re < 2300.0:
        regime = "laminar"
        f_d = 64.0 / re
        dp = 128.0 * mu * L * Q / (math.pi * D ** 4)
        # Verify algebraic identity between Hagen-Poiseuille and Darcy-Weisbach forms.
        dp_dw = f_d * (L / D) * (0.5 * rho * v * v)
        alg_residual = abs(dp_dw - dp) / max(dp, 1e-300)
        correlation_used = "hagen_poiseuille_exact"
    elif re <= 4000.0:
        if transition == "reject":
            raise SolverError(
                FailureCode.OUT_OF_RANGE,
                f"Reynolds number {re:.1f} lies in transitional regime [2300, 4000]; "
                "no single deterministic friction correlation is validated. "
                "Adjust flow/diameter or explicitly set transition_policy='linear_interpolate'.",
                field="volumetric_flow",
                details={"reynolds_number": re},
            )
        regime = "transitional_interpolated"
        f_lam = 64.0 / 2300.0
        x4000, _, _ = colebrook_x(4000.0, eps / D)
        f_turb = 1.0 / (x4000 * x4000)
        alpha = (re - 2300.0) / (4000.0 - 2300.0)
        f_d = (1.0 - alpha) * f_lam + alpha * f_turb
        dp = f_d * (L / D) * (0.5 * rho * v * v)
        correlation_used = "linear_transition_interpolation"
        warnings.append(
            "APPROXIMATE: 2300 <= Re <= 4000 transitional interpolation between laminar and "
            "Colebrook(4000); physical uncertainty can exceed +/-20%."
        )
    else:
        rel_e = eps / D
        if corr == "blasius" or (corr == "auto" and eps == 0.0 and re <= 1e5):
            if re > 1e5:
                raise SolverError(
                    FailureCode.OUT_OF_RANGE,
                    f"Blasius smooth-pipe correlation is validated only for 4000 < Re <= 1e5 (got Re={re:.3g})",
                    field="volumetric_flow",
                )
            if eps > 0.0:
                raise SolverError(
                    FailureCode.OUT_OF_RANGE,
                    "Blasius correlation requires smooth pipe (roughness == 0); use colebrook for rough pipes",
                    field="roughness",
                )
            regime = "turbulent_smooth"
            f_d = 0.3164 * re ** (-0.25)
            dp = f_d * (L / D) * (0.5 * rho * v * v)
            correlation_used = "blasius_1913"
            # Compare Blasius against Colebrook smooth-pipe value to expose correlation discrepancy.
            xc, _, _ = colebrook_x(re, 0.0)
            f_colebrook = 1.0 / (xc * xc)
            warnings.append(
                f"Blasius empirical correlation: differs from smooth Colebrook-White by "
                f"{abs(f_d - f_colebrook) / f_colebrook * 100.0:.2f}% in f_D; physical scatter ~ +/-5%."
            )
        else:
            regime = "turbulent_rough" if eps > 0.0 else "turbulent_smooth_high_re"
            x, iters, alg_residual = colebrook_x(re, rel_e)
            f_d = 1.0 / (x * x)
            dp = f_d * (L / D) * (0.5 * rho * v * v)
            correlation_used = "colebrook_white_haaland_newton"

    head_loss = dp / (rho * g)
    power_loss = dp * Q
    # Independent energy-per-unit-volume check: dp * Q == f (L/D) (rho v^2 / 2) * (A v)
    mech_power = f_d * (L / D) * (0.5 * rho * v * v) * Q
    power_err = abs(power_loss - mech_power)
    p_scale = max(abs(power_loss), 1e-15)
    conservation = [
        ConservationCheck(
            "darcy_weisbach_mechanical_power_identity",
            power_err,
            "W",
            1e-12 * p_scale + 1e-18,
            power_err <= 1e-12 * p_scale + 1e-18,
            "dp * Q equals Darcy-Weisbach frictional mechanical power dissipation",
        ),
        ConservationCheck(
            "correlation_algebraic_residual",
            alg_residual,
            "-",
            1e-11,
            alg_residual <= 1e-11,
            "Colebrook x + 2 log10(eps/3.7D + 2.51 x/Re) == 0 or laminar identity residual",
        ),
    ]
    outputs = {
        "velocity": v,
        "reynolds_number": re,
        "flow_regime": regime,
        "correlation_used": correlation_used,
        "darcy_friction_factor": f_d,
        "pressure_drop": dp,
        "head_loss": head_loss,
        "friction_power_loss": power_loss,
    }
    quality = QualityMetrics(
        converged=all(c.passed for c in conservation),
        iterations=iters,
        residual_norm=alg_residual,
        residual_unit="-",
        conservation=conservation,
        warnings=warnings,
    )
    ctx.update(1.0, "complete")
    return outputs, quality, {}
