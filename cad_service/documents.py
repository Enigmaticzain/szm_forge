"""Versioned persistence for parametric CAD definitions (not mesh authority)."""
from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


class DocumentError(Exception):
    """Base exception for document-store failures."""


class DocumentNotFound(DocumentError):
    pass


class RevisionConflict(DocumentError):
    pass


class UnsupportedSchema(DocumentError):
    pass


class DocumentStore:
    """Atomic JSON store of editable input specs and document metadata.

    CAD solids and display meshes are deliberately not stored as authorities:
    the typed feature/spec input is persisted and the active geometry kernel
    reconstructs the solid on reopen. Derived mesh revision stamps are cleared
    whenever the source spec changes.
    """

    SCHEMA_VERSION = 2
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

    def __init__(self, root: Path | str):
        self.root = Path(root).expanduser()
        self._lock = threading.RLock()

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
    def _validate_frame(coordinate_frame: str) -> str:
        if not isinstance(coordinate_frame, str) or not coordinate_frame.strip():
            raise DocumentError("coordinate frame must be a non-empty string")
        if len(coordinate_frame) > 120:
            raise DocumentError("coordinate frame must be at most 120 characters")
        return coordinate_frame.strip()

    def _path(self, document_id: str) -> Path:
        return self.root / f"{self._validate_id(document_id)}.json"

    def _write(self, document: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        target = self._path(document["id"])
        fd, temporary = tempfile.mkstemp(prefix=".cad-doc-", suffix=".tmp", dir=self.root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(document, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def _read_path(self, path: Path) -> dict[str, Any]:
        try:
            with path.open("r", encoding="utf-8") as stream:
                document = json.load(stream)
        except (OSError, json.JSONDecodeError) as exc:
            raise DocumentError(f"cannot read CAD document {path.name}: {exc}") from exc
        version = int(document.get("schema_version", 0))
        if version > self.SCHEMA_VERSION:
            # Unknown future schema: refuse before any write so a newer file is
            # never destructively rewritten by an older build.
            raise UnsupportedSchema(f"document schema {version} is newer than supported schema {self.SCHEMA_VERSION}")
        migrated = False
        if version == 0:
            # Migration from the initial prototype format: {id, name, spec}.
            document = {
                "schema_version": 1,
                "id": str(uuid.UUID(document.get("id") or path.stem)),
                "name": document.get("name") or "Imported CAD document",
                "revision": 1,
                "spec": document["spec"],
                "material_id": document.get("material_id"),
                "density_kg_m3": document.get("density_kg_m3"),
                "created_at": document.get("created_at") or self._now(),
                "updated_at": self._now(),
                "derived_mesh": {"state": "invalidated_by_schema_migration", "source_revision": None},
            }
            version = 1
            migrated = True
        if version == 1:
            # v1 -> v2: stamp the unit/frame the spec numbers were already
            # interpreted with (millimetres, definition-local). No number,
            # revision or material reference changes — old documents keep
            # their previous interpretation.
            document = {
                **document,
                "schema_version": 2,
                "unit": document.get("unit") or self.DEFAULT_UNIT,
                "coordinate_frame": document.get("coordinate_frame") or self.DEFAULT_COORDINATE_FRAME,
            }
            migrated = True
        if migrated:
            self._write(document)
        return document

    def create(
        self,
        name: str,
        spec: dict[str, Any],
        material_id: Optional[str] = None,
        density_kg_m3: Optional[float] = None,
        unit: str = DEFAULT_UNIT,
        coordinate_frame: str = DEFAULT_COORDINATE_FRAME,
    ) -> dict[str, Any]:
        """Create an authored definition record (schema v2).

        `unit` and `coordinate_frame` describe how `spec` numbers are
        authored. They are immutable afterwards: `update` has no path that
        changes them, because reinterpreting existing numbers in another unit
        would silently rescale the model.
        """
        now = self._now()
        document = {
            "schema_version": self.SCHEMA_VERSION,
            "id": str(uuid.uuid4()),
            "name": name.strip(),
            "revision": 1,
            "spec": spec,
            "unit": self._validate_unit(unit),
            "coordinate_frame": self._validate_frame(coordinate_frame),
            "material_id": material_id,
            "density_kg_m3": density_kg_m3,
            "created_at": now,
            "updated_at": now,
            "derived_mesh": {"state": "not_generated", "source_revision": None},
        }
        with self._lock:
            self._write(document)
        return document

    def get(self, document_id: str) -> dict[str, Any]:
        with self._lock:
            path = self._path(document_id)
            if not path.is_file():
                raise DocumentNotFound("CAD document not found")
            return self._read_path(path)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            records = [self._read_path(path) for path in self.root.glob("*.json")]
        return sorted(records, key=lambda record: record.get("updated_at", ""), reverse=True)

    def mark_mesh_current(self, document_id: str, expected_revision: int) -> dict[str, Any]:
        """Record a derived display export only if its source revision is current."""
        with self._lock:
            document = self.get(document_id)
            if document["revision"] != expected_revision:
                raise RevisionConflict(
                    f"mesh source revision {expected_revision} is stale; current revision is {document['revision']}"
                )
            document["derived_mesh"] = {
                "state": "current",
                "source_revision": expected_revision,
                "role": "surface_rendering_only",
                "valid_for_fea": False,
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
    ) -> dict[str, Any]:
        """Optimistic-concurrency edit of the mutable record fields.

        `unit` and `coordinate_frame` are intentionally absent: they describe
        how the stored spec numbers are interpreted and must not change in
        place (that would silently rescale the authored model).
        """
        with self._lock:
            document = self.get(document_id)
            if document["revision"] != expected_revision:
                raise RevisionConflict(
                    f"stale document revision {expected_revision}; current revision is {document['revision']}"
                )
            changed = False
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
            if changed:
                document["revision"] += 1
                document["updated_at"] = self._now()
                document["derived_mesh"] = {
                    "state": "invalidated_by_source_revision",
                    "source_revision": None,
                }
                self._write(document)
            return document
