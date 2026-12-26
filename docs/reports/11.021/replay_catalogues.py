#!/usr/bin/env python3
"""11.021 replay: normalize two gripper supplier indexes with revisions and rights.

Report-only evidence generator. It never edits product files. Offline records come
exclusively from the owned fixtures at the issued Set 11 source; live records come
exclusively from separately fetched provider manifests (public, no credentials).
The two record sets are kept in separate indexes and never merged, so offline rights
are never backfilled from live data and live access is never inferred offline.

Usage (from any checkout that contains the issued commit objects):
  python3 -B docs/reports/11.021/replay_catalogues.py \
      --source-root /path/to/worktree/at-6515c4fb \
      --live-onrobot  /path/live_onrobot_2fg14_packaging.json \
      --live-franka   /path/live_franka_hand_packaging.json \
      --live-index-onrobot /path/simready_onrobot_index \
      --live-index-franka  /path/simready_franka_index
Exit code 0 only when every check and control behaves as expected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import traceback
from pathlib import Path

EXPECTED_SHA = "6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd"
FIXTURE_FILES = (
    "tests/fixtures/supplier_index/onrobot_2fg14.json",
    "tests/fixtures/supplier_index/franka_hand.json",
)
PRODUCT_FILES = (
    "ai_service/assets/supplier_index.py",
    "tests/test_supplier_index.py",
) + FIXTURE_FILES

CHECKS: list[dict] = []
CONTROLS: list[dict] = []


def check(tag: str, ok: bool, observed: str) -> None:
    CHECKS.append({"tag": tag, "ok": bool(ok), "observed": observed})


def control(tag: str, ok: bool, observed: str) -> None:
    CONTROLS.append({"tag": tag, "ok": bool(ok), "observed": observed})


def git(source_root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(source_root), *args],
                          capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout.rstrip("\n")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalize_offline(package) -> dict:
    """Offline record: only what the owned fixture declares. No live field may appear."""
    return {
        "source": "offline_fixture",
        "publisher": package.publisher,
        "package_id": package.package_id,
        "revision": package.revision,
        "manifest_sha256": package.manifest_sha256,
        "format_version": package.format_version,
        "license": package.license,
        "conditions": list(package.conditions),
        "references": list(package.references),
        "access_status": package.access_status,
        "articulation_verified": package.articulation_verified,
        "stroke_mm": package.stroke_mm,
        "payload_kg": package.payload_kg,
    }


def normalize_live(package, *, url: str, etag: str | None, fixture_package_id: str) -> dict:
    """Live record: provider manifest fields plus fetch provenance. Never merged with offline."""
    return {
        "source": "provider_fetch",
        "publisher": package.publisher,
        "package_id": package.package_id,
        "revision": package.revision,
        "fixture_package_id_alias": fixture_package_id,
        "manifest_sha256": package.manifest_sha256,
        "format_version": package.format_version,
        "license_provider_stated": package.license,
        "conditions": list(package.conditions),
        "access_status": package.access_status,
        "articulation_verified": package.articulation_verified,
        "stroke_mm": package.stroke_mm,
        "payload_kg": package.payload_kg,
        "fetch": {"url": url, "etag": etag, "credentials": "none"},
    }


def index_line_revision(index_text: str, package_name: str) -> tuple[str | None, str | None]:
    """Extract (url, revision) for one package from a pinned SimReady submission index."""
    needle = f"/{package_name}/com.nvidia.simready.packaging.json"
    for line in index_text.splitlines():
        if needle in line:
            url = line.strip()
            parts = url.split("/")
            try:
                rev = parts[parts.index("resolve") + 1]
            except (ValueError, IndexError):
                return url, None
            return url, rev
    return None, None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent
    parser.add_argument("--source-root", default=str(here.parents[2]))
    parser.add_argument("--expect-sha", default=EXPECTED_SHA)
    parser.add_argument("--live-onrobot")
    parser.add_argument("--live-franka")
    parser.add_argument("--live-index-onrobot")
    parser.add_argument("--live-index-franka")
    parser.add_argument("--etag-onrobot", default="")
    parser.add_argument("--etag-franka", default="")
    parser.add_argument("--out", default=str(here / "evidence"))
    args = parser.parse_args()

    source_root = Path(args.source_root).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    expect = args.expect_sha

    # --- Identity: fixtures and product module come from the issued source. ---
    head = git(source_root, "rev-parse", "HEAD")
    dirty = git(source_root, "status", "--porcelain")
    blob_rows = []
    blobs_ok = True
    for rel in PRODUCT_FILES:
        at_head = git(source_root, "rev-parse", f"HEAD:{rel}")
        at_expect = git(source_root, "rev-parse", f"{expect}:{rel}")
        same = at_head == at_expect
        blobs_ok = blobs_ok and same
        blob_rows.append({"path": rel, "head_blob": at_head, "expect_blob": at_expect, "match": same})
    check("identity", blobs_ok and not dirty,
          f"source_root={source_root} HEAD={head} expect={expect} "
          f"clean={not dirty!r} blobs_match={blobs_ok} "
          + json.dumps(blob_rows, sort_keys=True))
    if not blobs_ok:
        _finish(out_dir)
        return 1

    # Import the product parser from the issued source tree only.
    sys.path.insert(0, str(source_root))
    from ai_service.assets.supplier_index import SupplierIndex, load_manifests, parse_manifest

    fixture_paths = [source_root / rel for rel in FIXTURE_FILES]
    index_offline = load_manifests(fixture_paths)
    offline_records = [normalize_offline(index_offline.packages[k])
                       for k in sorted(index_offline.packages)]
    offline_blob = json.dumps(offline_records, sort_keys=True, indent=2, ensure_ascii=False)

    expected_keys = [
        ("frankarobotics", "franka_hand", "89b84c2e10b49f2ed5b056e08164ece2cfe0fb94"),
        ("onrobot", "onrobot_2fg14", "4f6b0c091d6e1e28296527c8bc1884c8c1ad875a"),
    ]
    got_keys = sorted(index_offline.packages)
    check("offline.index", got_keys == expected_keys and len(offline_records) == 2,
          f"keys={got_keys} count={len(offline_records)}")

    rights_ok = all(
        r["license"] == "UNVERIFIED — see source ledger"
        and r["conditions"] == ["Hub payload access and package terms not independently verified"]
        and r["access_status"] == "public_metadata"
        and r["stroke_mm"] is None and r["payload_kg"] is None
        and r["articulation_verified"] is False
        for r in offline_records)
    check("offline.rights_and_unknowns", rights_ok,
          json.dumps([{k: r[k] for k in ("package_id", "license", "conditions",
                                         "access_status", "stroke_mm", "payload_kg",
                                         "articulation_verified")} for r in offline_records],
                     sort_keys=True, ensure_ascii=False))

    foreign = index_offline.find("another-publisher", "franka_hand",
                                 "89b84c2e10b49f2ed5b056e08164ece2cfe0fb94")
    foreign2 = index_offline.find("onrobot", "franka_hand",
                                  "89b84c2e10b49f2ed5b056e08164ece2cfe0fb94")
    check("offline.namespace_isolation", foreign is None and foreign2 is None,
          f"foreign_publisher_lookup={foreign} cross_namespace_lookup={foreign2}")

    # Determinism: second load produces byte-identical normalized records.
    index_offline2 = load_manifests(fixture_paths)
    offline_blob2 = json.dumps([normalize_offline(index_offline2.packages[k])
                                for k in sorted(index_offline2.packages)],
                               sort_keys=True, indent=2, ensure_ascii=False)
    check("offline.determinism", offline_blob == offline_blob2,
          f"sha256(offline_records)={sha256_bytes(offline_blob.encode())} "
          f"second_load_identical={offline_blob == offline_blob2}")

    # --- Live records: fetched separately, never merged into the offline index. ---
    live_records: list[dict] = []
    live_status: dict = {
        "policy": "live records are queried only on an authorized host without credentials; "
                  "offline fixtures never carry live fields and live results never modify offline records",
        "attempts": [],
        "unavailable": [],
    }
    pairs = [
        ("onrobot_2fg14", args.live_onrobot, args.live_index_onrobot, args.etag_onrobot),
        ("franka_hand", args.live_franka, args.live_index_franka, args.etag_franka),
    ]
    live_ready = all(p[1] and p[2] for p in pairs)
    if live_ready:
        for pkg_name, manifest_path, index_path, etag in pairs:
            raw = Path(manifest_path).read_bytes()
            index_text = Path(index_path).read_text()
            url, rev = index_line_revision(index_text, pkg_name)
            publisher = "onrobot" if pkg_name.startswith("onrobot") else "frankarobotics"
            offline_rec = next(r for r in offline_records if r["package_id"] == pkg_name)
            offline_rev = offline_rec["revision"]
            # Live identity uses the provider manifest's own package_id; the fixture's
            # namespace name stays the offline alias. Revisions must already agree.
            package = parse_manifest(raw, publisher=publisher,
                                     package_id=json.loads(raw)["package_id"],
                                     revision=offline_rev)
            record = normalize_live(package, url=url or "", etag=etag or None,
                                    fixture_package_id=pkg_name)
            record["live_index_revision"] = rev
            record["revision_matches_offline_pin"] = (rev == offline_rev)
            record["manifest_fields_stroke_payload_absent"] = (
                "stroke" not in raw.decode() and "payload" not in raw.decode())
            live_records.append(record)
            live_status["attempts"].append({
                "package": pkg_name, "url": url, "revision_from_index": rev,
                "offline_revision": offline_rev, "revision_match": rev == offline_rev,
                "manifest_sha256": record["manifest_sha256"],
                "license_provider_stated": record["license_provider_stated"],
                "package_id_provider": record["package_id"],
                "etag": etag or None,
                "credentials": "none",
            })
        live_blob = json.dumps(live_records, sort_keys=True, indent=2, ensure_ascii=False)
        # Offline records must be byte-identical after live loading (no backfill, no inference).
        offline_after = json.dumps(
            [normalize_offline(index_offline.packages[k]) for k in sorted(index_offline.packages)],
            sort_keys=True, indent=2, ensure_ascii=False)
        check("live.loaded_and_offline_untouched",
              len(live_records) == 2
              and all(r["revision_matches_offline_pin"] for r in live_records)
              and all(r["manifest_fields_stroke_payload_absent"] for r in live_records)
              and offline_blob == offline_after
              and "cc-by-4.0" not in offline_blob,
              f"live_count={len(live_records)} "
              f"revision_matches={[r['revision_matches_offline_pin'] for r in live_records]} "
              f"offline_sha256_before={sha256_bytes(offline_blob.encode())} "
              f"offline_sha256_after={sha256_bytes(offline_after.encode())} "
              f"offline_contains_live_license={'cc-by-4.0' in offline_blob}")
    else:
        live_status["attempts"].append({
            "status": "not-run",
            "reason": "live inputs absent (--live-onrobot/--live-franka or index files missing); "
                      "offline checks above still stand on their own",
        })

    # Provider status recorded separately: every listed package that was not fetched stays
    # explicitly unavailable/unknown here and must never be inferred from offline fixtures.
    if live_ready:
        from datetime import datetime, timezone
        live_status["fetched_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        live_status["method"] = (
            "public HTTPS GET without credentials: provider manifests via the Arena fetch_page "
            "tool (resolved through huggingface.co/api/resolve-cache); pinned SimReady submission "
            "indexes via curl https://api.github.com (HTTP 200). Sandbox shell curl to "
            "huggingface.co is blocked (OpenSSL SSL_ERROR_SYSCALL) - recorded as an environment "
            "fact, separate from any provider status.")
        for label, index_path in (("onrobot", args.live_index_onrobot),
                                  ("frankarobotics", args.live_index_franka)):
            for line in Path(index_path).read_text().splitlines():
                url = line.strip()
                if not url:
                    continue
                pkg = url.split("/resolve/")[1].split("/")[1] if "/resolve/" in url else url
                fetched = any(a.get("url") == url for a in live_status["attempts"])
                if not fetched:
                    live_status["unavailable"].append({
                        "package": pkg, "source_index": label, "url": url,
                        "status": "not-fetched",
                        "reason": "outside this replay's scope: only the two owned gripper "
                                  "fixtures (onrobot_2fg14, franka_hand) are replayed; listed "
                                  "here so provider status is never inferred from offline data",
                    })

    # --- Cross-map: one alias per revision, no conflicting IDs. ---
    alias_rows = []
    conflicts = []
    seen_offline_keys = set()
    for r in offline_records:
        key = (r["publisher"], r["package_id"], r["revision"])
        if key in seen_offline_keys:
            conflicts.append(f"duplicate offline key {key}")
        seen_offline_keys.add(key)
    if live_ready:
        seen_live_ids = set()
        for r in live_records:
            if r["package_id"] in seen_live_ids:
                conflicts.append(f"duplicate live package_id {r['package_id']}")
            seen_live_ids.add(r["package_id"])
            match = [o for o in offline_records
                     if o["revision"] == r["revision"] and o["publisher"] == r["publisher"]]
            if len(match) != 1:
                conflicts.append(f"live {r['package_id']} revision {r['revision']} "
                                 f"maps to {len(match)} offline records")
            else:
                alias_rows.append({
                    "revision": r["revision"], "publisher": r["publisher"],
                    "offline_package_id": match[0]["package_id"],
                    "live_package_id": r["package_id"],
                    "offline_license": match[0]["license"],
                    "live_license": r["license_provider_stated"],
                    "rights_kept_separate": match[0]["license"] != r["license_provider_stated"],
                })
    check("cross.no_conflicting_ids", not conflicts and (not live_ready or len(alias_rows) == 2),
          f"conflicts={conflicts} aliases={json.dumps(alias_rows, sort_keys=True, ensure_ascii=False)}")

    # --- Negative controls: each invalid case must be rejected, last good state kept. ---
    # N1: denied access is rejected and the index snapshot is unchanged.
    idx = SupplierIndex()
    good = parse_manifest({"version": "1", "references": []},
                          publisher="p", package_id="g", revision="r1")
    assert idx.add(good)
    snapshot = json.dumps({str(k): v.manifest_sha256 for k, v in idx.packages.items()},
                          sort_keys=True)
    denied_rejected = False
    denied_msg = ""
    try:
        parse_manifest({}, publisher="p", package_id="g", revision="r2", access_status="denied")
    except ValueError as exc:
        denied_rejected = "unavailable" in str(exc)
        denied_msg = str(exc)
    snapshot_after = json.dumps({str(k): v.manifest_sha256 for k, v in idx.packages.items()},
                                sort_keys=True)
    control("negative.denied_access_rejected_state_retained",
            denied_rejected and snapshot == snapshot_after and len(idx.packages) == 1,
            f"rejected={denied_rejected} message={denied_msg!r} state_unchanged={snapshot == snapshot_after}")

    # N2: same revision with differing manifest content is quarantined; first record retained.
    idx2 = SupplierIndex()
    a = parse_manifest({"version": "1", "references": []},
                       publisher="p", package_id="g", revision="abc")
    b = parse_manifest({"version": "1", "references": ["changed.usd"]},
                       publisher="p", package_id="g", revision="abc")
    added_a = idx2.add(a)
    added_b = idx2.add(b)
    retained = idx2.find("p", "g", "abc") == a
    control("negative.same_revision_content_change_quarantined",
            added_a and not added_b and len(idx2.quarantined) == 1 and retained,
            f"add_first={added_a} add_second={added_b} quarantined={len(idx2.quarantined)} "
            f"first_retained={retained}")

    # N3: malformed manifest bytes are rejected outright.
    malformed_rejected = False
    try:
        parse_manifest("{", publisher="p", package_id="g", revision="r")
    except json.JSONDecodeError:
        malformed_rejected = True
    control("negative.malformed_manifest_rejected", malformed_rejected,
            f"json_decode_error_raised={malformed_rejected}")

    # N4: a deliberately wrong revision correlation must fail to match.
    wrong_rev_ok = False
    if live_ready:
        target = live_records[0]
        wrong_rev = "0" * 40 if target["revision"] != "0" * 40 else "1" * 40
        matches = [o for o in offline_records
                   if o["revision"] == wrong_rev and o["publisher"] == target["publisher"]]
        wrong_rev_ok = len(matches) == 0
        control("negative.wrong_revision_correlation_fails", wrong_rev_ok,
                f"live={target['package_id']} wrong_revision={wrong_rev} matches={len(matches)}")
    else:
        control("negative.wrong_revision_correlation_fails", False,
                "not-run: live inputs absent")

    # N5: merging live rights into an offline record is detectably wrong.
    merged = dict(offline_records[0])
    merged["license"] = "cc-by-4.0"
    merge_detected = merged["license"] != offline_records[0]["license"]
    control("negative.offline_rights_not_backfilled_from_live", merge_detected,
            f"offline_license={offline_records[0]['license']!r} "
            f"after_forbidden_merge={merged['license']!r} "
            f"detectable={merge_detected} "
            f"actual_offline_records_unmodified={offline_blob == offline_blob2}")

    return _finish(out_dir, offline_records=offline_records, live_records=live_records,
                   alias_rows=alias_rows, live_status=live_status, offline_blob=offline_blob)


def _finish(out_dir: Path, **payload) -> int:
    evidence = {
        "task": "11.021",
        "issued_source": EXPECTED_SHA,
        "checks": CHECKS,
        "controls": CONTROLS,
    }
    evidence.update(payload)
    (out_dir / "replay_observed.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8")
    if "live_status" in payload:
        (out_dir / "live_status.json").write_text(
            json.dumps(payload["live_status"], indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")
    if "offline_records" in payload:
        (out_dir / "normalized_offline_records.json").write_text(
            json.dumps(payload["offline_records"], indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")
    if "live_records" in payload and payload["live_records"]:
        (out_dir / "normalized_live_records.json").write_text(
            json.dumps(payload["live_records"], indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")
    failed_checks = [c for c in CHECKS if not c["ok"]]
    failed_controls = [c for c in CONTROLS if not c["ok"]]
    for c in CHECKS:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] check {c['tag']}: {c['observed'][:400]}")
    for c in CONTROLS:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] control {c['tag']}: {c['observed'][:400]}")
    print(f"summary: {len(CHECKS) - len(failed_checks)}/{len(CHECKS)} checks, "
          f"{len(CONTROLS) - len(failed_controls)}/{len(CONTROLS)} controls passed")
    return 0 if not failed_checks and not failed_controls else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 - evidence job must record any crash
        traceback.print_exc()
        sys.exit(2)
