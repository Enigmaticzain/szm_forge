"""Offline asset and dependency permission enforcement (10.020).

Covers the asset contract: most restrictive effective permission,
kept references, deterministic notice bundle, registry vs model rights,
per-action evaluation, custom terms alongside SPDX, and hash-mismatch
invalidation of cached approvals.

Run: python3 -B -m pytest -q tests/test_asset_permissions.py
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from ai_service.assets.permissions import (
    ACTIONS,
    build_notice_bundle,
    check_cached_approval,
    dependency_tree_digest,
    compute_effective_permissions,
    evaluate_bundle,
    is_valid_sha256,
    most_restrictive,
    read_packaging_manifest,
    sha256_hex,
    validate_spdx_expression,
    verify_content_hash,
)

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "asset_permissions"


def _load(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _sha_of(name: str) -> str:
    return hashlib.sha256((FIXTURE_DIR / name).read_bytes()).hexdigest()


# ── Most restrictive logic ──────────────────────────────────────────────────

def test_most_restrictive_ordering():
    assert most_restrictive("allowed", "allowed") == "allowed"
    assert most_restrictive("allowed", "unknown") == "unknown"
    assert most_restrictive("unknown", "allowed") == "unknown"
    assert most_restrictive("allowed", "denied") == "denied"
    assert most_restrictive("unknown", "denied") == "denied"
    assert most_restrictive() == "unknown"
    assert most_restrictive("bogus") == "unknown"


def test_effective_is_most_restrictive_across_dependencies():
    asset = _load("approved_owned_model.json")
    # Make the texture deny redistribute only.
    asset["dependencies"][0]["rights"]["redistribute"] = "denied"
    computed = compute_effective_permissions(asset)
    assert computed["effective"]["redistribute"] == "denied"
    assert computed["effective"]["view"] == "allowed"
    assert computed["effective"]["export"] == "allowed"


# ── Prove case 1: unknown texture cannot be bundled ───────────────────────

def test_unknown_texture_cannot_be_bundled():
    asset = _load("blocked_unknown_texture_model.json")
    for action in ("export", "redistribute", "train"):
        decision = evaluate_bundle(asset, action)
        assert decision["bundleable"] is False, action
        assert decision["effective"] == "unknown", action
    # References to the unknown payload are kept, not dropped.
    decision = evaluate_bundle(asset, "export")
    paths = [r["path"] for r in decision["references"]]
    assert "unknown_texture.txt" in paths
    # Reasons name the dependency source.
    assert any(r["source"] == "dependency" for r in decision["all_reasons"])


def test_control_naive_model_only_check_would_incorrectly_allow():
    """Control: a naive check of model rights alone would say 'allowed'.

    This is the incorrect result the dependency-aware control catches:
    the model itself is approved, but its unknown texture must block.
    """
    asset = _load("blocked_unknown_texture_model.json")
    # Naive: only model rights.
    naive = asset["model_rights"]["export"]
    assert naive == "allowed"  # naive would bundle — WRONG
    # Correct: effective across dependencies.
    decision = evaluate_bundle(asset, "export")
    assert decision["bundleable"] is False  # correct: blocked
    assert decision["effective"] == "unknown"


# ── Prove case 2: replacing with approved owned file updates decision ─────

def test_replacing_unknown_with_owned_updates_decision_and_notices():
    blocked = _load("blocked_unknown_texture_model.json")
    before = evaluate_bundle(blocked, "export")
    assert before["bundleable"] is False

    approved = _load("approved_owned_model.json")
    after = evaluate_bundle(approved, "export")
    assert after["bundleable"] is True
    assert after["effective"] == "allowed"

    # Notices update deterministically.
    bundle_before = build_notice_bundle(blocked)
    bundle_after = build_notice_bundle(approved)
    assert bundle_before["decisions"]["export"]["bundleable"] is False
    assert bundle_after["decisions"]["export"]["bundleable"] is True
    assert bundle_before["notices"] != bundle_after["notices"]
    # References reflect the replacement.
    assert [r["path"] for r in bundle_after["references"]] == ["owned_texture.txt"]


# ── Prove case 3: hash mismatch invalidates cached approval ───────────────

def test_hash_mismatch_invalidates_cached_approval():
    asset = _load("approved_owned_model.json")
    cached = {
        "package_id": asset["package_id"],
        "revision": asset["revision"],
        "sha256": asset["sha256"],
        "dependencies_sha256": dependency_tree_digest(asset),
        "decision": "allowed",
    }
    # Matching hash: valid.
    ok = check_cached_approval(cached, asset)
    assert ok["valid"] is True

    # Tampered content: actual bytes hash differs -> invalid.
    tampered = (FIXTURE_DIR / "owned_model.usda").read_bytes() + b"\n# tampered\n"
    bad = check_cached_approval(cached, asset, actual_bytes=tampered)
    assert bad["valid"] is False
    assert "hash mismatch" in bad["reason"]

    # Asset sha changed (e.g. new revision without cache update) -> invalid.
    asset2 = copy.deepcopy(asset)
    asset2["sha256"] = "0" * 64
    bad2 = check_cached_approval(cached, asset2)
    assert bad2["valid"] is False
    assert "hash mismatch" in bad2["reason"]


def test_dependency_tree_digest_tracks_each_nested_change():
    asset = _load("approved_owned_model.json")
    base = dependency_tree_digest(asset)
    assert base == dependency_tree_digest(copy.deepcopy(asset))

    changed_sha = copy.deepcopy(asset)
    changed_sha["dependencies"][0]["sha256"] = hashlib.sha256(
        (FIXTURE_DIR / "owned_texture.txt").read_bytes() + b"v2\n"
    ).hexdigest()
    assert dependency_tree_digest(changed_sha) != base

    changed_rights = copy.deepcopy(asset)
    changed_rights["dependencies"][0]["rights"]["export"] = "unknown"
    assert dependency_tree_digest(changed_rights) != base

    nested = copy.deepcopy(asset)
    nested["dependencies"][0]["dependencies"] = [{
        "path": "unknown_texture.txt",
        "kind": "texture",
        "owner": "unknown",
        "revision": "unknown",
        "evidence": "tests/fixtures/asset_permissions/unknown_texture.txt",
        "sha256": _sha_of("unknown_texture.txt"),
        "rights": {a: "unknown" for a in ACTIONS},
    }]
    assert dependency_tree_digest(nested) != base


def test_nested_dependency_change_invalidates_cached_approval():
    asset = _load("approved_owned_model.json")
    cached = {
        "package_id": asset["package_id"],
        "revision": asset["revision"],
        "sha256": asset["sha256"],
        "dependencies_sha256": dependency_tree_digest(asset),
        "decision": "allowed",
    }
    assert check_cached_approval(cached, asset)["valid"] is True

    # Dependency-only digest change (root sha unchanged) must invalidate.
    changed = copy.deepcopy(asset)
    changed["dependencies"][0]["sha256"] = hashlib.sha256(b"changed texture bytes").hexdigest()
    bad = check_cached_approval(cached, changed)
    assert bad["valid"] is False
    assert "dependency" in bad["reason"]

    # Adding a nested dependency must invalidate.
    nested = copy.deepcopy(asset)
    nested["dependencies"][0]["dependencies"] = [{
        "path": "unknown_texture.txt",
        "kind": "texture",
        "owner": "unknown",
        "revision": "unknown",
        "evidence": "tests/fixtures/asset_permissions/unknown_texture.txt",
        "sha256": _sha_of("unknown_texture.txt"),
        "rights": {a: "unknown" for a in ACTIONS},
    }]
    assert check_cached_approval(cached, nested)["valid"] is False


def test_legacy_cache_without_dependency_digest_fails_closed():
    asset = _load("approved_owned_model.json")
    legacy = {
        "package_id": asset["package_id"],
        "revision": asset["revision"],
        "sha256": asset["sha256"],
        "decision": "allowed",
    }
    # Asset has dependencies: an unbound legacy cache must not be trusted.
    assert check_cached_approval(legacy, asset)["valid"] is False
    # Dependency-free asset: nothing to bind, legacy cache still applies.
    divergent = _load("registry_divergent_model.json")
    dep_free = dict(legacy, sha256=divergent["sha256"], package_id=divergent["package_id"],
                    revision=divergent["revision"])
    assert check_cached_approval(dep_free, divergent)["valid"] is True


def test_verify_content_hash():
    data = (FIXTURE_DIR / "owned_model.usda").read_bytes()
    expected = hashlib.sha256(data).hexdigest()
    assert verify_content_hash(expected, data) is True
    assert verify_content_hash(expected, data + b"x") is False
    assert verify_content_hash("not-a-hash", data) is False


# ── Registry source rights vs model rights ──────────────────────────────────

def test_registry_vs_model_rights_distinguished():
    asset = _load("registry_divergent_model.json")
    computed = compute_effective_permissions(asset)
    # Model allows redistribute, registry denies -> effective denied.
    assert computed["effective"]["redistribute"] == "denied"
    # Model allows train, registry unknown -> effective unknown.
    assert computed["effective"]["train"] == "unknown"
    # Both allow view -> allowed.
    assert computed["effective"]["view"] == "allowed"
    # Reasons distinguish the layers.
    sources = {r["source"] for r in computed["reasons"]}
    assert "registry" in sources
    # Per-action bundling differs.
    assert evaluate_bundle(asset, "view")["bundleable"] is True
    assert evaluate_bundle(asset, "redistribute")["bundleable"] is False
    assert evaluate_bundle(asset, "train")["bundleable"] is False


def test_legacy_rights_treated_as_model_with_unknown_registry():
    asset = _load("approved_owned_model.json")
    # Collapse to legacy single 'rights' field.
    asset["rights"] = asset.pop("model_rights")
    del asset["registry_rights"]
    computed = compute_effective_permissions(asset)
    # Registry defaults to unknown, so effective is unknown (conservative).
    assert computed["effective"]["export"] == "unknown"
    assert evaluate_bundle(asset, "export")["bundleable"] is False


# ── Deterministic notice bundle ─────────────────────────────────────────────

def test_notice_bundle_is_deterministic():
    asset = _load("blocked_unknown_texture_model.json")
    first = build_notice_bundle(asset)
    second = build_notice_bundle(copy.deepcopy(asset))
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    # Notices and references are sorted.
    assert first["notices"] == sorted(first["notices"])
    ref_paths = [r["path"] for r in first["references"]]
    assert ref_paths == sorted(ref_paths)


def test_notice_bundle_preserves_custom_terms_alongside_spdx():
    asset = _load("registry_divergent_model.json")
    bundle = build_notice_bundle(asset)
    assert bundle["spdx"] == "Apache-2.0"
    assert bundle["custom_terms"] is not None
    assert "Registry terms" in bundle["custom_terms"]
    assert bundle["spdx_check"]["valid"] is True


# ── SPDX validation (independent subset of tools-python) ────────────────────

def test_spdx_validation():
    ok, _ = validate_spdx_expression("MIT")
    assert ok is True
    ok, _ = validate_spdx_expression("Apache-2.0")
    assert ok is True
    ok, _ = validate_spdx_expression("MIT AND Apache-2.0")
    assert ok is True
    ok, _ = validate_spdx_expression("(MIT OR Apache-2.0) AND BSD-3-Clause")
    assert ok is True
    ok, reason = validate_spdx_expression("MIT AND (Apache-2.0")
    assert ok is False
    assert "parenthes" in reason.lower()
    ok, _ = validate_spdx_expression("")
    assert ok is False
    ok, _ = validate_spdx_expression(None)
    assert ok is False
    # Well-formed but unrecognized: syntactically OK, noted.
    ok, reason = validate_spdx_expression("Custom-1.0")
    assert ok is True
    assert "unrecognized" in reason.lower()


# ── Packaging reader (independent, inspired by NVIDIA read_packaging) ─────

def test_read_packaging_manifest_from_fixture():
    raw = (FIXTURE_DIR / "provider_packaging.json").read_bytes()
    parsed = read_packaging_manifest(raw)
    assert parsed["package_id"] == "consumable_bearing_ball_a01"
    assert parsed["revision"] == "653d91e182011f357cf1644013cc94ddf194d349"
    assert isinstance(parsed["dependencies"], list)
    assert parsed["rights"]["redistribute"] == "denied"


def test_read_packaging_manifest_rejects_malformed():
    with pytest.raises(ValueError):
        read_packaging_manifest(b"not json")
    with pytest.raises(ValueError):
        read_packaging_manifest(123)


# ── Component records: owner/revision/hash/evidence ────────────────────────

def test_component_records_carry_provenance():
    asset = _load("approved_owned_model.json")
    computed = compute_effective_permissions(asset)
    assert len(computed["references"]) == 1
    ref = computed["references"][0]
    assert ref["kind"] == "texture"
    assert ref["owner"] == "szm-forge"
    assert ref["revision"] == "r1"
    assert ref["evidence"] == "tests/fixtures/asset_permissions/owned_texture.txt"
    assert is_valid_sha256(ref["sha256"])
    # Hash matches the actual fixture bytes.
    assert ref["sha256"] == _sha_of("owned_texture.txt")
    assert asset["sha256"] == _sha_of("owned_model.usda")


def test_invalid_hash_produces_diagnostic_and_blocks():
    asset = _load("approved_owned_model.json")
    asset["sha256"] = "REPLACE_WITH_64_LOWERCASE_HEX"  # deliberately invalid
    computed = compute_effective_permissions(asset)
    assert any("invalid sha256" in d for d in computed["diagnostics"])
    # Fail closed (11B D5): unverifiable identity can never stay "allowed".
    assert computed["effective"]["export"] == "unknown"
    assert evaluate_bundle(asset, "export")["bundleable"] is False
    assert evaluate_bundle(asset, "view")["bundleable"] is False
    bundle = build_notice_bundle(asset)
    assert any("invalid sha256" in n for n in bundle["notices"])


def test_invalid_dependency_hash_fails_closed():
    asset = _load("approved_owned_model.json")
    asset["dependencies"][0]["sha256"] = "not-a-sha256"
    computed = compute_effective_permissions(asset)
    assert any("invalid sha256 for dependency" in d for d in computed["diagnostics"])
    assert computed["effective"]["export"] == "unknown"
    assert evaluate_bundle(asset, "export")["bundleable"] is False
    # The blocked reference is still kept, never dropped.
    assert any(r["sha256"] == "not-a-sha256" for r in computed["references"])


# ── Per-action evaluation ───────────────────────────────────────────────────

def test_per_action_evaluation_is_separate():
    asset = _load("approved_owned_model.json")
    asset["dependencies"][0]["rights"] = {
        "view": "allowed",
        "modify": "allowed",
        "export": "allowed",
        "redistribute": "denied",
        "train": "unknown",
    }
    assert evaluate_bundle(asset, "view")["bundleable"] is True
    assert evaluate_bundle(asset, "export")["bundleable"] is True
    assert evaluate_bundle(asset, "redistribute")["bundleable"] is False
    assert evaluate_bundle(asset, "train")["bundleable"] is False


def test_unknown_action_rejected():
    asset = _load("approved_owned_model.json")
    with pytest.raises(ValueError):
        evaluate_bundle(asset, "delete")


# ── Fixture hashes are real (asset contract) ────────────────────────────────

def test_fixture_hashes_match_actual_bytes():
    for name in ("owned_model.usda", "owned_texture.txt", "unknown_texture.txt"):
        digest = _sha_of(name)
        assert is_valid_sha256(digest)
        assert digest == sha256_hex((FIXTURE_DIR / name).read_bytes())
