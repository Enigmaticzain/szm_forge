"""9.001 · Dimensioned plate drawing — independent DXF readback checks.

Every measurement in this file is read back from the exported DXF with ezdxf
(a separate reader from the generator), never from the generator's own JSON
values. The fixture is tests/fixtures/drawing/plate_100x60x6.json.

Acceptance (plan 9.001):
  1. Independent readback measures 100 × 60 × 6 mm and a 9 mm central hole.
  2. Changing the hole diameter to 10 mm updates the drawing, and a missing
     reference is identified instead of silently dimensioning a different edge.
"""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ezdxf
from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.main import app

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "drawing" / "plate_100x60x6.json"


def load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def readback(dxf_text: str) -> dict:
    """Independent readback of the exported sheet with ezdxf."""
    doc = ezdxf.read(io.StringIO(dxf_text))
    msp = doc.modelspace()
    dims = [e for e in msp if e.dxftype() == "DIMENSION"]
    polys = [e for e in msp if e.dxftype() == "LWPOLYLINE"]
    circles = [e for e in msp if e.dxftype() == "CIRCLE"]

    def bbox(points):
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        return (min(xs), min(ys), max(xs), max(ys))

    poly_bboxes = sorted(
        (bbox([(p[0], p[1]) for p in pl.get_points("xy")]) for pl in polys),
        key=lambda b: -((b[2] - b[0]) * (b[3] - b[1])),
    )
    top = poly_bboxes[0]
    side_boxes = [b for b in poly_bboxes[1:] if b[3] <= 0]  # side view sits below y=0
    side = (
        min(b[0] for b in side_boxes), min(b[1] for b in side_boxes),
        max(b[2] for b in side_boxes), max(b[3] for b in side_boxes),
    )
    extension_lines = sum(
        1 for d in dims
        for e in doc.blocks.get(d.dxf.geometry)
        if e.dxftype() == "LINE"
    )
    return {
        "insunits": doc.header["$INSUNITS"],
        "audit_errors": len(doc.audit().errors),
        "layers": {layer.dxf.name for layer in doc.layers},
        "actual": sorted(round(float(d.dxf.actual_measurement), 6) for d in dims),
        "drawn": sorted(round(float(d.get_measurement()), 6) for d in dims),
        "dim_layers": {d.dxf.layer for d in dims},
        "top_size": (round(top[2] - top[0], 6), round(top[3] - top[1], 6)),
        "side_size": (round(side[2] - side[0], 6), round(side[3] - side[1], 6)),
        "circles": [
            (round(c.dxf.center.x, 6), round(c.dxf.center.y, 6), round(c.dxf.radius, 6))
            for c in circles
        ],
        "dim_texts": [
            t.dxf.text for d in dims
            for t in doc.blocks.get(d.dxf.geometry)
            if t.dxftype() in ("TEXT", "MTEXT")
        ],
        "sheet_texts": [t.dxf.text for t in msp if t.dxftype() == "TEXT"],
        "extension_lines": extension_lines,
        "dim_count": len(dims),
    }


class DrawingExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.fixture = load_fixture()

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-cad-drawings-")
        self.store = DocumentStore(self.tempdir.name)
        self.store_patch = patch.object(main, "DOCUMENT_STORE", self.store)
        self.store_patch.start()

    def tearDown(self):
        self.store_patch.stop()
        self.tempdir.cleanup()

    # -- helpers ----------------------------------------------------------
    def export(self, body: dict):
        return self.client.post("/cad/drawing/export", json=body)

    def create_document(self) -> dict:
        response = self.client.post("/cad/documents", json={
            "name": self.fixture["drawing"]["part_id"],
            "spec": self.fixture["spec"],
            "drawing": self.fixture["drawing"],
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    # -- acceptance check 1 ----------------------------------------------
    def test_independent_readback_measures_plate_and_central_hole(self):
        response = self.export({
            "spec": self.fixture["spec"],
            "drawing": self.fixture["drawing"],
        })
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["stale"], [])
        self.assertEqual(payload["audit"], {"errors": 0, "fixes": 0})

        rb = readback(payload["dxf"])
        expected = self.fixture["expected"]

        # drawing units and schema
        self.assertEqual(rb["insunits"], 4, "$INSUNITS must declare millimetres")
        self.assertEqual(rb["audit_errors"], 0)
        self.assertTrue({"VIEWS", "DIMENSIONS", "NOTES"} <= rb["layers"])
        self.assertEqual(rb["dim_layers"], {"DIMENSIONS"})

        # authored units == model units
        self.assertEqual(payload["units"], "mm")
        self.assertEqual(payload["model_units"], "mm")
        self.assertEqual(payload["units"], payload["model_units"])

        # the six real model measurements
        self.assertEqual(rb["actual"], sorted(expected.values()))
        self.assertEqual(rb["actual"], [6.0, 9.0, 30.0, 50.0, 60.0, 100.0])
        # at 1:1 the drawn distance equals the real measurement
        self.assertEqual(rb["drawn"], rb["actual"])

        # view geometry measured in model space
        self.assertEqual(rb["top_size"], (expected["width"], expected["height"]))
        self.assertEqual(rb["side_size"], (expected["width"], expected["thickness"]))
        self.assertEqual(len(rb["circles"]), 1)
        cx, cy, radius = rb["circles"][0]
        self.assertAlmostEqual(cx, expected["hole_location_x"], places=6)
        self.assertAlmostEqual(cy, expected["hole_location_y"], places=6)
        self.assertAlmostEqual(2 * radius, expected["hole_diameter"], places=6)

        # extension/dimension line geometry exists for the dimension entities
        self.assertGreaterEqual(rb["extension_lines"], rb["dim_count"])

        # part ID, revision and units are on the sheet
        title = next(t for t in rb["sheet_texts"] if t.startswith("PART"))
        self.assertIn("PLATE-001", title)
        self.assertIn("REV A", title)
        self.assertTrue(any("UNITS: mm" in t for t in rb["sheet_texts"]))
        self.assertTrue(any("SCALE 1:1" in t for t in rb["sheet_texts"]))

        # user-provided tolerances are carried into the rendered text
        self.assertTrue(any("±0.1" in t for t in rb["dim_texts"]))
        self.assertTrue(any("±0.05" in t for t in rb["dim_texts"]))

    # -- plan "Prove": two scales ----------------------------------------
    def test_model_space_values_at_two_scales(self):
        results = {}
        for scale in (1.0, 0.5):
            response = self.export({
                "spec": self.fixture["spec"],
                "drawing": {**self.fixture["drawing"], "scale": scale},
            })
            self.assertEqual(response.status_code, 200, response.text)
            results[scale] = (response.json(), readback(response.json()["dxf"]))

        full, half = results[1.0], results[0.5]
        self.assertEqual(full[0]["scale_label"], "1:1")
        self.assertEqual(half[0]["scale_label"], "1:2")

        # sheet geometry scales with the declared view scale
        self.assertEqual(full[1]["top_size"], (100.0, 60.0))
        self.assertEqual(half[1]["top_size"], (50.0, 30.0))
        self.assertEqual(full[1]["side_size"], (100.0, 6.0))
        self.assertEqual(half[1]["side_size"], (50.0, 3.0))
        self.assertAlmostEqual(half[1]["circles"][0][2] * 2, full[1]["circles"][0][2], places=9)

        # real model measurements are scale-independent; drawn distances scale
        self.assertEqual(half[1]["actual"], full[1]["actual"])
        self.assertEqual(full[1]["actual"], [6.0, 9.0, 30.0, 50.0, 60.0, 100.0])
        for full_drawn, half_drawn in zip(full[1]["drawn"], half[1]["drawn"]):
            self.assertAlmostEqual(half_drawn, full_drawn * 0.5, places=6)

    # -- acceptance check 2: edit + regenerate through the document -------
    def test_hole_edit_regenerates_drawing_after_save_and_reopen(self):
        document = self.create_document()
        self.assertEqual(document["revision"], 1)

        first = self.export({"document_id": document["id"], "expected_revision": 1})
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.headers["x-szm-source-revision"], "1")
        rb_first = readback(first.json()["dxf"])
        self.assertIn(9.0, rb_first["actual"])
        self.assertNotIn(10.0, rb_first["actual"])

        # edit the bore9 → 10 mm on the saved, editable model
        update = self.client.put(f"/cad/documents/{document['id']}", json={
            "expected_revision": 1,
            "spec": self.fixture["edited_spec"],
        })
        self.assertEqual(update.status_code, 200, update.text)
        self.assertEqual(update.json()["revision"], 2)

        # save → reopen: authored drawing metadata (units, tolerances) intact
        reopened = self.client.get(f"/cad/documents/{document['id']}")
        self.assertEqual(reopened.status_code, 200)
        stored = reopened.json()
        self.assertEqual(stored["drawing"]["units"], "mm")
        self.assertEqual(stored["drawing"]["part_id"], "PLATE-001")
        tol_by_key = {d["key"]: d.get("tolerance") for d in stored["drawing"]["dimensions"]}
        self.assertEqual(tol_by_key["width"], 0.1)
        self.assertEqual(tol_by_key["hole_diameter"], 0.05)

        # regenerate from the reopened model at its current revision
        second = self.export({"document_id": document["id"], "expected_revision": 2})
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.headers["x-szm-source-revision"], "2")
        payload = second.json()
        self.assertEqual(payload["stale"], [])
        rb_second = readback(payload["dxf"])
        self.assertIn(10.0, rb_second["actual"], "⌀10 must appear after the edit")
        self.assertNotIn(9.0, rb_second["actual"], "⌀9 must not survive the edit")
        self.assertEqual(
            [a for a in rb_second["actual"] if a not in (10.0,)],
            [6.0, 30.0, 50.0, 60.0, 100.0],
        )
        # tolerances retained through regeneration
        self.assertTrue(any("±0.1" in t for t in rb_second["dim_texts"]))
        self.assertTrue(any("±0.05" in t for t in rb_second["dim_texts"]))
        # geometry updated too
        self.assertEqual(rb_second["top_size"], (100.0, 60.0))
        self.assertAlmostEqual(2 * rb_second["circles"][0][2], 10.0, places=6)

        # stale expected_revision is refused instead of silently regenerating
        stale = self.export({"document_id": document["id"], "expected_revision": 1})
        self.assertEqual(stale.status_code, 409, stale.text)

    # -- acceptance check 2b: missing reference identified ----------------
    def test_missing_reference_is_identified_not_replaced(self):
        document = self.create_document()
        update = self.client.put(f"/cad/documents/{document['id']}", json={
            "expected_revision": 1,
            "spec": self.fixture["removed_hole_spec"],
        })
        self.assertEqual(update.status_code, 200, update.text)

        response = self.export({"document_id": document["id"], "expected_revision": 2})
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["status"], "success_with_stale")
        self.assertEqual(
            sorted(payload["stale"]),
            ["hole_diameter", "hole_location_x", "hole_location_y"],
        )
        by_key = {rec["key"]: rec for rec in payload["dimensions"]}
        for key in ("hole_diameter", "hole_location_x", "hole_location_y"):
            self.assertEqual(by_key[key]["status"], "stale", key)
            self.assertIsNone(by_key[key]["value"])
            self.assertIn("hole[0]", by_key[key]["reason"])
        for key in ("width", "height", "thickness"):
            self.assertEqual(by_key[key]["status"], "ok", key)

        rb = readback(payload["dxf"])
        # only the resolvable dimensions exist on the sheet
        self.assertEqual(rb["actual"], [6.0, 60.0, 100.0])
        self.assertEqual(rb["dim_count"], 3)
        # the stale references are called out on the sheet, not re-pointed
        stale_notes = [t for t in rb["sheet_texts"] if t.startswith("STALE")]
        self.assertEqual(len(stale_notes), 3)
        self.assertTrue(all("hole[0]" in t for t in stale_notes))
        self.assertNotIn(9.0, rb["actual"])
        self.assertNotIn(10.0, rb["actual"])

    def test_failing_control_naive_replacement_would_be_detected(self):
        """Failing control for the stale-reference rule.

        A naive implementation that re-points a vanished hole reference at the
        nearest remaining edge would emit some hole-sized or edge dimension
        after the bore is removed. This control fails (AssertionError) if any
        such silent replacement appears; it must keep passing with the
        reference-based implementation.
        """
        document = self.create_document()
        self.client.put(f"/cad/documents/{document['id']}", json={
            "expected_revision": 1,
            "spec": self.fixture["removed_hole_spec"],
        })
        response = self.export({"document_id": document["id"], "expected_revision": 2})
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        rb = readback(payload["dxf"])

        silent_replacement = [
            value for value in rb["actual"]
            if value in (9.0, 10.0)          # phantom bore dimension
            or value in (4.5, 5.0)           # phantom radius dimension
            or value in (45.0, 55.0)         # phantom "edge to centre" re-pointing
        ]
        self.assertEqual(
            silent_replacement, [],
            "stale hole reference was silently re-pointed at different geometry",
        )
        self.assertTrue(payload["stale"], "stale references must be reported")
        # non-vacuity: the control's own detector sees real values it could flag
        self.assertTrue(any(value in (6.0, 60.0, 100.0) for value in rb["actual"]))


if __name__ == "__main__":
    unittest.main()
