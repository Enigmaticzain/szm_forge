"""Local controls for assembly, material balance and reliability. No external execution."""

from math import isfinite
from statistics import median


def require(condition, why):
    if not condition:
        raise AssertionError(why)


def gears():
    from shapely import affinity
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from cad_service.standard_parts import build_gear_pair

    def section(body):
        return unary_union(
            [Polygon(t[:, :2]) for t in body.triangles[body.face_normals[:, 2] > 0.99]]
        )

    def sweep(z):
        mesh, meta = build_gear_pair(2, 20, z, 20, 10, 0, 0, False, 0)
        p, q = sorted(mesh.split(), key=lambda m: m.center_mass[0])
        a, b = section(p), section(q)
        x, y = q.center_mass[:2]
        distance = 20 + z
        require(
            abs(x * x + y * y - distance**2) < 1e-5 and meta["center_distance_mm"] == distance,
            "pitch center",
        )
        areas = []
        for i in range(64):
            # Hold installed centers fixed throughout one driver pitch.
            first = affinity.rotate(a, 360 * i / (64 * 20), origin=(0, 0))
            other = affinity.rotate(b, -360 * i / (64 * z), origin=(x, y))
            aligned = affinity.translate(other, distance - x, -y)
            areas.append((first.intersection(other).area, first.intersection(aligned).area))
        return areas

    even, odd = sweep(60), sweep(59)
    bad = max(t[0] for t in even)
    centered = max(t[1] for t in even)
    control = max(t[0] for t in odd)
    require(
        bad > 10 and control < 0.1 and 0 < centered < 0.1,
        "scalar-only center check missed interference",
    )
    return dict(
        installed_peak=bad,
        fixed_center_peak=centered,
        odd_peak=control,
        refinement_delta=bad - max(t[0] for t in even[::2]),
    )


def rank():
    from cad_kernel.sketch import Sketch
    from cad_service.main import app
    from fastapi.testclient import TestClient

    s = Sketch(name="bar")
    s.add_point(0, 0, fixed=True, name="a")
    s.add_point(10, 0, name="b")
    line = s.add_line("a", "b")
    with TestClient(app) as client:

        def step(kind, refs, value=None):
            s.add_constraint(kind, refs, value)
            r = client.post("/cad/sketch/solve", json=s.to_dict())
            require(r.status_code == 200, "unexpected route result")
            return r.json()

        free = step("horizontal", [line])
        locked = step("distance", ["a", "b"], 10)
        duplicate = step("distance", ["a", "b"], 10)
        conflict = step("distance", ["a", "b"], 12)
    require(free["solved"] and locked["solved"] and duplicate["solved"], "consistent constraints")
    require(
        not conflict["solved"] and conflict["conflicting_constraints"], "inconsistent distances"
    )
    # With y=0, d=10 and d=12 cannot both hold. For duplicated d=10,
    # the least-squares optimum is 32/3. Largest absolute residual is 4/3.
    return dict(
        free=free["dof"],
        locked=locked["dof"],
        duplicate=duplicate["dof"],
        max_conflict=conflict["max_residual"],
        reported_redundant=len(duplicate["redundant_constraints"]),
    )


def survival():
    def estimate(events):
        if any(not isfinite(t) or t <= 0 or type(failed) is not bool for t, failed in events):
            raise ValueError("invalid observation")
        alive = 1.0
        for stop in sorted(set(t for t, _ in events)):
            risk = sum(t >= stop for t, _ in events)
            failures = sum(t == stop and failed for t, failed in events)
            alive *= 1 - failures / risk
        return alive

    rows = [(2, True), (4, False), (4, True), (6, False), (8, True), (10, False)]
    wrong = estimate([(t, True) for t, _ in rows])
    require(wrong == 0 and estimate(rows) > 0, "censoring collapsed")
    return dict(remaining=estimate(rows), naive=wrong)


def lever():
    def fraction(a, x, b):
        if not (0 <= a < b <= 1 and a <= x <= b):
            raise ValueError("outside tie line")
        return (x - a) / (b - a)

    for overlay in [(0.2, 0.1, 0.8), (0.3, 0.3, 0.3)]:
        try:
            fraction(*overlay)
        except ValueError:
            continue
        raise AssertionError("invalid tie line")
    beta = fraction(0.2, 0.35, 0.8)
    return dict(beta=beta, bulk=(1 - beta) * 0.2 + beta * 0.8)


def modal():
    def correlation(a, b):
        norms = sum(abs(z) ** 2 for z in a) * sum(abs(z) ** 2 for z in b)
        if not norms:
            raise ValueError("null mode")
        return abs(sum(z.conjugate() * w for z, w in zip(a, b, strict=True))) ** 2 / norms

    a = [1, 1j]
    try:
        correlation(a, [0, 0])
    except ValueError:
        pass
    else:
        raise AssertionError("unidentified mode")
    return dict(same=correlation(a, [-2j, 2]), orthogonal=correlation(a, [1, -1j]))


def drift():
    # One replacement restarts the clock. Use two sync pulses per serial,
    # fit bias only on the first three observations and hold the others out.
    rows = [
        ("A", 1.02, 300.3),
        ("A", 2.04, 301.3),
        ("A", 3.06, 302.3),
        ("A", 4.08, 303.4),
        ("A", 5.10, 304.2),
        ("B", 0.1, 304.6),
        ("B", 1.09, 305.6),
        ("B", 2.08, 306.6),
        ("B", 3.07, 307.8),
        ("B", 4.06, 308.4),
    ]
    sync = {"A": (1.02, 5.10, 0, 4), "B": (0.1, 4.06, 5, 9)}
    errors = []
    for serial, (start, stop, t0, t1) in sync.items():
        delta = [
            temp - 300 - (t0 + (tick - start) * (t1 - t0) / (stop - start))
            for tag, tick, temp in rows
            if tag == serial
        ]
        bias = median(delta[:3])
        errors.extend(v - bias for v in delta[3:])
    require(rows[5][1] < rows[4][1] and max(abs(v) for v in errors) < 0.21, "clock or partition")
    # Applying the first sensor's calibration to the second must fail.
    wrong = abs(rows[8][2] - 300 - 8 - 0.3)
    require(wrong > 0.4, "replacement ignored")
    return dict(heldout_mae=sum(map(abs, errors)) / len(errors), wrong_sensor_error=wrong)


RUNNERS = {
    "EXP-0231": gears,
    "EXP-0232": rank,
    "EXP-0233": survival,
    "EXP-0234": lever,
    "EXP-0235": modal,
    "EXP-0236": drift,
}


def run(experiment=None):
    return {key: fn() for key, fn in RUNNERS.items() if experiment is None or experiment == key}
