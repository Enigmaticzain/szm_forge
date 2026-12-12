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

from cad_service.material_trace import material_snapshot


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

    SCHEMA_VERSION = 1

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
            raise UnsupportedSchema(f"document schema {version} is newer than supported schema {self.SCHEMA_VERSION}")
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
            self._write(document)
        return document

    def create(
        self,
        name: str,
        spec: dict[str, Any],
        material_id: Optional[str] = None,
        density_kg_m3: Optional[float] = None,
    ) -> dict[str, Any]:
        now = self._now()
        document = {
            "schema_version": self.SCHEMA_VERSION,
            "id": str(uuid.uuid4()),
            "name": name.strip(),
            "revision": 1,
            "spec": spec,
            "material_id": material_id,
            "density_kg_m3": density_kg_m3,
            "material_snapshot": material_snapshot(material_id, density_kg_m3),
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
        with self._lock:
            document = self.get(document_id)
            if document["revision"] != expected_revision:
                raise RevisionConflict(
                    f"stale document revision {expected_revision}; current revision is {document['revision']}"
                )
            changed = False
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
            if changed:
                if material_id is not None and density_kg_m3 is None and material_id != (document.get("material_snapshot") or {}).get("material_id"):
                    document["density_kg_m3"] = None
                if (document.get("material_id"), document.get("density_kg_m3")) != (previous_material, previous_density):
                    document["material_snapshot"] = material_snapshot(document.get("material_id"), document.get("density_kg_m3"))
                document["revision"] += 1
                document["updated_at"] = self._now()
                document["derived_mesh"] = {
                    "state": "invalidated_by_source_revision",
                    "source_revision": None,
                }
                self._write(document)
            return document
