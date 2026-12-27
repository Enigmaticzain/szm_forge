"""Reusable defensive primitives for SZM Forge.

Pure standard library. These helpers are intentionally conservative: they do not
execute, import or shell out to the artefacts they inspect, so they are safe to
run on untrusted downloads in a CI job or on a laptop.

Public surface
--------------
- ``inspect_archive``      : zip/tar bomb, traversal, link and exec checks
- ``inspect_project_bundle``: SZM project-file / engineering asset validation
- ``inspect_model_file``   : AI model format + integrity + unsafe-deserialisation checks
- ``validate_message``     : bounded JSON-schema subset validator for IPC payloads
- ``write_manifest`` / ``verify_manifest`` : artefact integrity manifests
- ``scan_text_for_secrets``: synthetic/real credential pattern detection
- ``safe_relative_path``   : normalised, traversal-free relative path helper

Policy defaults live in ``security/security-policy.json``.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import posixpath
import re
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

MB = 1024 * 1024
GB = 1024 * MB


# ---------------------------------------------------------------------------
# Hashing and paths
# ---------------------------------------------------------------------------

def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: str | os.PathLike[str], chunk: int = 1 * MB) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


_TRAVERSAL_MARKERS = ("..", "~")


def safe_relative_path(name: str) -> tuple[bool, str]:
    """Return ``(ok, normalised)`` for a path taken from an untrusted archive.

    Rejects absolute paths, drive letters, UNC prefixes, ``..`` segments and
    NUL bytes. The normalised value is POSIX-style and never starts with ``/``.
    """
    if not name or "\x00" in name or name.strip() != name:
        return False, ""
    candidate = name.replace("\\", "/")
    if candidate.startswith("/") or re.match(r"^[A-Za-z]:", candidate):
        return False, ""
    if candidate.startswith("//"):
        return False, ""
    parts = [part for part in candidate.split("/") if part not in ("", ".")]
    if any(part in _TRAVERSAL_MARKERS for part in parts):
        return False, ""
    normalised = posixpath.normpath("/".join(parts)) if parts else ""
    if not normalised or normalised.startswith(".."):
        return False, ""
    return True, normalised


# ---------------------------------------------------------------------------
# Secret patterns
# ---------------------------------------------------------------------------

#: ``(rule id, compiled pattern, human description)``. Patterns are deliberately
#: narrow so ordinary code and documentation never trip them by accident.
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("SEC-AWS-KEY", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "AWS access key id"),
    ("SEC-GITHUB-PAT", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "GitHub token"),
    ("SEC-GITHUB-FINE", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"), "GitHub fine-grained token"),
    ("SEC-NPM-TOKEN", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"), "npm publish token"),
    ("SEC-SLACK-TOKEN", re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}\b"), "Slack token"),
    ("SEC-HF-TOKEN", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"), "Hugging Face token"),
    ("SEC-GOOGLE-KEY", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "Google API key"),
    ("SEC-PRIVATE-KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"), "private key block"),
    ("SEC-OPENAI-KEY", re.compile(r"\bsk-[A-Za-z0-9]{20}T3BlbkFJ[A-Za-z0-9]{20}\b"), "OpenAI API key"),
)


def scan_text_for_secrets(text: str) -> list[tuple[str, str]]:
    """Return ``[(rule_id, description), ...]`` for credential-like strings."""
    found: list[tuple[str, str]] = []
    for rule, pattern, description in SECRET_PATTERNS:
        if pattern.search(text):
            found.append((rule, description))
    return found


# ---------------------------------------------------------------------------
# Archives
# ---------------------------------------------------------------------------

@dataclass
class Limits:
    max_entries: int = 20_000
    max_total_uncompressed_bytes: int = 8 * GB
    max_single_entry_bytes: int = 2 * GB
    max_expansion_ratio: float = 200.0
    max_depth: int = 3
    max_compressed_bytes: int = 2 * GB

    @classmethod
    def from_policy(cls, policy: dict[str, Any] | None) -> "Limits":
        policy = policy or {}
        model = policy.get("model_loading", {})
        limits = cls()
        if isinstance(model.get("max_archive_expansion_ratio"), (int, float)):
            limits.max_expansion_ratio = float(model["max_archive_expansion_ratio"])
        if isinstance(model.get("max_single_file_gb"), (int, float)):
            limits.max_single_entry_bytes = int(float(model["max_single_file_gb"]) * GB)
        return limits


EXECUTABLE_SUFFIXES = {
    ".exe", ".dll", ".so", ".dylib", ".bat", ".cmd", ".com", ".ps1", ".sh",
    ".scr", ".msi", ".jar", ".vbs", ".js", ".mjs", ".cjs", ".py", ".pyc",
    ".pkl", ".pickle", ".bin", ".app", ".pkg", ".deb", ".rpm", ".elf",
}
ALLOWED_PROJECT_SUFFIXES = {
    ".json", ".dxf", ".step", ".stp", ".stl", ".obj", ".3mf", ".gltf", ".glb",
    ".usda", ".usdc", ".usdz", ".png", ".jpg", ".jpeg", ".webp", ".svg",
    ".txt", ".md", ".csv", ".yaml", ".yml", ".toml", ".npy", ".safetensors",
    ".gguf", ".onnx", ".pdf", ".kicad_pcb", ".kicad_sch", ".gbr", ".nc",
}


@dataclass
class InspectionResult:
    kind: str
    path: str
    verdict: str = "accepted"  # accepted | rejected | needs_review
    findings: list[dict[str, str]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def reject(self, rule: str, message: str) -> None:
        self.findings.append({"rule": rule, "severity": "error", "message": message})
        self.verdict = "rejected"

    def warn(self, rule: str, message: str) -> None:
        self.findings.append({"rule": rule, "severity": "warning", "message": message})
        if self.verdict == "accepted":
            self.verdict = "needs_review"

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "path": self.path,
            "verdict": self.verdict,
            "findings": self.findings,
            "metadata": self.metadata,
        }


def _iter_archive_members(path: Path) -> Iterator[tuple[str, int, bool, bool]]:
    """Yield ``(name, size, is_symlink, is_dir)`` without extracting anything."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                mode = info.external_attr >> 16
                is_link = bool(mode & 0o120000)
                yield info.filename, info.file_size, is_link, info.is_dir()
        return
    if tarfile.is_tarfile(path):
        with tarfile.open(path, "r:*") as archive:
            for member in archive.getmembers():
                yield member.name, int(member.size), member.issym() or member.islnk(), member.isdir()
        return
    raise ValueError("not a zip or tar archive")


def inspect_archive(path: str | os.PathLike[str], limits: Limits | None = None) -> InspectionResult:
    """Inspect an archive without extracting it."""
    limits = limits or Limits()
    target = Path(path)
    result = InspectionResult(kind="archive", path=str(target))
    try:
        size = target.stat().st_size
    except OSError as exc:
        result.reject("ARC000", f"cannot stat archive: {exc}")
        return result
    result.metadata["compressed_bytes"] = size
    if size > limits.max_compressed_bytes:
        result.reject("ARC007", f"archive {size} bytes exceeds {limits.max_compressed_bytes} limit")
        return result

    try:
        members = list(_iter_archive_members(target))
    except (ValueError, tarfile.TarError, zipfile.BadZipFile, OSError) as exc:
        result.reject("ARC001", f"unreadable archive: {exc}")
        return result

    if len(members) > limits.max_entries:
        result.reject("ARC006", f"{len(members)} entries exceeds {limits.max_entries} limit")

    total = 0
    suspicious: list[str] = []
    for name, entry_size, is_link, is_dir in members:
        ok, normalised = safe_relative_path(name)
        if not ok:
            result.reject("ARC002", f"unsafe archive path: {name!r}")
            continue
        if is_link:
            result.reject("ARC003", f"archive contains a link entry: {name!r}")
        if entry_size > limits.max_single_entry_bytes:
            result.reject("ARC004", f"entry {normalised!r} is {entry_size} bytes, over single-file limit")
        total += max(entry_size, 0)
        suffix = posixpath.splitext(normalised)[1].lower()
        if not is_dir and suffix in EXECUTABLE_SUFFIXES:
            suspicious.append(normalised)
        if normalised.count("/") > limits.max_depth:
            result.warn("ARC009", f"entry {normalised!r} is nested deeper than {limits.max_depth} levels")

    result.metadata["entries"] = len(members)
    result.metadata["uncompressed_bytes"] = total
    if total > limits.max_total_uncompressed_bytes:
        result.reject("ARC005", f"uncompressed total {total} bytes exceeds limit")
    if size > 0:
        ratio = total / size
        result.metadata["expansion_ratio"] = round(ratio, 2)
        if ratio > limits.max_expansion_ratio:
            result.reject("ARC008", f"expansion ratio {ratio:.1f} exceeds {limits.max_expansion_ratio}")
    if suspicious:
        result.warn(
            "ARC010",
            "archive contains executable or deserialisation content: " + ", ".join(sorted(suspicious)[:10]),
        )
    return result


# ---------------------------------------------------------------------------
# Project bundles / engineering assets
# ---------------------------------------------------------------------------

FORBIDDEN_BUNDLE_KEYS = {
    "postinstall", "preinstall", "install_script", "installscript", "exec",
    "execute", "command", "commands", "shell", "script", "entrypoint",
    "run_program", "subprocess", "eval", "load_plugin", "plugin_url",
}
EXTERNAL_REF_SCHEMES = ("http://", "https://", "ftp://", "smb://", "file://", "git+", "git@")


def _walk_json(node: Any, trail: str, hits: list[tuple[str, str]]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            key_norm = str(key).strip().lower()
            where = f"{trail}.{key}" if trail else str(key)
            if key_norm in FORBIDDEN_BUNDLE_KEYS:
                hits.append(("PB004", f"project requests executable behaviour at {where!r}"))
            _walk_json(value, where, hits)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            _walk_json(value, f"{trail}[{index}]", hits)
    elif isinstance(node, str):
        lowered = node.strip().lower()
        if lowered.startswith(EXTERNAL_REF_SCHEMES):
            hits.append(("PB005", f"external reference at {trail!r}: {node[:80]}"))
        elif ".." in node.replace("\\", "/").split("/"):
            hits.append(("PB006", f"path traversal sequence at {trail!r}: {node[:80]}"))


def inspect_project_bundle(path: str | os.PathLike[str], limits: Limits | None = None,
                           max_json_bytes: int = 64 * MB) -> InspectionResult:
    """Validate an SZM project bundle (``.json`` document or ``.zip`` package).

    Project files are treated as untrusted: nothing is executed, sizes are
    bounded, paths must stay relative and embedded commands are rejected.
    """
    limits = limits or Limits()
    target = Path(path)
    result = InspectionResult(kind="project", path=str(target))
    if not target.exists() or not target.is_file():
        result.reject("PB000", "project file does not exist")
        return result
    size = target.stat().st_size
    result.metadata["bytes"] = size
    if size > max_json_bytes:
        result.reject("PB001", f"project file {size} bytes exceeds {max_json_bytes} limit")
        return result

    suffix = target.suffix.lower()
    if suffix == ".zip":
        archive = inspect_archive(target, limits)
        result.metadata["archive"] = archive.as_dict()
        if archive.verdict == "rejected":
            result.verdict = "rejected"
            result.findings.append({"rule": "PB007", "severity": "error",
                                    "message": "project archive failed archive validation"})
        for finding in archive.findings:
            result.findings.append(finding)
        try:
            with zipfile.ZipFile(target) as bundle:
                names = bundle.namelist()
                for name in names:
                    entry_suffix = posixpath.splitext(name)[1].lower()
                    if entry_suffix and entry_suffix not in ALLOWED_PROJECT_SUFFIXES:
                        result.warn("PB008", f"project bundle contains unsupported file type: {name}")
                json_names = [n for n in names if n.lower().endswith(".json") and n.count("/") <= 1]
                if not json_names:
                    result.warn("PB009", "project bundle has no top-level JSON manifest")
                for name in json_names[:3]:
                    payload = bundle.read(name)
                    if len(payload) > max_json_bytes:
                        result.reject("PB001", f"embedded {name} exceeds JSON size limit")
                        break
                    _validate_project_document(payload, result)
        except (zipfile.BadZipFile, OSError, KeyError) as exc:
            result.reject("PB001", f"unreadable project bundle: {exc}")
        return result

    if suffix not in (".json", ".szm"):
        result.warn("PB002", f"unrecognised project extension {suffix!r}; content is not executed")
    payload = target.read_bytes()
    if len(payload) > max_json_bytes:
        result.reject("PB001", f"project file {len(payload)} bytes exceeds {max_json_bytes} limit")
        return result
    _validate_project_document(payload, result)
    return result


def _validate_project_document(payload: bytes, result: InspectionResult) -> None:
    if b"\x00" in payload[:4096]:
        result.reject("PB003", "project document contains NUL bytes; refusing to parse")
        return
    try:
        document = json.loads(payload.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        result.reject("PB003", f"project document is not valid UTF-8 JSON: {exc}")
        return
    if not isinstance(document, (dict, list)):
        result.reject("PB003", "project document must be a JSON object or array")
        return
    if isinstance(document, dict):
        schema = document.get("schema_version", document.get("schemaVersion"))
        result.metadata["schema_version"] = schema
        if schema is not None and not isinstance(schema, (int, str)):
            result.warn("PB010", "schema_version has an unexpected type")
        if schema is None:
            result.warn("PB011", "project document has no schema_version; migration may be required")
    hits: list[tuple[str, str]] = []
    _walk_json(document, "", hits)
    for rule, message in hits[:40]:
        if rule == "PB004":
            result.reject(rule, message)
        else:
            result.warn(rule, message)


# ---------------------------------------------------------------------------
# AI model files
# ---------------------------------------------------------------------------

SAFE_MODEL_SUFFIXES = {".safetensors", ".gguf", ".onnx", ".json", ".txt", ".md", ".model"}
UNSAFE_MODEL_SUFFIXES = {".pkl", ".pickle", ".joblib", ".pt", ".pth", ".ckpt", ".h5", ".keras", ".msgpack", ".npz"}
_PICKLE_OPCODES = (b"\x80\x02", b"\x80\x03", b"\x80\x04", b"\x80\x05")
_PICKLE_GLOBALS = (b"posix\nsystem", b"subprocess", b"os\nsystem", b"builtins\neval", b"__reduce__")


def inspect_model_file(path: str | os.PathLike[str], limits: Limits | None = None) -> InspectionResult:
    """Inspect a model artefact for format, size and unsafe-deserialisation risk."""
    limits = limits or Limits()
    target = Path(path)
    result = InspectionResult(kind="model", path=str(target))
    if not target.is_file():
        result.reject("MDL000", "model file does not exist")
        return result
    size = target.stat().st_size
    result.metadata.update({"bytes": size, "sha256": sha256_file(target)})
    if size > limits.max_single_entry_bytes:
        result.reject("MDL001", f"model {size} bytes exceeds single-file limit")
    suffix = target.suffix.lower()
    result.metadata["suffix"] = suffix
    if suffix in UNSAFE_MODEL_SUFFIXES:
        result.reject(
            "MDL002",
            f"{suffix} is an unsafe serialisation format; require a data-only format "
            "(safetensors/gguf/onnx) or an owner-approved exception",
        )
    elif suffix not in SAFE_MODEL_SUFFIXES:
        result.warn("MDL003", f"unrecognised model format {suffix!r}; requires review")

    if suffix == ".safetensors":
        try:
            with open(target, "rb") as handle:
                header_len = int.from_bytes(handle.read(8), "little")
                if header_len <= 0 or header_len > 100 * MB:
                    result.reject("MDL004", f"implausible safetensors header length {header_len}")
                    return result
                header = json.loads(handle.read(header_len).decode("utf-8"))
        except (OSError, ValueError) as exc:
            result.reject("MDL004", f"invalid safetensors header: {exc}")
            return result
        if not isinstance(header, dict):
            result.reject("MDL004", "safetensors header is not an object")
            return result
        declared = 8 + header_len
        for key, meta in header.items():
            if key == "__metadata__":
                continue
            if not isinstance(meta, dict):
                result.reject("MDL004", f"tensor entry {key!r} is malformed")
                continue
            offsets = meta.get("data_offsets")
            if not (isinstance(offsets, list) and len(offsets) == 2):
                result.reject("MDL004", f"tensor {key!r} has no valid data_offsets")
                continue
            end = declared + int(offsets[1])
            if end > size:
                result.reject("MDL005", f"tensor {key!r} extends past end of file")
        result.metadata["tensors"] = len([k for k in header if k != "__metadata__"])
    else:
        sample = target.read_bytes()[:64 * 1024]
        if any(opcode in sample for opcode in _PICKLE_OPCODES) or any(g in sample for g in _PICKLE_GLOBALS):
            result.reject("MDL006", "file contains pickle/deserialisation opcodes; treat as executable content")
    return result


# ---------------------------------------------------------------------------
# Bounded JSON-schema subset (IPC / local-service messages)
# ---------------------------------------------------------------------------

_MESSAGE_MAX_BYTES_DEFAULT = 64 * 1024


def validate_message(instance: Any, schema: dict[str, Any], *, path: str = "$") -> list[str]:
    """Validate ``instance`` against the supported JSON-schema subset.

    Supported keywords: ``type`` (including lists), ``required``, ``properties``,
    ``additionalProperties`` (bool), ``enum``, ``maximum``/``minimum``,
    ``maxLength``/``minLength``, ``maxItems``/``minItems``, ``pattern``,
    ``items``. Unknown keywords are ignored, which keeps the validator small;
    schemas under ``security/ipc-schemas`` only use the supported set.
    """
    errors: list[str] = []

    def check(value: Any, node: dict[str, Any], where: str) -> None:
        types = node.get("type")
        if types is not None:
            wanted = types if isinstance(types, list) else [types]
            if not any(_matches_type(value, name) for name in wanted):
                errors.append(f"{where}: expected {wanted}, got {type(value).__name__}")
                return
        if "enum" in node and value not in node["enum"]:
            errors.append(f"{where}: value {value!r} not in enum")
        if isinstance(value, str):
            if "maxLength" in node and len(value) > int(node["maxLength"]):
                errors.append(f"{where}: string longer than {node['maxLength']}")
            if "minLength" in node and len(value) < int(node["minLength"]):
                errors.append(f"{where}: string shorter than {node['minLength']}")
            if "pattern" in node and not re.search(str(node["pattern"]), value):
                errors.append(f"{where}: string does not match pattern")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "maximum" in node and value > node["maximum"]:
                errors.append(f"{where}: number above maximum")
            if "minimum" in node and value < node["minimum"]:
                errors.append(f"{where}: number below minimum")
        if isinstance(value, list):
            if "maxItems" in node and len(value) > int(node["maxItems"]):
                errors.append(f"{where}: more than {node['maxItems']} items")
            if "minItems" in node and len(value) < int(node["minItems"]):
                errors.append(f"{where}: fewer than {node['minItems']} items")
            item_schema = node.get("items")
            if isinstance(item_schema, dict):
                for index, item in enumerate(value):
                    check(item, item_schema, f"{where}[{index}]")
        if isinstance(value, dict):
            for key in node.get("required", []):
                if key not in value:
                    errors.append(f"{where}: missing required property {key!r}")
            properties = node.get("properties", {})
            if node.get("additionalProperties") is False:
                for key in value:
                    if key not in properties:
                        errors.append(f"{where}: unexpected property {key!r}")
            for key, sub in properties.items():
                if key in value and isinstance(sub, dict):
                    check(value[key], sub, f"{where}.{key}")

    check(instance, schema, path)
    return errors


def _matches_type(value: Any, name: str) -> bool:
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    return True


def load_bounded_json(payload: bytes, *, max_bytes: int = _MESSAGE_MAX_BYTES_DEFAULT) -> Any:
    """Parse JSON with a hard byte cap (IPC / local HTTP boundary guard)."""
    if len(payload) > max_bytes:
        raise ValueError(f"message of {len(payload)} bytes exceeds {max_bytes} byte limit")
    if payload[:1] not in (b"{", b"[", b" ", b"\n", b"\t"):
        raise ValueError("message does not start with a JSON object or array")
    return json.loads(payload.decode("utf-8", "strict"))


# ---------------------------------------------------------------------------
# Artefact manifests
# ---------------------------------------------------------------------------

def write_manifest(directory: str | os.PathLike[str], output: str | os.PathLike[str]) -> dict[str, Any]:
    """Write ``{path, sha256, bytes}`` for every file under ``directory``."""
    root = Path(directory)
    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        entries.append({
            "path": path.relative_to(root).as_posix(),
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        })
    manifest = {"kind": "szm-artifact-manifest", "version": 1, "root": root.name, "files": entries}
    Path(output).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify_manifest(manifest: dict[str, Any] | str | os.PathLike[str],
                    directory: str | os.PathLike[str]) -> list[str]:
    """Return a list of problems; an empty list means the artefacts match.

    Any modified, missing, added or path-escaping file is a failure.
    """
    if isinstance(manifest, (str, os.PathLike)):
        manifest = json.loads(Path(manifest).read_text(encoding="utf-8"))
    root = Path(directory)
    problems: list[str] = []
    if manifest.get("kind") != "szm-artifact-manifest":
        problems.append("manifest kind is not szm-artifact-manifest")
    expected: dict[str, dict[str, Any]] = {}
    for entry in manifest.get("files", []):
        ok, normalised = safe_relative_path(str(entry.get("path", "")))
        if not ok:
            problems.append(f"manifest contains unsafe path: {entry.get('path')!r}")
            continue
        expected[normalised] = entry
    seen: set[str] = set()
    for relative, entry in expected.items():
        target = root / relative
        if not target.is_file():
            problems.append(f"missing artefact: {relative}")
            continue
        seen.add(relative)
        digest = sha256_file(target)
        if digest != entry.get("sha256"):
            problems.append(f"digest mismatch: {relative}")
        if target.stat().st_size != entry.get("bytes"):
            problems.append(f"size mismatch: {relative}")
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            relative = path.relative_to(root).as_posix()
            if relative not in expected:
                problems.append(f"unexpected artefact: {relative}")
    return problems


# ---------------------------------------------------------------------------
# Helpers shared with the CLI
# ---------------------------------------------------------------------------

def load_json_file(path: str | os.PathLike[str]) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def parse_timestamp(value: str) -> "date":
    from datetime import date

    return date.fromisoformat(value)


def iter_text_files(root: str | os.PathLike[str], *, skip_dirs: Iterable[str] = (),
                    skip_suffixes: Sequence[str] = (), max_bytes: int = 2 * MB) -> Iterator[Path]:
    """Yield plausible text files, skipping vendor trees and large binaries."""
    root_path = Path(root)
    skip_dir_names = set(skip_dirs)
    skip_suffix_set = {s.lower() for s in skip_suffixes}
    for current, dirs, files in os.walk(root_path):
        dirs[:] = sorted(d for d in dirs if d not in skip_dir_names and not d.startswith(".git"))
        for name in sorted(files):
            path = Path(current) / name
            if path.suffix.lower() in skip_suffix_set:
                continue
            try:
                if path.is_symlink() or not path.is_file() or path.stat().st_size > max_bytes:
                    continue
                with open(path, "rb") as handle:
                    if b"\x00" in handle.read(1024):
                        continue
            except OSError:
                continue
            yield path


__all__ = [
    "ALLOWED_PROJECT_SUFFIXES",
    "EXECUTABLE_SUFFIXES",
    "InspectionResult",
    "Limits",
    "SECRET_PATTERNS",
    "inspect_archive",
    "inspect_model_file",
    "inspect_project_bundle",
    "iter_text_files",
    "load_bounded_json",
    "load_json_file",
    "parse_timestamp",
    "safe_relative_path",
    "scan_text_for_secrets",
    "sha256_bytes",
    "sha256_file",
    "validate_message",
    "verify_manifest",
    "write_manifest",
]
