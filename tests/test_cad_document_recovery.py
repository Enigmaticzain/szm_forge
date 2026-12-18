"""Direct recovery checks for the CAD document store, without FastAPI."""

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


if __name__ == "__main__":
    unittest.main()
