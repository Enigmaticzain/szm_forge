import copy
import math

import pytest
from cad_service.documents import DocumentStore, DocumentError
from cad_service.part_contract import (PartContractError, definition_from_document, load_part_contract,
                                       verify_fixture_results)
from experimental.core_engineering.geometry import convert, dimensions_mm, refresh, step_exchange


def test_cad_edit_domains(tmp_path):
    store = DocumentStore(tmp_path)
    spec = dict(kind="box", length=100, width=20, height=10)
    with pytest.raises(DocumentError):
        store.create("A", spec, unit="m")
    doc = store.create("A", spec, "synthetic", 7850)
    first = definition_from_document(doc)
    next_doc = store.update(doc["id"], 1, density_kg_m3=8000)
    baseline = definition_from_document(next_doc)
    assert (baseline["shapeRevision"], baseline["material"]["revision"]) == (2, 1)
    second = refresh(first, next_doc)
    assert second == definition_from_document(next_doc, previous=first)
    for incompatible in (next_doc | {"id": "different"}, next_doc | {"revision": 3}):
        with pytest.raises(PartContractError, match="same CAD document"):
            definition_from_document(incompatible, previous=first)
    with pytest.raises(PartContractError, match="same CAD document"):
        definition_from_document(next_doc, "unexpected", previous=first)
    assert (second["shapeRevision"], second["material"]["revision"]) == (1, 2)
    third = refresh(second, store.update(doc["id"], 2, spec=spec | {"width": 25}))
    assert (third["shapeRevision"], third["material"]["revision"]) == (2, 2)
    fourth = refresh(third, store.update(doc["id"], 3, name="renamed"))
    assert (fourth["shapeRevision"], fourth["material"]["revision"]) == (2, 2)
    with pytest.raises(ValueError):
        refresh(first, store.get(doc["id"]))


def test_scale_and_exchange(tmp_path, monkeypatch):
    contract = copy.deepcopy(load_part_contract())
    d = contract["definitions"][0]
    d["unit"] = "m"
    with pytest.raises(PartContractError, match="volume_mm3"):
        verify_fixture_results(contract)  # 72000 mm³ cannot describe dimensions relabelled as m
    assert math.prod(dimensions_mm(d)) == 72000 * 10**9
    d["spec"] = {k: v / 1000 if k != "kind" else v for k, v in d["spec"].items()}
    contract["results"][0]["key"]["unit"] = "m"
    verify_fixture_results(contract)
    d["spec"] = dict(kind="box", length=.1, width=.02, height=.01)
    record = step_exchange(d, tmp_path)
    assert record["volume_mm3"] == pytest.approx(20000, abs=1e-6)
    assert record["definitionId"] == d["definitionId"]
    monkeypatch.setattr("cad_service.main.cq", None)
    with pytest.raises(RuntimeError, match="unavailable"):
        step_exchange(d, tmp_path)


@pytest.mark.parametrize("value,unit,target,expected", [
    (1, "in", "mm", 25.4), (150, "mm", "m", .15), (180, "deg", "rad", math.pi),
    (60, "rpm", "rad/s", 2 * math.pi), (0, "degC", "K", 273.15),
    (-273.15, "degC", "K", 0), (1e-9, "m", "mm", 1e-6), (1e6, "m", "mm", 1e9)
])
def test_units(value, unit, target, expected):
    assert convert(value, unit, target) == pytest.approx(expected, rel=1e-12, abs=1e-14)


@pytest.mark.parametrize("value,unit,target", [
    (1, "kg", "N"), (60, "rpm", "Hz"), (4, "degC_delta", "K"), (1, "N*m", "J"),
    (-274, "degC", "K"), (False, "m", "m"), (None, "m", "mm"), (float("nan"), "m", "in")
])
def test_incompatible(value, unit, target):
    with pytest.raises(ValueError):
        convert(value, unit, target)


def test_reopen_two_instances_and_reject_late_volume():
    from cad_service.part_contract import update_occurrence_placement
    from cad_service.result_validity import document_fingerprints
    from experimental.core_engineering.geometry import codec_roundtrip
    from experimental.core_engineering.jobs import Jobs, box

    parts = codec_roundtrip(load_part_contract())
    left, right = parts["occurrences"]
    placement = left["placement"] | {"translation": {"x": .15, "y": 0, "z": 0}, "unit": "m"}
    moved = codec_roundtrip(update_occurrence_placement(parts, left["instanceId"], placement))
    assert moved["occurrences"][1] == right
    assert moved["occurrences"][0]["placement"] == placement
    doc = box("fixture", 1, dimensions_mm(parts["definitions"][0]))
    before = document_fingerprints(doc | {"placement": left["placement"]})
    after = document_fingerprints(doc | {"placement": placement})
    assert {k for k in before if after[k] != before[k]} == {"pose"}
    with Jobs() as jobs:
        token = jobs.start(doc)
        changed = box("fixture", 2, (100, 60, 10))
        result = jobs.complete(token, changed)
        assert result["state"] == "invalidated"
        assert result["output"]["volume_mm3"] == pytest.approx(72000)
        assert jobs.current(changed) is None

def test_final_safe_revision_cannot_be_advanced():
    from cad_service.part_contract import update_occurrence_placement
    contract = load_part_contract()
    left = contract["occurrences"][0]
    left["revision"] = 2**53 - 1
    with pytest.raises(PartContractError, match="safe integer"):
        update_occurrence_placement(contract, left["instanceId"], left["placement"])
    assert left["revision"] == 2**53 - 1
