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
