"""CORE-03. Exercise the real design workflow behind a trusted opt-in target."""
from concurrent.futures import CancelledError
from copy import deepcopy
from dataclasses import replace

import pytest

from experimental.core_engineering import storage
from experimental.core_engineering.demo import OWNER, fixture, request
from experimental.core_engineering.project import Actor, Project
from experimental.core_engineering.tools import DesignTarget, approve, from_design


@pytest.fixture
def workflow(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend("ai_service")
    import design_workflow
    monkeypatch.setattr(design_workflow, "ARTIFACT_ROOT", tmp_path / "designs")
    return design_workflow


def bind(project):
    return DesignTarget.bind(project.snapshot(), "block", "length", minimum_mm=80, maximum_mm=140)


def test_reviewed_target_reopens_and_rolls_back(tmp_path, workflow):
    project = fixture(tmp_path)
    state = project.snapshot()
    package = tmp_path / "working.json"
    initial = storage.save(project, package)
    proposal = bind(project).propose(project, value=12, unit="cm")
    preview = proposal.preview(project)
    assert project.snapshot() == state
    impact = preview["impact"]
    assert preview["request"]["ops"] == [
        {"id": "block", "op": "dimension", "axis": "length", "unit": "mm", "value": 120}]
    assert impact["before_mm"] == [100, 20, 10] and impact["after_mm"] == [120, 20, 10]
    assert impact["linked_instances"] == ["a", "b"]
    assert (impact["volume_before_mm3"], impact["volume_after_mm3"]) == (20000, 24000)
    assert impact["retained_material"]["materialId"] == "synthetic"
    assert impact["limits_mm"] == [80, 140]
    assert preview["receipt"]["invalidated"] == [
        ["bounds", "a"], ["bounds", "b"], ["inertia", "a"], ["inertia", "b"],
        ["mass", "block"], ["volume", "block"],
    ]
    for reviewer in (Actor("reader", frozenset({"approve"})), Actor("model", OWNER.grants, True),
                     Actor(preview["tool"], OWNER.grants), Actor("writer", frozenset({"dimension"}))):
        with pytest.raises(PermissionError):
            approve(project, proposal, preview, reviewer=reviewer)
    for tamper in (lambda p: p["impact"]["linked_instances"].pop(),
                   lambda p: p["receipt"]["invalidated"].clear(),
                   lambda p: p["request"]["ops"][0].update(value=119)):
        altered = deepcopy(preview)
        tamper(altered)
        with pytest.raises(ValueError, match="proposal changed"):
            approve(project, proposal, altered, reviewer=OWNER)
    with pytest.raises(CancelledError):
        approve(project, proposal, preview, reviewer=OWNER, cancelled=lambda: True)
    assert project.snapshot() == state and project.read("volume", "block") == 20000
    receipt = approve(project, proposal, preview, reviewer=OWNER)
    assert receipt["approvedBy"] == OWNER.name and receipt["id"] == proposal.operation
    assert project.snapshot()["parts"]["definitions"][0]["material"] == impact["retained_material"]
    assert project.snapshot()["parts"]["occurrences"] == state["parts"]["occurrences"]
    assert project.snapshot()["joints"] == state["joints"]
    assert project.read("volume", "block") == 24000
    with pytest.raises(ValueError, match="stale"):
        approve(project, proposal, preview, reviewer=OWNER)
    storage.save(project, package, expected_digest=initial)
    assert storage.open_copy(package).snapshot() == project.snapshot()
    assert storage.open_copy(tmp_path / "working.json.bak").snapshot() == state
    project.commit(OWNER, request(project, {"op": "undo"}))
    assert project.read("volume", "block") == 20000
    assert project.snapshot()["parts"]["definitions"][0]["shapeRevision"] == 3


def test_limits_before_generation_and_wrong_branch(tmp_path, workflow, monkeypatch):
    project = fixture(tmp_path)
    binding = bind(project)
    before = project.snapshot()
    with monkeypatch.context() as patch:
        patch.setattr(workflow, "run_design_workflow", lambda *a, **k: pytest.fail("generation before checks"))
        for value, unit in ((79, "mm"), (141, "mm"), (120, "N"), (120, None),
                            (True, "mm"), (float("nan"), "m"), (float("inf"), "cm")):
            with pytest.raises(ValueError):
                binding.propose(project, value=value, unit=unit)
    assert project.snapshot() == before
    other = deepcopy(before)
    other["parts"]["occurrences"][0]["placement"]["translation"]["x"] = -50
    fork = Project(other)
    proposal = binding.propose(project, value=120, unit="mm")
    preview = proposal.preview(project)
    with pytest.raises(ValueError, match="divergent"):
        approve(fork, proposal, preview, reviewer=OWNER)
    with pytest.raises(ValueError, match="disagrees"):
        replace(proposal, axis="width").preview(project)
    for altered in [replace(proposal, value=130), replace(proposal, operation="wrong"),
                    replace(proposal, binding=None)]:
        with pytest.raises(ValueError, match="generated"):
            altered.preview(project)
    assert fork.snapshot() == other


def test_stale_generation_and_faulty_producer(tmp_path, workflow, monkeypatch):
    project = fixture(tmp_path)
    original = project.snapshot()
    binding = bind(project)
    output = workflow.run_design_workflow("120 x 20 x 10 mm box")
    for mutate in (lambda r: r.update(status="blocked"),
                   lambda r: r["design"].update(validation_findings=["unavailable"]),
                   lambda r: r["design"].update(prompt="box"),
                   lambda r: r["design"]["spec"].update(unit="m"),
                   lambda r: r["design"]["spec"]["features"].update(hole=True),
                   lambda r: r["design"]["geometry"].update(depth=999),
                   lambda r: r["analysis"]["bounding_box_mm"].update(z=0),
                   lambda r: r["analysis"].update(nominal_volume_mm3=1)):
        bad = deepcopy(output)
        mutate(bad)
        with pytest.raises(ValueError):
            from_design(original, "block", bad, "length")
    with pytest.raises(ValueError, match="unselected"):
        from_design(original, "block", output, "height")
    assert project.snapshot() == original

    def stale(*args, **kwargs):
        project.commit(OWNER, request(project, dict(op="dimension", id="block", axis="width", value=15, unit="mm")))
        return output

    monkeypatch.setattr(workflow, "run_design_workflow", stale)
    with pytest.raises(ValueError, match="stale"):
        binding.propose(project, value=120, unit="mm")
    assert project.read("volume", "block") == 15000


def test_unassigned_material_is_preserved(tmp_path, workflow):
    state = fixture(tmp_path).snapshot()
    state["parts"]["definitions"][0]["material"] = dict(materialId=None, revision=2)
    project = Project(state)
    proposal = bind(project).propose(project, value=.125, unit="m")
    preview = proposal.preview(project)
    assert preview["impact"]["retained_material"] == dict(materialId=None, revision=2)
    approve(project, proposal, preview, reviewer=OWNER)
    assert project.read("volume", "block") == 25000
    with pytest.raises(ValueError, match="mass unavailable"):
        project.read("mass", "block")
