"""Opt-in migration rehearsals for synthetic, single-writer copies only.

No live store is opened. Each trial owns a fresh temporary directory and has
no destination argument or production activation path.
"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from ai_service.solvers import FailureCode, PhysicsSimulationService, SolverError
from ai_service.solvers.contracts import sha256_snapshot
from ai_service.solvers.jobs import validate_identifier, validate_revision
from cad_service.bom_validation import positive
from cad_service.documents import DocumentStore
from cad_service.part_contract import definition_from_document, document_payload_for_definition

from . import storage
from .project import Project, envelope, index
from .twin import Observation, Stream


def _object(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=storage._unique)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    # Reject non-finite numbers, including overflow from a numeric exponent.
    json.dumps(value, allow_nan=False)
    return value


def _copy(raw, path):
    with path.open("xb") as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise OSError("incomplete copy")


def _archive_cad(root, raw, doc, source_stem, project_id):
    # An additive production migration can preserve extensions which the
    # experimental writer cannot interpret. Limit this trial to recognized
    # documents and reject ambiguous units before v0 can supply defaults.
    fields = {"id", "name", "schema_version", "revision", "spec", "material_id", "density_kg_m3",
              "unit", "coordinate_frame", "created_at", "updated_at", "drawing", "write_audit",
              "derived_mesh", "derived_results", "derived_result_records", "result_validity_version",
              "input_revisions"}
    version = doc.get("schema_version", 0)
    # Set 13 records even a static, non-family definition's unit source.
    # Never flatten an actual family or silently discard another required field.
    if version == 3 and "family" in doc and doc["family"] is None and doc.get("unit_provenance") in (
        {"unit": "mm", "source": "document-unit"},
        {"unit": "mm", "source": "legacy-document-unit"},
    ):
        fields.update(("family", "unit_provenance"))
    if (doc.keys() - fields or type(version) is not int or not 0 <= version <= DocumentStore.SCHEMA_VERSION
            or type(doc.get("id")) is not str or str(UUID(doc["id"])) != doc["id"]
            or type(doc.get("name")) is not str or not doc["name"].strip()
            or doc.get("unit", "mm") != "mm" or doc.get("coordinate_frame", "definition-local") != "definition-local"
            or type(doc.get("revision", 1)) is not int or (version > 0 and "revision" not in doc)
            or not isinstance(doc.get("spec"), dict)):
        raise ValueError("unsupported or ambiguous CAD source")
    # Verify incomplete material authority before even the staged CAD
    # reader can persist an upgraded source.
    material = doc.get("material_id")
    if material is not None and (type(material) is not str or not material.strip()):
        raise ValueError("invalid material identity")
    if doc.get("density_kg_m3") is not None:
        positive(doc["density_kg_m3"], "material density")
        if material is None:
            raise ValueError("density has no material identity")
    try:
        filename_id = UUID(source_stem)
    except ValueError:
        pass  # Descriptive fixture filename.
    else:
        if str(filename_id) != doc["id"]:
            raise ValueError("CAD filename and document identity disagree")
    folder = root / "cad"
    folder.mkdir()
    key = doc["id"]
    path = folder / f"{key}.json"
    _copy(raw, path)
    migrated = DocumentStore(folder).get(key)
    persisted = path.read_bytes()
    stored = _object(persisted)
    stored.setdefault("drawing", None)  # Reader default for pre-drawing v3.
    if (stored.get("schema_version") != DocumentStore.SCHEMA_VERSION or stored != migrated
            or DocumentStore(folder).get(key) != migrated or path.read_bytes() != persisted):
        raise ValueError("CAD migration did not persist cleanly")
    definition = definition_from_document(migrated)
    authored = document_payload_for_definition(definition)
    expected = dict(name=doc["name"], spec=doc["spec"], unit="mm", coordinate_frame="definition-local",
                    material_id=doc.get("material_id"), density_kg_m3=doc.get("density_kg_m3"))
    if (authored != expected or migrated["id"] != key or migrated["revision"] != doc.get("revision", 1)
            or migrated["write_audit"] != doc.get("write_audit", [])):
        raise ValueError("migration changed an authored field or journal")
    data = envelope(project_id)
    data["parts"]["definitions"].append(definition)
    # Keep old stamps and derived payloads available for inspection only.
    # A definition has no occurrence until an actual placement is supplied.
    data["records"].append(dict(id=f"history-{key}", owner=definition["definitionId"],
                                kind="evidence", source="cad-document", version=1,
                                payload={"historical": True, "original": doc}))
    return Project(data)


@dataclass(frozen=True)
class Trial:
    package: Path
    digest: str
    source_sha256: str

    def restore_source(self):
        """Restore original format bytes to a distinct, never-overwritten path."""
        raw = self.package.with_name("source.backup").read_bytes()
        if sha256(raw).hexdigest() != self.source_sha256:
            raise ValueError("damaged source backup")
        restored = self.package.with_name("restored.json")
        _copy(raw, restored)
        return restored

    def restore_initial_package(self):
        """Recover a single trial edit, retaining even a damaged working file."""
        previous = storage.open_copy(self.package.with_name(self.package.name + ".bak"))
        if sha256_snapshot(previous.snapshot()) != self.digest:
            raise ValueError("backup is not the initial trial revision")
        recovered = self.package.with_name("recovered.json")
        storage.save(previous, recovered)
        return storage.open_copy(recovered)


@contextmanager
def rehearse(path, *, project_id):
    """Shadow-read an assignment 005 V1 file or a historical CAD box."""
    source = Path(path)
    raw = source.read_bytes()
    doc = _object(raw)
    with TemporaryDirectory(prefix="forge-rehearsal-") as directory:
        root = Path(directory)
        backup = root / "source.backup"
        _copy(raw, backup)
        if "contractVersion" in doc:
            project = storage.import_fixture(backup, project_id)
            documents = {}
            for definition in doc["definitions"]:
                stamp = definition["source"]
                if stamp["kind"] == "cad-document":
                    if definition["unit"] != "mm":
                        raise ValueError("cannot verify a non-mm historical CAD definition")
                    key = (stamp["documentId"], stamp["documentRevision"])
                    payload = document_payload_for_definition(definition)
                    if documents.setdefault(key, payload) != payload:
                        raise ValueError("ambiguous CAD revision in V1 source")
        else:
            project = _archive_cad(root, raw, doc, source.stem, project_id)
        package = root / "candidate.json"
        token = storage.save(project, package)
        for _ in range(2):
            if storage.open_copy(package).snapshot() != project.snapshot():
                raise ValueError("project changed on reopen")
        try:
            yield Trial(package, token, sha256(raw).hexdigest())
        finally:
            if source.read_bytes() != raw:
                raise ValueError("source changed during rehearsal")


def inspect_worker(folder, *, revision):
    """Ask the production reader about a copied Plan 04 job. Never reseal it."""
    validate_revision(revision)
    folder = Path(folder)
    jid = validate_identifier(folder.name)
    files = {name: (folder / name).read_bytes()
             for name in ("request.json", "result.json", "status.json")}
    for raw in files.values():
        if _object(raw).get("job_id") != jid:
            raise ValueError("worker identity mismatch")
    if _object(files["status.json"]).get("state") != "SUCCEEDED":
        raise ValueError("only completed jobs can be rehearsed")
    with TemporaryDirectory(prefix="forge-worker-") as directory:
        copied = Path(directory) / "jobs" / jid
        copied.mkdir(parents=True)
        for name, raw in files.items():
            _copy(raw, copied / name)
        with PhysicsSimulationService(directory) as reader:
            try:
                reader.get_result(jid, require_revision=revision)
            except SolverError as error:
                if error.code not in (FailureCode.OUTPUT_VALIDATION_FAILED, FailureCode.STALE_REVISION):
                    raise
                outcome = error.code.value
            else:
                outcome = "verified_read"
        for name, raw in files.items():
            if (copied / name).read_bytes() != raw or (folder / name).read_bytes() != raw:
                raise ValueError("worker evidence changed during rehearsal")
        return outcome


def simulated_record(snapshot, sensor, points, *, record_id, freshness_ms, max_offset_ms):
    """Preserve arrival order and uncertainty. Never archive the lossy native plot."""
    installed = sensor.installed
    owner = installed.occurrence_id
    if (installed.build.project_id != snapshot["id"] or installed.build.design_revision != snapshot["revision"]
            or owner not in index(snapshot["parts"]["occurrences"], "instanceId")):
        raise ValueError("unknown project revision or installation")
    stream = Stream(sensor, "simulated", freshness_ms=freshness_ms, max_offset_ms=max_offset_ms)
    events = []
    for point in points:
        stream.append(point)
        event = asdict(point)
        del event["sensor"]
        events.append(event)
    return dict(id=record_id, owner=owner, kind="telemetry", version=1, source="simulated",
                payload=dict(binding=asdict(sensor), events=events, freshness_ms=freshness_ms,
                             max_offset_ms=max_offset_ms))


def replay_simulated(snapshot, sensor, record_id):
    """Require the host's original installation and calibration, including serials."""
    row = index(snapshot["records"])[record_id]
    data = row["payload"]
    installed = sensor.installed
    if (row["kind"] != "telemetry" or row["source"] != "simulated" or row["version"] != 1
            or set(data) != {"binding", "events", "freshness_ms", "max_offset_ms"}
            or installed.build.design_revision > snapshot["revision"]
            or installed.occurrence_id not in index(snapshot["parts"]["occurrences"], "instanceId")
            or installed.build.project_id != snapshot["id"] or row["owner"] != installed.occurrence_id
            or sha256_snapshot(data["binding"]) != sha256_snapshot(asdict(sensor))):
        raise ValueError("wrong telemetry binding")
    stream = Stream(sensor, "simulated", freshness_ms=data["freshness_ms"], max_offset_ms=data["max_offset_ms"])
    for event in data["events"]:
        stream.append(Observation(sensor=sensor, **event))
    return stream
