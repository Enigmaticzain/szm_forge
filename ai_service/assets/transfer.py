"""Receipt-authoritative, metadata-only project transfer previews.

The browser may supply project occurrences and a receipt identifier, but never
supplies authority for bytes or permissions.  This module rebuilds the normalized
asset tree from the persisted import receipt, reads only SHA-256 addressed blobs
from the registry, and delegates the actual permission/hash decision to
:func:`ai_service.assets.bundle.preview_project_transfer`.

No payload bytes are returned by :func:`preview_staged_project`.  A lazy mapping
is important: the bundle asks for a payload only after its permission fold says
that action is allowed, so denied and unknown nodes are not even read.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from typing import Any, Callable

from ai_service.assets.bundle import (
    _path,
    _rights,
    _validate_asset,
    preview_project_transfer,
)
from ai_service.assets.permissions import ACTIONS, is_valid_sha256

__all__ = ["receipt_asset_record", "preview_staged_project"]


def _json_object(value: Any, field: str) -> dict[str, Any]:
    try:
        result = json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must contain finite JSON values: {exc}") from exc
    if not isinstance(result, dict):
        raise ValueError(f"{field} must be an object")
    return result


def _unknown_rights() -> dict[str, str]:
    return {action: "unknown" for action in ACTIONS}


def _receipt_files(receipt: Mapping[str, Any]) -> list[dict[str, Any]]:
    raw = receipt.get("required_bytes")
    if isinstance(raw, dict):
        raw = raw.get("files")
    if not isinstance(raw, list) or not raw:
        raise ValueError("receipt.required_bytes must be a non-empty list")
    files: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise ValueError(f"receipt.required_bytes[{index}] must be an object")
        path = _path(entry.get("path"), f"receipt.required_bytes[{index}].path")
        digest = entry.get("sha256")
        if not is_valid_sha256(digest):
            raise ValueError(f"receipt.required_bytes[{index}].sha256 is invalid")
        if path in seen:
            raise ValueError(f"duplicate required byte path {path!r}")
        seen.add(path)
        files.append({
            "path": path,
            "sha256": digest,
            "role": str(entry.get("role") or "dependency"),
        })
    return files


def receipt_asset_record(receipt_value: Mapping[str, Any]) -> dict[str, Any]:
    """Build a normalized exchange record from a complete import receipt.

    Required-byte paths are relative to the receipt's approved root.  The
    original absolute source path is deliberately not copied into the project.
    Dependencies declared by the adapter retain their nested permission tree;
    any staged byte not represented there is added as an *unknown* reference,
    never as an implicitly allowed dependency.
    """
    receipt = _json_object(receipt_value, "receipt")
    if receipt.get("status") != "complete":
        raise ValueError("only a complete import receipt can authorize transfer bytes")
    files = _receipt_files(receipt)
    roots = [entry for entry in files if entry["role"] == "root"]
    if len(roots) != 1:
        raise ValueError("receipt must contain exactly one root required byte")
    root = roots[0]
    if receipt.get("sha256") not in (None, root["sha256"]):
        raise ValueError("receipt root hash does not match its required bytes")

    by_path = {entry["path"]: entry for entry in files}
    by_hash: dict[str, list[dict[str, Any]]] = {}
    for entry in files:
        by_hash.setdefault(entry["sha256"], []).append(entry)
    used_paths = {root["path"]}
    path_hashes = {root["path"]: root["sha256"]}

    def convert_dependency(node_value: Any, field: str) -> dict[str, Any]:
        if not isinstance(node_value, dict):
            raise ValueError(f"{field} must be an object")
        digest = node_value.get("sha256")
        if not is_valid_sha256(digest):
            raise ValueError(f"{field}.sha256 is invalid")
        declared_path: str | None = None
        if isinstance(node_value.get("path"), str):
            try:
                declared_path = _path(node_value["path"], f"{field}.path")
            except ValueError:
                # A malformed adapter path is not allowed to become a filesystem
                # path.  A matching content-addressed required byte can still
                # provide a safe portable name; otherwise the receipt is refused.
                declared_path = None
        match = None
        if declared_path is not None:
            candidate = by_path.get(declared_path)
            if candidate is not None and candidate["sha256"] == digest:
                match = candidate
        if match is None and len(by_hash.get(digest, [])) == 1:
            match = by_hash[digest][0]
        if match is not None:
            path = match["path"]
        elif declared_path is not None:
            # Keep an unresolved adapter reference visible, but it has no lazy
            # payload entry and therefore cannot be bundled.
            path = declared_path
        else:
            raise ValueError(f"{field} has no safe portable path")
        if path in used_paths or path_hashes.get(path, digest) != digest:
            raise ValueError(f"conflicting receipt dependency path {path!r}")
        used_paths.add(path)
        path_hashes[path] = digest
        raw_rights = node_value.get("rights")
        rights = _unknown_rights() if not isinstance(raw_rights, dict) else _rights(
            raw_rights, f"{field}.rights"
        )
        result: dict[str, Any] = {
            "path": path,
            "sha256": digest,
            "rights": rights,
        }
        for key in ("kind", "owner", "revision", "evidence", "status"):
            if key in node_value:
                if not isinstance(node_value[key], str):
                    raise ValueError(f"{field}.{key} must be a string")
                result[key] = node_value[key]
        nested = node_value.get("dependencies", [])
        if not isinstance(nested, list):
            raise ValueError(f"{field}.dependencies must be a list")
        result["dependencies"] = [
            convert_dependency(child, f"{field}.dependencies[{index}]")
            for index, child in enumerate(nested)
        ]
        return result

    raw_dependencies = receipt.get("dependencies", [])
    if not isinstance(raw_dependencies, list):
        raise ValueError("receipt.dependencies must be a list")
    dependencies = [
        convert_dependency(node, f"receipt.dependencies[{index}]")
        for index, node in enumerate(raw_dependencies)
    ]
    # Required bytes omitted by an adapter (for example a display mesh) remain
    # visible and fail closed instead of disappearing from the transfer plan.
    for entry in files:
        if entry["role"] == "root":
            continue
        previous = path_hashes.get(entry["path"])
        if previous is not None:
            if previous != entry["sha256"]:
                raise ValueError(f"conflicting receipt path {entry['path']!r}")
            continue
        dependencies.append({
            "path": entry["path"],
            "sha256": entry["sha256"],
            "kind": entry["role"],
            "rights": _unknown_rights(),
            "dependencies": [],
        })
        path_hashes[entry["path"]] = entry["sha256"]

    restrictions = receipt.get("restrictions")
    record: dict[str, Any] = {
        "provider": receipt.get("provider"),
        "package_id": receipt.get("package_id"),
        "revision": receipt.get("revision") or "local",
        "path": root["path"],
        "sha256": root["sha256"],
        "dependencies": dependencies,
        "source": receipt.get("source"),
        "occurrences": receipt.get("occurrences", []),
        "properties": receipt.get("properties") or {},
        "rights": receipt.get("rights") or _unknown_rights(),
        "eligible": receipt.get("eligible") or {},
        "diagnostics": receipt.get("diagnostics") or [],
    }
    if isinstance(restrictions, dict) and isinstance(restrictions.get("registry_rights"), dict):
        record["registry_rights"] = copy.deepcopy(restrictions["registry_rights"])
    attribution = receipt.get("attribution")
    if attribution is not None:
        record["attribution"] = (
            attribution if isinstance(attribution, str)
            else json.dumps(attribution, sort_keys=True, separators=(",", ":"))
        )
    return _validate_asset(record)


def _unknown_dependency_tree(value: Any, field: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    result: list[dict[str, Any]] = []
    for index, node in enumerate(value):
        if not isinstance(node, dict):
            raise ValueError(f"{field}[{index}] must be an object")
        copied = copy.deepcopy(node)
        copied["rights"] = _unknown_rights()
        copied.pop("registry_rights", None)
        copied.pop("model_rights", None)
        copied["dependencies"] = _unknown_dependency_tree(
            node.get("dependencies", []), f"{field}[{index}].dependencies"
        )
        result.append(copied)
    return result


def _ref_record(ref: Mapping[str, Any], reason: str) -> dict[str, Any]:
    """Make an unreceipted reference fail closed while retaining its identity."""
    diagnostics = ref.get("diagnostics", [])
    if not isinstance(diagnostics, list) or not all(isinstance(item, str) for item in diagnostics):
        raise ValueError("asset diagnostics must be a list of strings")
    record: dict[str, Any] = {
        "provider": ref.get("provider"),
        "package_id": ref.get("packageId", ref.get("package_id")),
        "revision": ref.get("revision"),
        "path": ref.get("path"),
        "sha256": ref.get("sha256"),
        "dependencies": _unknown_dependency_tree(ref.get("dependencies", []), "dependencies"),
        "source": ref.get("source"),
        "occurrences": ref.get("occurrences", []),
        "properties": {},
        "rights": _unknown_rights(),
        "eligible": ref.get("eligible") or {},
        "diagnostics": [*diagnostics, reason],
    }
    for key in ("variant", "owner", "evidence", "attribution", "spdx", "custom_terms"):
        if key in ref:
            record[key] = copy.deepcopy(ref[key])
    return _validate_asset(record)


def _check_ref_identity(ref: Mapping[str, Any], record: Mapping[str, Any], receipt: Mapping[str, Any]) -> None:
    package_id = ref.get("packageId", ref.get("package_id"))
    if package_id != record["package_id"] or ref.get("sha256") != record["sha256"]:
        raise ValueError("asset/receipt package or content-hash identity conflict")
    for key in ("provider", "revision", "path"):
        value = ref.get(key)
        if value is None or value == record[key]:
            continue
        if key == "path" and value == receipt.get("path"):
            continue
        raise ValueError(f"asset/receipt {key} identity conflict")


class _StagedPayloads(Mapping[str, bytes]):
    """Lazy, path-keyed view over receipt-approved content-addressed blobs."""

    def __init__(
        self,
        files: list[dict[str, Any]],
        staged: Any,
        read_blob: Callable[[str], bytes],
    ) -> None:
        staged_set = set(staged) if isinstance(staged, (list, tuple, set)) else set()
        self._files = {
            entry["path"]: entry for entry in files if entry["sha256"] in staged_set
        }
        self._read_blob = read_blob

    def get(self, key: str, default: Any = None) -> Any:
        entry = self._files.get(key)
        if entry is None:
            return default
        try:
            return self._read_blob(entry["sha256"])
        except (FileNotFoundError, OSError):
            return default

    def __getitem__(self, key: str) -> bytes:
        sentinel = object()
        value = self.get(key, sentinel)
        if value is sentinel:
            raise KeyError(key)
        return value

    def __iter__(self):
        return iter(self._files)

    def __len__(self) -> int:
        return len(self._files)


def preview_staged_project(
    asset_refs_value: Mapping[str, Any],
    *,
    receipts: Mapping[str, Mapping[str, Any]],
    read_blob: Callable[[str], bytes],
    action: str = "redistribute",
) -> dict[str, Any]:
    """Return a combined bundled-versus-referenced preview without payload bytes.

    ``asset_refs`` is the persistent project section.  ``receipts`` contains only
    receipts looked up by the registry for the supplied receipt IDs.  Unknown or
    incomplete receipts become visible references with unknown permissions;
    identity conflicts are rejected rather than silently changing authority.
    """
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}; expected one of {ACTIONS}")
    if not callable(read_blob):
        raise TypeError("read_blob must be callable")
    refs = _json_object(asset_refs_value, "assetRefs")
    if refs.get("contractVersion") != 1:
        raise ValueError("assetRefs.contractVersion must be 1")
    raw_assets = refs.get("assets")
    if not isinstance(raw_assets, list):
        raise ValueError("assetRefs.assets must be a list")
    if len(raw_assets) > 100:
        raise ValueError("a transfer preview is limited to 100 assets")
    receipt_map = {
        str(receipt_id): _json_object(receipt, f"receipts[{receipt_id}]")
        for receipt_id, receipt in receipts.items()
    }
    assets: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    placeholders: list[dict[str, Any]] = []
    diagnostics: list[str] = []

    for index, ref_value in enumerate(raw_assets):
        if not isinstance(ref_value, dict):
            raise ValueError(f"assetRefs.assets[{index}] must be an object")
        ref = _json_object(ref_value, f"assetRefs.assets[{index}]")
        asset_id = ref.get("id")
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValueError(f"assetRefs.assets[{index}].id must be a non-empty string")
        receipt_id = ref.get("receiptId", ref.get("receipt_id"))
        if receipt_id is not None and (not isinstance(receipt_id, str) or not receipt_id):
            raise ValueError(f"asset {asset_id!r} receiptId must be a non-empty string")
        receipt = receipt_map.get(receipt_id) if receipt_id is not None else None
        if receipt is not None and receipt.get("status") == "complete":
            record = receipt_asset_record(receipt)
            _check_ref_identity(ref, record, receipt)
            if "occurrences" in ref:
                record["occurrences"] = copy.deepcopy(ref["occurrences"])
                record = _validate_asset(record)
            payloads: Mapping[str, bytes] = _StagedPayloads(
                _receipt_files(receipt), receipt.get("staged"), read_blob
            )
            status = "complete"
        else:
            if receipt_id is None:
                reason = "no staged receipt; bytes and permissions remain unresolved"
                status = "unreceipted"
            elif receipt is None:
                reason = f"staged receipt {receipt_id} is unavailable; reference retained"
                status = "unavailable"
            else:
                reason = f"staged receipt {receipt_id} is {receipt.get('status')}; no bytes authorized"
                status = str(receipt.get("status"))
            record = _ref_record(ref, reason)
            payloads = {}
        preview = preview_project_transfer(record, payloads, action=action)
        for item in preview["items"]:
            item["asset_id"] = asset_id
            if receipt_id is not None:
                item["receipt_id"] = receipt_id
            items.append(item)
        for placeholder in preview["placeholders"]:
            placeholder["asset_id"] = asset_id
            if receipt_id is not None:
                placeholder["receipt_id"] = receipt_id
            placeholders.append(placeholder)
        diagnostics.extend(f"{asset_id}: {message}" for message in preview["diagnostics"])
        assets.append({
            "asset_id": asset_id,
            "package_id": record["package_id"],
            "receipt_id": receipt_id,
            "status": status,
            "bundleable": preview["bundleable"],
        })

    items.sort(key=lambda item: (item["asset_id"], item["path"], item["kind"]))
    placeholders.sort(key=lambda item: (
        item["asset_id"], item["item_path"], item["occurrence_id"] or ""
    ))
    return {
        "contractVersion": 1,
        "action": action,
        "bundleable": bool(assets) and all(asset["bundleable"] for asset in assets),
        "assets": assets,
        "items": items,
        "placeholders": placeholders,
        "diagnostics": sorted(set(diagnostics)),
    }
