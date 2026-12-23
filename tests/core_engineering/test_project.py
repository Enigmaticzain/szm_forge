import json
import os
from concurrent.futures import ThreadPoolExecutor, CancelledError
from dataclasses import replace
from graphlib import CycleError

import pytest
from jsonschema import ValidationError
from cad_service.part_contract import FIXTURE_PATH, PartContractError
from experimental.core_engineering import storage
from experimental.core_engineering.demo import OWNER, demonstrate, fixture, placement, request
from experimental.core_engineering.dependencies import Graph, compose
from experimental.core_engineering.jobs import Jobs
from experimental.core_engineering.project import Actor, Project
from experimental.core_engineering.tools import Proposal, approve, from_design, volume_doc


@pytest.fixture
def model(tmp_path):
    return fixture(tmp_path)


def edit(width=30):
    return dict(op="dimension", id="block", axis="width", value=width, unit="mm")


def test_end_to_end(tmp_path):
    result = demonstrate(tmp_path)
    assert result["late"] == "invalidated"
    assert result["finalPairKg"] == pytest.approx(.48, abs=1e-12)


def test_history_does_not_reuse_shape_revisions(model):
    for revision, op, volume in [(2, edit(), 30000), (3, dict(op="undo"), 20000),
                                 (4, dict(op="redo"), 30000), (5, dict(op="undo"), 20000),
                                 (6, edit(40), 40000)]:
        model.commit(OWNER, request(model, op))
        assert model.snapshot()["parts"]["definitions"][0]["shapeRevision"] == revision
        assert model.read("volume", "block") == volume
    with pytest.raises(ValueError, match="empty"):
        model.commit(OWNER, request(model, dict(op="redo")))


def test_insert_remove_and_retire(model):
    sibling = model.snapshot()["parts"]["occurrences"][0]
    insert = dict(op="insert", id="copy", value=sibling | {"instanceId": "copy"})
    model.commit(OWNER, request(model, insert))
    model.commit(OWNER, request(model, dict(op="remove", id="copy")))
    assert model.snapshot()["parts"]["occurrences"][0] == sibling
    with pytest.raises(ValueError, match="retired"):
        model.commit(OWNER, request(model, insert))
    model.commit(OWNER, request(model, dict(op="undo")))
    assert model.read("bounds", "copy") == model.read("bounds", "a")


@pytest.mark.parametrize("op", [
    dict(op="remove", id="a"), dict(op="remove", id="block"),
    dict(op="joint", id="extra", value=dict(id="extra", a="b", b="a", kind="fixed")),
    dict(op="joint", id="extra", value=dict(id="extra", a="b", b="lost", kind="hinge")),
    dict(op="move", id="a", placement=placement(4) | {"unknown": True}),
    dict(op="material", id="block", materialId="synthetic", value=0, unit="kg/m^3"),
    dict(op="record", id="load", value=dict(id="load", owner="a", kind="load", source="synthetic",
                                             version=1, payload=dict(value=42, unit="kg", frame="world"))),
    edit(-1), edit(float("inf")), edit(True),
])
def test_atomic_rejection(model, op):
    original = model.snapshot()
    mass = model.read("mass", "block")
    with pytest.raises((ValueError, PartContractError)):
        model.commit(OWNER, request(model, edit(), op))
    assert model.snapshot() == original and mass == model.read("mass", "block")


def test_no_invented_material(model):
    state = model.snapshot()
    state["parts"]["definitions"][0]["material"] = dict(revision=1, materialId=None)
    unknown = Project(state)
    assert unknown.read("volume", "block") == 20000
    with pytest.raises(ValueError, match="unavailable"):
        unknown.read("mass", "block")


def test_optimistic_and_idempotent(model, tmp_path):
    messages = [request(model, edit(30+i)) | {"id": str(i)} for i in range(2)]

    def attempt(message):
        try:
            return model.commit(OWNER, message)
        except ValueError as error:
            assert str(error) == "stale revision"
            return None

    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(attempt, messages))
    assert outcomes.count(None) == 1
    winner = outcomes.index(None) ^ 1
    receipt = outcomes[winner]
    path = tmp_path / "snapshot"
    storage.save(model, path)
    reopened = storage.open_copy(path)
    assert reopened.commit(OWNER, messages[winner]) == receipt
    assert reopened.snapshot()["revision"] == 3
    with pytest.raises(ValueError, match="collision"):
        reopened.commit(OWNER, messages[winner] | {"ops": [edit(90)]})


def test_atomic_save_recovery_and_conflict(model, tmp_path, monkeypatch):
    path = tmp_path / "project"
    token = storage.save(model, path)
    prior = path.read_bytes()
    other = storage.open_copy(path)
    model.commit(OWNER, request(model, edit()))
    replace_file = os.replace

    def interrupt(source, target):
        if target == path:
            raise OSError("simulated power loss")
        replace_file(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", interrupt)
        with pytest.raises(OSError, match="power loss"):
            storage.save(model, path, expected_digest=token)
    assert path.read_bytes() == prior
    storage.save(model, path, expected_digest=token)
    other.commit(OWNER, request(other, edit(50)))
    with pytest.raises(ValueError, match="conflict"):
        storage.save(other, path, expected_digest=token)
    assert storage.open_copy(path).snapshot() == model.snapshot()
    corrupt = json.loads(path.read_text())
    corrupt["project"]["parts"]["occurrences"].pop()
    path.write_text(json.dumps(corrupt))
    with pytest.raises(ValueError, match="damaged"):
        storage.open_copy(path)
    restored = storage.open_copy(tmp_path / "project.bak")
    assert restored.read("volume", "block") == 20000
    storage.save(restored, tmp_path / "recovered")


def test_migrate_copy_and_reject_future(tmp_path):
    baseline = FIXTURE_PATH.read_bytes()
    path = tmp_path / "old"
    path.write_bytes(baseline)
    project = storage.import_fixture(path, "old")
    assert project.read("mass", "def-bolted-plate") == pytest.approx(.56664, abs=1e-12)
    with pytest.raises(ValueError):
        storage.save(project, path)
    assert path.read_bytes() == baseline
    data = json.loads(baseline)
    path.write_text(json.dumps(data | {"contractVersion": 2}))
    with pytest.raises(PartContractError):
        storage.import_fixture(path, "old")
    path.write_text('{"format":"forge-core/2"}')
    with pytest.raises(ValueError):
        storage.save(project, path)
    assert path.read_text() == '{"format":"forge-core/2"}'
    state = project.snapshot()
    with pytest.raises(ValidationError):
        Project(state | {"version": 2})
    path.write_text('{"version":2,"version":1}')
    with pytest.raises(ValueError, match="duplicate"):
        storage.open_copy(path)


def test_graph_failure_and_recovery():
    with pytest.raises(CycleError):
        Graph({}, {"x": (["y"], abs), "y": (["x"], abs)})
    with pytest.raises(ValueError, match="missing"):
        Graph({}, {"x": (["ghost"], abs)})
    calls = []
    graph = Graph({"x": 1, "y": -2}, {
        "inv": (["x"], lambda n: 1 / n), "other": (["y"], abs),
        "double": (["inv"], lambda n: calls.append(n) or n * 2),
    })
    assert graph.read("other") == 2
    assert graph.read("double") == graph.read("double") == 2
    assert graph.refresh({"x": 0}) == {"inv", "double"}
    with pytest.raises(ZeroDivisionError):
        graph.read("double")
    assert calls == [1] and graph.dirty() == {"inv", "double"}
    graph.refresh({"x": 2})
    with pytest.raises(CancelledError):
        graph.read("double", cancelled=lambda: True)
    assert graph.read("double") == 1 and calls == [1, .5]


def test_nested_assembly_frames():
    tip = placement(0) | dict(frame="arm", rotation=dict(axis=dict(x=0, y=1, z=0), angleDeg=90))
    arm = placement(.2, "m") | dict(rotation=dict(axis=dict(x=1, y=0, z=0), angleDeg=90))
    transform = compose("tip", "world", [("tip", tip), ("arm", arm)])
    assert transform @ [1, 0, 0, 1] == pytest.approx([200, 1, 0, 1], abs=1e-12)
    for invalid in [[("arm", arm)], [("tip", tip)], [("tip", tip), ("arm", arm | {"frame": "tip"})]]:
        with pytest.raises(ValueError):
            compose("tip", "world", invalid)


def test_real_ai_design(model, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend("ai_service")
    import design_workflow
    monkeypatch.setattr(design_workflow, "ARTIFACT_ROOT", tmp_path / "designs")
    generated = design_workflow.run_design_workflow("120 x 20 x 10 mm box")
    assert "project_id" not in generated and "revision" not in generated
    proposal = from_design(model.snapshot(), "block", generated, "length")
    receipt = proposal.preview(model)
    assert model.read("volume", "block") == 20000
    assert approve(model, proposal, receipt, reviewer=OWNER)["id"] == generated["design_id"]
    assert model.read("volume", "block") == 24000
    assert model.snapshot()["parts"]["definitions"][0]["material"]["materialId"] == "synthetic"
    model.commit(OWNER, request(model, {"op": "undo"}))
    assert model.read("volume", "block") == 20000


def test_ai_controls(model):
    p = Proposal("machine", 2, "candidate", "block", "length", 4, "in")
    preview = p.preview(model)
    denied = Actor("reader", frozenset())
    with pytest.raises(PermissionError):
        approve(model, p, preview, reviewer=denied)
    with pytest.raises(PermissionError):
        model.commit(denied, request(model, edit()))
    with pytest.raises(PermissionError):
        model.commit(Actor("bot", frozenset({"dimension"}), True), request(model, edit()))
    with pytest.raises(ValueError):
        approve(model, replace(p, value=7), preview, reviewer=OWNER)
    for changes in [dict(value=-1), dict(unit="N"), dict(axis="unknown"), dict(expected=1),
                    dict(target="absent"), dict(project="other"), dict(evidence="unavailable")]:
        with pytest.raises((ValueError, KeyError)):
            replace(p, **changes).preview(model)
    assert model.snapshot()["revision"] == 2
    with Jobs() as jobs:
        doc = volume_doc(model.snapshot(), "block")
        first = jobs.start(doc)
        assert jobs.complete(first, doc)["state"] == "completed"
        linked = replace(p, evidence=first)
        checked = linked.preview(model, jobs)
        assert jobs.complete(jobs.start(doc), doc)["state"] == "completed"
        with pytest.raises(ValueError, match="obsolete"):
            approve(model, linked, checked, reviewer=OWNER, jobs=jobs)
    result = approve(model, p, preview, reviewer=OWNER)
    assert approve(model, p, preview, reviewer=OWNER) == result
    assert model.snapshot()["revision"] == 3


def test_world_inertia_research_reference(model):
    # Synthetic EIL-MASS-001/002 at fb6b8b3a, compared at a common fixed origin.
    import numpy as np
    state = model.snapshot()
    definition = state["parts"]["definitions"][0]
    definition["spec"].update(length=120, width=60, height=40)
    definition["material"]["densityKgM3"] = 2500
    for sign, item in zip((1, -1), state["parts"]["occurrences"]):
        item["placement"] = dict(frame="world", unit="m",
                                 translation=dict(x=.10 * sign, y=.02 * sign, z=0),
                                 rotation=dict(axis=dict(x=0, y=0, z=1), angleDeg=30))
    project = Project(state)
    combined = np.add(project.read("inertia", "a"), project.read("inertia", "b"))
    assert combined[0, 1] == pytest.approx(-.00344118446165, abs=1e-12)
    assert 2 * project.read("mass", "block") == pytest.approx(1.44, abs=1e-12)
    for x in (0, 100):
        receipt = project.commit(OWNER, request(project, dict(op="move", id="a", placement=placement(x))))
        assert receipt["invalidated"] == [["bounds", "a"], ["inertia", "a"]]
        if not x:
            center = np.array(project.read("inertia", "a"))
    delta = np.subtract(project.read("inertia", "a"), center)
    assert np.allclose(delta, np.diag([0, .0072, .0072]), rtol=0, atol=1e-12)


def test_owner_review_and_joint_validation(model):
    p = Proposal("machine", 2, "operation", "block", "width", 15, "mm")
    preview = p.preview(model)
    with pytest.raises(PermissionError):
        approve(model, p, preview, reviewer=Actor(preview["tool"], frozenset({"approve"})))
    assert approve(model, p, preview, reviewer=OWNER)["approvedBy"] == OWNER.name
    hinge = dict(op="editJoint", id="guide", value=dict(id="guide", kind="hinge", a="a", b="b"))
    model.commit(OWNER, request(model, hinge))
    original = model.snapshot()
    with pytest.raises(ValueError):
        model.commit(OWNER, request(model, hinge | {"value": hinge["value"] | {"b": "missing"}}))
    assert model.snapshot() == original


def test_asset_verification(model, tmp_path):
    from experimental.core_engineering.geometry import step_exchange, verify_step
    definition = model.snapshot()["parts"]["definitions"][0]
    metadata = step_exchange(definition, tmp_path)
    path = verify_step(metadata, definition, tmp_path)
    for invalid in [dict(path="../box.step"), dict(representation="mesh"), dict(unit="m"),
                    dict(definitionId="other"), dict(shapeRevision=2)]:
        with pytest.raises(ValueError):
            verify_step(metadata | invalid, definition, tmp_path)
    path.write_text("interrupted STEP export")
    with pytest.raises(ValueError):
        verify_step(metadata, definition, tmp_path)
