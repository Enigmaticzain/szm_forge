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

    def test_assembly_clash_distinguishes_clearance_contact_and_interference(self):
        def check(second_x, tolerance=0.01):
            response = self.client.post("/cad/assembly-clash", json={
                "revision": 7,
                "tolerance_mm": tolerance,
                "search_length": 2,
                "spec": {"kind": "assembly", "items": [
                    {"id": "plate-a", "label": "Plate A", "spec": {
                        "kind": "box", "length": 10, "width": 10, "height": 10}},
                    {"id": "plate-b", "label": "Plate B", "x": second_x, "spec": {
                        "kind": "box", "length": 10, "width": 10, "height": 10}},
                ]},
            })
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        gap = check(10.5)
        self.assertEqual(gap["near_contacts"][0]["classification"], "separated")
        self.assertAlmostEqual(gap["near_contacts"][0]["clearance_mm"], 0.5, places=3)
        contact = check(10.0)
        self.assertEqual(contact["contacts"][0]["classification"], "touching")
        self.assertEqual(contact["contacts"][0]["occurrence_id_i"], "plate-a")
        self.assertEqual(contact["contacts"][0]["occurrence_id_j"], "plate-b")
        self.assertEqual(contact["contacts"][0]["revision"], 7)
        self.assertEqual(contact["contacts"][0]["transform_j"][0][3], 10.0)
        overlap = check(9.5)
        self.assertEqual(overlap["clashes"][0]["classification"], "intersecting")
        self.assertAlmostEqual(overlap["clashes"][0]["overlap_volume_mm3"], 50.0, places=3)
        self.assertEqual(overlap["clashes"][0]["occurrence_id_i"], "plate-a")
        self.assertEqual(overlap["clashes"][0]["occurrence_id_j"], "plate-b")
        swapped = self.client.post("/cad/assembly-clash", json={
            "search_length": 2,
            "spec": {"kind": "assembly", "items": [
                {"id": "plate-b", "label": "Plate B", "x": 9.5, "spec": {
                    "kind": "box", "length": 10, "width": 10, "height": 10}},
                {"id": "plate-a", "label": "Plate A", "spec": {
                    "kind": "box", "length": 10, "width": 10, "height": 10}},
            ]},
        }).json()
        self.assertAlmostEqual(swapped["clashes"][0]["overlap_volume_mm3"],
                               overlap["clashes"][0]["overlap_volume_mm3"], places=6)

        # A sub-tolerance gap is touching; a larger gap remains separated.
        self.assertEqual(check(10.005, 0.01)["contacts"][0]["classification"], "touching")
        self.assertEqual(check(10.02, 0.01)["near_contacts"][0]["classification"], "separated")

    def test_assembly_clash_uses_saved_occurrence_revision_and_rejects_stale_request(self):
        saved = self.client.post("/cad/documents", json={
            "name": "saved-assembly",
            "spec": {"kind": "assembly", "items": [
                {"id": "occ-a", "label": "A", "spec": {
                    "kind": "box", "length": 10, "width": 10, "height": 10}},
                {"id": "occ-b", "label": "B", "x": 10, "spec": {
                    "kind": "box", "length": 10, "width": 10, "height": 10}},
            ]},
        })
        self.assertEqual(saved.status_code, 201, saved.text)
        document = saved.json()
        stale = self.client.post("/cad/assembly-clash", json={
            "document_id": document["id"], "expected_revision": 2,
        })
        self.assertEqual(stale.status_code, 409)
        missing_revision = self.client.post("/cad/assembly-clash", json={
            "document_id": document["id"],
        })
        self.assertEqual(missing_revision.status_code, 422)
        result = self.client.post("/cad/assembly-clash", json={
            "document_id": document["id"], "expected_revision": 1,
        })
        self.assertEqual(result.status_code, 200, result.text)
        contact = result.json()["contacts"][0]
        self.assertEqual(result.json()["revision"], 1)
        self.assertEqual(contact["occurrence_id_i"], "occ-a")
        self.assertEqual(contact["occurrence_id_j"], "occ-b")
        self.assertEqual(contact["revision"], 1)

    def test_mate_rule_excludes_only_declared_touching_pair(self):
        base = {"kind": "assembly", "items": [
            {"id": "a", "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}},
            {"id": "b", "x": 10, "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}},
        ]}
        base["mate_rules"] = [{"occurrence_a": "a", "occurrence_b": "b"}]
        contact = self.client.post("/cad/assembly-clash", json={"spec": base}).json()
        self.assertEqual(contact["contacts"], [])
        self.assertEqual(len(contact["mate_exclusions"]), 1)
        self.assertTrue(contact["mate_exclusions"][0]["excluded_by_mate_rule"])

        base["items"][1]["x"] = 9
        overlap = self.client.post("/cad/assembly-clash", json={"spec": base}).json()
        self.assertEqual(overlap["clash_count"], 1)
        self.assertEqual(overlap["mate_exclusions"], [])

        base["mate_rules"] = [{"occurrence_a": "a", "occurrence_b": "missing"}]
        invalid = self.client.post("/cad/assembly-clash", json={"spec": base})
        self.assertEqual(invalid.status_code, 422)

    def test_assembly_clash_nominal_clearance_hole_and_offset_interference(self):
        def inspect(bolt_x):
            response = self.client.post("/cad/assembly-clash", json={
                "search_length": 2,
                "spec": {"kind": "assembly", "items": [
                    {"id": "hole-plate", "label": "9 mm hole", "spec": {
                        "kind": "tube", "outer_radius": 10, "inner_radius": 4.5, "height": 10}},
                    {"id": "bolt", "label": "8 mm bolt", "x": bolt_x, "spec": {
                        "kind": "cylinder", "radius": 4, "height": 10}},
                ]},
            })
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        centered = inspect(0)
        self.assertEqual(centered["near_contacts"][0]["classification"], "separated")
        self.assertAlmostEqual(centered["near_contacts"][0]["clearance_mm"], 0.5, delta=0.08)
        offset = inspect(1)
        self.assertEqual(offset["clashes"][0]["classification"], "intersecting")
        self.assertGreater(offset["clashes"][0]["overlap_volume_mm3"], 0)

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
