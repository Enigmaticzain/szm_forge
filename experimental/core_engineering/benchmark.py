"""Bounded, one-worker Linux metadata benchmark. Run from the repository root."""
import json
import cProfile
import pstats
import platform
import resource
import statistics
import subprocess
import sys
import time
from importlib.metadata import version

from ai_service.solvers.contracts import sha256_snapshot
from cad_service.part_contract import document_payload_for_definition, load_part_contract
from cad_service.result_validity import ResultRequestRegistry, result_is_current

from .dependencies import calculations
from .project import Actor, Project, envelope, index

SIZES = (10, 100, 1_000, 10_000, 100_000)
REPEATS = 3


def placement(x):
    return dict(frame="world", unit="mm", translation=dict(x=x, y=0, z=0))


def fixture(n):
    parts = load_part_contract()
    definition = parts["definitions"][0]["definitionId"]
    parts["occurrences"] = [
        dict(instanceId=f"i{i}", name="Plate", definitionId=definition, revision=1,
             placement=placement(150 * i))
        for i in range(n)
    ]
    parts.pop("fixture")
    return parts


def measure(n, *, incremental=True, verify=False):
    metrics = {}

    def time_call(name, operation, runs=1):
        start = time.perf_counter_ns()
        for _ in range(runs):
            output = operation()
        metrics[name] = (time.perf_counter_ns() - start) / runs / 1e6
        return output

    parts = time_call("fixture", lambda: fixture(n))
    rows = parts["occurrences"]
    target = rows[-1]["instanceId"]
    by_id = time_call("index", lambda: index(rows, "instanceId"))
    match = time_call("scan", lambda: next(r for r in rows if r["instanceId"] == target))
    found = time_call("lookup", lambda: by_id[target], 10_000)
    if found is not match:
        raise RuntimeError("index and scan disagree")

    project = time_call("create", lambda: Project(envelope("p", parts)))
    data = time_call("snapshot", project.snapshot)
    del project
    raw = time_call("serialize", lambda: json.dumps(data, separators=(",", ":"), allow_nan=False))
    restored = time_call("parse", lambda: json.loads(raw))
    if restored != data:
        raise RuntimeError("metadata round trip failed")

    definition = parts["definitions"][0]
    doc = dict(id="plate", revision=1, **document_payload_for_definition(definition))
    registry = ResultRequestRegistry()
    request = registry.begin(doc, "mass")
    evidence = registry.publish(doc, request, {"mass_kg": 0.56664})
    current = time_call("cad_mass_valid", lambda: result_is_current(doc, evidence), 100)
    if not current or result_is_current(dict(doc, density_kg_m3=1), evidence):
        raise RuntimeError("CAD mass validity failed")

    project = time_call("rebuild", lambda: Project(restored, incremental=incremental))
    before = project.read("bounds", "i0")
    sibling = project.read("bounds", "i1")
    actor = Actor("user", frozenset({"move", "redo", "undo"}))
    snapshots = []
    for revision, op, expected_min in [
        (1, dict(op="move", id="i0", placement=placement(20)), -40),
        (2, dict(op="undo"), -60),
        (3, dict(op="redo"), -40),
    ]:
        command = dict(id=f"c{revision}", project="p", expected=revision, ops=[op])
        receipt = time_call(op["op"], lambda: project.commit(actor, command))
        if receipt["invalidated"] != [["bounds", "i0"], ["inertia", "i0"]]:
            raise RuntimeError("unexpected invalidation")
        if project.read("bounds", "i0")[0][0] != expected_min or project.read("bounds", "i1") != sibling:
            raise RuntimeError("incorrect position after " + op["op"])

        if verify:
            # Outside the timed region. Compare *every* authored row across
            # both algorithms. Wall-clock audit stamps necessarily differ.
            state = project.snapshot()
            for entry in state["audit"]:
                entry.pop("time")
            snapshots.append(sha256_snapshot(state))
            del state

    # Isolate Graph.refresh from transaction validation and copying.
    graph = calculations(parts)
    if graph.read(("bounds", "i0")) != before:
        raise RuntimeError("graph baseline mismatch")
    changes = {("pose", "i0"): placement(20)}
    affected = time_call("invalidate", lambda: graph.refresh(changes))
    updated = time_call("recompute", lambda: graph.read(("bounds", "i0")))
    if affected != {("bounds", "i0"), ("inertia", "i0")} or updated != project.read("bounds", "i0"):
        raise RuntimeError("incremental result mismatch")

    result = dict(ms=metrics, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  json_bytes=len(raw.encode()))
    if verify:
        result["state_digests"] = snapshots
    return result


def summary(n):
    runs = [json.loads(subprocess.check_output(
        [sys.executable, "-m", "experimental.core_engineering.benchmark", str(n)], text=True,
    )) for _ in range(REPEATS)]
    first = runs[0]
    if any(r["json_bytes"] != first["json_bytes"] for r in runs):
        raise RuntimeError("fixture size drift")

    def stats(values):
        return [round(statistics.median(values), 7), round(max(values), 7)]

    return dict(n=n, json_bytes=first["json_bytes"],
                peak_rss_kib=stats([r["peak_rss_kib"] for r in runs]),
                ms={k: stats([r["ms"][k] for r in runs]) for k in first["ms"]})


def compare_edits():
    """Matched full and incremental runs in fresh processes, one worker at a time."""
    for n in SIZES[1:]:
        runs = {mode: json.loads(subprocess.check_output(
            [sys.executable, "-m", "experimental.core_engineering.benchmark", str(n), mode], text=True,
        )) for mode in ("full", "incremental")}
        if runs["full"]["state_digests"] != runs["incremental"]["state_digests"]:
            raise RuntimeError("incremental and full projects diverged")
        yield {"n": n, **runs}


def profile_move(incremental):
    project = Project(envelope("p", fixture(10_000)), incremental=incremental)
    actor = Actor("user", frozenset({"move"}))
    move = dict(id="c1", project="p", expected=1, ops=[dict(op="move", id="i0", placement=placement(20))])
    profile = cProfile.Profile()
    profile.runcall(project.commit, actor, move)
    pstats.Stats(profile).strip_dirs().sort_stats("cumulative").print_stats(25)


if __name__ == "__main__":
    if sys.argv[1:] == ["--compare"]:
        print(json.dumps(dict(python=platform.python_version(), samples=1,
                              results=list(compare_edits())), indent=2))
    elif sys.argv[1:] == ["--profile"]:
        for mode in (False, True):
            print(f"Incremental = {mode}")
            profile_move(mode)
    elif len(sys.argv) == 3 and int(sys.argv[1]) in SIZES and sys.argv[2] in {"full", "incremental"}:
        print(json.dumps(measure(int(sys.argv[1]), incremental=sys.argv[2] == "incremental", verify=True)))
    elif len(sys.argv) == 2 and int(sys.argv[1]) in SIZES:
        print(json.dumps(measure(int(sys.argv[1]))))
    elif len(sys.argv) == 1:
        print(json.dumps(dict(
            scope="Lightweight V1 metadata, one shared 005 plate. No rendering or kernel.",
            runs=REPEATS, stats=["median", "maximum"], python=platform.python_version(),
            os=platform.freedesktop_os_release()["PRETTY_NAME"], machine=platform.machine(),
            packages={k: version(k) for k in ("numpy", "jsonschema")},
            results=[summary(n) for n in SIZES],
        ), indent=2))
    else:
        raise SystemExit("Supply one size from " + str(SIZES) + " or omit for full report")
