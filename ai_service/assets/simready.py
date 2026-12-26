"""Resolve and verify pinned NVIDIA SimReady package metadata.

The remote path downloads exactly one packaging JSON through the public
Hugging Face Hub API. It never accepts terms, reads a token, or downloads a
snapshot. Payload and dependency transfer remain locked until a caller supplies
an approved resolver and explicit per-file rights.

The local replay path verifies owned packages without network access. It checks
manifest metadata, declared root selection, BOM relative paths, sizes and
SHA-256 digests. Scene parsing is deliberately separate: this module preserves
a supplied source frame and occurrences but does not claim to render or infer
engineering properties.
"""

from __future__ import annotations

import copy
import hashlib
import hmac
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import urlsplit

PACKAGING_FILENAME = "com.nvidia.simready.packaging.json"
ROOT_USDS_FILENAME = "com.nvidia.simready.root_usds.json"
BOM_FILENAME = "com.nvidia.simready.packaging.bom.json"
SUPPORTED_FORMAT_VERSION = "1.0"
USD_SUFFIXES = (".usd", ".usda", ".usdc")
PUBLIC_HUB_ENDPOINT = "https://huggingface.co"
NVIDIA_BEARING_REVISION = "653d91e182011f357cf1644013cc94ddf194d349"
NVIDIA_BEARING_ASSET = "consumable_bearing_ball_a01"
NVIDIA_BEARING_MANIFEST_PATH = f"{NVIDIA_BEARING_ASSET}/{PACKAGING_FILENAME}"
NVIDIA_BEARING_URL = (
    "https://huggingface.co/datasets/nvidia/simready-assets/resolve/"
    f"{NVIDIA_BEARING_REVISION}/{NVIDIA_BEARING_MANIFEST_PATH}"
)

DEFAULT_MAX_MANIFEST_BYTES = 1_048_576
DEFAULT_MAX_METADATA_BYTES = 4_194_304
DEFAULT_MAX_FILE_BYTES = 8_388_608
DEFAULT_MAX_TOTAL_BYTES = 33_554_432
DEFAULT_MAX_DEPENDENCIES = 256
_HEX_40 = re.compile(r"[0-9a-f]{40}")
_HEX_64 = re.compile(r"[0-9a-f]{64}")
_PACKAGE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}")
_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_RIGHT_VALUES = {"allowed", "denied", "unknown"}
_CAPABILITIES = ("preview", "collision", "dynamics", "manufacture", "redistribute")


class SimReadyError(ValueError):
    """Base class for invalid SimReady input."""


class SubmissionError(SimReadyError):
    """A submission URL is not an immutable public Hub packaging URL."""


class ManifestError(SimReadyError):
    """Manifest metadata or its references are invalid."""


class IntegrityError(SimReadyError):
    """Resolved bytes do not match their pinned identity or digest."""


class RootSelectionError(SimReadyError):
    """A unique package root was not selected."""


class RightsError(PermissionError):
    """Payload access was requested without an explicit allowed right."""


@dataclass(frozen=True)
class Submission:
    """One immutable submission line; ``url`` is preserved byte-for-byte."""

    repo_id: str
    revision: str
    asset_name: str
    manifest_path: str
    url: str

    @property
    def project_id(self) -> str:
        return f"{self.repo_id}/{self.asset_name}@{self.revision}"


@dataclass(frozen=True)
class MetadataEntry:
    path: str
    sha256: str


@dataclass(frozen=True)
class PackagingManifest:
    package_id: str
    license: str
    format_version: str
    metadata: tuple[MetadataEntry, ...]
    sha256: str
    content_hash: str | None = None
    package_hash: str | None = None


def _diagnostic(
    code: str,
    message: str,
    *,
    severity: str = "error",
    path: str | None = None,
) -> dict[str, str]:
    item = {"code": code, "message": message, "severity": severity}
    if path is not None:
        item["path"] = path
    return item


def _base_record(submission: Submission) -> dict[str, Any]:
    return {
        "schema": "szm-forge.asset-exchange.v1",
        "resolution_scope": "manifest-and-file-integrity",
        "status": "locked",
        "manifest_status": "unavailable",
        "provider": submission.repo_id.split("/", 1)[0],
        "project_id": submission.project_id,
        "package_id": None,
        "asset_name": submission.asset_name,
        "revision": submission.revision,
        "path": None,
        "sha256": None,
        "manifest_path": submission.manifest_path,
        "manifest_sha256": None,
        "manifest_url": submission.url,
        "format_version": None,
        "metadata": [],
        "dependencies": [],
        "source": {"metres_per_unit": None, "up": None, "hand": None},
        "occurrences": [],
        "properties": {},
        "attribution": {
            "author": None,
            "notice": None,
            "license": None,
            "source_url": submission.url,
        },
        "rights": {"view": "unknown", "redistribute": "unknown"},
        "eligible": {action: False for action in _CAPABILITIES},
        "declared_hashes": {
            "content_hash": None,
            "package_hash": None,
            "status": "not_computed",
        },
        "diagnostics": [],
    }


def _apply_manifest(record: dict[str, Any], manifest: PackagingManifest) -> None:
    record["manifest_status"] = "verified"
    record["package_id"] = manifest.package_id
    record["format_version"] = manifest.format_version
    record["manifest_sha256"] = manifest.sha256
    record["attribution"]["license"] = manifest.license
    record["metadata"] = [
        {"path": entry.path, "sha256": entry.sha256, "status": "unavailable"} for entry in manifest.metadata
    ]
    record["declared_hashes"] = {
        "content_hash": manifest.content_hash,
        "package_hash": manifest.package_hash,
        # These deterministic package-level algorithms are outside this small
        # adapter. Preserve the declarations without claiming to have checked them.
        "status": "not_computed",
    }


def _safe_text(value: object, field: str, *, maximum: int = 512) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ManifestError(f"{field} must be a non-empty, trimmed string")
    if len(value) > maximum or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ManifestError(f"{field} contains invalid characters or is too long")
    return value


def _safe_relative_path(value: object, field: str = "path") -> str:
    text = _safe_text(value, field, maximum=1024)
    if "\\" in text or text.startswith("/"):
        raise ManifestError(f"{field} must be a relative POSIX path")
    parts = text.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ManifestError(f"{field} contains an escaping or ambiguous path segment")
    if ":" in parts[0]:
        raise ManifestError(f"{field} must not contain a URI or drive qualifier")
    # PurePosixPath is used only as a second check; the raw segments above
    # reject spellings that Path would silently normalize.
    normalized = PurePosixPath(text).as_posix()
    if normalized != text:
        raise ManifestError(f"{field} is not a canonical relative path")
    return text


def _metadata_path(value: object) -> str:
    name = _safe_relative_path(value, "metadata path")
    if name == ".metadata":
        raise ManifestError("metadata path must name a file")
    if name.startswith(".metadata/"):
        return name
    return f".metadata/{name}"


def _sha256(value: object, field: str) -> str:
    if not isinstance(value, str) or not _HEX_64.fullmatch(value):
        raise ManifestError(f"{field} must be 64 lowercase hexadecimal sha256 characters")
    return value


def _hash_value(value: object, field: str) -> str:
    if not isinstance(value, Mapping):
        raise ManifestError(f"{field} must be a hash object")
    return _sha256(value.get("sha256"), f"{field}.sha256")


def _no_duplicate_keys(pairs: Sequence[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ManifestError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _decode_json_object(data: bytes | bytearray | memoryview, *, maximum: int, label: str) -> dict[str, Any]:
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ManifestError(f"{label} must be bytes")
    raw = bytes(data)
    if not raw:
        raise ManifestError(f"{label} is empty")
    if len(raw) > maximum:
        raise ManifestError(f"{label} exceeds the {maximum}-byte limit")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except SimReadyError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManifestError(f"{label} is not valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise ManifestError(f"{label} must contain a JSON object")
    return value


def _format_version(value: object) -> str:
    if not isinstance(value, str) or value != SUPPORTED_FORMAT_VERSION:
        raise ManifestError(f"format_version must be {SUPPORTED_FORMAT_VERSION!r}")
    return value


def parse_submission_line(line: str) -> Submission:
    """Parse one pinned public Hub packaging URL, rejecting all ambiguity."""

    if not isinstance(line, str) or line != line.strip() or not line:
        raise SubmissionError("submission must be one trimmed URL line")
    if "\n" in line or "\r" in line:
        raise SubmissionError("submission must contain exactly one line")
    try:
        parsed = urlsplit(line)
        port = parsed.port
    except ValueError as exc:
        raise SubmissionError("submission URL is invalid") from exc
    if (
        parsed.scheme != "https"
        or parsed.hostname != "huggingface.co"
        or port is not None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise SubmissionError("submission must use the public HTTPS Hugging Face Hub without credentials")
    parts = parsed.path.split("/")
    if len(parts) != 8 or parts[0] or parts[1] != "datasets" or parts[4] != "resolve":
        raise SubmissionError("submission is not a dataset packaging URL")
    owner, dataset, revision, asset, filename = parts[2], parts[3], parts[5], parts[6], parts[7]
    if filename != PACKAGING_FILENAME:
        raise SubmissionError("submission must name its asset packaging JSON exactly")
    if not _SEGMENT.fullmatch(owner) or not _SEGMENT.fullmatch(dataset) or not _SEGMENT.fullmatch(asset):
        raise SubmissionError("submission contains an invalid repository or asset segment")
    if owner in {".", ".."} or dataset in {".", ".."} or asset in {".", ".."}:
        raise SubmissionError("submission contains an escaping path segment")
    if not _HEX_40.fullmatch(revision):
        raise SubmissionError("submission revision must be a full lowercase commit hash")
    manifest_path = f"{asset}/{PACKAGING_FILENAME}"
    if parsed.path != f"/datasets/{owner}/{dataset}/resolve/{revision}/{manifest_path}":
        raise SubmissionError("submission URL is not canonical")
    return Submission(
        repo_id=f"{owner}/{dataset}",
        revision=revision,
        asset_name=asset,
        manifest_path=manifest_path,
        url=line,
    )


def parse_packaging_manifest(
    data: bytes | bytearray | memoryview,
    *,
    expected_package_id: str | None = None,
    max_bytes: int = DEFAULT_MAX_MANIFEST_BYTES,
) -> PackagingManifest:
    """Validate packaging fields and metadata references without reading files."""

    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer")
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ManifestError("packaging manifest must be bytes")
    raw = bytes(data)
    value = _decode_json_object(raw, maximum=max_bytes, label="packaging manifest")

    package_id = _safe_text(value.get("package_id"), "package_id", maximum=256)
    if not _PACKAGE_ID.fullmatch(package_id):
        raise ManifestError("package_id contains unsupported characters")
    if expected_package_id is not None:
        expected = _safe_text(expected_package_id, "expected_package_id", maximum=256)
        if not _PACKAGE_ID.fullmatch(expected):
            raise ManifestError("expected_package_id contains unsupported characters")
        if package_id.casefold() != expected.casefold():
            raise ManifestError("package_id conflicts with the pinned submission")
    license_name = _safe_text(value.get("license"), "license")
    format_version = _format_version(value.get("format_version"))

    raw_metadata = value.get("metadata", [])
    if not isinstance(raw_metadata, list) or len(raw_metadata) > DEFAULT_MAX_DEPENDENCIES:
        raise ManifestError("metadata must be a bounded array")
    entries: list[MetadataEntry] = []
    seen: set[str] = set()
    for item in raw_metadata:
        if not isinstance(item, Mapping):
            raise ManifestError("metadata entries must be objects")
        path = _metadata_path(item.get("name"))
        digest = _hash_value(item.get("hash"), "metadata hash")
        if path.casefold() in seen:
            raise ManifestError(f"duplicate metadata path: {path}")
        seen.add(path.casefold())
        entries.append(MetadataEntry(path=path, sha256=digest))

    content_hash = None
    package_hash = None
    if "content_hash" in value:
        content_hash = _hash_value(value["content_hash"], "content_hash")
    if "package_hash" in value:
        package_hash = _hash_value(value["package_hash"], "package_hash")
    return PackagingManifest(
        package_id=package_id,
        license=license_name,
        format_version=format_version,
        metadata=tuple(entries),
        sha256=hashlib.sha256(raw).hexdigest(),
        content_hash=content_hash,
        package_hash=package_hash,
    )


def _load_downloader() -> Callable[..., Any]:
    from huggingface_hub import hf_hub_download

    return hf_hub_download


def _provider_failure(record: dict[str, Any], exc: Exception) -> dict[str, Any]:
    response = getattr(exc, "response", None)
    status = getattr(exc, "status_code", None) or getattr(response, "status_code", None)
    if status in {401, 403}:
        code = "access_denied"
        message = "Public manifest access was denied; no terms were accepted and no token was used."
    else:
        code = "provider_unavailable"
        message = "The pinned manifest was unavailable; payload transfer remains locked."
    record["diagnostics"].append(_diagnostic(code, message, severity="warning"))
    return record


def _locked(record: dict[str, Any], code: str, message: str, *, path: str | None = None) -> dict[str, Any]:
    record["status"] = "locked"
    record["eligible"] = {action: False for action in _CAPABILITIES}
    record["diagnostics"].append(_diagnostic(code, message, severity="warning", path=path))
    return record


def resolve_pinned_manifest(
    submission_url: str = NVIDIA_BEARING_URL,
    *,
    cache_dir: str | Path,
    downloader: Callable[..., Any] | None = None,
    local_files_only: bool = False,
    timeout: float = 10.0,
    max_bytes: int = DEFAULT_MAX_MANIFEST_BYTES,
    expected_package_id: str | None = None,
) -> dict[str, Any]:
    """Fetch only one pinned packaging JSON and return locked package metadata.

    ``cache_dir`` is the caller-approved bounded resolver root. A dry-run first
    checks the resolved commit and file size. ``token=False`` and an explicit
    public endpoint prevent ambient credentials or endpoint redirection.
    """

    submission = parse_submission_line(submission_url)
    record = _base_record(submission)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout):
        raise ValueError("timeout must be finite")
    if not 0 < float(timeout) <= 120:
        raise ValueError("timeout must be in (0, 120] seconds")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer")
    try:
        cache = Path(cache_dir).expanduser().resolve(strict=True)
    except OSError as exc:
        raise ValueError("cache_dir must be an existing approved directory") from exc
    if not cache.is_dir():
        raise ValueError("cache_dir must be an existing approved directory")

    if downloader is None:
        try:
            downloader = _load_downloader()
        except ImportError:
            return _locked(
                record,
                "dependency_unavailable",
                "huggingface_hub with dry-run support is required for remote resolution.",
            )

    def call(*, dry_run: bool) -> Any:
        return downloader(
            repo_id=submission.repo_id,
            filename=submission.manifest_path,
            repo_type="dataset",
            revision=submission.revision,
            cache_dir=str(cache),
            etag_timeout=float(timeout),
            token=False,
            endpoint=PUBLIC_HUB_ENDPOINT,
            local_files_only=local_files_only,
            dry_run=dry_run,
        )

    try:
        preview = call(dry_run=True)
    except Exception as exc:
        return _provider_failure(record, exc)

    resolved_revision = getattr(preview, "commit_hash", None)
    if resolved_revision != submission.revision:
        raise IntegrityError("resolved revision does not match the pinned submission revision")
    remote_name = getattr(preview, "filename", None)
    if remote_name is not None and remote_name != submission.manifest_path:
        raise IntegrityError("resolved file path does not match the pinned manifest path")
    file_size = getattr(preview, "file_size", None)
    if file_size is not None:
        if isinstance(file_size, bool) or not isinstance(file_size, int) or file_size < 0:
            raise IntegrityError("provider returned an invalid manifest size")
        if file_size > max_bytes:
            return _locked(
                record,
                "manifest_too_large",
                f"Manifest exceeds the approved {max_bytes}-byte limit.",
                path=submission.manifest_path,
            )

    try:
        downloaded = call(dry_run=False)
    except Exception as exc:
        return _provider_failure(record, exc)
    if not isinstance(downloaded, (str, Path)):
        raise IntegrityError("downloader did not return a local manifest path")
    try:
        manifest_path = Path(downloaded).expanduser().resolve(strict=True)
        manifest_path.relative_to(cache)
    except (OSError, ValueError) as exc:
        raise IntegrityError("downloaded manifest escapes the approved cache or is unavailable") from exc
    if not manifest_path.is_file():
        raise IntegrityError("downloaded manifest is not a file")
    with manifest_path.open("rb") as source:
        raw = source.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise IntegrityError("downloaded manifest exceeds the approved byte limit")

    manifest = parse_packaging_manifest(
        raw,
        expected_package_id=expected_package_id,
        max_bytes=max_bytes,
    )
    _apply_manifest(record, manifest)
    _locked(
        record,
        "payload_locked",
        "Only the packaging JSON was requested; root, metadata and dependency payloads remain locked.",
        path=submission.manifest_path,
    )
    record["diagnostics"].append(
        _diagnostic(
            "source_frame_required",
            "A separate scene adapter must supply and validate the source frame and occurrences.",
            severity="info",
        )
    )
    return record


def resolve_nvidia_bearing(
    *,
    cache_dir: str | Path,
    downloader: Callable[..., Any] | None = None,
    local_files_only: bool = False,
    timeout: float = 10.0,
    max_bytes: int = DEFAULT_MAX_MANIFEST_BYTES,
    expected_package_id: str | None = None,
) -> dict[str, Any]:
    """Resolve the exact bearing submission from the verified source ledger."""

    return resolve_pinned_manifest(
        NVIDIA_BEARING_URL,
        cache_dir=cache_dir,
        downloader=downloader,
        local_files_only=local_files_only,
        timeout=timeout,
        max_bytes=max_bytes,
        expected_package_id=expected_package_id,
    )


def _resolve_under_root(root: Path, relative_path: str) -> Path:
    safe = _safe_relative_path(relative_path)
    candidate = root.joinpath(*PurePosixPath(safe).parts).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ManifestError(f"path escapes the package root: {safe}") from exc
    return candidate


def _read_optional(path: Path, *, maximum: int, label: str) -> bytes | None:
    if not path.is_file():
        return None
    with path.open("rb") as source:
        data = source.read(maximum + 1)
    if len(data) > maximum:
        raise ManifestError(f"{label} exceeds the {maximum}-byte limit")
    return data


def _verify_digest(data: bytes, expected: str, path: str) -> str:
    actual = hashlib.sha256(data).hexdigest()
    if not hmac.compare_digest(actual, expected):
        raise IntegrityError(f"sha256 mismatch for {path}: expected {expected}, actual {actual}")
    return actual


def _validate_attribution(value: Mapping[str, Any] | None) -> dict[str, str | None]:
    if value is None:
        return {"author": None, "notice": None}
    if not isinstance(value, Mapping):
        raise ManifestError("attribution must be an object")
    if "license" in value or "source_url" in value:
        raise ManifestError("attribution license and source_url come only from the verified manifest")
    result: dict[str, str | None] = {"author": None, "notice": None}
    for field in ("author", "notice"):
        item = value.get(field)
        if item is not None:
            result[field] = _safe_text(item, f"attribution.{field}")
    return result


def _validate_source_frame(value: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ManifestError("source_frame must be an object")
    metres = value.get("metres_per_unit")
    if isinstance(metres, bool) or not isinstance(metres, (int, float)) or not math.isfinite(metres):
        raise ManifestError("source_frame.metres_per_unit must be a finite number")
    if metres <= 0:
        raise ManifestError("source_frame.metres_per_unit must be positive")
    up = value.get("up")
    if up not in {"X", "Y", "Z"}:
        raise ManifestError("source_frame.up must be X, Y or Z")
    hand = value.get("hand")
    if hand not in {"right", "left"}:
        raise ManifestError("source_frame.hand must be right or left")
    return {"metres_per_unit": metres, "up": up, "hand": hand}


def _vector(value: object, field: str, length: int) -> list[Any]:
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise ManifestError(f"{field} must contain {length} numbers")
    result = list(value)
    for item in result:
        if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item):
            raise ManifestError(f"{field} must contain only finite numbers")
    return result


def _occurrence_path(value: object, field: str) -> str:
    text = _safe_text(value, field, maximum=1024)
    parts = text.split("/")
    if (
        not text.startswith("/")
        or "\\" in text
        or any(part in {".", ".."} for part in parts)
        or any(part == "" for part in parts[1:])
        or PurePosixPath(text).as_posix() != text
    ):
        raise ManifestError(f"{field} must be a canonical absolute occurrence path without escape segments")
    return text


def _validate_occurrences(value: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(value, (list, tuple)) or len(value) > 4096:
        raise ManifestError("occurrences must be a bounded array")
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for occurrence in value:
        if not isinstance(occurrence, Mapping):
            raise ManifestError("each occurrence must be an object")
        path = _occurrence_path(occurrence.get("path"), "occurrence.path")
        if path in seen:
            raise ManifestError(f"duplicate occurrence path: {path}")
        seen.add(path)
        prototype = _safe_text(occurrence.get("prototype"), "occurrence.prototype", maximum=256)
        parent_value = occurrence.get("parent")
        parent = None if parent_value is None else _occurrence_path(parent_value, "occurrence.parent")
        translation = _vector(occurrence.get("translation_m"), "occurrence.translation_m", 3)
        rotation = _vector(occurrence.get("rotation_xyzw"), "occurrence.rotation_xyzw", 4)
        scale = _vector(occurrence.get("scale"), "occurrence.scale", 3)
        norm = math.sqrt(sum(float(component) ** 2 for component in rotation))
        if not math.isclose(norm, 1.0, rel_tol=1e-9, abs_tol=1e-9):
            raise ManifestError("occurrence.rotation_xyzw must be unit length with scalar last")
        if any(component == 0 for component in scale):
            raise ManifestError("occurrence.scale must be non-zero; singular transforms are rejected")
        result.append(
            {
                "path": path,
                "prototype": prototype,
                "parent": parent,
                "translation_m": copy.deepcopy(translation),
                "rotation_xyzw": copy.deepcopy(rotation),
                "scale": copy.deepcopy(scale),
            }
        )
    return result


def _validate_rights(value: Mapping[str, Any] | None, *, subject: str) -> dict[str, str]:
    if value is not None and not isinstance(value, Mapping):
        raise RightsError(f"{subject} rights must be an object")
    source = value or {}
    result: dict[str, str] = {}
    for action in ("view", "redistribute"):
        decision = source.get(action, "unknown")
        if decision not in _RIGHT_VALUES:
            raise RightsError(f"{subject} {action} right is invalid")
        result[action] = decision
    for action, decision in source.items():
        if action in result:
            continue
        if not isinstance(action, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", action):
            raise RightsError(f"{subject} contains an invalid action name")
        if decision not in _RIGHT_VALUES:
            raise RightsError(f"{subject} {action} right is invalid")
        result[action] = decision
    return result


def _parse_root_metadata(data: bytes) -> list[str]:
    value = _decode_json_object(data, maximum=DEFAULT_MAX_METADATA_BYTES, label="root USD metadata")
    _format_version(value.get("format_version"))
    entries = value.get("entries")
    if not isinstance(entries, list) or not entries or len(entries) > DEFAULT_MAX_DEPENDENCIES:
        raise RootSelectionError("root metadata entries must be a non-empty bounded array")
    result: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        path = _safe_relative_path(entry, "root path")
        if not path.lower().endswith(USD_SUFFIXES):
            raise ManifestError(f"root path is not a USD layer: {path}")
        if path.casefold() in seen:
            raise ManifestError(f"duplicate root path: {path}")
        seen.add(path.casefold())
        result.append(path)
    return result


def _discover_root(package: Path, asset_name: str, root_path: str | None) -> str:
    """Apply NVIDIA's top-level/one-directory-down convention without recursion."""

    folders = [package]
    folders.extend(
        sorted(
            (
                path
                for path in package.iterdir()
                if path.is_dir() and not path.is_symlink() and not path.name.startswith(".")
            ),
            key=lambda path: path.name,
        )
    )
    named: list[str] = []
    all_candidates: list[str] = []
    ambiguous = False
    for folder in folders:
        for suffix in USD_SUFFIXES:
            candidate = folder / f"{asset_name}{suffix}"
            if candidate.is_file():
                resolved = _resolve_under_root(package, candidate.relative_to(package).as_posix())
                if resolved.is_file():
                    named.append(candidate.relative_to(package).as_posix())
        candidates = [path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in USD_SUFFIXES]
        relative = []
        for candidate in candidates:
            rel = candidate.relative_to(package).as_posix()
            resolved = _resolve_under_root(package, rel)
            if resolved.is_file():
                relative.append(rel)
                all_candidates.append(rel)
        if len(relative) > 1:
            ambiguous = True
    if root_path is not None:
        selected_path = _safe_relative_path(root_path, "root_path")
        if selected_path not in (named or all_candidates):
            raise RootSelectionError("root_path is not a discoverable package root")
        return selected_path
    # NVIDIA gives an asset-named root precedence over the single-USD fallback;
    # other ambiguous files must not hide that explicit convention.
    if named:
        if len(named) != 1:
            raise RootSelectionError("multiple asset-named roots found; root_path is required")
        return named[0]
    if ambiguous or len(all_candidates) != 1:
        raise RootSelectionError("root selection is ambiguous; root_path is required")
    return all_candidates[0]


def _parse_bom(data: bytes, *, maximum_items: int) -> list[dict[str, Any]]:
    value = _decode_json_object(data, maximum=DEFAULT_MAX_METADATA_BYTES, label="packaging BOM")
    _format_version(value.get("format_version"))
    items = value.get("items")
    if not isinstance(items, list) or not items or len(items) > maximum_items:
        raise ManifestError("BOM items must be a non-empty bounded array")
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, Mapping):
            raise ManifestError("BOM items must be objects")
        path = _safe_relative_path(item.get("relative_path"), "BOM relative_path")
        size = item.get("size")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ManifestError(f"BOM size is invalid for {path}")
        digest = _hash_value(item.get("hash"), "BOM hash")
        if path.casefold() in seen:
            raise ManifestError(f"duplicate BOM path: {path}")
        seen.add(path.casefold())
        result.append({"path": path, "size": size, "sha256": digest})
    return result


def _finish_local_record(
    record: dict[str, Any],
    *,
    complete: bool,
    package_rights: Mapping[str, str],
    dependency_rights: Mapping[str, Mapping[str, str]],
) -> dict[str, Any]:
    record["rights"] = copy.deepcopy(dict(package_rights))
    if not complete:
        record["status"] = "locked"
        record["eligible"] = {action: False for action in _CAPABILITIES}
        return record
    record["status"] = "resolved"
    record["diagnostics"].extend(
        [
            _diagnostic(
                "scene_adapter_required",
                "Manifest and file integrity passed; OpenUSD parsing and preview remain a separate adapter action.",
                severity="info",
            ),
            _diagnostic(
                "engineering_properties_unknown",
                "No collision, dynamics or manufacturing properties were supplied; those capabilities remain false.",
                severity="info",
            ),
        ]
    )
    attribution = record["attribution"]
    attribution_complete = bool(attribution.get("author") and attribution.get("notice") and attribution.get("license"))
    # Shared rights gate: an invalid SPDX licence expression must not make
    # the package redistributable, even when rights dicts allow it. This
    # reuses ai_service.assets.permissions (no import cycle: that module
    # imports nothing from here) so both paths fail closed identically.
    from ai_service.assets.permissions import validate_spdx_expression

    license_ok = True
    if attribution.get("license"):
        license_ok, _lic_reason = validate_spdx_expression(str(attribution["license"]))
        if not license_ok:
            record["diagnostics"].append(
                _diagnostic("invalid_spdx", f"Attribution licence is not a valid SPDX expression: {_lic_reason}")
            )
    dependencies_allowed = all(rights.get("redistribute") == "allowed" for rights in dependency_rights.values())
    record["eligible"]["redistribute"] = bool(
        package_rights.get("redistribute") == "allowed" and dependencies_allowed and attribution_complete and license_ok
    )
    # Preview and engineering capabilities are not inferred from file hashes.
    return record


def replay_local_package(
    package_dir: str | Path,
    submission: Submission,
    *,
    package_rights: Mapping[str, str] | None,
    dependency_rights: Mapping[str, Mapping[str, str]] | None,
    source_frame: Mapping[str, Any],
    occurrences: Sequence[Mapping[str, Any]] = (),
    attribution: Mapping[str, Any] | None = None,
    root_path: str | None = None,
    payload_resolver: Callable[[str], bytes | bytearray | memoryview | Path | None] | None = None,
    expected_package_id: str | None = None,
    max_manifest_bytes: int = DEFAULT_MAX_MANIFEST_BYTES,
    max_metadata_bytes: int = DEFAULT_MAX_METADATA_BYTES,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
    max_dependencies: int = DEFAULT_MAX_DEPENDENCIES,
) -> dict[str, Any]:
    """Replay an owned local package read-only with explicit rights and bounds."""

    if not isinstance(submission, Submission):
        raise TypeError("submission must be a Submission")
    if dependency_rights is not None and not isinstance(dependency_rights, Mapping):
        raise RightsError("dependency_rights must be an object keyed by relative path")
    record = _base_record(submission)
    for value, name in (
        (max_manifest_bytes, "max_manifest_bytes"),
        (max_metadata_bytes, "max_metadata_bytes"),
        (max_file_bytes, "max_file_bytes"),
        (max_total_bytes, "max_total_bytes"),
        (max_dependencies, "max_dependencies"),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    try:
        package = Path(package_dir).expanduser().resolve(strict=True)
    except OSError:
        return _locked(record, "manifest_unavailable", "Package directory is unavailable.")
    if not package.is_dir():
        raise ManifestError("package_dir must be a directory")

    manifest_file = package / PACKAGING_FILENAME
    raw_manifest = _read_optional(
        manifest_file,
        maximum=max_manifest_bytes,
        label="packaging manifest",
    )
    if raw_manifest is None:
        return _locked(
            record,
            "manifest_unavailable",
            "The packaging JSON is unavailable; payload transfer remains locked.",
            path=PACKAGING_FILENAME,
        )
    manifest = parse_packaging_manifest(
        raw_manifest,
        expected_package_id=expected_package_id,
        max_bytes=max_manifest_bytes,
    )
    _apply_manifest(record, manifest)

    # These inputs come from the separate scene/permission adapters, never from
    # untrusted packaging JSON. Validate them before any payload byte is read.
    frame = _validate_source_frame(source_frame)
    occurrence_records = _validate_occurrences(occurrences)
    record["source"] = frame
    record["occurrences"] = occurrence_records
    extra_attribution = _validate_attribution(attribution)
    record["attribution"]["author"] = extra_attribution["author"]
    record["attribution"]["notice"] = extra_attribution["notice"]
    rights = _validate_rights(package_rights, subject="package")
    if rights["view"] != "allowed":
        raise RightsError("package view right must be explicitly allowed before payload access")

    metadata_bytes: dict[str, bytes] = {}
    complete = True
    for index, entry in enumerate(manifest.metadata):
        path = _resolve_under_root(package, entry.path)
        data = _read_optional(path, maximum=max_metadata_bytes, label="packaging metadata")
        if data is None:
            complete = False
            record["diagnostics"].append(
                _diagnostic(
                    "metadata_unavailable",
                    "Referenced packaging metadata is unavailable.",
                    severity="warning",
                    path=entry.path,
                )
            )
            continue
        _verify_digest(data, entry.sha256, entry.path)
        metadata_bytes[entry.path] = data
        record["metadata"][index]["status"] = "verified"
        record["metadata"][index]["size"] = len(data)

    # A missing sidecar can carry nested terms or reachability rules. Do not
    # transfer any payload until every reference registered by the manifest has
    # been resolved and verified.
    if not complete:
        return _finish_local_record(
            record,
            complete=False,
            package_rights=rights,
            dependency_rights={},
        )

    root_metadata_path = f".metadata/{ROOT_USDS_FILENAME}"
    bom_metadata_path = f".metadata/{BOM_FILENAME}"
    declared_roots = None
    if root_metadata_path in metadata_bytes:
        declared_roots = _parse_root_metadata(metadata_bytes[root_metadata_path])
        if root_path is not None:
            selected_root = _safe_relative_path(root_path, "root_path")
            if selected_root not in declared_roots:
                raise RootSelectionError("root_path is not present in the declared root entries")
        elif len(declared_roots) == 1:
            selected_root = declared_roots[0]
        else:
            raise RootSelectionError("multiple roots are declared; root_path is required")
    elif any(entry.path == root_metadata_path for entry in manifest.metadata):
        return _finish_local_record(
            _locked(
                record,
                "root_metadata_unavailable",
                "Declared root metadata could not be read.",
                path=root_metadata_path,
            ),
            complete=False,
            package_rights=rights,
            dependency_rights={},
        )
    else:
        selected_root = _discover_root(package, submission.asset_name, root_path)

    if bom_metadata_path not in metadata_bytes:
        return _finish_local_record(
            _locked(
                record,
                "bom_unavailable",
                "A verified packaging BOM is required before payload access.",
                path=bom_metadata_path,
            ),
            complete=False,
            package_rights=rights,
            dependency_rights={},
        )
    items = _parse_bom(metadata_bytes[bom_metadata_path], maximum_items=max_dependencies)
    by_path = {item["path"]: item for item in items}
    if selected_root not in by_path:
        raise ManifestError("selected root is absent from the packaging BOM")

    # Build the complete dependency permission set before reading any payload.
    resolved_dependency_rights: dict[str, dict[str, str]] = {}
    missing_view: list[str] = []
    for item in items:
        path = item["path"]
        if path == selected_root:
            continue
        item_rights = _validate_rights((dependency_rights or {}).get(path), subject=f"dependency {path}")
        resolved_dependency_rights[path] = item_rights
        if item_rights["view"] != "allowed":
            missing_view.append(path)
    if missing_view:
        raise RightsError(f"dependency view right must be explicitly allowed: {missing_view[0]}")

    record["dependencies"] = [
        {
            "path": item["path"],
            "size": item["size"],
            "sha256": item["sha256"],
            "rights": copy.deepcopy(resolved_dependency_rights[item["path"]]),
            "status": "unavailable",
        }
        for item in items
        if item["path"] != selected_root
    ]
    dependency_index = {item["path"]: index for index, item in enumerate(record["dependencies"])}

    if payload_resolver is None:

        def payload_resolver(relative_path: str) -> Path | None:
            candidate = _resolve_under_root(package, relative_path)
            return candidate if candidate.is_file() else None

    if not callable(payload_resolver):
        raise TypeError("payload_resolver must be callable")

    total_bytes = 0
    for item in items:
        path = item["path"]
        if item["size"] > max_file_bytes or total_bytes + item["size"] > max_total_bytes:
            raise ManifestError(f"approved payload byte budget exceeded at {path}")
        try:
            resolved = payload_resolver(path)
        except FileNotFoundError:
            resolved = None
        if resolved is None:
            complete = False
            _locked(
                record,
                "payload_unavailable",
                "A referenced payload is unavailable; the package remains locked.",
                path=path,
            )
            break
        if isinstance(resolved, (bytes, bytearray, memoryview)):
            data = bytes(resolved)
        elif isinstance(resolved, Path):
            try:
                resolved_path = resolved.expanduser().resolve(strict=True)
                resolved_path.relative_to(package)
            except (OSError, ValueError) as exc:
                raise IntegrityError(f"payload resolver path escapes the package: {path}") from exc
            data = _read_optional(resolved_path, maximum=max_file_bytes, label="payload")
            if data is None:
                complete = False
                _locked(record, "payload_unavailable", "A referenced payload is unavailable.", path=path)
                break
        else:
            raise ManifestError("payload_resolver must return bytes, a local Path, or None")
        if len(data) > max_file_bytes:
            raise ManifestError(f"payload exceeds the per-file byte limit: {path}")
        total_bytes += len(data)
        if total_bytes > max_total_bytes:
            raise ManifestError("approved total payload byte budget exceeded")
        actual_digest = _verify_digest(data, item["sha256"], path)
        if len(data) != item["size"]:
            raise IntegrityError(f"size mismatch for {path}: expected {item['size']}, actual {len(data)}")
        if path == selected_root:
            record["path"] = path
            record["sha256"] = actual_digest
        else:
            dependency = record["dependencies"][dependency_index[path]]
            dependency["status"] = "verified"
            dependency["sha256"] = actual_digest
            dependency["size"] = len(data)

    if complete and record["path"] is None:
        complete = False
        _locked(record, "root_unavailable", "The selected root was not verified.", path=selected_root)
    return _finish_local_record(
        record,
        complete=complete and all(not item["code"].endswith("unavailable") for item in record["diagnostics"]),
        package_rights=rights,
        dependency_rights=resolved_dependency_rights,
    )


def authorize(record: Mapping[str, Any], action: str) -> None:
    """Enforce a capability flag; unknown or unavailable actions never proceed."""

    if action not in _CAPABILITIES:
        raise ValueError(f"unknown asset action: {action}")
    eligible = record.get("eligible")
    allowed = isinstance(eligible, Mapping) and eligible.get(action) is True
    if record.get("status") != "resolved" or not allowed:
        identity = record.get("package_id") or record.get("project_id") or "unknown"
        raise PermissionError(f"{action} is not authorized for {identity}; status={record.get('status', 'unknown')}")


__all__ = [
    "BOM_FILENAME",
    "IntegrityError",
    "ManifestError",
    "MetadataEntry",
    "NVIDIA_BEARING_URL",
    "PACKAGING_FILENAME",
    "PackagingManifest",
    "ROOT_USDS_FILENAME",
    "RightsError",
    "RootSelectionError",
    "SimReadyError",
    "Submission",
    "SubmissionError",
    "authorize",
    "parse_packaging_manifest",
    "parse_submission_line",
    "replay_local_package",
    "resolve_nvidia_bearing",
    "resolve_pinned_manifest",
]
