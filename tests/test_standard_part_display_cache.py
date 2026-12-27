"""Regression checks for representation-aware standard-part display meshes."""
import io
import tempfile
import unittest

import numpy as np
import trimesh
from fastapi.testclient import TestClient

from cad_service import main
from cad_service import standard_parts as sp
from cad_service.documents import DocumentStore


class StandardPartDisplayCacheTests(unittest.TestCase):
    def setUp(self):
        sp.clear_standard_part_mesh_cache()
        main.MESH_EXPORT_CACHE.clear()
        self.client = TestClient(main.app)

    def tearDown(self):
        sp.clear_standard_part_mesh_cache()
        main.MESH_EXPORT_CACHE.clear()

    @staticmethod
    def rod(display="helical", size="M8", left_hand=False):
        return sp.FastenerSpec(
            part="threaded_rod", size=size, length=10, display=display, left_hand=left_hand,
        )

    def test_display_modes_have_distinct_entries_and_one_family_revision(self):
        simple, simple_meta = sp.build_standard(self.rod("simplified"))
        detailed, detailed_meta = sp.build_standard(self.rod("helical"))
        simple_again, simple_again_meta = sp.build_standard(self.rod("simplified"))

        self.assertEqual(simple_meta["display_cache"]["status"], "MISS")
        self.assertEqual(detailed_meta["display_cache"]["status"], "MISS")
        self.assertEqual(simple_again_meta["display_cache"]["status"], "HIT")
        self.assertEqual(
            simple_meta["display_cache"]["family_revision"],
            detailed_meta["display_cache"]["family_revision"],
        )
        self.assertNotEqual(
            simple_meta["display_cache"]["cache_key"],
            detailed_meta["display_cache"]["cache_key"],
        )
        self.assertLess(len(simple.faces), len(detailed.faces))
        self.assertEqual(simple_again_meta["display_cache"]["representation"], "simplified_envelope")
        self.assertEqual(detailed_meta["display_cache"]["representation"], "helical_simplified")

        # Callers are allowed to transform their mesh; the cached original must
        # remain at the family definition's local origin for the next occurrence.
        original_bounds = simple_again.bounds.copy()
        simple_again.apply_translation([100, 0, 0])
        fresh, _ = sp.build_standard(self.rod("simplified"))
        np.testing.assert_allclose(fresh.bounds, original_bounds)

    def test_changed_definition_does_not_alias_and_lru_is_bounded(self):
        first, first_meta = sp.build_standard(self.rod("simplified", size="M8"))
        second, second_meta = sp.build_standard(self.rod("simplified", size="M8x1"))
        self.assertNotEqual(
            first_meta["display_cache"]["family_revision"],
            second_meta["display_cache"]["family_revision"],
        )
        self.assertEqual(len(first.faces), 256)
        self.assertEqual(len(second.faces), 256)

        cache = sp._StandardPartMeshCache(max_bytes=1_000_000, max_entry_bytes=1_000_000, max_entries=2)
        mesh = trimesh.creation.box()
        for key in ("a", "b", "c"):
            cache.put(key, mesh, {"key": key})
        telemetry = cache.telemetry()
        self.assertEqual(telemetry["entries"], 2)
        self.assertLessEqual(telemetry["bytes"], telemetry["max_bytes"])
        self.assertIsNone(cache.get("a"))
        self.assertIsNotNone(cache.get("b"))

        entry_bytes = cache._entry_bytes(mesh)
        byte_bounded = sp._StandardPartMeshCache(
            max_bytes=entry_bytes, max_entry_bytes=entry_bytes, max_entries=8,
        )
        byte_bounded.put("a", mesh, {"key": "a"})
        byte_bounded.put("b", mesh, {"key": "b"})
        self.assertEqual(byte_bounded.telemetry()["entries"], 1)
        self.assertLessEqual(byte_bounded.telemetry()["bytes"], entry_bytes)

    def test_document_mesh_label_supports_old_and_new_callers(self):
        with tempfile.TemporaryDirectory(prefix="szm-display-document-") as root:
            store = DocumentStore(root)
            document = store.create(
                "display rod", self.rod("simplified").model_dump(mode="json"),
            )
            labeled = store.mark_mesh_current(
                document["id"], document["revision"],
                representation="simplified_envelope",
            )
            self.assertEqual(labeled["derived_mesh"]["representation"], "simplified_envelope")
            self.assertEqual(labeled["revision"], document["revision"])
            self.assertFalse(labeled["derived_mesh"]["valid_for_fea"])

            # The pre-change caller has no representation argument. It must not
            # erase the label or alter the authored revision.
            legacy = store.mark_mesh_current(document["id"], document["revision"])
            self.assertEqual(legacy["derived_mesh"]["representation"], "simplified_envelope")
            self.assertEqual(legacy["revision"], document["revision"])
            self.assertEqual(
                DocumentStore(root).get(document["id"])["derived_mesh"]["representation"],
                "simplified_envelope",
            )
            replaced = store.mark_mesh_current(
                document["id"], document["revision"], representation="mesh_native",
            )
            self.assertEqual(replaced["derived_mesh"]["representation"], "mesh_native")

    def test_nested_display_labels_and_family_identity(self):
        simplified = self.rod("simplified")
        detailed = self.rod("helical")
        self.assertEqual(sp.display_representation_label(simplified), "simplified_envelope")
        self.assertEqual(sp.display_representation_label(detailed), "helical_simplified")
        self.assertIsNone(sp.display_representation_label({"kind": "box"}))

        def assembly(display):
            return main.AssemblySpec(items=[
                main.AssemblyItem(id="rod", spec=self.rod(display)),
            ])

        self.assertEqual(
            sp.display_representation_label(assembly("simplified")), "simplified_envelope",
        )
        self.assertEqual(
            sp.family_definition_revision(assembly("simplified")),
            sp.family_definition_revision(assembly("helical")),
        )
        mixed = main.AssemblySpec(items=[
            main.AssemblyItem(id="simple", spec=simplified),
            main.AssemblyItem(id="detailed", spec=detailed),
        ])
        self.assertEqual(sp.display_representation_label(mixed), "mixed")

    def test_non_threaded_fasteners_ignore_display_representation(self):
        specs = (
            sp.FastenerSpec(part="washer", size="M8"),
            sp.FastenerSpec(part="hex_bolt", size="M8", length=40, thread="none"),
            sp.FastenerSpec(part="shcs", size="M8", length=40, thread="none"),
        )
        for spec in specs:
            with self.subTest(part=spec.part):
                self.assertIsNone(sp.display_representation_label(spec))
                first, first_meta = sp.build_standard(spec)
                simplified = spec.model_copy(update={"display": "simplified"})
                second, second_meta = sp.build_standard(simplified)
                self.assertEqual(
                    first_meta["display_cache"]["family_revision"],
                    second_meta["display_cache"]["family_revision"],
                )
                self.assertEqual(
                    first_meta["display_cache"]["cache_key"],
                    second_meta["display_cache"]["cache_key"],
                )
                self.assertEqual(second_meta["display_cache"]["status"], "HIT")
                self.assertEqual(first_meta["display_cache"]["representation"], "mesh_native")
                self.assertEqual(second_meta["display_cache"]["representation"], "mesh_native")
                self.assertNotIn("display_tolerance_mm", second_meta["display_cache"])
                np.testing.assert_array_equal(first.faces, second.faces)
                np.testing.assert_allclose(first.vertices, second.vertices)

    def test_m8_left_right_detailed_export_and_actual_step_capability(self):
        for left_hand, hand in ((False, "right"), (True, "left")):
            with self.subTest(hand=hand):
                spec = self.rod("helical", left_hand=left_hand)
                response = self.client.post("/cad/export", json={
                    "spec": spec.model_dump(mode="json"), "format": "stl",
                    "source_revision": "family-M8-display-test",
                })
                self.assertEqual(response.status_code, 200, response.text)
                mesh = trimesh.load(io.BytesIO(response.content), file_type="stl")
                self.assertTrue(mesh.is_volume)
                np.testing.assert_allclose(mesh.extents, [8, 8, 10], atol=5e-4)
                section = sp.thread_axial_section(
                    "M8", 10, left_hand=left_hand, display="helical", mesh=mesh,
                )
                check = section["mesh_check"]
                self.assertIsNotNone(check["pitch_mm"])
                self.assertAlmostEqual(check["major_diameter_mm"], 8.0, delta=sp.THREAD_DISPLAY_TOLERANCE_MM)
                self.assertAlmostEqual(check["pitch_mm"], 1.25, delta=sp.THREAD_DISPLAY_PITCH_TOLERANCE_MM)
                self.assertEqual(section["nominal"]["hand"], hand)
                self.assertEqual(
                    section["display_tolerance"]["scope"],
                    "triangulated display fixture only; not a manufactured tolerance class",
                )

                capabilities = self.client.post("/cad/export/capabilities", json={
                    "spec": spec.model_dump(mode="json"), "source_revision": "family-M8-display-test",
                })
                self.assertEqual(capabilities.status_code, 200)
                self.assertFalse(capabilities.json()["exports"]["step"]["supported"])
                step = self.client.post("/cad/export", json={
                    "spec": spec.model_dump(mode="json"), "format": "step",
                })
                self.assertEqual(step.status_code, 501)
                self.assertEqual(step.json()["detail"]["reason_code"], "mesh_native_definition")


if __name__ == "__main__":
    unittest.main()
