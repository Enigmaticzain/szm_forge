"""Supplemental CPU comparisons against installed SciPy. No import from downloaded sources."""

from contextlib import contextmanager
from math import exp, isclose, log, pi, sin, sqrt
from hashlib import sha1
from importlib.metadata import distribution
import json
from time import perf_counter
import tracemalloc

from ..environment import snapshot
from ... import register as reg


@contextmanager
def reject(*errors):
    try:
        yield
    except errors:
        return
    raise AssertionError("deliberately invalid input survived")


def compare():
    import numpy as np
    from numpy.testing import assert_allclose as close
    from scipy import integrate, interpolate, linalg, optimize, signal, sparse, stats

    check = reg.check
    results = {}

    def emit(case, **observed):
        check(case not in results, case)
        results[case] = {name: float(value) for name, value in observed.items()}

    a = np.array([[2.0, 1.0], [1.0, 3.0]])
    b = np.array([5.0, 5.0])
    x = linalg.solve(a, b, assume_a="gen")
    err = linalg.norm(a @ x - b) / (linalg.norm(a) * linalg.norm(x) + linalg.norm(b))
    close(x, [2, 1], rtol=0, atol=1e-10)
    check(err < 1e-12, "linear residual")
    with reject(linalg.LinAlgError):
        linalg.solve([[2, 1], [4, 2]], [5, 5])
    emit("W14-01", residual=err, x=x[0], y=x[1])

    def condition(scale):
        values = linalg.svdvals(np.diag([1.0, scale]))
        if values[-1] == 0:
            raise ValueError("singular")
        return values[0] / values[-1]

    with reject(ValueError):
        condition(0)
    cond = condition(1e-10)
    close(cond, 1e10, rtol=1e-3)
    check(cond > 1e8, "expected condition warning")
    emit("W14-02", condition=cond)

    def reference(matrix):
        if not np.array_equal(matrix, matrix.T):
            raise ValueError("nonsymmetric")
        linalg.cholesky(matrix)
        return sparse.linalg.spsolve(sparse.csc_matrix(matrix), [1.0, 0.0, 1.0])

    tri = 2 * np.eye(3) - np.eye(3, k=1) - np.eye(3, k=-1)
    with reject(ValueError):
        reference(tri + np.eye(3, k=1))
    u = reference(tri)
    close(u, [1] * 3, atol=1e-9, rtol=0)
    emit("W14-03", max_error=max(abs(u - 1)))

    bracket = [1.0, 2.0]

    def residual(z):
        value = z**3 - 2
        bracket[int(value > 0)] = z
        return value

    root = optimize.bisect(residual, 1, 2, xtol=1e-10)
    check(
        bracket[0] ** 3 <= 2 <= bracket[1] ** 3 and bracket[1] - bracket[0] < 1e-8, "lost bracket"
    )
    with reject(ValueError):
        optimize.bisect(lambda z: z**3 - 2, 2, 3)
    close(root, 2 ** (1 / 3), rtol=0, atol=1e-8)
    emit("W14-04", root=root, bracket_width=bracket[1] - bracket[0])

    def newton(limit):
        state = np.array([3.0, 2.0])
        history = []
        for i in range(limit + 1):
            x, y = state
            f = np.array([x * x + y * y - 25, x - y - 1])
            history.append(linalg.norm(f))
            if history[-1] < 1e-10:
                return state, history
            if i == limit:
                break
            direction = linalg.solve([[2 * x, 2 * y], [1, -1]], -f)
            for step in (1.0, 0.5, 0.25, 0.125):
                z, w = state + step * direction
                if linalg.norm([z * z + w * w - 25, z - w - 1]) < history[-1]:
                    state = np.array([z, w])
                    break
            else:
                raise ValueError("no descent")
        raise RuntimeError("iteration budget")

    with reject(RuntimeError):
        newton(1)
    state, history = newton(12)
    close(state, [4, 3], rtol=0, atol=1e-8)
    check(np.all(np.diff(history) < 0), "residual growth")
    emit("W14-05", x=state[0], y=state[1], iterations=len(history) - 1)

    def finite(z):
        if not np.isfinite(z):
            raise ValueError("nonfinite sample")
        return z

    with reject(ValueError):
        integrate.quad(lambda x: finite(np.nan if x == pi / 2 else sin(x)), 0, pi)
    total, estimate = integrate.quad(sin, 0, pi, epsabs=1e-9)
    close(total, 2, rtol=0, atol=1e-7)
    emit("W14-06", integral=total, error_estimate=estimate)
    y = 1.0
    for _ in range(2):
        y = linalg.solve([[11.0]], [y])[0]
    close(y, 1 / 121, atol=1e-10, rtol=0)
    check(abs(y - exp(-20)) > 0.008, "stability mistaken for accuracy")
    emit("W14-08", state=y, absolute_error=abs(y - exp(-20)))

    for case, lo, hi, target in [("W14-09", 0, 3, 4), ("W32-02", 5, 10, 12)]:

        def cost(z, target=target):
            return (z - target) ** 2

        with reject(ValueError):
            optimize.minimize_scalar(cost, bounds=(hi, lo), method="bounded")
        interior = optimize.minimize_scalar(cost, bounds=(lo, hi), method="bounded")
        best = min([interior.x, lo, hi], key=cost)
        check(interior.success and best == hi and target > hi, "boundary optimum")
        emit(case, optimum=best, cost=cost(best))

    with reject(ValueError):
        interpolate.PchipInterpolator([0, 1, 1], [0, 1, 2])
    grid = np.linspace(0, 3, 301)
    curve = interpolate.PchipInterpolator([0, 1, 2, 3], [0, 1, 1, 4], extrapolate=False)(grid)
    close(curve[100:201], 1, atol=1e-10, rtol=0)
    check(np.all(np.diff(curve) >= 0), "overshoot")
    emit("W14-11", stations=len(grid), plateau_error=max(abs(curve[100:201] - 1)))

    design = stats.qmc.LatinHypercube(d=3, seed=714).random(n=10)
    strata = np.sort(np.floor(design * 10), axis=0)
    close(strata, np.broadcast_to(np.arange(10)[:, None], (10, 3)))
    check(len(set(np.round(design[:, 0]))) < 10, "rounding loss")
    emit("W33-05", occupied_cells=np.unique(strata).size, dimensions=design.shape[1])
    bound = stats.binomtest(0, 100, alternative="less").proportion_ci(method="exact").high
    close(bound, 1 - 0.05**0.01, atol=1e-10, rtol=0)
    check(bound > 0, "zero risk inferred")
    emit("W33-08", upper=bound)
    for case, fun, dist, first, last in [
        ("W33-11", lambda s: s[0] + 2 * s[1], stats.uniform(), [0.2, 0.8], [0.2, 0.8]),
        ("W33-12", lambda s: s[0] * s[1], stats.uniform(-1, 2), [0, 0], [1, 1]),
    ]:

        def indices(independent, fun=fun, dist=dist):
            if not independent:
                raise ValueError("dependent inputs")
            return stats.sobol_indices(func=fun, n=4096, dists=[dist, dist], rng=125)

        with reject(ValueError):
            indices(False)
        result = indices(True)
        close(result.first_order, first, atol=0.01, rtol=0)
        close(result.total_order, last, atol=0.01, rtol=0)
        emit(
            case,
            first_x=result.first_order[0],
            first_z=result.first_order[1],
            total_x=result.total_order[0],
            total_z=result.total_order[1],
        )

    def gaussian(points):
        return interpolate.RBFInterpolator(points, [0, 2], kernel="gaussian", epsilon=1, degree=-1)(
            [[0.0]]
        )[0]

    with reject(linalg.LinAlgError):
        gaussian([[1.0], [1.0]])
    midpoint = gaussian([[-1.0], [1.0]])
    close(midpoint, 2 * exp(-1) / (1 + exp(-4)), atol=1e-6, rtol=0)
    emit("W34-05", midpoint=midpoint)

    t = np.arange(6000) / 1000
    stream = np.sin(20 * pi * t) + np.sin(480 * pi * t)

    def lowpass(passband):
        if passband >= 50:
            raise ValueError("new Nyquist")
        return signal.decimate(stream, 10, ftype="fir", zero_phase=True)[100:-100]

    with reject(ValueError):
        lowpass(51)
    mag = abs(np.fft.rfft(lowpass(10))) / 200
    naive = abs(np.fft.rfft(stream[::10][100:-100])) / 200
    check(abs(mag[40] - 1) < 0.01 and mag[160] < 0.01 and naive[160] > 0.99, "alias leakage")
    emit("W36-12", gain=mag[40], folded_amplitude=mag[160])

    with reject(ValueError):
        stats.linregress([1] * 3, [1, 4, 7])
    fitted = stats.linregress([0, 1, 2], [1, 4, 7])
    bar = fitted.intercept + 1.5 * fitted.slope
    close(bar, 5.5, atol=1e-6, rtol=0)
    emit("W37-02", bar=bar)

    def lag(samples):
        corr = signal.correlate(samples, np.eye(24)[10], method="direct")
        peaks = np.flatnonzero(corr == max(corr))
        if len(peaks) != 1:
            raise ValueError("ambiguous lag")
        return peaks[0] - 23

    with reject(ValueError):
        lag(np.eye(24)[14] + np.eye(24)[18])
    delay = lag(np.eye(24)[14])
    check(delay == 4, "lag sign")
    emit("W37-07", lag_ms=delay)

    def detect(readings):
        spread = stats.median_abs_deviation(readings)
        if spread == 0:
            raise ValueError("undefined score")
        return np.flatnonzero(abs(0.67448975 * (readings - np.median(readings)) / spread) > 3.5)

    with reject(ValueError):
        detect(np.ones(3))
    values = np.array([9.0, 10.0, 11.0, 10.0, 100.0])
    flagged = detect(values)
    check(flagged.tolist() == [4] and values[4] == 100, "readings discarded")
    emit("W37-08", flagged_index=flagged[0])

    def survival(failures, censors):
        if any(t > censors.get(i, np.inf) for i, t in failures.items()):
            raise ValueError("event after censoring")
        return stats.ecdf(
            stats.CensoredData(uncensored=list(failures.values()), right=list(censors.values()))
        ).sf

    with reject(ValueError):
        survival({"a": 4}, {"a": 3})
    sf = survival({"a": 2, "b": 4}, {"c": 3})
    close(sf.evaluate([2, 4]), [2 / 3, 0], atol=1e-6, rtol=0)
    emit("W38-14", at_2h=sf.evaluate(2), at_4h=sf.evaluate(4))

    def service(p):
        if not 0 < p < 1:
            raise ValueError("probability support")
        return stats.weibull_min.ppf(p, c=2, scale=1000)

    with reject(ValueError):
        service(1)
    hours = service(0.1)
    close(hours, 1000 * sqrt(-log(0.9)), atol=0.01, rtol=0)
    emit("W38-15", hours=hours)

    def spectrum(rpm):
        if not rpm or rpm <= 0:
            raise ValueError("tach required")
        t = np.arange(64 * 20) / (64 * rpm / 60)
        f, p = signal.periodogram(np.cos(2 * pi * 60 * t), fs=64)
        return f[np.argmax(p)]

    with reject(ValueError):
        spectrum(None)
    order = spectrum(1800)
    close(order, 2, atol=0.05, rtol=0)
    emit("W39-01", order=order)

    def envelope(carrier):
        if carrier + 96 >= 5000:
            raise ValueError("aliased sideband")
        t = np.arange(10000) / 10000
        data = (1 + 0.25 * np.cos(2 * pi * 96 * t)) * np.cos(2 * pi * carrier * t)
        # Project onto the known passband for a periodic, integer-cycle record.
        spectrum = np.fft.rfft(data)
        spectrum[:1800] = 0
        spectrum[2201:] = 0
        band = np.fft.irfft(spectrum)
        f, p = signal.periodogram(abs(signal.hilbert(band)), fs=10000)
        return f[1 + np.argmax(p[1:])]

    with reject(ValueError):
        envelope(4950)
    peak = envelope(2000)
    check(peak == 96, "wrong sideband")
    emit("W39-03", envelope_hz=peak)
    return results


if __name__ == "__main__":
    reg.check(snapshot() == reg.read("trials/environment.json"), "reviewed environment required")
    data = reg.read("trials/discovery/science.json")
    dist = distribution("scipy")
    for key, case in data["cases"].items():
        path = case["source"].split("/blob/" + case["version"] + "/")[1].split("#")[0]
        reg.check(
            path.startswith("scipy/") and ".." not in path and path.endswith(".py"),
            key + " implementation path",
        )
        raw = dist.locate_file(path).read_bytes()
        blob = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        reg.check(blob == case["blob"], key + " installed module differs")
    tracemalloc.start()
    start = perf_counter()
    outcomes = compare()
    reg.check(outcomes.keys() == data["cases"].keys(), "comparison case coverage")
    for key, values in outcomes.items():
        saved = data["cases"][key]["observed"]
        reg.check(
            saved.keys() == values.keys()
            and all(isclose(v, saved[k], rel_tol=1e-8, abs_tol=1e-10) for k, v in values.items()),
            key + " supplemental measurement drift",
        )
    print(
        json.dumps(
            dict(
                observations=outcomes,
                seconds=perf_counter() - start,
                python_peak_bytes=tracemalloc.get_traced_memory()[1],
            ),
            indent=2,
            allow_nan=False,
        )
    )
