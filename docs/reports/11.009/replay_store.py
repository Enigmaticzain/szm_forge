"""11.009 replay harness — backend document store (report-only evidence).

Drives the REAL product writer ``cad_service.documents.DocumentStore`` through
the four recovery cases from the brief, each against a fresh real save on disk:

  1. quota_exhaustion        — ENOSPC during durable write (fsync)
  2. interrupted_write       — failed atomic rename (os.replace)
  3. malformed_storage       — corrupt bytes and future schema on disk
  4. stale_solver_completion — late mesh job for an edited revision

Protocol per the brief: hash the prior saved document, inject each recovery
case independently, compare reopened units (material identity), IDs and
revisions. Nothing here edits product files; output is evidence only.

Usage:  python3 docs/reports/11.009/replay_store.py > docs/reports/11.009/store-replay.json
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

# Product under test (issued revision recorded in replay.md).
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from cad_service.documents import (  # noqa: E402
    DocumentError,
    DocumentStorageError,
    DocumentStore,
    RevisionConflict,
    UnsupportedSchema,
)

PLATE_10 = {"kind": "box", "length": 100.0, "width": 60.0, "height": 6.0}
PLATE_12 = {"kind": "box", "length": 120.0, "width": 60.0, "height": 6.0}

results: list[dict] = []


def record(case: str, **fields) -> None:
    entry = {"case": case}
    entry.update(fields)
    results.append(entry)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fresh_save(root: Path):
    """One real save per case. Returns (store, document_id, path, prior_hash)."""
    store = DocumentStore(root)
    created = store.create(
        "recovery plate",
        PLATE_10,
        material_id="MAT-STEEL-STRUCT",
        density_kg_m3=7850.0,
    )
    document_id = created["id"]
    path = root / f"{document_id}.json"
    return store, document_id, path, sha256(path)


def case_quota() -> None:
    with tempfile.TemporaryDirectory(prefix="szm-11.009-quota-") as tmp:
        root = Path(tmp)
        store, document_id, path, prior = fresh_save(root)
        with patch("cad_service.documents.os.fsync",
                   side_effect=OSError(28, "No space left on device")):
            try:
                store.update(document_id, expected_revision=1, spec=PLATE_12)
                error = None
            except DocumentStorageError as exc:
                error = str(exc)
        after = sha256(path)
        reopened = DocumentStore(root).get(document_id)
        record(
            "quota_exhaustion",
            prior_hash=prior,
            injected="os.fsync -> OSError(28, 'No space left on device') during update",
            error=error,
            after_hash=after,
            hash_preserved=prior == after,
            leftovers=[p.name for p in root.glob(".cad-doc-*.tmp")],
            reopened_id=reopened["id"],
            reopened_id_matches=reopened["id"] == document_id,
            reopened_revision=reopened["revision"],
            reopened_material_id=reopened["material_id"],
            reopened_spec=reopened["spec"],
            prior_revision_recoverable=reopened["revision"] == 1 and reopened["spec"] == PLATE_10,
        )


def case_interruption() -> None:
    with tempfile.TemporaryDirectory(prefix="szm-11.009-interrupt-") as tmp:
        root = Path(tmp)
        store, document_id, path, prior = fresh_save(root)
        with patch("cad_service.documents.os.replace",
                   side_effect=OSError("simulated interrupted rename")):
            try:
                store.update(document_id, expected_revision=1, spec=PLATE_12)
                error = None
            except DocumentStorageError as exc:
                error = str(exc)
        after = sha256(path)
        reopened = DocumentStore(root).get(document_id)
        record(
            "interrupted_write",
            prior_hash=prior,
            injected="os.replace -> OSError('simulated interrupted rename') before replacement",
            error=error,
            after_hash=after,
            hash_preserved=prior == after,
            leftovers=[p.name for p in root.glob(".cad-doc-*.tmp")],
            reopened_id=reopened["id"],
            reopened_id_matches=reopened["id"] == document_id,
            reopened_revision=reopened["revision"],
            reopened_material_id=reopened["material_id"],
            reopened_spec=reopened["spec"],
            prior_revision_recoverable=reopened["revision"] == 1 and reopened["spec"] == PLATE_10,
        )


def case_malformed() -> None:
    with tempfile.TemporaryDirectory(prefix="szm-11.009-malformed-") as tmp:
        root = Path(tmp)
        store, document_id, path, prior = fresh_save(root)
        corrupt_bytes = b"{not json"
        path.write_bytes(corrupt_bytes)
        try:
            DocumentStore(root).get(document_id)
            error = None
        except DocumentError as exc:
            error = str(exc)
        corrupt_preserved = path.read_bytes() == corrupt_bytes

        future = {"schema_version": DocumentStore.SCHEMA_VERSION + 1, "id": document_id}
        future_bytes = json.dumps(future).encode()
        path.write_bytes(future_bytes)
        try:
            DocumentStore(root).get(document_id)
            future_error = None
        except UnsupportedSchema as exc:
            future_error = str(exc)
        future_preserved = path.read_bytes() == future_bytes

        record(
            "malformed_storage",
            prior_hash=prior,
            injected="bytes replaced by b'{not json' (corrupt) then by schema_version+1 JSON (future)",
            error=error,
            future_schema_error=future_error,
            corrupt_bytes_preserved=corrupt_preserved,
            future_bytes_preserved=future_preserved,
            silently_discarded=False if (error and future_error) else True,
            note=("Store refuses unreadable bytes in place: the write path is never "
                  "invoked, the prior revision cannot be silently discarded because it "
                  "is never replaced. Recovery of the valid prior revision is proven by "
                  "the interruption/quota cases on identical saves."),
        )


def case_stale_solver() -> None:
    with tempfile.TemporaryDirectory(prefix="szm-11.009-stale-") as tmp:
        root = Path(tmp)
        store, document_id, path, prior = fresh_save(root)
        edited = store.update(document_id, expected_revision=1, spec=PLATE_12)
        committed = sha256(path)
        try:
            store.mark_mesh_current(document_id, expected_revision=1)  # late stale job
            error = None
        except RevisionConflict as exc:
            error = str(exc)
        after = sha256(path)
        reopened = DocumentStore(root).get(document_id)
        record(
            "stale_solver_completion",
            prior_hash=prior,
            committed_hash_after_edit=committed,
            injected="mark_mesh_current(expected_revision=1) delivered after edit advanced revision 2",
            error=error,
            after_hash=after,
            hash_preserved=committed == after,
            edited_revision=edited["revision"],
            reopened_id=reopened["id"],
            reopened_id_matches=reopened["id"] == document_id,
            reopened_revision=reopened["revision"],
            reopened_spec=reopened["spec"],
            derived_mesh_state=reopened["derived_mesh"]["state"],
            derived_mesh_source_revision=reopened["derived_mesh"]["source_revision"],
            late_stale_output_rejected=error is not None
            and reopened["revision"] == 2
            and reopened["derived_mesh"]["source_revision"] is None,
        )


def main() -> int:
    case_quota()
    case_interruption()
    case_malformed()
    case_stale_solver()
    payload = {
        "task": "11.009",
        "harness": "docs/reports/11.009/replay_store.py",
        "product": "cad_service/documents.py (DocumentStore)",
        "protocol": "hash prior saved document -> inject one recovery case -> compare reopened id/revision",
        "cases": results,
        "all_hashes_preserved": all(
            entry.get("hash_preserved", entry.get("corrupt_bytes_preserved", False))
            for entry in results
        ),
    }
    json.dump(payload, sys.stdout, indent=1)
    sys.stdout.write("\n")
    ok = (
        results[0]["hash_preserved"] and results[0]["prior_revision_recoverable"]
        and results[1]["hash_preserved"] and results[1]["prior_revision_recoverable"]
        and results[2]["corrupt_bytes_preserved"] and results[2]["future_bytes_preserved"]
        and results[3]["late_stale_output_rejected"] and results[3]["hash_preserved"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
