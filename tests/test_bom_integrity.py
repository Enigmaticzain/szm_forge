"""BOM publication and readback checks on synthetic assembly documents."""
from copy import deepcopy
import json
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.result_validity import ResultRequestRegistry, ResultValidityError, fingerprints_for, result_stale_reason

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


def reject(doc, record, candidate):
    registry = ResultRequestRegistry()
    with pytest.raises(ResultValidityError):
        registry.publish(doc, registry.begin(doc, "bom"), candidate)
    old = {**record, "value": candidate}
    old.pop("value_sha256", None)
    old["fingerprints"] = fingerprints_for(doc, old["dependencies"])
    assert result_stale_reason(doc, old) == "invalid_result_value"


def test_registry_component_and_total_invariants(saved):
    _, doc, _, _, record = saved
    original = record["value"]
    for key, invalid in [
        ("quantity", [0, -1, 1.0, True, "1", 2, 10**400]),
        ("unit_volume_mm3", [0, None, False, "36000", 10**400, 1e308, 1e-320, float("nan")]),
        ("unit_mass_kg", [None, -1, 0, 270, True, float("-inf")]),
        ("known_total_mass_kg", [0, 0.26, 0.28, None, True]),
        ("total_mass_kg", [0, False, 1e-9, None, float("inf")]),
        ("density_kg_m3", [0, 2700, None, -1, False]),
        ("density_status", ["unknown"]), ("material_grade", ["different"]),
        ("item_indices", [[False], [], [1], [-1], [0, 0], ["0"]]),
        ("item_labels", [[], [1]]), ("row_id", ["", "stale"]), ("mass_unit", ["g"]),
        ("total_volume_mm3", [1]), ("units", [{"volume": "m^3"}]),
    ]:
        for value in invalid:
            candidate = deepcopy(original)
            candidate["bom"][0][key] = value
            reject(doc, record, candidate)
    for key, bad in [("mass_complete", 1), ("mass_complete", False), ("count", True),
                     ("count", 2), ("known_mass_kg", 0.26), ("mass_kg", 0.27000001),
                     ("volume_mm3", 36000.0001), ("row_count", 2),
                     ("volume_unit", "m^3"), ("unknown_density_item_indices", [0])]:
        reject(doc, record, {**original, "total": {**original["total"], key: bad}})
    for key in ("known_mass_kg", "mass_kg", "count", "unknown_density_item_indices"):
        candidate = deepcopy(original)
        del candidate["total"][key]
        reject(doc, record, candidate)
    for rows in (None, [], [False], [{}], original["bom"] * 2, "bad"):
        reject(doc, record, {**original, "bom": rows})
    for candidate in (None, {}, {**original, "units": "kg"}, {**original, "row_count": True}):
        reject(doc, record, candidate)
    # At the arithmetic boundary allow representational rounding, never a fixed zero floor.
    import math
    candidate = deepcopy(original)
    for key in ("mass_kg", "volume_mm3"):
        candidate["total"][key] = math.nextafter(original["total"][key], math.inf)
    registry = ResultRequestRegistry()
    registry.publish(doc, registry.begin(doc, "bom"), candidate)


def test_pattern_overlap_mixed_grades_and_material_edit(saved):
    client, _, _, path, _ = saved
    # All five components overlap. The bill sums material per component.
    common = {"spec": PLATE, "label": "plate", "material_id": "stock"}
    items = [{**common, "material_grade": "A", "density_kg_m3": 7500,
              "pattern": {"mode": "linear", "count": 2, "dx": 0}},
             {**common, "material_grade": "A", "density_kg_m3": 7500},
             {**common, "material_grade": "B", "density_kg_m3": 2700},
             {**common, "material_grade": "C"}]
    spec = {"kind": "assembly", "items": items}
    doc = client.post("/cad/documents", json={"name": "mixed", "spec": spec,
                                              "density_kg_m3": 7850}).raise_for_status().json()
    url = f"/cad/documents/{doc['id']}"
    record = client.post(url + "/derived/recompute", json=POST).raise_for_status().json()
    source = main.DOCUMENT_STORE.get(doc["id"])
    value = record["value"]
    rows = {r["material_grade"]: r for r in value["bom"]}
    assert len(rows) == 3 and rows["A"]["quantity"] == 3
    assert rows["A"]["total_mass_kg"] == pytest.approx(0.81, abs=1e-12)
    assert rows["C"]["unit_mass_kg"] is None and rows["C"]["total_mass_kg"] is None
    total = value["total"]
    assert total["volume_mm3"] == pytest.approx(180000, abs=1e-6)
    assert total["known_mass_kg"] == pytest.approx(0.9072, abs=1e-12)
    assert total["mass_kg"] is None and total["mass_complete"] is False
    assert total["unknown_density_item_indices"] == [4]
    for changes in ({"known_mass_kg": 0.81}, {"mass_kg": 0}, {"mass_complete": True, "mass_kg": 0.9072},
                    {"unknown_density_item_indices": [3]}):
        reject(source, record, {**value, "total": {**total, **changes}})
    for grade, key, bad in [("C", "unit_mass_kg", 0), ("C", "total_mass_kg", 0),
                            ("C", "known_total_mass_kg", 1), ("B", "item_indices", [1]),
                            ("A", "total_mass_kg", 0.27), ("A", "item_indices", [0, 1, 1])]:
        candidate = deepcopy(value)
        next(r for r in candidate["bom"] if r["material_grade"] == grade)[key] = bad
        reject(source, record, candidate)
    items[-1]["density_kg_m3"] = 7500
    client.put(url, json={"spec": spec, "expected_revision": 1}).raise_for_status()
    main.DOCUMENT_STORE = DocumentStore(path.parent)
    assert client.get(url + "/derived").json()["recompute_required"]
    recovered = client.post(url + "/derived/recompute", json={**POST, "expected_revision": 2})
    assert recovered.raise_for_status().json()["value"]["total"]["mass_kg"] == pytest.approx(1.1772)
    assert not client.get(url + "/derived").json()["recompute_required"]


@pytest.mark.parametrize("legacy", [True, False])
def test_stale_bill_survives_recompute_and_reopen(saved, legacy):
    import hashlib
    client, doc, url, path, record = saved
    state = json.loads(path.read_text())
    old = state["derived_result_records"][record["request_id"]]
    old["value"]["total"]["mass_kg"] = 80
    if legacy:
        old.pop("value_sha256")
    else:
        # A matching digest on the wrong answer cannot justify publication.
        data = json.dumps(["bom", old["value"]], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        old["value_sha256"] = hashlib.sha256(data.encode()).hexdigest()
    path.write_text(json.dumps(state))
    main.DOCUMENT_STORE = DocumentStore(path.parent)
    result = client.get(url).raise_for_status().json()
    assert result["recompute_required"] and not result["results"][0]["valid"]
    assert result["results"][0]["validity"]["reason"] == "invalid_result_value"
    client.post(url + "/recompute", json=POST).raise_for_status()
    main.DOCUMENT_STORE = DocumentStore(path.parent)
    latest = client.get(url).raise_for_status().json()
    assert not latest["recompute_required"]
    assert sorted((r["valid"], r["value"]["total"]["mass_kg"]) for r in latest["results"]) == [
        (False, 80), (True, pytest.approx(0.27))]


def test_overflow_and_tiny_positive_mass_cannot_be_zero(saved):
    _, doc, _, _, record = saved
    for volume, density in [(1e308, 1e-9), (1e300, 1e20), (1e-320, 1e-20)]:
        other = deepcopy(doc)
        other["density_kg_m3"] = density
        other["spec"]["items"][0].update(spec={"kind": "other"}, pattern={"count": 2})
        candidate = {"bom": [{"quantity": 2, "unit_volume_mm3": volume}],
                     "total": {"count": 2, "volume_mm3": 1e308, "mass_kg": 1, "mass_complete": True}}
        reject(other, record, candidate)


@pytest.mark.parametrize("fault", ["nonobject", "renamed", "merged_grades"])
def test_untraceable_bill_leaves_file_intact(saved, fault):
    client, _, url, path, record = saved
    value = deepcopy(record["value"])
    if fault == "nonobject":
        value = None
    elif fault == "renamed":
        value["bom"][0].update(label="other", item_labels=["other"])
    else:
        items = [{"spec": PLATE, "label": "plate", "material_grade": g, "density_kg_m3": 7700}
                 for g in ("X", "Y")]
        doc = client.post("/cad/documents", json={
            "name": "different grades", "spec": {"kind": "assembly", "items": items}
        }).raise_for_status().json()
        url = f"/cad/documents/{doc['id']}/derived"
        path = path.parent / (doc["id"] + ".json")
        value = client.post(url + "/recompute", json=POST).raise_for_status().json()["value"]
        assert len(value["bom"]) == 2
        value["bom"] = [{"quantity": 2, "unit_volume_mm3": 36000}]
    before = path.read_bytes()
    with patch.object(main, "_derived_value", return_value=value):
        response = client.post(url + "/recompute", json=POST)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_ENGINEERING_RESULT"
    assert path.read_bytes() == before
