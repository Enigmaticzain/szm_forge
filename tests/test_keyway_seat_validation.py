"""18.001 — Validate keys, keyways and bearing seats.

Exercises the four plan proof cases (valid seat, too-small shoulder, offset
key, conflicting keyway) plus the two acceptance checks (oversized key and
too-short bearing seat give distinct diagnostics; absent load capacity is
shown as unknown). Pure stdlib + the validation module; the shapely section
check skips when shapely is unavailable.
"""
import tempfile
import unittest
from pathlib import Path

from cad_service import keyway_seat_validation as v


def failing(report, code):
    return [r for r in report.limits if r.code == code]


class KeywaySeatValidationTests(unittest.TestCase):
    def test_valid_seat_is_compatible_and_matches_records(self):
        a = v.bench_keyed_shaft()
        rep = v.validate_keyed_shaft_assembly(a)
        self.assertEqual(rep.verdict, v.Verdict.COMPATIBLE)
        self.assertEqual(rep.codes(), [])
        b, h, t1, t2 = v.key_for_shaft(a.shaft_d_mm)
        # measured key and slot widths match the selected DIN 6885 records
        self.assertEqual(a.key_width_b_mm, b)
        self.assertEqual(a.key_height_h_mm, h)
        self.assertEqual(a.shaft_keyseat_width_mm, b)
        self.assertEqual(a.hub_keyway_width_mm, b)
        self.assertEqual(a.shaft_keyseat_depth_t1_mm, t1)
        self.assertEqual(a.hub_keyway_depth_t2_mm, t2)
        # assembly is re-openable through port mates
        mates = {tuple(m) for m in rep.port_mates}
        self.assertIn(("shaft", "keyseat", "key", "key"), mates)
        self.assertIn(("gear", "hub_keyway", "key", "key"), mates)
        self.assertIn(("bearing", "bore", "shaft", "journal"), mates)

    def test_load_capacity_is_unknown(self):
        rep = v.validate_keyed_shaft_assembly(v.bench_keyed_shaft())
        self.assertEqual(rep.load_capacity, "unknown")
        self.assertEqual(rep.as_dict()["load_capacity"], "unknown")

    def test_too_small_shoulder(self):
        a = v.bench_keyed_shaft()
        a.shoulder_height_mm = 1.0  # required >= 0.20 * B(14) = 2.8 mm
        rep = v.validate_keyed_shaft_assembly(a)
        self.assertEqual(rep.verdict, v.Verdict.INCOMPATIBLE)
        rows = failing(rep, "E_SEAT_SHOULDER_INSUFFICIENT")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.side, "shaft shoulder")
        self.assertEqual(row.unit, "mm")
        self.assertAlmostEqual(row.measured, 1.0)
        self.assertAlmostEqual(row.limit, 2.8)
        self.assertAlmostEqual(row.margin, -1.8)
        self.assertTrue(row.source)

    def test_offset_key(self):
        a = v.bench_keyed_shaft()
        a.hub_face_z0_mm, a.hub_face_z1_mm = 70.0, 90.0  # shaft seat 40..60
        rep = v.validate_keyed_shaft_assembly(a)
        self.assertEqual(rep.verdict, v.Verdict.INCOMPATIBLE)
        rows = failing(rep, "E_KEY_AXIAL_NO_OVERLAP")
        self.assertEqual(len(rows), 1)
        self.assertIn("shaft keyseat", rows[0].side)
        self.assertAlmostEqual(rows[0].measured, 0.0)
        self.assertLess(rows[0].margin, 0)

    def test_conflicting_keyway(self):
        a = v.bench_keyed_shaft()
        a.hub_keyway_width_mm = 8.0  # hub cut for b=8, shaft seat for b=6
        rep = v.validate_keyed_shaft_assembly(a)
        self.assertEqual(rep.verdict, v.Verdict.INCOMPATIBLE)
        rows = failing(rep, "E_KEYWAY_WIDTH_CONFLICT")
        self.assertEqual(len(rows), 1)
        self.assertIn("vs", rows[0].side)
        self.assertAlmostEqual(rows[0].margin, -2.0)

    def test_oversized_key_distinct_diagnostic(self):
        a = v.bench_keyed_shaft()
        a.key_width_b_mm = 8.0  # both slots are 6 mm
        rep = v.validate_keyed_shaft_assembly(a)
        rows = failing(rep, "E_KEY_OVERSIZED")
        self.assertEqual(len(rows), 2)  # shaft side AND hub side reported
        self.assertEqual({r.side for r in rows},
                         {"shaft keyseat", "gear hub keyway"})
        for r in rows:
            self.assertAlmostEqual(r.margin, -2.0)
            self.assertTrue(r.source)

    def test_too_short_seat_distinct_from_oversized_key(self):
        a = v.bench_keyed_shaft()
        a.journal_length_mm = 10.0  # bearing 6204 width B = 14 mm
        rep = v.validate_keyed_shaft_assembly(a)
        self.assertEqual(rep.verdict, v.Verdict.INCOMPATIBLE)
        short = failing(rep, "E_SEAT_TOO_SHORT")
        self.assertEqual(len(short), 1)
        self.assertAlmostEqual(short[0].margin, -4.0)
        self.assertIn("ISO 15", short[0].source)
        self.assertEqual(failing(rep, "E_KEY_OVERSIZED"), [])
        oversized = v.bench_keyed_shaft()
        oversized.key_width_b_mm = 8.0
        rep2 = v.validate_keyed_shaft_assembly(oversized)
        self.assertEqual(failing(rep2, "E_SEAT_TOO_SHORT"), [])
        self.assertNotEqual({r.code for r in short},
                            {r.code for r in failing(rep2, "E_KEY_OVERSIZED")})

    def test_every_limit_carries_unit_and_source(self):
        rep = v.validate_keyed_shaft_assembly(v.bench_keyed_shaft())
        self.assertTrue(rep.limits)
        for r in rep.limits:
            self.assertTrue(r.unit, r.name)
            self.assertTrue(r.source, r.name)
            self.assertAlmostEqual(r.margin, r.measured - r.limit, places=6)

    def test_section_measure_recovers_slot_width(self):
        got = v.measure_slot_width_mm(10.0, 6.0, 3.5)
        if got is None:
            self.skipTest("shapely unavailable")
        self.assertAlmostEqual(got, 6.0, places=3)

    def test_annotated_cross_section_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            path = str(Path(td) / "section.svg")
            v.export_annotated_cross_section_svg(v.bench_keyed_shaft(), path)
            text = Path(path).read_text(encoding="utf-8")
        self.assertIn("6204", text)
        self.assertIn("key b x h = 6 x 6 mm (DIN 6885-1)", text)
        self.assertIn("shaft slot 6 mm, hub slot 6 mm", text)


class KeywaySeatEndpointTests(unittest.TestCase):
    """POST /cad/keyway-seat-validation (skips without the service stack)."""

    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
            from cad_service.main import app
        except Exception as exc:  # noqa: BLE001 - optional service stack
            raise unittest.SkipTest(f"cad_service app unavailable: {exc}")
        cls.client = TestClient(app)

    def test_bench_defaults_are_compatible(self):
        r = self.client.post("/cad/keyway-seat-validation", json={})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["verdict"], "compatible")
        self.assertEqual(body["load_capacity"], "unknown")
        self.assertEqual(body["section_slot_width_mm"], 6.0)

    def test_oversized_key_and_short_seat_are_distinct(self):
        r = self.client.post("/cad/keyway-seat-validation",
                             json={"key_width_b_mm": 8.0})
        codes = {l["code"] for l in r.json()["limits"] if l["code"]}
        self.assertIn("E_KEY_OVERSIZED", codes)
        self.assertNotIn("E_SEAT_TOO_SHORT", codes)
        r = self.client.post("/cad/keyway-seat-validation",
                             json={"journal_length_mm": 10.0})
        codes = {l["code"] for l in r.json()["limits"] if l["code"]}
        self.assertIn("E_SEAT_TOO_SHORT", codes)
        self.assertNotIn("E_KEY_OVERSIZED", codes)

    def test_unknown_bearing_is_422(self):
        r = self.client.post("/cad/keyway-seat-validation",
                             json={"bearing": "NOPE"})
        self.assertEqual(r.status_code, 422)


if __name__ == "__main__":
    unittest.main()
