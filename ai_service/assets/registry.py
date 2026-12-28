"""One local catalogue query, import preview and staging receipt for scene adapters.

11.002 composes the Set 10 asset adapters behind a single provider registry so a
caller can:

* ``query``  — scan a local root and search it through one SQLite FTS5 catalogue
               (offline, no network access);
* ``inspect``— return an import preview with source revision, required bytes,
               availability, missing dependencies and restrictions;
* ``stage``  — resolve and hash every asset and dependency byte before writing
               it into a content-addressed store exactly once, then hand back one
               immutable :class:`ImportReceipt` mapping units, transforms,
               eligibility and attribution.

Design rules taken from the asset contract (agent_plans/README.md#asset-contract):

* Adapter results are normalized to the exchange shape and gated with
  ``pydantic.TypeAdapter.validate_python`` before any byte is staged — missing
  units, conflicting package IDs, malformed hashes, non-unit quaternions and
  unknown rights values are rejected.
* The store is content addressed (SHA-256), so a reimport deduplicates bytes
  while every import keeps its own receipt and occurrence records.
* A missing sidecar or a dependency that traverses outside the approved root can
  never reach the scene: such imports are refused (``blocked``) or recorded as
  ``incomplete`` with the unresolved identifier, and no byte is staged.
* An unavailable provider (missing OpenUSD or MuJoCo runtime) is reported in the
  verdict while every other format stays usable.

Owned fixtures live under ``tests/fixtures``; live provider access is reported
separately by its own assignment and never attempted here.

Replay (from the product root, project environment)::

    python3 -B -m pytest -q tests/test_asset_registry.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from typing_extensions import Literal

from ai_service.assets.permissions import (
    ACTIONS,
    compute_effective_permissions,
)
from ai_service.assets import sdf as sdf_adapter
from ai_service.assets import mjcf as mjcf_adapter
from ai_service.assets import simready as simready_adapter
from ai_service.assets import supplier_index as supplier_adapter
from ai_service.assets import usd_scene as usd_adapter

# ---------------------------------------------------------------------------
# Asset contract exchange model (pinned reuse: pydantic TypeAdapter.validate_python)
# ---------------------------------------------------------------------------

PermissionValue = Literal["allowed", "denied", "unknown"]

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class SourceFrame(BaseModel):
    """Source unit frame stored separately from any conversion.

    The contract gate runs only on records that claim to be stageable, so the
    units must be present and positive — a missing frame is rejected rather
    than silently converted.
    """

    model_config = ConfigDict(extra="allow")

    metres_per_unit: float = Field(gt=0)
    up: str = Field(min_length=1)
    hand: str = "right"


class OccurrenceModel(BaseModel):
    """One occurrence with its own transform; extras (geometry, ids) are kept."""

    model_config = ConfigDict(extra="allow")

    path: str
    prototype: Optional[str] = None
    parent: Optional[str] = None
    translation_m: List[float] = Field(min_length=3, max_length=3)
    rotation_xyzw: List[float] = Field(min_length=4, max_length=4)
    scale: List[float] = Field(min_length=3, max_length=3)


class AssetExchange(BaseModel):
    """The normalized asset-contract exchange record.

    ``extra="allow"`` keeps adapter-specific evidence (unresolved layers, links,
    joints, engine versions) inside the validated record instead of dropping it.
    """

    model_config = ConfigDict(extra="allow")

    provider: str = Field(min_length=1)
    package_id: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: SourceFrame
    occurrences: List[OccurrenceModel]
    dependencies: List[Dict[str, Any]] = Field(default_factory=list)
    properties: Dict[str, Any] = Field(default_factory=dict)
    rights: Dict[str, PermissionValue]
    eligible: Dict[str, bool]
    diagnostics: List[Any] = Field(default_factory=list)
    attribution: Dict[str, Any] = Field(default_factory=dict)


# One adapter instance validates every exchange record (cheap, reentrant).
_EXCHANGE_ADAPTER: TypeAdapter[AssetExchange] = TypeAdapter(AssetExchange)

# Top-level keys of the asset-contract exchange record. Anything else an adapter
# returns is folded into ``properties`` so no evidence is lost.
_CONTRACT_KEYS = frozenset(
    {
        "provider",
        "package_id",
        "revision",
        "path",
        "sha256",
        "dependencies",
        "source",
        "occurrences",
        "properties",
        "rights",
        "eligible",
        "diagnostics",
        "attribution",
    }
)

_UNKNOWN_RIGHTS = {action: "unknown" for action in ACTIONS}


def validate_exchange(record: Mapping[str, Any]) -> Dict[str, Any]:
    """Gate a normalized record through the asset contract.

    Rejects missing/invalid units, invalid SHA-256 values, unknown rights
    values, malformed transforms (length, finiteness, unit quaternions,
    non-positive scale) and empty identities. Raises ``pydantic.ValidationError``.
    """
    model = _EXCHANGE_ADAPTER.validate_python(dict(record))
    data: Dict[str, Any] = model.model_dump()
    _check_transforms(data)
    return data


def _check_transforms(data: Mapping[str, Any]) -> None:
    """Contract extras that plain field types cannot express."""
    problems: List[str] = []
    for occurrence in data.get("occurrences", []):
        label = occurrence.get("path", "?")
        for key in ("translation_m", "rotation_xyzw", "scale"):
            values = occurrence.get(key) or []
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in values):
                problems.append(f"{label}: {key} is not numeric")
            elif any(v != v or v in (float("inf"), float("-inf")) for v in values):
                problems.append(f"{label}: {key} is not finite")
        quat = occurrence.get("rotation_xyzw") or []
        if len(quat) == 4 and all(isinstance(v, (int, float)) for v in quat):
            norm = sum(float(v) ** 2 for v in quat) ** 0.5
            if abs(norm - 1.0) > 1e-6:
                problems.append(f"{label}: rotation quaternion is not unit length")
        scale = occurrence.get("scale") or []
        if any(isinstance(v, (int, float)) and v <= 0 for v in scale):
            problems.append(f"{label}: scale must be positive")
    if problems:
        raise ValueError("invalid transforms: " + "; ".join(problems))


# ---------------------------------------------------------------------------
# Content-addressed byte store
# ---------------------------------------------------------------------------


class ByteStore:
    """SHA-256 addressed blob store; the same bytes are written exactly once."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser()
        self.blobs = self.root / "blobs"

    def _blob_path(self, digest: str) -> Path:
        return self.blobs / digest[:2] / digest

    def put_bytes(self, data: bytes) -> Tuple[str, bool]:
        """Store *data*; return ``(sha256, deduplicated)``."""
        digest = hashlib.sha256(data).hexdigest()
        target = self._blob_path(digest)
        if target.is_file():
            return digest, True
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + f".{uuid.uuid4().hex}.tmp")
        temporary.write_bytes(data)
        os.replace(temporary, target)
        return digest, False

    def put_file(self, path: str | Path) -> Tuple[str, int, bool]:
        """Store a file's bytes; return ``(sha256, size, deduplicated)``."""
        source = Path(path)
        data = source.read_bytes()
        digest, deduplicated = self.put_bytes(data)
        return digest, len(data), deduplicated

    def has(self, digest: str) -> bool:
        return bool(digest) and self._blob_path(digest).is_file()

    def read_bytes(self, digest: str) -> bytes:
        """Read one content-addressed blob without accepting a caller path.

        The digest is validated before it becomes a path.  The caller still
        verifies the returned bytes against the asset record; this method only
        provides the store boundary and never follows a receipt-supplied path.
        """
        if not re.fullmatch(r"[0-9a-f]{64}", digest or ""):
            raise ValueError("blob digest must be 64 lowercase hexadecimal characters")
        return self._blob_path(digest).read_bytes()

    def count(self) -> int:
        if not self.blobs.is_dir():
            return 0
        return sum(1 for shard in self.blobs.iterdir() if shard.is_dir()
                   for blob in shard.iterdir() if blob.is_file())


# ---------------------------------------------------------------------------
# Read outcomes and receipts
# ---------------------------------------------------------------------------

STATUS_VALUES = (
    "complete",
    "incomplete",
    "review_required",
    "unavailable",
    "blocked",
    "rejected",
    "not_stageable",
)


@dataclass
class ReadOutcome:
    """What one adapter produced for one file, never raising to the caller."""

    status: str
    record: Optional[Dict[str, Any]] = None
    missing: List[str] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    suffixes: Tuple[str, ...]
    available: bool
    detail: str
    stageable: bool


@dataclass(frozen=True)
class ImportReceipt:
    """Immutable verdict for one ``stage`` call.

    ``staged`` lists the SHA-256 values whose bytes the store now holds for this
    import; it is empty whenever the import could not reach the scene.
    """

    receipt_id: str
    created_at: str
    status: str
    provider: str
    package_id: str
    revision: Optional[str]
    path: str
    sha256: Optional[str]
    source: Dict[str, Any]
    occurrences: Tuple[Dict[str, Any], ...]
    properties: Dict[str, Any]
    rights: Dict[str, Any]
    eligible: Dict[str, bool]
    attribution: Dict[str, Any]
    diagnostics: Tuple[Any, ...]
    dependencies: Tuple[Dict[str, Any], ...]
    availability: Dict[str, Any]
    required_bytes: Tuple[Dict[str, Any], ...]
    missing_dependencies: Tuple[str, ...]
    restrictions: Dict[str, Any]
    reasons: Tuple[str, ...]
    staged: Tuple[str, ...]
    deduplicated: Tuple[str, ...]
    store_root: str
    stage_reason: Optional[str] = None
    owner: Optional[str] = None
    evidence: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        for key in ("owner", "evidence"):
            if result[key] is None:
                del result[key]
        return result


@dataclass(frozen=True)
class ApprovedProvenance:
    """Operator-reviewed root declarations, never deserialized from HTTP."""

    owner: str
    evidence: str
    attribution: str
    model_rights: Mapping[str, str]
    registry_rights: Mapping[str, str]

    def __post_init__(self):
        for value in (self.owner, self.evidence, self.attribution):
            if (not isinstance(value, str) or not any(c.isalnum() for c in value)
                    or value.strip().lower() == "unknown"):
                raise ValueError("approved provenance requires owner, evidence and attribution")
        for layer in (self.model_rights, self.registry_rights):
            if not isinstance(layer, Mapping) or any(
                k not in ACTIONS or v not in ("allowed", "denied", "unknown") for k, v in layer.items()
            ):
                raise ValueError("invalid approved rights")


def _file_entry(path: Path, role: str, *, root: Path,
                declared_sha256: Optional[str] = None) -> Dict[str, Any]:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    try:
        label = str(path.relative_to(root))
    except ValueError:
        label = str(path)
    entry: Dict[str, Any] = {
        "path": label,
        "role": role,
        "bytes": len(data),
        "sha256": digest,
    }
    if declared_sha256 is not None:
        entry["declared_sha256"] = declared_sha256
        entry["verified"] = declared_sha256 == digest
    return entry


# ---------------------------------------------------------------------------
# Provider protocol
# ---------------------------------------------------------------------------


class Provider:
    """One registered source of catalogue rows, previews and receipts."""

    name: str = "provider"
    suffixes: Tuple[str, ...] = ()
    stageable: bool = True

    def availability(self) -> Tuple[bool, str]:  # pragma: no cover - interface
        raise NotImplementedError

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() in self.suffixes

    def row_package_id(self, path: Path) -> str:
        return path.stem

    def read(
        self,
        path: Path,
        *,
        approved_root: Path,
        package_id: Optional[str],
        rights: Optional[Mapping[str, str]],
        permitted_dependencies: Sequence[str | Path],
        revision: str,
    ) -> ReadOutcome:  # pragma: no cover - interface
        raise NotImplementedError

    def required_targets(
        self, record: Optional[Mapping[str, Any]], path: Path, approved_root: Path
    ) -> List[Dict[str, Any]]:
        return [{"file": path, "role": "root",
                 "declared_sha256": (record or {}).get("sha256")}]


def _normalize_record(record: Dict[str, Any], *, status: str,
                      missing: Sequence[str]) -> Dict[str, Any]:
    """Fold an adapter result into the exchange shape without losing evidence."""
    normalized = dict(record)
    normalized.pop("status", None)
    unresolved = normalized.pop("unresolved", None)
    normalized.setdefault("dependencies", [])
    normalized.setdefault("occurrences", [])
    normalized.setdefault("properties", {})
    normalized.setdefault("attribution", {"author": "unknown", "license": "unknown"})
    normalized.setdefault("rights", dict(_UNKNOWN_RIGHTS))
    normalized.setdefault("eligible", {action: False for action in
                                       ("preview", "collision", "dynamics", "manufacture")})
    normalized.setdefault("diagnostics", [])
    normalized.setdefault("source", {"metres_per_unit": None, "up": None, "hand": "right"})
    extras = {key: normalized.pop(key) for key in list(normalized)
              if key not in _CONTRACT_KEYS}
    if extras:
        properties = dict(normalized.get("properties") or {})
        properties.update(extras)
        normalized["properties"] = properties
    if unresolved:
        properties = dict(normalized.get("properties") or {})
        properties.setdefault("unresolved", list(unresolved))
        normalized["properties"] = properties
    _ = status, missing  # carried by the ReadOutcome, not the exchange record
    return normalized


# ---------------------------------------------------------------------------
# USD / SDF / MJCF scene providers
# ---------------------------------------------------------------------------


class UsdProvider(Provider):
    name = "usd"
    suffixes = (".usd", ".usda", ".usdc")

    def availability(self) -> Tuple[bool, str]:
        try:
            import pxr  # noqa: F401
        except ImportError:
            return False, "OpenUSD runtime unavailable (install optional usd-core)"
        return True, "OpenUSD runtime present (pxr)"

    def read(self, path, *, approved_root, package_id, rights,
             permitted_dependencies, revision) -> ReadOutcome:
        allowed: List[Path] = []
        for dependency in permitted_dependencies:
            candidate = Path(dependency)
            if not candidate.is_absolute():
                candidate = (path.parent / candidate).resolve()
            candidate = candidate.resolve()
            if not candidate.is_relative_to(approved_root):
                return ReadOutcome(
                    status="blocked",
                    reasons=[f"permitted dependency outside approved root: {dependency}"],
                )
            allowed.append(candidate)
        result = usd_adapter.import_usd_scene(
            path,
            package_id=package_id,
            permitted_dependencies=allowed,
            rights=dict(rights) if rights else None,
        )
        data = result.to_dict()
        status = data.get("status", "review_required")
        diagnostics = list(data.get("diagnostics") or [])
        missing = list(data.get("unresolved") or [])
        reasons: List[str] = []
        if "non_local_dependency_rejected" in diagnostics:
            # A non-local target is a traversal attempt: block it outright.
            status = "blocked"
            reasons.append("non-local dependency rejected by the USD allow-list")
        if status == "unavailable":
            reasons.append(next(
                (d for d in diagnostics if d.startswith("OpenUSD_python_runtime_unavailable")),
                "OpenUSD runtime unavailable",
            ))
        if status == "incomplete" and not reasons:
            reasons.append("layer dependency unresolved: " + ", ".join(missing))
        if status == "review_required" and not reasons:
            reasons.append("review required: " + ", ".join(diagnostics))
        record = _normalize_record(data, status=status, missing=missing)
        return ReadOutcome(status=status, record=record, missing=missing,
                           reasons=reasons)

    def required_targets(self, record, path, approved_root):
        targets: List[Dict[str, Any]] = [
            {"file": path, "role": "root",
             "declared_sha256": (record or {}).get("sha256")}
        ]
        for dependency in (record or {}).get("dependencies") or []:
            label = dependency.get("path")
            if not label or not dependency.get("sha256"):
                continue
            candidate = (path.parent / label).resolve()
            if not candidate.is_relative_to(approved_root):
                continue
            targets.append({"file": candidate, "role": "dependency",
                            "declared_sha256": dependency.get("sha256")})
        return targets


class SdfProvider(Provider):
    name = "sdf"
    suffixes = (".sdf",)

    def availability(self) -> Tuple[bool, str]:
        return True, "offline XML resolver (python xml.etree)"

    def read(self, path, *, approved_root, package_id, rights,
             permitted_dependencies, revision) -> ReadOutcome:
        _ = permitted_dependencies
        try:
            record = sdf_adapter.load_scene(
                path,
                approved_root,
                provider="owned",
                package_id=package_id,
                revision=revision,
                rights=dict(rights) if rights else None,
            )
        except ValueError as exc:
            return ReadOutcome(status="rejected", reasons=[f"SDF rejected: {exc}"])
        missing: List[str] = []
        reasons: List[str] = []
        rejected: List[str] = []
        for occurrence in record.get("occurrences") or []:
            for role in ("display_mesh", "collider"):
                entry = occurrence.get(role)
                if not isinstance(entry, dict):
                    continue
                entry_status = entry.get("status")
                label = entry.get("uri") or entry.get("path") or occurrence.get("path")
                if entry_status == "unavailable" and label:
                    missing.append(str(label))
                elif entry_status == "rejected" and label:
                    rejected.append(str(label))
        for dependency in record.get("dependencies") or []:
            dep_status = dependency.get("status")
            label = dependency.get("uri") or dependency.get("path")
            if dep_status == "unavailable" and label:
                missing.append(str(label))
            elif dep_status == "rejected" and label:
                rejected.append(str(label))
        if rejected:
            status = "blocked"
            reasons.append("dependency traversal rejected: " + ", ".join(sorted(set(rejected))))
        elif missing:
            status = "incomplete"
            reasons.append("dependency missing: " + ", ".join(sorted(set(missing))))
        else:
            status = "complete"
        normalized = _normalize_record(record, status=status, missing=missing)
        return ReadOutcome(status=status, record=normalized,
                           missing=sorted(set(missing)), reasons=reasons)

    def required_targets(self, record, path, approved_root):
        targets: List[Dict[str, Any]] = [
            {"file": path, "role": "root",
             "declared_sha256": (record or {}).get("sha256")}
        ]
        seen: set[Tuple[str, str]] = set()
        for occurrence in (record or {}).get("occurrences") or []:
            for role in ("display_mesh", "collider"):
                entry = occurrence.get(role)
                if not isinstance(entry, dict):
                    continue
                if entry.get("status") != "resolved" or not entry.get("sha256"):
                    continue
                label = entry.get("path")
                if not label or (label, role) in seen:
                    continue
                seen.add((label, role))
                candidate = (approved_root / label).resolve()
                if not candidate.is_relative_to(approved_root):
                    continue
                targets.append({"file": candidate, "role": f"dependency:{role}",
                                "declared_sha256": entry.get("sha256")})
        for dependency in (record or {}).get("dependencies") or []:
            label = dependency.get("path")
            if not label or not dependency.get("sha256"):
                continue
            key = (label, "dependency")
            if key in seen:
                continue
            seen.add(key)
            candidate = (approved_root / label).resolve()
            if not candidate.is_relative_to(approved_root):
                continue
            targets.append({"file": candidate, "role": "dependency",
                            "declared_sha256": dependency.get("sha256")})
        return targets


class MjcfProvider(Provider):
    name = "mjcf"
    suffixes = (".mjcf", ".xml")

    def availability(self) -> Tuple[bool, str]:
        try:
            import mujoco
        except ImportError:
            return False, "MuJoCo runtime unavailable (pip install mujoco)"
        return True, f"MuJoCo {getattr(mujoco, '__version__', 'unknown')}"

    def detect(self, path: Path) -> bool:
        if path.suffix.lower() == ".mjcf":
            return True
        if path.suffix.lower() != ".xml":
            return False
        try:
            head = path.open("rb").read(2048)
        except OSError:
            return False
        return b"<mujoco" in head.lower()

    def read(self, path, *, approved_root, package_id, rights,
             permitted_dependencies, revision) -> ReadOutcome:
        _ = package_id, permitted_dependencies, revision
        available, detail = self.availability()
        if not available:
            return ReadOutcome(status="unavailable", reasons=[detail])
        try:
            record = mjcf_adapter.read_mjcf_scene(
                path,
                approved_root=approved_root,
                rights=dict(rights) if rights else None,
            )
        except mjcf_adapter.MuJoCoUnavailableError as exc:
            return ReadOutcome(status="unavailable", reasons=[str(exc)])
        except mjcf_adapter.MjcfReferenceError as exc:
            return ReadOutcome(status="blocked", reasons=[str(exc)])
        except mjcf_adapter.MjcfError as exc:
            return ReadOutcome(status="rejected", reasons=[f"MJCF rejected: {exc}"])
        normalized = _normalize_record(record, status="complete", missing=[])
        # MJCF describes links, not occurrences: map every link transform onto
        # the contract occurrence shape (units already metres/radians).
        occurrences: List[Dict[str, Any]] = []
        for link in record.get("links") or []:
            link_id = str(link.get("id") or "")
            parent_id = str(link.get("parent_id") or "")
            local = link.get("local_frame") or {}
            occurrences.append(
                {
                    "path": link_id[5:] if link_id.startswith("body:") else link_id,
                    "prototype": link.get("name"),
                    "parent": (parent_id[5:] if parent_id.startswith("body:")
                               else (parent_id or None)),
                    "translation_m": list(local.get("position_m") or [0.0, 0.0, 0.0]),
                    "rotation_xyzw": list(local.get("rotation_xyzw")
                                          or [0.0, 0.0, 0.0, 1.0]),
                    "scale": [1.0, 1.0, 1.0],
                    "kind": "body",
                    "link_id": link_id,
                }
            )
        normalized["occurrences"] = occurrences
        return ReadOutcome(status="complete", record=normalized, missing=[])

    def required_targets(self, record, path, approved_root):
        targets: List[Dict[str, Any]] = [
            {"file": path, "role": "root",
             "declared_sha256": (record or {}).get("sha256")}
        ]
        for dependency in (record or {}).get("dependencies") or []:
            label = dependency.get("path")
            if not label or not dependency.get("sha256"):
                continue
            candidate = (approved_root / label).resolve()
            if not candidate.is_relative_to(approved_root):
                continue
            targets.append({"file": candidate, "role": "dependency",
                            "declared_sha256": dependency.get("sha256")})
        return targets


# ---------------------------------------------------------------------------
# Manifest providers (catalogue metadata only — never staged as a scene)
# ---------------------------------------------------------------------------


class SimReadyProvider(Provider):
    """NVIDIA SimReady packaging manifests: offline metadata, no payloads."""

    name = "simready"
    suffixes = (".json",)
    stageable = False

    def availability(self) -> Tuple[bool, str]:
        return True, "offline packaging parser; live provider access reported separately"

    def detect(self, path: Path) -> bool:
        return path.name == simready_adapter.PACKAGING_FILENAME

    def row_package_id(self, path: Path) -> str:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            package_id = value.get("package_id")
            if isinstance(package_id, str) and package_id:
                return package_id
        except (OSError, ValueError):
            pass
        return path.parent.name

    def read(self, path, *, approved_root, package_id, rights,
             permitted_dependencies, revision) -> ReadOutcome:
        _ = package_id, permitted_dependencies, revision
        try:
            manifest = simready_adapter.parse_packaging_manifest(path.read_bytes())
        except simready_adapter.SimReadyError as exc:
            return ReadOutcome(status="rejected",
                               reasons=[f"SimReady manifest rejected: {exc}"])
        missing: List[str] = []
        reasons: List[str] = []
        metadata: List[Dict[str, Any]] = []
        for entry in manifest.metadata:
            target = (path.parent / entry.path).resolve()
            if not target.is_relative_to(approved_root.resolve()):
                missing.append(entry.path)
                reasons.append(f"metadata outside approved root: {entry.path}")
                continue
            if not target.is_file():
                missing.append(entry.path)
                continue
            data = target.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            metadata.append({"path": entry.path, "bytes": len(data),
                             "sha256": digest, "declared_sha256": entry.sha256,
                             "verified": digest == entry.sha256})
            if digest != entry.sha256:
                reasons.append(f"metadata hash mismatch: {entry.path}")
        status = "complete"
        if any("hash mismatch" in reason for reason in reasons):
            status = "review_required"
        elif missing:
            status = "incomplete"
            reasons.append("metadata missing: " + ", ".join(missing))
        record: Dict[str, Any] = {
            "provider": self.name,
            "package_id": manifest.package_id,
            "revision": manifest.sha256,
            "path": str(path),
            "sha256": manifest.sha256,
            "dependencies": [],
            "source": {"metres_per_unit": None, "up": None, "hand": "right"},
            "occurrences": [],
            "properties": {
                "license": manifest.license,
                "format_version": manifest.format_version,
                "metadata": metadata,
                "stage_reason": "catalogue metadata only; stage a scene format "
                                "(usd/sdf/mjcf) from the package",
            },
            "rights": dict(_UNKNOWN_RIGHTS),
            "eligible": {name: False for name in
                         ("preview", "collision", "dynamics", "manufacture")},
            "diagnostics": list(reasons),
            "attribution": {"author": "unknown", "license": manifest.license},
        }
        return ReadOutcome(status=status, record=record, missing=missing,
                           reasons=reasons)

    def required_targets(self, record, path, approved_root):
        _ = approved_root
        targets: List[Dict[str, Any]] = [
            {"file": path, "role": "root",
             "declared_sha256": (record or {}).get("sha256")}
        ]
        package_dir = path.parent
        for entry in ((record or {}).get("properties") or {}).get("metadata") or []:
            target = package_dir / entry["path"]
            if target.is_file():
                targets.append({"file": target, "role": "dependency",
                                "declared_sha256": entry.get("declared_sha256")})
        return targets


class SupplierProvider(Provider):
    """Supplier catalogue manifests: publisher metadata, never a scene."""

    name = "supplier"
    suffixes = (".json",)
    stageable = False

    def availability(self) -> Tuple[bool, str]:
        return True, "offline metadata index; physical ratings are never inferred"

    def detect(self, path: Path) -> bool:
        if path.name == simready_adapter.PACKAGING_FILENAME:
            return False
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return isinstance(value, dict) and all(
            isinstance(value.get(key), str) and value.get(key)
            for key in ("publisher", "package_id", "revision")
        )

    def row_package_id(self, path: Path) -> str:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            package_id = value.get("package_id")
            if isinstance(package_id, str) and package_id:
                return package_id
        except (OSError, ValueError):
            pass
        return path.stem

    def read(self, path, *, approved_root, package_id, rights,
             permitted_dependencies, revision) -> ReadOutcome:
        _ = package_id, permitted_dependencies, revision, approved_root
        try:
            index = supplier_adapter.load_manifests([path])
        except (OSError, ValueError, KeyError) as exc:
            return ReadOutcome(status="rejected",
                               reasons=[f"supplier manifest rejected: {exc}"])
        if not index.packages:
            reason = (index.quarantined[0]["reason"] if index.quarantined
                      else "manifest unavailable")
            return ReadOutcome(status="rejected", reasons=[reason])
        if len(index.packages) > 1:  # one file, one package
            return ReadOutcome(status="rejected",
                               reasons=["manifest declares more than one package"])
        package = next(iter(index.packages.values()))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        conditions = list(package.conditions)
        record: Dict[str, Any] = {
            "provider": self.name,
            "package_id": package.package_id,
            "revision": package.revision,
            "path": str(path),
            "sha256": digest,
            "dependencies": [],
            "source": {"metres_per_unit": None, "up": None, "hand": "right"},
            "occurrences": [],
            "properties": {
                "publisher": package.publisher,
                "format_version": package.format_version,
                "license": package.license,
                "references": list(package.references),
                "conditions": conditions,
                "access_status": package.access_status,
                "articulation_verified": package.articulation_verified,
                "stage_reason": "catalogue metadata only; stage a scene format "
                                "(usd/sdf/mjcf) from the package",
            },
            "rights": dict(_UNKNOWN_RIGHTS),
            "eligible": {name: False for name in
                         ("preview", "collision", "dynamics", "manufacture")},
            "diagnostics": [],
            "attribution": {"author": package.publisher,
                            "license": package.license or "unknown"},
        }
        reasons = [f"access condition: {c}" for c in conditions]
        return ReadOutcome(status="complete", record=record, missing=[], reasons=reasons)

    def required_targets(self, record, path, approved_root):
        _ = approved_root, record
        return [{"file": path, "role": "root", "declared_sha256": None}]


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_WORD_RE = re.compile(r"\w+", re.UNICODE)


def default_store_root() -> Path:
    """Resolve the local store root: ``SZM_ASSET_STORE`` or a temp directory."""
    configured = os.environ.get("SZM_ASSET_STORE")
    if configured:
        return Path(configured).expanduser()
    suffix = str(os.getuid()) if hasattr(os, "getuid") else "user"
    return Path(tempfile.gettempdir()) / f"szm-forge-asset-store-{suffix}"


class AssetRegistry:
    """Provider registry plus the local catalogue, preview and staging store."""

    def __init__(
        self, store_root: str | Path | None = None, *,
        approved_roots: Mapping[Tuple[str, str, str, str], ApprovedProvenance] | None = None,
    ) -> None:
        # Provider, package, revision and root SHA-256. No wildcard or path grants.
        self._approved_roots = dict(approved_roots or {})
        self.store = ByteStore(store_root or default_store_root())
        self._providers: Dict[str, Provider] = {}
        for provider in (UsdProvider(), SdfProvider(), MjcfProvider(),
                         SimReadyProvider(), SupplierProvider()):
            self.register(provider)

    def _apply_approval(self, provider, record, registry_rights):
        """Apply reviewed declarations only to the matching root, never its children."""
        if not record:
            return None
        key = (provider.name, record.get("package_id"), record.get("revision"), record.get("sha256"))
        approval = self._approved_roots.get(key)
        if approval:
            record["rights"] = {
                action: "denied" if "denied" in (
                    record["rights"].get(action), (registry_rights or {}).get(action)
                ) else approval.model_rights.get(action, "unknown")
                for action in ACTIONS
            }
            record["owner"] = approval.owner
            record["evidence"] = approval.evidence
            record["attribution"] = {"credit": approval.attribution}
        return approval

    # -- registration ------------------------------------------------------
    def register(self, provider: Provider) -> None:
        self._providers[provider.name] = provider

    def provider(self, name: str) -> Provider:
        try:
            return self._providers[name]
        except KeyError as exc:
            raise ValueError(f"unknown provider {name!r}") from exc

    def providers_info(self) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for provider in self._providers.values():
            available, detail = provider.availability()
            rows.append(
                {
                    "name": provider.name,
                    "suffixes": list(provider.suffixes),
                    "available": available,
                    "detail": detail,
                    "stageable": provider.stageable,
                }
            )
        return rows

    # -- persistence -------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        self.store.root.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(self.store.root / "catalogue.sqlite3"))
        connection.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS catalogue USING fts5("
            "package_id, provider, path, format, root, tokenize='unicode61')"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS receipts ("
            "receipt_id TEXT PRIMARY KEY, provider TEXT, package_id TEXT,"
            " status TEXT, created_at TEXT, document TEXT)"
        )
        return connection

    # -- query -------------------------------------------------------------
    def _detect(self, path: Path) -> Optional[Provider]:
        suffix = path.suffix.lower()
        for provider in self._providers.values():
            if suffix in provider.suffixes and provider.detect(path):
                return provider
        return None

    @staticmethod
    def _match_expression(text: str) -> Optional[str]:
        tokens = _WORD_RE.findall(text)
        if not tokens:
            return None
        return " ".join('"' + token.replace('"', '""') + '"' for token in tokens)

    def query(
        self,
        root: str | Path,
        *,
        text: Optional[str] = None,
        providers: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Scan *root* for registered assets and search the local FTS5 catalogue."""
        base = Path(root).expanduser().resolve()
        if not base.is_dir():
            raise ValueError(f"query root is not a directory: {root}")
        wanted = set(providers) if providers else None
        rows: List[Dict[str, Any]] = []
        for candidate in sorted(base.rglob("*")):
            if not candidate.is_file():
                continue
            if any(part.startswith(".") for part in candidate.relative_to(base).parts):
                continue  # never index hidden payloads (.metadata, .git, …)
            provider = self._detect(candidate)
            if provider is None or (wanted and provider.name not in wanted):
                continue
            available, detail = provider.availability()
            stat = candidate.stat()
            rows.append(
                {
                    "provider": provider.name,
                    "package_id": provider.row_package_id(candidate),
                    "path": str(candidate.relative_to(base)),
                    "format": candidate.suffix.lower(),
                    "bytes": stat.st_size,
                    "available": available,
                    "detail": detail,
                }
            )
        with self._connect() as connection:
            connection.execute("DELETE FROM catalogue WHERE root = ?", (str(base),))
            connection.executemany(
                "INSERT INTO catalogue(package_id, provider, path, format, root) "
                "VALUES (?, ?, ?, ?, ?)",
                [(row["package_id"], row["provider"], row["path"], row["format"],
                  str(base)) for row in rows],
            )
            expression = self._match_expression(text) if text else None
            if expression is None:
                if not text:
                    return rows
                return []
            matches = connection.execute(
                "SELECT package_id, provider, path, format FROM catalogue "
                "WHERE catalogue MATCH ? AND root = ? ORDER BY rank, path",
                (expression, str(base)),
            ).fetchall()
        by_path = {row["path"]: row for row in rows}
        ordered: List[Dict[str, Any]] = []
        for package_id, provider_name, path, fmt in matches:
            row = by_path.get(path)
            if row is None:
                row = {"provider": provider_name, "package_id": package_id,
                       "path": path, "format": fmt, "bytes": 0,
                       "available": False, "detail": "row left the scan"}
            ordered.append(row)
        return ordered

    def explain(self, text: str) -> List[str]:
        """Return the SQLite query plan for one FTS5 catalogue search."""
        expression = self._match_expression(text) or '""'
        with self._connect() as connection:
            plan = connection.execute(
                "EXPLAIN QUERY PLAN SELECT package_id FROM catalogue "
                "WHERE catalogue MATCH ?",
                (expression,),
            ).fetchall()
        return [str(row[-1]) for row in plan]

    # -- inspect -----------------------------------------------------------
    def inspect(
        self,
        path: str | Path,
        *,
        approved_root: str | Path | None = None,
        package_id: Optional[str] = None,
        rights: Optional[Mapping[str, str]] = None,
        permitted_dependencies: Sequence[str | Path] = (),
        revision: str = "local",
    ) -> Dict[str, Any]:
        """Return the import preview: source revision, required bytes,
        availability, missing dependencies and restrictions."""
        target, approved, provider = self._prepare(
            path, approved_root=approved_root, require_exists=False
        )
        available, detail = provider.availability()
        if not target.is_file():
            return {
                "provider": provider.name,
                "package_id": package_id or target.stem,
                "revision": None,
                "path": str(target),
                "sha256": None,
                "status": "incomplete",
                "availability": {"available": available, "detail": detail},
                "required_bytes": {"files": [], "total_bytes": 0},
                "missing_dependencies": [str(target)],
                "restrictions": self._restrictions(
                    None, fallback_id=target.stem, registry_rights=rights
                ),
                "eligible": {},
                "occurrence_count": 0,
                "diagnostics": ["root file missing"],
                "stageable": False,
                "stage_reason": "root file missing",
            }
        outcome = provider.read(
            target,
            approved_root=approved,
            package_id=package_id,
            rights=rights,
            permitted_dependencies=permitted_dependencies,
            revision=revision,
        )
        record = outcome.record
        if outcome.status == "complete":
            approval = self._apply_approval(provider, record, rights)
            if approval:
                rights = approval.registry_rights
        files, total, missing_bytes = self._required_bytes(
            provider, record, target, approved
        )
        missing = sorted(set(outcome.missing) | set(missing_bytes))
        digest = (record or {}).get("sha256")
        if not digest:
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
        stageable = bool(
            provider.stageable and outcome.status == "complete" and not missing
        )
        stage_reason = None
        if not provider.stageable:
            stage_reason = ((record or {}).get("properties") or {}).get(
                "stage_reason", "catalogue metadata only"
            )
        elif outcome.status != "complete":
            stage_reason = "; ".join(outcome.reasons) or outcome.status
        elif missing:
            stage_reason = "missing dependencies: " + ", ".join(missing)
        return {
            "provider": provider.name,
            "package_id": (record or {}).get("package_id") or package_id or target.stem,
            "revision": (record or {}).get("revision"),
            "path": str(target),
            "sha256": digest,
            "status": outcome.status,
            "availability": {"available": available, "detail": detail},
            "required_bytes": {"files": files, "total_bytes": total},
            "missing_dependencies": missing,
            "restrictions": self._restrictions(
                    record, fallback_id=target.stem, registry_rights=rights
                ),
            "eligible": (record or {}).get("eligible") or {},
            "occurrence_count": len((record or {}).get("occurrences") or []),
            "diagnostics": list((record or {}).get("diagnostics") or outcome.reasons),
            "stageable": stageable,
            "stage_reason": stage_reason,
        }

    # -- stage -------------------------------------------------------------
    def stage(
        self,
        path: str | Path,
        *,
        approved_root: str | Path | None = None,
        package_id: Optional[str] = None,
        expected_package_id: Optional[str] = None,
        rights: Optional[Mapping[str, str]] = None,
        permitted_dependencies: Sequence[str | Path] = (),
        revision: str = "local",
    ) -> ImportReceipt:
        """Resolve, verify and store an asset, then return one immutable receipt.

        Bytes are written only for a ``complete`` receipt; every other verdict
        leaves the store untouched.
        """
        target, approved, provider = self._prepare(
            path, approved_root=approved_root, require_exists=True
        )
        available, availability_detail = provider.availability()
        outcome = provider.read(
            target,
            approved_root=approved,
            package_id=package_id,
            rights=rights,
            permitted_dependencies=permitted_dependencies,
            revision=revision,
        )
        record = outcome.record
        status = outcome.status
        reasons = list(outcome.reasons)
        missing = list(outcome.missing)
        staged: List[str] = []
        deduplicated: List[str] = []
        required: List[Dict[str, Any]] = []
        stage_reason: Optional[str] = None

        if not available and status != "unavailable":
            status = "unavailable"
            reasons.append(availability_detail)
        if status == "unavailable":
            stage_reason = "; ".join(reasons) or availability_detail
            files, total, missing_bytes = self._required_bytes(
                provider, record, target, approved
            )
            required = files
            missing = sorted(set(missing) | set(missing_bytes))
        elif status in ("blocked", "rejected", "review_required"):
            stage_reason = "; ".join(reasons) or status
            files, _, missing_bytes = self._required_bytes(
                provider, record, target, approved
            )
            required = files
            missing = sorted(set(missing) | set(missing_bytes))
        elif status == "not_stageable" or not provider.stageable:
            status = "not_stageable"
            stage_reason = ((record or {}).get("properties") or {}).get(
                "stage_reason", "catalogue metadata only"
            )
            files, _, missing_bytes = self._required_bytes(
                provider, record, target, approved
            )
            required = files
            missing = sorted(set(missing) | set(missing_bytes))
        elif status == "incomplete":
            stage_reason = "; ".join(reasons) or "incomplete"
            files, _, missing_bytes = self._required_bytes(
                provider, record, target, approved
            )
            required = files
            missing = sorted(set(missing) | set(missing_bytes))
        elif status == "complete":
            # Contract gate: missing units, conflicting IDs, bad hashes,
            # malformed transforms and unknown rights values stop here.
            try:
                validated = validate_exchange(record)
            except (ValidationError, ValueError) as exc:
                status = "rejected"
                reasons.append(_validation_reason(exc))
                stage_reason = "; ".join(reasons)
                files, _, _ = self._required_bytes(provider, record, target, approved)
                required = files
            else:
                record = validated
                if (expected_package_id
                        and record["package_id"].casefold()
                        != expected_package_id.casefold()):
                    status = "rejected"
                    reasons.append(
                        "package_id conflict: expected "
                        f"{expected_package_id!r}, found {record['package_id']!r}"
                    )
                    stage_reason = "; ".join(reasons)
                    files, _, _ = self._required_bytes(
                        provider, record, target, approved
                    )
                    required = files
                else:
                    files, total, missing_bytes, blocked = self._stage_targets(
                        provider, record, target, approved
                    )
                    required = files
                    missing = sorted(set(missing) | set(missing_bytes))
                    if blocked:
                        status = "blocked"
                        reasons.extend(blocked)
                        stage_reason = "; ".join(reasons)
                        staged = []
                        deduplicated = []
                    elif missing:
                        # Tampered or vanished dependency after the read.
                        status = "incomplete"
                        stage_reason = "missing dependencies: " + ", ".join(missing)
                        staged = []
                        deduplicated = []
                    else:
                        staged = [entry["sha256"] for entry in files]
                        deduplicated = [entry["sha256"] for entry in files
                                        if entry.get("deduplicated")]
        else:  # pragma: no cover - defensive
            stage_reason = f"unexpected status {status!r}"

        if status != "complete" and stage_reason is None:
            stage_reason = "; ".join(reasons) or status

        approval = self._apply_approval(provider, record, rights) if status == "complete" else None
        if approval:
            rights = approval.registry_rights

        receipt = ImportReceipt(
            owner=approval.owner if approval else None,
            evidence=approval.evidence if approval else None,
            receipt_id=uuid.uuid4().hex,
            created_at=datetime.now(timezone.utc).isoformat(),
            status=status,
            provider=provider.name,
            package_id=(record or {}).get("package_id") or package_id or target.stem,
            revision=(record or {}).get("revision"),
            path=str(target),
            sha256=(record or {}).get("sha256"),
            source=(record or {}).get("source") or {},
            occurrences=tuple((record or {}).get("occurrences") or ()),
            properties=(record or {}).get("properties") or {},
            rights=(record or {}).get("rights") or dict(_UNKNOWN_RIGHTS),
            eligible=(record or {}).get("eligible") or {},
            attribution=(record or {}).get("attribution")
            or {"author": "unknown", "license": "unknown"},
            diagnostics=tuple((record or {}).get("diagnostics") or ()),
            dependencies=tuple((record or {}).get("dependencies") or ()),
            availability={"available": available, "detail": availability_detail},
            required_bytes=tuple(required),
            missing_dependencies=tuple(missing),
            restrictions=self._restrictions(
                record, fallback_id=target.stem, registry_rights=rights
            ),
            reasons=tuple(reasons),
            staged=tuple(staged),
            deduplicated=tuple(deduplicated),
            store_root=str(self.store.root),
            stage_reason=stage_reason,
        )
        # A rejected input never mutates stored state: no receipt row, no bytes.
        if status != "rejected":
            self._save_receipt(receipt)
        return receipt

    # -- receipts ----------------------------------------------------------
    def _save_receipt(self, receipt: ImportReceipt) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO receipts"
                " (receipt_id, provider, package_id, status, created_at, document)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    receipt.receipt_id,
                    receipt.provider,
                    receipt.package_id,
                    receipt.status,
                    receipt.created_at,
                    json.dumps(receipt.to_dict(), sort_keys=True),
                ),
            )

    def receipts(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            query = ("SELECT document FROM receipts ORDER BY rowid")
            if limit is not None:
                query += " LIMIT ?"
                rows = connection.execute(query, (int(limit),)).fetchall()
            else:
                rows = connection.execute(query).fetchall()
        return [json.loads(row[0]) for row in rows]

    def receipt(self, receipt_id: str) -> Optional[Dict[str, Any]]:
        """Look up one persisted receipt by its opaque server-issued ID."""
        if not isinstance(receipt_id, str) or not re.fullmatch(r"[a-f0-9]{32}", receipt_id):
            return None
        with self._connect() as connection:
            row = connection.execute(
                "SELECT document FROM receipts WHERE receipt_id = ?", (receipt_id,)
            ).fetchone()
        return json.loads(row[0]) if row is not None else None

    def read_blob(self, digest: str) -> bytes:
        """Read a blob from this registry's own content-addressed store."""
        return self.store.read_bytes(digest)

    def stats(self) -> Dict[str, Any]:
        with self._connect() as connection:
            count = connection.execute("SELECT count(*) FROM receipts").fetchone()[0]
        return {
            "store_root": str(self.store.root),
            "blobs": self.store.count(),
            "receipts": int(count),
        }

    # -- helpers -----------------------------------------------------------
    def _prepare(self, path: str | Path, *, approved_root: str | Path | None,
                 require_exists: bool) -> Tuple[Path, Path, Provider]:
        target = Path(path).expanduser()
        try:
            target = target.resolve(strict=require_exists)
        except OSError as exc:
            raise ValueError(f"asset path unavailable: {path}") from exc
        if not target.is_file():
            if require_exists:
                raise ValueError(f"asset path is not a file: {path}")
            target = Path(path).expanduser().resolve()
        approved = (Path(approved_root).expanduser().resolve()
                    if approved_root is not None else target.parent)
        if not approved.is_dir():
            raise ValueError(f"approved root is not a directory: {approved_root}")
        if not target.is_relative_to(approved):
            raise ValueError(
                f"asset path {target} is outside the approved root {approved}"
            )
        provider = self._detect(target)
        if provider is None:
            raise ValueError(
                f"no registered provider for {target.suffix or 'file'}: {target.name}"
            )
        return target, approved, provider

    def _required_bytes(self, provider: Provider, record: Optional[Mapping[str, Any]],
                        target: Path, approved: Path
                        ) -> Tuple[List[Dict[str, Any]], int, List[str]]:
        files: List[Dict[str, Any]] = []
        missing: List[str] = []
        seen: set[str] = set()
        for spec in provider.required_targets(record, target, approved):
            candidate: Path = spec["file"]
            label = str(candidate)
            if label in seen:
                continue
            seen.add(label)
            if not candidate.is_file():
                if spec.get("role") == "root" or spec.get("declared_sha256"):
                    missing.append(str(candidate))
                continue
            try:
                entry = _file_entry(candidate, spec.get("role", "dependency"),
                                    root=approved,
                                    declared_sha256=spec.get("declared_sha256"))
            except OSError:
                missing.append(str(candidate))
                continue
            if entry.get("declared_sha256") and not entry["verified"]:
                missing.append(f"hash mismatch: {entry['path']}")
            files.append(entry)
        total = sum(entry["bytes"] for entry in files)
        return files, total, missing

    def _stage_targets(self, provider: Provider, record: Mapping[str, Any],
                       target: Path, approved: Path
                       ) -> Tuple[List[Dict[str, Any]], int, List[str], List[str]]:
        """Verify every required byte first, then write each one exactly once.

        Phase separation matters: a missing or mistrusted target must leave the
        store untouched, so nothing is written until the whole set checks out.
        """
        pending: List[Tuple[Path, Dict[str, Any], bytes]] = []
        files: List[Dict[str, Any]] = []
        missing: List[str] = []
        blocked: List[str] = []
        seen: set[str] = set()
        for spec in provider.required_targets(record, target, approved):
            candidate: Path = spec["file"]
            label = str(candidate)
            if label in seen:
                continue
            seen.add(label)
            if not candidate.is_file():
                if spec.get("role") == "root" or spec.get("declared_sha256"):
                    missing.append(str(candidate))
                continue
            if not candidate.is_relative_to(approved):
                # A traversal target can never reach the store or the scene.
                blocked.append(f"target outside approved root: {candidate}")
                continue
            try:
                data = candidate.read_bytes()
            except OSError:
                missing.append(str(candidate))
                continue
            digest = hashlib.sha256(data).hexdigest()
            declared = spec.get("declared_sha256")
            if declared and digest != declared:
                blocked.append(
                    f"hash mismatch for {candidate.name}: "
                    f"declared {declared}, found {digest}"
                )
                continue
            entry = {
                "path": (str(candidate.relative_to(approved))
                         if candidate.is_relative_to(approved) else str(candidate)),
                "role": spec.get("role", "dependency"),
                "bytes": len(data),
                "sha256": digest,
            }
            if declared:
                entry["declared_sha256"] = declared
                entry["verified"] = True
            pending.append((candidate, entry, data))
        if missing or blocked:
            # Report the resolvable root as required bytes, but stage nothing.
            root_specs = [item for item in pending if item[1]["role"] == "root"]
            files = [item[1] for item in root_specs]
            total = sum(entry["bytes"] for _, entry, _ in root_specs)
            return files, total, missing, blocked
        for _, entry, data in pending:
            digest, deduplicated = self.store.put_bytes(data)
            entry["deduplicated"] = deduplicated
            entry["sha256"] = digest
            files.append(entry)
        total = sum(entry["bytes"] for entry in files)
        return files, total, missing, blocked

    def _restrictions(self, record: Optional[Mapping[str, Any]],
                      *, fallback_id: str,
                      registry_rights: Optional[Mapping[str, str]] = None
                      ) -> Dict[str, Any]:
        source = {
            "package_id": (record or {}).get("package_id") or fallback_id,
            "revision": (record or {}).get("revision") or "",
            "sha256": (record or {}).get("sha256") or "",
            "source": (record or {}).get("source")
            or {"metres_per_unit": None, "up": None, "hand": "right"},
            "path": (record or {}).get("path"),
            "owner": (record or {}).get("owner"),
            "evidence": (record or {}).get("evidence"),
            "attribution": ((record or {}).get("attribution") or {}).get("credit"),
            # Model layer: what the adapter recorded for this file.
            "rights": (record or {}).get("rights") or dict(_UNKNOWN_RIGHTS),
            # Registry layer: the operator decision recorded with this import.
            # When no decision was supplied both layers stay unknown and no
            # action may proceed (asset contract: unknown cannot proceed).
            "registry_rights": (dict(registry_rights)
                                if registry_rights is not None else None),
            "dependencies": list((record or {}).get("dependencies") or []),
        }
        computed = compute_effective_permissions(dict(source))
        effective: Dict[str, str] = dict(computed.get("effective") or {})
        blocked = sorted(action for action in ACTIONS
                         if effective.get(action, "unknown") != "allowed")
        conditions = list(((record or {}).get("properties") or {}).get("conditions") or [])
        restrictions: Dict[str, Any] = {
            "rights": dict(source["rights"]),
            "registry_rights": source["registry_rights"],
            "effective": effective,
            "blocked_actions": blocked,
            "reasons": list(computed.get("reasons") or []),
            "diagnostics": list(computed.get("diagnostics") or []),
        }
        if conditions:
            restrictions["conditions"] = conditions
        return restrictions


def _validation_reason(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first.get("loc", ()))
        return f"asset contract rejected {location or 'record'}: {first.get('msg')}"
    return f"asset contract rejected: {exc}"


_DEFAULT_REGISTRY: Optional[AssetRegistry] = None


def default_registry() -> AssetRegistry:
    """Process-wide registry used by the service routes."""
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = AssetRegistry()
    return _DEFAULT_REGISTRY


__all__ = [
    "AssetExchange",
    "AssetRegistry",
    "ByteStore",
    "ImportReceipt",
    "Provider",
    "ProviderInfo",
    "ReadOutcome",
    "SourceFrame",
    "OccurrenceModel",
    "default_registry",
    "default_store_root",
    "validate_exchange",
]
