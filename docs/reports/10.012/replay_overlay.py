"""Replay the real CAD API with the proposed DocumentStore hook in a temp tree."""
from __future__ import annotations

import json
from multiprocessing import get_context
from pathlib import Path
import tempfile

from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.result_validity import StaleResultError, result_is_current


def check_reopen(root, pending):
    store = DocumentStore(root)
    doc = store.get(pending.document_id)
    assert result_is_current(doc, doc["derived_result_records"]["overlay-mass-r1"])
    before = (Path(root) / f"{pending.document_id}.json").read_bytes()
    try:
        store.publish_result_request(pending.document_id, pending, {})
    except StaleResultError as exc:
        assert exc.reason == "request_session_closed", exc.reason
    else:
        raise AssertionError("restarted service accepted an in-flight request")
    assert (Path(root) / f"{pending.document_id}.json").read_bytes() == before


def main_replay() -> None:
    with tempfile.TemporaryDirectory(prefix="10.012-service-overlay-") as root:
        store = DocumentStore(root)
        main.DOCUMENT_STORE = store
        client = TestClient(main.app)
        try:
            created = client.post("/cad/documents", json={
                "name": "10.012 overlay plate",
                "spec": {"kind": "box", "length": 100, "width": 60, "height": 6},
                "material_id": "MAT-STEEL",
                "density_kg_m3": 7850,
            })
            assert created.status_code == 201, created.text
            document = created.json()

            mass_request = store.begin_result_request(
                document["id"], "mass", request_id="overlay-mass-r1"
            )
            calculation = client.post("/cad/mass-properties", json={
                "spec": document["spec"],
                "density_kg_m3": document["density_kg_m3"],
            })
            assert calculation.status_code == 200, calculation.text
            measured = calculation.json()
            assert abs(measured["volume_mm3"] - 36000.0) < 0.01, measured
            assert abs(measured["mass_kg"] - 0.2826) < 1e-5, measured
            first = store.publish_result_request(document["id"], mass_request, {"mass_kg": measured["mass_kg"]})
            assert first["source_revision"] == 1
            assert first["request_id"] == "overlay-mass-r1"
            assert result_is_current(store.get(document["id"]), first)

            pending = store.begin_result_request(
                document["id"], "bounds", request_id="overlay-late-after-reopen"
            )
            child = get_context("spawn").Process(target=check_reopen, args=(root, pending))
            child.start()
            child.join()
            assert child.exitcode == 0, child.exitcode
            reopened_store = DocumentStore(root)
            reopened_doc = reopened_store.get(document["id"])
            assert result_is_current(
                reopened_doc,
                reopened_doc["derived_result_records"]["overlay-mass-r1"],
            )
            saved_path = Path(root) / f"{document['id']}.json"
            before_late = saved_path.read_bytes()
            try:
                reopened_store.publish_result_request(
                    document["id"], pending, {"bounds": []}
                )
            except StaleResultError as exc:
                assert exc.reason == "request_session_closed", exc.reason
            else:
                raise AssertionError("reopened service accepted an in-flight request")
            late_file_unchanged = saved_path.read_bytes() == before_late
            assert late_file_unchanged, "late completion mutated saved state"

            main.DOCUMENT_STORE = reopened_store
            edit = client.put(f"/cad/documents/{document['id']}", json={
                "expected_revision": 1,
                "density_kg_m3": 9000,
            })
            assert edit.status_code == 200, edit.text
            old_record = edit.json()["derived_result_records"]["overlay-mass-r1"]
            assert old_record["validity"]["state"] == "stale", old_record
            assert old_record["validity"]["reason"] == "input_fingerprint_changed:material", old_record

            next_request = reopened_store.begin_result_request(
                document["id"], "mass", request_id="overlay-mass-r2"
            )
            second_calculation = client.post("/cad/mass-properties", json={
                "spec": document["spec"],
                "density_kg_m3": 9000,
            })
            assert second_calculation.status_code == 200, second_calculation.text
            second = reopened_store.publish_result_request(
                document["id"], next_request, {"mass_kg": second_calculation.json()["mass_kg"]}
            )
            records = reopened_store.get_derived_results(document["id"])
            validity = {record["request_id"]: record["valid"] for record in records}
            assert validity == {"overlay-mass-r1": False, "overlay-mass-r2": True}, validity
            assert abs(second["value"]["mass_kg"] - 0.324) < 1e-5, second["value"]

            # A rigid translation preserves scalar mass, not the other pose-
            # dependent fields returned by the same calculator.
            bounds_request = reopened_store.begin_result_request(document["id"], "bounds")
            bounds = reopened_store.publish_result_request(document["id"], bounds_request, measured["bounding_box_mm"])
            translated = client.put(f"/cad/documents/{document['id']}", json={
                "expected_revision": 2, "spec": {"kind": "translate", "spec": document["spec"], "x": 25},
            })
            assert translated.status_code == 200, translated.text
            moved = translated.json()
            assert result_is_current(moved, second) and not result_is_current(moved, bounds)
            next_bounds = reopened_store.begin_result_request(document["id"], "bounds")
            recalculated = client.post("/cad/mass-properties", json={"spec": moved["spec"], "density_kg_m3": 9000})
            assert recalculated.status_code == 200, recalculated.text
            updated_box = recalculated.json()["bounding_box_mm"]
            for edge in ("min", "max"):
                assert abs(updated_box[edge][0] - bounds["value"][edge][0] - 25) < 1e-5
            reopened_store.publish_result_request(document["id"], next_bounds, updated_box)
            print(json.dumps({
                "bounds_translation_mm": 25,
                "document_id": document["id"],
                "source_revision_before_edit": first["source_revision"],
                "request_id": first["request_id"],
                "mass_kg_before_density_edit": first["value"]["mass_kg"],
                "late_result_after_reopen": "rejected:request_session_closed",
                "late_publish_left_file_unchanged": late_file_unchanged,
                "revision_after_density_edit": edit.json()["revision"],
                "old_result_after_density_edit": old_record["validity"],
                "mass_kg_after_density_edit": second["value"]["mass_kg"],
                "records_current": validity,
            }, indent=2))
        finally:
            client.close()


if __name__ == "__main__":
    main_replay()
