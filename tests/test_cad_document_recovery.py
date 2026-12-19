"""Direct recovery checks for the CAD document store, without FastAPI."""

import hashlib
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from cad_service.documents import (
    DocumentError,
    DocumentStorageError,
    DocumentStore,
    RevisionConflict,
    UnsupportedSchema,
)


PLATE_10MM = {"kind": "box", "length": 120, "width": 60, "height": 10}
PLATE_12MM = {"kind": "box", "length": 120, "width": 60, "height": 12}


class CadDocumentRecoveryTests(unittest.TestCase):
    def test_legacy_schema_migrates_and_invalidates_derived_mesh(self):
        with tempfile.TemporaryDirectory(prefix="szm-cad-schema-migration-") as root:
            document_id = str(uuid.uuid4())
            path = Path(root) / f"{document_id}.json"
            legacy = {"id": document_id, "name": "historical plate", "spec": PLATE_10MM}
            path.write_text(json.dumps(legacy), encoding="utf-8")

            migrated = DocumentStore(root).get(document_id)

            self.assertEqual(migrated["schema_version"], DocumentStore.SCHEMA_VERSION)
            self.assertEqual(migrated["revision"], 1)
            self.assertEqual(migrated["spec"], PLATE_10MM)
            self.assertEqual(migrated["derived_mesh"]["state"], "invalidated_by_schema_migration")
            self.assertIsNone(migrated["derived_mesh"]["source_revision"])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), migrated)

    def test_corrupt_and_future_schema_documents_are_rejected_without_rewrite(self):
        with tempfile.TemporaryDirectory(prefix="szm-cad-invalid-document-") as root:
            document_id = str(uuid.uuid4())
            path = Path(root) / f"{document_id}.json"
            corrupt_bytes = b"{not json"
            path.write_bytes(corrupt_bytes)
            with self.assertRaises(DocumentError):
                DocumentStore(root).get(document_id)
            self.assertEqual(path.read_bytes(), corrupt_bytes)

            future = {"schema_version": DocumentStore.SCHEMA_VERSION + 1, "id": document_id}
            future_bytes = json.dumps(future).encode()
            path.write_bytes(future_bytes)
            with self.assertRaises(UnsupportedSchema):
                DocumentStore(root).get(document_id)
            self.assertEqual(path.read_bytes(), future_bytes)

    def test_interrupted_atomic_write_preserves_previous_bytes_and_revision(self):
        with tempfile.TemporaryDirectory(prefix="szm-cad-interruption-") as root:
            store = DocumentStore(root)
            created = store.create("bolted plate", PLATE_10MM, "m1", 7870)
            document_id = created["id"]
            path = store._path(document_id)
            last_complete_bytes = path.read_bytes()

            with patch("cad_service.documents.os.replace", side_effect=OSError(28, "No space left on device")):
                with self.assertRaises(DocumentStorageError):
                    store.update(document_id, expected_revision=1, spec=PLATE_12MM)

            self.assertEqual(path.read_bytes(), last_complete_bytes)
            self.assertEqual(list(Path(root).glob(".cad-doc-*.tmp")), [])
            recovered = DocumentStore(root).get(document_id)
            self.assertEqual(recovered["revision"], 1)
            self.assertEqual(recovered["spec"], PLATE_10MM)

    def test_derived_mesh_stays_stale_after_edit_semantic_undo_and_reopen(self):
        with tempfile.TemporaryDirectory(prefix="szm-cad-derived-undo-") as root:
            store = DocumentStore(root)
            created = store.create("bolted plate", PLATE_10MM, "m1", 7870)
            document_id = created["id"]
            current = store.mark_mesh_current(document_id, expected_revision=1)
            self.assertEqual(current["derived_mesh"]["source_revision"], 1)

            edited = store.update(document_id, expected_revision=1, spec=PLATE_12MM)
            self.assertEqual(edited["revision"], 2)
            self.assertEqual(edited["derived_mesh"]["state"], "invalidated_by_source_revision")
            with self.assertRaisesRegex(RevisionConflict, "current revision is 2"):
                store.mark_mesh_current(document_id, expected_revision=1)

            # Semantic undo is a new authored revision, not a rewind to revision 1.
            undone = store.update(document_id, expected_revision=2, spec=PLATE_10MM)
            self.assertEqual(undone["revision"], 3)
            self.assertEqual(undone["spec"], PLATE_10MM)
            self.assertEqual(undone["derived_mesh"]["state"], "invalidated_by_source_revision")
            with self.assertRaisesRegex(RevisionConflict, "current revision is 3"):
                store.mark_mesh_current(document_id, expected_revision=1)

            reopened = DocumentStore(root).get(document_id)
            self.assertEqual(reopened["revision"], 3)
            self.assertEqual(reopened["spec"], PLATE_10MM)
            self.assertEqual(reopened["derived_mesh"]["state"], "invalidated_by_source_revision")
            self.assertIsNone(reopened["derived_mesh"]["source_revision"])

            fresh = DocumentStore(root).mark_mesh_current(document_id, expected_revision=3)
            self.assertEqual(fresh["derived_mesh"]["state"], "current")
            self.assertEqual(fresh["derived_mesh"]["source_revision"], 3)


class InterruptedWriteTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-cad-recovery-")
        self.root = Path(self.tempdir.name)
        self.store = DocumentStore(self.root)
        self.original = self.store.create(
            "recovery plate",
            {"kind": "box", "length": 100.0, "width": 60.0, "height": 6.0},
            material_id="MAT-STEEL-STRUCT",
            density_kg_m3=7850.0,
        )
        self.path = self.root / f"{self.original['id']}.json"

    def tearDown(self):
        self.tempdir.cleanup()

    def digest(self):
        return hashlib.sha256(self.path.read_bytes()).hexdigest()

    def test_write_interruption_before_replace_preserves_previous_bytes_and_reopens(self):
        prior_hash = self.digest()
        with patch("cad_service.documents.os.replace", side_effect=OSError("simulated interrupted rename")):
            with self.assertRaisesRegex(DocumentStorageError, "interrupted"):
                self.store.update(
                    self.original["id"], 1,
                    spec={"kind": "box", "length": 120.0, "width": 60.0, "height": 6.0},
                )

        self.assertEqual(self.digest(), prior_hash)
        self.assertEqual(list(self.root.glob(".cad-doc-*.tmp")), [])
        reopened = DocumentStore(self.root).get(self.original["id"])
        self.assertEqual(reopened["revision"], 1)
        self.assertEqual(reopened["spec"]["length"], 100.0)
        self.assertEqual(reopened["spec"]["height"], 6.0)
        self.assertEqual(reopened["material_id"], "MAT-STEEL-STRUCT")

    def test_quota_and_non_finite_encoding_failures_keep_last_complete_document(self):
        prior_hash = self.digest()
        with patch("cad_service.documents.os.fsync", side_effect=OSError(28, "No space left on device")):
            with self.assertRaisesRegex(DocumentStorageError, "No space"):
                self.store.update(
                    self.original["id"], 1,
                    spec={"kind": "box", "length": 120.0, "width": 60.0, "height": 6.0},
                )
        self.assertEqual(self.digest(), prior_hash)
        self.assertEqual(list(self.root.glob(".cad-doc-*.tmp")), [])

        with self.assertRaises(DocumentStorageError):
            self.store.update(
                self.original["id"], 1,
                spec={"kind": "box", "length": float("nan"), "width": 60.0, "height": 6.0},
            )
        self.assertEqual(self.digest(), prior_hash)
        self.assertEqual(DocumentStore(self.root).get(self.original["id"])["revision"], 1)

    def test_delayed_stale_mesh_job_cannot_stamp_an_edited_revision_current(self):
        current = self.store.update(
            self.original["id"], 1,
            spec={"kind": "box", "length": 120.0, "width": 60.0, "height": 6.0},
        )
        committed_hash = self.digest()
        self.assertEqual(current["revision"], 2)
        with self.assertRaises(RevisionConflict):
            self.store.mark_mesh_current(self.original["id"], expected_revision=1)

        reopened = DocumentStore(self.root).get(self.original["id"])
        self.assertEqual(self.digest(), committed_hash)
        self.assertEqual(reopened["revision"], 2)
        self.assertEqual(reopened["spec"]["length"], 120.0)
        self.assertIsNone(reopened["derived_mesh"]["source_revision"])
        self.assertEqual(reopened["derived_mesh"]["state"], "invalidated_by_source_revision")


if __name__ == "__main__":
    unittest.main()
