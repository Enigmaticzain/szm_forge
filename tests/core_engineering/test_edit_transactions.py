"""Differential and failure controls for the sole incremental edit."""
from concurrent.futures import CancelledError, ThreadPoolExecutor
from threading import Event

import pytest
from jsonschema import ValidationError
from cad_service.part_contract import PartContractError

from experimental.core_engineering import project as commands, storage
from experimental.core_engineering.benchmark import fixture, placement
from experimental.core_engineering.demo import OWNER, request
from experimental.core_engineering.dependencies import Graph
from experimental.core_engineering.project import Project, envelope


def move(i, x):
    return dict(op="move", id=f"i{i}", placement=placement(x))


def test_equivalence_with_full_edits_and_calculations(monkeypatch, tmp_path):
    # Only time is nondeterministic. Compare every authored and computed value.
    monkeypatch.setattr(commands, "utc_now", lambda: "2026-12-24T12:00:00Z")
    state = envelope("p", fixture(12))
    state["retired"] = ["old2", "old1"]
    fast, full = Project(state), Project(state, incremental=False)
    definition = state["parts"]["definitions"][0]["definitionId"]
    rotate = move(11, 0)
    rotate["placement"].update(unit="m", rotation=dict(axis=dict(x=1, y=2, z=3), angleDeg=75))
    undo, redo = {"op": "undo"}, {"op": "redo"}
    remove = {"op": "remove", "id": "i3"}
    change = {"op": "dimension", "id": definition, "axis": "width", "value": 66, "unit": "mm"}
    for ops in [[move(0, 0)], [undo], [redo], [rotate], [undo], [redo], [change], [remove],
                [move(11, 200)], [undo], [undo], [redo], [redo], [move(0, 2), move(1, 8)],
                [undo], [undo], [move(6, .25)]]:
        command = request(fast, *ops)
        previous = fast.snapshot()
        preview = fast.preview(OWNER, command)
        assert previous == fast.snapshot()
        assert preview == fast.commit(OWNER, command) == full.commit(OWNER, command)
        actual = fast.snapshot()
        assert actual == full.snapshot()
        fresh = Project(actual)
        for row in actual["parts"]["occurrences"]:
            for metric in ("bounds", "inertia"):
                key = (metric, row["instanceId"])
                assert fast.read(*key) == full.read(*key) == fresh.read(*key)
        for metric in ("volume", "mass"):
            assert fast.read(metric, definition) == fresh.read(metric, definition)
    assert fast.commit(OWNER, command) == preview
    with pytest.raises(ValueError, match="empty history"):
        fast.commit(OWNER, request(fast, redo))
    path = tmp_path / "project"
    storage.save(fast, path)
    restored = storage.open_copy(path)
    assert restored.snapshot() == fast.snapshot()
    assert restored.read("bounds", "i6") == fast.read("bounds", "i6")
    assert restored.commit(OWNER, command) == preview


def test_staged_failures_leave_graph_and_history_intact(monkeypatch):
    project = Project(envelope("p", fixture(100)))
    value = project.read("inertia", "i99")
    state = project.snapshot()
    command = request(project, move(99, 900))
    original_refresh = Graph.refresh

    def interrupt(self, changes):
        assert original_refresh(self, changes) == {("inertia", "i99"), ("bounds", "i99")}
        raise InterruptedError("after downstream invalidation")

    with monkeypatch.context() as patch:
        patch.setattr(Graph, "refresh", interrupt)
        with pytest.raises(InterruptedError):
            project.commit(OWNER, command)
    with pytest.raises(CancelledError):
        project.commit(OWNER, command, cancelled=lambda: True)
    assert project.snapshot() == state
    assert project.read("inertia", "i99") == value
    with pytest.raises(ValueError, match="empty history"):
        project.commit(OWNER, request(project, {"op": "undo"}))
    receipt = project.commit(OWNER, command)
    command["ops"][0]["placement"]["translation"]["x"] = 0
    receipt["invalidated"].clear()
    moved = project.snapshot()
    assert moved["parts"]["occurrences"][99]["placement"] == placement(900)
    assert len(moved["audit"][-1]["invalidated"]) == 2
    with pytest.raises(CancelledError):
        project.commit(OWNER, request(project, {"op": "undo"}), cancelled=lambda: True)
    assert project.snapshot() == moved
    project.commit(OWNER, request(project, {"op": "undo"}))
    assert project.read("inertia", "i99") == value


@pytest.mark.parametrize("cancel", [True, False])
def test_reader_excludes_partially_staged_edits(cancel):
    project = Project(envelope("p", fixture(10)))
    staged, resume, reading = Event(), Event(), Event()
    command = request(project, move(0, 200))
    project.read("bounds", "i0")

    def pause():
        staged.set()
        assert resume.wait(5)
        return cancel

    def reader():
        reading.set()
        return project.snapshot(), project.read("bounds", "i0")

    with ThreadPoolExecutor(max_workers=2) as pool:
        write = pool.submit(project.commit, OWNER, command, cancelled=pause)
        assert staged.wait(5)
        read = pool.submit(reader)
        assert reading.wait(5)
        assert not read.done()
        resume.set()
        if cancel:
            with pytest.raises(CancelledError):
                write.result()
        else:
            assert write.result()["revision"] == 2
        snap, bounds = read.result()
    assert snap["revision"] == (1 if cancel else 2)
    assert bounds == Project(snap).read("bounds", "i0")


@pytest.mark.parametrize("incremental", [True, False])
def test_move_contract_rejects_invalid_data_and_revision_overflow(incremental):
    state = envelope("p", fixture(2))
    state["parts"]["occurrences"][1]["revision"] = 2**53 - 1
    project = Project(state, incremental=incremental)
    for op in [move(2, 13), move(1, 11), move(0, True), move(0, float("nan")),
               move(0, 2) | {"extra": 0},
               move(0, 2) | {"placement": placement(2) | {"frame": "other"}},
               move(0, 2) | {"placement": placement(2) | {"unknown": 0}},
               move(0, 2) | {"placement": placement(2) | {"unit": "N"}}]:
        with pytest.raises((ValueError, PartContractError)):
            project.commit(OWNER, request(project, op))
    with pytest.raises(ValidationError):
        project.commit(OWNER, request(project, move(0, 2)) | {"id": " "})
    assert project.snapshot() == state


def test_indexed_sequence_across_reopen_and_interrupted_history(monkeypatch, tmp_path):
    """Replay several edit sessions against a full writer and cold graph."""
    monkeypatch.setattr(commands, "utc_now", lambda: "2026-12-27T10:00:00Z")
    n = 48
    state = envelope("sequence", fixture(n))
    fast, full = Project(state), Project(state, incremental=False)
    path, token = tmp_path / "draft", None
    for batch in range(3):
        # Repeatedly change the same identity, switch units, exercise both
        # history directions and force the non-indexed multi-edit path.
        turn = move(n-1, .1*(batch+1))
        turn["placement"].update(unit="m", rotation=dict(axis=dict(x=1, y=2, z=3), angleDeg=35+batch))
        for ops in ([move(0, 9+batch)], [turn], [move(n-1, 35+batch)],
                    [{"op": "undo"}], [{"op": "redo"}],
                    [move(1, 51+batch), move(2, 52+batch)], [{"op": "undo"}], [{"op": "redo"}]):
            action = request(fast, *ops)
            with pytest.raises(CancelledError):
                fast.commit(OWNER, action, cancelled=lambda: True)
            assert fast.snapshot() == full.snapshot()
            assert fast.commit(OWNER, action) == full.commit(OWNER, action)
            assert fast.snapshot() == full.snapshot()
            for i in range(n):
                for metric in ("bounds", "inertia"):
                    assert fast.read(metric, f"i{i}") == full.read(metric, f"i{i}")
        token = storage.save(fast, path, expected_digest=token)
        fast = storage.open_copy(path)
        assert fast.snapshot() == full.snapshot()
        full = Project(full.snapshot(), incremental=False)
        for i in range(n):
            for metric in ("bounds", "inertia"):
                assert fast.read(metric, f"i{i}") == full.read(metric, f"i{i}")
