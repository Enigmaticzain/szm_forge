"""Scoped W37 controls. Forge computes the detached solves. No telemetry is published."""

from hashlib import sha256
from math import exp, fsum, isclose, isfinite, log, sqrt

from ai_service.solvers.dynamics import rk4_step
from ai_service.solvers.errors import FailureCode, SolverError
from ai_service.solvers.linalg import cholesky_solve, jacobi_eigh, lu_solve, matvec
from ai_service.solvers.units import to_si


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def close(value, reference, tol=1e-10):
    require(isclose(value, reference, rel_tol=0, abs_tol=tol), (value, reference))


def refuse(action, error=ValueError):
    try:
        action()
    except error as problem:
        if isinstance(problem, SolverError):
            require(problem.code == FailureCode.SINGULAR_SYSTEM, "unexpected solver failure")
        return
    raise AssertionError("negative control accepted")


def acceleration(torque, inertia):
    # Energy and torque have identical dimensions. Admit only explicit torque tags.
    if torque.get("unit") not in {"N*m", "mN*m", "kN*m"} or inertia.get("unit") != "kg*m^2":
        raise ValueError("requires torque and mass moment of inertia")
    if any(
        type(q.get("value")) not in (float, int) or not isfinite(q["value"])
        for q in (torque, inertia)
    ):
        raise ValueError("invalid rotor input")
    j = to_si(inertia, "kg*m^2")
    if j <= 0:
        raise ValueError("inertia must be positive")
    a = to_si(torque, "N*m") / j
    if not isfinite(a):
        raise ValueError("nonfinite acceleration")
    return a


def advance(state, alpha, drag, dt):
    # Fixed axis, oriented angle in rad, drag denotes c/J in inverse seconds.
    def derivative(_time, values):
        return [values[1], alpha - drag * values[1]]

    return rk4_step(derivative, 0.0, state, dt)


def rotor():
    torque = dict(value=2.0, unit="N*m")
    inertia = dict(value=0.5, unit="kg*m^2")
    refuse(lambda: acceleration(torque, dict(inertia, value=0.0)))
    refuse(lambda: acceleration(dict(torque, unit="J"), inertia))
    a = acceleration(torque, inertia)
    close(a, 4.0)
    for n in (1, 30, 300):
        state = [0.0, 0.0]
        for _ in range(n):
            state = advance(state, a, 0.0, 3 / n)
        angle, speed = state
        close(angle, 18.0)
        close(speed, 12.0)
        close(0.5 * speed, 2.0 * 3)
        close(0.25 * speed**2, 2.0 * angle)
    close(acceleration(dict(value=-2000.0, unit="mN*m"), inertia), -4.0)
    return dict(acceleration=a, speed=speed, angle=angle, work=2.0 * angle)


def fit_drag(t, w):
    if len(t) != len(w) or len(t) < 2 or any(not isfinite(x) for x in (*t, *w)):
        raise ValueError("invalid trace")
    if any(a >= b for a, b in zip(t, t[1:])) or any(x <= 0 for x in w):
        raise ValueError("timestamps must increase within one positive coastdown segment")
    # Mean-centering decouples the intercept and slope. Log ratios are dimensionless.
    shifted = [x - fsum(t) / len(t) for x in t]
    values = [log(x / w[0]) for x in w]
    slope = fsum(x * y for x, y in zip(shifted, values, strict=True)) / fsum(x * x for x in shifted)
    if slope >= 0:
        raise ValueError("no decay")
    return -slope


def coastdown():
    k = fit_drag([0.0, 1.0, 2.0], [100.0, 50.0, 25.0])
    for bad in (0.0, -25.0):
        refuse(lambda: fit_drag([0.0, 1.0, 2.0], [100.0, 50.0, bad]))
    close(k, log(2.0))
    errors = []
    for n in (8, 16, 32):
        state = [0.0, 25.0]
        for _ in range(n):
            state = advance(state, 0.0, k, 1 / n)
        errors.append(abs(state[1] - 25.0 * exp(-k)))
    require(all(15 < a / b < 18 for a, b in zip(errors, errors[1:])), "decay refinement")
    close(state[1], 12.5, 1e-7)
    return dict(rate=k, forecast=state[1], max_step_error=errors[0])


def fuse(x, p, z, r):
    if any(not isfinite(v) for v in (x, p, z, r)) or p <= 0 or r <= 0:
        raise ValueError("require finite readings and positive independent variances")
    # Solve for the gain rather than forming an explicit covariance inverse.
    (gain,), info = cholesky_solve([[p + r]], [p])
    close(info.residual_inf, 0.0)
    return x + gain * (z - x), (1 - gain) ** 2 * p + gain**2 * r


def fusion():
    refuse(lambda: fuse(10, 0, 14, 0))
    mean, var = fuse(10.0, 3.0, 14.0, 1.0)
    # Compare the Joseph update with the independent precision-weighted posterior.
    close(var, 1 / (1 / 3 + 1))
    close(mean, (10 / 3 + 14) * var)
    return dict(speed=mean, variance=var)


def score(residual, covariance):
    weights, _ = cholesky_solve(covariance, residual)
    return fsum(x * y for x, y in zip(residual, weights, strict=True))


def innovation():
    refuse(lambda: score([1, 1], [[1, 2], [2, 1]]), SolverError)
    nis = score([6.0], [[4.0]])
    close(nis, (6 / 2) ** 2)
    predicted = 10.0
    updated = predicted if nis > 6.63 else fuse(predicted, 3.0, 16.0, 1.0)[0]
    require(updated == predicted, "outlier entered state")
    return dict(nis=nis, change=updated - predicted)


def observable():
    # State scaling is one radian and one radian per second, sample period one second.
    transition = [[1.0, 1.0], [0.0, 1.0]]

    def stack(c):
        return [c, matvec(list(zip(*transition)), c)]

    angles = stack([1.0, 0.0])
    speeds = stack([0.0, 1.0])
    answer, info = lu_solve(angles, [2.0, 5.0])
    close(info.residual_inf, 0.0)
    close(answer[0], 2.0)
    close(answer[1], 3.0)
    refuse(lambda: lu_solve(speeds, [3.0, 3.0]), SolverError)
    require(matvec(speeds, [20.0, 3.0]) == matvec(speeds, [2.0, 3.0]), "hidden angle")

    def rank2(rows):
        (a, b), (c, d) = rows
        return 2 if a * d != b * c else int(any((a, b, c, d)))

    return dict(angle_rank=rank2(angles), speed_rank=rank2(speeds), speed=answer[1])


def identifiability():
    rows = [[1.0, 2.0], [2.0, 4.0]]
    transpose = list(zip(*rows))
    gram = [matvec(transpose, col) for col in transpose]
    eigenvalues, vectors, info = jacobi_eigh(gram)
    close(info.residual_inf, 0.0)
    close(eigenvalues[0], 0.0)
    close(eigenvalues[1], 25.0)
    null_error = max(map(abs, matvec(rows, vectors[0])))
    close(null_error, 0.0)
    refuse(lambda: lu_solve(rows, [3.0, 6.0]), SolverError)
    require(matvec(rows, [1.0, 1.0]) == matvec(rows, [2.0, 0.5]), "nonunique parameter pair")
    return dict(
        rank=sum(x > 1e-12 for x in eigenvalues),
        largest=sqrt(eigenvalues[-1]),
        null_error=null_error,
    )


def recovery():
    # Tick denotes the end of a step. Correction belongs after integration at tick 17.
    a = acceleration(dict(value=2.0, unit="N*m"), dict(value=0.5, unit="kg*m^2"))
    dt = 0.1
    model = sha256(f"rotor-rk4-v1|{a}|0.5|2|{dt}|post-step-rad/s".encode()).hexdigest()
    first = (0, (0.0, 0.0), model)

    def simulate(checkpoint, correct):
        tick, values, revision = checkpoint
        if revision != model or (correct and tick >= 17):
            raise ValueError("incompatible or stale predictor checkpoint")
        state = list(values)
        snapshots = {}
        for end in range(tick + 1, 31):
            state = advance(state, a, 0.0, dt)
            if correct and end == 17:
                state[1] += 1.0
            if end % 10 == 0:
                snapshots[end] = (end, tuple(state), model)
        return snapshots

    baseline = simulate(first, False)
    ordered = simulate(first, True)
    replayed = simulate(baseline[10], True)
    require(ordered[30] == replayed[30] and ordered[20] == replayed[20], "replay mismatch")
    refuse(lambda: simulate((10, baseline[10][1], "other"), True))
    refuse(lambda: simulate(baseline[20], True))
    angle, speed = replayed[30][1]
    close(angle, 18.0 + (30 - 17) * dt)
    close(speed, 13.0)
    return dict(angle=angle, speed=speed, stale_delta=angle - baseline[30][1][0])


def cross_axis():
    solution, info = lu_solve([[1.0, 0.1], [0.0, 1.0]], [2.3, 3.0])
    close(info.residual_inf, 0.0)
    close(solution[0], 2.3 - 0.1 * 3)
    close(solution[1], 3.0)
    refuse(lambda: lu_solve([[1.0, 0.1], [2.0, 0.2]], [2.3, 4.6]), SolverError)
    return dict(ax=solution[0], ay=solution[1])


def residuals(predicted, observed):
    if len(dict(predicted)) != len(predicted) or len(dict(observed)) != len(observed):
        raise ValueError("duplicate sample time")
    p, z = dict(predicted), dict(observed)
    delta = [p[t] - z[t] for t in sorted(p.keys() & z.keys())]
    if not delta or not all(map(isfinite, delta)):
        raise ValueError("missing or unusable overlap")
    return dict(
        count=len(delta),
        bias=fsum(delta) / len(delta),
        rmse=sqrt(fsum(v * v for v in delta) / len(delta)),
    )


def residual():
    predicted = [(0, 2.0), (1, 5.0), (2, 8.0)]
    held_out = [(2, 9.0), (0, 1.0), (1, 5.0)]
    refuse(lambda: residuals(predicted, [(3, 9.0)]))
    refuse(lambda: residuals(predicted, held_out + [(0, 2.0)]))
    error = residuals(predicted, held_out)
    close(error["bias"], 0.0)
    close(error["rmse"], sqrt(2 / 3))
    return error


RUNNERS = {
    "EXP-0251": rotor,
    "EXP-0252": coastdown,
    "EXP-0253": fusion,
    "EXP-0254": innovation,
    "EXP-0255": observable,
    "EXP-0256": identifiability,
    "EXP-0257": recovery,
    "EXP-0258": cross_axis,
    "EXP-0259": residual,
}


def run(experiment):
    return {experiment: RUNNERS[experiment]()}
