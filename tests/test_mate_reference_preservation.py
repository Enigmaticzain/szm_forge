"""17.001: preserve mating references through parametric edits.

A mate rule may pin each side to an authored feature port
(``feature_id`` + ``port_id``) instead of only naming two occurrences. The
semantic reference is resolved against the regenerated plate history first
and verified against regenerated B-rep face evidence second:

* a thickness edit (6 mm -> 8 mm) keeps the hole-axis mate resolved and moves
  its world origin from z=3 mm to z=4 mm, with occurrence/mate IDs intact
  after a store reopen;
* reordering the history features and changing the bore diameter keeps the
  same semantic mate resolved (undo restores the original bore);
* deleting the hole feature marks only the dependent mate unresolved
  (``feature_deleted``) with the authored reference preserved verbatim and
  no nearest-face attachment, while an unrelated legacy mate stays valid;
* deleting the supporting datum surfaces as ``missing_datum`` in project
  validation (document response + assembly-report failure body);
* a legacy wall reference against a tube's two walls is ambiguous and is
  reported, never resolved to the nearest wall;
* malformed references are rejected before writing and the last good
  document revision is retained.

Exact plate checks skip visibly when OpenCascade is unavailable; the tube
ambiguity and schema checks run on the mesh host too.
"""

import copy
import os

import pytest
from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore

FEATURE_ID = "11111111-2222-3333-4444-555555555555"
SKETCH_SOURCE_ID = "99999999-8888-7777-6666-888888888888"

exact = pytest.mark.skipif(main.cq is None, reason="OpenCascade required for plate mate metrology")


def plate_spec(thickness=6, diameter=9, *, feature_id=FEATURE_ID):
    return {
        "kind": "plate",
        "extrusion": {
            "kind": "extrusion", "feature_id": feature_id,
            "sketch_ref": {"document_id": SKETCH_SOURCE_ID, "revision": 1},
            "profile": {"kind": "sketch",
                        "points": [[0, 0], [100, 0], [100, 60], [0, 60]],
                        "height": thickness, "closed": True, "holes": []},
            "thickness": thickness, "direction": "positive", "suppressed": False,
        },
        "history": {"extrusion_id": feature_id, "features": [
            {"kind": "hole", "id": "bore-A", "inputs": [feature_id, "mid-4"],
             "diameter_mm": diameter, "extent": "through_all", "suppressed": False},
            {"kind": "center_datum", "id": "mid-4", "inputs": [feature_id]},
        ]},
    }


def assembly_spec(plate=None):
    return {
        "kind": "assembly",
        "items": [
            {"id": "plate-1", "label": "Plate", "spec": plate or plate_spec()},
            {"id": "bolt-1", "label": "Bolt", "x": 50, "y": 30,
             "spec": {"kind": "cylinder", "radius": 4, "height": 20}},
            {"id": "witness-1", "label": "Witness", "x": 200,
             "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}},
        ],
        "mate_rules": [
            {"id": "hole-axis-1", "occurrence_a": "plate-1", "occurrence_b": "bolt-1",
             "reference_a": {"occurrence_id": "plate-1", "feature_id": "bore-A",
                             "port_id": "axis", "datum_id": "mid-4",
                             "expected_axis_local": [0, 0, 1]},
             "reference_b": {"occurrence_id": "bolt-1", "port_id": "axis",
                             "expected_diameter_mm": 8}},
            {"id": "witness-pair", "occurrence_a": "bolt-1", "occurrence_b": "witness-1"},
        ],
    }


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(tmp_path / "documents"))
    monkeypatch.setattr(main, "MESH_EXPORT_CACHE", main.BoundedExportCache())
    return TestClient(main.app)


def create_assembly(client, spec=None):
    response = client.post("/cad/documents", json={"name": "Plate assembly",
                                                   "spec": spec or assembly_spec()})
    assert response.status_code == 201, response.text
    body = response.json()
    return f"/cad/documents/{body['id']}", body


def put_spec(client, url, spec, revision):
    response = client.put(url, json={"spec": spec, "expected_revision": revision})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revision"] == revision + 1
    # Any authored edit invalidates derived products stamped at the old revision.
    assert body["derived_results"]["source_revision"] is None
    return body


def mate_by_id(report, mate_id):
    return next(m for m in report["mate_references"]["mates"] if m["id"] == mate_id)


def test_required_exact_runtime():
    if os.environ.get("SZM_REQUIRE_EXACT") == "1":
        assert main.cq is not None and main.STEP_CAPABLE, "exact OpenCascade runtime required"


@exact
def test_thickness_edit_preserves_hole_axis_mate_and_world_location(client, monkeypatch):
    url, created = create_assembly(client)
    # Structural validation at save/reopen already resolves the authored datum.
    reopened = client.get(url).json()
    assert reopened["mate_references"]["status"] == "valid"
    assert mate_by_id(reopened, "hole-axis-1")["status"] == "resolved"

    report = client.post("/cad/assembly-report",
                         json={"document_id": created["id"], "expected_revision": 1}).json()
    mate = mate_by_id(report, "hole-axis-1")
    assert mate["status"] == "resolved" and mate["feature_resolved"] is True
    side_a = mate["sides"]["a"]
    assert side_a["verified"] is True
    assert side_a["evidence"]["local"]["face_ref"] == "bore-A/wall"
    assert side_a["evidence"]["world"]["origin_mm"] == pytest.approx([50, 30, 3], abs=1e-6)
    assert side_a["evidence"]["world"]["diameter_mm"] == pytest.approx(9, abs=1e-6)

    # Thickness edit 6 -> 8 mm through the ordinary document PUT (the plate
    # extrusion command path is covered by test_plate_extrusion.py).
    edited = assembly_spec()
    edited["items"][0]["spec"]["extrusion"]["thickness"] = 8
    edited["items"][0]["spec"]["extrusion"]["profile"]["height"] = 8
    put_spec(client, url, edited, 1)

    # Reopen from a fresh store: ids, references and mate identity survive.
    monkeypatch.setattr(main, "DOCUMENT_STORE", DocumentStore(main.DOCUMENT_STORE.root))
    saved = client.get(url).json()
    assert [item["id"] for item in saved["spec"]["items"]] == ["plate-1", "bolt-1", "witness-1"]
    assert saved["spec"]["mate_rules"][0]["id"] == "hole-axis-1"
    assert saved["spec"]["mate_rules"][0]["reference_a"]["feature_id"] == "bore-A"
    assert saved["spec"]["mate_rules"][0]["reference_a"]["datum_id"] == "mid-4"

    report = client.post("/cad/assembly-report",
                         json={"document_id": created["id"], "expected_revision": 2}).json()
    mate = mate_by_id(report, "hole-axis-1")
    assert mate["status"] == "resolved"
    # The bore axis followed the thicker plate: world z 3 mm -> 4 mm.
    assert mate["sides"]["a"]["evidence"]["world"]["origin_mm"] == pytest.approx([50, 30, 4], abs=1e-6)
    assert mate["sides"]["a"]["evidence"]["local"]["z_range_mm"] == pytest.approx([0, 8], abs=1e-6)
    assert mate_by_id(report, "witness-pair")["status"] == "legacy_valid"


@exact
def test_reorder_and_diameter_edit_survive_then_undo_restores(client):
    url, created = create_assembly(client)
    original = client.get(url).json()["spec"]

    edited = copy.deepcopy(original)
    plate = edited["items"][0]["spec"]
    # Reorder: datum first, hole second (the fixture ships hole-first).
    plate["history"]["features"] = list(reversed(plate["history"]["features"]))
    hole = next(f for f in plate["history"]["features"] if f["kind"] == "hole")
    hole["diameter_mm"] = 11
    put_spec(client, url, edited, 1)

    report = client.post("/cad/assembly-report",
                         json={"document_id": created["id"], "expected_revision": 2}).json()
    side_a = mate_by_id(report, "hole-axis-1")["sides"]["a"]
    assert mate_by_id(report, "hole-axis-1")["status"] == "resolved"
    assert side_a["feature_id"] == "bore-A"
    assert side_a["evidence"]["world"]["diameter_mm"] == pytest.approx(11, abs=1e-6)

    # Undo (restore the exact original authored spec): references and bore return.
    put_spec(client, url, original, 2)
    restored = client.get(url).json()
    assert restored["spec"] == original
    report = client.post("/cad/assembly-report",
                         json={"document_id": created["id"], "expected_revision": 3}).json()
    side_a = mate_by_id(report, "hole-axis-1")["sides"]["a"]
    assert mate_by_id(report, "hole-axis-1")["status"] == "resolved"
    assert side_a["evidence"]["world"]["diameter_mm"] == pytest.approx(9, abs=1e-6)
    assert side_a["evidence"]["world"]["origin_mm"] == pytest.approx([50, 30, 3], abs=1e-6)


@exact
def test_deleting_hole_marks_only_dependent_mate_unresolved(client):
    url, created = create_assembly(client)
    edited = assembly_spec()
    features = edited["items"][0]["spec"]["history"]["features"]
    edited["items"][0]["spec"]["history"]["features"] = [
        f for f in features if f["kind"] != "hole"
    ]
    put_spec(client, url, edited, 1)

    # Project validation: original selection preserved, dependent mate only.
    saved = client.get(url).json()
    assert saved["spec"]["mate_rules"][0]["reference_a"]["feature_id"] == "bore-A"
    validation = saved["mate_references"]
    assert validation["status"] == "needs_repair" and validation["needs_repair"] is True
    dependent = mate_by_id(saved, "hole-axis-1")
    assert dependent["status"] == "unresolved"
    assert dependent["reason"] == "feature_deleted"
    side_a = dependent["sides"]["a"]
    assert side_a["reference"]["feature_id"] == "bore-A"
    assert side_a["evidence"] is None and side_a["candidate_count"] == 0
    assert mate_by_id(saved, "witness-pair")["status"] == "legacy_valid"

    # The undrilled plate still measures; the report carries the unresolved
    # mate instead of attaching it to the bolt's nearby cylinder face.
    report = client.post("/cad/assembly-report",
                         json={"document_id": created["id"], "expected_revision": 2})
    assert report.status_code == 200, report.text
    mate = mate_by_id(report.json(), "hole-axis-1")
    assert mate["status"] == "unresolved" and mate["reason"] == "feature_deleted"
    assert mate["sides"]["a"]["evidence"] is None
    assert mate_by_id(report.json(), "witness-pair")["status"] == "legacy_valid"


@exact
def test_deleting_datum_surfaces_missing_datum_in_validation(client):
    url, created = create_assembly(client)
    edited = assembly_spec()
    features = edited["items"][0]["spec"]["history"]["features"]
    edited["items"][0]["spec"]["history"]["features"] = [
        f for f in features if f["kind"] != "center_datum"
    ]
    put_spec(client, url, edited, 1)

    saved = client.get(url).json()
    dependent = mate_by_id(saved, "hole-axis-1")
    assert dependent["status"] == "unresolved"
    assert dependent["reason"] == "missing_datum"
    assert dependent["sides"]["a"]["reference"]["datum_id"] == "mid-4"
    assert mate_by_id(saved, "witness-pair")["status"] == "legacy_valid"

    # Geometry products still refuse (existing plate contract), and the
    # failure body now also names the unresolved mate.
    report = client.post("/cad/assembly-report",
                         json={"document_id": created["id"], "expected_revision": 2})
    assert report.status_code == 422, report.text
    detail = report.json()["detail"]
    assert detail["code"] == "missing_feature_reference"
    failed = mate_by_id(detail, "hole-axis-1")
    assert failed["status"] == "unresolved" and failed["reason"] == "missing_datum"


def test_ambiguous_tube_wall_is_reported_not_picked(client):
    spec = {
        "kind": "assembly",
        "items": [
            {"id": "tube-1", "label": "Tube",
             "spec": {"kind": "tube", "outer_radius": 10, "inner_radius": 4.5, "height": 10}},
            {"id": "bolt-1", "label": "Bolt",
             "spec": {"kind": "cylinder", "radius": 4, "height": 10}},
        ],
        "mate_rules": [
            {"id": "tube-wall", "occurrence_a": "tube-1", "occurrence_b": "bolt-1",
             "reference_a": {"occurrence_id": "tube-1", "port_id": "wall"}},
        ],
    }
    response = client.post("/cad/assembly-report", json={"spec": spec})
    assert response.status_code == 200, response.text
    mate = mate_by_id(response.json(), "tube-wall")
    assert mate["status"] == "unresolved"
    assert mate["reason"] == "ambiguous_evidence"
    side_a = mate["sides"]["a"]
    assert side_a["evidence"] is None
    assert side_a["candidate_count"] == 2
    assert {c["local"]["wall_id"] for c in side_a["candidates"]} == {"inner", "outer"}

    # Adding the expected diameter disambiguates by authored evidence.
    spec["mate_rules"][0]["reference_a"]["expected_diameter_mm"] = 9
    response = client.post("/cad/assembly-report", json={"spec": spec})
    assert response.status_code == 200, response.text
    mate = mate_by_id(response.json(), "tube-wall")
    assert mate["status"] == "resolved"
    assert mate["sides"]["a"]["evidence"]["local"]["wall_id"] == "inner"


def test_legacy_face_ref_normalises_to_semantic_reference():
    rule = main.MateRule.model_validate({
        "occurrence_a": "plate-1", "occurrence_b": "bolt-1",
        "reference_a": {"occurrence_id": "plate-1", "face_ref": "bore-A/axis"},
    })
    assert rule.reference_a.feature_id == "bore-A"
    assert rule.reference_a.port_id == "axis"


@pytest.mark.parametrize("bad_rule", [
    {"occurrence_a": "plate-1", "occurrence_b": "bolt-1",
     "reference_a": {"occurrence_id": "bolt-1", "feature_id": "bore-A", "port_id": "axis"}},
    {"occurrence_a": "plate-1", "occurrence_b": "bolt-1",
     "reference_a": {"occurrence_id": "plate-1", "feature_id": "bore-A",
                     "expected_axis_local": [0, 0, 0]}},
    {"occurrence_a": "plate-1", "occurrence_b": "bolt-1",
     "reference_a": {"occurrence_id": "plate-1", "feature_id": "bore-A",
                     "face_ref": "other-hole/wall"}},
    {"id": "dup", "occurrence_a": "plate-1", "occurrence_b": "bolt-1"},
])
def test_malformed_mate_reference_rejected_without_mutation(client, bad_rule):
    # Mesh-buildable items so the schema checks also run without OpenCascade.
    mesh_items = [
        {"id": "tube-1", "label": "Tube",
         "spec": {"kind": "tube", "outer_radius": 10, "inner_radius": 4.5, "height": 10}},
        {"id": "bolt-1", "label": "Bolt",
         "spec": {"kind": "cylinder", "radius": 4, "height": 10}},
        {"id": "witness-1", "label": "Witness", "x": 50,
         "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}},
    ]
    url, _created = create_assembly(
        client, {"kind": "assembly", "items": mesh_items, "mate_rules": []})
    original = client.get(url).json()
    edited = {"kind": "assembly", "items": mesh_items, "mate_rules": [bad_rule]}
    if bad_rule.get("id") == "dup":
        edited["mate_rules"].append(
            {"id": "dup", "occurrence_a": "bolt-1", "occurrence_b": "witness-1"})
    response = client.put(url, json={"spec": edited, "expected_revision": 1})
    assert response.status_code == 422, response.text
    assert client.get(url).json() == original
