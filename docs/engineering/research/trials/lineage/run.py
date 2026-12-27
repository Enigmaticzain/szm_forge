"""Disposable CAD records and independent controls for the first four weeks."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
import json
import subprocess
import sys

from cad_service.documents import DocumentStore, DocumentStorageError, RevisionConflict
from cad_service.result_validity import StaleResultError

ROOT = Path(__file__).resolve().parents[5]


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


@contextmanager
def refuses(kind, message=""):
    try:
        yield
    except kind as exc:
        require(message in str(exc), f"expected {message}, received {exc}")
    else:
        raise AssertionError(f"expected {kind.__name__} for {message}")


def plate(width=80, height=6):
    return dict(kind="box", length=100, width=width, height=height)


def advance(store, doc, target):
    for rev in range(doc["revision"], target):
        doc = store.update(doc["id"], rev, name=f"plate-{rev + 1}")
    require(doc["revision"] == target, "unexpected fixture revision")
    return doc


def reopen(mode, *args):
    # Only this module's two local readers may run. Never execute a request or a fixture.
    result = subprocess.run(
        [sys.executable, "-B", "-m", "docs.engineering.research.trials.lineage.run", mode, *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    return json.loads(result.stdout)


def occurrence():
    from cad_service import part_contract as parts

    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        bolt = store.create("M8", dict(kind="fastener", part="hex_bolt", size="M8", length=40))
        definition = parts.definition_from_document(bolt, "bolt")
        points = [(0, 0), (80, 0), (80, 60), (0, 60)]
        copies = [
            dict(
                instanceId=f"bolt-{i}",
                definitionId="bolt",
                name="same" if i < 2 else f"other-{i}",
                revision=1,
                placement=dict(frame="world", unit="mm", translation=dict(x=x, y=y, z=0)),
            )
            for i, (x, y) in enumerate(points)
        ]
        contract = dict(
            contractVersion=1,
            defaultUnit="mm",
            worldFrame="world",
            definitions=[definition],
            occurrences=copies,
            results=[],
        )
        path = Path(root) / "instances.fixture"
        path.write_text(json.dumps(contract), encoding="utf-8")
        again = reopen("instances", str(path))
        require(
            again["definitions"] == [definition] and again["occurrences"] == copies,
            "identity drift",
        )
        moved = parts.update_occurrence_placement(
            again, "bolt-0", dict(copies[0]["placement"], translation=dict(x=5, y=0, z=0))
        )
        require(
            moved["occurrences"][1:] == copies[1:] and again["occurrences"] == copies,
            "sibling changed",
        )
        require(moved["occurrences"][0]["placement"]["translation"]["x"] == 5, "move lost")
        copies[1]["instanceId"] = copies[0]["instanceId"]
        with refuses(parts.PartContractError, "duplicate instanceId"):
            parts.validate_part_contract(contract)
        return dict(
            ids=len({row["instanceId"] for row in moved["occurrences"]}),
            definitions=len({row["definitionId"] for row in moved["occurrences"]}),
            moved_revision=moved["occurrences"][0]["revision"],
        )


def editors():
    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        doc = advance(store, store.create("plate", plate()), 13)
        key = doc["id"]
        barrier = Barrier(2, timeout=10)

        def edit(width):
            editor = DocumentStore(root)
            base = editor.get(key)
            require(base == doc, "divergent starting point")
            draft = plate(width)
            barrier.wait()
            try:
                applied = editor.update(key, 13, spec=draft)
            except RevisionConflict as conflict:
                require(
                    (conflict.expected_revision, conflict.current_revision) == (13, 14),
                    "wrong conflict",
                )
                return "loser", draft["width"]
            require(applied["revision"] == 14, "unexpected accepted revision")
            return "winner", width

        with ThreadPoolExecutor(max_workers=2) as pool:
            states = dict(pool.map(edit, [85, 90]))
        require(
            set(states) == {"winner", "loser"} and set(states.values()) == {85, 90},
            "silently lost update",
        )
        current = reopen("document", root, key)
        require(current["spec"] == plate(states["winner"]), "winner did not persist")
        require(current["write_audit"][:-1] == doc["write_audit"], "history changed")
        require(current["write_audit"][-1]["base_revision"] == 13, "wrong base")
        return dict(
            revision=current["revision"],
            writes=len(current["write_audit"]) - len(doc["write_audit"]),
            draft_separation=abs(states["winner"] - states["loser"]),
        )


def assembly(radius, family):
    bore = dict(
        kind="boolean", op="cut", a=plate(), b=dict(kind="cylinder", radius=radius, height=8)
    )
    bolt = dict(kind="fastener", part=family, size="M8", length=40, display="simplified")
    return dict(kind="assembly", items=[dict(id="plate", spec=bore), dict(id="bolt", spec=bolt)])


def verify_reopened(stored, response, *, mate_report):
    """This assembly has no mate rules. Only an empty, unverified view is possible."""
    require("mate_references" not in stored, "derived mate view persisted")
    expected = dict(stored)
    if mate_report:
        expected["mate_references"] = dict(
            status="valid",
            needs_repair=False,
            verified=False,
            mates=[],
            counts=dict(total=0, resolved=0, unresolved=0, legacy=0),
        )
    # Preserve JSON types too. Python equality alone treats 0 and False as equal.
    require(
        json.dumps(expected, sort_keys=True, allow_nan=False)
        == json.dumps(response, sort_keys=True, allow_nan=False),
        "reopen mismatch",
    )


def transaction():
    from fastapi.testclient import TestClient
    from cad_service import documents, main

    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        with patch.object(main, "DOCUMENT_STORE", store), TestClient(main.app) as app:
            created = app.post(
                "/cad/documents", json=dict(name="plate", spec=assembly(4.5, "hex_bolt"))
            )
            require(created.status_code == 201, created.status_code)
            old = advance(store, created.json(), 7)
            url = "/cad/documents/" + old["id"]
            path = Path(root) / (old["id"] + ".json")
            before = path.read_bytes()
            response = app.put(url, json=dict(expected_revision=7, spec=assembly(5, "missing")))
            require(
                response.status_code == 422 and path.read_bytes() == before,
                "partial invalid transaction",
            )
            # Fail only this module's final rename in the disposable directory.
            with patch.object(documents, "os", wraps=documents.os) as disk:
                disk.replace.side_effect = OSError("injected rename failure")
                with refuses(DocumentStorageError, "injected rename failure"):
                    store.update(old["id"], 7, spec=assembly(5, "shcs"))
            require(
                path.read_bytes() == before and not list(Path(root).glob("*.tmp")), "partial write"
            )
            good = app.put(url, json=dict(expected_revision=7, spec=assembly(5, "shcs")))
            require(good.status_code == 200, good.status_code)
            record = reopen("document", root, old["id"])
            verify_reopened(
                record, good.json(), mate_report=hasattr(main, "_resolve_mate_references")
            )
            first, second = record["spec"]["items"]
            require(second["spec"]["part"] == "shcs", "lost replacement")
            return dict(
                revision=record["revision"],
                diameter=2 * first["spec"]["b"]["radius"],
                commits=len(record["write_audit"]) - len(old["write_audit"]),
            )


def delayed():
    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        doc = advance(store, store.create("plate", plate()), 7)
        key = doc["id"]
        old = store.begin_result_request(key, "volume", expected_revision=7)
        store.update(key, 7, spec=plate(height=8))
        store.cancel_result_request(old)
        new = store.begin_result_request(key, "volume", expected_revision=8)
        store.publish_result_request(key, new, dict(volume_mm3=64000, units="mm^3"))
        store.mark_mesh_current(key, 8)
        previous = store.get(key)
        with refuses(StaleResultError):
            store.publish_result_request(key, old, dict(volume_mm3=48000, units="mm^3"))
        with refuses(RevisionConflict):
            store.mark_mesh_current(key, 7)
        require(store.get(key) == previous, "stale callback changed persisted state")
        rows = DocumentStore(root).get_derived_results(key)
        require(
            len(rows) == 1 and rows[0]["valid"] and rows[0]["request_id"] == new.request_id,
            "stale result",
        )
        return dict(
            volume=rows[0]["value"]["volume_mm3"],
            revision=rows[0]["source_revision"],
            mesh_revision=previous["derived_mesh"]["source_revision"],
        )


def provenance():
    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        spec = dict(
            kind="assembly",
            items=[
                dict(id="plate", spec=plate(height=12)),
                dict(id="clearance", spec=plate(height=2)),
            ],
        )
        doc = store.create("envelope", spec)
        key = doc["id"]
        slot = store.begin_result_request(key, "required_height", dependencies=["geometry"])
        sources = {v["id"]: v["spec"]["height"] for v in doc["spec"]["items"]}
        store.publish_result_request(
            key, slot, dict(sources_mm=sources, total_mm=sum(sources.values()))
        )
        (stored,) = DocumentStore(root).get_derived_results(key)
        require(
            stored["valid"] and stored["value"]["sources_mm"] == {"plate": 12, "clearance": 2},
            "lost lineage",
        )
        changed = deepcopy(spec)
        changed["items"][1]["spec"]["height"] = 3
        store.update(key, 1, spec=changed)
        (old,) = DocumentStore(root).get_derived_results(key)
        require(
            not old["valid"] and old["value"] == stored["value"],
            "stale calculation retained as valid",
        )
        return dict(
            height=old["value"]["total_mm"],
            sources=len(old["value"]["sources_mm"]),
            input_revision=old["source_revision"],
        )


def mates():
    from cad_service.standard_parts import FastenerSpec
    from cad_service.thread_records import describe_threaded_part, check_thread_compatibility

    def record(size="M8 × 1.25", nut=False, left=False):
        return describe_threaded_part(
            FastenerSpec(
                part="hex_nut" if nut else "hex_bolt",
                size=size,
                tolerance_class="6H" if nut else "6g",
                left_hand=left,
            )
        )

    bolt, nut, opposite = record(), record(nut=True), record(left=True)
    match = check_thread_compatibility(bolt, nut)
    require(match["verdict"] == "compatible", "coarse pair")
    fine = record("M8x1")
    require(fine["revision"] != bolt["revision"], "edit identity unchanged")
    for changed, reason in ((fine, "PITCH"), (opposite, "HAND")):
        issue = check_thread_compatibility(changed, nut)
        require(
            issue["verdict"] == "incompatible"
            and [i["code"] for i in issue["issues"]] == ["E_THREAD_" + reason + "_MISMATCH"],
            reason,
        )

    def thread(row):
        return row["ports"][0]["thread"]

    def travel(row):
        port = thread(row)
        require(port["lead"]["unit"] == "m", "SI lead")
        return {"left": -1, "right": 1}[port["hand"]] * 4 * 1000 * port["lead"]["value"]

    require(
        thread(opposite)["tolerance"]["class"] == "6g"
        and thread(opposite)["tolerance"]["diameterLimits"] is None,
        "unexpected fit claim",
    )
    return dict(
        right=travel(bolt),
        left=travel(opposite),
        pitch_diameter=thread(bolt)["pitchDiameter"]["value"] * 1000,
        minor_diameter=thread(record("M8x1", nut=True))["minorDiameter"]["value"] * 1000,
    )


def density():
    from fastapi.testclient import TestClient
    from cad_service import main
    from ai_service.solvers.units import convert_value
    from ai_service.solvers.errors import SolverError

    with refuses(SolverError):
        convert_value(2.7, "kg/m^2", "kg/m^3")
    rho = convert_value(2.7, "g/cm^3", "kg/m^3")
    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        with patch.object(main, "DOCUMENT_STORE", store), TestClient(main.app) as app:
            create = app.post(
                "/cad/documents",
                json=dict(name="block", spec=plate(width=100, height=10), density_kg_m3=7800),
            )
            require(create.status_code == 201, "create block")
            url = "/cad/documents/" + create.json()["id"]

            def sample(kind, revision):
                return app.post(
                    url + "/derived/recompute",
                    json=dict(kind=kind, result_id=kind, expected_revision=revision),
                )

            before = sample("mass", 1).json()["value"]["mass_kg"]
            volume = sample("volume", 1).json()["value"]["volume_mm3"]
            edit = app.put(url, json=dict(expected_revision=1, density_kg_m3=rho))
            require(
                edit.status_code == 200
                and edit.json()["material_snapshot"]["density"]["status"] == "assumption",
                "density provenance",
            )
            states = {r["kind"]: r["valid"] for r in app.get(url + "/derived").json()["results"]}
            require(states == {"mass": False, "volume": True}, "wrong dependencies")
            after = sample("mass", 2).json()["value"]["mass_kg"]
            require(not app.get(url + "/derived").json()["recompute_required"], "stale grouping")
            cube = app.post(
                "/cad/mass-properties",
                json=dict(spec=dict(kind="box", length=10, width=10, height=10), density_kg_m3=rho),
            )
            require(cube.status_code == 200 and cube.json()["units"]["mass"] == "kg", "units")
            missing = app.put(
                url, json=dict(expected_revision=2, material_id="unregistered-fixture")
            )
            require(
                missing.status_code == 200
                and missing.json()["material_snapshot"]["density"]["status"] == "unknown",
                "unknown density",
            )
            require(sample("mass", 3).status_code == 422, "unknown mass presented as zero")
            return dict(
                density=rho,
                cube_mass=cube.json()["mass_kg"],
                block_volume=volume,
                mass_change=after - before,
            )


def impact_paths(graph, source):
    """Collect all distinct paths for this bounded example. Implicit records are forbidden."""
    import graphlib

    dangling = set().union(*graph.values()) - graph.keys()
    if dangling or source not in graph:
        raise ValueError("dangling dependency")
    paths = {source: [(source,)]}
    for node in graphlib.TopologicalSorter(graph).static_order():
        arrivals = [path + (node,) for parent in graph[node] for path in paths.get(parent, ())]
        if arrivals:
            paths[node] = arrivals
    del paths[source]
    return paths


def dependencies():
    import graphlib

    source = Path(graphlib.__file__).read_bytes()
    digest = sha1(f"blob {len(source)}\0".encode() + source, usedforsecurity=False).hexdigest()
    require(
        digest == "9512865a8e509e5c7ce00161d977eb711898043c", "unreviewed graphlib implementation"
    )
    graph = {
        "pitch": [],
        "helix": ["pitch"],
        "mate": ["pitch", "helix"],
        "drawing": ["helix", "mate"],
        "stock": [],
    }
    paths = impact_paths(graph, "pitch")
    require(set(paths) == {"helix", "mate", "drawing"}, "incorrect impact")
    require(
        set(paths["drawing"])
        == {
            ("pitch", "helix", "drawing"),
            ("pitch", "mate", "drawing"),
            ("pitch", "helix", "mate", "drawing"),
        },
        "causal path",
    )
    with refuses(ValueError, "dangling dependency"):
        impact_paths({**graph, "helix": ["missing"]}, "pitch")
    cycle = graphlib.TopologicalSorter({"A": ["C"], "B": ["A"], "C": ["B"], "width": []})
    try:
        cycle.prepare()
    except graphlib.CycleError as error:
        loop = error.args[1]
        require(loop[0] == loop[-1] and set(loop) == {"A", "B", "C"}, "cycle witness")
    else:
        raise AssertionError("feedback loop scheduled")
    require(cycle.get_ready() == ("width",), "independent width unavailable")
    cycle.done("width")
    require(not cycle.is_active(), "feedback edge released")

    def evaluate(failed):
        sorter = graphlib.TopologicalSorter({"bore": [], "shaft": [], "gap": ["bore", "shaft"]})
        sorter.prepare()
        values = {}
        visits = []
        while sorter.is_active():
            ready = sorter.get_ready()
            if not ready:
                break
            for item in ready:
                if item == failed:
                    continue
                visits.append(item)
                if item == "gap":
                    values[item] = values["bore"] - values["shaft"]
                else:
                    values[item] = {"bore": 20.03, "shaft": 19.98}[item]
                sorter.done(item)
        return visits, values

    for failed in ("shaft", "bore"):
        nodes, results = evaluate(failed)
        require("gap" not in results and "gap" not in nodes, "used stale clearance")
    visits, results = evaluate(None)
    require(visits[-1] == "gap" and visits.count("gap") == 1, "double rebuild")
    return dict(
        affected=len(paths),
        drawing_paths=len(paths["drawing"]),
        cycle_size=len(set(loop)),
        clearance=results["gap"],
        rebuilds=visits.count("gap"),
    )


def reject_inches(store, key, path, bad):
    from cad_service.documents import DocumentError

    # The newer store validates authored units before schema reconstruction.
    errors = {
        f"cannot read CAD document {path.name}: unsupported unit 'in'",
        "unsupported CAD document unit 'in'; the kernel authors specs in mm",
    }
    try:
        store.get(key)
    except DocumentError as exc:
        require(str(exc) in errors, f"unexpected reason for inch rejection: {exc}")
    else:
        raise AssertionError("inch record accepted")
    require(path.read_bytes() == bad, "destructive migration")


def migration():
    from ai_service.solvers.units import convert_value

    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        key = "3a12edcc-5265-48f7-90d5-7aa7ee7f0903"
        source = dict(
            id=key,
            name="legacy plate",
            schema_version=1,
            unit="mm",
            revision=7,
            spec=plate(height=10),
        )
        frozen = json.dumps(source, sort_keys=True).encode()
        path = Path(root) / (key + ".json")
        path.write_bytes(frozen)
        first = store.get(key)
        migrated = path.read_bytes()
        second = reopen("document", root, key)
        require(first == second and migrated == path.read_bytes(), "migration repeated")
        require(
            first["unit"] == "mm" and first["revision"] == 7 and first["spec"] == source["spec"],
            "geometry changed",
        )

        # Explicit import preflight. Forge itself defaults a missing v1 unit to mm.
        def project(raw):
            doc = json.loads(raw)
            if doc.get("unit") != "mm":
                raise ValueError("unknown length context")
            return convert_value(doc["spec"]["height"], doc["unit"], "m")

        missing = dict(source)
        del missing["unit"]
        with refuses(ValueError, "unknown length context"):
            project(json.dumps(missing))
        bad = json.dumps(dict(source, unit="in")).encode()
        path.write_bytes(bad)
        reject_inches(store, key, path, bad)
        return dict(
            original=project(frozen), reopened=project(migrated), revision=second["revision"]
        )


RUNNERS = dict(
    zip(
        (f"EXP-{i:04}" for i in range(271, 280)),
        (
            occurrence,
            editors,
            transaction,
            delayed,
            provenance,
            mates,
            density,
            dependencies,
            migration,
        ),
        strict=True,
    )
)


def run(experiment):
    return {experiment: RUNNERS[experiment]()}


if __name__ == "__main__":
    if sys.argv[1] == "document":
        data = DocumentStore(sys.argv[2]).get(sys.argv[3])
    elif sys.argv[1] == "instances":
        from cad_service.part_contract import load_part_contract

        data = load_part_contract(sys.argv[2])
    else:
        raise SystemExit("Run a registered experiment through trials.revalidate")
    print(json.dumps(data, allow_nan=False))
