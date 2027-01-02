"""Synthetic teaching controls only. Run through replay.py in reviewed CONTROL."""
import json
from math import isfinite, log, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from docs.engineering.research.guides import viewport
from docs.engineering.research.lab import run as lab
from docs.engineering.research.trials.early import run as early
from docs.engineering.research.trials.supplier import run as supplier

ROOT = Path(__file__).resolve().parents[4]


def split(edges, partitions):
    """Every parent-child edge must stay within its assigned family."""
    for parent, child in edges:
        if parent not in partitions or child not in partitions:
            raise ValueError("missing lineage")
        if partitions[parent] != partitions[child]:
            raise ValueError("family leaks across split")


def retrieve(rows, document, revision):
    """Offline exact-match baseline. No model calls, tools or implicit latest."""
    hits = [r for r in rows if r[:2] == (document, revision)]
    if len(hits) != 1 or hits[0][2] != "allowed":
        return None
    return hits[0][3:]


def thermal_step(sample):
    # One synthetic 20 to 60 °C heating step. An endpoint cannot identify tau.
    if not 20 < sample < 60:
        raise ValueError("outside heating transient")
    return -10 / log((60 - sample) / 40)


def inspect_plate(spec, drawing, radius):
    if drawing["units"] != "mm" or drawing["scale"] != 1:
        raise ValueError("unsupported sheet")
    for dim in drawing["dimensions"]:
        if dim["feature"] == "hole" and dim["index"] >= len(spec["holes"]):
            raise ValueError("stale reference")
    bore = spec["holes"][0]
    if bore["center"] != [50, 30] or bore["radius"] != radius:
        raise ValueError("wrong geometry")
    return 2 * bore["radius"]


class Exercise(unittest.TestCase):
    def test_record(self):
        # Existing fork() also challenges a missing and a self-linked parent.
        fork = early.fork()
        self.assertEqual(fork, dict(parent=7, height=6, advanced=8))
        material = supplier.material()
        self.assertEqual(material["rho"], 2700)
        with self.assertRaisesRegex(ValueError, "volumetric"):
            supplier.density(2.7, "g/cm^2")
        print(fork, "register_unverified", material["rho"], "kg/m³, area unit rejected")

    def test_solid(self):
        for starts, travel in ((1, 4.5), (2, 9)):
            result = lab.thread(1.5, starts, 3, 1.5)
            self.assertEqual(result["travel_mm"], travel)
        with self.assertRaisesRegex(ValueError, "starts"):
            lab.thread(1.5, 1.5, 3, 1.5)
        gears = lab.spur(20, 60, 2, 2, 20)
        wheel = lab.spur(60, 20, 2, 2, 20)
        self.assertEqual((gears["pitch_mm"], wheel["pitch_mm"], gears["centers_mm"]), (40, 120, 80))
        with self.assertRaisesRegex(ValueError, "modules"):
            lab.spur(20, 60, 2, 3, 20)
        print(result, "fractional starts rejected. Pitch 40/120 mm, centers 80 mm. Clearance unknown.")

    def test_assembly(self):
        # A local two-coordinate example. Gradients are axis-aligned here only.
        # Same first column for the axial stop and its duplicate, free rotation.
        from ai_service.solvers.linalg import jacobi_eigh, matvec

        stop = [[1., 0.], [1., 0.]]
        transpose = list(zip(*stop))
        gram = [matvec(transpose, col) for col in transpose]
        self.assertEqual(gram, [[2, 0], [0, 0]])
        eigenvalues, _, _ = jacobi_eigh(gram)
        self.assertEqual(sorted(eigenvalues), [0, 2])
        self.assertEqual(matvec(stop, [10, 1]), matvec(stop, [10, 0]))
        self.assertEqual(matvec(stop, [10, 1]), [10, 10])
        self.assertNotEqual(matvec(stop, [10, 1]), [10, 11])
        # The best common stop still misses both displaced constraints.
        self.assertEqual(matvec(stop, [10.5, 0]), [10.5, 10.5])
        print("rank 1, free rotation, duplicate at 10 mm, conflict at 11 mm (±0.5 mm)")

    def test_solver(self):
        def hours(rpm):
            if not isfinite(rpm) or rpm <= 0:
                raise ValueError("no running hours")
            return 8_000_000 / (60 * rpm)

        def volume(z):
            # Axis-aligned 2 x 3 x z mm tetrahedron with fixed vertex order.
            determinant = 2 * 3 * z
            if not isfinite(determinant) or determinant <= 0:
                raise ValueError("collapsed or inverted")
            return determinant / 6

        self.assertAlmostEqual(hours(1000), 133.333, delta=0.01)
        with self.assertRaisesRegex(ValueError, "hours"):
            hours(0)
        # W14-14. Area and edges of a right triangle with unit-consistent legs.
        def quality(a, b):
            if min(a, b) <= 0:
                raise ValueError("collapsed")
            return sqrt(3) * a * b / (a*a + b*b)

        self.assertAlmostEqual(quality(3, 4), 0.83138, delta=1e-5)
        self.assertLess(quality(3, 0.01), 0.01)
        with self.assertRaisesRegex(ValueError, "collapsed"):
            quality(3, 0)
        self.assertEqual(volume(4), 4)
        for z in (0, -4):
            with self.assertRaisesRegex(ValueError, "inverted"):
                volume(z)
        print("4 mm³, inversion and collapse rejected. Given 8 Mrev at 1000 rpm:", hours(1000), "h. Zero rpm held.")

    def test_intelligence(self):
        self.assertEqual(supplier.lineage(), {"admitted": 200, "excluded": 100})
        edges = [("A1", "A2"), ("A2", "B1")]
        labels = dict(A1="train", A2="train", B1="train", C1="blind")
        split(edges, labels)
        with self.assertRaisesRegex(ValueError, "leaks"):
            split(edges, dict(labels, B1="blind"))
        rows = [("plate", "r1", "allowed", "p1.width", 80),
                ("plate", "r2", "allowed", "p2.width", 90),
                ("other", "r1", "denied", "other.width", 80)]
        self.assertEqual(retrieve(rows, "plate", "r1"), ("p1.width", 80))
        self.assertEqual(retrieve(rows, "plate", "r2"), ("p2.width", 90))
        self.assertIsNone(retrieve(rows, "other", "r1"))
        self.assertIsNone(retrieve(rows, "plate", "r3"))
        self.assertIsNone(retrieve(rows + [rows[0]], "plate", "r1"))
        # Tiny fixed affine predictor, with no learned weights or tool effects.
        # Freeze both predictions before exposing the two blind labels.
        features = (1, 2)
        baseline = (80, 80)
        predicted = tuple(70 + 10*x for x in features)
        blind = (80, 90)
        self.assertEqual(predicted, blind)
        self.assertNotEqual(baseline, blind)
        print("linked split intact, B1 leak caught. r1 p1.width 80 mm, r2 90 mm. Denied, missing or ambiguous → abstain.")

    def test_signal(self):
        self.assertEqual(supplier.gaps([0, 10, 40]), 2)
        self.assertEqual(lab.residual([0, 1], [300, 302], [301, 303])["bias_K"], 1)
        with self.assertRaisesRegex(ValueError, "unaligned"):
            lab.residual([0, 1], [300, 302], [301])
        with self.assertRaisesRegex(ValueError, "clock"):
            supplier.gaps([40, 10, 0])
        self.assertAlmostEqual(thermal_step(45.28482), 10, delta=0.01)
        with self.assertRaisesRegex(ValueError, "transient"):
            thermal_step(61)
        # Column basis vectors of a planar +90° mounting. Never translate a vector.
        def mount(sensor, x_axis, y_axis):
            x, y = x_axis
            if x*x + y*y != 1 or y_axis != (-y, x):
                raise ValueError("improper basis")
            return sensor, (2*x, 2*y, 0)

        self.assertEqual(mount("S1", (0, 1), (-1, 0)), ("S1", (0, 2, 0)))
        with self.assertRaisesRegex(ValueError, "improper"):
            mount("S1", (0, 1), (1, 0))
        print("2 missing slots, reversed clock rejected. Step tau (s)", thermal_step(45.28482),
              "overshoot and reflected basis rejected.")

    def test_production(self):
        data = json.loads((ROOT / "tests/fixtures/drawing/plate_100x60x6.json").read_bytes())
        sheet = data["drawing"]
        self.assertEqual(inspect_plate(data["spec"], sheet, 4.5), data["expected"]["hole_diameter"])
        self.assertEqual(inspect_plate(data["edited_spec"], sheet, 5), data["expected_edited_hole_diameter"])
        with self.assertRaisesRegex(ValueError, "stale"):
            inspect_plate(data["removed_hole_spec"], sheet, 5)
        with self.assertRaisesRegex(ValueError, "sheet"):
            inspect_plate(data["spec"], dict(sheet, units="in"), 4.5)
        self.assertEqual(early.gauge()["decision"], "indeterminate")
        print("Drawing inputs 9 → 10 mm. Missing hole and inch tag rejected. Gauge interval indeterminate.")

    def test_scene(self):
        result = viewport.measure(10000)
        self.assertEqual(result["corners_checked"], 80000)
        self.assertLess(result["instanced_bytes"], result["baked_bytes"])
        viewport.negative_controls()
        print(result, "duplicate picks and double scaling rejected")

    def test_delivery(self):
        from scripts import test_workshop_identity as fixture
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, digest = fixture.stage_bundle(root)
            fixture.write_manifest(bundle, digest=digest)
            for i, expected in enumerate((0, 1)):
                if i:
                    path = bundle / "new ui/dist/index.html"
                    data = path.read_bytes()
                    path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
                pkg = fixture.pack_tar(bundle, root / "local.tar.gz")
                result = fixture.run_cli(*fixture.cli_args(pkg, root / str(i), digest))
                self.assertEqual(result.returncode, expected)
                failed = fixture.failed_comparisons(json.loads(result.stdout))
                self.assertEqual("served_digest_matches_declared" in failed, bool(i))
            print("Fresh bundle matched. One changed UI byte:", failed)
