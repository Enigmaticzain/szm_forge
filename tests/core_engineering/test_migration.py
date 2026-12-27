"""Opt-in shadow imports. No production file is a write target."""
from dataclasses import replace
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys

import pytest

from ai_service.solvers import PhysicsSimulationService, SolverError
from cad_service.documents import DocumentStore, DocumentStorageError
from cad_service.part_contract import FIXTURE_PATH, PartContractError, load_part_contract
from experimental.core_engineering import storage
from experimental.core_engineering.demo import OWNER, placement, request
from experimental.core_engineering.geometry import codec_roundtrip
from experimental.core_engineering.migration import (
    inspect_worker, rehearse, replay_simulated, simulated_record,
)
from experimental.core_engineering.twin import BuildSpec, Installation, Observation, Sensor


HISTORY = FIXTURE_PATH.parent / "document_revisions"
CAD = ("schema0-prototype", "schema1-baseline", "schema2-dependencies",
       "schema2-units", "schema3-integrated")
LEFT, RIGHT = "occ-plate-left", "occ-plate-right"
PLATE = "def-bolted-plate"


def source_copy(tmp_path, data, name="source.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return path


def assert_refused(path):
    raw = path.read_bytes()
    with pytest.raises((PartContractError, ValueError)):
        with rehearse(path, project_id="workshop"):
            pytest.fail("ambiguous or damaged input produced an editable candidate")
    assert path.read_bytes() == raw


@pytest.mark.parametrize("name", CAD)
def test_cad_generations(name, tmp_path):
    source = HISTORY / f"{name}.json"
    raw = source.read_bytes()
    doc = json.loads(raw)
    key = doc["id"]
    with rehearse(source, project_id="workshop") as trial:
        migrated = DocumentStore(trial.package.parent / "cad").get(key)
        assert migrated["schema_version"] == 3
        assert (migrated["unit"], migrated["coordinate_frame"]) == ("mm", "definition-local")
        assert migrated["write_audit"] == doc.get("write_audit", [])
        model = storage.open_copy(trial.package)
        state = model.snapshot()
        part, = state["parts"]["definitions"]
        assert part["source"] == {"kind": "cad-document", "documentId": key,
                                  "documentRevision": doc.get("revision", 1)}
        assert part["name"] == doc["name"] and part["spec"] == doc["spec"]
        assert not state["parts"]["occurrences"] and not state["parts"]["results"]
        evidence, = state["records"]
        assert evidence["owner"] == part["definitionId"] == f"def-{key}"
        assert evidence["payload"] == {"historical": True, "original": doc}
        assert model.read("volume", part["definitionId"]) == 36000
        if name == "schema0-prototype":
            assert part["material"] == {"materialId": None, "revision": 1}
            with pytest.raises(ValueError, match="unavailable"):
                model.read("mass", part["definitionId"])
        else:
            assert part["material"]["materialId"] == "MAT-STEEL"
            assert part["material"]["densityKgM3"] == 7850
            assert model.read("mass", part["definitionId"]) == pytest.approx(.2826, rel=1e-12, abs=1e-15)
        if name == "schema2-dependencies":
            record = migrated["derived_results"]["mass-request-1"]
            assert record["value"]["mass_kg"] == .2826
            assert record["validity"]["state"] == "stale"
        if name == "schema3-integrated":
            assert migrated["derived_results"]["summary"] == doc["derived_results"]["summary"]
            assert migrated["derived_results"]["state"] == "stale"  # incomplete summary
        restored = trial.restore_source()
        assert restored != source and restored.read_bytes() == raw
        # A production CAD read can upgrade in place. Give it a further copy
        # under its canonical store filename and keep the restored bytes.
        copyfile(restored, tmp_path / f"{key}.json")
        recovered = DocumentStore(tmp_path).get(key)
        for field in ("id", "revision", "name", "spec", "unit", "coordinate_frame",
                      "material_id", "density_kg_m3", "write_audit", "derived_results"):
            assert recovered.get(field) == migrated.get(field)
        assert restored.read_bytes() == raw
        with pytest.raises(FileExistsError):
            trial.restore_source()
    assert source.read_bytes() == raw and not trial.package.parent.exists()


@pytest.mark.parametrize("corrupt", [False, True])
def test_derived_input_and_audit_preserved_without_granting_authority(tmp_path, corrupt):
    doc = json.loads((HISTORY / "schema3-integrated.json").read_text())
    key = doc["id"]
    doc["write_audit"] = [{"actor": "reviewer", "revision": 4}]
    path = source_copy(tmp_path, doc, f"{key}.json")
    store = DocumentStore(tmp_path)
    token = store.begin_result_request(key, "volume", request_id="plate", expected_revision=4)
    value = {"volume_mm3": 36000, "units": "mm^3"}
    store.publish_result_request(key, token, value)
    if corrupt:
        doc = json.loads(path.read_bytes())
        doc["derived_result_records"]["plate"]["value"] = None
        source_copy(tmp_path, doc, path.name)
    raw = path.read_bytes()
    with rehearse(path, project_id="workshop") as trial:
        migrated = DocumentStore(trial.package.parent / "cad").get(key)
        record = migrated["derived_result_records"]["plate"]
        assert record["value"] == (None if corrupt else value)
        assert record["validity"]["state"] == ("stale" if corrupt else "current")
        assert migrated["write_audit"] == doc["write_audit"]
        project = storage.open_copy(trial.package)
        assert project.snapshot()["records"][0]["payload"]["original"] == json.loads(raw)
        assert project.read("volume", f"def-{key}") == 36000
        assert trial.restore_source().read_bytes() == raw
    assert path.read_bytes() == raw


@pytest.mark.parametrize("change", [
    {"id": "not-a-uuid"}, {"schema_version": 4}, {"schema_version": True}, {"name": ""},
    {"unit": "m"}, {"coordinate_frame": "world"}, {"revision": True}, {"requiredExtension": "v2"},
    {"schema_version": 2}, {"density_kg_m3": 7850}, {"material_id": "m", "density_kg_m3": -1},
    {"material_id": "m", "density_kg_m3": True}, {"material_id": " "},
])
def test_cad_refuses_ambiguous_sources(tmp_path, change):
    doc = json.loads((HISTORY / "schema0-prototype.json").read_text())
    assert_refused(source_copy(tmp_path, doc | change))


def test_cad_incomplete_material_keeps_identity_and_blocks_mass(tmp_path):
    doc = json.loads((HISTORY / "schema1-baseline.json").read_text())
    del doc["density_kg_m3"]
    with rehearse(source_copy(tmp_path, doc), project_id="workshop") as trial:
        model = storage.open_copy(trial.package)
        part, = model.snapshot()["parts"]["definitions"]
        assert part["material"] == {"materialId": "MAT-STEEL", "revision": 1}
        assert model.read("volume", part["definitionId"]) == 36000
        with pytest.raises(ValueError, match="unavailable"):
            model.read("mass", part["definitionId"])


def test_disagreeing_filename_identity(tmp_path):
    doc = json.loads((HISTORY / "schema1-baseline.json").read_text())
    other = json.loads((HISTORY / "schema2-units.json").read_text())
    assert_refused(source_copy(tmp_path, doc, other["id"] + ".json"))


@pytest.mark.parametrize("name", ["schema1-baseline", "schema3-integrated"])
def test_cad_in_memory_upgrade_is_insufficient(monkeypatch, name):
    def disk_full(store, document):
        raise DocumentStorageError("simulated write failure")

    path = HISTORY / f"{name}.json"
    raw = path.read_bytes()
    monkeypatch.setattr(DocumentStore, "_write", disk_full)
    with pytest.raises(ValueError, match="persist"):
        with rehearse(path, project_id="workshop"):
            pytest.fail("non-durable upgrade")
    assert path.read_bytes() == raw


def move(model):
    model.commit(OWNER, request(model, dict(op="move", id=LEFT, placement=placement(.15, "m"))))


def test_v1_duplicate_labels_explicit_metre_move_restore_both_formats(tmp_path):
    data = json.loads(FIXTURE_PATH.read_text())
    data["occurrences"][1]["name"] = data["occurrences"][0]["name"]
    source = source_copy(tmp_path, data)
    raw = source.read_bytes()
    with rehearse(source, project_id="workshop") as trial:
        model = storage.open_copy(trial.package)
        initial = model.snapshot()
        assert initial["parts"] == {k: v for k, v in data.items() if k != "description"}
        sibling = model.read("bounds", RIGHT)
        move(model)
        storage.save(model, trial.package, expected_digest=trial.digest)
        reopened = storage.open_copy(trial.package)
        assert reopened.snapshot() == model.snapshot()
        # Open the saved package with a new Python interpreter, then exercise
        # the application's TypeScript project file writer and reader.
        run = subprocess.run([
            sys.executable, "-B", "-c",
            "import json,sys; from experimental.core_engineering.storage import open_copy; "
            "print(json.dumps(open_copy(sys.argv[1]).snapshot()))", str(trial.package),
        ], capture_output=True, text=True, check=True, timeout=30)
        assert json.loads(run.stdout) == reopened.snapshot()
        parts = codec_roundtrip(reopened.snapshot()["parts"])
        left, right = parts["occurrences"]
        assert left["instanceId"] == LEFT and left["revision"] == 2
        assert left["placement"] == placement(.15, "m")
        assert right == data["occurrences"][1]
        assert reopened.read("bounds", LEFT) == [[90, -30, -5], [210, 30, 5]]
        assert reopened.read("bounds", RIGHT) == sibling
        assert reopened.read("mass", PLATE) == pytest.approx(.56664, rel=1e-12, abs=1e-15)
        assert parts["results"] == data["results"] and parts["definitions"] == data["definitions"]
        assert trial.restore_initial_package().snapshot() == initial
        restored = trial.restore_source()
        assert restored.read_bytes() == raw
        assert load_part_contract(restored) == initial["parts"]
    assert source.read_bytes() == raw


@pytest.mark.parametrize("case", ["occurrence", "definition", "orphan", "required", "nestedRequired",
                                  "ambiguous", "unit", "untrackedDensity", "future", "sourceFork"])
def test_v1_refuses_lossy_import(tmp_path, case):
    doc = json.loads(FIXTURE_PATH.read_text())
    part = doc["definitions"][0]
    left, right = doc["occurrences"]
    if case == "occurrence":
        right["instanceId"] = LEFT
    elif case == "definition":
        doc["definitions"].append(part)
    elif case == "sourceFork":
        doc["definitions"].append(part | {"definitionId": "different", "spec": part["spec"] | {"length": 5}})
    elif case == "orphan":
        right["definitionId"] = "missing"
    elif case == "required":
        doc["requires"] = ["future"]
    elif case == "nestedRequired":
        left["placement"]["requiredCalibration"] = "v2"
    elif case == "ambiguous":
        right["instanceId"] = PLATE
    elif case == "unit":
        part["unit"] = "m"
    elif case == "untrackedDensity":
        part["material"]["materialId"] = None
    else:
        doc["contractVersion"] = 2
    assert_refused(source_copy(tmp_path, doc))


def test_old_mass_cannot_fill_missing_density(tmp_path):
    doc = json.loads(FIXTURE_PATH.read_text())
    del doc["definitions"][0]["material"]["densityKgM3"]
    with rehearse(source_copy(tmp_path, doc), project_id="workshop") as trial:
        model = storage.open_copy(trial.package)
        assert model.snapshot()["parts"]["results"] == doc["results"]
        assert model.read("volume", PLATE) == 72000
        with pytest.raises(ValueError, match="unavailable"):
            model.read("mass", PLATE)


@pytest.mark.parametrize("raw", [b'{"name":"partial"', b'{"id":"a","id":"b"}',
                                 b'{"id":1e900}', b'["not a document"]', b'\xff'])
def test_unreadable_sources(tmp_path, raw):
    path = tmp_path / "damaged"
    path.write_bytes(raw)
    assert_refused(path)


def test_interrupt_then_corrupt_and_recover(monkeypatch):
    raw = FIXTURE_PATH.read_bytes()
    with rehearse(FIXTURE_PATH, project_id="workshop") as trial:
        path = trial.package
        prior = path.read_bytes()
        project = storage.open_copy(path)
        snapshot = project.snapshot()
        move(project)
        original_replace = os.replace

        def interrupt(source, target):
            if Path(target) == path:
                raise OSError("simulated power loss")
            original_replace(source, target)

        with monkeypatch.context() as patch:
            patch.setattr(os, "replace", interrupt)
            with pytest.raises(OSError, match="power loss"):
                storage.save(project, path, expected_digest=trial.digest)
        assert path.read_bytes() == prior
        storage.save(project, path, expected_digest=trial.digest)
        partial = path.read_bytes()[:128]
        path.write_bytes(partial)
        with pytest.raises(ValueError):
            storage.open_copy(path)
        assert trial.restore_initial_package().snapshot() == snapshot
        assert path.read_bytes() == partial
        assert trial.restore_source().read_bytes() == raw
    assert FIXTURE_PATH.read_bytes() == raw


def test_wrong_backup_never_overwrites_or_restores():
    with rehearse(FIXTURE_PATH, project_id="workshop") as trial:
        path = trial.package
        project = storage.open_copy(path)
        move(project)
        storage.save(project, path, expected_digest=trial.digest)
        path.with_name("candidate.json.bak").write_bytes(path.read_bytes())
        path.with_name("source.backup").write_bytes(b"broken")
        with pytest.raises(ValueError, match="initial"):
            trial.restore_initial_package()
        with pytest.raises(ValueError, match="damaged"):
            trial.restore_source()
        assert not path.with_name("recovered.json").exists()
        assert not path.with_name("restored.json").exists()


def test_worker_restart_unsealed_artifacts_are_evidence_only(tmp_path):
    with PhysicsSimulationService(tmp_path) as service:
        result = service.solve_and_wait("mechanism.spring.linear", {
            "stiffness": 1000., "displacement": .01,
        }, source_revision="r1")
        assert result.outputs["force"] == 10.
        folder = service.jobs.jobs_dir / result.job_id
    assert inspect_worker(folder, revision="r1") == "verified_read"
    assert inspect_worker(folder, revision="r2") == "STALE_REVISION"
    with pytest.raises(SolverError):
        inspect_worker(folder, revision="untracked")
    status = folder / "status.json"
    old = json.loads(status.read_bytes())
    del old["result_sha256"], old["request_sha256"]
    source_copy(folder, old, "status.json")
    before = {p: p.read_bytes() for p in folder.glob("*.json")}
    assert inspect_worker(folder, revision="r1") == "OUTPUT_VALIDATION_FAILED"
    assert all(path.read_bytes() == raw for path, raw in before.items())
    source_copy(folder, old | {"job_id": "other"}, "status.json")
    with pytest.raises(ValueError, match="identity"):
        inspect_worker(folder, revision="r1")


BUILD = BuildSpec("workshop", 1, "approval", "spec", "drawing", "bom", "process",
                  "tolerances", "material", "tool", "assembly", "qc")
INSTALLED = Installation(BUILD, "m1", 1, "9007199254740993", LEFT, "bearing-α", "inspect-1")
SENSOR = Sensor(INSTALLED, "probe", "bearing-face", "cal-1", "clock-a", 1, "K", 200, 500)
POINT = Observation(SENSOR, "reading-1", "simulated", "idle", 1000, 1002, 0, "K", 300., .1, "good")


def archive(snapshot, points, sensor=SENSOR):
    return simulated_record(snapshot, sensor, points, record_id="samples", freshness_ms=100, max_offset_ms=10)


def test_telemetry_reopens_in_arrival_order_and_replays_by_measurement_time():
    with rehearse(FIXTURE_PATH, project_id="workshop") as trial:
        project = storage.open_copy(trial.package)
        late = replace(POINT, observation_id="late", timestamp_ms=300, received_ms=1050, value=290.)
        row = archive(project.snapshot(), [POINT, late])
        project.commit(OWNER, request(project, dict(op="record", id="samples", value=row)))
        storage.save(project, trial.package, expected_digest=trial.digest)
        snapshot = storage.open_copy(trial.package).snapshot()
        assert snapshot["records"] == [row]
        stream = replay_simulated(snapshot, SENSOR, "samples")
        assert stream.replay(1049) == (POINT,)
        assert stream.replay(1050) == (late, POINT)
        assert stream.current(1050) == POINT and stream.current(1101) is None
        assert stream.native_preview(1050)["assetUUID"] == "m1"
        for other in (replace(SENSOR, installed=replace(INSTALLED, asset_id="other")),
                      SENSOR.recalibrated("cal-2")):
            with pytest.raises(ValueError, match="binding"):
                replay_simulated(snapshot, other, "samples")
        payload = snapshot["records"][0]["payload"]
        payload["requiredExtension"] = 2
        with pytest.raises(ValueError, match="binding"):
            replay_simulated(snapshot, SENSOR, "samples")
        del payload["requiredExtension"]
        payload["events"][0]["origin"] = "observed"
        with pytest.raises(ValueError):
            replay_simulated(snapshot, SENSOR, "samples")


def test_telemetry_rejects_wrong_project_asset_and_mixed_samples():
    with rehearse(FIXTURE_PATH, project_id="workshop") as trial:
        snapshot = storage.open_copy(trial.package).snapshot()
        for binding in (replace(INSTALLED, build=replace(BUILD, design_revision=2)),
                        replace(INSTALLED, build=replace(BUILD, project_id="other")),
                        replace(INSTALLED, occurrence_id="missing")):
            sensor = replace(SENSOR, installed=binding)
            with pytest.raises(ValueError, match="unknown"):
                archive(snapshot, [replace(POINT, sensor=sensor)], sensor)
        for bad in (POINT, replace(POINT, sensor=SENSOR.recalibrated("cal-2")),
                    replace(POINT, unit="Pa"), replace(POINT, origin="observed")):
            with pytest.raises(ValueError):
                archive(snapshot, [POINT, bad])


@pytest.mark.parametrize("source", ["legacy-document-unit", "document-unit"])
def test_staged_static_definition_with_unit_provenance(tmp_path, source):
    doc = json.loads((HISTORY / "schema3-integrated.json").read_text())
    doc.update(family=None, unit_provenance={"unit": "mm", "source": source})
    original = source_copy(tmp_path, doc)
    with rehearse(original, project_id="workshop") as trial:
        model = storage.open_copy(trial.package)
        assert model.snapshot()["records"][0]["payload"]["original"] == doc
        assert model.read("volume", "def-" + doc["id"]) == 36000
        assert trial.restore_source().read_bytes() == original.read_bytes()
    for change in ({"family": {"revision": 1}}, {"unit_provenance": {"unit": "m", "source": source}},
                   {"unit_provenance": {"unit": "mm", "source": "family-definition"}},
                   {"unit_provenance": {"unit": "mm", "source": source, "requiredExtension": 1}}):
        assert_refused(source_copy(tmp_path, doc | change))
