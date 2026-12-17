"""Service-level checks for the CAD kernel's truthfulness and fallback contract.

When OpenCascade cannot load in the current host these tests exercise the
explicit mesh-only fallback. They never treat that display mesh as a B-Rep or
as a volumetric finite-element mesh.
"""
import json
import math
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

    def _assembly_report(self, items, **extra):
        response = self.client.post("/cad/assembly-report", json={
            "spec": {"kind": "assembly", "items": items}, **extra,
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_bom_mixed_material_masses_reconcile_in_either_order(self):
        cube = {"kind": "box", "length": 10, "width": 10, "height": 10}
        candidates = [
            {"label": "light", "spec": cube, "material_id": "MAT-LIGHT", "density_kg_m3": 1000},
            {"label": "heavy", "spec": cube, "material_id": "MAT-HEAVY", "density_kg_m3": 9000},
        ]
        try:
            import pint
            units = pint.UnitRegistry()
            unit_volume = units.Quantity(1000, "millimeter ** 3").to("meter ** 3")
            expected = sum(
                (unit_volume * units.Quantity(density, "kilogram / meter ** 3")).to("kilogram").magnitude
                for density in (1000, 9000)
            )
        except ImportError:
            # Same SI dimensional reduction as the optional Pint oracle.
            expected = sum(1000 * 1e-9 * density for density in (1000, 9000))

        reports = [self._assembly_report(items) for items in (candidates, list(reversed(candidates)))]
        # Baseline control: the old geometry-only row multiplied its first
        # rounded unit mass, yielding 0.002 kg or 0.018 kg by insertion order.
        self.assertEqual(round(0.001, 4) * 2, 0.002)
        self.assertEqual(round(0.009, 4) * 2, 0.018)
        for report in reports:
            self.assertEqual(len(report["bom"]), 2)
            self.assertAlmostEqual(report["total"]["mass_kg"], expected, places=12)
            self.assertAlmostEqual(
                math.fsum(row["total_mass_kg"] for row in report["bom"]), expected, places=12,
            )
            self.assertTrue(report["total"]["mass_complete"])
            self.assertEqual(len(report["item_to_bom_row"]), 2)
        self.assertEqual(
            {row["row_id"] for row in reports[0]["bom"]},
            {row["row_id"] for row in reports[1]["bom"]},
        )

    def test_bom_duplicate_plate_then_material_change_reconciles_delta(self):
        plate = {"kind": "box", "length": 10, "width": 10, "height": 10}
        duplicate = [
            {"label": "plate-1", "spec": plate, "x": 0, "material_id": "LIGHT", "density_kg_m3": 1000},
            {"label": "plate-2", "spec": plate, "x": 100, "material_id": "LIGHT", "density_kg_m3": 1000},
        ]
        doubled = self._assembly_report(duplicate)
        self.assertEqual(len(doubled["bom"]), 1)
        self.assertEqual(doubled["bom"][0]["quantity"], 2)
        self.assertAlmostEqual(doubled["total"]["mass_kg"], 0.002, places=12)

        changed = [dict(duplicate[0]), {**duplicate[1], "material_id": "HEAVY", "density_kg_m3": 9000}]
        reconciled = self._assembly_report(changed)
        self.assertEqual(len(reconciled["bom"]), 2)
        self.assertAlmostEqual(reconciled["total"]["mass_kg"], 0.010, places=12)
        self.assertAlmostEqual(reconciled["total"]["mass_kg"] - doubled["total"]["mass_kg"], 0.008, places=12)
        self.assertAlmostEqual(
            math.fsum(row["total_mass_kg"] for row in reconciled["bom"]), 0.010, places=12,
        )

    def test_bom_groups_by_geometry_material_grade_and_density_revision(self):
        cube = {"kind": "box", "length": 10, "width": 10, "height": 10}
        items = [
            {"label": "plate A", "spec": cube, "x": 0, "material_id": "AL", "material_grade": "6061-T6", "density_kg_m3": 2700},
            {"label": "plate B", "spec": cube, "x": 20, "material_id": "AL", "material_grade": "6061-T6", "density_kg_m3": 2700},
            {"label": "steel", "spec": cube, "material_id": "STEEL", "density_kg_m3": 7850},
            {"label": "density revision", "spec": cube, "material_id": "AL", "material_grade": "6061-T6", "density_kg_m3": 2800},
            {"label": "geometry revision", "spec": {**cube, "height": 11}, "material_id": "AL", "material_grade": "6061-T6", "density_kg_m3": 2700},
            {"label": "grade revision", "spec": cube, "material_id": "AL", "material_grade": "7075-T6", "density_kg_m3": 2700},
        ]
        report = self._assembly_report(items)
        self.assertEqual(sorted(row["quantity"] for row in report["bom"]), [1, 1, 1, 1, 2])
        original_revision = report["items"][0]["geometry_revision"]
        same_spec_rows = [
            row for row in report["bom"]
            if row["material_id"] == "AL" and row["material_grade"] == "6061-T6"
            and row["geometry_revision"] == original_revision
        ]
        self.assertEqual(len(same_spec_rows), 2)
        grouped = next(row for row in same_spec_rows if row["density_kg_m3"] == 2700)
        self.assertEqual(grouped["quantity"], 2)
        self.assertEqual(grouped["item_indices"], [0, 1])
        self.assertEqual(report["items"][0]["bom_row_id"], report["items"][1]["bom_row_id"])
        self.assertNotEqual(report["items"][0]["geometry_revision"], report["items"][4]["geometry_revision"])
        self.assertNotEqual(report["items"][0]["bom_row_id"], report["items"][3]["bom_row_id"])

    def test_bom_unknown_material_density_blocks_authoritative_total(self):
        cube = {"kind": "box", "length": 10, "width": 10, "height": 10}
        report = self._assembly_report([
            {"label": "known", "spec": cube, "material_id": "STEEL", "density_kg_m3": 7850},
            {"label": "unknown", "spec": cube, "material_id": "UNRESOLVED-MATERIAL"},
        ])
        self.assertFalse(report["total"]["mass_complete"])
        self.assertEqual(report["total"]["unknown_density_item_indices"], [1])
        self.assertIsNone(report["total"]["mass_kg"])
        self.assertIsNone(report["system"]["center_of_mass_mm"])
        unknown_row = next(row for row in report["bom"] if row["material_id"] == "UNRESOLVED-MATERIAL")
        self.assertIsNone(unknown_row["unit_mass_kg"])
        self.assertIsNone(unknown_row["total_mass_kg"])
        self.assertAlmostEqual(report["total"]["known_mass_kg"], 0.00785, places=12)

    def test_bom_thousand_light_washers_preserve_unrounded_mass(self):
        washer = {"kind": "fastener", "part": "washer", "size": "M3"}
        counts = [64] * 15 + [40]
        items = [
            {"label": f"batch-{index}", "spec": washer,
             "material_id": "LIGHT", "density_kg_m3": 1000,
             "pattern": {"mode": "linear", "count": count}}
            for index, count in enumerate(counts)
        ]
        report = self._assembly_report(items)
        expected_volume = 32 * math.sin(2 * math.pi / 64) * (3.5**2 - 1.6**2) * 0.5
        try:
            import pint
            units = pint.UnitRegistry()
            expected_each = (
                units.Quantity(expected_volume, "millimeter ** 3")
                .to("meter ** 3") * units.Quantity(1000, "kilogram / meter ** 3")
            ).to("kilogram").magnitude
        except ImportError:
            expected_each = expected_volume * 1e-9 * 1000
        self.assertEqual(report["total"]["count"], 1000)
        self.assertEqual(len(report["bom"]), 1)
        row = report["bom"][0]
        self.assertEqual(row["quantity"], 1000)
        self.assertAlmostEqual(row["unit_mass_kg"], expected_each, delta=1e-12)
        self.assertAlmostEqual(row["total_mass_kg"], 1000 * expected_each, delta=1e-10)
        self.assertAlmostEqual(report["total"]["mass_kg"], 1000 * expected_each, delta=1e-10)
        self.assertNotEqual(report["total"]["mass_kg"], round(expected_each, 4) * 1000)
        too_many = self.client.post("/cad/assembly-report", json={
            "spec": {"kind": "assembly", "items": [
                {"spec": washer, "pattern": {"mode": "linear", "count": 64}}
                for _ in range(17)
            ]},
        })
        self.assertEqual(too_many.status_code, 422)
        self.assertIn("1024", too_many.text)

    def test_bom_material_inputs_survive_document_reopen_and_density_edit(self):
        assembly = {"kind": "assembly", "items": [
            {"label": "plate", "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
             "material_id": "MAT-AL-6061-T6", "material_grade": "6061-T6", "density_kg_m3": 2700},
        ]}
        created = self.client.post("/cad/documents", json={"name": "material BOM", "spec": assembly})
        self.assertEqual(created.status_code, 201, created.text)
        document = created.json()
        reopened = self.client.get(f"/cad/documents/{document['id']}")
        self.assertEqual(reopened.status_code, 200, reopened.text)
        item = reopened.json()["spec"]["items"][0]
        self.assertEqual(item["material_id"], "MAT-AL-6061-T6")
        self.assertEqual(item["material_grade"], "6061-T6")
        first = self._assembly_report(reopened.json()["spec"]["items"])
        updated_spec = reopened.json()["spec"]
        updated_spec["items"][0]["density_kg_m3"] = 2800
        updated = self.client.put(f"/cad/documents/{document['id']}", json={
            "expected_revision": 1, "spec": updated_spec,
        })
        self.assertEqual(updated.status_code, 200, updated.text)
        second = self._assembly_report(updated.json()["spec"]["items"])
        self.assertNotEqual(first["bom"][0]["row_id"], second["bom"][0]["row_id"])
        self.assertAlmostEqual(first["total"]["mass_kg"], 0.0027, places=12)
        self.assertAlmostEqual(second["total"]["mass_kg"], 0.0028, places=12)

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
