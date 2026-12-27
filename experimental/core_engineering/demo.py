"""Run from repository root with .venv-cad/bin/python -m experimental.core_engineering.demo."""
import json
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from cad_service.documents import DocumentStore
from cad_service.part_contract import definition_from_document

from .geometry import codec_roundtrip, dimensions_mm, step_exchange, verify_step
from .jobs import Jobs
from .project import Actor, Project, envelope
from .storage import open_copy, save
from .tools import Proposal, approve, volume_doc

OWNER = Actor("fixture-user", frozenset({"create", "insert", "joint", "editJoint", "dimension", "move",
                                         "material", "remove", "record", "approve", "undo", "redo"}))


def placement(x, unit="mm"):
    return dict(frame="world", unit=unit, translation=dict(x=x, y=0, z=0))


def request(project, *ops):
    state = project.snapshot()
    return dict(id=f'op-{state["revision"]}', project=state["id"], expected=state["revision"], ops=list(ops))


def fixture(directory):
    """Pin a real CAD source revision. Later edits are private project drafts against it."""
    source = DocumentStore(Path(directory) / "documents").create(
        "block", dict(kind="box", length=100, width=20, height=10), "synthetic", 7850)
    block = definition_from_document(source, "block")
    project = Project(envelope("machine"))
    operations = [dict(op="create", id="block", value=block)]
    for name, x in (("a", 200), ("b", 0)):
        item = dict(instanceId=name, definitionId="block", name=name, revision=1, placement=placement(x))
        operations.append(dict(op="insert", id=name, value=item))
    operations.append(dict(op="joint", id="guide", value=dict(id="guide", a="a", b="b", kind="slider")))
    project.commit(OWNER, request(project, *operations))
    return project


def roundtrip(project, path, token=None):
    original = project.snapshot()
    token = save(project, path, expected_digest=token)
    restored = open_copy(path)
    assert restored.snapshot() == original
    assert codec_roundtrip(original["parts"]) == original["parts"]
    return restored, token


def demonstrate(directory):
    package = Path(directory) / "fixture.json"
    project = fixture(directory)
    initial = project.read("mass", "block")
    assert project.read("volume", "block") == 20000 and isclose(initial * 2, .314, rel_tol=1e-12)
    original = project.snapshot()
    exchange = step_exchange(original["parts"]["definitions"][0], directory)
    step = dict(kind="asset", id="step-1", owner="block", version=1, source="synthetic", payload=exchange)
    project.commit(OWNER, request(project, dict(op="record", id=step["id"], value=step)))
    project, token = roundtrip(project, package)
    first = project.snapshot()
    verify_step(first["records"][0]["payload"], first["parts"]["definitions"][0], directory)
    first_bounds = project.read("bounds", "a")
    project.read("volume", "block")
    project.read("mass", "block")
    move = dict(op="move", id="a", placement=placement(.350, "m"))
    moved = project.commit(OWNER, request(project, move))
    assert moved["invalidated"] == [["bounds", "a"], ["inertia", "a"]]
    assert project.snapshot()["parts"]["occurrences"][1] == original["parts"]["occurrences"][1]
    assert isclose(project.read("bounds", "a")[0][0] - first_bounds[0][0], 150, rel_tol=1e-12)
    material = dict(op="material", id="block", materialId="synthetic", value=8, unit="g/cm^3")
    updated = project.commit(OWNER, request(project, material))
    assert updated["invalidated"] == [["inertia", "a"], ["inertia", "b"], ["mass", "block"]]
    assert project.read("volume", "block") == 20000 and isclose(project.read("mass", "block"), .16)

    change = dict(op="dimension", id="block", axis="length", value=120, unit="mm")
    with Jobs() as jobs:
        jid = jobs.start(volume_doc(project.snapshot(), "block"))
        edited = project.commit(OWNER, request(project, change))
        assert ["volume", "block"] in edited["invalidated"]
        late = jobs.complete(jid, lambda: volume_doc(project.snapshot(), "block"))
        assert late["state"] == "invalidated" and late["output"]["volume_mm3"] == 20000
        assert jobs.current(volume_doc(project.snapshot(), "block")) is None
    for action, expected in (("undo", 20000), ("redo", 24000)):
        project.commit(OWNER, request(project, dict(op=action)))
        assert project.read("volume", "block") == expected
    before = project.snapshot()
    try:
        project.commit(OWNER, request(project, move, change | {"value": -1}))
    except ValueError:
        assert project.snapshot() == before
    else:
        raise AssertionError("invalid size accepted")
    proposal = Proposal("machine", before["revision"], "proposal-1", "block", "height", 1.25, "cm")
    approve(project, proposal, proposal.preview(project), reviewer=OWNER)
    # Persist historical job evidence. Consumers must never read records as active results.
    record = dict(kind="evidence", owner="block", id=jid, version=1, source="synthetic", payload=late)
    project.commit(OWNER, request(project, dict(op="record", id=jid, value=record)))
    project, _ = roundtrip(project, package, token)
    final = project.snapshot()
    assert dimensions_mm(final["parts"]["definitions"][0]) == (120, 20, 12.5)
    assert project.read("volume", "block") == 30000
    assert isclose(project.read("mass", "block"), .24, rel_tol=1e-12)
    assert all(isclose(x, y, abs_tol=1e-10, rel_tol=1e-12) for x, y in
               zip(project.read("bounds", "a")[0], [290, -10, -6.25]))
    assert final["records"][-1]["payload"] == late
    try:
        verify_step(exchange, final["parts"]["definitions"][0], directory)
    except ValueError:
        pass
    else:
        raise AssertionError("obsolete STEP asset accepted")
    return dict(initialVolumeMm3=exchange["volume_mm3"], initialPairKg=initial * 2,
                kernel=exchange["kernel"], densitiesKgM3=[7850, 8000], source="synthetic",
                invalidations=[r["invalidated"] for r in (moved, updated, edited)],
                late=late["state"], reason=late["reason"], rollback=True,
                revision=final["revision"], finalVolumeMm3=project.read("volume", "block"),
                finalPairKg=2 * project.read("mass", "block"), boundsMm=project.read("bounds", "a"),
                limitations="Designed slider endpoints only. No contact or load solution.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    with TemporaryDirectory() as root:
        print(json.dumps(demonstrate(root), indent=2))
