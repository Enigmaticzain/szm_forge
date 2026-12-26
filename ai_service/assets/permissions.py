"""Offline asset and dependency permission enforcement.

Implements the asset contract from ``agent_plans/README.md``:

* Compute the most restrictive effective permission across dependencies.
* Keep references to unknown or restricted payloads (never drop them).
* Produce a deterministic notice bundle and decision reasons.
* Distinguish registry source rights from model rights.
* Record owner, immutable revision, content hash and evidence for each
  mesh, layer, texture and dataset.
* Evaluate permissions for local viewing, modification, export,
  redistribution and training separately.
* Preserve custom terms alongside SPDX where necessary.
* Hash mismatch invalidates cached approval, as does any change to the
  dependency closure or to the effective rights.
* Unreadable dependency entries are kept and make every action unknown.

The module is offline and deterministic: no network, no third-party
payloads, stable ordering for all outputs.

Reuse notes
-----------
* SPDX validation is an independent, minimal implementation inspired by
  ``tools-python`` ``validate_full_spdx_document``
  (``src/spdx_tools/spdx/validation/document_validator.py`` at
  ``cef432adee09dbff2eedf7e33e4aa8be7c11ccfd``, Apache-2.0).
  We do **not** import ``spdx_tools``; we validate only the license
  expression string and identifier format needed for asset rights.
  Rejected behavior: full SPDX document parsing (tag-value, RDF, JSON)
  and file-level SPDX parsing — out of scope for this offline check.

* Packaging reading is an independent implementation inspired by NVIDIA
  SimReady Central ``read_packaging``
  (``docs/examples/index_to_library.py`` at
  ``51f2dcfe905d62aa8a0e33fc4570df139e2e9de4``, NVIDIA license terms).
  We do **not** import NVIDIA code; we parse offline
  ``com.nvidia.simready.packaging.json`` bytes/dicts only.
  Rejected behavior: network fetch, Hugging Face Hub download, token
  handling — offline only.

Normal entry point
------------------
``evaluate_bundle(asset, action)`` and ``build_notice_bundle(asset)``
are the integration hooks. A service or CLI calls them with a normalized
asset record (see the asset contract) and receives a deterministic
decision. ``check_cached_approval`` guards any persisted approval cache;
the cached record must carry ``closure_sha256`` from
``approval_fingerprint`` taken when the approval was given.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple

__all__ = [
    "ACTIONS",
    "PERMISSION_VALUES",
    "validate_spdx_expression",
    "read_packaging_manifest",
    "most_restrictive",
    "compute_effective_permissions",
    "evaluate_bundle",
    "build_notice_bundle",
    "verify_content_hash",
    "check_cached_approval",
    "approval_fingerprint",
    "dependency_tree_digest",    "is_valid_sha256",
    "sha256_hex",
]

# ── Actions and permission values (asset contract) ──────────────────────────

ACTIONS: Tuple[str, ...] = ("view", "modify", "export", "redistribute", "train")
PERMISSION_VALUES: Tuple[str, ...] = ("allowed", "denied", "unknown")

# Restrictiveness ranking: higher = more restrictive.
# denied (2) > unknown (1) > allowed (0). Unknown cannot proceed.
_RESTRICTIVENESS: Dict[str, int] = {"allowed": 0, "unknown": 1, "denied": 2}

# Component kinds that must each carry owner/revision/hash/evidence.
COMPONENT_KINDS: Tuple[str, ...] = ("mesh", "layer", "texture", "dataset", "model")

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def is_valid_sha256(value: Any) -> bool:
    """Return True iff *value* is a 64-char lowercase hex SHA-256."""
    return isinstance(value, str) and bool(_SHA256_RE.match(value))


def _filled(value: Any) -> str:
    """Return *value* stripped if it is a string with real content, else "".

    Mandatory metadata is checked before any conversion: ``str(None)`` is
    the non-empty text ``"None"`` and must never count as an owner,
    revision, path or evidence. Text without a single letter or digit
    (whitespace, zero-width characters, "-") has no content either.
    """
    if not isinstance(value, str) or not any(ch.isalnum() for ch in value):
        return ""
    return value.strip()


def _missing(record: Dict[str, Any], field: str) -> str:
    """Describe why mandatory *field* of *record* is unusable, or return ""."""
    if field not in record or record[field] == "":
        return f"missing {field}"
    if _filled(record[field]):
        return ""
    value = record[field]
    detail = "blank text" if isinstance(value, str) else type(value).__name__
    return f"missing {field} (needs non-empty text, got {detail})"


def _license_problems(record: Dict[str, Any]) -> List[str]:
    """Problems in declared licence fields. An explicit null is not a licence."""
    problems = []
    for key in ("spdx", "license", "license_expression"):
        if key in record:
            ok, reason = validate_spdx_expression(record[key])
            if not ok:
                problems.append(reason)
    return problems


def sha256_hex(data: bytes) -> str:
    """Return lowercase hex SHA-256 of *data*."""
    return hashlib.sha256(data).hexdigest()


# ── SPDX validation (independent, inspired by tools-python) ─────────────────
#
# tools-python ``validate_full_spdx_document`` validates a full SPDX document
# (packages, files, relationships, license expressions). For asset rights we
# need only the license *expression* check: is the string a syntactically
# valid SPDX expression over known identifiers? This module implements that
# subset offline without importing spdx_tools (Apache-2.0, pinned blob
# 71fe591205cbc166f50852d6ce851336a0a26bda).

_SPDX_ID_RE = re.compile(r"^[A-Za-z0-9\-\.\+]+$")
_SPDX_OPERATORS = frozenset({"AND", "OR", "WITH", "(", ")"})

# Small allow-list of common SPDX identifiers seen in asset manifests.
# Unknown identifiers are still syntactically valid if they match the ID
# pattern; the validator reports them as "unrecognized" rather than invalid,
# so custom terms can be preserved alongside SPDX (see asset contract).
_KNOWN_SPDX_IDS = frozenset({
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "GPL-2.0-only",
    "GPL-3.0-only", "LGPL-2.1-only", "LGPL-3.0-only", "MPL-2.0",
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "ISC", "Unlicense",
    "0BSD", "Zlib", "EPL-2.0", "EUPL-1.2", "Artistic-2.0",
    "LicenseRef-Other", "NONE", "NOASSERTION",
})


def validate_spdx_expression(expr: Optional[str]) -> Tuple[bool, str]:
    """Validate an SPDX license expression string.

    Returns ``(ok, reason)``. ``ok`` is True when the expression is
    syntactically valid (identifiers + AND/OR/WITH/parens). Unrecognized
    but well-formed identifiers yield ``ok=True`` with a reason noting
    they are not in the known set — callers preserve custom terms
    alongside SPDX in that case (asset contract).

    This is a *subset* of tools-python ``validate_full_spdx_document``:
    it checks expression syntax only, not document structure, file
    checksums, or relationship completeness.
    """
    if expr is None:
        return False, "missing SPDX expression"
    if not isinstance(expr, str):
        return False, f"SPDX expression must be a string, got {type(expr).__name__}"
    text = expr.strip()
    if not text:
        return False, "empty SPDX expression"
    # Tokenize on whitespace and parens.
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    if not tokens:
        return False, "empty SPDX expression"
    # Basic parenthesis balance.
    depth = 0
    for tok in tokens:
        if tok == "(":
            depth += 1
        elif tok == ")":
            depth -= 1
            if depth < 0:
                return False, "unbalanced parentheses in SPDX expression"
    if depth != 0:
        return False, "unbalanced parentheses in SPDX expression"
    # Validate tokens: operators or identifiers.
    unrecognized: List[str] = []
    for tok in tokens:
        if tok in _SPDX_OPERATORS:
            continue
        # LicenseRef-... and DocumentRef-... forms.
        if tok.startswith("LicenseRef-") or tok.startswith("DocumentRef-"):
            if not _SPDX_ID_RE.match(tok):
                return False, f"invalid SPDX identifier: {tok!r}"
            continue
        if not _SPDX_ID_RE.match(tok):
            return False, f"invalid SPDX identifier: {tok!r}"
        if tok not in _KNOWN_SPDX_IDS and tok not in ("AND", "OR", "WITH"):
            # Well-formed but not in the known set: syntactically OK.
            unrecognized.append(tok)
    if unrecognized:
        uniq = sorted(set(unrecognized))
        return True, f"valid SPDX syntax; unrecognized identifiers: {', '.join(uniq)}"
    return True, "valid SPDX expression"


# ── Packaging manifest reader (independent, inspired by NVIDIA) ───────────
#
# NVIDIA SimReady Central ``read_packaging`` reads
# ``com.nvidia.simready.packaging.json`` manifests from the registry.
# This offline reader accepts the same JSON shape (bytes/str/dict) and
# extracts the fields needed for permission evaluation: package identity,
# revision, dependencies, and rights. No network, no Hub download.

def read_packaging_manifest(data: Any) -> Dict[str, Any]:
    """Parse an offline packaging manifest.

    Accepts bytes, str, or an already-decoded dict. Returns a normalized
    dict with keys: ``package_id``, ``revision``, ``dependencies``,
    ``rights``, ``owner``, ``evidence``, ``raw``. Raises ``ValueError``
    on malformed input (never silently accepts).

    Inspired by NVIDIA ``read_packaging`` (see module docstring);
    network fetch and token handling are intentionally rejected.
    """
    if isinstance(data, (bytes, bytearray)):
        try:
            text = bytes(data).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"packaging manifest is not UTF-8: {exc}") from exc
    elif isinstance(data, str):
        text = data
    elif isinstance(data, dict):
        text = json.dumps(data)
    else:
        raise ValueError(f"packaging manifest must be bytes/str/dict, got {type(data).__name__}")
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"packaging manifest is not valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError("packaging manifest must be a JSON object")
    # Normalize: accept both flat and nested shapes. An explicitly null
    # collection is malformed, not "no dependencies": fail closed rather
    # than silently bundling an asset whose dependency set is unreadable.
    def _text(*names: str) -> str:
        """First declared name wins. Null and blank stay empty, other types are malformed."""
        for name in names:
            if name in obj:
                if obj[name] is not None and not isinstance(obj[name], str):
                    raise ValueError(f"packaging manifest '{name}' must be text, "
                                     f"got {type(obj[name]).__name__}")
                return _filled(obj[name])
        return ""

    package_id = _text("package_id", "packageId", "name")
    revision = _text("revision", "version")
    dependencies: List[Any] = []
    for key in ("dependencies", "deps"):
        if key not in obj:
            continue
        value = obj.get(key)
        if value is None:
            raise ValueError(f"packaging manifest '{key}' must be a list, not null")
        if not isinstance(value, list):
            raise ValueError(f"packaging manifest '{key}' must be a list")
        dependencies += value
    if "rights" in obj and obj["rights"] is None:
        raise ValueError("packaging manifest 'rights' must be an object, not null")
    if "permissions" in obj and obj["permissions"] is None and "rights" not in obj:
        raise ValueError("packaging manifest 'permissions' must be an object, not null")
    rights = obj.get("rights") or obj.get("permissions") or {}
    if not isinstance(rights, dict):
        raise ValueError("packaging manifest 'rights' must be an object")
    owner = _text("owner", "provider")
    evidence = _text("evidence", "source")
    return {
        "package_id": package_id,
        "revision": revision,
        "dependencies": dependencies,
        "rights": rights,
        "owner": owner,
        "evidence": evidence,
        "raw": obj,
    }


# ── Core permission logic ───────────────────────────────────────────────────

def most_restrictive(*permissions: str) -> str:
    """Return the most restrictive permission among *permissions*.

    Order: ``denied`` > ``unknown`` > ``allowed``. Unknown values are
    treated as ``unknown`` (conservative: cannot proceed). Empty input
    yields ``unknown``.
    """
    if not permissions:
        return "unknown"
    best = "allowed"
    for p in permissions:
        val = p if p in _RESTRICTIVENESS else "unknown"
        if _RESTRICTIVENESS[val] > _RESTRICTIVENESS[best]:
            best = val
    return best


def _normalize_rights(raw: Any) -> Dict[str, str]:
    """Normalize a rights dict to all five actions.

    Missing actions default to ``unknown`` (cannot proceed). Invalid
    values default to ``unknown``. Extra keys are ignored.
    """
    out: Dict[str, str] = {}
    if not isinstance(raw, dict):
        return {a: "unknown" for a in ACTIONS}
    for action in ACTIONS:
        val = raw.get(action, "unknown")
        out[action] = val if val in PERMISSION_VALUES else "unknown"
    return out


def _rights_sources(asset: Dict[str, Any]) -> List[Tuple[str, Dict[str, str]]]:
    """Return (source_name, normalized_rights) pairs for an asset.

    Distinguishes registry source rights from model rights:
    * ``registry_rights`` (or ``registry``) — from the registry/packaging.
    * ``model_rights`` (or legacy ``rights``) — from the model itself.
    If neither is present, both default to unknown (conservative).
    """
    sources: List[Tuple[str, Dict[str, str]]] = []
    registry_raw = asset.get("registry_rights", asset.get("registry"))
    model_raw = asset.get("model_rights", asset.get("rights"))
    if registry_raw is not None:
        sources.append(("registry", _normalize_rights(registry_raw)))
    if model_raw is not None:
        sources.append(("model", _normalize_rights(model_raw)))
    if not sources:
        # No rights declared at all: both layers unknown.
        sources.append(("registry", {a: "unknown" for a in ACTIONS}))
        sources.append(("model", {a: "unknown" for a in ACTIONS}))
    elif len(sources) == 1:
        # Only one layer declared: the other is unknown (conservative).
        # This keeps registry vs model distinct in reasons.
        if sources[0][0] == "registry":
            sources.append(("model", {a: "unknown" for a in ACTIONS}))
        else:
            sources.append(("registry", {a: "unknown" for a in ACTIONS}))
    return sources


def compute_effective_permissions(asset: Dict[str, Any]) -> Dict[str, Any]:
    """Compute most restrictive effective permission per action.

    Effective permission for each action is the most restrictive across:
    registry source rights, model rights, and every dependency's rights
    (recursively, for nested dependencies).

    Returns a dict with:
    * ``effective``: ``{action: permission}``
    * ``reasons``: deterministic list of ``{action, permission, source, path}``
    * ``references``: every dependency reference kept (even unknown/restricted),
      each with path, sha256, owner, revision, evidence, kind, rights.
    * ``diagnostics``: deterministic list of validation problems.
    """
    if not isinstance(asset, dict):
        raise ValueError(f"asset must be a dict, got {type(asset).__name__}")

    diagnostics: List[str] = []
    reasons: List[Dict[str, Any]] = []
    references: List[Dict[str, Any]] = []

    # Validate identity fields (asset contract: reject conflicting IDs,
    # missing units, invalid hashes — recorded as diagnostics, and the
    # affected permission becomes unknown).
    package_id = asset.get("package_id", "")
    sha256 = asset.get("sha256", "")
    asset_path = _filled(asset.get("path"))
    # Mandatory root metadata (asset contract: provider, package ID,
    # revision, asset path, SHA-256, dependency paths/hashes, attribution
    # and per-use decisions). Incomplete or invalid mandatory evidence is
    # recorded here and forces every action to unknown below -- a
    # diagnostic alone must never leave an asset bundleable.
    _root_problems: List[str] = []
    # An owner that is present must be usable. ``provider`` only stands in for an absent owner.
    owner_field = "owner" if "owner" in asset or "provider" not in asset else "provider"
    for _field in ("package_id", "revision", "path", owner_field, "evidence", "attribution"):
        _problem = _missing(asset, _field)
        if _problem:
            _root_problems.append(_problem)
    if not is_valid_sha256(sha256):
        _root_problems.append(f"invalid sha256 for asset {package_id!r}: {sha256!r}")
    _root_problems.extend(f"invalid SPDX for asset {package_id!r}: {_reason}"
                          for _reason in _license_problems(asset))
    diagnostics.extend(_root_problems)
    # Fail closed (11B defect D5): an invalid content hash is not a mere
    # diagnostic. Collected here and applied after the walk below.
    invalid_hash_paths: List[str] = []
    if not is_valid_sha256(sha256):
        invalid_hash_paths.append(str(asset.get("path", "")))
    # Validate source units if present (contract: reject missing units).
    source = asset.get("source")
    if isinstance(source, dict):
        mpu = source.get("metres_per_unit")
        if mpu is not None:
            try:
                mpu_f = float(mpu)
                if not (mpu_f > 0):
                    diagnostics.append(f"invalid metres_per_unit: {mpu!r}")
            except (TypeError, ValueError):
                diagnostics.append(f"invalid metres_per_unit: {mpu!r}")

    # Collect rights from registry + model layers.
    sources = _rights_sources(asset)
    # Effective starts as most restrictive across layers.
    effective: Dict[str, str] = {}
    for action in ACTIONS:
        layer_vals = [rights[action] for _, rights in sources]
        effective[action] = most_restrictive(*layer_vals)
        # Record the binding layer(s) deterministically.
        for src_name, rights in sources:
            if rights[action] == effective[action] and effective[action] != "allowed":
                reasons.append({
                    "action": action,
                    "permission": effective[action],
                    "source": src_name,
                    "path": asset_path,
                })

    if _root_problems:
        for action in ACTIONS:
            effective[action] = most_restrictive(effective[action], "unknown")
            if effective[action] == "unknown":
                reasons.append({
                    "action": action, "permission": "unknown",
                    "source": "asset", "path": asset_path,
                })

    # An entry that cannot be read is an unknown payload: keep what was written
    # and refuse every action that is not already denied.
    def _unreadable(value: Any, prefix: str) -> None:
        path = value if isinstance(value, str) else ""
        diagnostics.append(
            f"unreadable dependency (prefix={prefix!r}): {repr(value)[:120]}"
        )
        references.append({
            "path": path,
            "sha256": "",
            "kind": "unreadable",
            "owner": "",
            "revision": "",
            "evidence": "",
            "rights": {a: "unknown" for a in ACTIONS},
            "prefix": prefix,
        })
        for action in ACTIONS:
            effective[action] = most_restrictive(effective[action], "unknown")
            if effective[action] == "unknown":
                reasons.append({
                    "action": action,
                    "permission": "unknown",
                    "source": "dependency",
                    "path": path,
                })

    # Walk dependencies recursively; each contributes its rights and is
    # kept as a reference even when unknown/restricted.
    def _walk(deps: Any, prefix: str) -> None:
        # Explicit null is unreadable, not "no dependencies". Absence is
        # handled by the caller (only call _walk when the key is present).
        if deps is None or not isinstance(deps, list):
            _unreadable(deps, prefix)
            return
        for dep in deps:
            if not isinstance(dep, dict):
                _unreadable(dep, prefix)
                continue
            path = _filled(dep.get("path"))
            dep_sha = dep.get("sha256", "")
            kind = _filled(dep.get("kind"))
            owner = _filled(dep.get("owner"))
            dep_rev = _filled(dep.get("revision"))
            evidence = _filled(dep.get("evidence"))
            dep_rights = _normalize_rights(dep.get("rights", dep.get("model_rights", {})))
            # Registry rights for the dependency, if present.
            # A declared null is unreadable rights, not an absent layer.
            if "registry_rights" in dep or "registry" in dep:
                dep_registry = dep.get("registry_rights", dep.get("registry"))
                dep_registry_n = _normalize_rights(dep_registry)
                # Effective for this dependency is most restrictive of its layers.
                dep_effective = {
                    a: most_restrictive(dep_rights[a], dep_registry_n[a]) for a in ACTIONS
                }
            else:
                dep_effective = dict(dep_rights)
            # Keep the reference (never drop unknown/restricted payloads).
            references.append({
                "path": path,
                "sha256": dep_sha,
                "kind": kind,
                "owner": owner,
                "revision": dep_rev,
                "evidence": evidence,
                "rights": dep_effective,
                "prefix": prefix,
            })
            # Validate dependency identity. Every problem is mandatory:
            # it blocks every action (unknown, unless already denied)
            # instead of merely adding a diagnostic.
            _dep_problems: List[str] = []
            for _field in ("path", "kind", "owner", "revision", "evidence"):
                _problem = _missing(dep, _field)
                if _problem:
                    _dep_problems.append(f"dependency {path!r} {_problem} (prefix={prefix!r})")
            if not is_valid_sha256(dep_sha):
                _dep_problems.append(f"invalid sha256 for dependency {path!r}: {dep_sha!r}")
                invalid_hash_paths.append(path)
            if kind and kind not in COMPONENT_KINDS:
                _dep_problems.append(f"dependency {path!r} unknown kind {kind!r}")
            if not any(k in dep for k in ("rights", "model_rights", "registry_rights", "registry")):
                _dep_problems.append(f"dependency {path!r} missing rights")
            _dep_problems.extend(f"invalid SPDX for dependency {path!r}: {_reason}"
                                 for _reason in _license_problems(dep))
            diagnostics.extend(_dep_problems)            # Fold dependency rights into the top-level effective.
            for action in ACTIONS:
                dep_val = dep_effective[action]
                if _RESTRICTIVENESS[dep_val] > _RESTRICTIVENESS[effective[action]]:
                    effective[action] = dep_val
                if dep_val == effective[action] and dep_val != "allowed":
                    reasons.append({
                        "action": action,
                        "permission": dep_val,
                        "source": "dependency",
                        "path": path,
                    })
            if _dep_problems:
                for action in ACTIONS:
                    effective[action] = most_restrictive(effective[action], "unknown")
                    if effective[action] == "unknown":
                        reasons.append({
                            "action": action, "permission": "unknown",
                            "source": "dependency", "path": path,
                        })
            # Recurse into nested dependencies only when the key is present:
            # absence means no nested dependencies, explicit null/non-list
            # is unreadable and blocks (handled inside _walk).
            if "dependencies" in dep:
                _walk(dep.get("dependencies"), prefix + "/" + path if prefix else path)

    if "dependencies" in asset:
        _walk(asset.get("dependencies"), "")

    # Fail closed on unverifiable identity (D5): any invalid root or
    # dependency sha256 forces every still-allowed action to "unknown".
    # Actions already unknown/denied keep their (stricter or equal) value.
    if invalid_hash_paths:
        first_bad = invalid_hash_paths[0]
        for action in ACTIONS:
            if effective[action] == "allowed":
                effective[action] = "unknown"
                reasons.append({
                    "action": action,
                    "permission": "unknown",
                    "source": "identity",
                    "path": first_bad,
                })

    # Deterministic ordering: sort reasons and references.
    reasons.sort(key=lambda r: (r["action"], r["source"], r["path"], r["permission"]))
    # An invalid hash is kept as written, so it may not be text.
    references.sort(key=lambda r: (r["path"], str(r["sha256"]), r["kind"]))
    diagnostics.sort()

    return {
        "effective": effective,
        "reasons": reasons,
        "references": references,
        "diagnostics": diagnostics,
    }


def evaluate_bundle(asset: Dict[str, Any], action: str = "export") -> Dict[str, Any]:
    """Decide whether *asset* can be bundled for *action*.

    Unknown or denied effective permission cannot proceed (asset contract).
    References to unknown/restricted payloads are kept in the result.

    Returns ``{bundleable, action, effective, reasons, references, notices}``.
    """
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}; expected one of {ACTIONS}")
    computed = compute_effective_permissions(asset)
    effective = computed["effective"][action]
    bundleable = effective == "allowed"
    # Notices are deterministic and human-readable.
    notices: List[str] = []
    if not bundleable:
        notices.append(
            f"cannot bundle for {action}: effective permission is {effective}"
        )
        for r in computed["reasons"]:
            if r["action"] == action:
                notices.append(
                    f"  reason: {r['source']} at {r['path']!r} is {r['permission']}"
                )
    else:
        notices.append(f"bundleable for {action}: effective permission is allowed")
    for d in computed["diagnostics"]:
        notices.append(f"diagnostic: {d}")
    return {
        "bundleable": bundleable,
        "action": action,
        "effective": effective,
        "reasons": [r for r in computed["reasons"] if r["action"] == action],
        "all_reasons": computed["reasons"],
        "references": computed["references"],
        "notices": notices,
        "diagnostics": computed["diagnostics"],
    }


def build_notice_bundle(asset: Dict[str, Any]) -> Dict[str, Any]:
    """Build a deterministic notice bundle for *asset*.

    The bundle contains per-action decisions, sorted notices, sorted
    reasons, kept references, and diagnostics. Same input always yields
    byte-identical JSON (sorted keys, sorted lists).
    """
    computed = compute_effective_permissions(asset)
    decisions: Dict[str, Any] = {}
    all_notices: List[str] = []
    for action in ACTIONS:
        eff = computed["effective"][action]
        decisions[action] = {
            "effective": eff,
            "bundleable": eff == "allowed",
        }
        if eff != "allowed":
            all_notices.append(f"{action}: effective is {eff} (cannot proceed)")
    for r in computed["reasons"]:
        all_notices.append(
            f"{r['action']}: {r['source']} at {r['path']!r} is {r['permission']}"
        )
    for d in computed["diagnostics"]:
        all_notices.append(f"diagnostic: {d}")
    # Preserve custom terms alongside SPDX (asset contract).
    spdx = asset.get("spdx")
    custom_terms = asset.get("custom_terms")
    spdx_check: Optional[Dict[str, Any]] = None
    if spdx is not None:
        ok, reason = validate_spdx_expression(spdx)
        spdx_check = {"expression": spdx, "valid": ok, "reason": reason}
        if not ok:
            all_notices.append(f"SPDX invalid: {reason}")
    bundle = {
        "package_id": asset.get("package_id", ""),
        "revision": asset.get("revision", ""),
        "path": asset.get("path", ""),
        "sha256": asset.get("sha256", ""),
        "owner": asset.get("owner", ""),
        "evidence": asset.get("evidence", ""),
        "attribution": asset.get("attribution", ""),
        "decisions": decisions,
        "notices": sorted(all_notices),
        "reasons": computed["reasons"],
        "references": computed["references"],
        "diagnostics": computed["diagnostics"],
        "spdx": spdx,
        "custom_terms": custom_terms,
        "spdx_check": spdx_check,
    }
    return bundle


def verify_content_hash(expected_sha256: str, actual_bytes: bytes) -> bool:
    """Return True iff *actual_bytes* hashes to *expected_sha256*."""
    if not is_valid_sha256(expected_sha256):
        return False
    if not isinstance(actual_bytes, (bytes, bytearray)):
        return False
    return sha256_hex(bytes(actual_bytes)) == expected_sha256


def _canonical_metadata(value: Any) -> Any:
    """Canonical form for fingerprinting: dict keys sorted; dependency
    lists sorted by their canonical rendering (so reordering dependencies
    does not invalidate a cache, but any field change does)."""
    if isinstance(value, dict):
        out: Dict[str, Any] = {}
        for key in sorted(value):
            item = value[key]
            if key == "dependencies" and isinstance(item, list):
                rendered = [_canonical_metadata(v) for v in item]
                rendered.sort(key=lambda v: json.dumps(v, sort_keys=True, default=repr))
                out[key] = rendered
            else:
                out[key] = _canonical_metadata(item)
        return out
    if isinstance(value, (list, tuple)):
        return [_canonical_metadata(v) for v in value]
    return value


def approval_fingerprint(asset: Dict[str, Any]) -> str:
    """SHA-256 over everything an approval relies on.

    Covers the complete canonical metadata -- effective rights, every
    dependency reference (recursively, order-insensitively), and all
    licensing / attribution / ownership / content / dependency fields
    (``spdx``, ``license``, ``custom_terms``, ``attribution``, ``owner``,
    ``evidence``, ``provider``, ``source``, rights and hashes). A change
    to any of those, including a licence-only SPDX edit that leaves the
    rights dicts untouched, produces a different value. Store it as
    ``closure_sha256`` in the cached approval.
    """
    computed = compute_effective_permissions(asset)
    material = {
        "effective": computed["effective"],
        "references": computed["references"],
        "diagnostics": computed["diagnostics"],
        "metadata": _canonical_metadata(asset),
    }
    return sha256_hex(json.dumps(material, sort_keys=True, default=repr).encode("utf-8"))


def dependency_tree_digest(asset: Dict[str, Any]) -> str:
    """Return a deterministic SHA-256 over the asset's dependency tree.

    The digest binds a cached approval to every nested dependency as
    reported by :func:`compute_effective_permissions` (path, sha256,
    kind, owner, revision, evidence, effective rights and prefix),
    canonically serialized with sorted keys and sorted references.
    Changing any dependency's bytes (its sha256), identity, rights, or
    adding/removing a nested dependency changes this digest, while an
    unchanged tree always yields the same digest.
    """
    references = compute_effective_permissions(asset)["references"]
    canonical = json.dumps(references, sort_keys=True, separators=(",", ":"))
    return sha256_hex(canonical.encode("utf-8"))

def check_cached_approval(
    cached: Dict[str, Any],
    asset: Dict[str, Any],
    actual_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    """Check whether a cached approval still applies to *asset*.

    A hash mismatch invalidates cached approval: if the asset's sha256
    differs from the cached sha256, or if *actual_bytes* is provided and
    hashes to something else, the approval is invalid. It is also invalid
    when ``cached["closure_sha256"]`` is missing or no longer equals
    ``approval_fingerprint(asset)``. It is also invalid if any dependency in the tree differs
    from the cached ``dependencies_sha256`` (see
    :func:`dependency_tree_digest`); a cache recorded before dependency
    binding existed (no ``dependencies_sha256`` and no ``closure_sha256``)
    is invalid for assets that have dependencies, so a legacy approval is
    never inferred to cover a changed tree; dependency-free assets keep
    working under the legacy path.
    Returns ``{valid, reason, cached_sha256, asset_sha256,
    actual_sha256, dependencies_sha256, cached_dependencies_sha256}``.
    """
    if not isinstance(cached, dict):
        raise ValueError(f"cached approval must be a dict, got {type(cached).__name__}")
    if not isinstance(asset, dict):
        raise ValueError(f"asset must be a dict, got {type(asset).__name__}")
    cached_sha = cached.get("sha256", "")
    asset_sha = asset.get("sha256", "")
    actual_sha: Optional[str] = None
    if actual_bytes is not None:
        actual_sha = sha256_hex(bytes(actual_bytes))
    asset_dep_digest = dependency_tree_digest(asset)
    cached_dep_digest = cached.get("dependencies_sha256")
    has_dependencies = bool(compute_effective_permissions(asset)["references"])

    def _result(valid: bool, reason: str) -> Dict[str, Any]:
        return {
            "valid": valid,
            "reason": reason,
            "cached_sha256": cached_sha,
            "asset_sha256": asset_sha,
            "actual_sha256": actual_sha,
            "dependencies_sha256": asset_dep_digest,
            "cached_dependencies_sha256": cached_dep_digest,
        }

    if not is_valid_sha256(cached_sha):
        return _result(False, "cached approval has invalid sha256")
    if cached_sha != asset_sha:
        return _result(
            False,
            "hash mismatch: cached approval sha256 does not match asset sha256",
        )
    if actual_sha is not None and actual_sha != cached_sha:
        return _result(
            False,
            "hash mismatch: actual content hash does not match cached approval",
        )
    # Dependency-tree binding: a present digest must be valid and match.
    if cached_dep_digest is not None and not is_valid_sha256(cached_dep_digest):
        return _result(False, "cached approval has invalid dependencies_sha256")
    if cached_dep_digest is not None and cached_dep_digest != asset_dep_digest:
        return _result(
            False,
            "dependency hash mismatch: cached approval does not match dependency tree",
        )
    # Closure binding: a present closure must be valid, package identity
    # is mandatory, and the fingerprint must still match.
    cached_closure = cached.get("closure_sha256")
    if cached_closure is not None:
        if not is_valid_sha256(cached_closure):
            return _result(False, "cached approval has no valid closure_sha256")
        if not cached.get("package_id") or cached.get("package_id") != asset.get("package_id"):
            return _result(False, "package_id mismatch: cached approval does not apply")
        if not cached.get("revision") or cached.get("revision") != asset.get("revision"):
            return _result(False, "revision mismatch: cached approval does not apply")
        if cached_closure != approval_fingerprint(asset):
            return _result(
                False,
                "dependency or rights mismatch: cached approval no longer covers this asset",
            )
    elif has_dependencies and cached_dep_digest is None:
        # No closure and no dependency digest: an unbound cache must never
        # be inferred to cover a tree with dependencies.
        return _result(
            False,
            "cached approval does not bind dependency hashes; re-evaluation required",
        )
    # Legacy identity check when both sides present.
    cached_pkg = cached.get("package_id")
    asset_pkg = asset.get("package_id")
    if cached_pkg is not None and asset_pkg is not None and cached_pkg != asset_pkg:
        return _result(False, "package_id mismatch: cached approval does not apply")
    cached_rev = cached.get("revision")
    asset_rev = asset.get("revision")
    if cached_rev is not None and asset_rev is not None and cached_rev != asset_rev:
        return _result(False, "revision mismatch: cached approval does not apply")
    return _result(True, "cached approval matches asset identity and content hash")