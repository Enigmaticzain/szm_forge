"""Versioned persistence for parametric CAD definitions (not mesh authority).

The store owns authored input only: the typed feature/spec definition, its
material identity and the revision counter. CAD solids and display meshes are
rebuilt by the active geometry kernel on reopen. Two derived caches
(``derived_mesh`` and ``derived_results``) record which source revision their
output came from so a caller can see when a display mesh or a measurement has
been invalidated by an edit. Authored assembly mate references
(assignment 17.001) live inside the stored spec, so they survive reopen
verbatim; any spec edit — including one that deletes a mate's target
feature — invalidates both derived caches through the normal revision bump.

Writes are atomic (temporary file in the same directory, ``fsync``, then
``os.replace``). A failed or interrupted write never mutates the previously
saved definition; the leftover temporary file is removed or purged later.

Concurrency is optimistic. Every write must carry the revision the editor
opened (``expected_revision``). A stale writer gets a :class:`RevisionConflict`
that names both revisions; it can reload the current definition or explicitly
reapply its edit with ``on_conflict="reapply"``, which is recorded in a
bounded ``write_audit`` list on the document.
"""
from __future__ import annotations

import contextlib
import json
import os
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional, Sequence

try:  # POSIX advisory locks keep two service processes on one directory safe.
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows
    _fcntl = None

try:  # pragma: no cover - Windows
    import msvcrt as _msvcrt
except ImportError:
    _msvcrt = None

TEMP_PREFIX = ".cad-doc-"
TEMP_SUFFIX = ".tmp"
# A temporary file older than this is treated as debris from an interrupted
# write and removed on the next save attempt in the same directory.
STALE_TEMP_SECONDS = 300.0
MAX_WRITE_AUDIT = 20
MEASUREMENT_SUMMARY_KEYS = (
    "kernel",
    "geometry_representation",
    "measurement_method",
    "units",
    "volume_mm3",
    "surface_area_mm2",
    "mass_kg",
    "center_of_mass_mm",
    "bounding_box_mm",
    "fea_mesh",
)

from cad_service import family_records
from cad_service.material_trace import material_snapshot
from cad_service.measurement_validation import check_scalar, measurement as validate_measurement
from cad_service.bom_validation import positive
from cad_service.result_validity import (
    RESULT_VALIDITY_VERSION, ResultRequest, ResultRequestRegistry, ResultValidityError,
    StaleResultError, migrate_result_validity, result_is_current,
    document_fingerprints, document_revision, requires_generator_evidence,
)


class DocumentError(Exception):
    """Base exception for document-store failures."""


class DocumentNotFound(DocumentError):
    pass


class DocumentStorageError(DocumentError):
    """A durable write failed; the previous definition is unchanged on disk."""


class RevisionConflict(DocumentError):
    """A write carried a revision other than the stored revision."""

    def __init__(
        self,
        message: str,
        *,
        document_id: Optional[str] = None,
        expected_revision: Optional[int] = None,
        current_revision: Optional[int] = None,
        current_updated_at: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.document_id = document_id
        self.expected_revision = expected_revision
        self.current_revision = current_revision
        self.current_updated_at = current_updated_at

    def payload(self) -> dict[str, Any]:
        """Machine-readable conflict body returned to the editing surface."""
        document_id = self.document_id
        return {
            "error": "revision_conflict",
            "message": str(self),
            "document_id": document_id,
            "expected_revision": self.expected_revision,
            "current_revision": self.current_revision,
            "current_updated_at": self.current_updated_at,
            "next_actions": {
                "reload": (
                    f"GET /cad/documents/{document_id} to reopen revision {self.current_revision} "
                    "and rebuild geometry from it"
                ),
                "reapply": (
                    f"PUT /cad/documents/{document_id} with on_conflict='reapply' to overwrite "
                    f"revision {self.current_revision} explicitly; the discarded revision is "
                    "recorded in write_audit"
                ),
            },
        }


class UnsupportedSchema(DocumentError):
    pass


class UnsupportedFamilyRevision(DocumentError):
    """An occurrence pins a family definition revision this record cannot resolve.

    The stored definition is never rewritten when this is raised: the caller
    keeps the original file and the error names every affected occurrence so the
    user can see which placements need the newer build.
    """

    def __init__(self, message: str, *, family_id: str, occurrence_ids: Sequence[str],
                 current_revision: int) -> None:
        super().__init__(message)
        self.family_id = family_id
        self.occurrence_ids = list(occurrence_ids)
        self.current_revision = current_revision

    def payload(self) -> dict[str, Any]:
        return {
            "error": "unsupported_family_revision",
            "message": str(self),
            "family_id": self.family_id,
            "occurrence_ids": list(self.occurrence_ids),
            "current_definition_revision": self.current_revision,
        }


class _DocumentLock:
    """Cross-process advisory lock for one document's read-modify-write cycle.

    The in-process :class:`threading.RLock` only serialises threads. Two
    service workers (for example ``uvicorn --workers 2``) or two processes
    pointed at the same document directory need an operating-system lock so a
    stale writer cannot silently overwrite a newer revision.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._handle: Optional[Any] = None

    def acquire(self) -> None:
        self._handle = self.path.open("a+")
        if _fcntl is not None:
            _fcntl.flock(self._handle.fileno(), _fcntl.LOCK_EX)
        elif _msvcrt is not None:  # pragma: no cover - Windows
            import time as _time

            while True:
                try:
                    self._handle.seek(0)
                    _msvcrt.locking(self._handle.fileno(), _msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    _time.sleep(0.05)

    def release(self) -> None:
        if self._handle is None:
            return
        try:
            if _fcntl is not None:
                _fcntl.flock(self._handle.fileno(), _fcntl.LOCK_UN)
            elif _msvcrt is not None:  # pragma: no cover - Windows
                try:
                    self._handle.seek(0)
                    _msvcrt.locking(self._handle.fileno(), _msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
        finally:
            try:
                self._handle.close()
            except OSError:  # pragma: no cover - defensive
                pass
            self._handle = None


class DocumentStore:
    """Atomic JSON store of editable input specs and document metadata.

    CAD solids and display meshes are deliberately not stored as authorities:
    the typed feature/spec input is persisted and the active geometry kernel
    reconstructs the solid on reopen. Derived mesh and measurement revision
    stamps are cleared whenever the source spec changes.
    """

    # Schema 3 is the union of two independently drafted "schema 2" formats:
    # assignment 005 (#43) added unit/coordinate_frame and assignment 010 (#32)
    # added derived_results/write_audit. Either v2 flavour, v1 and the v0
    # prototype all migrate to v3 by filling whichever fields are missing.
    SCHEMA_VERSION = 3
    # The kernel authors spec dimensions in millimetres (cad_service.main
    # reports mm^3/mm^2), so every document is explicitly stamped with the unit
    # its numbers are written in. Only units the current kernel truly
    # interprets are accepted — accepting "m" would silently rescale nothing
    # and report wrong masses.
    SUPPORTED_UNITS = ("mm",)
    DEFAULT_UNIT = "mm"
    # Authored geometry lives in the document's own frame; occurrence
    # placements (project side) move it into the world frame.
    DEFAULT_COORDINATE_FRAME = "definition-local"
    # Assignment 13.001: a document may act as one reusable family definition.
    # The block is optional — a document created before families existed keeps
    # its static geometry and unit provenance and reports `family: None`.
    FAMILY_UNITS = ("mm", "m")

    def __init__(self, root: Path | str):
        self.root = Path(root).expanduser()
        self._lock = threading.RLock()
        self._result_requests = ResultRequestRegistry()

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _validate_id(document_id: str) -> str:
        try:
            return str(uuid.UUID(document_id))
        except (ValueError, AttributeError, TypeError) as exc:
            raise DocumentNotFound("invalid CAD document id") from exc

    @classmethod
    def _validate_unit(cls, unit: str) -> str:
        if unit not in cls.SUPPORTED_UNITS:
            raise DocumentError(
                f"unsupported CAD document unit {unit!r}; "
                f"the kernel authors specs in {', '.join(cls.SUPPORTED_UNITS)}"
            )
        return unit

    @staticmethod
    def _check_density(value: Optional[float]) -> None:
        if value is not None:
            try:
                positive(value, "material density")
            except ValueError as exc:
                raise DocumentError("invalid material density") from exc

    @staticmethod
    def _validate_frame(coordinate_frame: str) -> str:
        if not isinstance(coordinate_frame, str) or not coordinate_frame.strip():
            raise DocumentError("coordinate frame must be a non-empty string")
        if len(coordinate_frame) > 120:
            raise DocumentError("coordinate frame must be at most 120 characters")
        return coordinate_frame.strip()

    def _path(self, document_id: str) -> Path:
        return self.root / f"{self._validate_id(document_id)}.json"

    @staticmethod
    def _invalidated(reason: str, *, role: Optional[str] = None) -> dict[str, Any]:
        state = {
            "state": reason,
            "source_revision": None,
        }
        if role:
            state["role"] = role
        return state

    @staticmethod
    def _fresh_derived() -> dict[str, dict[str, Any]]:
        return {
            "derived_mesh": {
                "state": "not_generated",
                "source_revision": None,
                "role": "surface_rendering_only",
                "valid_for_fea": False,
            },
            "derived_results": {
                "state": "not_measured",
                "source_revision": None,
                "authority": "derived_measurement",
            },
        }

    def _purge_stale_temps(self) -> None:
        """Best-effort removal of temporary files left by interrupted writes."""
        try:
            candidates = list(self.root.glob(f"{TEMP_PREFIX}*{TEMP_SUFFIX}"))
        except OSError:
            return
        cutoff = time.time() - STALE_TEMP_SECONDS
        for candidate in candidates:
            try:
                if candidate.stat().st_mtime < cutoff:
                    candidate.unlink()
            except OSError:
                continue

    def _fsync_directory(self) -> None:
        """Best-effort durability for the rename on POSIX filesystems."""
        try:
            handle = os.open(self.root, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(handle)
        except OSError:
            pass
        finally:
            try:
                os.close(handle)
            except OSError:
                pass

    def _write(self, document: dict[str, Any]) -> None:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise DocumentStorageError(f"cannot create CAD document directory: {exc}") from exc
        target = self._path(document["id"])
        with self._lock:
            self._purge_stale_temps()
            try:
                fd, temporary = tempfile.mkstemp(prefix=TEMP_PREFIX, suffix=TEMP_SUFFIX, dir=self.root)
            except OSError as exc:
                raise DocumentStorageError(f"cannot stage CAD document write: {exc}") from exc
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as stream:
                    json.dump(document, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
            except (OSError, TypeError, ValueError) as exc:
                raise DocumentStorageError(f"cannot write CAD document {document.get('id')}: {exc}") from exc
            finally:
                if os.path.exists(temporary):
                    try:
                        os.unlink(temporary)
                    except OSError:
                        pass
            self._fsync_directory()

    @staticmethod
    def _verify_result_records(document: dict[str, Any]) -> dict[str, Any]:
        # Keep the existing revision-stamped measurement summary distinct
        # from older dictionaries of individually keyed solver results.
        source = document.copy()
        legacy = source.get("derived_results")
        if isinstance(legacy, dict) and "state" in legacy:
            del source["derived_results"]
        try:
            checked = migrate_result_validity(source)
        except ResultValidityError as exc:
            raise DocumentError(f"invalid saved result metadata: {exc}") from exc
        if "derived_results" not in checked:
            if isinstance(legacy, dict) and legacy.get("state") == "current":
                try:
                    revision = legacy.get("source_revision")
                    if (type(revision) is not int or revision != document["revision"]
                            or legacy.get("authority") != "derived_measurement"):
                        raise ValueError("stale measurement")
                    if ("fingerprints" in legacy or requires_generator_evidence(document["spec"])):
                        if legacy.get("fingerprints") != document_fingerprints(document):
                            raise ValueError("measurement source or geometry generator changed")
                    if "summary" in legacy:
                        validate_measurement(legacy["summary"], document.get("density_kg_m3"),
                                             document["spec"], summary=True)
                    else:
                        # The persistence variant of schema 2 stored flat scalars.
                        positive(legacy.get("volume_mm3"), "historical volume")
                        check_scalar("volume", legacy, document)
                        if "mass_kg" in legacy:
                            positive(legacy["mass_kg"], "historical mass")
                            check_scalar("mass", legacy, document)
                except (ValueError, TypeError, KeyError, OverflowError):
                    legacy = {**legacy, "state": "stale", "stale_reason": "invalid_measurement_summary"}
            checked["derived_results"] = legacy
        return checked

    def _migrate(self, document: dict[str, Any], path: Path) -> tuple[dict[str, Any], bool]:
        """Return a current-schema document and whether it must be rewritten."""
        version = document.get("schema_version", 0)
        if type(version) is not int or version < 0:
            raise DocumentError(f"cannot read CAD document {path.name}: invalid schema_version")
        if version > self.SCHEMA_VERSION:
            raise UnsupportedSchema(
                f"document schema {version} is newer than supported schema {self.SCHEMA_VERSION}"
            )
        # Check authored evidence before schema-zero reconstruction can drop it.
        # Later schema versions also support named datums. Preserve those unchanged.
        self._validate_unit(document.get("unit", self.DEFAULT_UNIT))
        self._validate_unit(document.get("model_unit", self.DEFAULT_UNIT))
        frame = document.get("coordinate_frame", self.DEFAULT_COORDINATE_FRAME)
        self._validate_frame(frame)
        if version == 0 and frame != self.DEFAULT_COORDINATE_FRAME:
            raise DocumentError(f"cannot migrate prototype coordinate frame {frame!r}")
        if "requiredExtension" in document or "requiredExtensions" in document:
            raise UnsupportedSchema("unsupported required CAD extension")
        document.setdefault("revision", 1)
        self._check_density(document.get("density_kg_m3"))
        migrated = False
        # Drawing metadata was added after schema v3; expose an
        # explicit null when opening an older saved document.
        document.setdefault("drawing", None)
        if version == 0:
            # Migration from the initial prototype format: {id, name, spec}.
            if not isinstance(document.get("spec"), dict):
                raise DocumentError(f"cannot read CAD document {path.name}: missing spec")
            try:
                document_id = str(uuid.UUID(document.get("id") or path.stem))
            except (ValueError, AttributeError, TypeError) as exc:
                raise DocumentError(f"cannot read CAD document {path.name}: invalid id") from exc
            document = {
                **document,
                "schema_version": self.SCHEMA_VERSION,
                "id": document_id,
                "name": document.get("name") or "Imported CAD document",
                "spec": document["spec"],
                "material_id": document.get("material_id"),
                "density_kg_m3": document.get("density_kg_m3"),
                "drawing": document.get("drawing"),
                "created_at": document.get("created_at") or self._now(),
                "updated_at": self._now(),
                "derived_mesh": self._invalidated(
                    "invalidated_by_schema_migration", role="surface_rendering_only"
                ),
                "derived_results": {
                    "state": "invalidated_by_schema_migration",
                    "source_revision": None,
                    "authority": "derived_measurement",
                },
                "write_audit": document.get("write_audit", []),
            }
            version = 1
            migrated = True

        if version in (1, 2):
            # v1 and both v2 flavours -> v3. Fill only missing fields; never
            # change an authored number, revision, material or audit entry.
            if not document.get("unit"):
                # Spec numbers were always interpreted as millimetres.
                document["unit"] = self.DEFAULT_UNIT
            if not document.get("coordinate_frame"):
                document["coordinate_frame"] = self.DEFAULT_COORDINATE_FRAME
            document["schema_version"] = self.SCHEMA_VERSION
            migrated = True

        if document.get("unit") not in self.SUPPORTED_UNITS:
            # Refuse rather than silently reinterpret numbers in another unit.
            raise DocumentError(
                f"cannot read CAD document {path.name}: unsupported unit {document.get('unit')!r}"
            )
        if not isinstance(document.get("spec"), dict):
            raise DocumentError(f"cannot read CAD document {path.name}: missing spec")
        if "derived_mesh" not in document or not isinstance(document["derived_mesh"], dict):
            document["derived_mesh"] = self._invalidated(
                "invalidated_by_schema_migration", role="surface_rendering_only"
            )
            migrated = True
        if "derived_results" not in document or not isinstance(document["derived_results"], dict):
            document["derived_results"] = {
                "state": "invalidated_by_schema_migration",
                "source_revision": None,
                "authority": "derived_measurement",
            }
            migrated = True
        if not isinstance(document.get("write_audit"), list):
            document["write_audit"] = []
            migrated = True
        # Assignment 13.001: pre-family documents keep their authored spec
        # (static geometry) exactly as written. When no family can be
        # identified we record that fact and the provenance of the unit the
        # numbers were authored in, instead of guessing a family or rescaling.
        if "family" not in document:
            document["family"] = None
            migrated = True
        if "unit_provenance" not in document:
            document["unit_provenance"] = {
                "unit": document.get("unit", self.DEFAULT_UNIT),
                "source": "legacy-document-unit",
            }
            migrated = True
        try:
            document_revision(document)
        except ResultValidityError as exc:
            raise DocumentError(f"cannot read CAD document {path.name}: invalid revision") from exc
        try:
            document_id = str(uuid.UUID(str(document.get("id"))))
            path_id = str(uuid.UUID(path.stem))
        except (ValueError, AttributeError, TypeError) as exc:
            raise DocumentError(f"cannot read CAD document {path.name}: invalid document id") from exc
        if document_id != path_id:
            raise DocumentError(f"cannot read CAD document {path.name}: document id does not match its filename")
        document["id"] = document_id
        checked = self._verify_result_records(document)
        return checked, migrated or checked != document

    def _read_path(self, path: Path) -> dict[str, Any]:
        try:
            with path.open("r", encoding="utf-8") as stream:
                document = json.load(stream)
        except (OSError, json.JSONDecodeError) as exc:
            raise DocumentError(f"cannot read CAD document {path.name}: {exc}") from exc
        if not isinstance(document, dict):
            raise DocumentError(f"cannot read CAD document {path.name}: not a JSON object")
        document, migrated = self._migrate(document, path)
        if migrated:
            try:
                self._write(document)
            except DocumentError:
                # A read-only or failing store still returns the migrated
                # in-memory record; the file is rewritten on the next save.
                pass
        return document

    @staticmethod
    def _append_audit(document: dict[str, Any], entry: dict[str, Any]) -> None:
        audit = document.get("write_audit")
        if not isinstance(audit, list):
            audit = []
        audit.append(entry)
        document["write_audit"] = audit[-MAX_WRITE_AUDIT:]

    def _revision_conflict(self, document: dict[str, Any], expected_revision: int, *, reason: str) -> RevisionConflict:
        return RevisionConflict(
            f"{reason}: expected revision {expected_revision}; current revision is {document['revision']}",
            document_id=document.get("id"),
            expected_revision=expected_revision,
            current_revision=document["revision"],
            current_updated_at=document.get("updated_at"),
        )

    # -- locking and reading -----------------------------------------------
    def _lock_path(self, document_id: str) -> Path:
        return self.root / f"{TEMP_PREFIX}{self._validate_id(document_id)}.lock"

    @contextlib.contextmanager
    def _locked(self, document_id: str) -> Iterator[DocumentStore]:
        """Serialise one document's read-modify-write cycle in and across processes."""
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise DocumentStorageError(f"cannot create CAD document directory: {exc}") from exc
        lock = _DocumentLock(self._lock_path(document_id))
        with self._lock:
            try:
                lock.acquire()
            except OSError as exc:
                raise DocumentStorageError(f"cannot lock CAD document {document_id}: {exc}") from exc
            try:
                yield self
            finally:
                lock.release()

    def _read_locked(self, document_id: str) -> dict[str, Any]:
        """Read a document; caller holds this document's cross-process lock."""
        path = self._path(document_id)
        if not path.is_file():
            raise DocumentNotFound("CAD document not found")
        return self._read_path(path)

    # -- public API --------------------------------------------------------
    def create(
        self,
        name: str,
        spec: dict[str, Any],
        material_id: Optional[str] = None,
        density_kg_m3: Optional[float] = None,
        unit: str = DEFAULT_UNIT,
        coordinate_frame: str = DEFAULT_COORDINATE_FRAME,
        drawing: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create an authored definition record (schema v3).

        `unit` and `coordinate_frame` describe how `spec` numbers are
        authored. They are immutable afterwards: `update` has no path that
        changes them, because reinterpreting existing numbers in another unit
        would silently rescale the model.
        """
        self._check_density(density_kg_m3)
        now = self._now()
        document: dict[str, Any] = {
            "schema_version": self.SCHEMA_VERSION,
            "result_validity_version": RESULT_VALIDITY_VERSION,
            "id": str(uuid.uuid4()),
            "name": name.strip(),
            "revision": 1,
            "spec": spec,
            "unit": self._validate_unit(unit),
            "coordinate_frame": self._validate_frame(coordinate_frame),
            "material_id": material_id,
            "density_kg_m3": density_kg_m3,
            "material_snapshot": material_snapshot(material_id, density_kg_m3),
            "drawing": drawing,
            # Assignment 13.001: a document is not a family until one is
            # attached; its authored unit is recorded with its provenance.
            "family": None,
            "unit_provenance": {
                "unit": unit if unit in self.FAMILY_UNITS else self.DEFAULT_UNIT,
                "source": "document-unit",
            },
            "created_at": now,
            "updated_at": now,
            **self._fresh_derived(),
            "write_audit": [
                {"at": now, "base_revision": None, "applied_revision": 1, "strategy": "create"}
            ],
        }
        with self._locked(document["id"]):
            self._write(document)
        return document

    # -- family definitions and occurrences (assignment 13.001) ------------
    def attach_family(
        self,
        document_id: str,
        family_id: str,
        parameters: dict[str, Any],
        *,
        source_unit: Optional[str] = None,
        recipe: Optional[dict[str, Any]] = None,
        name: Optional[str] = None,
        definition_revision: Optional[int] = None,
        expected_revision: Optional[int] = None,
    ) -> dict[str, Any]:
        """Make this authored document one reusable family definition.

        The authored ``spec`` stays the static geometry authority; the family
        block adds identity, a definition revision, the parameters **with their
        source unit** and a content key, so occurrences can resolve against it
        and derived previews can be cached per definition revision. Attaching
        again (an edit) bumps the definition revision unless one is supplied.
        """
        if not isinstance(parameters, dict) or not parameters:
            raise DocumentError("family parameters must be a non-empty object")
        with self._locked(document_id):
            document = self._read_locked(document_id)
            if expected_revision is not None and document["revision"] != expected_revision:
                raise self._revision_conflict(document, expected_revision,
                                              reason="family attach source revision is stale")
            existing = document.get("family")
            if definition_revision is None:
                definition_revision = (
                    int(existing["definitionRevision"]) + 1
                    if isinstance(existing, dict) else int(document["revision"])
                )
            unit = source_unit or document.get("unit", self.DEFAULT_UNIT)
            if unit not in self.FAMILY_UNITS:
                raise DocumentError(
                    f"unsupported family source unit {unit!r}; use "
                    f"{', '.join(self.FAMILY_UNITS)}"
                )
            material_id = document.get("material_id")
            material: dict[str, Any] = {
                "materialId": material_id,
                "revision": 1,
            }
            if document.get("density_kg_m3") is not None:
                material["densityKgM3"] = document["density_kg_m3"]
            candidate: dict[str, Any] = {
                "familyId": family_id,
                "definitionRevision": int(definition_revision),
                "name": name or document["name"],
                "source": {
                    "kind": "cad-document",
                    "documentId": document["id"],
                    "documentRevision": int(document["revision"]),
                },
                "sourceUnit": unit,
                "parameters": parameters,
                "material": material,
            }
            if recipe is not None:
                candidate["recipe"] = recipe
            candidate["contentKey"] = family_records.family_content_key(candidate)
            document["family"] = family_records.validate_family_definition(candidate)
            document["unit_provenance"] = {"unit": unit, "source": "family-definition"}
            self._write(document)
            return document

    def family_definition(self, document_id: str) -> Optional[dict[str, Any]]:
        """The stored family block, or None for a document with no family."""
        document = self.get(document_id)
        family = document.get("family")
        return family if isinstance(family, dict) else None

    def resolve_family_occurrence(
        self, document_id: str, occurrence: dict[str, Any]
    ) -> dict[str, Any]:
        """Resolve one placed occurrence against the stored family definition.

        A document with no family is reported as unresolved, never guessed. An
        occurrence pinned to a *newer* definition revision raises
        :class:`UnsupportedFamilyRevision` naming every affected occurrence;
        the stored document is not modified.
        """
        if not isinstance(occurrence, dict):
            raise DocumentError("occurrence must be an object")
        document = self.get(document_id)
        family = self.family_definition(document_id)
        if family is None:
            raise DocumentError(
                f"CAD document {document_id} is not a family definition; its static geometry "
                "and unit provenance are kept and no family is assumed"
            )
        current = int(family["definitionRevision"])
        transform = occurrence.get("transform")
        if not isinstance(transform, dict):
            raise DocumentError("occurrence.transform must be an object")
        section = {
            "codecVersion": family_records.FAMILY_CODEC_VERSION,
            "worldFrame": transform.get("frame"),
            "defaultUnit": document.get("unit", self.DEFAULT_UNIT),
            "families": [family],
            "occurrences": [{**occurrence, "familyId": family["familyId"]}],
        }
        try:
            validated = family_records.validate_family_document(section)
            return family_records.resolve_occurrence(
                validated, occurrence["occurrenceId"]
            )
        except family_records.UnknownFamilyRevisionError as exc:
            raise UnsupportedFamilyRevision(
                f"{exc} Stored vision of {document_id} is unchanged.",
                family_id=family["familyId"],
                occurrence_ids=exc.occurrence_ids,
                current_revision=current,
            ) from exc

    def get(self, document_id: str) -> dict[str, Any]:
        with self._locked(document_id):
            return self._read_locked(document_id)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            records = [self._read_path(path) for path in self.root.glob("*.json")]
        return sorted(records, key=lambda record: record.get("updated_at", ""), reverse=True)

    def revision(self, document_id: str) -> int:
        """Cheap "has anything changed?" probe for an open editor."""
        return int(self.get(document_id)["revision"])

    def begin_result_request(
        self, document_id: str, kind: str, *, request_id: Optional[str] = None,
        dependencies: Optional[Sequence[str]] = None, expected_revision: Optional[int] = None,
    ) -> ResultRequest:
        """Issue the solver token under the same lock as edits to its inputs."""
        with self._locked(document_id):
            document = self._read_locked(document_id)
            if expected_revision is not None and document["revision"] != expected_revision:
                raise StaleResultError("source_revision_changed")
            return self._result_requests.begin(
                document, kind, request_id=request_id, dependencies=dependencies
            )

    def cancel_result_request(self, request: ResultRequest) -> None:
        self._result_requests.cancel(request.document_id, request.kind, request_id=request.request_id)

    def publish_result_request(
        self, document_id: str, request: ResultRequest, value: Any
    ) -> dict[str, Any]:
        """Revalidate against the latest on-disk record before atomic publication."""
        with self._locked(document_id):
            document = self._read_locked(document_id)
            records = document.setdefault("derived_result_records", {})
            if not isinstance(records, (dict, list)):
                raise DocumentError("derived_result_records must be an object or array")
            if isinstance(records, dict) and request.request_id in records:
                raise DocumentError("derived result request IDs are immutable")
            if isinstance(records, list) and any(
                isinstance(record, dict) and record.get("request_id") == request.request_id
                for record in records
            ):
                raise DocumentError("derived result request IDs are immutable")
            result = self._result_requests.publish(document, request, value)
            if isinstance(records, dict):
                records[result["request_id"]] = result
            else:
                records.append(result)
            self._write(document)
            return result

    def get_derived_results(self, document_id: str) -> list[dict[str, Any]]:
        document = self.get(document_id)
        records = document.get("derived_result_records", {})
        if not isinstance(records, (dict, list)):
            raise DocumentError("derived_result_records must be an object or array")
        values = records.values() if isinstance(records, dict) else records
        return [
            {**record, "valid": result_is_current(document, record)}
            for record in values if isinstance(record, dict)
        ]

    def mark_mesh_current(self, document_id: str, expected_revision: int) -> dict[str, Any]:
        """Record a derived display export only if its source revision is current."""
        with self._locked(document_id):
            document = self._read_locked(document_id)
            if document["revision"] != expected_revision:
                raise self._revision_conflict(document, expected_revision, reason="mesh source revision is stale")
            document["derived_mesh"] = {
                "state": "current",
                "source_revision": expected_revision,
                "role": "surface_rendering_only",
                "valid_for_fea": False,
            }
            self._write(document)
            return document

    def mark_results_current(
        self,
        document_id: str,
        expected_revision: int,
        measurement: dict[str, Any],
    ) -> dict[str, Any]:
        """Stamp a derived measurement as current for one source revision."""
        summary = {key: measurement[key] for key in MEASUREMENT_SUMMARY_KEYS if key in measurement}
        with self._locked(document_id):
            document = self._read_locked(document_id)
            if document["revision"] != expected_revision:
                raise self._revision_conflict(document, expected_revision, reason="measurement source revision is stale")
            try:
                validate_measurement(measurement, document.get("density_kg_m3"), document["spec"])
            except (ValueError, TypeError, KeyError, OverflowError) as exc:
                raise ResultValidityError(f"invalid derived measurement: {exc}") from exc
            document["derived_results"] = {
                "state": "current",
                "source_revision": expected_revision,
                "authority": "derived_measurement",
                "measured_at": self._now(),
                "fingerprints": document_fingerprints(document),
                "summary": summary,
            }
            self._write(document)
            return document

    def update(
        self,
        document_id: str,
        expected_revision: int,
        *,
        name: Optional[str] = None,
        spec: Optional[dict[str, Any]] = None,
        material_id: Optional[str] = None,
        density_kg_m3: Optional[float] = None,
        on_conflict: str = "fail",
        drawing: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Apply an edit only on top of ``expected_revision``.

        ``on_conflict="reapply"`` is the explicit overwrite path for a stale
        editor: the edit is applied to the current revision and the discarded
        revision is recorded in ``write_audit``. It is never the default.

        ``unit`` and ``coordinate_frame`` are intentionally absent: they describe
        how the stored spec numbers are interpreted and must not change in
        place (that would silently rescale the authored model).
        """
        if on_conflict not in {"fail", "reapply"}:
            raise ValueError("on_conflict must be 'fail' or 'reapply'")
        with self._locked(document_id):
            # Re-read under the lock: another process may have written between
            # this editor's open and its save.
            document = self._read_locked(document_id)
            current_revision = document["revision"]
            reapplied = False
            if current_revision != expected_revision:
                if on_conflict != "reapply":
                    raise self._revision_conflict(document, expected_revision, reason="stale document revision")
                reapplied = True
            changed = False
            self._check_density(density_kg_m3)
            previous_material = document.get("material_id")
            previous_density = document.get("density_kg_m3")
            if name is not None:
                cleaned = name.strip()
                if cleaned != document["name"]:
                    document["name"] = cleaned
                    changed = True
            if spec is not None and spec != document["spec"]:
                document["spec"] = spec
                changed = True
            if material_id is not None and material_id != document.get("material_id"):
                document["material_id"] = material_id
                changed = True
            if density_kg_m3 is not None and density_kg_m3 != document.get("density_kg_m3"):
                document["density_kg_m3"] = density_kg_m3
                changed = True
            if drawing is not None and drawing != document.get("drawing"):
                document["drawing"] = drawing
                changed = True
            if changed:
                if material_id is not None and density_kg_m3 is None and material_id != (document.get("material_snapshot") or {}).get("material_id"):
                    document["density_kg_m3"] = None
                if (document.get("material_id"), document.get("density_kg_m3")) != (previous_material, previous_density):
                    document["material_snapshot"] = material_snapshot(document.get("material_id"), document.get("density_kg_m3"))
                document["revision"] = current_revision + 1
                document["updated_at"] = self._now()
                document["derived_mesh"] = self._invalidated(
                    "invalidated_by_source_revision", role="surface_rendering_only"
                )
                document["derived_results"] = {
                    "state": "invalidated_by_source_revision",
                    "source_revision": None,
                    "authority": "derived_measurement",
                }
                self._append_audit(
                    document,
                    {
                        "at": document["updated_at"],
                        "base_revision": expected_revision,
                        "applied_revision": document["revision"],
                        "strategy": "reapply" if reapplied else "direct",
                        **({"superseded_revision": current_revision} if reapplied else {}),
                    },
                )
                document = self._verify_result_records(document)
                self._write(document)
                self._result_requests.invalidate_document(document_id)
            return document
