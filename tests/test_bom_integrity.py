"""BOM publication and readback checks on synthetic assembly documents."""
from copy import deepcopy
import json
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.result_validity import ResultRequestRegistry, ResultValidityError, result_stale_reason

PLATE = {"kind": "box", "length": 100, "width": 60, "height": 6}
SPEC = {"kind": "assembly", "items": [{"label": "plate", "spec": PLATE}]}
POST = {"kind": "bom", "expected_revision": 1, "result_id": "bill"}
CASES = [("volume_mm3", 1), ("mass_kg", 80)]


@pytest.fixture
def saved(tmp_path):
    with TestClient(main.app) as client, patch.object(main, "DOCUMENT_STORE", DocumentStore(tmp_path)):
        doc = client.post("/cad/documents", json={
            "name": "Plate", "spec": SPEC, "density_kg_m3": 7500,
        }).raise_for_status().json()
        url = f"/cad/documents/{doc['id']}/derived"
        record = client.post(url + "/recompute", json=POST).raise_for_status().json()
        value = record["value"]
        assert value["total"]["volume_mm3"] == pytest.approx(36000, abs=1e-6)
        assert value["total"]["mass_kg"] == pytest.approx(0.27, abs=1e-12)
        assert value["bom"][0]["quantity"] == 1
        yield client, main.DOCUMENT_STORE.get(doc["id"]), url, tmp_path / (doc["id"] + ".json"), record


@pytest.mark.parametrize("field,bad", CASES)
def test_inconsistent_producer_cannot_replace_a_saved_result(saved, field, bad):
    client, doc, url, path, record = saved
    before = path.read_bytes()
    faulty = deepcopy(record["value"])
    faulty["total"][field] = bad
    with patch.object(main, "_derived_value", return_value=faulty):
        response = client.post(url + "/recompute", json=POST)
    main.DOCUMENT_STORE = DocumentStore(path.parent)
    reopened = client.get(url).raise_for_status().json()
    print(field, bad, response.status_code, [(r["value"]["total"][field], r["valid"])
                                            for r in reopened["results"]], reopened["recompute_required"])
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_ENGINEERING_RESULT"
    assert path.read_bytes() == before
    assert reopened["recompute_required"] is False
    assert [r["value"] for r in reopened["results"] if r["valid"]] == [record["value"]]


@pytest.mark.parametrize("field,bad", CASES)
def test_legacy_inconsistent_totals_are_stale(saved, field, bad):
    client, doc, url, path, record = saved
    record.pop("value_sha256")
    assert result_stale_reason(doc, record) is None
    record["value"]["total"][field] = bad
    registry = ResultRequestRegistry()
    reason = result_stale_reason(doc, record)
    print("legacy", field, bad, reason)
    with pytest.raises(ResultValidityError):
        registry.publish(doc, registry.begin(doc, "bom"), record["value"])
    assert reason == "invalid_result_value"
