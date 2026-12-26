"""Small offline research controls. Run directly from a trusted Forge checkout."""
import math
from pathlib import Path
import random
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from ai_service.solvers.contracts import SolveContext
from ai_service.solvers.errors import FailureCode, SolverError
from ai_service.solvers.mechanics import solve_gear_train
from ai_service.solvers.thermal import solve_conduction_1d_steady


def require(ok, message):
    if not ok:
        raise ValueError(message)


def training_controls():
    # Deliberately unequal synthetic token counts. No tokenizer, model or real rows.
    lengths = [32, 64, 96, 128, 160, 192, 224, 256] * 5
    fixed = len(lengths) * 256
    dynamic = sum(lengths)  # microbatch 1
    require(dynamic == 5760 and fixed == 10240, "token accounting changed")
    print(f"slots fixed={fixed} dynamic={dynamic} saved={1 - dynamic / fixed:.2%}")
    # Four variants of each design. A row split is deliberately a weak control.
    rows = [(i, v) for i in range(10) for v in range(4)]
    random.Random(42).shuffle(rows)

    def overlap(a, b):
        return len({i for i, _ in a} & {i for i, _ in b})

    weak = overlap(rows[:32], rows[32:])
    grouped = overlap([r for r in rows if r[0] < 8], [r for r in rows if r[0] >= 8])
    require(weak > 0 and grouped == 0, "expected lineage leakage only for row split")
    print(f"shared families row={weak} grouped={grouped}")


def retrieval_control():
    # Synthetic evidence. Only test revision and part filters, never authorize a request here.
    db = sqlite3.connect(":memory:")
    try:
        try:
            db.execute("CREATE VIRTUAL TABLE docs USING fts5(body, part UNINDEXED, rev UNINDEXED)")
        except sqlite3.OperationalError as exc:
            if "no such module: fts5" not in str(exc):
                raise
            print("SKIP retrieval (SQLite has no FTS5)")
            return
        db.executemany("INSERT INTO docs VALUES (?, ?, ?)", [
            ("pitch pitch pitch pitch 1.25 mm", "bolt-A", "r1"),
            ("pitch 1.0 mm", "bolt-A", "r2"),
            ("pitch pitch 2.0 mm", "bolt-B", "r2"),
        ])
        raw = db.execute("SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY rank, rowid LIMIT 1",
                         ("pitch",)).fetchone()

        def query(rev):
            return db.execute(
                "SELECT rowid FROM docs WHERE docs MATCH ? AND part=? AND rev=? "
                "ORDER BY rank, rowid LIMIT 1", ("pitch", "bolt-A", rev)
            ).fetchone()

        require(raw == (1,) and query("r2") == (2,) and query("r3") is None,
                "unexpected rank, stale match or missing evidence handling")
        print(f"SQLite {sqlite3.sqlite_version} top row={raw[0]} scoped={query('r2')[0]} absent=none")
    finally:
        db.close()


def gear_control():
    # Equal angular speeds do not identify the load. Efficiency is stipulated.
    case = dict(input_speed=100.0, efficiency=0.9, efficiency_basis="assumed",
                stages=[dict(driver_teeth=20, driven_teeth=40, mesh_type="external")])
    for torque, expected_loss in [(1.0, 10.0), (3.0, 30.0)]:
        out, quality, _ = solve_gear_train(dict(case, input_torque=torque), SolveContext())
        require(quality.converged and out["output_speed"] == -50.0, "gear relation failed")
        require(math.isclose(out["power_loss"], expected_loss, rel_tol=1e-12), "wrong loss")
        print(f'input torque={torque} N m output speed={out["output_speed"]} rad/s '
              f'loss={out["power_loss"]} W')
    try:
        solve_gear_train(dict(case, input_torque=1.0, reduction_ratio=3.0), SolveContext())
    except SolverError as exc:
        require(exc.code == FailureCode.INVALID_INPUT, "wrong ratio rejection")
    else:
        raise ValueError("accepted inconsistent reduction ratio")
    print("contradictory gear ratio rejected")


def first_feasible(predicate, end):
    """First true integer on [0, end] for a proven nondecreasing predicate."""
    if not predicate(end):
        return None
    lo, hi = -1, end
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if predicate(mid):
            hi = mid
        else:
            lo = mid
    return hi


def thermal_control():
    # SI, constant properties, no internal heat, fixed base and insulated tip.
    case = dict(length=0.1, area=1e-4, perimeter=0.04, conductivity=200.0,
                volumetric_heat=0.0, ambient_temperature=300.0, element_count=100,
                left_bc={"type": "dirichlet", "temperature": 400.0},
                right_bc={"type": "adiabatic"})
    errors, balances = [], []

    def tip(h):
        output, quality, _ = solve_conduction_1d_steady(
            dict(case, side_convection_coeff=h), SolveContext())
        require(quality.converged, "energy check failed")
        balances.append(output["energy_imbalance"])
        value = output["temperatures"][-1]
        # Closed form for THIS geometry: L² P / (k A) = 0.02 in SI.
        exact = 300 + 100 / math.cosh(math.sqrt(0.02 * h))
        errors.append(abs(value - exact))
        return value

    reference = [tip(h) for h in range(257)]
    require(all(a > b for a, b in zip(reference, reference[1:])), "monotonicity lost")
    target = 350.0
    expected = next(i for i, t in enumerate(reference) if t <= target)
    analytic = math.ceil(math.acosh(2) ** 2 / 0.02)
    before = len(errors)
    found = first_feasible(lambda h: tip(h) <= target, 256)
    calls = len(errors) - before
    require(found == expected == analytic and calls <= 10, "wrong threshold or call budget")
    require(max(errors) < 0.002, "temperature error above fixture allowance")
    require(max(balances) < 1e-8, "excessive imbalance")
    require(first_feasible(lambda h: tip(h) <= 290.0, 256) is None, "fabricated solution")
    try:
        solve_conduction_1d_steady(dict(case, side_convection_coeff=0.0,
                                       left_bc={"type": "adiabatic"}), SolveContext())
    except SolverError as exc:
        require(exc.code == FailureCode.SINGULAR_SYSTEM, "wrong rejection reason")
    else:
        raise ValueError("accepted an unanchored steady state")
    print(f"thermal grid={len(reference)} bisection={calls} h={found} W/(m^2 K)")
    print(f"T[{found-1}]={reference[found-1]:.6f} K T[{found}]={reference[found]:.6f} K")
    print(f"max error={max(errors):.6g} K max imbalance={max(balances):.6g} W")
    print("unreachable target and unanchored state rejected")


if __name__ == "__main__":
    training_controls()
    retrieval_control()
    gear_control()
    thermal_control()
