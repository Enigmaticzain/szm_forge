"""Fresh-process half of the 10.013 overlay replay.

Reopens a DocumentStore written by overlay_route_replay.py in another
interpreter and repeats the saved-assembly classification, proving the
persisted result survives process restart.

    python3 -B overlay_reopen_process.py <store_dir> <document_id>
"""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore


def main_body() -> int:
    store_dir, document_id = sys.argv[1], sys.argv[2]
    # A brand-new store instance models a service restart.
    main.DOCUMENT_STORE = DocumentStore(store_dir)
    client = TestClient(main.app)

    current = client.get(f"/cad/documents/{document_id}")
    if current.status_code != 200:
        print(f"reopen fetch failed: {current.status_code} {current.text}")
        return 1
    revision = current.json()["revision"]

    response = client.post("/cad/assembly-clash", json={
        "document_id": document_id, "expected_revision": revision})
    if response.status_code != 200:
        print(f"reopen classify failed: {response.status_code} {response.text}")
        return 1
    payload = response.json()
    rows = payload["clashes"] or payload["contacts"] or payload["near_contacts"]
    if len(rows) != 1:
        print(f"reopen expected one row, got {payload}")
        return 1
    row = rows[0]
    ok = (
        row["classification"] == "intersecting"
        and abs(row.get("overlap_volume_mm3", -1) - 50.0) < 1e-3
        and row["occurrence_id_i"] == "cube-a"
        and row["occurrence_id_j"] == "cube-b"
        and row["revision"] == revision
        and row["units"] == {"length": "mm", "volume": "mm³"}
    )
    print(f"reopened revision={revision} state={row['classification']} "
          f"vol={row.get('overlap_volume_mm3')}")
    if ok:
        print("reopened_intersecting_50")
        return 0
    print(f"reopen mismatch: {row}")
    return 1


if __name__ == "__main__":
    sys.exit(main_body())
