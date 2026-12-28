"""3.001: datum-referenced plate hole on the receiver's extrusion feature.

Adapted from #37's ``tests/test_cad_plate_hole.py`` (a9474cdc, assignment
015) to the receiver (PR #49) history contract:

* the plate wraps the receiver's ``ExtrusionSpec`` (its ``feature_id`` is the
  history root) instead of a raw sketch;
* ``feature_report`` is a computed, never-persisted view attached to document
  responses (``GET``/``PUT``/``POST``/``list``), not a stored field;
* the document store is schema v3 (``derived_results``), not the fork's
  ``derived_measurements``;
* a definition whose datum was deleted is *saved* (needs_repair) and every
  derived product refuses to build until the reference is restored — the bad
  write never replaces the last valid solid, it just stops producing one;
* without the exact kernel no plate solid is fabricated: mesh path raises
  503 with "OpenCascade", the document route reports 422 containing
  "OpenCascade", and nothing is stamped current.

Run on a host with the CAD service pins and libGL. The exact tests are NOT
satisfied by the manifold fallback. SZM_REQUIRE_EXACT=1 makes the
exact-runtime gate hard (the plate-extrusion CI workflow sets it).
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

# Fixed stable IDs keep the fixture diffable; the extrusion feature_id must be a
# UUID on the receiver, so it differs from #37's hand-authored "pad-7".
FEATURE_ID = "11111111-2222-3333-4444-555555555555"
SKETCH_SOURCE_ID = "99999999-8888-7777-6666-888888888888"


def test_required_exact_runtime():
    if os.environ.get("SZM_REQUIRE_EXACT") == "1":
        assert main.cq is not None and main.STEP_CAPABLE, "exact OpenCascade runtime required"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(tmp_path / "documents"))
    monkeypatch.setattr(main, "MESH_EXPORT_CACHE", main.BoundedExportCache())
    return TestClient(main.app)


def sketch(w=100, h=60, t=6, x=0, y=0):
    return {"kind": "sketch", "points": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]],
            "height": t, "closed": True, "holes": []}


def extrusion(w=100, h=60, t=6, x=0, y=0, *, feature_id=FEATURE_ID,
              thickness=None, direction="positive", suppressed=False):
    return {"kind": "extrusion", "feature_id": feature_id,
            "sketch_ref": {"document_id": SKETCH_SOURCE_ID, "revision": 1},
            "profile": sketch(w, h, t, x, y),
            "thickness": t if thickness is None else thickness,
            "direction": direction, "suppressed": suppressed}


def plate(diameter=9, *, feature_id=FEATURE_ID, **extrusion_kwargs):
    # Intentionally serialize the consumer (hole) before its support (datum).
    return {"kind": "plate", "extrusion": extrusion(feature_id=feature_id, **extrusion_kwargs),
            "history": {"extrusion_id": feature_id, "features": [
                {"kind": "hole", "id": "bore-A", "inputs": [feature_id, "mid-4"],
                 "diameter_mm": diameter, "extent": "through_all", "suppressed": False},
                {"kind": "center_datum", "id": "mid-4", "inputs": [feature_id]},
            ]}}


def resize(plate_spec, w, h):
    profile = plate_spec["extrusion"]["profile"]
    x0, y0 = profile["points"][0]
    profile["points"] = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]]
    return plate_spec


def create(client, spec, density_kg_m3=7850):
    response = client.post("/cad/documents", json={"name": "Plate", "spec": spec,
                                                "density_kg_m3": density_kg_m3})
    assert response.status_code == 201, response.text
    return "/cad/documents/" + response.json()["id"]


def revise(client, url, spec, revision):
    response = client.put(url, json={"spec": spec, "expected_revision": revision})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revision"] == revision + 1
    assert body["derived_results"] == {"state": "invalidated_by_source_revision",
                                        "source_revision": None,
                                        "authority": "derived_measurement"}
    return body


def measure(client, url, revision):
    response = client.post(f"{url}/mass-properties?expected_revision={revision}")
    assert response.status_code == 200, response.text
    assert response.headers.get("X-SZM-Measurement-Authority") == "derived"
    result = response.json()
    assert result["source_revision"] == revision
    assert result["document_id"] == url.split("/")[-1]
    assert result["derived_results"]["state"] == "current"
    assert result["measurement"]["measurement_method"] == "OpenCascade_GProp"
    assert result["measurement"]["geometry_representation"] == "exact_brep"
    assert result["measurement"]["brep_valid"] and result["measurement"]["solid_count"] == 1
    return result["measurement"]


@exact
def test_drill_extrusion_via_service_flow(client):
    """The documented path: sketch document -> extrusion feature -> plate history."""
    response = client.post("/cad/documents", json={"name": "Sketch", "spec": sketch(),
                                                "density_kg_m3": 7850})
    assert response.status_code == 201, response.text
    url = "/cad/documents/" + response.json()["id"]
    response = client.post(f"{url}/extrusion", json={"expected_revision": 1, "thickness": 6})
    assert response.status_code == 200, response.text
    extrusion_spec = response.json()["document"]["spec"]
    assert extrusion_spec["kind"] == "extrusion"
    feature_id = extrusion_spec["feature_id"]
    plate_spec = {
        "kind": "plate",
        "extrusion": extrusion_spec,
        "history": {"extrusion_id": feature_id, "features": [
            {"kind": "hole", "id": "bore-A", "inputs": [feature_id, "mid-4"],
             "diameter_mm": 9, "extent": "through_all", "suppressed": False},
            {"kind": "center_datum", "id": "mid-4", "inputs": [feature_id]},
        ]},
    }
    drilled = revise(client, url, plate_spec, 2)
    assert drilled["feature_report"]["needs_repair"] is False
    assert [f["id"] for f in drilled["feature_report"]["features"]] == [feature_id, "mid-4", "bore-A"]
    body = measure(client, url, 3)
    assert 36000 - body["volume_mm3"] == pytest.approx(math.pi * 4.5 ** 2 * 6, abs=1e-6)
    assert body["bore"]["face_ref"] == "bore-A/wall"
    assert body["bore"]["diameter_mm"] == pytest.approx(9, abs=1e-6)


@exact
def test_edit_reopen_suppress_and_reselect(client, monkeypatch):
    url = create(client, plate())
    assert measure(client, url, 1)["volume_mm3"] == pytest.approx(36000 - math.pi * 4.5 ** 2 * 6, abs=1e-6)
    loss = math.pi * 4.5 ** 2 * 6
    assert measure(client, url, 1)["bore"]["center_mm"] == pytest.approx([50, 30, 3], abs=1e-6)
    old = client.post(f"{url}/mesh?expected_revision=1")
    assert old.status_code == 200
    assert client.get(url).json()["derived_results"]["state"] == "current"

    wide_spec = resize(plate(), 120, 60)
    doc = revise(client, url, wide_spec, 1)
    assert [f["id"] for f in doc["feature_report"]["features"]] == [FEATURE_ID, "mid-4", "bore-A"]
    for product in ("mesh", "mass-properties"):
        assert client.post(f"{url}/{product}?expected_revision=1").status_code == 409
    assert client.put(url, json={"spec": plate(), "expected_revision": 1}).status_code == 409
    # Reopen from disk: no baked center; IDs, dependencies and diameter survive.
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(main.DOCUMENT_STORE.root))
    saved = client.get(url).json()["spec"]
    assert saved["history"] == wide_spec["history"]
    wide = measure(client, url, 2)
    assert wide["volume_mm3"] == pytest.approx(120 * 60 * 6 - loss, abs=1e-6)
    assert wide["bore"]["face_ref"] == "bore-A/wall"
    assert wide["bore"]["center_mm"] == pytest.approx([60, 30, 3], abs=1e-6)
    assert wide["bore"]["diameter_mm"] == pytest.approx(9, abs=1e-6)
    assert client.post(f"{url}/mesh?expected_revision=2").content != old.content

    saved["history"]["features"][0]["suppressed"] = True
    doc = revise(client, url, saved, 2)
    assert doc["feature_report"]["features"][-1]["status"] == "suppressed"
    full = measure(client, url, 3)
    assert full["volume_mm3"] == pytest.approx(120 * 60 * 6, abs=1e-6)
    assert full["bore"] is None

    saved["history"]["features"][0].update(diameter_mm=11, suppressed=False)
    saved["extrusion"]["thickness"] = 8
    doc = revise(client, url, saved, 3)
    changed = measure(client, url, 4)
    assert changed["volume_mm3"] == pytest.approx(120 * 60 * 8 - math.pi * 5.5 ** 2 * 8, abs=1e-6)
    assert changed["bore"]["face_ref"] == "bore-A/wall"
    assert changed["bore"]["z_range_mm"] == pytest.approx([0, 8], abs=1e-6)
    assert changed["bore"]["diameter_mm"] == pytest.approx(11, abs=1e-6)
    assert changed["bore"]["center_mm"] == pytest.approx([60, 30, 4], abs=1e-6)


@exact
def test_deleted_support_blocks_every_product_until_repaired(client, monkeypatch):
    url = create(client, plate())
    before = measure(client, url, 1)
    assert client.post(f"{url}/mesh?expected_revision=1").status_code == 200  # prime cache
    broken_spec = plate()
    datum = broken_spec["history"]["features"].pop()  # delete the center datum
    broken = revise(client, url, broken_spec, 1)
    report = broken["feature_report"]
    assert report["needs_repair"] is True
    assert report["features"][-1] == {
        "id": "bore-A", "kind": "hole", "inputs": [FEATURE_ID, "mid-4"],
        "status": "needs_repair", "blocked_by": ["mid-4"],
    }
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(main.DOCUMENT_STORE.root))
    assert client.get(url).json()["feature_report"] == report
    assert client.get("/cad/documents").json()["documents"][0]["feature_report"] == report
    results = [client.post(f"{url}/{p}?expected_revision=2") for p in ("mesh", "mass-properties")]
    results += [client.post("/cad/export", json={"spec": broken_spec, "format": fmt}) for fmt in ("step", "stl", "obj")]
    results += [client.post(f"/cad/{p}", json={"spec": broken_spec}) for p in ("mass-properties", "section")]
    for response in results:
        assert response.status_code == 422, (response.status_code, response.text)
        assert response.json()["detail"] == {"code": "missing_feature_reference", **report}
    assert client.get(url).json()["derived_results"]["source_revision"] is None
    assert client.get(url).json()["derived_mesh"]["source_revision"] is None
    broken_spec["history"]["features"].append(datum)
    revise(client, url, broken_spec, 2)
    assert measure(client, url, 3)["bore"] == before["bore"]


def assert_unmeasured(document):
    assert document["derived_results"] == {
        "state": "not_measured", "source_revision": None, "authority": "derived_measurement",
    }
    assert document["derived_mesh"]["state"] == "not_generated"
    assert document["derived_mesh"]["source_revision"] is None
    assert not document.get("derived_result_records")
    for field in ("measurement", "mass_kg", "volume_mm3", "solid_count", "brep_valid"):
        assert field not in document


# Run the history checks on every backend. On exact hosts, repeat the
# original requests with the service's default geometry validation as well.
@pytest.fixture(params=["history"] + (["exact"] if main.cq is not None else []))
def definition_options(request):
    return {"validate_geometry": False} if request.param == "history" else {}


def create_definition(client, spec, options):
    response = client.post("/cad/documents", json={
        "name": "Plate", "spec": spec, "density_kg_m3": 7850, **options,
    })
    assert response.status_code == 201, response.text
    document = response.json()
    assert_unmeasured(document)
    return document


def test_upstream_missing_input_blocks_dependent(client, definition_options):
    spec = plate()
    spec["history"]["features"][1]["inputs"] = ["deleted-extrusion"]
    document = create_definition(client, spec, definition_options)
    _, datum, hole = document["feature_report"]["features"]
    assert datum["status"] == "needs_repair" and datum["blocked_by"] == ["deleted-extrusion"]
    assert hole["status"] == "skipped" and hole["blocked_by"] == ["mid-4"]


@pytest.mark.parametrize("patch", [
    {"diameter_mm": v} for v in (0, -2, 60, 61, "NaN", "Infinity", True)
] + [{"id": "mid-4"}, {"id": ""}, {"inputs": [FEATURE_ID, "bore-A"]},
     {"inputs": ["mid-4", FEATURE_ID]}, {"extent": "blind"}, {"center": [0, 0]}])
def test_bad_hole_edit_does_not_replace_valid_definition(client, definition_options, patch):
    document = create_definition(client, plate(), definition_options)
    url = "/cad/documents/" + document["id"]
    original = client.get(url).json()
    spec = plate()
    spec["history"]["features"][0].update(patch)
    assert_unmeasured(original)
    response = client.put(url, json={"expected_revision": 1, "spec": spec, **definition_options})
    assert response.status_code == 422, response.text
    assert "OpenCascade" not in response.text
    assert client.get(url).json() == original


def test_unsupported_profiles_rejected(client):
    thick_zero = plate(t=0)
    response = client.post("/cad/mass-properties", json={"spec": thick_zero})
    assert response.status_code == 422
    triangle = extrusion()
    triangle["profile"]["points"] = [[0, 0], [5, 10], [2, 1]]
    response = client.post("/cad/mass-properties", json={"spec": {**plate(), "extrusion": triangle}})
    assert response.status_code == 422
    drilled = extrusion()
    drilled["profile"]["holes"] = [{"center": [50, 30], "radius": 1}]
    response = client.post("/cad/mass-properties", json={"spec": {**plate(), "extrusion": drilled}})
    assert response.status_code == 422


def test_kernel_absence_does_not_fabricate_a_plate(client, monkeypatch):
    monkeypatch.setattr(main, "cq", None)
    monkeypatch.setattr(main, "STEP_CAPABLE", False)
    refused = client.post("/cad/documents", json={"name": "Plate", "spec": plate(),
                                               "density_kg_m3": 7850})
    assert refused.status_code == 422
    assert "OpenCascade" in refused.text
    assert client.get("/cad/documents").json()["documents"] == []
    document = create_definition(client, plate(), {"validate_geometry": False})
    url = "/cad/documents/" + document["id"]
    original = client.get(url).json()
    assert_unmeasured(original)
    results = {
        "mesh": client.post(f"{url}/mesh?expected_revision=1"),
        "mass-properties": client.post(f"{url}/mass-properties?expected_revision=1"),
        "export-step": client.post("/cad/export", json={"spec": plate(), "format": "step"}),
    }
    for name, response in results.items():
        assert response.status_code in (422, 501, 503), (name, response.status_code, response.text)
        assert "OpenCascade" in response.text or "kernel" in response.text, name
    assert client.get(url).json()["derived_results"]["source_revision"] is None
    assert client.get(url).json()["derived_mesh"]["source_revision"] is None
    assert client.get(url).json() == original


@exact
def test_measurements_recheck_revision_after_kernel_run(client, monkeypatch):
    url = create(client, plate())
    real_mark = main.DOCUMENT_STORE.mark_results_current
    real_update = main.DOCUMENT_STORE.update

    def edit_while_measuring(document_id, expected_revision, measurement):
        real_update(document_id, expected_revision, spec=plate(11))
        return real_mark(document_id, expected_revision, measurement)

    monkeypatch.setattr(main.DOCUMENT_STORE, "mark_results_current", edit_while_measuring)
    assert client.post(f"{url}/mass-properties?expected_revision=1").status_code == 409
    assert client.get(url).json()["derived_results"]["source_revision"] is None


@exact
@pytest.mark.parametrize("w,h,t,d,x,y", [
    (100, 60, 6, 9, 0, 0), (120, 60, 6, 9, 0, 0),
    # Same dimensions, diameter and XY center as b823e123's plate fixture.
    (60, 40, 10, 8, -20, -10), (60, 40, 20, 8, -20, -10),
    (73.25, 88.5, 12.75, 13.5, -40.5, 4.75),
])
def test_exported_bore_metrology(client, tmp_path, w, h, t, d, x, y):
    """Measure files without using Forge's mass, centroid, bounds or bore report."""
    spec = plate(d, w=w, h=h, t=t, x=x, y=y)
    expected_cut = math.pi * (d / 2) ** 2 * t
    expected_center = [x + w / 2, y + h / 2]
    expected_volume = w * h * t - expected_cut

    # Bridge STEP re-reader shares OCCT; check both circle edges, not just net volume.
    step = client.post("/cad/export", json={"spec": spec, "format": "step"})
    assert step.status_code == 200, step.text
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
    assert stl.status_code == 200, stl.text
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
