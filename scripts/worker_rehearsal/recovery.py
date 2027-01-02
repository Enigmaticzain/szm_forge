"""Lossy display hints may trigger one refresh. They never supply evidence."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import annual_runtime as runtime, closeout, returns, simulate_annual as sim
from .lab import commit, fixture, git
from .preflight import rehearsal, require


def refresh(root, group, hints, **options):
    # Rebuild even with no notifications. No saved position, clock or ordering assumption.
    count = sum(1 for _ in hints)
    raw = (root / ".git/snapshot.json").read_bytes()
    snapshot = returns.parse(raw)
    return rehearsal(root, group, snapshot, **options), max(0, count - 1)


def challenges(snapshot):
    source, other, *_, gate = snapshot["entries"]
    for name, index, changes in [
        ("two writers", 0, dict(writers=source["writers"] + ["fixture-other"])),
        ("duplicate return", 1, dict(head=source["head"])),
        ("changed source", 0, dict(head=other["head"])),
        ("stale return", 0, dict(review=source["review"] | {"head": other["head"]})),
        ("failed CI", 0, dict(checks=False)),
        ("wrong environment", 0, dict(environment="incorrect host")),
        ("denied rights", 0, dict(rights=False)),
        ("scope overlap", 1, dict(scope=source["scope"])),
        ("dependency drift", 0, dict(inputs=[])),
        ("self review", -1, dict(review=gate["review"] | {"reviewer": gate["writers"][0]})),
        ("stale candidate", -1, dict(head=source["head"])),
    ]:
        value = deepcopy(snapshot)
        value["entries"][index].update(changes)
        yield name, value, {}
    for name, options in [("missing permission", dict(permission="read")),
                          ("partial fetch", dict(partial=True))]:
        yield name, snapshot, options


def graph(root):
    def node(s, *parents):
        return commit(root, str(s), parents, seconds=s)

    base = node(900)
    draft = node(800, base)
    final = node(100, draft)
    main = node(20, base, final)
    fork = node(10, draft)
    after = node(500, main)
    refreshed = node(1, fork, main)
    with patch.object(closeout, "git", lambda *args: git(root, *args)):
        for tip, expected in [(fork, True), (refreshed, True), (after, False)]:
            require(closeout.depends_on_topic(final, tip, main) is expected, "Lost fork with skewed dates")

    def delivery(marker):
        build = [main, "main", "push", "1", 10, 2, "", "completed", "success"]
        title = f"delivery {main} build 10 attempt 2"
        run = [after, "main", "workflow_run", "2", 11, 1, title, "completed", "success"]
        job = [after, 11, 1, "delivery", "completed", "success", ["Verified assignment " + marker]]
        with patch.object(closeout, "pages", side_effect=[[build], [run], [job]]):
            closeout.verify_delivery(main)

    try:
        delivery(final)
    except ValueError as error:
        require("Await successful delivery" in str(error), "Unexpected package refusal")
    else:
        raise AssertionError("Wrong receiving package credited")
    delivery(main)
    # Interrupt after archive, before the durable cleanup comment. Dry reads only.
    tag = f"{final}\trefs/tags/archive/2023-11-14/fixture/topic"
    with patch.object(closeout, "git", return_value=tag):
        closeout.archive("fixture/topic", final, False)
        try:
            closeout.archive("fixture/topic", refreshed, False)
        except ValueError:
            pass
        else:
            raise AssertionError("Stale archive accepted")
    with patch.object(closeout, "pages", side_effect=[[], [[closeout.OWNER, "fixture recorded"]]]):
        try:
            closeout.comment(None, 1, "fixture recorded", False)
        except ValueError as exc:
            require("Missing cleanup record" in str(exc), "Unexpected interruption")
        else:
            raise AssertionError("Accidental closure")
        closeout.comment(None, 1, "fixture recorded", False)
    return dict(cleanup="Preserve tips and resume the missing comment on the same PR",
                package="Repeat delivery for the receiving merge and latest attempt",
                fork="Preserve the dependent branch, including after refresh")


def faults(group):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        snapshot = fixture(root, group)
        original = (root / ".git/snapshot.json").read_bytes()
        expected, _ = refresh(root, group, [])
        require(expected["result"] == "consistent fixture", str(expected))
        failures = {}
        for name, damaged, options in challenges(snapshot):
            slow, fast = [rehearsal(root, group, damaged, flag, **options) for flag in (False, True)]
            require(slow == fast and fast["result"] == "hold", name)
            failures[name] = fast
        # Lost event after a partial return batch. Discard transient state, replay from disk.
        path = root / ".git/snapshot.json"
        partial = deepcopy(snapshot)
        partial["entries"] = partial["entries"][:10]
        path.write_bytes(runtime.encoded(partial))
        interrupted, _ = refresh(root, group, [])
        require(interrupted["result"] == "hold" and "checked" not in interrupted, "Prefix credited")
        failures["interruption"] = interrupted
        path.write_bytes(original)
        moved = deepcopy(snapshot)
        previous = moved["entries"][-1]["head"]
        moved["entries"][-1]["head"] = commit(root, "new tip after review", [previous])
        stale = rehearsal(root, group, moved)
        require(stale["result"] == "hold" and "independent replay" in stale["repair"],
                "Stale replay survived a change of commit identity")
        failures["same bytes new head"] = stale
        rebuilt, folded = refresh(root, group, ["B", "1", "1", "B"])
        require(rebuilt == expected and folded == 3, "Event order affected durable result")
        require(original == (root / ".git/snapshot.json").read_bytes(), "Altered work")
        return dict(checked=len(expected["checked"]), repairs=failures, coalesced=folded,
                    receiving=graph(root))


def boundaries():
    # The simulator is the only component that advances and only in memory.
    run = sim.replay()
    monthly = next(g for g in run.groups if g[0]["phase"] == 11)
    require(len(monthly) == 5 and all(row["id"] in run.accepted for row in monthly),
            "Monthly checkpoint not covered")
    try:
        run.reserve("68.001", "worker", "fixture/restart", run.base)
    except sim.Hold:
        pass
    else:
        raise AssertionError("Continued after 599B")
    fresh = sim.Simulation(run.groups)
    prior = sim.Handoff("57B.001", "fixture/prior", "fixture/tree")
    try:
        fresh.bootstrap("owner", prior, None)
    except sim.Hold:
        require(fresh.index == -1, "Advanced without a verified bridge")
    else:
        raise AssertionError("Missing 57B accepted")
    require(run.index == 532 and len(run.accepted) == 10980 and run.released, "Incomplete simulation")
    require(list(run.handoffs)[-1] == "599B.001", "Unexpected terminal gate")
    return dict(monthly=monthly[-1]["id"], synthetic_gates=run.index, end="599B.001 stop", qualification="57B.001 separate")
