"""Experimental local sidecar, explicitly separate from production project files."""
import fcntl
import json
from pathlib import Path

from ai_service.solvers.contracts import sha256_snapshot
from ai_service.solvers.jobs import atomic_write_json
from cad_service.part_contract import validate_part_contract
from .project import Project, envelope, validate


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def _read(path):
    record = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (set(record) != {"format", "project", "digest"} or record["format"] != "forge-core/1"
            or record["digest"] != sha256_snapshot(record["project"])):
        raise ValueError("unsupported or damaged package")
    validate(record["project"])
    return record


def open_copy(path):
    """Read only. Recovery always requires an explicit choice of file."""
    return Project(_read(path)["project"])


def import_fixture(path, project_id):
    """Import a *copy* of the historical assignment 005 contract, retaining results as evidence."""
    source = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if source.get("fixture") == "005-part-contract":
        source.pop("description", None)  # descriptive fixture metadata outside the V1 part contract
    validated = validate_part_contract(source)
    if source != validated:
        raise ValueError("refusing lossy import")
    return Project(envelope(project_id, validated))


def save(project, path, *, expected_digest=None):
    """Compare-and-swap under a local Linux advisory lock. Return the next save token."""
    data = project.snapshot()
    validate(data)
    record = dict(format="forge-core/1", project=data, digest=sha256_snapshot(data))
    path = Path(path)
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.exists():
            previous = _read(path)
            old = previous["project"]
            if previous["digest"] != expected_digest or data["id"] != old["id"]:
                raise ValueError("save conflict")
            if previous == record:
                return record["digest"]
            if (old["revision"] >= data["revision"]
                    or data["audit"][:len(old["audit"])] != old["audit"]):
                raise ValueError("diverged history")
            backup = path.with_name(path.name + ".bak")
            if backup.exists() and _read(backup)["project"]["id"] != old["id"]:
                raise ValueError("unrelated backup")
            atomic_write_json(backup, previous)
        elif expected_digest is not None:
            raise ValueError("save target disappeared")
        atomic_write_json(path, record)
        if _read(path) != record:
            raise ValueError("save verification failed, recover previous backup")
    return record["digest"]
