"""Atomic CAD document recovery and stale derived-job regressions."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cad_service.documents import DocumentStore, RevisionConflict


class CadDocumentRecoveryTests(unittest.TestCase):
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
            with self.assertRaisesRegex(OSError, "interrupted"):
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
            with self.assertRaisesRegex(OSError, "No space"):
                self.store.update(
                    self.original["id"], 1,
                    spec={"kind": "box", "length": 120.0, "width": 60.0, "height": 6.0},
                )
        self.assertEqual(self.digest(), prior_hash)
        self.assertEqual(list(self.root.glob(".cad-doc-*.tmp")), [])

        with self.assertRaises(ValueError):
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
