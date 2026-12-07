"""HTTP contract tests for /cad/mesh (real Gmsh when available)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import external_engine_bridge as bridge

try:  # gmsh is optional at runtime
    import cad_mesher
    _HAS_GMSH = cad_mesher.gmsh_available()
except Exception:  # pragma: no cover - environment dependent
    _HAS_GMSH = False

pytestmark = pytest.mark.skipif(not _HAS_GMSH, reason="Gmsh/OpenCASCADE not importable")


@pytest.fixture()
def client():
    return TestClient(bridge.app)


def test_box_mesh_returns_solver_ready_contract(client):
    response = client.post("/cad/mesh", json={
        "shape": "box",
        "length_m": 0.10, "width_m": 0.05, "height_m": 0.02,
        "max_element_size_m": 0.01,
        "force_n": 1000.0,
    })
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["engine_used"].startswith("Gmsh ")
    assert payload["kernel"] == "OpenCASCADE"
    mesh = payload["mesh"]
    metadata = payload["metadata"]
    assert metadata["node_count"] == len(mesh["nodes"])
    assert metadata["element_count"] == len(mesh["elements"])
    assert metadata["relative_volume_error"] < 1e-2
    assert mesh["boundary_conditions"] and mesh["loads"]
    total = [sum(load["force_n"][i] for load in mesh["loads"]) for i in range(3)]
    assert total[2] == pytest.approx(-1000.0, rel=1e-9)


def test_mesh_feeds_the_fea_endpoint(client):
    meshed = client.post("/cad/mesh", json={
        "shape": "box", "max_element_size_m": 0.02, "force_n": 500.0,
    })
    assert meshed.status_code == 200, meshed.text
    mesh = meshed.json()["mesh"]

    fea = client.post("/simulation/fea/run", json={
        "component_id": 42,
        "mesh": {
            "nodes": mesh["nodes"],
            "elements": mesh["elements"],
            "boundary_conditions": mesh["boundary_conditions"],
            "loads": mesh["loads"],
        },
    })
    # Without a real ccx installation the endpoint must say so (503) instead of
    # returning an analytical estimate dressed up as a solver result.
    assert fea.status_code in (200, 503)
    if fea.status_code == 503:
        assert "not installed" in fea.json()["detail"]
    else:  # pragma: no cover - only when a real CalculiX is installed
        body = fea.json()
        assert body["status"] == "success"
        assert body["mesh_source"] == "client_mesh"
        assert len(body["node_positions_m"]) == len(mesh["nodes"])


def test_invalid_mesh_requests_are_422(client):
    bad_size = client.post("/cad/mesh", json={"shape": "box", "max_element_size_m": -1.0})
    assert bad_size.status_code == 422

    missing_step = client.post("/cad/mesh", json={"shape": "step"})
    assert missing_step.status_code == 422

    zero_direction = client.post("/cad/mesh", json={"shape": "box", "force_direction": [0, 0, 0]})
    assert zero_direction.status_code == 422

    overlap = client.post("/cad/mesh", json={
        "shape": "box",
        "fixed_axis": "x", "fixed_side": "max",
        "loaded_axis": "x", "loaded_side": "max",
    })
    assert overlap.status_code == 422
    assert "overlap" in overlap.json()["detail"]

    unknown_shape = client.post("/cad/mesh", json={"shape": "torus"})
    assert unknown_shape.status_code == 422
