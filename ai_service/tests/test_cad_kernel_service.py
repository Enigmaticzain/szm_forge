"""HTTP contract of the CAD kernel service and the AI bridge CAD routes.

Uses FastAPI's TestClient (no network). Verifies exact results, explicit
unavailable responses (503) and error codes rather than success-shaped payloads.
"""

from __future__ import annotations

import math

import pytest

from cad_kernel_support import FIXTURE_DIR, REPO_ROOT, assert_close, require_kernel

require_kernel()

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

import cad_service.main as cad_service  # noqa: E402
from cad_kernel import occt  # noqa: E402

client = TestClient(cad_service.app)


def test_health_reports_kernel_identity():
    response = client.get("/cad/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["kernel"] == "opencascade"
    assert payload["step_capable"] is True
    assert payload["brep"] is True
    assert payload["kernel_version"]
    assert "LGPL" in payload["license"]


def test_info_exposes_capabilities_and_units():
    payload = client.get("/cad/kernel/info").json()
    assert payload["available"] is True
    assert payload["units"]["length"] == "mm"
    assert payload["capabilities"]["step_write"] is True
    assert "extrude" in payload["supported_features"]


def test_mass_properties_spec_is_exact():
    response = client.post("/cad/mass-properties", json={
        "spec": {"kind": "box", "length": 20, "width": 10, "height": 5},
        "density_kg_m3": 2700,
    })
    assert response.status_code == 200
    payload = response.json()
    assert_close(payload["volume_mm3"], 1000.0, rel=1e-12, label="box volume")
    assert_close(payload["surface_area_mm2"], 2 * (200 + 100 + 50), rel=1e-12)
    assert payload["kernel"] == "opencascade"
    assert payload["units"]["volume"] == "mm^3"
    assert_close(payload["mass_kg"], 1000.0 * 1e-9 * 2700.0, rel=1e-9)


def test_tube_and_boolean_specs():
    tube = client.post("/cad/mass-properties", json={
        "spec": {"kind": "tube", "outer_radius": 8, "inner_radius": 4, "height": 10}
    }).json()
    assert_close(tube["volume_mm3"], math.pi * (64 - 16) * 10, rel=1e-9, label="tube volume")

    boolean = client.post("/cad/mass-properties", json={
        "spec": {
            "kind": "boolean", "op": "cut",
            "a": {"kind": "box", "length": 20, "width": 20, "height": 20},
            "b": {"kind": "cylinder", "radius": 5, "height": 20},
        }
    }).json()
    # both start at the origin: a quarter of the cylinder is inside the box
    assert_close(boolean["volume_mm3"], 8000 - math.pi * 25 * 20 / 4, rel=1e-9)


def test_invalid_geometry_is_422_with_diagnostics():
    response = client.post("/cad/mass-properties", json={
        "spec": {"kind": "tube", "outer_radius": 4, "inner_radius": 8, "height": 10}
    })
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "geometry_failure"


def test_sketch_spec_with_open_polygon_is_422():
    response = client.post("/cad/mass-properties", json={
        "spec": {"kind": "sketch", "points": [[0, 0], [10, 0]], "height": 5}
    })
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_profile"


def test_step_export_is_real_step_file():
    response = client.post("/cad/export", json={
        "spec": {"kind": "cylinder", "radius": 5, "height": 20}, "format": "step"
    })
    assert response.status_code == 200
    assert response.content.startswith(b"ISO-10303-21")
    assert response.headers["x-szm-kernel"].startswith("opencascade")


def test_stl_export_contains_triangles():
    response = client.post("/cad/export", json={
        "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}, "format": "stl"
    })
    assert response.status_code == 200
    count = int.from_bytes(response.content[80:84], "little")
    assert count > 0


def test_unsupported_export_format_is_501():
    response = client.post("/cad/export", json={
        "spec": {"kind": "box"}, "format": "obj"
    })
    assert response.status_code == 501
    assert "not implemented" in response.json()["detail"]


def test_tessellation_endpoint_returns_face_attribution():
    payload = client.post("/cad/tessellate", json={
        "spec": {"kind": "box", "length": 10, "width": 20, "height": 30}
    }).json()
    assert payload["triangle_count"] == 12
    assert len(payload["face_groups"]) == 6
    assert payload["quality"]["mesh_volume_relative_error"] < 1e-12


def test_validate_endpoint_reports_topology():
    payload = client.post("/cad/validate", json={
        "spec": {"kind": "sphere", "radius": 5}
    }).json()
    assert payload["valid"] is True
    assert payload["topology"]["free_edges"] == 0


def test_document_workflow_end_to_end():
    created = client.post("/cad/kernel/documents", json={"name": "bracket"}).json()
    document_id = created["document_id"]

    plate = client.post(f"/cad/kernel/documents/{document_id}/features", json={
        "kind": "box", "params": {"dx": 60, "dy": 40, "dz": 10}, "name": "Plate"
    }).json()
    feature_id = plate["feature"]["id"]
    assert plate["recompute"]["status"] == "ok"

    hole = client.post(f"/cad/kernel/documents/{document_id}/features", json={
        "kind": "hole", "params": {"center": [10, 10, 0], "radius": 4}, "inputs": [feature_id]
    }).json()
    hole_id = hole["feature"]["id"]

    properties_response = client.get(
        f"/cad/kernel/documents/{document_id}/features/{hole_id}/properties"
    ).json()
    assert_close(properties_response["volume_mm3"], 60 * 40 * 10 - math.pi * 16 * 10, rel=1e-9)

    mesh = client.get(f"/cad/kernel/documents/{document_id}/features/{hole_id}/mesh").json()
    assert mesh["triangle_count"] > 0
    assert mesh["quality"]["mesh_volume_relative_error"] < 1e-3

    topology = client.get(
        f"/cad/kernel/documents/{document_id}/features/{hole_id}/topology"
    ).json()
    assert topology["validity"]["valid"] is True

    edited = client.patch(f"/cad/kernel/documents/{document_id}/features/{feature_id}",
                          json={"params": {"dz": 20.0}}).json()
    assert edited["recompute"]["status"] == "ok"

    exported = client.post(f"/cad/kernel/documents/{document_id}/export",
                           json={"format": "step"}).json()
    assert exported["declaration"]["feature_history"].startswith("flattened")
    with open(exported["path"], "rb") as handle:
        assert handle.read(12) == b"ISO-10303-21"

    saved = client.get(f"/cad/kernel/documents/{document_id}/save").json()
    reopened = client.post("/cad/kernel/documents", json=saved).json()
    assert reopened["document"]["name"] == "bracket"
    recomputed = client.post(f"/cad/kernel/documents/{reopened['document_id']}/recompute").json()
    assert recomputed["status"] == "ok"


def test_import_endpoint_uses_fixture():
    response = client.post("/cad/kernel/import", json={
        "path": str(FIXTURE_DIR / "plate_with_hole.step"), "tessellate": True
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["topology"]["solids"] == 1
    assert payload["mesh"]["triangle_count"] > 0
    assert payload["mass_properties"]["volume_mm3"] > 0


def test_import_missing_file_is_422_with_code():
    response = client.post("/cad/kernel/import", json={"path": "/tmp/does-not-exist.step"})
    assert response.status_code == 422
    assert response.json()["code"] == "exchange_failure"


def test_sketch_solve_endpoint():
    sketch = {
        "points": {"p1": {"id": "p1", "x": 0, "y": 0}, "p2": {"id": "p2", "x": 40, "y": 0},
                   "p3": {"id": "p3", "x": 40, "y": 20}, "p4": {"id": "p4", "x": 0, "y": 20}},
        "entities": [
            {"id": "l1", "kind": "line", "points": ["p1", "p2"]},
            {"id": "l2", "kind": "line", "points": ["p2", "p3"]},
            {"id": "l3", "kind": "line", "points": ["p3", "p4"]},
            {"id": "l4", "kind": "line", "points": ["p4", "p1"]},
        ],
        "constraints": [
            {"id": "k1", "kind": "horizontal", "refs": ["l1"]},
            {"id": "k2", "kind": "vertical", "refs": ["l2"]},
            {"id": "k3", "kind": "horizontal", "refs": ["l3"]},
            {"id": "k4", "kind": "vertical", "refs": ["l4"]},
            {"id": "k5", "kind": "distance", "refs": ["p1", "p2"], "value": 40},
            {"id": "k6", "kind": "distance", "refs": ["p2", "p3"], "value": 20},
            {"id": "k7", "kind": "fix", "refs": ["p1"]},
        ],
        "parameters": {"p1.x": 0, "p1.y": 0, "p2.x": 40, "p2.y": 0, "p3.x": 40, "p3.y": 20,
                       "p4.x": 0, "p4.y": 20},
        "anchors": {"p1": [0, 0]},
    }
    response = client.post("/cad/kernel/sketch/solve", json={"sketch": sketch, "build_face": True})
    assert response.status_code == 200
    payload = response.json()
    assert payload["solution"]["status"] == "fully_constrained"
    assert_close(payload["face_area_mm2"], 800.0, rel=1e-9)


def test_kernel_unavailable_paths_are_503(monkeypatch):
    """When the kernel disappears the service must say so, not fabricate."""

    monkeypatch.setattr(cad_service, "STEP_CAPABLE", False)
    response = client.post("/cad/mass-properties", json={"spec": {"kind": "box"}})
    assert response.status_code == 503
    assert response.json()["code"] == "kernel_unavailable"
    assert response.json()["diagnostics"]

    export = client.post("/cad/export", json={"spec": {"kind": "box"}, "format": "step"})
    assert export.status_code == 503
