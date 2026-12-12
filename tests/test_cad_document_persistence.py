"""Assignment 010 acceptance tests: revision-aware CAD document persistence.

Covers the two-session edit conflict, explicit reapply, derived mesh and
measurement invalidation, interrupted-write recovery and schema migration.
The OpenCascade kernel is optional on this host; every assertion here holds for
the exact B-Rep route and for the documented mesh fallback.
"""
import hashlib
import json
import multiprocessing
import os
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import (
    DocumentError,
    DocumentNotFound,
    DocumentStorageError,
    DocumentStore,
    RevisionConflict,
)
from cad_service.main import app

STEEL = "MAT-STEEL-STRUCT"
STEEL_DENSITY = 7850.0
# Bolted-plate style fixture: 60 x 40 mm face, 6 mm thick, steel.
PLATE_6MM = {"kind": "box", "length": 60, "width": 40, "height": 6}
PLATE_8MM = {"kind": "box", "length": 60, "width": 40, "height": 8}
PLATE_10MM = {"kind": "box", "length": 60, "width": 40, "height": 10}
PLATE_VOLUME_6MM = 60 * 40 * 6.0
PLATE_VOLUME_8MM = 60 * 40 * 8.0


def _process_writer(root, document_id, expected_revision, height, queue):
    """Child-process writer used by the cross-process concurrency test."""
    from cad_service.documents import DocumentError, DocumentStore, RevisionConflict

    try:
        DocumentStore(root).update(
            document_id,
            expected_revision,
            spec={"kind": "box", "length": 60, "width": 40, "height": height},
        )
        queue.put("saved")
    except RevisionConflict:
        queue.put("conflict")
    except DocumentError as exc:  # pragma: no cover - surfaces unexpected IO errors
        queue.put(f"error:{exc}")


class DocumentTestCase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-cad-persist-")
        self.root = Path(self.tempdir.name)
        self.store = DocumentStore(self.root)
        self.store_patch = patch.object(main, "DOCUMENT_STORE", self.store)
        self.store_patch.start()
        self.client = TestClient(app)
        main.MESH_EXPORT_CACHE.clear()

    def tearDown(self):
        self.store_patch.stop()
        self.tempdir.cleanup()

    # -- helpers -----------------------------------------------------------
    def create_plate(self, spec=None, name="bolted-plate", **extra):
        payload = {
            "name": name,
            "spec": spec or PLATE_6MM,
            "material_id": STEEL,
            "density_kg_m3": STEEL_DENSITY,
            **extra,
        }
        response = self.client.post("/cad/documents", json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def restart_service(self):
        """Model a process restart: a brand-new store over the same directory."""
        main.DOCUMENT_STORE = DocumentStore(self.root)
        return main.DOCUMENT_STORE

    def stored_file(self, document_id):
        return self.root / f"{document_id}.json"

    def file_digest(self, document_id):
        return hashlib.sha256(self.stored_file(document_id).read_bytes()).hexdigest()


class TwoSessionConflictTests(DocumentTestCase):
    def test_stale_second_editor_conflicts_while_first_edit_survives_restart(self):
        plate = self.create_plate()
        document_id = plate["id"]
        self.assertEqual(plate["revision"], 1)

        # Session A opened revision 1 and changes the plate from 6 mm to 8 mm.
        session_a_view = self.client.get(f"/cad/documents/{document_id}").json()
        self.assertEqual(session_a_view["spec"]["height"], 6)
        saved = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1, "spec": PLATE_8MM},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["revision"], 2)
        self.assertEqual(saved.json()["spec"]["height"], 8)
        self.assertEqual(saved.headers["x-szm-document-revision"], "2")
        self.assertEqual(saved.headers["x-szm-conflict-override"], "false")

        # Both derived caches are stale after a successful edit.
        self.assertEqual(saved.json()["derived_mesh"]["state"], "invalidated_by_source_revision")
        self.assertEqual(saved.json()["derived_results"]["state"], "invalidated_by_source_revision")

        # Session B still believes it holds revision 1 and tries to save 10 mm.
        stale = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1, "spec": PLATE_10MM},
        )
        self.assertEqual(stale.status_code, 409, stale.text)
        conflict = stale.json()["detail"]
        self.assertEqual(conflict["error"], "revision_conflict")
        self.assertEqual(conflict["document_id"], document_id)
        self.assertEqual(conflict["expected_revision"], 1)
        self.assertEqual(conflict["current_revision"], 2)
        self.assertIn("reapply", conflict["next_actions"])
        self.assertIn("reload", conflict["next_actions"])

        # The conflict did not write session B's stale definition.
        self.assertEqual(self.client.get(f"/cad/documents/{document_id}").json()["spec"], PLATE_8MM)

        # After a restart the first editor's 6 -> 8 mm change is still there.
        self.restart_service()
        reopened = self.client.get(f"/cad/documents/{document_id}")
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.json()["revision"], 2)
        self.assertEqual(reopened.json()["spec"]["height"], 8)
        self.assertEqual(reopened.json()["material_id"], STEEL)
        self.assertEqual(reopened.json()["density_kg_m3"], STEEL_DENSITY)

    def test_conflicted_editor_reloads_the_current_definition(self):
        document_id = self.create_plate()["id"]
        self.client.put(f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM})
        conflict = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1, "spec": PLATE_10MM},
        )
        self.assertEqual(conflict.status_code, 409)

        # RELOAD path: reopen the stored revision and measure it.
        reloaded = self.client.get(f"/cad/documents/{document_id}").json()
        self.assertEqual(reloaded["revision"], 2)
        self.assertEqual(reloaded["spec"], PLATE_8MM)
        measured = self.client.post(
            f"/cad/documents/{document_id}/mass-properties?expected_revision={reloaded['revision']}"
        )
        self.assertEqual(measured.status_code, 200, measured.text)
        self.assertAlmostEqual(measured.json()["measurement"]["volume_mm3"], PLATE_VOLUME_8MM, places=3)
        self.assertEqual(measured.json()["derived_results"]["state"], "current")
        self.assertEqual(measured.json()["derived_results"]["source_revision"], 2)

    def test_explicit_reapply_overwrites_and_is_audited_after_restart(self):
        document_id = self.create_plate()["id"]
        self.client.put(f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM})

        stale = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1, "spec": PLATE_10MM},
        )
        self.assertEqual(stale.status_code, 409)

        # REAPPLY path: the stale editor explicitly overwrites revision 2.
        reapplied = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1, "spec": PLATE_10MM, "on_conflict": "reapply"},
        )
        self.assertEqual(reapplied.status_code, 200, reapplied.text)
        self.assertEqual(reapplied.json()["revision"], 3)
        self.assertEqual(reapplied.json()["spec"], PLATE_10MM)
        self.assertEqual(reapplied.headers["x-szm-conflict-override"], "true")

        self.restart_service()
        reopened = self.client.get(f"/cad/documents/{document_id}").json()
        self.assertEqual(reopened["revision"], 3)
        self.assertEqual(reopened["spec"], PLATE_10MM)
        audit = reopened["write_audit"][-1]
        self.assertEqual(audit["strategy"], "reapply")
        self.assertEqual(audit["base_revision"], 1)
        self.assertEqual(audit["superseded_revision"], 2)
        self.assertEqual(audit["applied_revision"], 3)

    def test_revision_probe_reports_current_revision_without_the_full_record(self):
        document_id = self.create_plate()["id"]
        probe = self.client.get(f"/cad/documents/{document_id}/revision")
        self.assertEqual(probe.status_code, 200)
        self.assertEqual(probe.json()["revision"], 1)
        self.client.put(f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM})
        self.assertEqual(self.client.get(f"/cad/documents/{document_id}/revision").json()["revision"], 2)

    def test_concurrent_writers_with_the_same_base_revision_only_one_wins(self):
        plate = self.store.create("race", PLATE_6MM, STEEL, STEEL_DENSITY)
        outcomes = []
        barrier = threading.Barrier(8)

        def writer(index):
            barrier.wait()
            store = DocumentStore(self.root)
            try:
                store.update(
                    plate["id"],
                    1,
                    spec={"kind": "box", "length": 60, "width": 40, "height": 6 + index + 1},
                )
                outcomes.append("saved")
            except RevisionConflict as exc:
                outcomes.append(("conflict", exc.current_revision))
            except DocumentError as exc:  # pragma: no cover - surfaces unexpected IO errors
                outcomes.append(("error", str(exc)))

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(outcomes.count("saved"), 1, outcomes)
        self.assertEqual(len([o for o in outcomes if isinstance(o, tuple) and o[0] == "conflict"]), 7, outcomes)
        final = DocumentStore(self.root).get(plate["id"])
        self.assertEqual(final["revision"], 2)


    def test_separate_processes_writing_the_same_base_revision_only_one_wins(self):
        """Two service processes on one directory must not both "win" a save."""
        if "fork" not in multiprocessing.get_all_start_methods():  # pragma: no cover - Windows
            self.skipTest("POSIX fork start method is required for this cross-process check")
        plate = self.store.create("process-race", PLATE_6MM, STEEL, STEEL_DENSITY)
        context = multiprocessing.get_context("fork")
        queue = context.Queue()
        processes = [
            context.Process(
                target=_process_writer,
                args=(str(self.root), plate["id"], 1, 6 + index + 1, queue),
            )
            for index in range(4)
        ]
        for process in processes:
            process.start()
        for process in processes:
            process.join(timeout=60)
        outcomes = [queue.get(timeout=30) for _ in processes]

        self.assertEqual(outcomes.count("saved"), 1, outcomes)
        self.assertEqual(outcomes.count("conflict"), 3, outcomes)
        final = DocumentStore(self.root).get(plate["id"])
        self.assertEqual(final["revision"], 2)
        self.assertIn(final["spec"]["height"], {6 + index + 1 for index in range(4)})


class StandardPartDocumentTests(DocumentTestCase):
    def test_standard_part_spec_survives_the_geometry_validated_save_path(self):
        """Write validation must not reject the catalogue-built non-primitive specs."""
        built = self.client.post(
            "/cad/standard-part", json={"part": "hex_bolt", "params": {"size": "M8", "length": 40}}
        )
        self.assertEqual(built.status_code, 200, built.text)
        spec = built.json()["spec"]

        created = self.client.post(
            "/cad/documents",
            json={"name": "hex-bolt", "spec": spec, "material_id": STEEL, "density_kg_m3": STEEL_DENSITY},
        )
        self.assertEqual(created.status_code, 201, created.text)
        document_id = created.json()["id"]

        edited = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1, "spec": {**spec, "length": 50}},
        )
        self.assertEqual(edited.status_code, 200, edited.text)
        self.assertEqual(edited.json()["revision"], 2)
        self.assertEqual(edited.json()["spec"]["length"], 50)

        self.restart_service()
        reopened = self.client.get(f"/cad/documents/{document_id}").json()
        self.assertEqual(reopened["spec"]["part"], "hex_bolt")
        self.assertEqual(reopened["spec"]["length"], 50)
        measured = self.client.post(f"/cad/documents/{document_id}/mass-properties?expected_revision=2")
        self.assertEqual(measured.status_code, 200, measured.text)
        self.assertGreater(measured.json()["measurement"]["volume_mm3"], 0)


class DerivedStalenessTests(DocumentTestCase):
    def test_measurement_is_derived_current_then_invalidated_by_edit(self):
        document_id = self.create_plate()["id"]

        measured = self.client.post(f"/cad/documents/{document_id}/mass-properties?expected_revision=1")
        self.assertEqual(measured.status_code, 200, measured.text)
        body = measured.json()
        self.assertEqual(body["source_revision"], 1)
        self.assertAlmostEqual(body["measurement"]["volume_mm3"], PLATE_VOLUME_6MM, places=3)
        self.assertAlmostEqual(body["measurement"]["mass_kg"], PLATE_VOLUME_6MM * 1e-9 * STEEL_DENSITY, places=9)
        self.assertEqual(body["derived_results"]["state"], "current")
        self.assertEqual(measured.headers["x-szm-measurement-authority"], "derived")
        self.assertEqual(measured.headers["x-szm-source-revision"], "1")

        stored = self.client.get(f"/cad/documents/{document_id}").json()
        self.assertEqual(stored["derived_results"]["state"], "current")
        self.assertEqual(stored["derived_results"]["source_revision"], 1)
        self.assertAlmostEqual(stored["derived_results"]["summary"]["volume_mm3"], PLATE_VOLUME_6MM, places=3)

        # The 6 -> 8 mm edit invalidates the stamped measurement.
        edited = self.client.put(
            f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM}
        )
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json()["derived_results"]["state"], "invalidated_by_source_revision")
        self.assertIsNone(edited.json()["derived_results"]["source_revision"])

        stale_measurement = self.client.post(f"/cad/documents/{document_id}/mass-properties?expected_revision=1")
        self.assertEqual(stale_measurement.status_code, 409)
        self.assertEqual(stale_measurement.json()["detail"]["error"], "revision_conflict")

        fresh = self.client.post(f"/cad/documents/{document_id}/mass-properties?expected_revision=2")
        self.assertEqual(fresh.status_code, 200, fresh.text)
        self.assertAlmostEqual(fresh.json()["measurement"]["volume_mm3"], PLATE_VOLUME_8MM, places=3)

    def test_edit_keeps_authored_feature_data_and_material_identity(self):
        plate = self.create_plate()
        document_id = plate["id"]
        created_at = plate["created_at"]

        edited = self.client.put(
            f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM}
        )
        self.assertEqual(edited.status_code, 200, edited.text)
        body = edited.json()
        self.assertEqual(body["material_id"], STEEL)
        self.assertEqual(body["density_kg_m3"], STEEL_DENSITY)
        self.assertEqual(body["name"], "bolted-plate")
        self.assertEqual(body["created_at"], created_at)
        self.assertEqual(body["spec"], PLATE_8MM)

        self.restart_service()
        reopened = self.client.get(f"/cad/documents/{document_id}").json()
        self.assertEqual(reopened["material_id"], STEEL)
        self.assertEqual(reopened["density_kg_m3"], STEEL_DENSITY)
        self.assertEqual(reopened["spec"], PLATE_8MM)
        self.assertEqual(reopened["derived_mesh"]["state"], "invalidated_by_source_revision")

    def test_mesh_stamp_is_invalidated_by_edit(self):
        document_id = self.create_plate()["id"]
        mesh = self.client.post(f"/cad/documents/{document_id}/mesh?expected_revision=1")
        self.assertEqual(mesh.status_code, 200, mesh.text)
        self.assertEqual(mesh.headers["x-szm-source-revision"], "1")
        self.assertEqual(self.client.get(f"/cad/documents/{document_id}").json()["derived_mesh"]["state"], "current")
        self.client.put(f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM})
        self.assertEqual(
            self.client.get(f"/cad/documents/{document_id}").json()["derived_mesh"]["state"],
            "invalidated_by_source_revision",
        )


class FailedWriteAndBuildTests(DocumentTestCase):
    def test_failed_atomic_write_preserves_previous_definition_and_revision(self):
        document_id = self.create_plate()["id"]
        before_digest = self.file_digest(document_id)

        def failing_replace(src, dst, *args, **kwargs):
            raise OSError(28, "No space left on device")

        with patch("cad_service.documents.os.replace", side_effect=failing_replace):
            attempted = self.client.put(
                f"/cad/documents/{document_id}",
                json={"expected_revision": 1, "spec": PLATE_8MM},
            )
        self.assertEqual(attempted.status_code, 500, attempted.text)
        detail = attempted.json()["detail"]
        self.assertEqual(detail["error"], "write_failed")
        self.assertEqual(detail["document_id"], document_id)
        self.assertEqual(detail["current_revision"], 1)

        # The previous definition is byte-identical and still readable.
        self.assertEqual(self.file_digest(document_id), before_digest)
        recovered = self.client.get(f"/cad/documents/{document_id}")
        self.assertEqual(recovered.status_code, 200)
        self.assertEqual(recovered.json()["revision"], 1)
        self.assertEqual(recovered.json()["spec"], PLATE_6MM)
        self.assertEqual(recovered.headers["x-szm-document-revision"], "1")

        # No debris is left behind, and a restart still exposes revision 1.
        self.assertEqual(list(self.root.glob(".cad-doc-*.tmp")), [])
        self.restart_service()
        self.assertEqual(self.client.get(f"/cad/documents/{document_id}").json()["revision"], 1)

        # With storage healthy again the same edit succeeds normally.
        self.assertEqual(
            self.client.put(
                f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM}
            ).status_code,
            200,
        )

    def test_store_write_failure_raises_with_previous_document_intact(self):
        plate = self.store.create("plate", PLATE_6MM, STEEL, STEEL_DENSITY)
        with patch("cad_service.documents.os.replace", side_effect=OSError(5, "I/O error")):
            with self.assertRaises(DocumentStorageError):
                self.store.update(plate["id"], 1, spec=PLATE_8MM)
        self.assertEqual(self.store.get(plate["id"])["revision"], 1)
        self.assertEqual(self.store.get(plate["id"])["spec"], PLATE_6MM)

    def test_interrupted_temp_file_is_ignored_and_purged(self):
        document_id = self.create_plate()["id"]
        debris = self.root / ".cad-doc-interrupted.tmp"
        debris.write_text('{"schema_version": 2, "id": "partial', encoding="utf-8")
        stale = time.time() - 3600
        os.utime(debris, (stale, stale))

        listed = self.client.get("/cad/documents")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([doc["id"] for doc in listed.json()["documents"]], [document_id])
        self.assertTrue(debris.exists())

        updated = self.client.put(
            f"/cad/documents/{document_id}", json={"expected_revision": 1, "spec": PLATE_8MM}
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertFalse(debris.exists(), "a stale staging file from an interrupted write must be purged")

    def test_failed_geometry_build_keeps_last_valid_definition(self):
        document_id = self.create_plate()["id"]
        before_digest = self.file_digest(document_id)

        # A boolean cut that removes the whole body passes request validation
        # but cannot produce a positive-volume solid in either kernel.
        unbuildable = {
            "kind": "boolean",
            "op": "cut",
            "a": {"kind": "box", "length": 10, "width": 10, "height": 10},
            "b": {"kind": "box", "length": 30, "width": 30, "height": 30},
        }
        rejected = self.client.put(
            f"/cad/documents/{document_id}",
            json={"expected_revision": 1, "spec": unbuildable},
        )
        self.assertEqual(rejected.status_code, 422, rejected.text)
        detail = rejected.json()["detail"]
        self.assertEqual(detail["error"], "geometry_build_failed")
        self.assertEqual(detail["current_revision"], 1)
        self.assertEqual(self.file_digest(document_id), before_digest)

        recovered = self.client.get(f"/cad/documents/{document_id}")
        self.assertEqual(recovered.json()["revision"], 1)
        self.assertEqual(recovered.json()["spec"], PLATE_6MM)

    def test_create_rejects_unbuildable_definition_before_persisting(self):
        unbuildable = {
            "kind": "boolean",
            "op": "cut",
            "a": {"kind": "box", "length": 10, "width": 10, "height": 10},
            "b": {"kind": "box", "length": 30, "width": 30, "height": 30},
        }
        response = self.client.post("/cad/documents", json={"name": "bad", "spec": unbuildable})
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(response.json()["detail"]["error"], "geometry_build_failed")
        self.assertEqual(list(self.root.glob("*.json")), [])

    def test_unknown_future_schema_is_refused_without_rewrite(self):
        document_id = str(uuid.uuid4())
        target = self.stored_file(document_id)
        payload = {
            "schema_version": DocumentStore.SCHEMA_VERSION + 1,
            "id": document_id,
            "name": "from-the-future",
            "revision": 4,
            "spec": PLATE_8MM,
            "material_id": STEEL,
            "density_kg_m3": STEEL_DENSITY,
        }
        target.write_text(json.dumps(payload), encoding="utf-8")
        before = hashlib.sha256(target.read_bytes()).hexdigest()

        self.assertEqual(self.client.get(f"/cad/documents/{document_id}").status_code, 409)
        self.assertEqual(
            self.client.put(
                f"/cad/documents/{document_id}", json={"expected_revision": 4, "spec": PLATE_10MM}
            ).status_code,
            409,
        )
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), before)
        self.assertEqual(json.loads(target.read_text())["spec"], PLATE_8MM)


class SchemaMigrationTests(DocumentTestCase):
    def test_schema_1_record_gains_derived_results_and_write_audit(self):
        document_id = str(uuid.uuid4())
        Path(self.root, f"{document_id}.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id": document_id,
                    "name": "legacy-plate",
                    "revision": 3,
                    "spec": PLATE_6MM,
                    "material_id": STEEL,
                    "density_kg_m3": STEEL_DENSITY,
                    "created_at": "2026-12-01T00:00:00+00:00",
                    "updated_at": "2026-12-02T00:00:00+00:00",
                    "derived_mesh": {"state": "current", "source_revision": 3},
                }
            ),
            encoding="utf-8",
        )
        migrated = self.client.get(f"/cad/documents/{document_id}")
        self.assertEqual(migrated.status_code, 200, migrated.text)
        body = migrated.json()
        self.assertEqual(body["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(body["revision"], 3)
        self.assertEqual(body["spec"], PLATE_6MM)
        self.assertEqual(body["material_id"], STEEL)
        self.assertEqual(body["derived_mesh"]["state"], "current")
        self.assertEqual(body["derived_results"]["state"], "invalidated_by_schema_migration")
        self.assertEqual(body["write_audit"], [])

        on_disk = json.loads(Path(self.root, f"{document_id}.json").read_text())
        self.assertEqual(on_disk["schema_version"], DocumentStore.SCHEMA_VERSION)

        # A migrated record still accepts a revision-aware edit.
        edited = self.client.put(
            f"/cad/documents/{document_id}", json={"expected_revision": 3, "spec": PLATE_8MM}
        )
        self.assertEqual(edited.status_code, 200, edited.text)
        self.assertEqual(edited.json()["revision"], 4)

    def test_read_only_store_still_returns_migrated_record(self):
        document_id = str(uuid.uuid4())
        target = Path(self.root, f"{document_id}.json")
        target.write_text(
            json.dumps({"schema_version": 1, "id": document_id, "name": "ro", "revision": 1, "spec": PLATE_6MM}),
            encoding="utf-8",
        )
        with patch("cad_service.documents.os.replace", side_effect=OSError(13, "Permission denied")):
            response = self.client.get(f"/cad/documents/{document_id}")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["derived_results"]["state"], "invalidated_by_schema_migration")
        self.assertEqual(json.loads(target.read_text())["schema_version"], 1)


class StoreContractTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-cad-store-")
        self.root = Path(self.tempdir.name)

    def tearDown(self):
        self.tempdir.cleanup()

    def test_missing_and_invalid_ids(self):
        store = DocumentStore(self.root)
        with self.assertRaises(DocumentNotFound):
            store.get(str(uuid.uuid4()))
        with self.assertRaises(DocumentNotFound):
            store.get("../etc/passwd")

    def test_revision_conflict_field_names(self):
        store = DocumentStore(self.root)
        plate = store.create("plate", PLATE_6MM, STEEL, STEEL_DENSITY)
        store.update(plate["id"], 1, spec=PLATE_8MM)
        with self.assertRaises(RevisionConflict) as raised:
            store.update(plate["id"], 1, spec=PLATE_10MM)
        error = raised.exception
        self.assertEqual(error.document_id, plate["id"])
        self.assertEqual(error.expected_revision, 1)
        self.assertEqual(error.current_revision, 2)
        self.assertEqual(error.payload()["error"], "revision_conflict")
        self.assertIsNotNone(error.current_updated_at)

    def test_reapply_records_superseded_revision_and_bounds_the_audit(self):
        store = DocumentStore(self.root)
        plate = store.create("plate", PLATE_6MM, STEEL, STEEL_DENSITY)
        for index in range(30):
            spec = {"kind": "box", "length": 60, "width": 40, "height": 6 + (index % 5)}
            store.update(plate["id"], store.revision(plate["id"]), spec=spec)
        document = store.get(plate["id"])
        self.assertLessEqual(len(document["write_audit"]), 20)
        before = document["revision"]
        reapplied = store.update(plate["id"], before - 2, spec=PLATE_8MM, on_conflict="reapply")
        self.assertEqual(reapplied["revision"], before + 1)
        self.assertEqual(applied := reapplied["write_audit"][-1], {
            "at": applied["at"],
            "base_revision": before - 2,
            "applied_revision": before + 1,
            "strategy": "reapply",
            "superseded_revision": before,
        })

    def test_invalid_on_conflict_mode_is_refused(self):
        store = DocumentStore(self.root)
        plate = store.create("plate", PLATE_6MM, STEEL, STEEL_DENSITY)
        with self.assertRaises(ValueError):
            store.update(plate["id"], 1, spec=PLATE_8MM, on_conflict="overwrite")


if __name__ == "__main__":
    unittest.main()
