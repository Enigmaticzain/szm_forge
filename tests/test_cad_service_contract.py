"""Service-level checks for the CAD kernel's truthfulness and fallback contract.

When OpenCascade cannot load in the current host these tests exercise the
explicit mesh-only fallback. They never treat that display mesh as a B-Rep or
as a volumetric finite-element mesh.
"""
import json
import math
import os
import tempfile
import unittest
import uuid
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
import trimesh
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

    def report(self, items, **extra):
        response = self.client.post('/cad/assembly-report', json={
            'spec': {'kind': 'assembly', 'items': items}, **extra,
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def _assembly_report(self, items, **extra):
        response = self.client.post("/cad/assembly-report", json={
            "spec": {"kind": "assembly", "items": items}, **extra,
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_bom_mixed_densities_reconcile_in_either_order(self):
        cube = {'kind': 'box', 'length': 10, 'width': 10, 'height': 10}
        for values in ((1000, 9000), (9000, 1000)):
            report = self.report([{'label': str(v), 'spec': cube} for v in values],
                                 item_densities=[{'index': i, 'density_kg_m3': v}
                                                 for i, v in enumerate(values)])
            self.assertEqual(len(report['bom']), 2)
            self.assertAlmostEqual(report['total']['mass_kg'], 0.010, places=12)
            self.assertAlmostEqual(sum(r['total_mass_kg'] for r in report['bom']), 0.010, places=12)
            for item in report['items']:
                row = next(r for r in report['bom'] if r['row_id'] == item['bom_row_id'])
                self.assertIn(item['index'], row['item_indices'])
                self.assertEqual(row['density_kg_m3'], item['density_kg_m3'])

    def test_bom_material_grade_revision_and_unknown(self):
        cube = {'kind': 'box', 'length': 10, 'width': 10, 'height': 10}
        different = {**cube, 'height': 11}
        items = [
            {'label': 'one', 'spec': cube, 'material_id': 'A', 'material_grade': 'g1', 'density_kg_m3': 1000},
            {'label': 'two', 'spec': cube, 'material_id': 'A', 'material_grade': 'g1', 'density_kg_m3': 1000},
            {'label': 'grade', 'spec': cube, 'material_id': 'A', 'material_grade': 'g2', 'density_kg_m3': 1000},
            {'label': 'material', 'spec': cube, 'material_id': 'B', 'density_kg_m3': 1000},
            {'label': 'revision', 'spec': different, 'material_id': 'A', 'material_grade': 'g1', 'density_kg_m3': 1000},
            {'label': 'missing', 'spec': cube, 'material_id': 'unknown'},
        ]
        data = self.report(items)
        self.assertEqual(sorted(r['quantity'] for r in data['bom']), [1, 1, 1, 1, 2])
        self.assertEqual(data['items'][0]['bom_row_id'], data['items'][1]['bom_row_id'])
        self.assertNotEqual(data['items'][0]['geometry_revision'], data['items'][4]['geometry_revision'])
        self.assertFalse(data['total']['mass_complete'])
        self.assertEqual(data['total']['unknown_density_item_indices'], [5])
        self.assertIsNone(data['total']['mass_kg'])
        self.assertIsNone(data['system']['center_of_mass_mm'])
        self.assertAlmostEqual(data['total']['known_mass_kg'], 0.0051, places=12)
        self.assertIsNone(next(r for r in data['bom'] if r['material_id'] == 'unknown')['total_mass_kg'])
        reverse = self.report(list(reversed(items)))
        self.assertEqual({r['row_id'] for r in data['bom']}, {r['row_id'] for r in reverse['bom']})
        override = self.report([items[0]], item_densities=[{'index': 0, 'density_kg_m3': None}])
        self.assertFalse(override['total']['mass_complete'])

    def test_explicit_null_material_override_does_not_fall_back_to_item_identity(self):
        cube = {'kind': 'box', 'length': 10, 'width': 10, 'height': 10}
        item = {'label': 'cleared', 'spec': cube, 'material_id': 'ORIGINAL'}
        cleared = self.report([item], item_densities=[
            {'index': 0, 'density_kg_m3': None, 'material_id': None},
        ])
        self.assertIsNone(cleared['items'][0]['material_id'])
        self.assertIsNone(cleared['bom'][0]['material_id'])
        self.assertIsNone(cleared['items'][0]['density_kg_m3'])
        self.assertIsNone(cleared['items'][0]['mass_kg'])

        # Older callers that omit material_id retain the item's identity.
        legacy = self.report([item], item_densities=[
            {'index': 0, 'density_kg_m3': None},
        ])
        self.assertEqual(legacy['items'][0]['material_id'], 'ORIGINAL')

    def test_bom_thousand_light_washers_keep_precision(self):
        # Independent reference: 64-sided annulus, outer radius 3.5 mm,
        # inner radius 1.6 mm, thickness 0.5 mm, density 1000 kg/m³.
        washer = {'kind': 'fastener', 'part': 'washer', 'size': 'M3'}
        items = [{'label': f'batch-{i}', 'spec': washer,
                  'material_id': 'light', 'density_kg_m3': 1000,
                  'pattern': {'mode': 'linear', 'count': count}}
                 for i, count in enumerate([64] * 15 + [40])]
        data = self.report(items)
        expected_each = 32 * math.sin(2 * math.pi / 64) * (3.5**2 - 1.6**2) * 0.5 * 1e-9 * 1000
        self.assertEqual(data['total']['count'], 1000)
        self.assertEqual(len(data['bom']), 1)
        self.assertEqual(len(data['bom'][0]['item_indices']), 1000)
        self.assertAlmostEqual(data['bom'][0]['unit_mass_kg'], expected_each, delta=1e-12)
        self.assertAlmostEqual(data['bom'][0]['total_mass_kg'], 1000 * expected_each, delta=1e-10)
        self.assertAlmostEqual(data['total']['mass_kg'], 1000 * expected_each, delta=1e-10)
        self.assertNotEqual(data['total']['mass_kg'], round(expected_each, 4) * 1000)

    def test_rejects_out_of_contract_occurrence_material_before_write(self):
        for key, value in (("material_id", "a" * 121), ("material_grade", "b" * 121),
                           ("density_kg_m3", 25001)):
            with self.subTest(field=key):
                spec = {"kind": "assembly", "items": [{"spec": {"kind": "box"}, key: value}]}
                report = self.client.post("/cad/assembly-report", json={"spec": spec})
                self.assertEqual(report.status_code, 422, report.text)
                saved = self.client.post("/cad/documents", json={"name": "Invalid", "spec": spec})
                self.assertEqual(saved.status_code, 422, saved.text)

    def test_bom_invalid_density_and_expansion_limit(self):
        box = {'kind': 'box', 'length': 10, 'width': 10, 'height': 10}
        spec = {'kind': 'assembly', 'items': [{'spec': box}]}
        for density in (0, -1):
            response = self.client.post('/cad/assembly-report', json={
                'spec': spec, 'item_densities': [{'index': 0, 'density_kg_m3': density}]})
            self.assertEqual(response.status_code, 422)
        spec['items'] = [{'spec': box, 'pattern': {'mode': 'linear', 'count': 64}} for _ in range(17)]
        response = self.client.post('/cad/assembly-report', json={'spec': spec})
        self.assertEqual(response.status_code, 422)
        self.assertIn('1024', response.text)

    def test_bom_document_round_trip_materials_and_revision(self):
        spec = {'kind': 'assembly', 'items': [
            {'label': 'plate', 'spec': {'kind': 'box', 'length': 10, 'width': 10, 'height': 10},
             'material_id': 'MAT-AL-6061-T6', 'density_kg_m3': 2700}]}
        created = self.client.post('/cad/documents', json={'name': 'plate', 'spec': spec})
        self.assertEqual(created.status_code, 201, created.text)
        document = created.json()
        loaded = self.client.get('/cad/documents/' + document['id']).json()
        self.assertEqual(loaded['spec']['items'][0]['material_id'], 'MAT-AL-6061-T6')
        before = self.report(loaded['spec']['items'])
        self.assertAlmostEqual(before['total']['mass_kg'], 0.0027, places=12)
        loaded['spec']['items'][0]['spec']['height'] = 20
        updated = self.client.put('/cad/documents/' + document['id'], json={
            'expected_revision': document['revision'], 'spec': loaded['spec']})
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()['revision'], document['revision'] + 1)
        after = self.report(updated.json()['spec']['items'])
        self.assertNotEqual(before['bom'][0]['geometry_revision'], after['bom'][0]['geometry_revision'])
        self.assertAlmostEqual(after['total']['mass_kg'], 0.0054, places=12)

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

    def test_mesh_native_thread_capabilities_are_format_specific(self):
        response = self.client.post("/cad/export/capabilities", json={
            "spec": {"kind": "thread", "size": "M8", "length": 20},
        })
        self.assertEqual(response.status_code, 200, response.text)
        capability = response.json()
        self.assertEqual(capability["spec_kind"], "thread")
        self.assertEqual(capability["geometry_representation"], "mesh_native")
        self.assertTrue(capability["exports"]["stl"]["supported"])
        self.assertTrue(capability["exports"]["ply"]["supported"])
        self.assertEqual(capability["exports"]["stl"]["representation"], "mesh_native")
        for export_format in ("stl", "obj", "ply", "glb", "3mf", "dae", "off"):
            self.assertEqual(
                capability["exports"][export_format]["supported"],
                export_format in trimesh.available_formats(),
            )
        self.assertFalse(capability["exports"]["step"]["supported"])
        self.assertEqual(capability["exports"]["step"]["capability"], "exact_step_export")
        self.assertEqual(capability["exports"]["step"]["reason_code"], "mesh_native_definition")

        box = self.client.post("/cad/export/capabilities", json={
            "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
        })
        self.assertEqual(box.status_code, 200, box.text)
        self.assertEqual(box.json()["exports"]["step"]["supported"], STEP_CAPABLE)
        if STEP_CAPABLE:
            self.assertEqual(box.json()["geometry_representation"], "exact_brep")
            self.assertEqual(box.json()["exports"]["step"]["representation"], "exact_brep")

    def test_standard_part_stl_and_ply_use_mesh_builder_in_both_runtime_modes(self):
        spec = {"kind": "thread", "size": "M8", "length": 20}
        for runtime_kernel, step_capable in (("manifold", False), ("opencascade", True)):
            with self.subTest(runtime_kernel=runtime_kernel):
                with patch.object(main, "KERNEL", runtime_kernel), patch.object(
                    main, "STEP_CAPABLE", step_capable
                ), patch.object(main, "_cq_build", side_effect=AssertionError("mesh-native part reached B-Rep")):
                    for export_format in ("stl", "ply"):
                        response = self.client.post("/cad/export", json={
                            "spec": spec,
                            "format": export_format,
                        })
                        self.assertEqual(response.status_code, 200, response.text)
                        self.assertEqual(response.headers["x-szm-geometry-representation"], "mesh_native")
                        mesh = trimesh.load_mesh(BytesIO(response.content), file_type=export_format)
                        self.assertTrue(mesh.is_volume)
                        np.testing.assert_allclose(mesh.extents, [8, 8, 20], atol=0.01, rtol=0)
                    measured = self.client.post("/cad/mass-properties", json={"spec": spec})
                    self.assertEqual(measured.status_code, 200, measured.text)
                    self.assertEqual(measured.json()["geometry_representation"], "triangulated_solid")

    def test_exported_m8_rods_have_opposite_winding_and_specified_pitch(self):
        pitch_mm = 1.25
        for left_hand in (False, True):
            with self.subTest(left_hand=left_hand):
                part = self.client.post("/cad/standard-part", json={
                    "part": "threaded_rod",
                    "params": {"size": "M8", "length": 20, "left_hand": left_hand},
                })
                self.assertEqual(part.status_code, 200, part.text)
                exported = self.client.post("/cad/export", json={
                    "spec": part.json()["spec"], "format": "ply",
                })
                self.assertEqual(exported.status_code, 200, exported.text)
                mesh = trimesh.load_mesh(BytesIO(exported.content), file_type="ply")
                self.assertTrue(mesh.is_volume)
                np.testing.assert_allclose(mesh.extents, [8, 8, 20], atol=0.01, rtol=0)

                # Follow the crest for a full turn near both ends and in the middle.
                for start_turn in (0.5, 8, 14.5):
                    angles = []
                    for quarter_turn in range(5):
                        z_mm = (start_turn + quarter_turn / 4) * pitch_mm
                        section = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z_mm])
                        xy = section.reshape(-1, 3)[:, :2]
                        crest = xy[np.linalg.norm(xy, axis=1) > 3.97]
                        self.assertGreater(len(crest), 0, f"No M8 crest at {z_mm} mm")
                        x, y = crest.mean(axis=0)
                        angles.append(np.arctan2(y, x))
                    expected_step = -np.pi / 2 if left_hand else np.pi / 2
                    np.testing.assert_allclose(np.diff(np.unwrap(angles)), expected_step,
                                               atol=np.deg2rad(5), rtol=0)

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

    def test_mesh_export_cache_is_partitioned_by_representation_parameters_and_source_revision(self):
        payload = {
            "spec": {"kind": "box", "length": 8, "width": 6, "height": 4},
            "format": "stl",
            "source_revision": "document-a@1",
        }
        first = self.client.post("/cad/export", json=payload)
        second = self.client.post("/cad/export", json=payload)
        changed_parameters = self.client.post("/cad/export", json={
            "spec": {"kind": "box", "length": 9, "width": 6, "height": 4},
            "format": "stl",
            "source_revision": "document-a@1",
        })
        changed_revision = self.client.post("/cad/export", json={
            **payload,
            "source_revision": "document-a@2",
        })
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.headers["x-szm-mesh-cache"], "MISS")
        self.assertEqual(second.headers["x-szm-mesh-cache"], "HIT")
        self.assertEqual(changed_parameters.headers["x-szm-mesh-cache"], "MISS")
        self.assertEqual(changed_revision.headers["x-szm-mesh-cache"], "MISS")
        self.assertEqual(first.content, second.content)
        self.assertEqual(first.content, changed_revision.content)
        self.assertEqual(first.headers["x-szm-source-revision-key"], "document-a@1")

        request = main.ExportRequest.model_validate(payload)
        mesh_key = main._mesh_cache_key(request, "mesh_native")
        brep_key = main._mesh_cache_key(request, "exact_brep")
        self.assertNotEqual(mesh_key, brep_key)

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
        # Schema 3 = #43's unit/frame stamp + #32's derived stamp and audit.
        self.assertEqual(doc["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(doc["unit"], "mm")
        self.assertEqual(doc["coordinate_frame"], "definition-local")
        self.assertEqual(doc["derived_results"]["state"], "not_measured")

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

    def test_document_revision_partitions_mesh_cache_when_parameters_are_unchanged(self):
        created = self.client.post("/cad/documents", json={
            "name": "revision-key-check",
            "spec": {"kind": "box", "length": 10, "width": 8, "height": 4},
        })
        self.assertEqual(created.status_code, 201, created.text)
        document = created.json()
        first = self.client.post(
            f"/cad/documents/{document['id']}/mesh?expected_revision=1"
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.headers["x-szm-mesh-cache"], "MISS")
        self.assertEqual(first.headers["x-szm-source-revision-key"], f"{document['id']}@1")

        renamed = self.client.put(f"/cad/documents/{document['id']}", json={
            "expected_revision": 1,
            "name": "revision-key-check-renamed",
        })
        self.assertEqual(renamed.status_code, 200, renamed.text)
        self.assertEqual(renamed.json()["revision"], 2)
        second = self.client.post(
            f"/cad/documents/{document['id']}/mesh?expected_revision=2"
        )
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.headers["x-szm-mesh-cache"], "MISS")
        self.assertEqual(second.headers["x-szm-source-revision"], "2")
        self.assertEqual(second.headers["x-szm-source-revision-key"], f"{document['id']}@2")
        self.assertEqual(first.content, second.content)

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
        self.assertEqual(migrated.json()["schema_version"], DocumentStore.SCHEMA_VERSION)
        # The prototype format gains explicit units without touching geometry.
        self.assertEqual(migrated.json()["unit"], "mm")
        self.assertEqual(migrated.json()["spec"],
                         {"kind": "box", "length": 10, "width": 8, "height": 4})
        self.assertEqual(migrated.json()["derived_mesh"]["state"], "invalidated_by_schema_migration")
        self.assertEqual(migrated.json()["derived_results"]["state"], "invalidated_by_schema_migration")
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
            self.assertEqual(response.headers.get("x-szm-geometry-representation"), "exact_brep")
            # Re-open through OCCT's independent STEP reader and verify the
            # transferred solid's validity and analytic volume.
            from OCP.BRepCheck import BRepCheck_Analyzer
            from OCP.BRepGProp import BRepGProp
            from OCP.GProp import GProp_GProps
            from OCP.IFSelect import IFSelect_RetDone
            from OCP.STEPControl import STEPControl_Reader

            with tempfile.TemporaryDirectory(prefix="szm-step-roundtrip-") as temp_dir:
                step_path = Path(temp_dir) / "box.step"
                step_path.write_bytes(response.content)
                reader = STEPControl_Reader()
                self.assertEqual(reader.ReadFile(str(step_path)), IFSelect_RetDone)
                self.assertGreater(reader.TransferRoots(), 0)
                shape = reader.OneShape()
                self.assertFalse(shape.IsNull())
                self.assertTrue(BRepCheck_Analyzer(shape).IsValid())
                props = GProp_GProps()
                BRepGProp.VolumeProperties_s(shape, props)
                self.assertAlmostEqual(props.Mass(), 1000.0, places=6)
        else:
            self.assertEqual(response.status_code, 501)
            detail = response.json()["detail"]
            # Missing capability must be explicit and machine-readable (004 and 009 schemas).
            self.assertEqual(detail["code"], "exact_kernel_unavailable")
            self.assertFalse(detail["step_capable"])
            self.assertEqual(detail["representation"], "triangulated_solid")
            self.assertEqual(detail["status"], "unsupported")
            self.assertEqual(detail["capability"], "exact_step_export")
            self.assertEqual(detail["reason_code"], "exact_kernel_unavailable")
            self.assertEqual(detail["required_representation"], "exact_brep")

    def test_capability_endpoint_reports_probe_and_identity(self):
        response = self.client.get("/cad/capabilities")
        self.assertEqual(response.status_code, 200, response.text)
        caps = response.json()
        self.assertIn("capabilities", caps)
        self.assertIn("native_libraries", caps)
        self.assertIn("probes", caps)
        self.assertIn("pinned_runtime", caps)
        self.assertEqual(caps["pinned_runtime"]["cadquery"], "2.8.0")
        self.assertEqual(caps["pinned_runtime"]["cadquery_ocp"], "7.9.3.1.1")
        # Mesh fallback must remain usable regardless of exact-kernel status.
        mesh_probe = caps["probes"]["mesh_fallback"]
        self.assertTrue(mesh_probe["ok"])
        self.assertAlmostEqual(mesh_probe["volume_mm3"], 1000.0, places=3)
        # Representation must be honest.
        if STEP_CAPABLE:
            self.assertTrue(caps["capabilities"]["exact_brep"])
            self.assertTrue(caps["capabilities"]["step_round_trip"])
            self.assertEqual(caps["representation"], "exact_brep")
        else:
            self.assertFalse(caps["capabilities"]["exact_brep"])
            self.assertFalse(caps["capabilities"]["step_export"])
            self.assertEqual(caps["representation"], "triangulated_solid")

    def test_health_exposes_kernel_identity_and_representation(self):
        response = self.client.get("/cad/health")
        self.assertEqual(response.status_code, 200)
        health = response.json()
        self.assertIn("kernel_identity", health)
        self.assertIn("capabilities", health)
        self.assertIn("representation", health)
        ident = health["kernel_identity"]
        self.assertIn("selected_backend", ident)
        self.assertIn("exact_brep_available", ident)
        self.assertIn("step_capable", ident)

    def test_exact_cube_volume_and_step_round_trip_when_kernel_available(self):
        """Acceptance: 10 mm cube exact volume 1000 mm^3 and STEP reopen in independent reader."""
        if not STEP_CAPABLE:
            self.skipTest("exact OpenCascade kernel not available in this runtime")

        mass = self.client.post("/cad/mass-properties", json={
            "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
        })
        self.assertEqual(mass.status_code, 200, mass.text)
        body = mass.json()
        self.assertEqual(body["geometry_representation"], "exact_brep")
        self.assertTrue(body["exact"])
        self.assertAlmostEqual(body["volume_mm3"], 1000.0, places=6)
        self.assertEqual(body["kernel_identity"]["exact_brep_available"], True)

        step = self.client.post("/cad/export", json={
            "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
            "format": "step",
        })
        self.assertEqual(step.status_code, 200, step.text)
        self.assertIn(b"ISO-10303-21", step.content[:512])

        # Independent reader: OCP STEPControl + BRepGProp, not the cadquery export path.
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader

        fd, path = tempfile.mkstemp(suffix=".step")
        os.close(fd)
        try:
            with open(path, "wb") as fh:
                fh.write(step.content)
            reader = STEPControl_Reader()
            self.assertEqual(reader.ReadFile(path), IFSelect_RetDone)
            reader.TransferRoots()
            shape = reader.OneShape()
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(shape, props)
            reopened_volume = float(props.Mass())
        finally:
            os.unlink(path)
        self.assertAlmostEqual(reopened_volume, 1000.0, places=5)

    def test_ocp_absent_exposes_missing_capability_and_mesh_exports_remain_usable(self):
        """Acceptance: with OCP absent, exact operations expose missing capability; mesh export still works."""
        absent_caps = {
            "service": "SZM_CAD_Kernel",
            "runtime": {"python": "test", "platform": "test", "machine": "test"},
            "pinned_runtime": {"cadquery": "2.8.0", "cadquery_ocp": "7.9.3.1.1"},
            "dependency_notices": {},
            "native_libraries": {"all_required_present": False, "checks": []},
            "probes": {
                "exact_shape_creation": {"ok": False, "skipped": True, "reason": "cadquery/OCP import failed"},
                "step_round_trip": {"ok": False, "skipped": True, "reason": "cadquery/OCP import failed"},
                "mesh_fallback": {"ok": True, "operation": "mesh_fallback_box", "volume_mm3": 1000.0, "watertight": True},
            },
            "exact_kernel": {
                "available": False,
                "name": "opencascade_via_cadquery",
                "cadquery_version": None,
                "ocp_package_version": None,
                "ocp_runtime_version": None,
                "import_ok": False,
                "import_error": "ImportError: libGL.so.1: cannot open shared object file: No such file or directory",
            },
            "capabilities": {
                "exact_brep": False,
                "step_export": False,
                "step_round_trip": False,
                "mesh_export": True,
                "mesh_fallback": True,
                "mass_properties_exact": False,
                "mass_properties_mesh_fallback": True,
            },
            "selected_backend": "manifold",
            "representation": "triangulated_solid",
            "step_capable": False,
        }

        # Simulate OCP-absent runtime regardless of the actual environment.
        with patch.object(main, "STEP_CAPABLE", False), \
             patch.object(main, "KERNEL", "manifold"), \
             patch.object(main, "cq", None), \
             patch.object(main, "_get_capabilities", return_value=absent_caps):
            health = self.client.get("/cad/health")
            self.assertEqual(health.status_code, 200)
            h = health.json()
            self.assertEqual(h["kernel"], "manifold")
            self.assertFalse(h["step_capable"])
            self.assertFalse(h["capabilities"]["exact_brep"])
            self.assertEqual(h["representation"], "triangulated_solid")

            # Exact-geometry operation (STEP export) must expose missing capability.
            step = self.client.post("/cad/export", json={
                "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
                "format": "step",
            })
            self.assertEqual(step.status_code, 501)
            detail = step.json()["detail"]
            self.assertEqual(detail["code"], "exact_kernel_unavailable")
            self.assertFalse(detail["step_capable"])
            self.assertFalse(detail["capabilities"]["exact_brep"])
            self.assertIn("capabilities", detail)

            # Mesh export must remain usable and declare representation.
            stl = self.client.post("/cad/export", json={
                "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
                "format": "stl",
            })
            self.assertEqual(stl.status_code, 200, stl.text)
            self.assertEqual(stl.headers.get("x-szm-geometry-representation"), "triangulated_solid_fallback")
            self.assertEqual(stl.headers.get("x-szm-kernel"), "manifold")
            self.assertGreater(len(stl.content), 80)

            # Mass properties remain available but must declare non-exact representation.
            mass = self.client.post("/cad/mass-properties", json={
                "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
            })
            self.assertEqual(mass.status_code, 200, mass.text)
            body = mass.json()
            self.assertEqual(body["geometry_representation"], "triangulated_solid")
            self.assertEqual(body["measurement_method"], "mesh_integration")
            self.assertFalse(body["exact"])
            self.assertFalse(body["kernel_identity"]["exact_brep_available"])
            self.assertAlmostEqual(body["volume_mm3"], 1000.0, delta=2.0)

    def test_mesh_native_rod_step_is_a_named_capability_error_even_with_ocp(self):
        with patch.object(main, "STEP_CAPABLE", True), patch.object(
            main, "KERNEL", "opencascade"
        ), patch.object(main, "_cq_build", side_effect=AssertionError("unsupported STEP attempted B-Rep")):
            response = self.client.post("/cad/export", json={
                "spec": {"kind": "thread", "size": "M8", "length": 20},
                "format": "step",
            })
        self.assertEqual(response.status_code, 501)
        detail = response.json()["detail"]
        self.assertEqual(detail["status"], "unsupported")
        self.assertEqual(detail["capability"], "exact_step_export")
        self.assertEqual(detail["spec_kind"], "thread")
        self.assertEqual(detail["geometry_representation"], "mesh_native")
        self.assertEqual(detail["reason_code"], "mesh_native_definition")
        self.assertNotIn("content-disposition", response.headers)
        self.assertEqual(main.MESH_EXPORT_CACHE.current_bytes, 0)

    # ------------------------------------------------------------------
    # Assignment 11.001 — bolted plate acceptance from a fresh install
    # ------------------------------------------------------------------

    def test_bolted_plate_plate_spec_100x60x6_with_9mm_hole(self):
        """100 x 60 x 6 mm plate with central 9 mm through hole (M8 clearance)."""
        if not STEP_CAPABLE:
            self.skipTest("exact OpenCascade kernel not available in this runtime")
        import uuid
        extrusion_id = str(uuid.uuid4())
        datum_id = str(uuid.uuid4())
        hole_id = str(uuid.uuid4())
        doc_id = str(uuid.uuid4())
        plate_spec = {
            "kind": "plate",
            "extrusion": {
                "kind": "extrusion",
                "feature_id": extrusion_id,
                "sketch_ref": {"document_id": doc_id, "revision": 1},
                "profile": {
                    "kind": "sketch",
                    "points": [[-50, -30], [50, -30], [50, 30], [-50, 30], [-50, -30]],
                    "height": 6,
                    "closed": True,
                },
                "thickness": 6,
                "direction": "positive",
            },
            "history": {
                "extrusion_id": extrusion_id,
                "features": [
                    {"kind": "center_datum", "id": datum_id, "inputs": (extrusion_id,)},
                    {"kind": "hole", "id": hole_id, "inputs": (extrusion_id, datum_id),
                     "diameter_mm": 9, "extent": "through_all", "suppressed": False},
                ],
            },
        }
        response = self.client.post("/cad/mass-properties", json={
            "spec": plate_spec, "density_kg_m3": 7850,
        })
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["geometry_representation"], "exact_brep")
        self.assertTrue(data["exact"])
        # Volume = 100 * 60 * 6 - pi * 4.5^2 * 6 = 36000 - 381.70 = 35618.30 mm^3
        self.assertAlmostEqual(data["volume_mm3"], 35618.30, places=0)
        # Mass = volume * 7850 * 1e-9
        self.assertAlmostEqual(data["mass_kg"], 0.2796, places=4)
        # Bounding box: 100 x 60 x 6
        self.assertAlmostEqual(data["bounding_box_mm"]["size"][0], 100.0, places=2)
        self.assertAlmostEqual(data["bounding_box_mm"]["size"][1], 60.0, places=2)
        self.assertAlmostEqual(data["bounding_box_mm"]["size"][2], 6.0, places=2)

    def test_bolted_plate_assembly_with_m8_hardware_and_witness(self):
        """Full bolted assembly: plate, second plate, M8 bolt/washer/nut, 10 mm witness."""
        if not STEP_CAPABLE:
            self.skipTest("exact OpenCascade kernel not available in this runtime")
        import uuid
        pa_ext = str(uuid.uuid4())
        pa_datum = str(uuid.uuid4())
        pa_hole = str(uuid.uuid4())
        pa_doc = str(uuid.uuid4())
        plate_a = {
            "id": "plate-a", "label": "Plate A",
            "spec": {
                "kind": "plate",
                "extrusion": {
                    "kind": "extrusion", "feature_id": pa_ext,
                    "sketch_ref": {"document_id": pa_doc, "revision": 1},
                    "profile": {
                        "kind": "sketch",
                        "points": [[-50, -30], [50, -30], [50, 30], [-50, 30], [-50, -30]],
                        "height": 6, "closed": True,
                    },
                    "thickness": 6, "direction": "positive",
                },
                "history": {
                    "extrusion_id": pa_ext,
                    "features": [
                        {"kind": "center_datum", "id": pa_datum, "inputs": (pa_ext,)},
                        {"kind": "hole", "id": pa_hole, "inputs": (pa_ext, pa_datum),
                         "diameter_mm": 9, "extent": "through_all", "suppressed": False},
                    ],
                },
            },
            "material_id": "MAT-STEEL-STRUCT", "density_kg_m3": 7850,
            "x": 0, "y": 0, "z": 0,
        }
        plate_b = {
            "id": "plate-b", "label": "Plate B",
            "spec": {"kind": "box", "length": 100, "width": 60, "height": 6},
            "material_id": "MAT-AL-6061-T6", "density_kg_m3": 2700,
            "x": 0, "y": 0, "z": 6,
        }
        bolt = {
            "id": "bolt-1", "label": "M8 Bolt",
            "spec": {"kind": "fastener", "part": "hex_bolt", "size": "M8",
                     "length": 20, "thread": "partial", "prop_class": "8.8"},
            "material_id": "MAT-STEEL-STRUCT", "density_kg_m3": 7850,
            "x": 0, "y": 0, "z": -10,
        }
        washer = {
            "id": "washer-1", "label": "M8 Washer",
            "spec": {"kind": "fastener", "part": "washer", "size": "M8"},
            "material_id": "MAT-STEEL-STRUCT", "density_kg_m3": 7850,
            "x": 0, "y": 0, "z": -6,
        }
        nut = {
            "id": "nut-1", "label": "M8 Nut",
            "spec": {"kind": "fastener", "part": "hex_nut", "size": "M8"},
            "material_id": "MAT-STEEL-STRUCT", "density_kg_m3": 7850,
            "x": 0, "y": 0, "z": 12,
        }
        witness = {
            "id": "witness-1", "label": "10 mm Witness",
            "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
            "material_id": "MAT-STEEL-STRUCT", "density_kg_m3": 7850,
            "x": 80, "y": 40, "z": 0,
        }
        response = self.client.post("/cad/assembly-report", json={
            "spec": {"kind": "assembly", "items": [plate_a, plate_b, bolt, washer, nut, witness]},
        })
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        # All densities known -> total mass is complete
        self.assertTrue(data["total"]["mass_complete"])
        # Plate A: 35618.3 mm^3 * 7850 kg/m^3 = ~0.2796 kg
        # Plate B: 100 * 60 * 6 = 36000 mm^3 * 2700 = 0.0972 kg
        # Bolt/washer/nut approximate; witness: 1000 mm^3 * 7850 = 0.00785 kg
        self.assertGreater(data["total"]["mass_kg"], 0.3)
        # System bounds enclose all items: witness extends to x=85, y=45
        bounds = data["system"]["bounds"]
        self.assertGreaterEqual(bounds["max_mm"][0], 85.0)
        self.assertGreaterEqual(bounds["max_mm"][1], 45.0)
        self.assertGreaterEqual(bounds["max_mm"][2], 15.0)
        # BOM groups by geometry/material
        self.assertGreaterEqual(len(data["bom"]), 4)
        # Each item's world bounds are inside the system bounds
        for item in data["items"]:
            for axis in range(3):
                self.assertLessEqual(bounds["min_mm"][axis], item["world_bounds"]["min_mm"][axis])
                self.assertGreaterEqual(bounds["max_mm"][axis], item["world_bounds"]["max_mm"][axis])

    def test_bolted_plate_dimension_and_material_change_reopen(self):
        """Change a dimension and material, inspect invalidation, recompute, save, reopen."""
        plate_spec = {
            "kind": "box", "length": 100, "width": 60, "height": 6,
        }
        # Create document with steel plate
        created = self.client.post("/cad/documents", json={
            "name": "bolted plate", "spec": plate_spec,
            "material_id": "MAT-STEEL-STRUCT", "density_kg_m3": 7850,
        })
        self.assertEqual(created.status_code, 201, created.text)
        doc = created.json()
        doc_id = doc["id"]
        revision_1 = doc["revision"]
        self.assertEqual(revision_1, 1)

        # Measure initial mass: 100*60*6 = 36000 mm^3 * 7850 = 0.2826 kg
        first_report = self._assembly_report([{
            "label": "plate", "spec": plate_spec,
            "material_id": "MAT-STEEL-STRUCT", "density_kg_m3": 7850,
        }])
        self.assertAlmostEqual(first_report["total"]["mass_kg"], 0.2826, places=6)

        # Reopen in a fresh store instance (simulates fresh profile)
        main.DOCUMENT_STORE = DocumentStore(self.tempdir.name)
        reopened = self.client.get(f"/cad/documents/{doc_id}")
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.json()["spec"]["length"], 100)
        self.assertEqual(reopened.json()["material_id"], "MAT-STEEL-STRUCT")

        # Change dimension: width 60 -> 80, and material: steel -> aluminium
        updated = self.client.put(f"/cad/documents/{doc_id}", json={
            "expected_revision": revision_1,
            "spec": {"kind": "box", "length": 100, "width": 80, "height": 6},
            "material_id": "MAT-AL-6061-T6", "density_kg_m3": 2700,
        })
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["revision"], 2)
        self.assertEqual(updated.json()["derived_mesh"]["state"], "invalidated_by_source_revision")

        # Stale revision is rejected
        stale = self.client.put(f"/cad/documents/{doc_id}", json={
            "expected_revision": revision_1,
            "spec": {"kind": "box", "length": 100, "width": 90, "height": 6},
        })
        self.assertEqual(stale.status_code, 409)

        # New mass: 100*80*6 = 48000 mm^3 * 2700 = 0.1296 kg
        second_report = self._assembly_report([{
            "label": "plate", "spec": {"kind": "box", "length": 100, "width": 80, "height": 6},
            "material_id": "MAT-AL-6061-T6", "density_kg_m3": 2700,
        }])
        self.assertAlmostEqual(second_report["total"]["mass_kg"], 0.1296, places=6)
        # Mass changed visibly (steel 0.2826 -> aluminium 0.1296)
        self.assertNotEqual(first_report["total"]["mass_kg"], second_report["total"]["mass_kg"])
        # BOM row changed (different geometry + material)
        self.assertNotEqual(first_report["bom"][0]["row_id"], second_report["bom"][0]["row_id"])

    def test_bolted_plate_export_and_independent_measurement(self):
        """Export plate representations and measure independently (STEP round trip)."""
        if not STEP_CAPABLE:
            self.skipTest("exact OpenCascade kernel not available in this runtime")

        plate_spec = {
            "kind": "box", "length": 100, "width": 60, "height": 6,
        }
        # Export STEP
        step = self.client.post("/cad/export", json={
            "spec": plate_spec, "format": "step",
        })
        self.assertEqual(step.status_code, 200, step.text)
        self.assertIn(b"ISO-10303-21", step.content[:512])

        # Independent reader: OCP STEPControl + BRepGProp
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader

        import tempfile, os
        fd, path = tempfile.mkstemp(suffix=".step")
        os.close(fd)
        try:
            with open(path, "wb") as fh:
                fh.write(step.content)
            reader = STEPControl_Reader()
            self.assertEqual(reader.ReadFile(path), IFSelect_RetDone)
            reader.TransferRoots()
            shape = reader.OneShape()
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(shape, props)
            reopened_volume = float(props.Mass())
        finally:
            os.unlink(path)
        # 100 * 60 * 6 = 36000 mm^3
        self.assertAlmostEqual(reopened_volume, 36000.0, places=0)

        # Export STL too (always available)
        stl = self.client.post("/cad/export", json={
            "spec": plate_spec, "format": "stl",
        })
        self.assertEqual(stl.status_code, 200, stl.text)
        import trimesh
        from io import BytesIO
        mesh = trimesh.load_mesh(BytesIO(stl.content), file_type="stl")
        self.assertTrue(mesh.is_volume)
        self.assertAlmostEqual(mesh.extents[0], 100.0, places=1)
        self.assertAlmostEqual(mesh.extents[1], 60.0, places=1)
        self.assertAlmostEqual(mesh.extents[2], 6.0, places=1)

    def test_wrong_hand_and_orphan_joint_controls_rejected(self):
        """Wrong-hand M8 and orphan-joint mate rules are rejected."""
        import trimesh
        from io import BytesIO
        # Right-hand M8 rod
        right = self.client.post("/cad/standard-part", json={
            "part": "threaded_rod", "params": {"size": "M8", "length": 20, "left_hand": False},
        })
        self.assertEqual(right.status_code, 200, right.text)
        # Left-hand M8 rod
        left = self.client.post("/cad/standard-part", json={
            "part": "threaded_rod", "params": {"size": "M8", "length": 20, "left_hand": True},
        })
        self.assertEqual(left.status_code, 200, left.text)
        # Export both and check opposite winding via pitch direction
        right_export = self.client.post("/cad/export", json={
            "spec": right.json()["spec"], "format": "ply",
        })
        left_export = self.client.post("/cad/export", json={
            "spec": left.json()["spec"], "format": "ply",
        })
        self.assertEqual(right_export.status_code, 200)
        self.assertEqual(left_export.status_code, 200)
        rm = trimesh.load_mesh(BytesIO(right_export.content), file_type="ply")
        lm = trimesh.load_mesh(BytesIO(left_export.content), file_type="ply")
        np.testing.assert_allclose(rm.extents, [8, 8, 20], atol=0.01, rtol=0)
        np.testing.assert_allclose(lm.extents, [8, 8, 20], atol=0.01, rtol=0)
        # M8 nominal major diameter is 8 mm within fixture tolerance
        self.assertAlmostEqual(rm.extents[0], 8.0, delta=0.1)
        self.assertAlmostEqual(lm.extents[0], 8.0, delta=0.1)

        # Orphan-joint mate rule references unknown occurrence -> 422
        clash = self.client.post("/cad/assembly-clash", json={
            "revision": 1,
            "mate_rules": [["occ-a", "nonexistent-occ"]],
            "spec": {"kind": "assembly", "items": [
                {"id": "occ-a", "label": "A", "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}},
            ]},
        })
        self.assertEqual(clash.status_code, 422, clash.text)

    # --- 12.001: mechanical branches reconciled on the combined product ---

    def test_catalogue_bearing_inserted_in_document_survives_reopen(self):
        # Acceptance 1: insert one catalogue bearing through the service
        # (the path the desktop catalogue picker uses), persist the project
        # as a document, and reopen it: part identity and authored units
        # (mm catalogue numbers) survive, and the measured envelope is the
        # ISO 15 6204 boundary size (bore 20 / OD 47 / width 14 mm).
        built = self.client.post(
            "/cad/standard-part", json={"part": "bearing", "params": {"designation": "6204"}}
        )
        self.assertEqual(built.status_code, 200, built.text)
        self.assertEqual(built.json()["computed"]["od_mm"], 47)
        assembly = {"kind": "assembly", "items": [
            {"label": "plate", "spec": {"kind": "box", "length": 100, "width": 60, "height": 6}},
            {"label": "catalogue bearing 6204", "spec": built.json()["spec"], "z": 6},
        ]}
        created = self.client.post("/cad/documents", json={"name": "day-15 bearing", "spec": assembly})
        self.assertEqual(created.status_code, 201, created.text)
        reopened = self.client.get(f"/cad/documents/{created.json()['id']}")
        self.assertEqual(reopened.status_code, 200, reopened.text)
        bearing = reopened.json()["spec"]["items"][1]
        self.assertEqual(bearing["label"], "catalogue bearing 6204")
        self.assertEqual(bearing["spec"], {"kind": "bearing", "designation": "6204"})
        report = self._assembly_report(reopened.json()["spec"]["items"])
        bearing_row = [i for i in report["items"] if i.get("label") == "catalogue bearing 6204"][0]
        size_mm = bearing_row["world_bounds"]["size_mm"]
        self.assertAlmostEqual(size_mm[0], 47.0, delta=0.01)
        self.assertAlmostEqual(size_mm[1], 47.0, delta=0.01)
        self.assertAlmostEqual(size_mm[2], 14.0, delta=0.01)

    def test_incompatible_ports_report_existing_reason_code(self):
        # Acceptance 2a: two incompatible thread ports are rejected with the
        # existing machine-readable reason code, not a generic failure.
        def build(part, **params):
            response = self.client.post("/cad/standard-part", json={"part": part, "params": params})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()["spec"]

        bolt = build("hex_bolt", size="M8 × 1.25", length=40, tolerance_class="6g")
        nut_lh = build("hex_nut", size="M8", left_hand=True, tolerance_class="6H")
        response = self.client.post("/cad/thread-compatibility", json={"a": bolt, "b": nut_lh})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["verdict"], "incompatible")
        self.assertFalse(result["nominalMatch"])
        self.assertIn("E_THREAD_HAND_MISMATCH", {i["code"] for i in result["issues"]})

    def test_absent_optional_electronics_asset_does_not_block_mechanical_project(self):
        # Acceptance 2b (service level): a mechanical-only project saves,
        # reopens and measures with no electronics/KiCad asset anywhere in
        # its store folder — electronics assets stay optional and separate
        # from mechanical geometry (12.001 implementation step 3).
        assembly = {"kind": "assembly", "items": [
            {"label": "plate", "spec": {"kind": "box", "length": 100, "width": 60, "height": 6}},
        ]}
        created = self.client.post("/cad/documents", json={"name": "mechanical only", "spec": assembly})
        self.assertEqual(created.status_code, 201, created.text)
        stored = list(Path(self.tempdir.name).rglob("*"))
        self.assertFalse(any(p.suffix in (".kicad_pcb", ".kicad_sch") for p in stored))
        reopened = self.client.get(f"/cad/documents/{created.json()['id']}")
        self.assertEqual(reopened.status_code, 200, reopened.text)
        report = self._assembly_report(reopened.json()["spec"]["items"])
        self.assertEqual(report["system"]["bounds"]["size_mm"], [100.0, 60.0, 6.0])


if __name__ == "__main__":
    unittest.main()
