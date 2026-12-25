"""Reject inconsistent CAD measurements even when a producer exits successfully."""
from copy import deepcopy
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.result_validity import ResultRequestRegistry, ResultValidityError, result_stale_reason

BOX = {"kind": "box", "length": 100, "width": 60, "height": 6}
DOC = {"id": "plate", "revision": 1, "spec": BOX, "unit": "mm", "density_kg_m3": 7500}
ASSEMBLY = {"kind": "assembly", "items": [{"spec": BOX, "x": -60}, {"spec": BOX, "x": 60}]}


@pytest.mark.parametrize(("kind", "good", "bad"), [
    ("volume", {"volume_mm3": 36000}, {"volume_mm3": 1}),
    ("mass", {"mass_kg": 0.27}, {"mass_kg": 80}),
    ("bounds", {"min_mm": [-50,-30,-3], "max_mm": [50,30,3]}, {"size_mm": [1,60,6]}),
    ("envelope", {"min_mm": [-50,-30,-3], "max_mm": [50,30,3]}, {"center_mm": [1,0,0]}),
    ("bounds", {"min_mm": [-50,-30,-3], "max_mm": [50,30,3]}, {"diagonal_mm": 0}),
])
def test_scalar_consistency_at_both_boundaries(kind, good, bad):
    registry = ResultRequestRegistry()
    record = registry.publish(DOC, registry.begin(DOC, kind), good)
    record.pop("value_sha256")
    wrong = {**good, **bad}
    with pytest.raises(ResultValidityError):
        registry.publish(DOC, registry.begin(DOC, kind), wrong)
    assert result_stale_reason(DOC, {**record, "value": wrong}) == "invalid_result_value"


def test_injected_mass_properties():
    with TestClient(main.app) as client:
        payload = {"spec": BOX, "density_kg_m3": 7500}
        good = client.post("/cad/mass-properties", json=payload).raise_for_status().json()
        for patch_value in (
            {"volume_mm3": 1}, {"mass_kg": 80}, {"center_of_mass_mm": [1000, 0, 0]},
            {"surface_area_mm2": 1}, {"bounding_box_mm": {"min": [-1,-1,-1], "max": [1,1,1]}},
            {"inertia_kg_m2": [[1,0,0],[0,1,0],[0,0,5]]},
            {"inertia_kg_m2": [[1,0,1],[0,1,0],[0,0,1]]},
            {"inertia_kg_m2": [[-1,0,0],[0,1,0],[0,0,1]]},
            {"units": {**good["units"], "mass": "lb"}}, {"measurement_method": "unknown"},
        ):
            with patch.object(main, "_measure_spec", return_value={**good, **patch_value}):
                result = client.post("/cad/mass-properties", json=payload)
                assert result.status_code == 422, patch_value


def test_assembly_reconciles_positions_inertia_and_rows():
    with TestClient(main.app) as client:
        request = {"spec": ASSEMBLY, "density_kg_m3": 7500}
        report = client.post("/cad/assembly-report", json=request).raise_for_status().json()
        for field, bad in [("center_of_mass_mm", [10,0,0]),
                           ("inertia_kg_m2", [[1,0,0],[0,1,0],[0,0,1]]),
                           ("bbox_max_mm", [50,30,3]), ("bbox_size_mm", [100,60,6])]:
            altered = deepcopy(report)
            altered["system"][field] = bad
            with patch.object(main, "build_assembly_report", return_value=altered):
                assert client.post("/cad/assembly-report", json=request).status_code == 422, field
        for field, bad in [("mass_kg", 80), ("volume_mm3", 1), ("bom_row_id", "missing"),
                           ("occurrence_id", report["items"][1]["occurrence_id"])]:
            altered = deepcopy(report)
            altered["items"][0][field] = bad
            with patch.object(main, "build_assembly_report", return_value=altered):
                assert client.post("/cad/assembly-report", json=request).status_code == 422, field


def test_assembly_revision_rechecked_after_measurement(tmp_path):
    store = DocumentStore(tmp_path)
    with patch.object(main, "DOCUMENT_STORE", store), TestClient(main.app) as client:
        doc = client.post("/cad/documents", json={"name": "plate", "spec": ASSEMBLY}).json()
        request = {"document_id": doc["id"], "expected_revision": 1}
        original = main.build_assembly_report
        def late(*args, **kwargs):
            result = original(*args, **kwargs)
            client.put("/cad/documents/" + doc["id"], json={
                "expected_revision": 1, "density_kg_m3": 7500}).raise_for_status()
            return result
        with patch.object(main, "build_assembly_report", side_effect=late):
            assert client.post("/cad/assembly-report", json=request).status_code == 409


def test_contact_registry_checks_pairs_units_and_partial_diagnostics():
    with TestClient(main.app) as client:
        source = {**DOC, "spec": ASSEMBLY}
        report = client.post("/cad/assembly-clash", json={"spec": ASSEMBLY}).raise_for_status().json()
        registry = ResultRequestRegistry()
        assert report["complete"] and report["pairs_tested"] == 1
        registry.publish(source, registry.begin(source, "contact"), report)
        for patch_value in ({"clash_count": 5}, {"errors": [{"error":"missing"}]},
                            {"units": {"length": "m", "volume": "mm³"}}):
            with pytest.raises(ResultValidityError):
                registry.publish(source, registry.begin(source, "contact"), {**report, **patch_value})


def test_summary_on_disk_rechecks_measurement(tmp_path):
    store = DocumentStore(tmp_path)
    with patch.object(main, "DOCUMENT_STORE", store), TestClient(main.app) as client:
        doc = client.post("/cad/documents", json={"name": "plate", "spec": BOX, "density_kg_m3": 7500}).json()
        result = client.post(f"/cad/documents/{doc['id']}/mass-properties?expected_revision=1")
        record = result.raise_for_status().json()["measurement"]
        before = store._path(doc["id"]).read_bytes()
        with patch.object(main, "_measure_spec", return_value={**record, "mass_kg": 80}):
            assert client.post(f"/cad/documents/{doc['id']}/mass-properties?expected_revision=1").status_code == 422
        assert store._path(doc["id"]).read_bytes() == before
        import json
        payload = json.loads(before)
        payload["derived_results"]["summary"]["mass_kg"] = 80
        store._path(doc["id"]).write_text(json.dumps(payload))
        historical = DocumentStore(tmp_path).get(doc["id"])["derived_results"]
        assert historical["state"] == "stale" and historical["summary"]["mass_kg"] == 80


def test_repeated_labels_do_not_authorize_ambiguous_overrides():
    with TestClient(main.app) as client:
        item = {"label": "copy", "spec": BOX}
        spec = {"kind": "assembly", "items": [item, item]}
        for bad in ([{"label": "copy", "density_kg_m3": 7500}],
                    [{"index": 0, "density_kg_m3": 7500}]*2,
                    [{"index": 99, "density_kg_m3": 7500}],
                    [{"index": 0, "density_kg_m3": True}]):
            result = client.post("/cad/assembly-report", json={"spec": spec, "item_densities": bad})
            assert result.status_code == 422


def test_obsolete_gear_measurement_summary_is_stale(tmp_path):
    import json
    store = DocumentStore(tmp_path)
    with patch.object(main, "DOCUMENT_STORE", store), TestClient(main.app) as client:
        doc = client.post("/cad/documents", json={
            "name": "gear", "spec": {"kind": "gear", "teeth": 20}
        }).raise_for_status().json()
        client.post(f"/cad/documents/{doc['id']}/mass-properties?expected_revision=1").raise_for_status()
        path = store._path(doc["id"])
        saved = json.loads(path.read_text())
        assert DocumentStore(tmp_path).get(doc["id"])["derived_results"]["state"] == "current"
        saved["derived_results"].pop("fingerprints", None)
        path.write_text(json.dumps(saved))
        restored = DocumentStore(tmp_path).get(doc["id"])["derived_results"]
        assert restored["state"] == "stale"
        assert restored["summary"] == saved["derived_results"]["summary"]


def test_inconsistent_component_evidence_cannot_be_aggregated():
    with TestClient(main.app) as client:
        req = {"spec": ASSEMBLY, "density_kg_m3": 7500}
        plate = main._measure_spec(main.BoxSpec(**BOX), 7500)
        for bad in ({"center_of_mass_mm": [1100, 0, 0]}, {"volume_mm3": 1}, {"mass_kg": 80}):
            with patch.object(main, "_measure_spec", return_value={**plate, **bad}):
                assert client.post("/cad/assembly-report", json=req).status_code == 422, bad


def test_report_must_match_source_placements_and_units():
    with TestClient(main.app) as client:
        req = {"spec": ASSEMBLY, "density_kg_m3": 7500}
        report = client.post("/cad/assembly-report", json=req).raise_for_status().json()
        for section, field, value in [("frame", "units", "m"), ("items", "occurrence_id", "foreign"),
                                      ("items", "world_matrix", report["items"][1]["world_matrix"])]:
            wrong = deepcopy(report)
            target = wrong["items"][0] if section == "items" else wrong[section]
            target[field] = value
            with patch.object(main, "build_assembly_report", return_value=wrong):
                assert client.post("/cad/assembly-report", json=req).status_code == 422, field


@pytest.mark.parametrize("change", [
    {"unit": "m"}, {"coordinate_frame": "world"}, {"revision": True},
    {"requiredExtension": "v2"}, {"schema_version": 0.5}, {"density_kg_m3": -1},
])
def test_legacy_cad_read_never_reinterprets_or_drops_authored_input(tmp_path, change):
    import json
    from pathlib import Path
    from cad_service.documents import DocumentError

    fixture = Path(__file__).parent / "fixtures/document_revisions/schema0-prototype.json"
    source = json.loads(fixture.read_text()) | change
    path = tmp_path / (source["id"] + ".json")
    path.write_text(json.dumps(source))
    before = path.read_bytes()
    with pytest.raises(DocumentError):
        DocumentStore(tmp_path).get(source["id"])
    assert path.read_bytes() == before


def test_direct_store_never_writes_an_unreadable_density(tmp_path):
    from cad_service.documents import DocumentError
    store = DocumentStore(tmp_path)
    doc = store.create("plate", BOX)
    original = store._path(doc["id"]).read_bytes()
    for invalid in (True, 0, -1, "8000", float("inf")):
        with pytest.raises(DocumentError):
            store.create("corrupt", BOX, density_kg_m3=invalid)
        with pytest.raises(DocumentError):
            store.update(doc["id"], 1, density_kg_m3=invalid)
        assert store._path(doc["id"]).read_bytes() == original


@pytest.mark.parametrize("fault", ["incomplete", "wrong_pair", "false_gap", "wrong_revision"])
def test_contact_must_reconcile_its_authoritative_response_and_source(fault):
    source = {**DOC, "spec": ASSEMBLY}
    with TestClient(main.app) as client:
        value = client.post("/cad/assembly-clash", json={"spec": ASSEMBLY, "revision": 1}).raise_for_status().json()
    row, = value["near_contacts"]
    assert row["clearance_mm"] == pytest.approx(20)
    if fault == "incomplete":
        value["complete"] = False
    elif fault == "wrong_pair":
        row["occurrence_id_i"] = "foreign"
    elif fault == "false_gap":
        row.update(distance_mm=10, clearance_mm=10, min_gap_mm=10)
    else:
        row["revision"] = 2
    registry = ResultRequestRegistry()
    with pytest.raises(ResultValidityError):
        registry.publish(source, registry.begin(source, "contact"), value)
