"""Service-level checks for the CAD kernel's truthfulness and fallback contract.

When OpenCascade cannot load in the current host these tests exercise the
explicit mesh-only fallback. They never treat that display mesh as a B-Rep or
as a volumetric finite-element mesh.
"""
import json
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

    def test_health_reports_exact_backend_capability(self):
        response = self.client.get("/cad/health")
        self.assertEqual(response.status_code, 200)
        health = response.json()
        self.assertEqual(health["kernel"], KERNEL)
        self.assertEqual(health["step_capable"], STEP_CAPABLE)
        self.assertEqual(STEP_CAPABLE, KERNEL == "opencascade")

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
                self.assertEqual(exported.status_code, 200)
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
        # Schema v2 stamps the unit/frame the spec numbers are authored in.
        self.assertEqual(doc["schema_version"], 2)
        self.assertEqual(doc["unit"], "mm")
        self.assertEqual(doc["coordinate_frame"], "definition-local")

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
        self.assertEqual(migrated.json()["schema_version"], 2)
        # The prototype format gains explicit units without touching geometry.
        self.assertEqual(migrated.json()["unit"], "mm")
        self.assertEqual(migrated.json()["spec"],
                         {"kind": "box", "length": 10, "width": 8, "height": 4})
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
            self.assertEqual(response.headers.get("x-szm-geometry-representation"), "exact_brep")
        else:
            self.assertEqual(response.status_code, 501)
            detail = response.json()["detail"]
            # Missing-capability must be explicit and machine-readable.
            self.assertEqual(detail["code"], "exact_kernel_unavailable")
            self.assertFalse(detail["step_capable"])
            self.assertEqual(detail["representation"], "triangulated_solid")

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


if __name__ == "__main__":
    unittest.main()
