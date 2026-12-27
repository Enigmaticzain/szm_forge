"""Bearing housing family — assignment 19.001.

Acceptance under test:
1. Changing hole spacing moves both hole axes symmetrically while retaining
   stable port IDs.
2. An edit that opens the bearing seat through a wall yields a specific
   invalid-geometry diagnostic and preserves the last valid revision.

Prove row: change bearing series, measure bore axis and wall margins, reopen
and inspect port IDs; reject a negative wall before replacing geometry.

Geometry probes use a small numpy ray-parity cast (no rtree/networkx in the
mesh requirements) against the built manifold mesh: points inside the
mounting holes / seat bore must be outside the solid, material points inside.
"""
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi import HTTPException
from fastapi.testclient import TestClient

from cad_service import main, standard_parts as sp
from cad_service.documents import DocumentStore, bearing_housing_report
from cad_service.main import app

PORT_IDS = ["bearing_axis", "bearing_shoulder", "mounting_plane",
            "mounting_hole_1", "mounting_hole_2"]


def _inside(mesh, point) -> bool:
    """Ray-parity point-in-solid test (slightly slanted +X ray)."""
    tris = np.asarray(mesh.triangles, dtype=float)
    origin = np.asarray(point, dtype=float)
    direction = np.array([1.0, 0.11, 0.05])
    direction = direction / np.linalg.norm(direction)
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = v1 - v0, v2 - v0
    pvec = np.cross(direction, e2)
    det = np.einsum("ij,ij->i", e1, pvec)
    mask = np.abs(det) > 1e-12
    inv = 1.0 / det[mask]
    tvec = origin - v0[mask]
    u = np.einsum("ij,ij->i", tvec, pvec[mask]) * inv
    qvec = np.cross(tvec, e1[mask])
    v = np.einsum("j,ij->i", direction, qvec) * inv
    t = np.einsum("ij,ij->i", e2[mask], qvec) * inv
    hits = (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-9)
    return bool(hits.sum() % 2 == 1)


def _port(ports, port_id):
    return next(p for p in ports if p["port_id"] == port_id)


class HousingRecipeTests(unittest.TestCase):
    def test_default_recipe_ports_margins_and_hash(self):
        derived = sp.bearing_housing_derived({})
        self.assertEqual([p["port_id"] for p in derived["ports"]], PORT_IDS)
        axis = _port(derived["ports"], "bearing_axis")
        self.assertEqual(axis["origin_mm"], [0.0, 0.0, 54.0])
        self.assertEqual(axis["axis_local"], [0.0, 1.0, 0.0])
        self.assertEqual(axis["diameter_mm"], 47.0)  # 6204 OD (ISO 15)
        self.assertEqual(axis["stable_ref"], "bearing_seat/bearing_axis")
        plane = _port(derived["ports"], "mounting_plane")
        self.assertEqual(plane["origin_mm"], [0.0, 0.0, 0.0])
        self.assertEqual(plane["axis_local"], [0.0, 0.0, 1.0])
        self.assertEqual(_port(derived["ports"], "mounting_hole_1")["origin_mm"],
                         [-60.0, 0.0, 0.0])
        self.assertEqual(_port(derived["ports"], "mounting_hole_2")["origin_mm"],
                         [60.0, 0.0, 0.0])
        self.assertEqual(_port(derived["ports"], "mounting_hole_1")["diameter_mm"], 9.0)
        margins = derived["margins_mm"]
        self.assertEqual(margins["radial_wall_mm"], 9.0)
        self.assertEqual(margins["bottom_wall_mm"], 20.5)   # 54 - 23.5 - 10
        self.assertEqual(margins["shoulder_land_mm"], 11.5)  # (47 - 24) / 2
        self.assertEqual(margins["back_wall_mm"], 14.0)      # 36 - 22
        again = sp.bearing_housing_derived({})
        self.assertEqual(derived["recipe_hash"], again["recipe_hash"])
        moved = sp.bearing_housing_derived({"bolt_spacing_mm": 100.0})
        self.assertNotEqual(derived["recipe_hash"], moved["recipe_hash"])

    def test_bearing_series_change_moves_seat_axis_stays_on_datum(self):
        by_designation = {
            des: sp.bearing_housing_derived({"bearing_designation": des})
            for des in ("6204", "6207", "6306")
        }
        seats = {des: d["derived_mm"]["seat_diameter_mm"]
                 for des, d in by_designation.items()}
        self.assertEqual(seats, {"6204": 47.0, "6207": 72.0, "6306": 72.0})
        for derived in by_designation.values():
            axis = _port(derived["ports"], "bearing_axis")
            self.assertEqual(axis["origin_mm"], [0.0, 0.0, 54.0])
            self.assertEqual(axis["axis_local"], [0.0, 1.0, 0.0])
        self.assertEqual(by_designation["6306"]["margins_mm"]["bottom_wall_mm"], 8.0)
        self.assertEqual(by_designation["6306"]["derived_mm"]["boss_outer_diameter_mm"], 90.0)
        self.assertEqual(by_designation["6204"]["derived_mm"]["through_bore_diameter_mm"], 24.0)

    def test_bolt_spacing_moves_both_holes_symmetrically_ids_stable(self):
        for spacing in (100.0, 120.0, 140.0):
            derived = sp.bearing_housing_derived({"bolt_spacing_mm": spacing})
            self.assertEqual([p["port_id"] for p in derived["ports"]], PORT_IDS)
            hole1 = _port(derived["ports"], "mounting_hole_1")["origin_mm"]
            hole2 = _port(derived["ports"], "mounting_hole_2")["origin_mm"]
            self.assertEqual(hole1, [-spacing / 2.0, 0.0, 0.0])
            self.assertEqual(hole2, [spacing / 2.0, 0.0, 0.0])
            self.assertEqual(hole1[0] + hole2[0], 0.0)  # symmetric about x=0
            self.assertEqual(_port(derived["ports"], "bearing_axis")["origin_mm"],
                             [0.0, 0.0, 54.0])

    def test_negative_and_thin_wall_rejected_before_geometry(self):
        for wall in (-1.0, 0.5, 1.0):
            with self.assertRaises(sp.BearingHousingInvalid) as ctx:
                sp.bearing_housing_derived({"wall_thickness_mm": wall})
            self.assertEqual(ctx.exception.code, "invalid_bearing_housing")
            message = str(ctx.exception)
            self.assertIn("radial wall", message)
            self.assertIn(f"{wall:g} mm", message)
        with self.assertRaises(HTTPException) as ctx:
            sp.build_bearing_housing(wall_thickness_mm=-1.0)
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn("invalid_bearing_housing", ctx.exception.detail)
        self.assertIn("break through the boss wall", ctx.exception.detail)

    def test_seat_through_bottom_wall_rejected_with_margin(self):
        with self.assertRaises(sp.BearingHousingInvalid) as ctx:
            sp.bearing_housing_derived({"shaft_height_mm": 30.0})
        message = str(ctx.exception)
        self.assertIn("breaks through the bottom wall", message)
        self.assertIn("bottom_wall_mm=-3.5", message)
        # Series change alone can open the seat through the bottom wall:
        with self.assertRaises(sp.BearingHousingInvalid) as ctx:
            sp.bearing_housing_derived({"bearing_designation": "6212"})
        self.assertIn("seat_diameter_mm=110", str(ctx.exception))
        self.assertIn("bottom_wall_mm=-11", str(ctx.exception))

    def test_other_coupled_limits_name_their_margin(self):
        cases = [
            ({"bolt_spacing_mm": 200.0}, "hole_edge_margin_mm=-24.5"),
            ({"shoulder_depth_mm": 10.0}, "does not fit the seat"),
            ({"shoulder_depth_mm": 35.0}, "back_wall_mm of 1 mm"),
            ({"shaft_clearance_mm": 20.0}, "shoulder_land_mm=-6.5"),
            ({"base_length_mm": 60.0}, "boss_to_base_end_mm=-2.5"),
            ({"bearing_designation": "9999"}, "not in the ISO 15 table"),
            ({"mounting_fastener_size": "M12"}, "no clearance hole"),
            ({"wall_thickness_mm": float("nan")}, "must be a finite number"),
        ]
        for params, fragment in cases:
            with self.subTest(params=params):
                with self.assertRaises(sp.BearingHousingInvalid) as ctx:
                    sp.bearing_housing_derived(params)
                self.assertIn(fragment, str(ctx.exception))


class HousingGeometryTests(unittest.TestCase):
    def test_default_housing_mesh_bounds_and_watertight(self):
        mesh, meta = sp.build_bearing_housing()
        self.assertTrue(mesh.is_watertight)
        self.assertGreater(float(mesh.volume), 0)
        bounds = mesh.bounds.tolist()
        self.assertEqual(bounds[0], [-80.0, -45.0, 0.0])
        self.assertEqual(bounds[1], [80.0, 45.0, 86.5])  # 54 + 32.5 boss crown
        self.assertEqual([p["port_id"] for p in meta["ports"]], PORT_IDS)
        self.assertEqual(meta["features"][0]["feature_id"], "mounting_base")
        self.assertEqual(meta["features"][2]["feature_id"], "bearing_seat")

    def test_mesh_probes_holes_seat_counterbore_and_shoulder_land(self):
        mesh, _ = sp.build_bearing_housing()
        # Mounting holes are voids at x=±60; base material between them is solid.
        self.assertFalse(_inside(mesh, (-60.0, 0.3, 5.0)))
        self.assertFalse(_inside(mesh, (60.0, -0.2, 5.0)))
        self.assertTrue(_inside(mesh, (30.0, 10.0, 5.0)))
        # Seat counterbore (front, y > shoulder at y=-4): axis point is void.
        self.assertFalse(_inside(mesh, (0.3, 10.0, 54.0)))
        # Through bore behind the shoulder: axis point is void too.
        self.assertFalse(_inside(mesh, (0.3, -12.0, 54.0)))
        # Same radial station (r=18.3, between through r=12 and seat r=23.5):
        # solid in the through-bore region, void in the seat counterbore —
        # this is the shoulder step in the actual mesh.
        self.assertTrue(_inside(mesh, (18.3, -10.0, 54.0)))
        self.assertFalse(_inside(mesh, (18.3, 10.0, 54.0)))
        # Boss crown above the bore is material.
        self.assertTrue(_inside(mesh, (0.3, 0.0, 80.0)))

    def test_spacing_edit_moves_hole_voids_in_mesh(self):
        mesh, meta = sp.build_bearing_housing(bolt_spacing_mm=100.0)
        self.assertFalse(_inside(mesh, (-50.0, 0.3, 5.0)))
        self.assertFalse(_inside(mesh, (50.0, -0.2, 5.0)))
        # The old hole stations are solid base again.
        self.assertTrue(_inside(mesh, (-60.0, 0.3, 5.0)))
        self.assertTrue(_inside(mesh, (60.0, -0.2, 5.0)))
        self.assertEqual(_port(meta["ports"], "mounting_hole_1")["origin_mm"][0], -50.0)

    def test_every_catalogue_designation_and_fastener_builds(self):
        entry = next(e for entries in sp.CATALOG.values() for e in entries
                     if e["part"] == "bearing_housing")
        designations = next(p["options"] for p in entry["params"]
                            if p["key"] == "bearing_designation")
        options = [o["value"] for o in designations]
        self.assertEqual(options, list(sp.BEARING_HOUSING_DESIGNATIONS))
        for designation in options:
            self.assertIn(designation, sp.BEARINGS)
            mesh, meta = sp.build_standard(
                sp.BearingHousingSpec(bearing_designation=designation))
            self.assertTrue(mesh.is_watertight, designation)
            self.assertEqual(meta["seat_diameter_mm"],
                             float(sp.BEARINGS[designation][1]))
        for size, hole_mm in (("M6", 6.6), ("M8", 9.0), ("M10", 11.0)):
            mesh, meta = sp.build_bearing_housing(mounting_fastener_size=size)
            self.assertTrue(mesh.is_watertight, size)
            self.assertEqual(meta["mounting_hole_diameter_mm"], hole_mm)
            self.assertEqual(meta["attached_fastener"]["size"], size)

    def test_attached_m8_fastener_and_preset(self):
        _, meta = sp.build_bearing_housing()
        attached = meta["attached_fastener"]
        self.assertEqual(attached["part"], "hex_bolt")
        self.assertEqual(attached["size"], "M8")
        self.assertEqual(attached["port_id"], "mounting_hole_1")
        self.assertEqual(attached["position_mm"], [-60.0, 0.0, 10.0])
        self.assertEqual(attached["hole_diameter_mm"], 9.0)
        preset = next(p for p in sp._presets()
                      if p["label"].startswith("Bearing housing"))
        items = preset["spec"]["items"]
        bolt = next(i for i in items if i["spec"].get("part") == "hex_bolt")
        self.assertEqual((bolt["x"], bolt["y"], bolt["z"]), (-60.0, 0.0, -20.0))
        self.assertEqual(bolt["spec"]["size"], "M8")


class HousingApiAndDocumentTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = __import__("tempfile").TemporaryDirectory(prefix="szm-housing-")
        self.root = Path(self.tempdir.name)
        self.store_patch = patch.object(main, "DOCUMENT_STORE",
                                        DocumentStore(self.root))
        self.store_patch.start()
        self.client = TestClient(app)

    def tearDown(self):
        self.store_patch.stop()
        self.tempdir.cleanup()

    def _built_spec(self, **params):
        response = self.client.post("/cad/standard-part",
                                    json={"part": "bearing_housing", "params": params})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_standard_part_endpoint_exposes_ports(self):
        body = self._built_spec()
        self.assertEqual(body["spec"]["kind"], "bearing_housing")
        self.assertEqual([p["port_id"] for p in body["computed"]["ports"]], PORT_IDS)
        self.assertEqual(body["computed"]["attached_fastener"]["size"], "M8")
        self.assertTrue(body["mesh_stats"]["watertight"])
        self.assertEqual(body["mesh_stats"]["bbox_mm"]["max"], [80.0, 45.0, 86.5])

    def test_invalid_combination_endpoint_is_actionable(self):
        response = self.client.post(
            "/cad/standard-part",
            json={"part": "bearing_housing", "params": {"bolt_spacing_mm": 200}})
        self.assertEqual(response.status_code, 422, response.text)
        detail = response.json()["detail"]
        self.assertEqual(detail["error"], "unbuildable_combination")
        self.assertIn("invalid_bearing_housing", detail["message"])
        self.assertIn("hole_edge_margin_mm=-24.5", detail["message"])

    def test_preset_assembly_builds_through_report(self):
        preset = next(p for p in sp._presets()
                      if p["label"].startswith("Bearing housing"))
        response = self.client.post("/cad/assembly-report",
                                    json={"spec": preset["spec"]})
        self.assertEqual(response.status_code, 200, response.text)
        items = response.json()["items"]
        self.assertEqual(len(items), 2)
        labels = " ".join(i.get("label", "") for i in items)
        self.assertIn("bearing housing", labels)
        self.assertIn("hex bolt", labels)

    def test_invalid_edit_preserves_last_valid_revision(self):
        spec = self._built_spec()["spec"]
        created = self.client.post("/cad/documents",
                                   json={"name": "housing-6204", "spec": spec})
        self.assertEqual(created.status_code, 201, created.text)
        document_id = created.json()["id"]
        stored_file = next(self.root.glob("*.json"))
        digest_before = hashlib.sha256(stored_file.read_bytes()).hexdigest()

        rejected = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1,
                  "spec": {**spec, "shaft_height_mm": 30}})
        self.assertEqual(rejected.status_code, 422, rejected.text[:400])
        detail = rejected.json()["detail"]
        self.assertEqual(detail["error"], "geometry_build_failed")
        self.assertEqual(detail["current_revision"], 1)
        self.assertIn("invalid_bearing_housing", detail["message"])
        self.assertIn("bottom_wall_mm=-3.5", detail["message"])

        # Last valid revision is byte-identical on disk and still reopenable.
        self.assertEqual(hashlib.sha256(stored_file.read_bytes()).hexdigest(),
                         digest_before)
        reopened = self.client.get(f"/cad/documents/{document_id}")
        self.assertEqual(reopened.status_code, 200, reopened.text)
        self.assertEqual(reopened.json()["revision"], 1)
        self.assertEqual(reopened.json()["spec"]["shaft_height_mm"], 54.0)
        report = reopened.json()["housing_report"]
        self.assertTrue(report["valid"])
        self.assertEqual([p["port_id"] for p in report["ports"]], PORT_IDS)

    def test_spacing_edit_reopen_keeps_port_ids_moves_axes(self):
        spec = self._built_spec()["spec"]
        created = self.client.post("/cad/documents",
                                   json={"name": "housing-6204", "spec": spec})
        document_id = created.json()["id"]

        edited = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1,
                  "spec": {**spec, "bolt_spacing_mm": 100}})
        self.assertEqual(edited.status_code, 200, edited.text)
        self.assertEqual(edited.json()["revision"], 2)
        self.assertEqual(edited.json()["derived_results"]["state"],
                         "invalidated_by_source_revision")

        # Restart the store on the same directory: reopen from disk only.
        self.store_patch.stop()
        patch.object(main, "DOCUMENT_STORE", DocumentStore(self.root)).start()
        self.addCleanup(self.store_patch.stop)
        reopened = self.client.get(f"/cad/documents/{document_id}").json()
        self.assertEqual(reopened["revision"], 2)
        ports = reopened["housing_report"]["ports"]
        self.assertEqual([p["port_id"] for p in ports], PORT_IDS)
        self.assertEqual(_port(ports, "mounting_hole_1")["origin_mm"], [-50.0, 0.0, 0.0])
        self.assertEqual(_port(ports, "mounting_hole_2")["origin_mm"], [50.0, 0.0, 0.0])
        self.assertEqual(_port(ports, "bearing_axis")["origin_mm"], [0.0, 0.0, 54.0])
        self.assertEqual(_port(ports, "bearing_axis")["diameter_mm"], 47.0)
        measured = self.client.post(
            f"/cad/documents/{document_id}/mass-properties?expected_revision=2")
        self.assertEqual(measured.status_code, 200, measured.text)
        self.assertGreater(measured.json()["measurement"]["volume_mm3"], 0)

    def test_structural_report_covers_invalid_and_non_housing_specs(self):
        self.assertIsNone(bearing_housing_report({"kind": "box", "length": 1}))
        self.assertIsNone(bearing_housing_report(None))
        store = DocumentStore(self.root)
        bad = store.create("bad-housing",
                           {**sp.BearingHousingSpec().model_dump(),
                            "shaft_height_mm": 30.0})
        report = store.housing_report(bad["id"])
        self.assertFalse(report["valid"])
        self.assertEqual(report["code"], "invalid_bearing_housing")
        self.assertIn("bottom_wall_mm=-3.5", report["diagnostic"])
        self.assertEqual(report["ports"], [])
        self.assertEqual(store.get(bad["id"])["revision"], 1)  # read did not write


if __name__ == "__main__":
    unittest.main()
