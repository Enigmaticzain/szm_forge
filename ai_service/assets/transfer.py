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
import re
from collections.abc import Mapping
from typing import Any, Callable

from ai_service.assets.bundle import (
    _path,
    _rights,
    _string,
    _validate_asset,
    _validate_bindings,
    create_solve_binding,
    preview_project_transfer,
)
from ai_service.assets.permissions import ACTIONS, is_valid_sha256

__all__ = ["receipt_asset_record", "preview_staged_project", "preview_assets"]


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
    if not isinstance(receipt.get("receipt_id"), str) or not re.fullmatch(
        r"[a-f0-9]{32}", receipt["receipt_id"]
    ):
        raise ValueError("invalid receipt identity")
    if "contractVersion" in receipt and (
        type(receipt["contractVersion"]) is not int or receipt["contractVersion"] != 1
    ):
        raise ValueError("unsupported receipt contractVersion")
    files = _receipt_files(receipt)
    staged = receipt.get("staged")
    if (not isinstance(staged, list) or not all(is_valid_sha256(x) for x in staged)
            or set(staged) != {entry["sha256"] for entry in files}):
        raise ValueError("staged receipt hashes do not match required bytes")
    roots = [entry for entry in files if entry["role"] == "root"]
    if len(roots) != 1:
        raise ValueError("receipt must contain exactly one root required byte")
    root = roots[0]
    if receipt.get("sha256") != root["sha256"]:
        raise ValueError("receipt root hash does not match its required bytes")

    by_path = {entry["path"]: entry for entry in files}
    by_hash: dict[str, list[dict[str, Any]]] = {}
    for entry in files:
        by_hash.setdefault(entry["sha256"], []).append(entry)
    used_paths = {root["path"]}
    path_hashes = {root["path"]: root["sha256"]}

    def siblings(nodes: Any, field: str) -> list[dict[str, Any]]:
        # SDF emits one reference per visual. Only identical siblings may
        # collapse. Never lift a child out of its permission ancestry.
        if not isinstance(nodes, list):
            raise ValueError(f"{field} must be a list")
        unique = {}
        for index, node in enumerate(nodes):
            key = json.dumps(node, sort_keys=True, ensure_ascii=False)
            if key not in unique:
                unique[key] = convert_dependency(node, f"{field}[{index}]")
        return list(unique.values())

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
            if candidate is not None:
                if candidate["sha256"] != digest:
                    raise ValueError(f"{field} dependency hash conflict")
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
        for layer in ("registry_rights", "registry", "model_rights"):
            if layer in node_value:
                result[layer] = _rights(node_value[layer], f"{field}.{layer}")
        for key in ("kind", "owner", "revision", "evidence", "status", "spdx", "license", "license_expression"):
            if key in node_value:
                if not isinstance(node_value[key], str):
                    raise ValueError(f"{field}.{key} must be a string")
                result[key] = node_value[key]
        result["dependencies"] = siblings(node_value.get("dependencies", []), f"{field}.dependencies")
        return result

    dependencies = siblings(receipt.get("dependencies", []), "receipt.dependencies")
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

    # Preserve the original structured diagnostics on the immutable receipt.
    diagnostics = receipt.get("diagnostics", [])
    if not isinstance(diagnostics, list) or any(not isinstance(d, (str, dict)) for d in diagnostics):
        raise ValueError("invalid receipt diagnostics")
    restrictions = receipt.get("restrictions")
    record: dict[str, Any] = {
        "provider": receipt.get("provider"),
        "package_id": receipt.get("package_id"),
        "revision": receipt.get("revision"),
        "path": root["path"],
        "sha256": root["sha256"],
        "dependencies": dependencies,
        "source": receipt.get("source"),
        "occurrences": receipt.get("occurrences", []),
        "properties": receipt.get("properties") or {},
        "rights": receipt.get("rights") or _unknown_rights(),
        "eligible": receipt.get("eligible") or {},
        "diagnostics": [d if isinstance(d, str) else json.dumps(d, sort_keys=True, ensure_ascii=False)
                        for d in diagnostics],
    }
    if not isinstance(restrictions, dict):
        raise ValueError("invalid receipt restrictions")
    registry = restrictions.get("registry_rights")
    record["registry_rights"] = _unknown_rights() if registry is None else _rights(
        registry, "receipt.restrictions.registry_rights"
    )
    for key in ("owner", "evidence", "spdx", "license", "license_expression", "custom_terms"):
        if key in receipt:
            record[key] = receipt[key]
    attribution = receipt.get("attribution")
    if isinstance(attribution, dict):
        attribution = attribution.get("credit") or attribution.get("author")
    if attribution is not None and attribution != "unknown":
        record["attribution"] = attribution
    return _validate_asset(record)


def _unknown_dependency_tree(value: Any, field: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    result: list[dict[str, Any]] = []
    for index, node in enumerate(value):
        if not isinstance(node, dict):
            raise ValueError(f"{field}[{index}] must be an object")
        copied = {key: node[key] for key in ("kind", "path", "sha256") if key in node}
        copied["rights"] = _unknown_rights()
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
        "package_id": ref.get("packageId"),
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
    return _validate_asset(record)


def _check_ref_identity(ref: Mapping[str, Any], record: Mapping[str, Any]) -> None:
    package_id = ref.get("packageId")
    if package_id != record["package_id"] or ref.get("sha256") != record["sha256"]:
        raise ValueError("asset/receipt package or content-hash identity conflict")
    for key in ("provider", "revision", "path", "source"):
        value = ref.get(key)
        if value == record[key]:
            continue
        raise ValueError(f"asset/receipt {key} identity conflict")
    _check_dependencies(ref.get("dependencies", []), record["dependencies"])


def _check_dependencies(saved: Any, authoritative: list[dict[str, Any]]) -> None:
    """Match the whole tree by identity, ignoring client permissions and sibling order."""
    if not isinstance(saved, list):
        raise ValueError("asset dependencies must be a list")
    remaining = {node["path"]: node for node in authoritative}
    for node in saved:
        if not isinstance(node, dict):
            raise ValueError("asset dependency must be an object")
        path = _path(node.get("path"), "dependency.path")
        expected = remaining.pop(path, None)
        if (expected is None or node.get("sha256") != expected["sha256"]
                or node.get("revision") != expected.get("revision")):
            raise ValueError("asset/receipt dependency identity conflict")
        _check_dependencies(node.get("dependencies", []), expected["dependencies"])
    if remaining:
        raise ValueError("missing asset/receipt dependency")


def _check_solves(solves: list[Any], records: dict[str, dict[str, Any]]) -> None:
    """Reject malformed and stale bindings before resolving any payload."""
    seen: set[str] = set()
    bindings: dict[str, dict[str, Any]] = {}
    for index, solve in enumerate(solves):
        if not isinstance(solve, dict):
            raise ValueError(f"solves[{index}] must be an object")
        solve_id = _string(solve.get("solveId"), f"solves[{index}].solveId")
        if solve_id in seen:
            raise ValueError(f"duplicate solve ID {solve_id!r}")
        seen.add(solve_id)
        asset_id = _string(solve.get("assetId"), f"solves[{index}].assetId")
        if asset_id not in records:
            raise ValueError(f"solve {solve_id!r} references an unknown asset")
        if "sourceDigest" in solve and not is_valid_sha256(solve["sourceDigest"]):
            raise ValueError("invalid source digest")
        if "occurrenceId" in solve or "studyDigest" in solve:
            ids = {row["id"] for row in records[asset_id]["occurrences"]}
            occurrence = _string(solve.get("occurrenceId"), "solve occurrence")
            if (occurrence not in ids or not is_valid_sha256(solve.get("studyDigest"))
                    or not is_valid_sha256(solve.get("sourceDigest"))):
                raise ValueError("invalid occurrence study binding")
        inputs = _validate_bindings(solve.get("inputs"), f"solves[{index}].inputs")
        if asset_id not in bindings:
            bindings[asset_id] = create_solve_binding(records[asset_id], solve_id)
        expected = bindings[asset_id]
        if inputs != expected["inputs"] or solve.get("inputDigest") != expected["input_digest"]:
            raise ValueError(f"solve {solve_id!r} inputs or inputDigest do not match the asset")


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


def preview_assets(refs: dict[str, Any]) -> list[Any]:
    """Bound the request before opening any receipt or resolving payloads."""
    if type(refs.get("contractVersion")) is not int or refs["contractVersion"] != 1:
        raise ValueError("assetRefs.contractVersion must be 1")
    raw_assets = refs.get("assets")
    if not isinstance(raw_assets, list):
        raise ValueError("assetRefs.assets must be a list")
    if not isinstance(refs.get("solves"), list):
        raise ValueError("assetRefs.solves must be a list")
    if len(raw_assets) > 100:
        raise ValueError("a transfer preview is limited to 100 assets")
    return raw_assets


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
    raw_assets = preview_assets(refs)
    receipt_map = {
        str(receipt_id): _json_object(receipt, f"receipts[{receipt_id}]")
        for receipt_id, receipt in receipts.items()
    }
    assets: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    placeholders: list[dict[str, Any]] = []
    diagnostics: list[str] = []

    # Validate the entire project before the first blob lookup. A shared
    # definition has one ref and any number of distinct placements.
    pending = []
    records: dict[str, dict[str, Any]] = {}
    identities: set[tuple[str, str]] = set()
    occurrence_ids: set[str] = set()
    for index, ref_value in enumerate(raw_assets):
        if not isinstance(ref_value, dict):
            raise ValueError(f"assetRefs.assets[{index}] must be an object")
        ref = _json_object(ref_value, f"assetRefs.assets[{index}]")
        asset_id = ref.get("id")
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValueError(f"assetRefs.assets[{index}].id must be a non-empty string")
        if asset_id in records:
            raise ValueError(f"duplicate asset ID {asset_id!r}")
        if "receipt_id" in ref or "package_id" in ref:
            raise ValueError("project references require receiptId and packageId")
        receipt_id = ref.get("receiptId")
        if "receiptId" in ref and (not isinstance(receipt_id, str) or not re.fullmatch(r"[a-f0-9]{32}", receipt_id)):
            raise ValueError(f"asset {asset_id!r} receiptId must be 32 lowercase hexadecimal characters")
        receipt = receipt_map.get(receipt_id) if receipt_id is not None else None
        if receipt is not None and (
            receipt.get("receipt_id") != receipt_id or receipt.get("status") not in (
                "complete", "incomplete", "blocked", "unavailable", "review_required", "not_stageable"
            )
        ):
            raise ValueError("invalid persisted receipt")
        if not isinstance(ref.get("occurrences"), list):
            raise ValueError("asset occurrences must be a list")
        if receipt is not None and receipt.get("status") == "complete":
            record = receipt_asset_record(receipt)
            _check_ref_identity(ref, record)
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
        identity = (record["package_id"], record["path"])
        if identity in identities:
            raise ValueError(f"conflicting package/path identity at asset {asset_id!r}")
        identities.add(identity)
        for occurrence in record["occurrences"]:
            if "id" not in occurrence or occurrence["id"] in occurrence_ids:
                raise ValueError("missing or duplicate project occurrence ID")
            occurrence_ids.add(occurrence["id"])
        records[asset_id] = record
        pending.append((asset_id, receipt_id, record, payloads, status))

    _check_solves(refs["solves"], records)
    for asset_id, receipt_id, record, payloads, status in pending:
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
