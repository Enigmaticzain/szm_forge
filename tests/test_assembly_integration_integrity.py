"""Check the combined mate resolver and result gates in both CAD runtimes."""
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.result_validity import ResultRequestRegistry, ResultValidityError


def pair():
    box = dict(kind="box", length=100, width=60, height=6)
    return dict(kind="assembly", items=[dict(id="a", spec=box), dict(id="b", spec=box, x=100)],
                mate_rules=[dict(id="ab", occurrence_a="a", occurrence_b="b")])


@pytest.fixture
def saved(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(tmp_path))
    with TestClient(main.app) as client:
        doc = client.post("/cad/documents", json={"name": "pair", "spec": pair()}).raise_for_status().json()
        yield client, doc, {"document_id": doc["id"], "expected_revision": 1}


@pytest.mark.parametrize("route,hook", [("report", "assembly"), ("clash", "contact")])
def test_revision_change_during_final_checks_is_not_returned_as_current(saved, route, hook):
    client, doc, req = saved
    validate = getattr(main.measurement_validation, hook)

    def late(*args, **kwargs):
        validate(*args, **kwargs)
        client.put("/cad/documents/" + doc["id"],
                   json={"expected_revision": 1, "density_kg_m3": 7500}).raise_for_status()

    with patch.object(main.measurement_validation, hook, side_effect=late) as check:
        response = client.post("/cad/assembly-" + route, json=req)
        check.assert_called_once()
        assert response.status_code == 409


def test_partial_contact_preserves_mate_and_pair_failure_without_publication(saved):
    client, doc, req = saved
    with patch.object(main.contact_classification, "classify_pair", side_effect=ValueError("pair unavailable")):
        partial = client.post("/cad/assembly-clash", json=req).raise_for_status().json()
    assert partial["complete"] is False and partial["revision"] == 1
    assert partial["mate_references"]["mates"][0]["status"] == "legacy_valid"
    assert partial["errors"][0]["occurrence_id_j"] == "b"
    assert "pair unavailable" in partial["errors"][0]["error"]
    registry = ResultRequestRegistry()
    with pytest.raises(ResultValidityError):
        registry.publish(doc, registry.begin(doc, "contact"), partial)
    good = client.post("/cad/assembly-clash", json=req).raise_for_status().json()
    assert good["complete"] and len(good["mate_exclusions"]) == 1
    assert registry.publish(doc, registry.begin(doc, "contact"), good)


@pytest.mark.parametrize("fault", ["revision", "document_id", "unearned_exclusion"])
def test_classification_is_bound_to_source_and_allowed_mates(saved, fault):
    client, doc, req = saved
    classify = main.contact_classification.classify_assembly

    def corrupt(*args, **kwargs):
        result = classify(*args, **kwargs)
        if fault == "unearned_exclusion":
            row = result["contacts"].pop()
            result["mate_exclusions"].append({**row, "excluded_by_mate_rule": True})
        else:
            result[fault] = 99 if fault == "revision" else "foreign"
            if fault == "revision":
                for row in result["mate_exclusions"]:
                    row["revision"] = 99
        return result

    if fault == "unearned_exclusion":
        spec = pair()
        spec["mate_rules"] = []
        req = {"spec": spec}
    with patch.object(main.contact_classification, "classify_assembly", side_effect=corrupt):
        response = client.post("/cad/assembly-clash", json=req)
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "INVALID_ENGINEERING_RESULT"
