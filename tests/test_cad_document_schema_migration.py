"""CAD document schema migration across the two drafted "schema 2" formats.

Assignment 005 (#43) and assignment 010 (#32) each introduced a document
"schema 2" with different fields. Schema 3 is their union. Every historical
shape must reopen without losing identity, units, revision, results or audit
records, and a unit the kernel does not interpret must be refused rather than
silently reinterpreted.
"""
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from cad_service.documents import DocumentError, DocumentStore, UnsupportedSchema

SPEC = {"kind": "box", "length": 10, "width": 8, "height": 4}
AUDIT = [{"at": "2026-12-01T00:00:00+00:00", "base_revision": 3, "applied_revision": 4, "strategy": "direct"}]


class DocumentSchemaMigrationTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-cad-migrate-")
        self.store = DocumentStore(self.tempdir.name)
        self.root = Path(self.tempdir.name)

    def tearDown(self):
        self.tempdir.cleanup()

    def _seed(self, document: dict) -> str:
        document_id = document.get("id") or str(uuid.uuid4())
        document["id"] = document_id
        self.root.mkdir(parents=True, exist_ok=True)
        # Locate the store's own path for this id so the test does not guess.
        path = self.store._path(document_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document), encoding="utf-8")
        return document_id

    def _reopen_from_disk(self, document_id: str) -> dict:
        return json.loads(self.store._path(document_id).read_text(encoding="utf-8"))

    def _common(self, document_id: str, revision: int):
        doc = self.store.get(document_id)
        self.assertEqual(doc["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(doc["id"], document_id)
        self.assertEqual(doc["revision"], revision)
        self.assertEqual(doc["spec"], SPEC)
        self.assertEqual(doc["unit"], "mm")
        for key in ("coordinate_frame", "derived_mesh", "derived_results", "write_audit"):
            self.assertIn(key, doc)
        # The migrated record is persisted, so a second process sees v3 too.
        self.assertEqual(self._reopen_from_disk(document_id)["schema_version"], DocumentStore.SCHEMA_VERSION)
        return doc

    def test_v1_document_gains_both_field_sets(self):
        document_id = self._seed({
            "schema_version": 1, "name": "v1 plate", "revision": 2, "spec": SPEC,
            "material_id": "steel", "density_kg_m3": 7850,
            "created_at": "2026-11-01T00:00:00+00:00", "updated_at": "2026-11-02T00:00:00+00:00",
            "derived_mesh": {"state": "current", "source_revision": 2},
        })
        doc = self._common(document_id, 2)
        self.assertEqual(doc["coordinate_frame"], "definition-local")
        self.assertEqual(doc["material_id"], "steel")
        self.assertEqual(doc["density_kg_m3"], 7850)
        self.assertEqual(doc["write_audit"], [])

    def test_v2_written_by_part_contract_build_keeps_units_and_gains_audit(self):
        document_id = self._seed({
            "schema_version": 2, "name": "#43 v2", "revision": 5, "spec": SPEC,
            "unit": "mm", "coordinate_frame": "assembly-datum-A",
            "derived_mesh": {"state": "current", "source_revision": 5},
        })
        doc = self._common(document_id, 5)
        self.assertEqual(doc["coordinate_frame"], "assembly-datum-A")
        self.assertIsInstance(doc["derived_results"], dict)

    def test_v2_written_by_persistence_build_keeps_results_and_audit_and_gains_units(self):
        results = {"state": "current", "source_revision": 4, "authority": "derived_measurement",
                   "volume_mm3": 320.0}
        document_id = self._seed({
            "schema_version": 2, "name": "#32 v2", "revision": 4, "spec": SPEC,
            "derived_mesh": {"state": "current", "source_revision": 4, "role": "surface_rendering_only"},
            "derived_results": results, "write_audit": AUDIT,
        })
        doc = self._common(document_id, 4)
        self.assertEqual(doc["derived_results"], results)
        self.assertEqual(doc["write_audit"], AUDIT)
        self.assertEqual(doc["coordinate_frame"], "definition-local")

    def test_unsupported_unit_is_refused_and_file_left_untouched(self):
        document_id = self._seed({
            "schema_version": 2, "name": "metres", "revision": 1, "spec": SPEC, "unit": "m",
        })
        before = self.store._path(document_id).read_bytes()
        with self.assertRaises(DocumentError):
            self.store.get(document_id)
        self.assertEqual(self.store._path(document_id).read_bytes(), before)

    def test_future_schema_is_refused_without_rewrite(self):
        document_id = self._seed({
            "schema_version": DocumentStore.SCHEMA_VERSION + 1, "name": "future", "revision": 1, "spec": SPEC,
        })
        before = self.store._path(document_id).read_bytes()
        with self.assertRaises(UnsupportedSchema):
            self.store.get(document_id)
        self.assertEqual(self.store._path(document_id).read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
