"""Assignment 015: editable plate, independent metrology and failure controls.

Run on a host with the CAD service pins and libGL. The exact tests are NOT
satisfied by the manifold fallback. Use the required-kernel gate in the report.
"""
import io
import math
import os

import numpy as np
import pytest
import trimesh
from fastapi.testclient import TestClient

from ai_service.cad_kernel import read_shape
from cad_service import main
from cad_service.documents import DocumentStore


exact = pytest.mark.skipif(main.cq is None, reason="OpenCascade required for plate metrology")


def test_required_exact_runtime():
    if os.environ.get("SZM_REQUIRE_EXACT") == "1":
        assert main.cq is not None and main.STEP_CAPABLE, "exact OpenCascade runtime required"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(tmp_path / "documents"))
    monkeypatch.setattr(main, "MESH_EXPORT_CACHE", main.BoundedExportCache())
    return TestClient(main.app)


def sketch(w=100, h=60, t=6, x=0, y=0):
    return {"kind": "sketch", "height": t,
            "points": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]}


def plate(diameter=9):
    # Intentionally serialize the consumer before its support.
    return {
        "kind": "plate", "extrusion": sketch(),
        "history": {"extrusion_id": "pad-7", "features": [
            {"kind": "hole", "id": "bore-A", "inputs": ["pad-7", "mid-4"],
             "diameter_mm": diameter, "extent": "through_all", "suppressed": False},
            {"kind": "center_datum", "id": "mid-4", "inputs": ["pad-7"]},
        ]},
    }


def create(client, spec):
    response = client.post("/cad/documents", json={"name": "Plate", "spec": spec, "density_kg_m3": 7850})
    assert response.status_code == 201, response.text
    return "/cad/documents/" + response.json()["id"]


def revise(client, url, spec, revision):
    response = client.put(url, json={"spec": spec, "expected_revision": revision})
    assert response.status_code == 200, response.text
    assert response.json()["revision"] == revision + 1
    for key in ("derived_measurements", "derived_mesh"):
        assert response.json()[key] == {"state": "invalidated_by_source_revision", "source_revision": None}
    return response.json()


def measure(client, url, revision):
    response = client.post(f"{url}/mass-properties?expected_revision={revision}")
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["source_revision"] == revision
    assert result["document_id"] == url.split("/")[-1]
    assert result["measurement_method"] == "OpenCascade_GProp"
    assert result["geometry_representation"] == "exact_brep"
    assert result["brep_valid"] and result["solid_count"] == 1
    return result


@exact
def test_edit_reopen_suppress_and_reselect(client, monkeypatch):
    url = create(client, sketch())
    assert measure(client, url, 1)["volume_mm3"] == 36000
    spec = plate()
    spec["extrusion"] = client.get(url).json()["spec"]
    doc = revise(client, url, spec, 1)
    assert [f["id"] for f in doc["feature_report"]["features"]] == ["pad-7", "mid-4", "bore-A"]
    first = measure(client, url, 2)
    loss = math.pi * 4.5 ** 2 * 6
    assert 36000 - first["volume_mm3"] == pytest.approx(loss, abs=1e-6)
    assert first["bore"]["center_mm"] == pytest.approx([50, 30, 3], abs=1e-6)
    assert first["bore"]["diameter_mm"] == pytest.approx(9, abs=1e-6)
    assert first["bore"]["face_ref"] == "bore-A/wall"
    old = client.post(f"{url}/mesh?expected_revision=2")
    assert old.status_code == 200
    assert client.get(url).json()["derived_measurements"] == {"state": "current", "source_revision": 2}

    spec["extrusion"] = sketch(120)
    revise(client, url, spec, 2)
    for product in ("mesh", "mass-properties"):
        assert client.post(f"{url}/{product}?expected_revision=2").status_code == 409
    assert client.put(url, json={"spec": plate(), "expected_revision": 2}).status_code == 409
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(main.DOCUMENT_STORE.root))
    saved = client.get(url).json()["spec"]
    assert saved["history"] == spec["history"]  # no baked center; IDs, dependencies and diameter survive
    wide = measure(client, url, 3)
    assert wide["volume_mm3"] == pytest.approx(43200 - loss, abs=1e-6)
    assert wide["bore"]["face_ref"] == first["bore"]["face_ref"]
    assert wide["bore"]["center_mm"] == pytest.approx([60, 30, 3], abs=1e-6)
    assert wide["bore"]["diameter_mm"] == pytest.approx(9, abs=1e-6)
    assert client.post(f"{url}/mesh?expected_revision=3").content != old.content

    hole = saved["history"]["features"][0]
    hole["suppressed"] = True
    revise(client, url, saved, 3)
    full = measure(client, url, 4)
    assert full["volume_mm3"] == pytest.approx(43200, abs=1e-6)
    assert full["bore"] is None
    assert full["feature_report"]["features"][-1]["status"] == "suppressed"
    hole.update(diameter_mm=11, suppressed=False)
    saved["extrusion"] = sketch(100, 60, 8)
    revise(client, url, saved, 4)
    changed = measure(client, url, 5)
    assert changed["volume_mm3"] == pytest.approx(48000 - math.pi * 5.5 ** 2 * 8, abs=1e-6)
    assert changed["bore"]["face_ref"] == first["bore"]["face_ref"]
    assert changed["bore"]["z_range_mm"] == pytest.approx([0, 8], abs=1e-6)
    assert changed["bore"]["diameter_mm"] == pytest.approx(11, abs=1e-6)


@exact
def test_deleted_support_blocks_every_product_until_repaired(client, monkeypatch):
    spec = plate()
    url = create(client, spec)
    before = measure(client, url, 1)
    assert client.post(f"{url}/mesh?expected_revision=1").status_code == 200  # prime cache
    datum = spec["history"]["features"].pop()
    broken = revise(client, url, spec, 1)
    report = broken["feature_report"]
    assert report["needs_repair"]
    assert report["features"][-1] == {
        "id": "bore-A", "kind": "hole", "inputs": ["pad-7", "mid-4"],
        "status": "needs_repair", "blocked_by": ["mid-4"],
    }
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(main.DOCUMENT_STORE.root))
    assert client.get(url).json()["feature_report"] == report
    assert client.get("/cad/documents").json()["documents"][0]["feature_report"] == report
    results = [client.post(f"{url}/{p}?expected_revision=2") for p in ("mesh", "mass-properties")]
    results += [client.post("/cad/export", json={"spec": spec, "format": fmt}) for fmt in ("step", "stl", "obj")]
    results += [client.post(f"/cad/{p}", json={"spec": spec}) for p in ("mass-properties", "section")]
    for response in results:
        assert response.status_code == 422
        assert response.json()["detail"] == {"code": "missing_feature_reference", **report}
    for key in ("derived_measurements", "derived_mesh"):
        assert client.get(url).json()[key]["source_revision"] is None
    spec["history"]["features"].append(datum)
    revise(client, url, spec, 2)
    assert measure(client, url, 3)["bore"] == before["bore"]


def test_upstream_missing_input_blocks_dependent(client):
    spec = plate()
    spec["history"]["features"][1]["inputs"] = ["deleted-extrusion"]
    doc = client.get(create(client, spec)).json()
    _, datum, hole = doc["feature_report"]["features"]
    assert datum["status"] == "needs_repair" and datum["blocked_by"] == ["deleted-extrusion"]
    assert hole["status"] == "skipped" and hole["blocked_by"] == ["mid-4"]


@pytest.mark.parametrize("patch", [
    {"diameter_mm": v} for v in (0, -2, 60, 61, "NaN", "Infinity", True)
] + [{"id": "mid-4"}, {"id": ""}, {"inputs": ["pad-7", "bore-A"]},
     {"inputs": ["mid-4", "pad-7"]}, {"extent": "blind"}, {"center": [0, 0]}])
def test_bad_hole_edit_does_not_replace_valid_definition(client, patch):
    url = create(client, plate())
    original = client.get(url).json()
    spec = plate()
    spec["history"]["features"][0].update(patch)
    response = client.put(url, json={"expected_revision": 1, "spec": spec})
    assert response.status_code == 422, response.text
    assert client.get(url).json() == original


def test_unsupported_profiles_rejected(client):
    for base in (sketch(t=0), {**sketch(), "points": [[0, 0], [5, 10], [2, 1]]},
                 {**sketch(), "holes": [{"center": [50, 30], "radius": 1}]}):
        response = client.post("/cad/mass-properties", json={"spec": {**plate(), "extrusion": base}})
        assert response.status_code == 422


def test_kernel_absence_does_not_fabricate_a_plate(client, monkeypatch):
    monkeypatch.setattr(main, "cq", None)
    monkeypatch.setattr(main, "STEP_CAPABLE", False)
    url = create(client, plate())
    for product in ("mesh", "mass-properties"):
        result = client.post(f"{url}/{product}?expected_revision=1")
        assert result.status_code == 503 and "OpenCascade" in result.json()["detail"]
    assert client.get(url).json()["derived_measurements"]["source_revision"] is None


@exact
def test_measurements_recheck_revision_after_kernel_run(client, monkeypatch):
    url = create(client, plate())
    real_measure = main.mass_properties_route

    def edit_while_measuring(request):
        result = real_measure(request)
        main.DOCUMENT_STORE.update(url.split("/")[-1], 1, spec=plate(11))
        return result

    monkeypatch.setattr(main, "mass_properties_route", edit_while_measuring)
    assert client.post(f"{url}/mass-properties?expected_revision=1").status_code == 409
    assert client.get(url).json()["derived_measurements"]["source_revision"] is None


@exact
@pytest.mark.parametrize("w,h,t,d,x,y", [
    (100, 60, 6, 9, 0, 0), (120, 60, 6, 9, 0, 0),
    # Same dimensions, diameter and XY center as b823e123's plate fixture.
    (60, 40, 10, 8, -20, -10), (60, 40, 20, 8, -20, -10),
    (73.25, 88.5, 12.75, 13.5, -40.5, 4.75),
])
def test_exported_bore_metrology(client, tmp_path, w, h, t, d, x, y):
    """Measure files without using Forge's mass, centroid, bounds or bore report."""
    spec = plate(d)
    spec["extrusion"] = sketch(w, h, t, x, y)
    expected_cut = math.pi * (d / 2) ** 2 * t
    expected_center = [x + w / 2, y + h / 2]
    expected_volume = w * h * t - expected_cut

    # Bridge STEP re-reader shares OCCT; check both circle edges, not just net volume.
    step = client.post("/cad/export", json={"spec": spec, "format": "step"})
    assert step.status_code == 200
    path = tmp_path / "plate.step"
    path.write_bytes(step.content)
    shape = read_shape(str(path))
    assert shape.isValid() and len(shape.Solids()) == 1
    assert shape.Volume() == pytest.approx(expected_volume, abs=1e-6)
    circles = [edge for edge in shape.Edges() if edge.geomType() == "CIRCLE"]
    assert len(circles) == 2
    for edge, z in zip(sorted(circles, key=lambda e: e.arcCenter().z), [0, t]):
        assert edge.arcCenter().toTuple() == pytest.approx([*expected_center, z], abs=1e-6)
        assert edge.radius() * 2 == pytest.approx(d, abs=1e-6)

    # Independent of OCCT: integrate the triangles and fit each rim from STL vertices.
    stl = client.post("/cad/export", json={"spec": spec, "format": "stl"})
    assert stl.status_code == 200
    mesh = trimesh.load_mesh(io.BytesIO(stl.content), file_type="stl")
    assert mesh.is_volume
    assert mesh.volume == pytest.approx(expected_volume, abs=expected_cut * 5e-4)
    vx, vy, vz = mesh.vertices.T
    interior = (vx > x) & (vx < x + w) & (vy > y) & (vy < y + h)
    for z in (0, t):
        rim = mesh.vertices[interior & (vz == z), :2]
        assert len(rim) > 12
        # 2 a x + 2 b y + c = x² + y², with r² = c + a² + b².
        matrix = np.column_stack([2 * rim, np.ones(len(rim))])
        a, b, c = np.linalg.lstsq(matrix, np.sum(rim ** 2, axis=1), rcond=None)[0]
        diameter = 2 * math.sqrt(c + a ** 2 + b ** 2)
        assert [a, b, diameter] == pytest.approx([*expected_center, d], abs=1e-5)
    print(f"{w}x{h}x{t}: STEP {shape.Volume():.9f}, STL {mesh.volume:.9f} mm³; "
          f"STL center ({a:.8f}, {b:.8f}), D {diameter:.8f} mm")
