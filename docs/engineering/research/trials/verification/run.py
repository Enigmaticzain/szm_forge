"""Independent load, pressure and material removal controls for existing Forge entry points."""

from math import isclose, log10, pi

from ai_service.solvers.beam import solve_cantilever_fe_static
from ai_service.solvers.contracts import SolveContext
from ai_service.solvers.errors import FailureCode, SolverError
from ai_service.solvers.fluids import solve_pipe_pressure_loss


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def beam():
    inp = dict(
        length=1.0,
        width=0.02,
        height=0.04,
        youngs_modulus=2e11,
        tip_force=0.0,
        distributed_load=120.0,
        poisson_ratio=0.3,
    )
    # Equilibrium gives M0=60 N m, independent of the mesh. Use the section modulus.
    stress = 60 / (0.02 * 0.04**2 / 6)
    tip = 120 / (8 * 2e11 * (0.02 * 0.04**3 / 12))
    errors = []
    for n in (1, 2, 4, 8, 16):
        v, q, fields = solve_cantilever_fe_static(dict(inp, element_count=n), SolveContext())
        require(q.converged and all(c.passed for c in q.conservation), "equilibrium controls")
        require(isclose(v["reaction_force"], -120, abs_tol=1e-7), "applied resultant")
        require(isclose(v["reaction_moment"], -60, abs_tol=1e-7), "root moment")
        require(isclose(v["tip_deflection"], tip, abs_tol=1e-12), "tip")
        require(fields["deflection_profile"].unit == "m", "profile scale")
        errors.append(abs(v["recovered_root_stress"] / stress - 1))
    # A coarse result passes the solver's nodal and balance checks but fails the stress budget.
    require(errors[0] > 0.15 and errors[-1] < 0.001, "stress gate")
    ratios = [a / b for a, b in zip(errors[:-1], errors[1:], strict=True)]
    require(all(isclose(x, 4, rel_tol=1e-7) for x in ratios), "stress order")
    return dict(coarse_relative=errors[0], fine_relative=errors[-1], tip=tip, min_ratio=min(ratios))


def friction(re, rr):
    # Bisection in Darcy f, independent of the solver's Newton update in 1/sqrt(f).
    require(re > 4000 and 0 <= rr < 0.05, "rough pipe regime")

    def residual(f):
        return f ** (-0.5) + 2 * log10(rr / 3.7 + 2.51 / (re * f**0.5))

    lo, hi = 0.001, 0.2
    require(residual(lo) > 0 > residual(hi), "no bracket")
    for _ in range(60):
        mid = (lo + hi) / 2
        if residual(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def pipe():
    def solve(correlation):
        inputs = dict(
            length=15.0,
            diameter=0.05,
            density=1000.0,
            dynamic_viscosity=0.001,
            volumetric_flow=2 * pi * 0.05**2 / 4,
            roughness=0.0001,
            gravity=9.81,
            turbulent_correlation=correlation,
            transition_policy="reject",
        )
        return solve_pipe_pressure_loss(inputs, SolveContext())

    f = friction(100000, 0.002)
    dp = f * (15 / 0.05) * 1000 * 2**2 / 2
    v, q, _ = solve("colebrook")
    require(q.converged and v["flow_regime"] == "turbulent_rough", "regime")
    require(isclose(v["pressure_drop"], dp, rel_tol=1e-9), "loss")
    require(isclose(v["head_loss"] * 9.81 * 1000, dp, rel_tol=1e-9), "head or density")
    require(isclose(v["friction_power_loss"], dp * pi * 0.05**2 / 2, rel_tol=1e-9), "power")
    try:
        solve("blasius")
    except SolverError as error:
        require(
            error.code == FailureCode.OUT_OF_RANGE and "smooth pipe" in str(error), "wrong refusal"
        )
    else:
        raise AssertionError("rough wall accepted as smooth")
    return dict(
        darcy=v["darcy_friction_factor"],
        pressure=v["pressure_drop"],
        power=v["friction_power_loss"],
    )


def through():
    from ..geometry.run import verify_install

    verify_install()
    from fastapi.testclient import TestClient
    from cad_service.main import app

    with TestClient(app) as client:

        def cut(t, span):
            spec = dict(
                kind="boolean",
                op="cut",
                a=dict(kind="box", length=100, width=60, height=t),
                b=dict(kind="box", length=30, width=8, height=span),
            )
            r = client.post("/cad/mass-properties", json=dict(spec=spec))
            require(r.status_code == 200, "cut response")
            v = r.json()
            require(v["kernel"] == "manifold" and v["exact"] is False and v["watertight"], "mesh")
            require(v["units"]["volume"] == "mm^3", "CAD units")
            return v["volume_mm3"]

        thin = cut(5, 7)
        thick = cut(12, 14)
        stale = cut(12, 7)
    require(isclose(thin, 5760 * 5) and isclose(thick, 5760 * 12), "through both revisions")
    require(isclose(stale - thick, 1200), "old depth must leave solid material")
    return dict(thin=thin, thick=thick, residual=stale - thick)


def run(experiment):
    return {experiment: {"EXP-0241": beam, "EXP-0242": pipe, "EXP-0243": through}[experiment]()}
