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


WASHER = {"kind": "fastener", "part": "washer", "size": "M3"}


def assert_invalid_component(response):
    assert response.status_code == 422, response.text[:200]
    detail = response.json()["detail"]
    assert detail["code"] == "INVALID_ENGINEERING_RESULT"
    assert detail["kind"] == "assembly_report"
    assert "item 0" in detail["reason"]


@pytest.mark.parametrize("fault", [
    {"center_of_mass_mm": [1100, 0, 0]}, {"volume_mm3": 1}, {"mass_kg": 80},
    {"geometry_representation": "surface"}, {"measurement_method": "unknown"},
    {"geometry_representation": None}, {"exact": 1}, {"density_kg_m3": 7000},
    {"volume_mm3": True}, {"mass_kg": float("nan")}, {"units": {}},
    {"frame": {}}, {"inertia_kg_m2": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]},
    None,
])
def test_component_rejection_precedes_reuse_and_publication(fault, tmp_path):
    store = DocumentStore(tmp_path)
    req = {"spec": ASSEMBLY, "density_kg_m3": 7500}
    with TestClient(main.app) as client, patch.object(main, "DOCUMENT_STORE", store):
        doc = client.post("/cad/documents", json={"name": "pair", **req}).raise_for_status().json()
        endpoint = f"/cad/documents/{doc['id']}/derived/recompute"
        body = {"kind": "bom", "expected_revision": 1, "result_id": "valid"}
        client.post(endpoint, json=body).raise_for_status()
        path = store._path(doc["id"])
        before = path.read_bytes()
        good = main._measure_spec(main.BoxSpec(**BOX), 7500)
        bad = None if fault is None else good | fault
        with patch.object(main, "_measure_spec", return_value=bad) as observe:
            assert_invalid_component(client.post("/cad/assembly-report", json=req))
            observe.assert_called_once()
            assert_invalid_component(client.post(endpoint, json=body | {"result_id": "invalid"}))
            assert observe.call_count == 2
        assert path.read_bytes() == before
        recovered = client.post("/cad/assembly-report", json=req).raise_for_status().json()
        assert recovered["total"]["volume_mm3"] == 72000
        assert recovered["total"]["mass_kg"] == pytest.approx(0.54, abs=1e-15)


@pytest.mark.parametrize("field", [
    "center_of_mass_mm", "volume_mm3", "surface_area_mm2", "inertia_kg_m2",
    "bounding_box_mm", "triangles", "watertight", "provenance",
])
def test_mesh_evidence_binds_to_occurrence_surface_even_with_exact_kernel(field):
    # This standard part always uses mesh integration. A plausible centroid
    # inside its AABB, or self-consistent mass on another volume, is insufficient.
    req = {"spec": {"kind": "assembly", "items": [{"spec": WASHER}]*2}, "density_kg_m3": 7500}
    produce = main._measure_spec
    def corrupt(spec, density):
        value = produce(spec, density)
        assert value["geometry_representation"] == "triangulated_solid"
        if field == "provenance":
            value.update(kernel="opencascade", geometry_representation="exact_brep",
                         measurement_method="OpenCascade_GProp", exact=True, brep_valid=True)
        elif field == "center_of_mass_mm":
            value[field][0] += 0.001
        elif field == "volume_mm3":
            value[field] *= 2
            value["mass_kg"] = round(value[field]*density*1e-9, 6)
        elif field == "surface_area_mm2":
            value[field] += 0.001
        elif field == "inertia_kg_m2":
            value[field] = [[float(i == j) for j in range(3)] for i in range(3)]
        elif field == "bounding_box_mm":
            value[field]["min"][0] -= 1
            value[field]["max"][0] += 1
            value[field]["size"][0] += 2
        elif field == "triangles":
            value[field] += 1
        else:
            value[field] = False
        return value

    with TestClient(main.app) as client, patch.object(main, "_measure_spec", side_effect=corrupt):
        assert_invalid_component(client.post("/cad/assembly-report", json=req))


def test_checked_mesh_reuse_tracks_density_and_keeps_sub_resolution_mass():
    import math
    items = [{"spec": WASHER, "x": i*10, "material_grade": grade, "density_kg_m3": density}
             for i, (grade, density) in enumerate([
                 ("A", 7500), ("B", 7500), ("C", 1), ("D", None), ("A", 7500)])]
    req = {"spec": {"kind": "assembly", "items": items}}
    volume = 32 * math.sin(2*math.pi/64) * (3.5**2 - 1.6**2) * 0.5
    with TestClient(main.app) as client, patch.object(main, "_measure_spec", wraps=main._measure_spec) as spy:
        report = client.post("/cad/assembly-report", json=req).raise_for_status().json()
        assert [c.args[1] for c in spy.call_args_list] == [7500, 1, None]
        assert len(report["bom"]) == 4
        assert report["total"]["volume_mm3"] == pytest.approx(5*volume, abs=1e-10)
        assert report["total"]["known_mass_kg"] == pytest.approx(volume*1e-9*22501, abs=1e-15)
        assert report["items"][2]["mass_kg"] == pytest.approx(volume*1e-9, abs=1e-18)
        assert report["total"]["mass_kg"] is None
        items[3]["density_kg_m3"] = 8000
        updated = client.post("/cad/assembly-report", json=req).raise_for_status().json()
        assert updated["total"]["mass_kg"] == pytest.approx(volume*1e-9*30501, abs=1e-15)
        assert [c.args[1] for c in spy.call_args_list[3:]] == [7500, 1, 8000]


def test_swapped_representation_rejected_at_report_and_registry_boundaries():
    # A legitimate assembly may use multiple methods, but its summary and
    # each per-item method have to agree with the recorded representations.
    spec = {"kind": "assembly", "items": [{"spec": BOX}, {"spec": WASHER, "x": 70}]}
    source = {**DOC, "spec": main.AssemblySpec.model_validate(spec).model_dump(mode="json")}
    request = {"spec": spec, "density_kg_m3": 7500}
    with TestClient(main.app) as client:
        valid = client.post("/cad/assembly-report", json=request).raise_for_status().json()
        registry = ResultRequestRegistry()
        old = registry.publish(source, registry.begin(source, "assembly_report"), valid)
        assert valid["geometry_representation"] == ("mixed" if main.STEP_CAPABLE else "triangulated_solid")
        for path, field, bad in [(None, "geometry_representation", "exact_brep"),
                                 (None, "measurement_method", "unknown"),
                                 (1, "geometry_representation", "exact_brep"),
                                 (1, "measurement_method", ["mesh_integration"])]:
            value = deepcopy(valid)
            (value if path is None else value["items"][path])[field] = bad
            with patch.object(main, "build_assembly_report", return_value=value):
                result = client.post("/cad/assembly-report", json=request)
                assert result.status_code == 422 and result.json()["detail"]["code"] == "INVALID_ENGINEERING_RESULT"
            with pytest.raises(ResultValidityError):
                registry.publish(source, registry.begin(source, "assembly_report"), value)
            historical = {**old, "value": value}
            historical.pop("value_sha256")
            assert result_stale_reason(source, historical) == "invalid_result_value"
