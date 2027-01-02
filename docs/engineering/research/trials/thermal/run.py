"""Compare steady fin profiles from the existing Forge job queue and detached references."""

from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import json

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from ai_service.solvers import FailureCode, JobManager, SolverError, create_default_registry

SOLVER = "thermal.conduction_1d.steady_fv"
L, A, P, K = 0.1, 0.0001, 0.04, 20.0
BASE, AMBIENT = 360.0, 300.0
RISE = BASE - AMBIENT
TRAIN = tuple(range(5, 86, 10))
HOLDOUT = (7, 27, 47, 67, 83)
N = 100


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def verify_install():
    pin = json.loads(Path(__file__).with_name("src.json").read_text())[0]
    require(scipy.__version__ == "1.17.0" and np.__version__ == "2.3.5", "dependency drift")
    require(scipy.version.git_revision == pin["version"], "SciPy revision mismatch")
    root = Path(scipy.__file__).parent / "integrate" / "_ivp"
    for filename, expected in pin["runtime_blobs"].items():
        data = (root / filename).read_bytes()
        got = sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
        require(got == expected, f"implementation mismatch in {filename}")


def inputs(h, n=N):
    return dict(
        length=L,
        area=A,
        perimeter=P,
        conductivity=K,
        volumetric_heat=0.0,
        side_convection_coeff=h,
        ambient_temperature=AMBIENT,
        left_bc=dict(type="dirichlet", temperature=BASE),
        right_bc=dict(type="adiabatic"),
        element_count=n,
    )


def reference(h, n=N):
    """Constant-section insulated-tip fin. Positive power enters at x=0."""
    m = math.sqrt(h * P / (K * A))
    x = np.linspace(0, L, n + 1)
    temp = AMBIENT + RISE * np.cosh(m * (L - x)) / math.cosh(m * L)
    return temp, K * A * m * RISE * math.tanh(m * L)


def integrate(h, n, *, event=None):
    """Use a normalized tip condition and integrate in space towards the base."""
    b = L**2 * h * P / (K * A)
    reverse = np.linspace(1.0, 0.0, n + 1)
    sol = solve_ivp(
        lambda s, y: (y[1], b * y[0]),
        (1.0, 0.0),
        (1.0, 0.0),
        method="DOP853",
        rtol=1e-12,
        atol=1e-13,
        t_eval=reverse,
        events=event,
    )
    if sol.success and sol.status == 1:
        raise ValueError("terminal event truncated the fin")
    require(sol.status == 0 and sol.success and np.array_equal(sol.t, reverse), sol.message)
    require(np.isfinite(sol.y).all() and sol.y[0, -1] >= 1, "invalid terminal state")
    scale = RISE / sol.y[0, -1]
    return AMBIENT + scale * sol.y[0, ::-1], -K * A * scale * sol.y[1, -1] / L


def persisted_fin():
    """Submit the synthetic case, shut down the queue and read back from a fresh owner."""
    rev = "EXP-0211-fin-83-r1"
    with TemporaryDirectory() as directory:
        jobs = JobManager(create_default_registry(), directory)
        try:
            job = jobs.submit(SOLVER, inputs(83, 400), source_revision=rev)
            jid = job["job_id"]
            require(jobs.wait(jid, timeout=15)["state"] == "SUCCEEDED", "fin solve failed")
        finally:
            jobs.shutdown()
        replay = JobManager(create_default_registry(), directory)
        try:
            try:
                replay.get_result(jid, require_revision=rev + "-changed")
            except SolverError as error:
                require(error.code == FailureCode.STALE_REVISION, "wrong rejection")
            else:
                raise AssertionError("stale job accepted")
            result = replay.get_result(jid, require_revision=rev)
            require(
                result.provenance.source_revision == rev and result.solver_id == SOLVER,
                "lost revision or solver",
            )
            require(result.input_snapshot == inputs(83, 400), "changed normalized inputs")
            return result
        finally:
            replay.shutdown()


def compare():
    def stop_halfway(s, y):
        return s - 0.5

    stop_halfway.terminal = True
    try:
        integrate(83, 100, event=stop_halfway)
    except ValueError as error:
        require(str(error) == "terminal event truncated the fin", "unexpected event error")
    else:
        raise AssertionError("truncated profile accepted")

    reg = create_default_registry()
    try:
        reg.solve_sync(SOLVER, dict(inputs(0), left_bc=dict(type="adiabatic")))
    except SolverError as error:
        require(error.code == FailureCode.SINGULAR_SYSTEM, "wrong unanchored failure")
    else:
        raise AssertionError("unanchored fin accepted")

    fine = persisted_fin()
    errors = []
    for n in (25, 50, 100, 200, 400):
        result = (
            fine if n == 400 else reg.solve_sync(SOLVER, inputs(83, n), source_revision=f"grid-{n}")
        )
        field = result.fields["temperature_profile"]
        require(
            field.unit == "K"
            and field.coordinate_unit == "m"
            and result.units["left_heat_in"] == "W",
            "units",
        )
        require(
            np.allclose(
                np.asarray(field.coordinates)[:, 0], np.linspace(0, L, n + 1), atol=1e-14, rtol=0
            ),
            "grid",
        )
        require(
            result.quality.converged and result.outputs["energy_imbalance"] < 1e-8, "conservation"
        )
        require(result.outputs["temperatures"] == field.values, "field discrepancy")
        exact, q = reference(83, n)
        errors.append(float(np.max(np.abs(field.values - exact))))
    orders = [math.log2(a / b) for a, b in zip(errors, errors[1:])]
    require(all(1.95 < p < 2.05 for p in orders), "mesh order")
    temp, power = integrate(83, 400)
    require(np.max(np.abs(temp - exact)) < 1e-9 and abs(q - power) < 1e-9, "ODE versus analytic")
    require(
        np.max(np.abs(temp - fine.outputs["temperatures"])) < 0.0002
        and abs(power - fine.outputs["left_heat_in"]) < 0.0001,
        "job versus ODE",
    )
    return dict(
        tip_K=float(temp[-1]),
        power_W=float(power),
        fv_power_W=fine.outputs["left_heat_in"],
        fv_max_error_K=errors[-1],
        min_order=min(orders),
    )


def fit(rank):
    """Reduce the *free* finite-volume equations. The enforced base stays fixed."""
    reg = create_default_registry()
    snapshots = [
        reg.solve_sync(SOLVER, inputs(h), source_revision=f"train-{h}")
        .fields["temperature_profile"]
        .values
        for h in TRAIN
    ]
    modes = np.linalg.svd(np.asarray(snapshots).T[1:] - BASE, full_matrices=False)[0][:, :rank]
    dx = L / N
    weights = np.full(N, P * dx)
    weights[-1] *= 0.5
    # Each edge contributes kA/dx * (difference of trial basis values)^2.
    jumps = np.diff(modes, axis=0, prepend=np.zeros((1, rank)))
    conduct = (K * A / dx) * (jumps.T @ jumps)
    loss = modes.T @ (weights[:, None] * modes)
    load = -RISE * (modes.T @ weights)

    def predict(h):
        if not TRAIN[0] <= h <= TRAIN[-1]:
            raise ValueError("outside training interval")
        coefficients = np.linalg.solve(conduct + h * loss, h * load)
        return np.r_[BASE, BASE + modes @ coefficients]

    return predict


def assess(predict):
    errors, imbalances = [], []
    for h in HOLDOUT:
        temp = predict(h)
        exact, _ = reference(h)
        errors.append(float(np.max(np.abs(temp - exact))))
        dx = L / N
        # Half-cell at the base contributes side loss as well as conduction.
        incoming = (K * A / dx) * (temp[0] - temp[1]) + h * P * dx * RISE / 2
        side = h * P * dx * np.trapezoid(temp - AMBIENT)
        require(incoming > 0 and np.isfinite(temp).all(), "invalid reduced solution")
        imbalances.append(float(abs(incoming - side) / incoming))
    return max(errors), max(imbalances)


def reduced():
    require(not set(TRAIN).intersection(HOLDOUT), "leaked parameter")
    model = fit(4)
    try:
        model(86)
    except ValueError as error:
        require(str(error) == "outside training interval", "wrong extrapolation refusal")
    else:
        raise AssertionError("extrapolation accepted")
    error, residual = assess(model)
    bad_error, _ = assess(fit(1))
    require(error < 0.1 and residual < 0.001, "held-out prediction failed")
    require(bad_error > 0.1, "rank-one negative lost sensitivity")
    return dict(max_error_K=error, max_relative_imbalance=residual, rank_one_error_K=bad_error)


def run(experiment=None):
    verify_install()
    routines = {"EXP-0211": compare, "EXP-0212": reduced}
    if experiment is not None:
        return {experiment: routines[experiment]()}
    return {k: f() for k, f in routines.items()}
