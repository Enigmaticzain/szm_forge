"""Part-source provenance and redistribution rights (12.002).

Covers the 12.002 acceptance checks:

* C1: a synthetic allowed row beside a row with no grant — only the first
  reaches search or export, and the notice survives packaging.
* C2: a fixture with one redistributable definition and two
  restricted/unknown assets exports exactly the approved bytes and their
  attribution.
* C3: a changed asset hash or absent license evidence invalidates its
  existing approval; a citation alone never grants rights.
* [negative]: a deliberately invalid record is rejected and the last good
  state is retained.

Also exercises permitted, ambiguous and noncommercial records, SPDX
validation (independent subset inspired by tools-python
``validate_full_spdx_document``, Apache-2.0), the FastenersWB lookup trace
(``FindClosest``, LGPL-2.1 — traced, not imported), and the standards.json
provenance.

Run: python3 -B -m pytest -q tests/test_part_source_rights.py
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cad_service import standard_parts
from cad_service.main import app
from cad_service.standard_parts import (
    ALLOWED_USES,
    FASTENERSWB_TRACE,
    build_notice,
    build_pack,
    filter_pack_records,
    is_approved_for_use,
    is_valid_sha256,
    part_source_manifest,
    sha256_hex,
    synthetic_family,
    validate_part_source,
    validate_spdx_expression,
)

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "part_sources"
STANDARDS_JSON = Path(__file__).resolve().parent.parent / "data" / "knowledge" / "standards.json"


def _fixture_bytes(name: str) -> bytes:
    return (FIXTURE_DIR / name).read_bytes()


def _by_part(records):
    return {r["part"]: r for r in records}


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
    ok, _ = validate_spdx_expression("CC-BY-NC-4.0")
    assert ok is True
    ok, reason = validate_spdx_expression("MIT AND (Apache-2.0")
    assert ok is False
    assert "parenthes" in reason.lower()
    ok, _ = validate_spdx_expression("")
    assert ok is False
    ok, _ = validate_spdx_expression(None)
    assert ok is False
    ok, _ = validate_spdx_expression("MIT AND )")
    assert ok is False
    # Well-formed but unrecognized: syntactically OK, noted.
    ok, reason = validate_spdx_expression("Custom-1.0")
    assert ok is True
    assert "unrecognized" in reason.lower()


# ── Synthetic family: real bytes and hashes ─────────────────────────────────

def test_synthetic_family_hashes_match_fixture_bytes():
    family = _by_part(synthetic_family())
    assert set(family) == {"synthetic_allowed", "synthetic_noncommercial", "synthetic_unknown"}
    assert family["synthetic_allowed"]["file_hash"] == hashlib.sha256(
        _fixture_bytes("synthetic_allowed.txt")).hexdigest()
    assert family["synthetic_noncommercial"]["file_hash"] == hashlib.sha256(
        _fixture_bytes("synthetic_noncommercial.txt")).hexdigest()
    assert family["synthetic_unknown"]["file_hash"] == hashlib.sha256(
        _fixture_bytes("synthetic_unknown.txt")).hexdigest()
    for record in family.values():
        assert is_valid_sha256(record["file_hash"])
        assert record["content_bytes"] == _fixture_bytes(
            f"{record['part']}.txt")


def test_synthetic_family_approval_decisions():
    family = _by_part(synthetic_family())
    allowed = family["synthetic_allowed"]
    for use in ALLOWED_USES:
        approved, _ = is_approved_for_use(allowed, use)
        assert approved is True, use
    noncommercial = family["synthetic_noncommercial"]
    assert is_approved_for_use(noncommercial, "local")[0] is True
    assert is_approved_for_use(noncommercial, "export")[0] is True
    assert is_approved_for_use(noncommercial, "redistribute")[0] is False
    assert is_approved_for_use(noncommercial, "train")[0] is False
    unknown = family["synthetic_unknown"]
    for use in ALLOWED_USES:
        assert is_approved_for_use(unknown, use)[0] is False, use


# ── C1: allowed row beside a row with no grant ──────────────────────────────

def test_c1_only_allowed_row_reaches_search_or_export():
    family = synthetic_family()
    # Search filter: only approved records for the use.
    included, excluded = filter_pack_records(family, use="redistribute")
    assert [r["part"] for r in included] == ["synthetic_allowed"]
    assert {e["part"] for e in excluded} == {"synthetic_noncommercial", "synthetic_unknown"}
    # The no-grant row's citation remains available.
    unknown_excluded = next(e for e in excluded if e["part"] == "synthetic_unknown")
    assert unknown_excluded["standard"]
    assert unknown_excluded["attribution"]
    assert "not approved" in unknown_excluded["reason"] or "unknown" in unknown_excluded["reason"].lower()


def test_c1_notice_survives_packaging():
    family = synthetic_family()
    pack = build_pack(family, use="redistribute")
    assert pack["included"] == ["synthetic_allowed"]
    assert "synthetic_allowed" in pack["notice"]
    assert "SZM Forge synthetic test data (MIT)" in pack["notice"]
    assert "synthetic_unknown" not in pack["notice"]
    assert "synthetic_noncommercial" not in pack["notice"]
    # Notice is deterministic.
    assert build_notice(family[:1]) == build_notice(family[:1])
    assert pack["notice"] == build_notice(
        [r for r in family if r["part"] == "synthetic_allowed"])


# ── C2: one redistributable + two restricted/unknown ────────────────────────

def test_c2_exports_exactly_approved_bytes_and_attribution():
    family = synthetic_family()
    pack = build_pack(family, use="redistribute")
    # Exactly the approved bytes.
    assert list(pack["included_bytes"].keys()) == ["synthetic_allowed"]
    assert pack["included_bytes"]["synthetic_allowed"] == (
        _fixture_bytes("synthetic_allowed.txt").decode("utf-8"))
    # Attribution for the approved record is present in notice + manifest.
    assert "SZM Forge synthetic test data (MIT)" in pack["notice"]
    manifest_parts = [r["part"] for r in pack["manifest"]["records"]]
    assert manifest_parts == ["synthetic_allowed"]
    assert pack["manifest"]["records"][0]["attribution"] == (
        "SZM Forge synthetic test data (MIT)")
    # Restricted/unknown are excluded with citations, not bytes.
    excluded_parts = {e["part"] for e in pack["excluded"]}
    assert excluded_parts == {"synthetic_noncommercial", "synthetic_unknown"}
    assert "synthetic_noncommercial" not in pack["included_bytes"]
    assert "synthetic_unknown" not in pack["included_bytes"]


def test_c2_noncommercial_record_exportable_locally_but_not_redistributed():
    family = synthetic_family()
    local_pack = build_pack(family, use="local")
    assert set(local_pack["included"]) == {"synthetic_allowed", "synthetic_noncommercial"}
    assert "synthetic_noncommercial" in local_pack["notice"]
    redistribute_pack = build_pack(family, use="redistribute")
    assert redistribute_pack["included"] == ["synthetic_allowed"]


# ── C3: changed hash / absent evidence / citation alone ─────────────────────

def test_c3_changed_hash_invalidates_approval():
    allowed = _by_part(synthetic_family())["synthetic_allowed"]
    # Tampered actual bytes no longer match the approved hash.
    tampered = allowed["content_bytes"] + b"\n# tampered\n"
    approved, reason = is_approved_for_use(allowed, "redistribute", actual_bytes=tampered)
    assert approved is False
    assert "hash" in reason.lower()
    # A changed file_hash (new revision without re-approval) also invalidates.
    changed = copy.deepcopy(allowed)
    changed["file_hash"] = "0" * 64
    approved2, reason2 = is_approved_for_use(changed, "redistribute")
    assert approved2 is False
    assert "hash" in reason2.lower()


def test_c3_absent_license_evidence_invalidates_approval():
    allowed = _by_part(synthetic_family())["synthetic_allowed"]
    no_evidence = copy.deepcopy(allowed)
    no_evidence["license_evidence"] = ""
    approved, reason = is_approved_for_use(no_evidence, "redistribute")
    assert approved is False
    assert "evidence" in reason.lower()
    diagnostics = validate_part_source(no_evidence)
    assert any("license_evidence" in d for d in diagnostics)


def test_c3_citation_alone_never_grants_rights():
    citation_only = {
        "part": "citation_only",
        "standard": "ISO 4017:2014",
        "edition": "2014",
        "author": "ISO",
        "supplier": "ISO",
        "upstream_url": "https://www.iso.org/standard/12345.html",
        "revision": "ISO 4017:2014",
        "file_hash": None,
        "content_imported": False,
        "spdx_expression": None,
        "terms": None,
        "attribution": "ISO 4017:2014 (citation only)",
        "allowed_uses": {u: "unknown" for u in ALLOWED_USES},
        "review_state": "reviewed",
        "license_evidence": "https://www.iso.org/standard/12345.html",
        "approved_hash": None,
        "dependencies": [],
        "per_file_terms": {},
    }
    for use in ALLOWED_USES:
        assert is_approved_for_use(citation_only, use)[0] is False, use
    diagnostics = validate_part_source(citation_only)
    assert any("citation alone" in d for d in diagnostics)
    # Even if marked approved, without an allowed use it cannot proceed.
    fake_approved = copy.deepcopy(citation_only)
    fake_approved["review_state"] = "approved"
    for use in ALLOWED_USES:
        assert is_approved_for_use(fake_approved, use)[0] is False, use


# ── [negative]: invalid record rejected, last good state retained ───────────

def test_negative_invalid_record_rejected_and_good_state_retained():
    good = _by_part(synthetic_family())["synthetic_allowed"]
    good_pack = build_pack([good], use="redistribute")
    assert good_pack["included"] == ["synthetic_allowed"]

    invalid = copy.deepcopy(good)
    invalid["spdx_expression"] = "MIT AND (Apache-2.0"  # unbalanced
    diagnostics = validate_part_source(invalid)
    assert any("SPDX" in d for d in diagnostics)
    assert is_approved_for_use(invalid, "redistribute")[0] is False
    bad_pack = build_pack([invalid], use="redistribute")
    assert bad_pack["included"] == []
    assert bad_pack["excluded"][0]["part"] == "synthetic_allowed"
    # The last good pack is unchanged (deterministic, no corruption).
    assert build_pack([good], use="redistribute") == good_pack


def test_negative_unknown_use_rejected():
    family = synthetic_family()
    with pytest.raises(ValueError):
        filter_pack_records(family, use="delete")
    assert is_approved_for_use(family[0], "delete")[0] is False


# ── Catalogue manifest: every part has provenance ───────────────────────────

def test_catalogue_manifest_covers_every_part():
    manifest = part_source_manifest()
    assert manifest["schema"] == "szm.part-source-manifest/1"
    parts = {r["part"] for r in manifest["records"]}
    catalogue_parts = {
        entry["part"]
        for entries in standard_parts.CATALOG.values() for entry in entries
    }
    assert parts == catalogue_parts
    assert len(parts) == 16  # 15 original parts + bearing_housing (19.001)
    for record in manifest["records"]:
        assert record["author"] == "SZM Forge"
        assert record["spdx_expression"] == "MIT"
        assert record["review_state"] == "approved"
        assert record["allowed_uses"] == {u: "allowed" for u in ALLOWED_USES}
        assert record["diagnostics"] == []
        for use in ALLOWED_USES:
            assert record["decisions"][use]["approved"] is True, (record["part"], use)


def test_catalogue_pack_includes_all_parts_for_redistribute():
    from cad_service.standard_parts import _catalogue_provenance
    pack = build_pack(_catalogue_provenance(), use="redistribute")
    assert len(pack["included"]) == 16  # + bearing_housing (19.001)
    assert pack["excluded"] == []
    assert "SZM Forge" in pack["notice"]


# ── FastenersWB trace: lookup rows traced to data files, not imported ───────

def test_fastenerswb_trace_covers_fastener_parts_and_marks_not_imported():
    for part in ("hex_bolt", "hex_nut", "washer", "shcs", "set_screw", "threaded_rod"):
        assert part in FASTENERSWB_TRACE, part
        trace = FASTENERSWB_TRACE[part]
        assert trace["fastenerswb_type"]
        assert trace["data_file"].endswith(".csv")
        assert "FsData" in trace["lookup"]
        assert "LGPL-2.1" in trace["license"]
        assert trace["imported"] is False
    manifest = part_source_manifest()
    assert manifest["fastenerswb_trace"] == FASTENERSWB_TRACE


# ── standards.json: every entry carries provenance ──────────────────────────

def test_standards_json_entries_carry_provenance():
    data = json.loads(STANDARDS_JSON.read_text(encoding="utf-8"))
    assert data["schemaVersion"] == "1.0.0"
    assert len(data["entries"]) == 6
    for entry in data["entries"]:
        assert entry["citation"], entry["id"]
        assert entry["author"], entry["id"]
        assert entry["upstream_url"].startswith("https://"), entry["id"]
        assert entry["revision"], entry["id"]
        assert entry["attribution"], entry["id"]
        assert entry["allowed_uses"] == {
            "local": "allowed", "export": "allowed",
            "redistribute": "denied", "train": "unknown"}, entry["id"]
        assert entry["review_state"] == "reviewed", entry["id"]
        assert entry["content_imported"] is False, entry["id"]
        assert entry["license_evidence"].startswith("https://"), entry["id"]
        # Citation alone never grants redistribution.
        assert is_approved_for_use(entry, "redistribute")[0] is False, entry["id"]
        assert is_approved_for_use(entry, "local")[0] is False, entry["id"]  # not approved state


# ── Service endpoints ───────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_endpoint_manifest_returns_all_records(client):
    response = client.get("/cad/part-sources")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["schema"] == "szm.part-source-manifest/1"
    assert len(body["records"]) == 16  # + bearing_housing (19.001)
    assert body["fastenerswb_trace"] == FASTENERSWB_TRACE


def test_endpoint_manifest_filtered_by_use(client):
    response = client.get("/cad/part-sources?use=redistribute")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["use"] == "redistribute"
    assert len(body["records"]) == 16  # + bearing_housing (19.001)
    assert body["excluded"] == []
    bad = client.get("/cad/part-sources?use=delete")
    assert bad.status_code == 422


def test_endpoint_pack_with_synthetic_family(client):
    response = client.post("/cad/part-sources/pack",
                           json={"use": "redistribute", "include_synthetic": True})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["schema"] == "szm.part-pack/1"
    assert "synthetic_allowed" in body["included"]
    assert "synthetic_noncommercial" not in body["included"]
    assert "synthetic_unknown" not in body["included"]
    assert {e["part"] for e in body["excluded"]} == {
        "synthetic_noncommercial", "synthetic_unknown"}
    assert body["included_bytes"]["synthetic_allowed"] == (
        _fixture_bytes("synthetic_allowed.txt").decode("utf-8"))
    assert "synthetic_allowed" in body["notice"]
    assert "synthetic_unknown" not in body["notice"]


def test_endpoint_notice_is_text(client):
    response = client.get("/cad/part-sources/notice?use=redistribute")
    assert response.status_code == 200, response.text
    assert "SZM Forge" in response.text
    assert "hex_bolt" in response.text
    bad = client.get("/cad/part-sources/notice?use=delete")
    assert bad.status_code == 422


def test_endpoint_validate_rejects_citation_only(client):
    citation_only = {
        "part": "citation_only", "standard": "ISO 4017:2014", "edition": "2014",
        "author": "ISO", "supplier": "ISO",
        "upstream_url": "https://www.iso.org/standard/12345.html",
        "revision": "ISO 4017:2014", "file_hash": None, "content_imported": False,
        "spdx_expression": None, "terms": None,
        "attribution": "ISO 4017:2014 (citation only)",
        "allowed_uses": {u: "unknown" for u in ALLOWED_USES},
        "review_state": "reviewed",
        "license_evidence": "https://www.iso.org/standard/12345.html",
        "approved_hash": None, "dependencies": [], "per_file_terms": {},
    }
    response = client.post("/cad/part-sources/validate", json={"record": citation_only})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["valid"] is False
    assert body["importable"] is False
    assert any("citation alone" in d for d in body["diagnostics"])


def test_endpoint_standard_parts_includes_manifest(client):
    response = client.get("/cad/standard-parts")
    assert response.status_code == 200, response.text
    body = response.json()
    assert "part_sources" in body
    assert body["part_sources"]["schema"] == "szm.part-source-manifest/1"
    assert len(body["part_sources"]["records"]) == 16  # + bearing_housing (19.001)


def test_endpoint_standard_part_build_carries_provenance(client):
    response = client.post("/cad/standard-part",
                           json={"part": "hex_bolt", "params": {"size": "M8", "length": 40}})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provenance"]["part"] == "hex_bolt"
    assert body["provenance"]["spdx_expression"] == "MIT"
    assert body["provenance"]["review_state"] == "approved"


def test_c3_null_license_evidence_never_approves():
    """A JSON null must be treated like an absent field, never as evidence."""
    record = copy.deepcopy(synthetic_family()[0])
    record["license_evidence"] = None
    approved, reason = is_approved_for_use(record, "redistribute")
    assert approved is False, reason
    assert "license evidence" in reason
    assert build_pack([record], use="redistribute")["included"] == []
    diagnostics = validate_part_source(record)
    assert any("license_evidence" in d for d in diagnostics), diagnostics
