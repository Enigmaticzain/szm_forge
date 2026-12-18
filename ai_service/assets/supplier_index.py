"""Revision-aware index for supplier packaging manifests (metadata, not ratings)."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class SupplierPackage:
    publisher: str
    package_id: str
    revision: str
    manifest_sha256: str
    format_version: str | None = None
    license: str | None = None
    references: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    access_status: str = "public_metadata"
    articulation_verified: bool = False
    stroke_mm: float | None = None
    payload_kg: float | None = None

    @property
    def key(self) -> tuple[str, str, str]:
        return self.publisher, self.package_id, self.revision


@dataclass
class SupplierIndex:
    packages: dict[tuple[str, str, str], SupplierPackage] = field(default_factory=dict)
    quarantined: list[dict[str, Any]] = field(default_factory=list)

    def add(self, package: SupplierPackage) -> bool:
        old = self.packages.get(package.key)
        if old and old.manifest_sha256 != package.manifest_sha256:
            self.quarantined.append({"key": package.key, "existing_sha256": old.manifest_sha256,
                                     "incoming_sha256": package.manifest_sha256,
                                     "reason": "same revision has differing manifest content"})
            return False
        self.packages[package.key] = package
        return True

    def find(self, publisher: str, package_id: str, revision: str) -> SupplierPackage | None:
        return self.packages.get((publisher, package_id, revision))


def _strings(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value,) if value else ()
    if isinstance(value, list):
        return tuple(str(x) for x in value if x is not None)
    return ()


def parse_manifest(data: bytes | str | dict[str, Any], *, publisher: str,
                   package_id: str, revision: str, access_status: str = "public_metadata") -> SupplierPackage:
    """Parse only provider metadata. Physical ratings are deliberately never inferred."""
    if access_status != "public_metadata":
        raise ValueError("manifest unavailable: record access status separately")
    raw = data if isinstance(data, bytes) else (data.encode() if isinstance(data, str) else
          json.dumps(data, sort_keys=True, separators=(",", ":")).encode())
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError("packaging manifest must be a JSON object")
    # Do not trust manifest display names as stable identities; caller supplies the Hub namespace/name/revision.
    version = obj.get("version", obj.get("format_version"))
    license_value = obj.get("license")
    refs = obj.get("references", obj.get("files", []))
    conditions = obj.get("conditions", obj.get("access_conditions", []))
    return SupplierPackage(publisher=publisher, package_id=package_id, revision=revision,
        manifest_sha256=hashlib.sha256(raw).hexdigest(),
        format_version=str(version) if version is not None else None,
        license=str(license_value) if license_value is not None else None,
        references=_strings(refs), conditions=_strings(conditions),
        articulation_verified=bool(obj.get("articulation_verified", False)))


def load_manifests(paths: Iterable[str | Path]) -> SupplierIndex:
    index = SupplierIndex()
    for path in paths:
        p = Path(path)
        meta = json.loads(p.read_text())
        raw = p.read_bytes()
        package = parse_manifest(meta.get("provider_manifest", {}), publisher=meta["publisher"], package_id=meta["package_id"],
                                 revision=meta["revision"])
        index.add(package)
    return index
