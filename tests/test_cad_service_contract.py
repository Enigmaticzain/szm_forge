"""Service-level checks for the CAD kernel's truthfulness and fallback contract.

When OpenCascade cannot load in the current host these tests exercise the
explicit mesh-only fallback. They never treat that display mesh as a B-Rep or
as a volumetric finite-element mesh.
"""
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.main import KERNEL, STEP_CAPABLE, app


class CadServiceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-cad-docs-")
        self.store = DocumentStore(self.tempdir.name)
        self.store_patch = patch.object(main, "DOCUMENT_STORE", self.store)
        self.store_patch.start()
        main.MESH_EXPORT_CACHE.clear()

    def tearDown(self):
        self.store_patch.stop()
        self.tempdir.cleanup()

    def test_health_reports_exact_backend_capability(self):
        response = self.client.get("/cad/health")
        self.assertEqual(response.status_code, 200)
        health = response.json()
        self.assertEqual(health["kernel"], KERNEL)
        self.assertEqual(health["step_capable"], STEP_CAPABLE)
        self.assertEqual(STEP_CAPABLE, KERNEL == "opencascade")

    def test_box_fixture_and_fea_mesh_separation(self):
        response = self.client.post("/cad/mass-properties", json={
            "spec": {"kind": "box", "length": 60, "width": 40, "height": 12},
            "density_kg_m3": 7850,
        })
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertAlmostEqual(data["volume_mm3"], 28_800.0, places=2)
        self.assertAlmostEqual(data["surface_area_mm2"], 7_200.0, places=2)
        self.assertAlmostEqual(data["mass_kg"], 0.22608, places=5)
        self.assertFalse(data["fea_mesh"]["valid_for_fea"])
        self.assertEqual(data["fea_mesh"]["volume_element_count"], 0)
        if KERNEL != "opencascade":
            self.assertEqual(data["geometry_representation"], "triangulated_solid")
            self.assertEqual(data["measurement_method"], "mesh_integration")

    def test_boolean_difference_is_computed_by_selected_kernel(self):
        response = self.client.post("/cad/mass-properties", json={
            "spec": {
                "kind": "boolean", "op": "cut",
                "a": {"kind": "box", "length": 20, "width": 20, "height": 20},
                "b": {"kind": "cylinder", "radius": 3, "height": 30},
            },
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertGreater(response.json()["volume_mm3"], 0)
        self.assertLess(response.json()["volume_mm3"], 8_000)

    def test_invalid_dimensions_and_self_intersecting_profiles_rejected(self):
        zero = self.client.post("/cad/mass-properties", json={
            "spec": {"kind": "box", "length": 0, "width": 10, "height": 10},
        })
        self.assertEqual(zero.status_code, 422)
        crossed = self.client.post("/cad/mass-properties", json={
            "spec": {"kind": "sketch", "points": [[0, 0], [10, 10], [0, 10], [10, 0]], "height": 5},
        })
        self.assertEqual(crossed.status_code, 422)

    def test_mesh_export_cache_is_parameter_keyed_and_bounded(self):
        payload = {"spec": {"kind": "box", "length": 8, "width": 6, "height": 4}, "format": "stl"}
        first = self.client.post("/cad/export", json=payload)
        second = self.client.post("/cad/export", json=payload)
        changed = self.client.post("/cad/export", json={
            "spec": {"kind": "box", "length": 9, "width": 6, "height": 4}, "format": "stl",
        })
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.headers["x-szm-mesh-cache"], "MISS")
        self.assertEqual(second.headers["x-szm-mesh-cache"], "HIT")
        self.assertEqual(changed.headers["x-szm-mesh-cache"], "MISS")
        self.assertEqual(first.content, second.content)

        bounded = main.BoundedExportCache(max_bytes=8, max_entry_bytes=6)
        bounded.put("first", b"12345")
        bounded.put("second", b"abcde")
        self.assertLessEqual(bounded.current_bytes, 8)
        self.assertIsNone(bounded.get("first"))
        bounded.put("large", b"0123456")
        self.assertIsNone(bounded.get("large"))

    def test_document_save_reopen_and_revision_invalidates_derived_mesh(self):
        payload = {
            "name": "persisted-box",
            "spec": {"kind": "box", "length": 20, "width": 10, "height": 5},
            "material_id": "MAT-STEEL-STRUCT",
            "density_kg_m3": 7850,
        }
        created = self.client.post("/cad/documents", json=payload)
        self.assertEqual(created.status_code, 201, created.text)
        doc = created.json()
        self.assertEqual(doc["revision"], 1)
        self.assertEqual(doc["schema_version"], 1)

        # New store instance models a service restart; the saved editable spec
        # and material parameters must reconstruct from disk.
        main.DOCUMENT_STORE = DocumentStore(self.tempdir.name)
        reopened = self.client.get(f"/cad/documents/{doc['id']}")
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.json()["spec"], doc["spec"])
        self.assertEqual(reopened.json()["material_id"], "MAT-STEEL-STRUCT")

        mesh = self.client.post(f"/cad/documents/{doc['id']}/mesh?expected_revision=1")
        self.assertEqual(mesh.status_code, 200, mesh.text)
        self.assertEqual(mesh.headers["x-szm-source-revision"], "1")
        self.assertEqual(mesh.headers["x-szm-volume-fea-mesh"], "false")
        current = self.client.get(f"/cad/documents/{doc['id']}").json()
        self.assertEqual(current["derived_mesh"]["state"], "current")

        updated = self.client.put(f"/cad/documents/{doc['id']}", json={
            "expected_revision": 1,
            "spec": {"kind": "box", "length": 25, "width": 10, "height": 5},
        })
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["revision"], 2)
        self.assertEqual(updated.json()["derived_mesh"]["state"], "invalidated_by_source_revision")
        stale_mesh = self.client.post(f"/cad/documents/{doc['id']}/mesh?expected_revision=1")
        self.assertEqual(stale_mesh.status_code, 409)

        stale = self.client.put(f"/cad/documents/{doc['id']}", json={
            "expected_revision": 1,
            "spec": {"kind": "box", "length": 30, "width": 10, "height": 5},
        })
        self.assertEqual(stale.status_code, 409)

    def test_document_schema_v0_migrates_and_path_ids_are_validated(self):
        old_id = str(uuid.uuid4())
        old_file = Path(self.tempdir.name) / f"{old_id}.json"
        old_file.write_text(json.dumps({
            "id": old_id,
            "name": "legacy",
            "spec": {"kind": "box", "length": 10, "width": 8, "height": 4},
        }), encoding="utf-8")
        migrated = self.client.get(f"/cad/documents/{old_id}")
        self.assertEqual(migrated.status_code, 200, migrated.text)
        self.assertEqual(migrated.json()["schema_version"], 1)
        self.assertEqual(migrated.json()["derived_mesh"]["state"], "invalidated_by_schema_migration")
        self.assertEqual(self.client.get("/cad/documents/not-a-uuid").status_code, 404)

    # ------------------------------------------------------------------
    # Assignment 018 / F05 — assembly bounds in the world frame
    # ------------------------------------------------------------------
    @staticmethod
    def _report(client, spec):
        response = client.post("/cad/assembly-report", json={"spec": spec})
        assert response.status_code == 200, response.text
        return response.json()

    @staticmethod
    def _cube(label, x=0.0, y=0.0, z=0.0, size=10.0, **placement):
        return {"label": label, "x": x, "y": y, "z": z,
                "spec": {"kind": "box", "length": size, "width": size, "height": size},
                **placement}

    def test_two_translated_cubes_report_the_true_world_envelope(self):
        spec = {"kind": "assembly",
                "items": [self._cube("a", x=0.0), self._cube("b", x=100.0)]}
        data = self._report(self.client, spec)
        bounds = data["system"]["bounds"]
        self.assertEqual(bounds["min_mm"], [-5.0, -5.0, -5.0])
        self.assertEqual(bounds["max_mm"], [105.0, 5.0, 5.0])
        self.assertEqual(bounds["size_mm"], [110.0, 10.0, 10.0])
        # legacy keys stay populated with the corrected world values
        self.assertEqual(data["system"]["bbox_size_mm"], [110.0, 10.0, 10.0])
        self.assertEqual(data["frame"]["name"], "assembly_world")
        self.assertEqual(data["frame"]["units"], "mm")
        # each placed part keeps its authored size and its own world box
        self.assertEqual(data["items"][1]["local_size_mm"], [10.0, 10.0, 10.0])
        self.assertEqual(data["items"][1]["world_bounds"]["min_mm"], [95.0, -5.0, -5.0])
        self.assertEqual(data["items"][1]["placement"]["x"], 100.0)
        # the reported box must contain every measured occurrence
        for item in data["items"]:
            for axis in range(3):
                self.assertLessEqual(bounds["min_mm"][axis], item["world_bounds"]["min_mm"][axis])
                self.assertGreaterEqual(bounds["max_mm"][axis], item["world_bounds"]["max_mm"][axis])

    def test_reversing_insertion_order_does_not_change_assembly_bounds(self):
        forward = {"kind": "assembly",
                   "items": [self._cube("a", x=0.0), self._cube("b", x=100.0)]}
        reversed_spec = {"kind": "assembly",
                         "items": [self._cube("b", x=100.0), self._cube("a", x=0.0)]}
        self.assertEqual(self._report(self.client, forward)["system"]["bounds"],
                         self._report(self.client, reversed_spec)["system"]["bounds"])

    def test_rotated_unequal_block_exchanges_x_and_y_extents_without_changing_volume(self):
        spec = {"kind": "assembly", "items": [{
            "label": "block", "rz": 90,
            "spec": {"kind": "box", "length": 20, "width": 10, "height": 5},
        }]}
        data = self._report(self.client, spec)
        bounds = data["system"]["bounds"]
        self.assertEqual(bounds["size_mm"], [10.0, 20.0, 5.0])
        self.assertEqual(data["items"][0]["local_size_mm"], [20.0, 10.0, 5.0])
        self.assertAlmostEqual(data["items"][0]["volume_mm3"], 1000.0, places=2)

        # 90 deg about Z is a permutation, so the volume is unchanged;
        # rotations about the other axes must also widen the envelope.
        tilted = {"kind": "assembly", "items": [{
            "label": "block", "rz": 45,
            "spec": {"kind": "box", "length": 20, "width": 10, "height": 5},
        }]}
        tilted_bounds = self._report(self.client, tilted)["system"]["bounds"]
        self.assertGreater(tilted_bounds["size_mm"][0], 20.0)
        self.assertAlmostEqual(tilted_bounds["size_mm"][0], tilted_bounds["size_mm"][1], places=3)

    def test_pattern_occurrences_are_measured_where_they_are_placed(self):
        linear = {"kind": "assembly", "items": [{
            **self._cube("p"),
            "pattern": {"mode": "linear", "count": 3, "dx": 50.0},
        }]}
        data = self._report(self.client, linear)
        self.assertEqual(len(data["items"]), 3)
        self.assertEqual([i["world_bounds"]["min_mm"][0] for i in data["items"]],
                         [-5.0, 45.0, 95.0])
        self.assertEqual(data["system"]["bounds"]["size_mm"], [110.0, 10.0, 10.0])
        self.assertEqual(data["items"][2]["pattern_index"], 2)

        polar = {"kind": "assembly", "items": [{
            "label": "bolt",
            "spec": {"kind": "cylinder", "radius": 2, "height": 6},
            "pattern": {"mode": "polar", "count": 4, "radius": 50.0, "start_deg": 0.0},
        }]}
        polar_bounds = self._report(self.client, polar)["system"]["bounds"]
        self.assertEqual(polar_bounds["size_mm"], [104.0, 104.0, 6.0])

    def test_assembly_bounds_route_reports_the_same_envelope_and_frame(self):
        spec = {"kind": "assembly", "items": [
            self._cube("a", x=0.0, z=-2.5), self._cube("b", x=100.0, rz=30.0)]}
        report = self._report(self.client, spec)
        response = self.client.post("/cad/assembly-bounds", json={"spec": spec})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["frame"]["name"], "assembly_world")
        self.assertEqual(data["measurement"], "transformed_vertices")
        self.assertEqual(data["system"]["bounds"], report["system"]["bounds"])
        # the analytic box fallback must not under-report a rotated part
        fallback = self.client.post("/cad/assembly-bounds",
                                    json={"spec": spec, "include_vertices": False}).json()
        for axis in range(3):
            self.assertLessEqual(fallback["system"]["bounds"]["min_mm"][axis],
                                 data["system"]["bounds"]["min_mm"][axis] + 1e-6)
            self.assertGreaterEqual(fallback["system"]["bounds"]["max_mm"][axis],
                                    data["system"]["bounds"]["max_mm"][axis] - 1e-6)

    def test_step_export_does_not_fabricate_a_mesh_as_step(self):
        response = self.client.post("/cad/export", json={
            "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
            "format": "step",
        })
        if STEP_CAPABLE:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"ISO-10303-21", response.content[:512])
        else:
            self.assertEqual(response.status_code, 501)


if __name__ == "__main__":
    unittest.main()
