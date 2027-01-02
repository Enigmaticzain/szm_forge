"""Independent controls for annual transients, sections and rough-pipe friction."""

from contextlib import contextmanager
import json
from math import exp, isclose, log2, log10, pi, sin, sqrt

from ai_service.solvers.beam import rect_properties
from ai_service.solvers.contracts import SolveContext
from ai_service.solvers.dynamics import rk4_step
from ai_service.solvers.fluids import solve_pipe_pressure_loss
from ai_service.solvers.linalg import lu_solve, matvec


def require(ok, message):
    if not ok:
        raise AssertionError(message)


@contextmanager
def rejected():
    try:
        yield
    except ValueError:
        return
    raise AssertionError("invalid control accepted")


def decay(y, t, h, rate=1.0):
    return rk4_step(lambda _, s: [-rate * s[0]], t, [y], h)[0]


def reset(y, history, instant):
    if instant in history:
        raise ValueError("event already applied")
    history.append(instant)
    return 0.5 * y


def restart():
    y = 1.0
    trace = [(0.0, y)]
    seen = []
    for i in range(10):
        y = decay(y, i / 10, 0.1)
        trace.append(((i + 1) / 10, y))
        if i == 4:
            y = reset(y, seen, 0.5)
            trace.append((0.5, y))
    with rejected():
        reset(y, seen, 0.5)
    jumps = sum(a[0] == b[0] and a[1] != b[1] for a, b in zip(trace, trace[1:]))
    require(abs(y - exp(-1) / 2) < 2e-7 and jumps == 1, "event or step error")
    return dict(final=y, jumps=jumps)


def embedded():
    t = 0.0
    y = 1.0
    errors = []
    for h in (0.2, 0.1):
        predictor = y - h * y
        corrected = y - h * (predictor + y) / 2
        errors.append(abs(predictor - corrected))
        if errors[-1] > 0.01:
            require((t, y) == (0.0, 1.0), "rejected step mutated state")
            continue
        y, t = corrected, t + h
    require(t == 0.1 and 0.2 + 0.1 != t, "rejected increment retained")
    return dict(rejected_error=errors[0], accepted_error=errors[1], time=t)


def stiff():
    y = 1.0
    for n in range(10):
        z = lu_solve([[1 + 1000 * 0.01]], [y])[0][0]
        require(0 < z < y and isclose(z, 11 ** (-n - 1)), "backward decay")
        y = z
    explicit = 1 - 0.01 * 1000
    require(abs(explicit) > 1, "unstable explicit step approved")
    return dict(first=lu_solve([[11.0]], [1.0])[0][0], explicit=explicit)


def ringing():
    half = 0.5 * 0.01 * 500
    z = lu_solve([[1 + half]], [1 - half])[0][0]
    require(-1 < z < 0 and z * z > 0, "bounded ringing lost")
    return dict(ratio=z, monotone=int(0 <= z <= 1))


def bdf():
    def advance(t0, t1, t2):
        h = t2 - t1
        if h <= 0 or not isclose(t1 - t0, h):
            raise ValueError("nonuniform history")
        return (4 * t1**2 - t0**2 + 2 * h * 2 * t2) / 3

    with rejected():
        advance(0, 0.1, 0.25)
    return dict(state=advance(0, 0.1, 0.2))


def verlet():
    def integrate(h):
        if not 0 < h < 2:
            raise ValueError("outside oscillator stability region")
        x, v, err = 1.0, 0.0, 0.0
        for _ in range(12567):
            v -= h * x / 2
            x += h * v
            v -= h * x / 2
            err = max(err, abs((v * v + x * x - 1) / 2))
        return err

    with rejected():
        integrate(2.1)
    error = integrate(0.05)
    require(0 < error < 0.0004, "bounded energy")
    return dict(peak=error)


def newmark():
    def step(a):
        k, h = 4.0, 0.1
        if a != -k:
            raise ValueError("unbalanced initial acceleration")
        x = lu_solve([[1 + k * h * h / 4]], [1 + h * h * a / 4])[0][0]
        v = h * (a - k * x) / 2
        return dict(displacement=x, energy=(v * v + k * x * x) / 2)

    with rejected():
        step(0)
    return step(-4)


def impact():
    def find(initial_v, gravity):
        state = [4.905, initial_v]
        for i in range(6):
            y, v = state
            state = rk4_step(lambda _, s: [s[1], -gravity], 0.3 * i, state, 0.3)
            if y > 0 >= state[0] and state[1] < 0:
                dt = 2 * y / (sqrt(v * v + 2 * gravity * y) - v)
                require(0 <= dt <= 0.3, "impact bracket")
                return dict(time=0.3 * i + dt, speed=gravity * dt - v)
        raise ValueError("no downward crossing")

    with rejected():
        find(2.0, -9.81)
    return find(0.0, 9.81)


def restitution():
    seen = set()

    def collide(t, v):
        if v >= 0 or t in seen:
            raise ValueError("invalid contact")
        seen.add(t)
        speed = -0.75 * v
        return dict(speed=speed, loss=0.5 * 2 * (v * v - speed * speed))

    result = collide(1.0, -4)
    with rejected():
        collide(1.0, -4)
    return result


def dense():
    def evaluate(start, end, t):
        if start != end:
            raise ValueError("discontinuous segment")
        u = t / 2
        return 8 * (3 * u * u - 2 * u**3) + 2 * 12 * (u**3 - u * u)

    with rejected():
        evaluate(1, 2, 0.5)
    return dict(sample=evaluate(1, 1, 0.5))


def pulse():
    # Split the nominal grid before any derivative evaluation.
    times = sorted({0.0, 0.01, 0.02, 0.03, 0.012, 0.017})
    velocity = 0.0
    for a, b in zip(times, times[1:]):
        acc = 100.0 if 0.012 <= (a + b) / 2 < 0.017 else 0.0
        velocity = rk4_step(lambda t, s: [acc], a, [velocity], b - a)[0]
    naive = sum(1.0 for t in (0.0, 0.01, 0.02) if 0.012 <= t < 0.017)
    require(naive == 0 and velocity > 0, "missed pulse not detected")
    return dict(increment=velocity)


def project():
    def correct(x, y):
        norm = sqrt(x * x + y * y)
        if not norm:
            raise ValueError("degenerate link")
        a, b = x / norm, y / norm
        tangent = [[1 - a * a, -a * b], [-a * b, 1 - b * b]]
        vx, vy = matvec(tangent, [1.0, 0.0])
        twice = matvec(tangent, [vx, vy])
        require(abs(a) > 0 and abs(a * vx + b * vy) < 1e-12, "radial component")
        require(isclose(twice[0], vx) and isclose(twice[1], vy), "projection drift")
        return dict(x=2 * a, y=2 * b, vx=vx, vy=vy, tangency=2 * (a * vx + b * vy))

    with rejected():
        correct(0, 0)
    return correct(3, 4)


def newton():
    def iterate(x):
        if x <= 0:
            raise ValueError("positive branch required")
        for _ in range(20):
            f = x * x + x - 2
            if abs(f) < 1e-12:
                return dict(state=x, residual=abs(f))
            x += lu_solve([[2 * x + 1]], [-f])[0][0]
        raise AssertionError("iteration budget")

    with rejected():
        iterate(-2)
    return iterate(2.0)


def jacobian():
    def f(x, y):
        return x * y, x * x + y

    h = 1e-5
    cols = []
    for u, v in [(h, 0), (0, h)]:
        cols.append(
            [(a - b) / (2 * h) for a, b in zip(f(2 + u, 3 + v), f(2 - u, 3 - v), strict=True)]
        )
    require(abs(cols[0][1] - 2) > 1, "transposed gradient accepted")
    return dict(xx=cols[0][0], xy=cols[1][0], yx=cols[0][1], yy=cols[1][1])


def diffusion():
    def high_mode(h):
        mu = 1e-5 * h / 0.001**2
        return 1 - 4 * mu

    require(abs(high_mode(0.06)) > 1 and abs(high_mode(0.049)) < 1, "Nyquist mode")
    return dict(bound=0.001**2 / (2e-5), bad=high_mode(0.06))


def refinement():
    def estimate(times, values):
        if len(set(times)) != 1:
            raise ValueError("unmatched observation time")
        a, b, c = values
        p = log2((a - b) / (b - c))
        return dict(order=p, error=abs(b - c) / (2**p - 1))

    data = [1.04, 1.01, 1.0025]
    with rejected():
        estimate((1.0, 1.0, 0.9), data)
    return estimate((1.0, 1.0, 1.0), data)


def scaled():
    ratios = [abs(v) / tol for v, tol in ((0.2, 1.0), (0.02, 0.01))]
    require(ratios[0] < 1 < ratios[1] and max(ratios) > 1, "distance failure hidden")
    return dict(worst=max(ratios), failed=ratios.index(max(ratios)) + 1)


def cycles():
    def compare(a, b, shift):
        if shift:
            raise ValueError("unmatched phase")
        return max(abs((sin(i * pi / 32) + a) - (sin(i * pi / 32) + b)) for i in range(64))

    with rejected():
        compare(0.01, 0.009, 1)
    offsets = [0.2, 0.05, 0.01, 0.009]
    diffs = [compare(a, b, 0) for a, b in zip(offsets, offsets[1:])]
    require([d < 0.005 for d in diffs] == [False, False, True], "premature steady state")
    return dict(last=diffs[-1], previous=diffs[-2])


def checkpoint():
    def advance(state, end):
        if state["rate"] != 1.0:
            raise ValueError("solver coefficients changed")
        while state["t"] < end:
            t = state["t"]
            stop = min(t + state["h"], end, state["event"] or end)
            h = (stop - t) / 100
            y = state["y"]
            trial = decay(y, t / 100, h)
            refined = decay(decay(y, t / 100, h / 2), t / 100 + h / 2, h / 2)
            err = abs(refined - trial)
            if err > 1e-6:
                state["h"] //= 2
                require(state["h"] > 0, "step underflow")
                continue
            state.update(t=stop, y=refined, h=20 if err < 1e-8 else 10)
            state["steps"].append(stop)
            if stop == state["event"]:
                state.update(y=reset(refined, state["seen"], stop), event=None)
        return state

    def start():
        return dict(t=0, y=1.0, h=10, rate=1.0, event=50, seen=[], steps=[])

    full = advance(start(), 100)
    mid = json.loads(json.dumps(advance(start(), 40)))
    require(40 in full["steps"] and mid["event"] == 50, "checkpoint changed step sequence")
    with rejected():
        advance(dict(mid, rate=2.0), 100)
    restored = advance(mid, 100)
    require(restored["steps"] == full["steps"] and restored["seen"] == [50], "restart lost memory")
    delta = abs(restored["y"] - full["y"])
    require(delta <= 1e-10, "checkpoint replay drift")
    return dict(delta=delta, terminal=restored["y"])


def maximum():
    def f(t):
        return 2 - (t - 0.35) ** 2

    # Secant on the affine derivative reconstructed from three response samples.
    a = 2 * (f(1) - 2 * f(0.5) + f(0))
    b = f(1) - f(0) - a
    t = -b / (2 * a)
    require(0 < t < 1 and f(t) > max(f(0), f(1)), "missed interior peak")
    return dict(time=t, peak=f(t))


def rk4():
    y = 1.0
    for n in range(40):
        y = decay(y, n / 40, 1 / 40, 2.0)
    require(abs(decay(1.0, 0.0, 2.0, 2.0)) > 1, "coarse instability")
    return dict(final=y)


def reactions():
    def solve(unit):
        if unit != "N/m":
            raise ValueError("line load expected")
        q, L = 600.0, 2.0
        (a, b), _ = lu_solve([[1.0, 1.0], [0.0, L]], [q * L, q * L**2 / 2])
        x = a / q
        return dict(left=a, right=b, moment=a * x - q * x * x / 2)

    with rejected():
        solve("N")
    return solve("N/m")


def section():
    _, inertia, c = rect_properties(0.02, 0.04)
    stresses = [200 * y / inertia / 1e6 for y in (-c, 0.0, c)]
    _, wrong, _ = rect_properties(0.04, 0.02)
    require(not isclose(wrong, inertia) and isclose(inertia / wrong, 4.0), "stale section inertia")
    return dict(bottom=stresses[0], neutral=stresses[1], top=stresses[2])


def pipe():
    def residual(f):
        return 1 / sqrt(f) + 2 * log10(0.001 / 3.7 + 2.51 / (100000 * sqrt(f)))

    lo, hi = 0.005, 0.1
    for _ in range(60):
        mid = (lo + hi) / 2
        if residual(mid) > 0:
            lo = mid
        else:
            hi = mid
    args = dict(
        length=15.0,
        diameter=0.05,
        density=1000.0,
        dynamic_viscosity=0.001,
        volumetric_flow=pi * 0.05**2 / 2,
        roughness=0.00005,
        gravity=9.81,
        turbulent_correlation="colebrook",
        transition_policy="reject",
    )
    row, q, _ = solve_pipe_pressure_loss(args, SolveContext())
    f = row["darcy_friction_factor"]
    require(q.converged and abs(f - mid) < 1e-10, "inconsistent Darcy solution")
    args["volumetric_flow"] *= 0.008
    slow, _, _ = solve_pipe_pressure_loss(args, SolveContext())
    require(
        slow["flow_regime"] == "laminar" and slow["correlation_used"] == "hagen_poiseuille_exact",
        "turbulent law at Re=800",
    )
    return dict(factor=f, residual=abs(residual(f)), laminar=slow["darcy_friction_factor"])


METHODS = (
    restart,
    embedded,
    stiff,
    ringing,
    bdf,
    verlet,
    newmark,
    impact,
    restitution,
    dense,
    pulse,
    project,
    newton,
    jacobian,
    diffusion,
    refinement,
    scaled,
    cycles,
    checkpoint,
    maximum,
    rk4,
    reactions,
    section,
    pipe,
)


def run(experiment):
    i = int(experiment.split("-")[1]) - 281
    if not 0 <= i < len(METHODS):
        raise ValueError("unknown control")
    return {experiment: METHODS[i]()}
