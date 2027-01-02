"""Small, synthetic reference experiments. Run with python3 -B -m scripts.annual_pilot."""
from importlib.metadata import version
import json
import math
from pathlib import Path
import re
import sqlite3

from . import annual


def check(ok, message):
    if not ok:
        raise ValueError(message)


def compare(value, target, tolerance):
    check(math.isclose(value, target, abs_tol=tolerance, rel_tol=0), f'{value} outside {target} ± {tolerance}')


def frames():
    import numpy as np
    from scipy.spatial.transform import Rotation
    parent = Rotation.from_euler('z', 90, degrees=True)
    point = [10., 0., 0.]
    world = parent.apply(point)
    compare(np.linalg.norm(world-[0, 10, 0]), 0, .001)
    compare(np.linalg.norm(parent.inv().apply(world)-point), 0, .001)
    singular = parent.as_matrix()
    singular[:, 2] = 0
    check(np.linalg.matrix_rank(singular) < 3, 'Singular frame undetected')
    return 'World (0, 10, 0) mm within 1 µm. Inverse recovered. Singular frame detected by rank.'


def gauge():
    import numpy as np

    def decide(lo, hi):
        if lo > hi:
            return 'invalid'
        ends = np.array([7.15-.02, 7.15+.02])
        if np.logical_and(lo <= ends, ends <= hi).all():
            return 'inside'
        if ends[0] > hi or ends[1] < lo:
            return 'outside'
        return 'indeterminate'

    results = [decide(*b) for b in [(7.10, 7.16), (7.16, 7.10), (7., 8.), (6., 7.)]]
    check(results == ['indeterminate', 'invalid', 'inside', 'outside'], 'Review interval handling')
    return '7.13–7.17 mm straddles 7.16 mm. Indeterminate. Inverted band rejected.'


def mass():
    import numpy as np
    # Specified input uncertainties, not estimated samples. Propagate the
    # covariance directly and check a separate scalar root-sum-square.
    def propagate(correlation):
        if correlation is None:
            return None
        jac = np.array([8., 100.])
        cross = correlation * 2 * .1
        return math.sqrt(jac @ np.array([[4., cross], [cross, .01]]) @ jac)

    uncertainty = propagate(0)
    compare(uncertainty, math.hypot(8*2, 100*.1), 1e-10)
    compare(uncertainty, 18.87, .01)
    check(propagate(None) is None, 'Missing correlation treated as zero')
    return f'{100*8} g with standard uncertainty {uncertainty:.4f} g. Unknown correlation withheld.'


def queue():
    def replay(events):
        db = sqlite3.connect(':memory:')
        try:
            db.execute('create table applied (id integer primary key)')
            for item in events:
                if item > 1 and not db.execute('select 1 from applied where id=?', (item-1,)).fetchone():
                    return 'hold'
                with db:
                    db.execute('insert or ignore into applied values (?)', (item,))
            return list(db.execute('select id from applied order by id'))
        finally:
            db.close()

    check(replay([1, 2, 2, 3]) == [(1,), (2,), (3,)], 'Replay duplicated a change')
    check(replay([1, 3]) == 'hold', 'Accepted missing prerequisite')
    return 'Three distinct keys after four deliveries. Missing predecessor held. In-memory fixture only.'


def snap():
    from scipy.spatial import cKDTree

    def select(second, zoom):
        points = [(12.1, 0), (12+second, 0)] + [(12, i) for i in range(1, 99)]
        # Use a fixed model-space radius and project the pointer back into mm.
        query = (12 * zoom / zoom, 0.)
        distances, indices = cKDTree(points).query(query, k=2, distance_upper_bound=.2)
        compare(distances[0], .1, 1e-10)
        return None if math.isclose(*distances, abs_tol=1e-10) else int(indices[0])

    for zoom in (.2, 3., 10.):
        check(select(.15, zoom) == 0 and select(-.1, zoom) is None, 'Ambiguous snap silently accepted')
    return 'Nearest of 100 model points at 0.1 mm. Equal distances require a choice. Three simulated zoom factors, no UI.'


def contours():
    import cadquery as cq

    def area(radii, offset=0):
        a, b, c = sorted(radii, reverse=True)
        if not a > b > c > 0 or abs(offset) + c >= b:
            return None
        ring = cq.Workplane('XY').circle(a).circle(b).extrude(1)
        island = cq.Workplane('XY').center(offset, 0).circle(c).extrude(1)
        return ring.union(island).val().Volume()  # 1 mm extrusion

    result = area([2, 10, 6])
    compare(result, 68*math.pi, .001)
    check(area([10, 6, 2], offset=4) is None, 'Touching boundaries accepted')
    return f'{result:.5f} mm² including the island. Internally tangent circles held. Limited to circular contours.'


def fillet():
    import cadquery as cq

    def loss(radius):
        if not 0 < radius < 20:
            return None
        cube = cq.Workplane('XY').box(20, 20, 20)
        edge = cube.edges('|Z and >X and >Y')
        check(edge.size() == 1, 'Ambiguous edge')
        body = edge.fillet(radius).val()
        check(body.isValid(), 'Invalid fillet')
        return 8000 - body.Volume()

    removed = loss(2)
    compare(removed, 20*(4-math.pi), .01)
    check(loss(21) is None, 'Oversize fillet accepted')
    return f'{removed:.5f} mm³ removed. Oversize radius refused before construction.'


def shell():
    import cadquery as cq

    def build(wall):
        if not 0 < 2*wall < 20:
            return None
        return cq.Workplane('XY').box(20, 20, 20).faces('>Z').shell(-wall)

    body = build(2)
    check(body.val().isValid(), 'Invalid shell')
    compare(body.val().Volume(), 3392, .01)
    bases = sorted(f.Center().z for f in body.faces('|Z').vals())
    compare(bases[1]-bases[0], 2., .001)
    check(build(10) is None, 'Collapsed cavity accepted')
    return '3392 mm³ material and 2 mm floor. Zero-width cavity refused before construction.'


CONTROLS = {
    'W01-05': frames, 'W02-14': gauge, 'W03-16': mass, 'W04-04': queue,
    'W05-02': snap, 'W05-15': contours, 'W06-09': fillet, 'W06-11': shell,
}


def run():
    check(set(CONTROLS) == annual.outcomes.PILOT, 'Pilot links have changed')
    cases = {r['requirement']: r for group in annual.generate() if group[0]['phase'] == 1 for r in group[:-1]}
    locks = (Path(__file__).resolve().parents[1] / 'cad_service/requirements.txt').read_text()
    runtime = {}
    for name in ('cadquery', 'cadquery-ocp', 'numpy', 'scipy'):
        wanted = re.search(r'^' + re.escape(name) + r'==([^\s#]+)', locks, re.M)
        try:
            installed = version(name)
        except ImportError:
            installed = None
        runtime[name] = dict(installed=installed, pinned=wanted[1] if wanted else None)
    check(all(runtime[n]['pinned'] for n in ('cadquery', 'cadquery-ocp', 'numpy')), 'Check CAD service pins')
    drift = [name for name, r in runtime.items() if r['pinned'] and r['pinned'] != r['installed']]
    results = {}
    for key, trial in CONTROLS.items():
        row = cases[key]
        try:
            note = trial()
            result = dict(passed=True, observed=note)
        except Exception as exc:
            result = dict(passed=False, error=f'{type(exc).__name__}: {exc}')
        results[key] = dict(assignment=row['id'], research=row['selection']['status'],
                            expected=row['target'], challenge=row['negative'], **result)
    return dict(scope='Synthetic API comparisons only. No product, rights or qualification credit.',
                runtime=runtime, sqlite=sqlite3.sqlite_version, version_mismatches=drift, results=results)


if __name__ == '__main__':
    report = run()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(1 if any(not r['passed'] for r in report['results'].values()) else
                     2 if report['version_mismatches'] else 0)
