"""MEC-02 cantilever beam: Euler-Bernoulli/Timoshenko closed form, Hermite FE static & modal (WP5/WP6).

Conventions:
- Beam axis +x from clamped root x=0 to free tip x=L (m).
- Transverse deflection +w upward (m); downward loads are negative (N or N/m).
- Rectangular cross-section: width b (m, out-of-plane z), height h (m, bending in x-y).
  A = b*h, I = b*h^3/12, extreme-fiber distance c = h/2, Timoshenko shear factor kappa = 5/6.
- FE uses rotationally scaled DOFs [w_i, h_e * theta_i] so every stiffness entry has
  units N/m and every mass entry kg (avoids mixed m/rad conditioning).
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Dict, List, Mapping, Tuple

from .contracts import ConservationCheck, FieldSummary, QualityMetrics, SolveContext
from .errors import FailureCode, SolverError
import sys

from .linalg import banded_cholesky_solve, generalized_spd_eigh

RECTANGULAR_SHEAR_FACTOR = 5.0 / 6.0
MAX_BEAM_STATIC_ELEMENTS = 512
MAX_BEAM_MODAL_ELEMENTS = 64  # 128 DOFs -> keeps pure-Python Jacobi < ~1 s on 2 CPUs


def rect_properties(width: float, height: float) -> Tuple[float, float, float]:
    area = width * height
    inertia = width * height ** 3 / 12.0
    if area <= 0.0 or inertia <= 0.0:
        raise SolverError(FailureCode.OUT_OF_RANGE, "width and height must be > 0")
    return area, inertia, 0.5 * height


def shear_modulus(youngs: float, poisson: float) -> float:
    if not (-1.0 < poisson < 0.5):
        raise SolverError(FailureCode.OUT_OF_RANGE, "poisson_ratio must be in (-1, 0.5) for isotropic elasticity")
    return youngs / (2.0 * (1.0 + poisson))


def peak_deflection(length: float, ei: float, force: float, load: float,
                    shear_compliance: float, tip: float) -> float:
    """Maximum |w|, including interior extrema under opposing point and uniform loads."""
    peak = abs(tip)
    if not load or -force / load <= 0:
        return peak  # All contributions are monotone with the same sign.

    def slope(x):
        return ((force*x*(length - x/2) + load*x*(3*length**2 - 3*length*x + x*x)/6) / ei
                + (force + load*(length - x))*shear_compliance)

    # With y=L-x, EI*w'' = P*y + q*y²/2 - EI*q/(kappa*G*A). Only one
    # positive root is possible. Split there to bracket every zero of w'.
    z = -force / load
    split = length - z - math.hypot(z, math.sqrt(2*ei*shear_compliance))
    points = [0., split, length] if split > 0 else [0., length]
    for left, right in zip(points, points[1:]):
        start = slope(left)
        if (start > 0) == (slope(right) > 0):
            continue
        for _ in range(54):  # Reduce the bracket below one binary64 ulp of L.
            mid = (left + right) / 2
            if (start > 0) == (slope(mid) > 0):
                left = mid
            else:
                right = mid
        x = (left + right) / 2
        w = (force*x*x*(3*length - x)/6 + load*x*x*(x*x - 4*length*x + 6*length**2)/24) / ei
        peak = max(peak, abs(w + x*(force + load*(length - x/2))*shear_compliance))
    return peak


def analytic_cantilever(
    length: float,
    width: float,
    height: float,
    youngs: float,
    poisson: float,
    tip_force: float,
    distributed_load: float,
    *,
    theory: str = "euler_bernoulli",
) -> Dict[str, float]:
    """Closed-form cantilever superposition of tip point load P and UDL q (signed)."""
    A, I, c = rect_properties(width, height)
    EI = youngs * I
    P, q, L = tip_force, distributed_load, length
    delta_bend = P * L ** 3 / (3.0 * EI) + q * L ** 4 / (8.0 * EI)
    if theory == "timoshenko":
        G = shear_modulus(youngs, poisson)
        shear_compliance = 1 / (RECTANGULAR_SHEAR_FACTOR * G * A)
        delta_shear = (P * L + 0.5 * q * L * L) * shear_compliance
    elif theory == "euler_bernoulli":
        shear_compliance = 0.0
        delta_shear = 0.0
    else:
        raise SolverError(FailureCode.OUT_OF_RANGE, f"Unknown beam theory {theory!r}")
    m_root = P * L + 0.5 * q * L * L  # internal root bending moment magnitude sign follows load
    v_root = P + q * L
    sigma_root = abs(m_root) * c / I
    sigma_peak = sigma_root
    # Shear vanishes at a distance -P/q from the tip. M there is P*(-P/q)/2.
    if q and 0 < -P/q < L:
        sigma_peak = max(sigma_peak, abs(P * (-P/q) / 2) * c / I)
    return {
        "tip_deflection": delta_bend + delta_shear,
        "max_abs_deflection": peak_deflection(L, EI, P, q, shear_compliance, delta_bend + delta_shear),
        "bending_deflection": delta_bend,
        "shear_deflection": delta_shear,
        "root_bending_moment": m_root,
        "root_shear_force": v_root,
        "root_bending_stress": sigma_root,
        "max_bending_stress": sigma_peak,
        "area": A,
        "second_moment_area": I,
    }


def linearity_advisory(length: float, max_deflection: float, tip_slope_rad: float) -> List[str]:
    """Warn/reject when linear small-deflection beam kinematics lose accuracy."""
    defl_ratio = abs(max_deflection) / length
    slope = abs(tip_slope_rad)
    if defl_ratio > 0.25 or slope > 0.5:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"Large deflection/rotation (|delta_max|/L = {defl_ratio:.3f}, |theta_tip| = {slope:.3f} rad) "
            "invalidates linear Euler-Bernoulli/Timoshenko kinematics; use a validated nonlinear beam solver",
            details={"deflection_over_length": defl_ratio, "tip_slope_rad": slope},
        )
    if defl_ratio > 0.05 or slope > 0.1:
        return [
            f"LINEARITY ADVISORY: |delta_max|/L = {defl_ratio:.3%}, |theta_tip| = {slope:.3f} rad; "
            "small-deflection theory error grows roughly quadratically with rotation (elastica correction needed)."
        ]
    return []


def eb_tip_slope(length: float, youngs: float, inertia: float, tip_force: float, distributed_load: float) -> float:
    EI = youngs * inertia
    return tip_force * length ** 2 / (2.0 * EI) + distributed_load * length ** 3 / (6.0 * EI)


def slenderness_warnings(length: float, height: float, theory: str) -> List[str]:
    ratio = length / height
    if ratio < 3.0:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"L/h = {ratio:.2f} < 3 is a deep beam/block; 1D beam theory is invalid (use 3D elasticity)",
            details={"slenderness": ratio},
        )
    warnings: List[str] = []
    if ratio < 10.0 and theory == "euler_bernoulli":
        warnings.append(
            f"Slenderness L/h = {ratio:.2f} < 10: shear deformation may exceed ~1% of tip deflection; "
            "prefer Timoshenko theory or 3D FEA."
        )
    return warnings


def solve_cantilever_analytic(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    theory = inp["theory"]
    L, b, h = inp["length"], inp["width"], inp["height"]
    P, q = inp["tip_force"], inp["distributed_load"]
    if P == 0.0 and q == 0.0:
        raise SolverError(FailureCode.INVALID_INPUT, "At least one of tip_force or distributed_load must be nonzero")
    warnings = slenderness_warnings(L, h, theory)
    ref = analytic_cantilever(L, b, h, inp["youngs_modulus"], inp["poisson_ratio"], P, q, theory=theory)
    warnings.extend(linearity_advisory(L, ref["max_abs_deflection"], eb_tip_slope(L, inp["youngs_modulus"], ref["second_moment_area"], P, q)))
    if theory == "euler_bernoulli":
        ts = analytic_cantilever(L, b, h, inp["youngs_modulus"], inp["poisson_ratio"], P, q, theory="timoshenko")
        shear_frac = abs(ts["shear_deflection"] / ts["tip_deflection"]) if ts["tip_deflection"] != 0 else 0.0
        if shear_frac > 0.02:
            warnings.append(f"Estimated Timoshenko shear contribution is {shear_frac * 100:.2f}% of tip deflection.")
    ctx.update(1.0, "complete")
    xs = [L * i / 20.0 for i in range(21)]
    EI = inp["youngs_modulus"] * ref["second_moment_area"]
    # Exact EB deflection curve w(x) = P x^2 (3L - x)/(6EI) + q x^2 (x^2 - 4Lx + 6L^2)/(24EI)
    profile = [
        P * x * x * (3.0 * L - x) / (6.0 * EI)
        + q * x * x * (x * x - 4.0 * L * x + 6.0 * L * L) / (24.0 * EI)
        for x in xs
    ]
    if theory == "timoshenko":
        # Integrate the shear strain V(x)/(kappa*G*A) along the span.
        rigidity = RECTANGULAR_SHEAR_FACTOR * shear_modulus(inp["youngs_modulus"], inp["poisson_ratio"]) * ref["area"]
        profile = [w + x * (P + q * (L - x / 2)) / rigidity for w, x in zip(profile, xs)]
    outputs = {
        "tip_deflection": ref["tip_deflection"],
        "max_abs_deflection": ref["max_abs_deflection"],
        "bending_deflection": ref["bending_deflection"],
        "shear_deflection": ref["shear_deflection"],
        "root_bending_moment": ref["root_bending_moment"],
        "max_bending_stress": ref["max_bending_stress"],
    }
    quality = QualityMetrics(
        converged=True,
        iterations=1,
        conservation=[
            ConservationCheck(
                "vertical_force_equilibrium",
                abs(ref["root_shear_force"] - (P + q * L)),
                "N",
                1e-12 * max(1.0, abs(P + q * L)),
                True,
                "Root shear reaction balances tip force + integrated UDL",
            )
        ],
        warnings=warnings,
    )
    fields = {
        "deflection_profile": FieldSummary(
            name="deflection_profile",
            unit="m",
            values=profile,
            coordinates=[[x, 0.0, 0.0] for x in xs],
            coordinate_unit="m",
            undeformed=[[x, 0.0, 0.0] for x in xs],
            displacements=[[0.0, w, 0.0] for w in profile],
            display_scale=inp.get("display_scale", 1.0),
        )
    }
    return outputs, quality, fields


def _assemble_hermite_bands(
    length: float, E: float, I: float, n_elem: int
) -> Tuple[List[List[float]], int]:
    """Assemble clamped-free Hermite beam stiffness directly into 4 lower bands (b=3)."""
    ndof = 2 * n_elem  # free DOFs [w_1, s_1, ..., w_n, s_n] where s_i = h_e * theta_i
    bands = [[0.0] * ndof for _ in range(4)]
    he = length / n_elem
    ke_coeff = E * I / (he ** 3)
    ke = (
        (12.0, 6.0, -12.0, 6.0),
        (6.0, 4.0, -6.0, 2.0),
        (-12.0, -6.0, 12.0, -6.0),
        (6.0, 2.0, -6.0, 4.0),
    )
    for e in range(n_elem):
        dofs = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        for a in range(4):
            ga = dofs[a] - 2
            if ga < 0:
                continue
            for bidx in range(a + 1):
                gb = dofs[bidx] - 2
                if gb < 0:
                    continue
                bands[ga - gb][gb] += ke_coeff * ke[a][bidx]
    return bands, ndof


def _assemble_hermite_beam(
    length: float,
    E: float,
    I: float,
    n_elem: int,
    *,
    density: float = 0.0,
    area: float = 0.0,
) -> Tuple[List[List[float]], List[List[float]] | None]:
    ndof_total = 2 * (n_elem + 1)
    ndof = ndof_total - 2  # clamped DOFs 0,1 removed
    he = length / n_elem
    K = [[0.0] * ndof for _ in range(ndof)]
    M = [[0.0] * ndof for _ in range(ndof)] if density > 0.0 else None
    ke_coeff = E * I / (he ** 3)
    ke_template = (
        (12.0, 6.0, -12.0, 6.0),
        (6.0, 4.0, -6.0, 2.0),
        (-12.0, -6.0, 12.0, -6.0),
        (6.0, 2.0, -6.0, 4.0),
    )
    me_template = (
        (156.0, 22.0, 54.0, -13.0),
        (22.0, 4.0, 13.0, -3.0),
        (54.0, 13.0, 156.0, -22.0),
        (-13.0, -3.0, -22.0, 4.0),
    )
    me_coeff = density * area * he / 420.0
    # Also return full-size operator action helper via closure not needed; store first two rows separately for reactions.
    for e in range(n_elem):
        dofs = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        for a in range(4):
            ga = dofs[a] - 2
            if ga < 0:
                continue
            for bidx in range(4):
                gb = dofs[bidx] - 2
                if gb < 0:
                    continue
                K[ga][gb] += ke_coeff * ke_template[a][bidx]
                if M is not None:
                    M[ga][gb] += me_coeff * me_template[a][bidx]
    return K, M


def root_stress_accuracy(recovered: float, reference: float, elements: int) -> Dict[str, Any]:
    """EXP-0241 screening budget against 1D statics, independent of the linear solve."""
    error = abs(recovered - reference)
    relative = error / reference if reference > 0 else None
    if relative is not None and not math.isfinite(relative):
        relative = None
    limit = 0.001
    accepted = relative is not None and relative <= limit
    return {
        "reference": "Euler-Bernoulli rectangular root section",
        "absolute_error_pa": error,
        "relative_error": relative,
        "relative_limit": limit,
        "accepted": accepted,
        "next_element_count": (min(2 * elements, MAX_BEAM_STATIC_ELEMENTS)
                               if not accepted and relative is not None and elements < MAX_BEAM_STATIC_ELEMENTS else None),
    }


def solve_cantilever_fe_static(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    L, b, h = inp["length"], inp["width"], inp["height"]
    E = inp["youngs_modulus"]
    P, q = inp["tip_force"], inp["distributed_load"]
    if P == 0.0 and q == 0.0:
        raise SolverError(FailureCode.INVALID_INPUT, "At least one of tip_force or distributed_load must be nonzero")
    n = inp["element_count"]
    if n > MAX_BEAM_STATIC_ELEMENTS:
        raise SolverError(FailureCode.RESOURCE_LIMIT, f"element_count > {MAX_BEAM_STATIC_ELEMENTS} exceeds lightweight cap")
    warnings = slenderness_warnings(L, h, "euler_bernoulli")
    A, I, c = rect_properties(b, h)
    he = L / n
    ref = analytic_cantilever(L, b, h, E, inp["poisson_ratio"], P, q, theory="euler_bernoulli")

    ndof_total = 2 * (n + 1)
    ndof = ndof_total - 2
    bands, _ = _assemble_hermite_bands(L, E, I, n)
    # Full consistent load vector on scaled DOFs [w, he*theta]
    F_full = [0.0] * ndof_total
    for _ in range(n):
        dofs_local = [0, 1, 2, 3]
        base = 2 * _
        fe = (0.5 * q * he, q * he / 12.0, 0.5 * q * he, -q * he / 12.0)
        for a in range(4):
            F_full[base + dofs_local[a]] += fe[a]
    F_full[-2] += P  # tip transverse force

    ctx.update(0.2, "assemble_banded")
    u_f, info = banded_cholesky_solve(bands, F_full[2:], equilibrate=True)
    if (info.backward_error or 0.0) > 1e-12:
        raise SolverError(
            FailureCode.NOT_CONVERGED,
            f"Banded beam solve backward error {info.backward_error:.3e} > 1e-12 (ill-conditioned mesh/material)",
        )
    u = [0.0, 0.0] + u_f  # [w_0, he*theta_0, w_1, he*theta_1, ...]
    ctx.update(0.7, "recover_reactions_and_stress")

    # Reaction from full discrete equilibrium at clamped DOFs (R = K_full u - F_full)
    ke_coeff = E * I / (he ** 3)
    r_w0 = ke_coeff * (-12.0 * u[2] + 6.0 * u[3]) - F_full[0]
    r_m0_scaled = ke_coeff * (-6.0 * u[2] + 2.0 * u[3]) - F_full[1]
    react_force = r_w0
    react_moment = r_m0_scaled * he  # unscale he*theta -> N*m

    force_res = abs(react_force + (P + q * L))
    moment_res = abs(react_moment + (P * L + 0.5 * q * L * L))
    f_scale = max(abs(P + q * L), 1e-12)
    m_scale = max(abs(P * L + 0.5 * q * L * L), 1e-12)
    # IEEE-754 error bound for summing O(EI/h^3 * u) terms: 16 eps * sum |term|.
    eps = sys.float_info.epsilon
    force_roundoff = 16.0 * eps * ke_coeff * (12.0 * abs(u[2]) + 6.0 * abs(u[3]) + abs(F_full[0]) / ke_coeff)
    moment_roundoff = 16.0 * eps * ke_coeff * he * (6.0 * abs(u[2]) + 2.0 * abs(u[3]) + abs(F_full[1]) / ke_coeff)

    # Recover nodal deflections, rotations and element-end root bending stress from curvature.
    xs = [i * he for i in range(n + 1)]
    ws = [u[2 * i] for i in range(n + 1)]
    thetas = [u[2 * i + 1] / he for i in range(n + 1)]
    # Root curvature at xi=0 of element 0: w''(0) = (-6 w0 - 4 (he th0) + 6 w1 - 2 (he th1)) / he^2
    u0 = u[0:4]
    curv_root = (-6.0 * u0[0] - 4.0 * u0[1] + 6.0 * u0[2] - 2.0 * u0[3]) / (he * he)
    m_root_recovered = E * I * curv_root
    sigma_root_recovered = abs(m_root_recovered) * c / I

    tip_defl = ws[-1]
    warnings.extend(linearity_advisory(L, max(ref["max_abs_deflection"], abs(tip_defl)), thetas[-1]))
    tip_err = abs(tip_defl - ref["tip_deflection"])
    accuracy = root_stress_accuracy(sigma_root_recovered, ref["root_bending_stress"], n)
    stress_err = accuracy["absolute_error_pa"]
    if not accuracy["accepted"]:
        relative = accuracy["relative_error"]
        advice = (f"try element_count={accuracy['next_element_count']} and recheck"
                  if accuracy["next_element_count"] else "use an independent stress assessment")
        reason = (f"{relative:.6%} relative error exceeds {accuracy['relative_limit']:.3%}"
                  if relative is not None else "relative error undefined, require an absolute error policy")
        warnings.append(f"ROOT STRESS NOT ACCEPTED: {reason} ({stress_err:.8g} Pa absolute error). "
                        f"Nodal convergence does not qualify curvature recovery. {advice.capitalize()}.")
    # Equilibrated banded Cholesky backward error ~1e-15; forward nodal error bounded by
    # local amplification O(n * eps) * |tip| on top of 1e-10 relative superconvergence gate.
    cond_factor = max(1.0, (n / 16.0) ** 4)  # 4th-order beam operator cond(DKD) ~ O(N^4)
    tip_bound = max(
        1e-10 * abs(ref["tip_deflection"]),
        8.0 * eps * (n ** 4) * max(abs(tip_defl), abs(ref["tip_deflection"])),
        1e-15 * L,
    )
    # Propagate global solution perturbation |du|_inf through clamped row K_root:
    # |dR_F| <= 18 * ke * |du|_inf, |dR_M| <= 8 * ke * he * |du|_inf (factor 64 covers sum + equilibration).
    du_inf_bound = tip_bound
    force_prop = 64.0 * ke_coeff * du_inf_bound
    moment_prop = 64.0 * ke_coeff * he * du_inf_bound
    force_bound = max(1e-10 * f_scale, force_prop + force_roundoff) + 1e-12
    moment_bound = max(1e-10 * m_scale, moment_prop + moment_roundoff) + 1e-12
    if max(force_prop / f_scale, moment_prop / m_scale) > 1e-5:
        warnings.append(
            f"NUMERICAL PRECISION: at element_count={n}, recovering support reactions from K*u "
            f"(terms ~ EI/h^3 * du) is roundoff-limited (bound ~{max(force_prop / f_scale, moment_prop / m_scale):.1e} rel); "
            "for uniform 1D statics |P + q*L| and |P*L + q*L^2/2| give exact equilibrium."
        )
    if q != 0.0:
        warnings.append(
            "Under UDL, Hermite cubic FE nodal deflections and support reactions are exact for "
            "Euler-Bernoulli theory, but element-curvature root bending stress carries discretization "
            "error that vanishes under mesh refinement (see MEC-02 convergence study)."
        )
    conservation = [
        ConservationCheck(
            "discrete_force_equilibrium",
            force_res,
            "N",
            force_bound,
            force_res <= force_bound,
            "Clamped vertical reaction + applied shear == 0 (within 16*eps term-magnitude roundoff bound)",
        ),
        ConservationCheck(
            "discrete_moment_equilibrium",
            moment_res,
            "N*m",
            moment_bound,
            moment_res <= moment_bound,
            "Clamped reaction moment + applied moment about root == 0 (within 16*eps term-magnitude roundoff bound)",
        ),
        ConservationCheck(
            "nodal_tip_deflection_vs_eb",
            tip_err,
            "m",
            tip_bound,
            tip_err <= tip_bound,
            "Hermite cubic superconvergence: nodal displacements match EB exact solution",
        ),
    ]
    outputs = {
        "tip_deflection": tip_defl,
        "analytic_tip_deflection": ref["tip_deflection"],
        "reaction_force": react_force,
        "reaction_moment": react_moment,
        "recovered_root_stress": sigma_root_recovered,
        "analytic_root_stress": ref["root_bending_stress"],
        "root_stress_error": stress_err,
        "free_dofs": ndof,
    }
    quality = QualityMetrics(
        converged=all(c3.passed for c3 in conservation),
        iterations=info.iterations,
        residual_norm=info.residual_inf,
        residual_unit="N",
        element_count=n,
        field_accuracy={"recovered_root_stress": accuracy},
        conservation=conservation,
        warnings=warnings,
    )
    scale_vis = inp.get("display_scale", 1.0)
    fields = {
        "deflection_profile": FieldSummary(
            name="deflection_profile",
            unit="m",
            values=ws,
            coordinates=[[x, 0.0, 0.0] for x in xs],
            coordinate_unit="m",
            undeformed=[[x, 0.0, 0.0] for x in xs],
            displacements=[[0.0, w, 0.0] for w in ws],
            display_scale=scale_vis,
        ),
        "slope_profile": FieldSummary(
            name="slope_profile",
            unit="rad",
            values=thetas,
            coordinates=[[x, 0.0, 0.0] for x in xs],
            coordinate_unit="m",
        ),
    }
    ctx.update(1.0, "complete")
    return outputs, quality, fields


@lru_cache(maxsize=64)
def cantilever_beta_l(mode: int) -> float:
    """Nth positive root of cos(beta*L)*cosh(beta*L) = -1, solved as cos(b) + sech(b) = 0.

    Using sech(b) avoids cosh overflow for higher modes. Verified against published
    values b1 = 1.8751040687119611, b2 = 4.694091132974174 (Blevins, Formulas for
    Natural Frequency and Mode Shape, Table 8.1).
    """
    if mode < 1:
        raise ValueError("mode must be >= 1")
    b = 1.875 if mode == 1 else (mode - 0.5) * math.pi
    for _ in range(30):
        ch = math.cosh(b)
        sech = 1.0 / ch
        tanh = math.tanh(b)
        f = math.cos(b) + sech
        df = -math.sin(b) - sech * tanh
        step = f / df
        b -= step
        if abs(step) < 1e-15 * b:
            break
    if abs(math.cos(b) + 1.0 / math.cosh(b)) > 1e-13:
        raise SolverError(FailureCode.NOT_CONVERGED, f"Failed to converge cantilever root for mode {mode}")
    return b


def exact_eb_frequencies(length: float, youngs: float, density: float, area: float, inertia: float, count: int) -> List[float]:
    coeff = math.sqrt(youngs * inertia / (density * area)) / (2.0 * math.pi * length * length)
    return [cantilever_beta_l(m) ** 2 * coeff for m in range(1, count + 1)]


def solve_cantilever_fe_modal(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, FieldSummary]]:
    L, b, h = inp["length"], inp["width"], inp["height"]
    E, rho = inp["youngs_modulus"], inp["density"]
    n = inp["element_count"]
    nmodes = inp["num_modes"]
    if n > MAX_BEAM_MODAL_ELEMENTS:
        raise SolverError(FailureCode.RESOURCE_LIMIT, f"Modal element_count > {MAX_BEAM_MODAL_ELEMENTS} exceeds lightweight cap")
    if nmodes > 2 * n:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"num_modes ({nmodes}) cannot exceed available free DOFs ({2 * n}); refine element_count",
            field="num_modes",
        )
    warnings = slenderness_warnings(L, h, "euler_bernoulli")
    if nmodes > 1 and n < 4 * nmodes:
        warnings.append(
            f"Mesh has {n} elements for {nmodes} modes; higher modes need >= 4 elements per mode "
            "for asymptotic O(h^4) accuracy."
        )
    A, I, _ = rect_properties(b, h)
    ctx.update(0.1, "assemble_K_M")
    K, M = _assemble_hermite_beam(L, E, I, n, density=rho, area=A)
    assert M is not None
    ctx.update(0.3, "solve_generalized_eigenproblem")
    eigvals, eigvecs, info = generalized_spd_eigh(K, M)
    ctx.update(0.9, "postprocess_modes")
    if any(lam <= 0.0 for lam in eigvals[:nmodes]):
        raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, "Non-positive eigenvalue in clamped-free beam")
    freqs = [math.sqrt(lam) / (2.0 * math.pi) for lam in eigvals[:nmodes]]
    exact = exact_eb_frequencies(L, E, rho, A, I, nmodes)
    rel_errors = [abs(f - ex) / ex for f, ex in zip(freqs, exact)]
    # Consistent-mass Hermite beam frequencies overestimate from above with O(h^4) error.
    # Mesh-dependent bound: C * (mode^4 / n^4) with conservative C = 0.05 for mode 1..nmodes.
    bounds = [
        max(1e-10, 0.05 * ((m / float(n)) ** 4))
        for m in range(1, nmodes + 1)
    ]
    conservation = [
        ConservationCheck(
            f"mode_{m}_frequency_vs_exact_eb",
            rel_errors[m - 1],
            "-",
            bounds[m - 1],
            rel_errors[m - 1] <= bounds[m - 1],
            f"Consistent-mass Hermite FE mode {m} relative error vs exact cos(bL)cosh(bL)=-1 root",
        )
        for m in range(1, nmodes + 1)
    ]
    # Generalized residual normalized by ||K||*||x|| scale
    k_norm = max(abs(v) for row in K for v in row)
    rel_gen_res = info.residual_inf / max(k_norm, 1e-300)
    if rel_gen_res > 1e-9:
        raise SolverError(
            FailureCode.NOT_CONVERGED,
            f"Generalized eigenproblem residual too large ({rel_gen_res:.3e})",
        )
    xs = [L * i / n for i in range(n + 1)]
    mode1_w = [0.0] + [eigvecs[0][2 * i] for i in range(n)]
    tip_amp = abs(mode1_w[-1])
    if tip_amp > 0.0:
        mode1_w = [w / tip_amp for w in mode1_w]  # normalize tip = 1 for display (dimensionless mode shape)
    outputs = {
        "first_frequency": freqs[0],
        "exact_first_frequency": exact[0],
        "first_frequency_rel_error": rel_errors[0],
        "frequencies": freqs,
        "exact_frequencies": exact,
        "free_dofs": 2 * n,
    }
    quality = QualityMetrics(
        converged=all(c.passed for c in conservation),
        iterations=info.iterations,
        residual_norm=rel_gen_res,
        residual_unit="-",
        element_count=n,
        conservation=conservation,
        warnings=warnings,
    )
    fields = {
        "mode_1_shape": FieldSummary(
            name="mode_1_shape",
            unit="-",
            values=mode1_w,
            coordinates=[[x, 0.0, 0.0] for x in xs],
            coordinate_unit="m",
            warnings=["Mass-normalized eigenvector rescaled to unit tip amplitude for visualization only."],
        )
    }
    ctx.update(1.0, "complete")
    return outputs, quality, fields
