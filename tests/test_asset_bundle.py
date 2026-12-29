"""Reserved independent checks for rights-filtered project transfer (13.003).

The owned fixture references real repository-owned test bytes.  The separate
provider result is synthetic and has an intentionally unavailable dependency.
No third-party payload is downloaded or committed.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
from pathlib import Path
import zipfile

import pytest

from ai_service.assets.bundle import (
    assess_solve_bindings,
    asset_input_bindings,
    build_project_archive,
    combined_asset_input_digest,
    create_solve_binding,
    preview_project_transfer,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "reports" / "13.003"
TEXTURE = "tests/fixtures/asset_permissions/owned_texture.txt"
TEXTURE_MARKER = b"OWNED-TEXTURE-v1"
EXPECTED_COMBINED_SHA = "8475173037b3231834eb0db3615a7a20eb09e87b6a5ce74567603ab6e5ec94fc"


def _record(name: str = "owned_fixture.json") -> dict:
    return json.loads((REPORT / name).read_text(encoding="utf-8"))


def _payloads(record: dict, *, include_missing: bool = False) -> dict[str, bytes]:
    result: dict[str, bytes] = {}

    def visit(node: dict) -> None:
        path = ROOT / node["path"]
        if path.is_file():
            result[node["path"]] = path.read_bytes()
        elif include_missing:
            result[node["path"]] = b"synthetic missing provider bytes"
        for child in node.get("dependencies", []):
            visit(child)

    visit(record)
    return result


def _allow_texture(record: dict) -> dict:
    result = copy.deepcopy(record)
    result["dependencies"][0]["dependencies"][0]["rights"]["redistribute"] = "allowed"
    return result


def _archive_members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def test_restricted_nested_texture_cannot_leak_and_naive_control_is_wrong():
    record = _record()
    before = copy.deepcopy(record)
    payloads = _payloads(record)
    # The naive model-only control sees an allowed root and would incorrectly
    # include this nested texture.  The real per-node permission fold must not.
    assert record["rights"]["redistribute"] == "allowed"
    assert record["dependencies"][0]["dependencies"][0]["rights"]["redistribute"] == "denied"

    archive, preview = build_project_archive(record, payloads)
    members = _archive_members(archive)

    assert record == before  # planning and writing are read-only
    texture = next(item for item in preview["items"] if item["path"] == TEXTURE)
    assert texture["bundled"] is False
    assert texture["referenced"] is True
    assert texture["permission"] == "denied"
    assert TEXTURE not in members
    assert all(TEXTURE_MARKER not in content for content in members.values())
    assert preview["bundleable"] is False
    assert preview["effective"]["redistribute"] == "denied"
    placeholder = next(item for item in preview["placeholders"] if item["item_path"] == TEXTURE)
    assert placeholder["name"] == TEXTURE
    assert placeholder["pose"]["translation_m"] == [0.1, 0.0, 0.0]
    assert placeholder["pose"]["rotation_xyzw"] == [0.0, 0.0, 0.0, 1.0]
    assert placeholder["pose"]["scale"] == [1.0, 1.0, 1.0]
    manifest = json.loads(members["szm_project_manifest.json"])
    assert TEXTURE not in manifest["files"]
    assert any(item["item_path"] == TEXTURE for item in manifest["preview"]["placeholders"])
    # Deterministic output is useful for independent replay and diff review.
    assert build_project_archive(record, payloads)[0] == archive


def test_allowed_copy_restores_by_hash_and_substitution_invalidates_all_solves():
    record = _allow_texture(_record())
    payloads = _payloads(record)
    solves = [create_solve_binding(record, "solve-left"), create_solve_binding(record, "solve-right")]
    original_occurrences = copy.deepcopy(record["occurrences"])

    assert all(item["valid"] for item in assess_solve_bindings(record, solves, payloads))
    good_archive, good_preview = build_project_archive(record, payloads)
    assert TEXTURE in _archive_members(good_archive)
    assert any(item["path"] == TEXTURE and item["bundled"]
               for item in good_preview["items"])

    substituted = dict(payloads)
    substituted[TEXTURE] = b"same-name substituted texture"
    assessments = assess_solve_bindings(record, solves, substituted)
    assert [item["solve_id"] for item in assessments] == ["solve-left", "solve-right"]
    assert all(not item["valid"] for item in assessments)
    assert all(any("SHA-256 mismatch" in reason for reason in item["reasons"])
               for item in assessments)
    assert record["occurrences"] == original_occurrences

    bad_archive, bad_preview = build_project_archive(record, substituted)
    assert TEXTURE not in _archive_members(bad_archive)
    bad_placeholder = next(item for item in bad_preview["placeholders"] if item["item_path"] == TEXTURE)
    assert "SHA-256 mismatch" in bad_placeholder["reason"]
    # The pose is unchanged even though the payload and solve verdict changed.
    assert bad_placeholder["pose"]["translation_m"] == original_occurrences[0]["translation_m"]
    assert bad_placeholder["pose"]["rotation_xyzw"] == original_occurrences[0]["rotation_xyzw"]
    assert bad_placeholder["pose"]["scale"] == original_occurrences[0]["scale"]

    # Restoring the exact approved bytes restores both solve verdicts and the
    # archive member; no placement or stable ID is rewritten.
    assert all(item["valid"] for item in assess_solve_bindings(record, solves, payloads))
    restored_archive, restored_preview = build_project_archive(record, payloads)
    assert restored_archive == good_archive
    assert restored_preview["occurrences"] == original_occurrences


def test_unavailable_provider_dependency_remains_visible_with_pose():
    record = _record("provider_result.json")
    payloads = _payloads(record)
    assert record["path"] in payloads
    assert "provider/unavailable_texture.txt" not in payloads

    archive, preview = build_project_archive(record, payloads)
    members = _archive_members(archive)
    missing = next(item for item in preview["items"] if item["path"] == "provider/unavailable_texture.txt")
    assert missing["referenced"] is True
    assert missing["permission"] == "allowed"
    assert "unavailable" in missing["reason"]
    assert preview["effective"]["train"] == "unknown"
    placeholder = next(item for item in preview["placeholders"]
                       if item["item_path"] == "provider/unavailable_texture.txt")
    assert placeholder["pose"]["translation_m"] == [0.2, 0.0, 0.0]
    assert placeholder["pose"]["scale"] == [2.0, 1.0, 1.0]
    assert "provider/unavailable_texture.txt" not in members
    assert preview["eligible"] == record["eligible"]
    assert preview["source"] == record["source"]


def test_combined_sha_is_independent_and_sensitive_to_same_name_change():
    record = _record()
    bindings = asset_input_bindings(record)
    assert [item["path"] for item in bindings] == sorted(item["path"] for item in bindings)
    assert all((ROOT / item["path"]).is_file() for item in bindings)
    for item in bindings:
        assert hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest() == item["sha256"]
    # Independent reference calculation, not combined_asset_input_digest itself.
    canonical = json.dumps(bindings, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert expected == EXPECTED_COMBINED_SHA
    assert combined_asset_input_digest(record) == expected
    solve = create_solve_binding(record, "independent-solve")
    assert solve["input_digest"] == expected

    changed = copy.deepcopy(record)
    changed["dependencies"][0]["dependencies"][0]["sha256"] = "0" * 64
    # The changed digest is structurally valid but does not match the owned
    # bytes; the binding helper exposes the changed identity for stale checks.
    assert combined_asset_input_digest(changed) != expected


def test_invalid_input_is_rejected_and_last_good_preview_is_unchanged():
    record = _record()
    payloads = _payloads(record)
    good = preview_project_transfer(record, payloads)
    before = copy.deepcopy(record)
    invalid = copy.deepcopy(record)
    invalid["source"].pop("metres_per_unit")

    with pytest.raises(ValueError, match="metres_per_unit"):
        preview_project_transfer(invalid, payloads)
    assert record == before
    assert preview_project_transfer(record, payloads) == good

    conflicting = copy.deepcopy(record)
    conflicting["dependencies"].append(copy.deepcopy(conflicting["dependencies"][0]))
    with pytest.raises(ValueError, match="conflicting"):
        preview_project_transfer(conflicting, payloads)
    assert record == before


def test_hash_mismatch_does_not_destroy_last_good_archive():
    record = _allow_texture(_record())
    payloads = _payloads(record)
    good_archive, _ = build_project_archive(record, payloads)
    bad_payloads = dict(payloads)
    bad_payloads[record["path"]] = b"substituted root"

    bad_archive, preview = build_project_archive(record, bad_payloads)

    assert good_archive != bad_archive
    assert record["path"] not in _archive_members(bad_archive)
    assert any(item["path"] == record["path"] and item["referenced"]
               for item in preview["items"])
    # The previously returned bytes are immutable evidence of the last good
    # archive; the failed candidate did not overwrite them.
    assert TEXTURE in _archive_members(good_archive)


@pytest.mark.parametrize("case,expected", [
    ("approved", "current"), ("missing-inputs", "recompute"), ("missing-digest", "recompute"),
    ("neither", "recompute"), ("substitution", "stale"), ("missing-file", "missing_inputs"),
    ("revision", "stale"), ("wrong-binding", "invalid_evidence"), ("restored", "current"),
    ("wrong-package", "stale"), ("dependency-revision", "stale"), ("units", "stale"),
    ("display", "current"), ("legacy", "recompute"),
])
def test_historical_proof(case, expected):
    record = _record()
    payloads = _payloads(record)
    solve = create_solve_binding(record, "history")
    if case in ("missing-inputs", "neither"):
        del solve["inputs"]
    if case in ("missing-digest", "neither"):
        del solve["input_digest"]
    if case == "legacy":
        solve.pop("identity", None)
    if case in ("substitution", "restored"):
        payloads[TEXTURE] = b"replacement"
    if case == "restored":
        assert not assess_solve_bindings(record, [solve], payloads)[0]["valid"]
        payloads[TEXTURE] = (ROOT / TEXTURE).read_bytes()
    if case == "missing-file":
        del payloads[TEXTURE]
    if case == "revision":
        record["revision"] = "r2"
    if case == "dependency-revision":
        record["dependencies"][0]["revision"] = "r2"
    if case == "units":
        record["source"]["metres_per_unit"] = 1
    if case == "display":
        record["diagnostics"].append("viewer changed")
    if case == "wrong-binding":
        solve["inputs"][0]["sha256"] = "0" * 64
    if case == "wrong-package":
        solve["package_id"] = "other"
    before = copy.deepcopy(solve)
    result, = assess_solve_bindings(record, [solve], payloads)
    assert result["valid"] == (expected == "current"), result
    assert result["state"] == expected
    assert result["input_digest"] == solve.get("input_digest")
    assert solve == before
