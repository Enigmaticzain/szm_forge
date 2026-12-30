"""Offline, rights-filtered project transfer archives (assignment 13.003).

The normalized asset record is the exchange contract from
``agent_plans/README.md#asset-contract``.  This module plans a send-project
preview and writes a deterministic ZIP containing only payloads whose declared
SHA-256 and redistribution permission both check out.  A denied, unknown,
missing or substituted nested file remains in the preview as a reference and a
named, pose-bearing placeholder; its bytes are never copied into the archive.

Normal entry points
-------------------
``preview_project_transfer(asset, payloads)`` returns the JSON-safe preview.
``build_project_archive(asset, payloads)`` returns ``(zip_bytes, preview)``.
``assess_solve_bindings`` revalidates complete root+dependency input bindings
against observed bytes without changing occurrence placements.

Reuse notes
-----------
The implementation calls the existing offline APIs in
``ai_service.assets.permissions``: ``evaluate_bundle`` for the whole-tree
 decision, ``compute_effective_permissions`` for each node's own rights,
``most_restrictive`` for ancestor folding, ``verify_content_hash`` and
``sha256_hex`` for actual bytes, and ``dependency_tree_digest`` for the retained
reference tree.  The normalized contract has one per-use ``rights`` mapping;
``_permission_tree`` adapts that mapping to the registry/model layers expected
by the older permission API without weakening either layer.

The pinned tools-python ``validate_full_spdx_document``
(``cef432adee09dbff2eedf7e33e4aa8be7c11ccfd``, Apache-2.0) is not imported:
this archive task needs the existing expression-level check, not full SPDX
 document parsing.  The pinned sqlite ``sqlite3_backup_init`` is not applicable
because transfer state is bytes/ZIP/JSON, not a SQLite backup.  NVIDIA
SimReady ``read_packaging`` and Hugging Face ``hf_hub_download`` remain
reference pointers only; no network fetch or third-party payload is used here.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import zipfile
from collections.abc import Mapping, Sequence
from typing import Any

from ai_service.assets.permissions import (
    ACTIONS,
    build_notice_bundle,
    compute_effective_permissions,
    dependency_tree_digest,
    evaluate_bundle,
    is_valid_sha256,
    most_restrictive,
    sha256_hex,
    verify_content_hash,
)

__all__ = [
    "asset_input_bindings",
    "combined_asset_input_digest",
    "create_solve_binding",
    "assess_solve_bindings",
    "preview_project_transfer",
    "build_project_archive",
]

_MANIFEST_NAME = "szm_project_manifest.json"
_PERMISSIONS = frozenset({"allowed", "denied", "unknown"})
_UP_AXES = frozenset({"X", "Y", "Z", "-X", "-Y", "-Z"})


def _fail(message: str) -> None:
    raise ValueError(f"Invalid asset reference: {message}")


def _string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _fail(f"{field} must be a non-empty string")
    return value


def _binding_sort_key(item: dict[str, str]) -> tuple[bytes, bytes]:
    """Match the TypeScript canonical UTF-8 ordering for exchange bindings."""
    return item["path"].encode("utf-8"), item["sha256"].encode("ascii")


def _path(value: Any, field: str) -> str:
    path = _string(value, field)
    if (
        "\0" in path
        or "\\" in path
        or path.startswith("/")
        or (len(path) >= 2 and path[1] == ":" and path[0].isalpha())
    ):
        _fail(f"{field} must be a portable relative path")
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        _fail(f"{field} contains an unsafe path segment")
    if path == _MANIFEST_NAME:
        _fail(f"{field} uses the reserved archive manifest name")
    return path


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{field} must be a finite number")
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError):
        _fail(f"{field} must be a finite number")
    if not math.isfinite(result):
        _fail(f"{field} must be a finite number")
    return result


def _vector(value: Any, length: int, field: str) -> list[float]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)) or len(value) != length:
        _fail(f"{field} must contain {length} numbers")
    return [_number(entry, f"{field}[{index}]") for index, entry in enumerate(value)]


def _rights(value: Any, field: str) -> dict[str, str]:
    if not isinstance(value, dict):
        _fail(f"{field} must be an object")
    result: dict[str, str] = {}
    for action, decision in value.items():
        if not isinstance(action, str) or not isinstance(decision, str) or decision not in _PERMISSIONS:
            _fail(f"{field}.{action} must be allowed, denied or unknown")
        result[action] = decision
    return result


def _source(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail("source must be an object")
    metres = _number(value.get("metres_per_unit"), "source.metres_per_unit")
    if metres <= 0:
        _fail("source.metres_per_unit must be positive; missing units are rejected")
    if value.get("up") not in _UP_AXES:
        _fail("source.up must be X, Y, Z, -X, -Y or -Z")
    if value.get("hand") not in {"left", "right"}:
        _fail("source.hand must be left or right")
    return {"metres_per_unit": value["metres_per_unit"], "up": value["up"], "hand": value["hand"]}


def _occurrence(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{field} must be an object")
    _string(value.get("path"), f"{field}.path")
    _string(value.get("prototype"), f"{field}.prototype")
    if "parent" not in value:
        _fail(f"{field}.parent is required (use null for a root occurrence)")
    parent = value["parent"]
    if parent is not None:
        _string(parent, f"{field}.parent")
    translation = _vector(value.get("translation_m"), 3, f"{field}.translation_m")
    rotation = _vector(value.get("rotation_xyzw"), 4, f"{field}.rotation_xyzw")
    if not math.isclose(math.sqrt(sum(entry * entry for entry in rotation)), 1.0, abs_tol=1.0e-9):
        _fail(f"{field}.rotation_xyzw must be a unit quaternion (scalar last)")
    scale = _vector(value.get("scale"), 3, f"{field}.scale")
    if any(entry <= 0 for entry in scale):
        _fail(f"{field}.scale must be positive; flipped or non-rigid scale is rejected")
    result = copy.deepcopy(value)
    # Store validated numeric values, while retaining optional id/variant and
    # any provider-specific occurrence metadata for the exchange adapter.
    result["translation_m"] = translation
    result["rotation_xyzw"] = rotation
    result["scale"] = scale
    result["parent"] = parent
    if "id" in result:
        _string(result["id"], f"{field}.id")
    if "variant" in result:
        _string(result["variant"], f"{field}.variant")
    return result


def _dependency(value: Any, field: str, ancestors: set[int]) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{field} must be an object")
    identity = id(value)
    if identity in ancestors:
        _fail(f"{field} contains a dependency cycle")
    ancestors.add(identity)
    result = copy.deepcopy(value)
    result["path"] = _path(value.get("path"), f"{field}.path")
    result["sha256"] = value.get("sha256")
    if not is_valid_sha256(result["sha256"]):
        _fail(f"{field}.sha256 must be 64 lowercase hexadecimal characters")
    result["rights"] = _rights(value.get("rights"), f"{field}.rights")
    for key in ("kind", "owner", "revision", "evidence", "status"):
        if key in value:
            result[key] = _string(value[key], f"{field}.{key}")
    nested = value.get("dependencies", [])
    if not isinstance(nested, list):
        _fail(f"{field}.dependencies must be a list")
    result["dependencies"] = [
        _dependency(entry, f"{field}.dependencies[{index}]", ancestors)
        for index, entry in enumerate(nested)
    ]
    ancestors.remove(identity)
    return result


def _validate_asset(asset: Any) -> dict[str, Any]:
    if not isinstance(asset, dict):
        _fail("asset must be an object")
    result = copy.deepcopy(asset)
    for key in ("provider", "package_id", "revision"):
        result[key] = _string(asset.get(key), key)
    result["path"] = _path(asset.get("path"), "path")
    result["sha256"] = asset.get("sha256")
    if not is_valid_sha256(result["sha256"]):
        _fail("sha256 must be 64 lowercase hexadecimal characters")
    result["source"] = _source(asset.get("source"))
    if not isinstance(asset.get("dependencies"), list):
        _fail("dependencies must be a list")
    result["dependencies"] = [
        _dependency(entry, f"dependencies[{index}]", set())
        for index, entry in enumerate(asset["dependencies"])
    ]
    if not isinstance(asset.get("occurrences"), list):
        _fail("occurrences must be a list")
    result["occurrences"] = [
        _occurrence(entry, f"occurrences[{index}]")
        for index, entry in enumerate(asset["occurrences"])
    ]
    if not isinstance(asset.get("properties"), dict):
        _fail("properties must be an object")
    try:
        json.dumps(result["properties"], allow_nan=False)
    except (TypeError, ValueError) as exc:
        _fail(f"properties must contain finite JSON values: {exc}")
    result["rights"] = _rights(asset.get("rights"), "rights")
    for key in ("registry_rights", "model_rights"):
        if key in asset:
            result[key] = _rights(asset[key], key)
    eligible = asset.get("eligible")
    if not isinstance(eligible, dict):
        _fail("eligible must be an object")
    result["eligible"] = {
        "preview": False,
        "collision": False,
        "dynamics": False,
        "manufacture": False,
    }
    for key in ("preview", "collision", "dynamics", "manufacture", "display"):
        if key in eligible:
            if not isinstance(eligible[key], bool):
                _fail(f"eligible.{key} must be boolean")
            result["eligible"][key] = eligible[key]
    if not isinstance(asset.get("diagnostics"), list) or not all(
        isinstance(entry, str) for entry in asset["diagnostics"]
    ):
        _fail("diagnostics must be a list of strings")
    result["diagnostics"] = list(asset["diagnostics"])
    for key in ("variant", "owner", "evidence", "attribution", "spdx"):
        if key in asset:
            result[key] = _string(asset[key], key)
    if "custom_terms" in asset:
        try:
            json.dumps(result["custom_terms"], allow_nan=False)
        except (TypeError, ValueError) as exc:
            _fail(f"custom_terms must contain finite JSON values: {exc}")

    paths: dict[str, str] = {result["path"]: "asset"}
    occurrence_paths: set[str] = set()
    occurrence_ids: set[str] = set()
    for occurrence in result["occurrences"]:
        if occurrence["path"] in occurrence_paths:
            _fail(f"duplicate occurrence path {occurrence['path']!r}")
        occurrence_paths.add(occurrence["path"])
        if "id" in occurrence:
            if occurrence["id"] in occurrence_ids:
                _fail(f"duplicate occurrence ID {occurrence['id']!r}")
            occurrence_ids.add(occurrence["id"])

    def check_paths(items: list[dict[str, Any]]) -> None:
        for item in items:
            if item["path"] in paths:
                _fail(f"conflicting asset/dependency ID at path {item['path']!r}")
            paths[item["path"]] = "dependency"
            check_paths(item["dependencies"])

    check_paths(result["dependencies"])
    return result


def _permission_tree(node: dict[str, Any]) -> dict[str, Any]:
    """Adapt the contract's per-use rights to permissions.py's two layers.

    If a provider explicitly supplies registry/model layers, those layers win.
    Otherwise the contract's single authoritative rights record is used for
    both layers; missing individual actions still normalize to ``unknown`` in
    the existing permission implementation.
    """
    result = copy.deepcopy(node)
    if "rights" in node:
        result.setdefault("registry_rights", copy.deepcopy(node.get("registry", node["rights"])))
        result.setdefault("model_rights", copy.deepcopy(node["rights"]))
    result["dependencies"] = [
        _permission_tree(child) for child in node.get("dependencies", [])
    ]
    return result


def _local_permission(root: dict[str, Any], node: dict[str, Any], action: str) -> str:
    # Evaluate a dependency as a dependency of this authenticated root.
    # The policy requires kind/owner/revision/evidence on each dependency,
    # while package identity and attribution belong to the root. Ancestor
    # restrictions are folded by visit, independently of siblings.
    shallow = {**root, "dependencies": []}
    if node is not root:
        shallow["dependencies"] = [{**node, "dependencies": []}]
    return compute_effective_permissions(shallow)["effective"][action]


def _identity_valid(asset: dict[str, Any]) -> bool:
    if not is_valid_sha256(asset.get("sha256")):
        return False
    return all(
        is_valid_sha256(child.get("sha256")) and _identity_valid(child)
        for child in asset.get("dependencies", [])
    )


def _walk(node: dict[str, Any]):
    yield node
    for child in node.get("dependencies", []):
        yield from _walk(child)


def _reason(permission: str, action: str) -> str:
    return f"{action} permission is {permission}"


def _placeholder(
    asset: dict[str, Any], item: dict[str, Any], occurrence: dict[str, Any] | None, reason: str
) -> dict[str, Any]:
    package_id = asset["package_id"]
    if occurrence is None:
        occurrence_id = None
        prototype = None
        parent = None
        pose = None
        variant = asset.get("variant")
    else:
        occurrence_id = occurrence.get("id") or f"{package_id}:{occurrence['path']}"
        prototype = occurrence["prototype"]
        parent = occurrence["parent"]
        pose = {
            "translation_m": copy.deepcopy(occurrence["translation_m"]),
            "rotation_xyzw": copy.deepcopy(occurrence["rotation_xyzw"]),
            "scale": copy.deepcopy(occurrence["scale"]),
        }
        variant = occurrence.get("variant", asset.get("variant"))
    result = {
        "name": item["path"],
        "package_id": package_id,
        "item_path": item["path"],
        "occurrence_id": occurrence_id,
        "prototype": prototype,
        "parent": parent,
        "pose": pose,
        "reason": reason,
    }
    if variant is not None:
        result["variant"] = variant
    return result


def preview_project_transfer(
    asset: dict[str, Any],
    payloads: Mapping[str, bytes],
    *,
    action: str = "redistribute",
) -> dict[str, Any]:
    """Return a deterministic bundled-versus-referenced send preview.

    ``payloads`` is an approved resolver snapshot keyed by normalized relative
    path.  It is read-only.  Restricted nodes are not even looked up in the
    mapping, so a caller cannot accidentally launder their bytes into an
    archive.  Resolver/mapping failures become visible references, not silent
    omissions or exceptions that destroy prior state.
    """
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}; expected one of {ACTIONS}")
    if not isinstance(payloads, Mapping):
        raise TypeError("payloads must be a mapping of normalized paths to bytes")
    record = _validate_asset(asset)
    permission_record = _permission_tree(record)
    whole_decision = evaluate_bundle(permission_record, action)
    identity_valid = _identity_valid(record)
    items: list[dict[str, Any]] = []
    placeholders: list[dict[str, Any]] = []
    diagnostics = list(record["diagnostics"])
    if not identity_valid:
        diagnostics.append("invalid source or dependency SHA-256; fail closed")

    def visit(node: dict[str, Any], inherited: str) -> None:
        own = _local_permission(permission_record, node, action)
        permission = most_restrictive(inherited, own) if identity_valid else "unknown"
        item: dict[str, Any] = {
            "package_id": record["package_id"],
            "path": node["path"],
            "kind": node.get("kind", "model"),
            "sha256": node["sha256"],
            "permission": permission,
            "bundled": False,
            "referenced": True,
            "reason": None,
        }
        if permission != "allowed":
            item["reason"] = _reason(permission, action)
        else:
            # Do not retrieve restricted/unknown payloads at all.  A resolver
            # failure is a visible reference, never a partial state mutation.
            try:
                payload = payloads.get(node["path"])
                if payload is None:
                    item["reason"] = "bytes unavailable; reference retained"
                elif not isinstance(payload, (bytes, bytearray)):
                    item["reason"] = "resolver returned non-bytes; reference retained"
                else:
                    raw = bytes(payload)
                    item["actual_sha256"] = sha256_hex(raw)
                    if not verify_content_hash(node["sha256"], raw):
                        item["reason"] = "SHA-256 mismatch; substituted bytes rejected"
                    else:
                        item["bundled"] = True
                        item["referenced"] = False
            except Exception as exc:  # resolver snapshot failure, not a write
                item["reason"] = f"resolver unavailable: {exc}"
                diagnostics.append(f"{record['package_id']}/{node['path']}: {item['reason']}")
        if not item["bundled"]:
            reason = item["reason"] or "unresolved bytes"
            occurrences = record["occurrences"] or [None]
            placeholders.extend(_placeholder(record, item, occurrence, reason) for occurrence in occurrences)
            diagnostics.append(f"{record['package_id']}/{node['path']}: {reason}")
        items.append(item)
        # An unresolved parent cannot be bypassed to approve its descendants.
        child_permission = permission if item["bundled"] or permission != "allowed" else "unknown"
        for child in node.get("dependencies", []):
            visit(child, child_permission)

    visit(permission_record, "allowed")
    items.sort(key=lambda item: (item["path"], item["kind"]))
    placeholders.sort(
        key=lambda item: (item["item_path"], item["occurrence_id"] or "")
    )
    notice = build_notice_bundle(permission_record)
    return {
        "provider": record["provider"],
        "package_id": record["package_id"],
        "revision": record["revision"],
        "path": record["path"],
        "sha256": record["sha256"],
        "variant": record.get("variant"),
        "action": action,
        "bundleable": whole_decision["bundleable"] and all(item["bundled"] for item in items),
        "effective": compute_effective_permissions(permission_record)["effective"],
        "action_effective": whole_decision["effective"],
        "decision": whole_decision,
        "notice_bundle": notice,
        "source": copy.deepcopy(record["source"]),
        "occurrences": copy.deepcopy(record["occurrences"]),
        "eligible": copy.deepcopy(record["eligible"]),
        "rights": copy.deepcopy(record["rights"]),
        "dependency_tree_sha256": dependency_tree_digest(permission_record),
        "items": items,
        "placeholders": placeholders,
        "diagnostics": sorted(set(diagnostics)),
    }


def asset_input_bindings(asset: dict[str, Any]) -> list[dict[str, str]]:
    """Return root plus nested dependency path/digest bindings, sorted."""
    record = _validate_asset(asset)
    result = [{"path": record["path"], "sha256": record["sha256"]}]
    for node in _walk(record):
        if node is record:
            continue
        result.append({"path": node["path"], "sha256": node["sha256"]})
    return sorted(result, key=_binding_sort_key)


def combined_asset_input_digest(asset: dict[str, Any]) -> str:
    """Canonical combined SHA-256 shared with ``assetRefs.ts``.

    The canonical list is sorted by path then digest and serialized as compact
    JSON objects with keys ``path`` then ``sha256`` (UTF-8, no whitespace).
    """
    bindings = asset_input_bindings(asset)
    canonical = json.dumps(bindings, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate_bindings(value: Any, field: str) -> list[dict[str, str]]:
    if not isinstance(value, list) or not value:
        _fail(f"{field} must be a non-empty list")
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            _fail(f"{field}[{index}] must be an object")
        path = _path(entry.get("path"), f"{field}[{index}].path")
        digest = entry.get("sha256")
        if not is_valid_sha256(digest):
            _fail(f"{field}[{index}].sha256 is invalid")
        if path in seen:
            _fail(f"duplicate input path {path!r}")
        seen.add(path)
        result.append({"path": path, "sha256": digest})
    return sorted(result, key=_binding_sort_key)


def _solve_identity(record: dict[str, Any]) -> dict[str, Any]:
    """Revision, frame and dependency edges are distinct from byte identity."""
    return {
        "provider": record["provider"],
        "revision": record["revision"],
        "path": record["path"],
        "variant": record.get("variant"),
        "source": record["source"],
        "dependencies": sorted([
            [parent["path"], child["path"], child.get("revision")]
            for parent in _walk(record) for child in parent["dependencies"]
        ]),
    }


def create_solve_binding(asset: dict[str, Any], solve_id: str) -> dict[str, Any]:
    """Create a persistent result binding for one stable solve ID."""
    _string(solve_id, "solve_id")
    record = _validate_asset(asset)
    inputs = asset_input_bindings(record)
    canonical = json.dumps(inputs, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {
        "solve_id": solve_id,
        "package_id": record["package_id"],
        "inputs": inputs,
        "identity": _solve_identity(record),
        "input_digest": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }


def assess_solve_bindings(
    asset: dict[str, Any],
    solves: Sequence[dict[str, Any]],
    payloads: Mapping[str, bytes],
) -> list[dict[str, Any]]:
    """Revalidate solves against observed bytes without mutating the asset.

    A same-name file with different bytes invalidates every solve whose input
    list contains that path.  Restoring the approved bytes makes the binding
    valid again.  Missing dependencies remain explicit invalid reasons.
    """
    if not isinstance(payloads, Mapping):
        raise TypeError("payloads must be a mapping of normalized paths to bytes")
    if not isinstance(solves, Sequence) or isinstance(solves, (str, bytes, bytearray)):
        raise TypeError("solves must be a sequence of binding objects")
    record = _validate_asset(asset)
    current = asset_input_bindings(record)
    current_digest = combined_asset_input_digest(record)
    identity = _solve_identity(record)
    assessments: list[dict[str, Any]] = []
    for index, solve in enumerate(solves):
        if not isinstance(solve, dict):
            _fail(f"solves[{index}] must be an object")
        solve_id = _string(solve.get("solve_id"), f"solves[{index}].solve_id")
        input_digest = solve.get("input_digest")
        reasons: list[str] = []
        state = "current"
        missing = [key for key in ("inputs", "input_digest", "package_id", "identity")
                   if solve.get(key) is None]
        if missing:
            state = "recompute"
            reasons.append("unverified historical evidence: missing " + ", ".join(missing))
        else:
            try:
                inputs = _validate_bindings(solve["inputs"], f"solves[{index}].inputs")
                canonical = json.dumps(inputs, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                if not is_valid_sha256(input_digest) or input_digest != hashlib.sha256(canonical.encode()).hexdigest():
                    _fail(f"solves[{index}].input_digest does not match inputs")
            except ValueError as exc:
                state = "invalid_evidence"
                reasons.append(str(exc))
            else:
                if (inputs != current or input_digest != current_digest
                        or solve["package_id"] != record["package_id"] or solve["identity"] != identity):
                    state = "stale"
                    reasons.append("approved asset/dependency binding changed")
                for binding in inputs:
                    path = binding["path"]
                    payload = payloads.get(path)
                    if payload is None:
                        if state != "invalid_evidence":
                            state = "missing_inputs"
                        reasons.append(f"{path}: bytes unavailable")
                    elif not isinstance(payload, (bytes, bytearray)):
                        state = "invalid_evidence"
                        reasons.append(f"{path}: resolver returned non-bytes")
                    elif not verify_content_hash(binding["sha256"], bytes(payload)):
                        if state == "current":
                            state = "stale"
                        reasons.append(f"{path}: SHA-256 mismatch")
        assessments.append(
            {
                "solve_id": solve_id,
                "package_id": record["package_id"],
                "state": state,
                "valid": state == "current",
                "reasons": sorted(set(reasons)),
                "input_digest": input_digest,
                "current_input_digest": current_digest,
            }
        )
    return assessments


def _zip_bytes(files: Mapping[str, bytes], manifest: Mapping[str, Any]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, mode="w") as archive:
        for name in sorted([*_manifest_files(files), _MANIFEST_NAME]):
            data = (
                json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
                if name == _MANIFEST_NAME
                else files[name]
            )
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, data)
    return output.getvalue()


def _manifest_files(files: Mapping[str, bytes]) -> list[str]:
    if _MANIFEST_NAME in files:
        raise ValueError(f"reserved archive path {_MANIFEST_NAME!r}")
    return list(files)


def build_project_archive(
    asset: dict[str, Any],
    payloads: Mapping[str, bytes],
    *,
    action: str = "redistribute",
) -> tuple[bytes, dict[str, Any]]:
    """Build a deterministic ZIP and its preview.

    Only items marked ``bundled`` by the hash-checked preview are read a second
    time and written.  The manifest contains references/placeholders, never
    payload bytes.  Thus extra bytes in the resolver mapping cannot leak into
    the archive, including bytes for a restricted nested texture.
    """
    preview = preview_project_transfer(asset, payloads, action=action)
    files: dict[str, bytes] = {}
    for item in preview["items"]:
        if not item["bundled"]:
            continue
        raw = bytes(payloads[item["path"]])
        # Re-check at the write boundary; never trust a path or a same-name
        # replacement merely because it appeared in the resolver snapshot.
        if not verify_content_hash(item["sha256"], raw):
            raise ValueError(f"payload changed while archiving {item['path']!r}")
        files[item["path"]] = raw
    manifest = {
        "format": "szm-forge-project-bundle",
        "version": 1,
        "package_id": preview["package_id"],
        "revision": preview["revision"],
        "action": preview["action"],
        "files": sorted(files),
        "preview": preview,
    }
    return _zip_bytes(files, manifest), preview
