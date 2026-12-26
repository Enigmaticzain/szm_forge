#!/usr/bin/env python3
"""11.019 report-only replay: asset dependency permissions.

Replays the denied/approved package fixtures from
``tests/fixtures/asset_permissions`` against ``ai_service.assets.permissions``:

1. Denied (unknown texture) and approved (owned texture) fixtures,
   for export and redistribution separately.
2. Each nested dependency is changed in a temporary directory, its
   SHA-256 digest is recomputed from the mutated bytes, the manifest
   copy is updated, and export/redistribution decisions are reconfirmed.
3. Cached-approval invalidation is checked for root-byte mismatch,
   root-sha mismatch, and each nested-dependency change.
4. Negative controls: naive model-only check, invalid action,
   malformed packaging input, unknown/invalid rights values.
5. Cache records are written to a temp file and re-checked in a fresh
   child process (reopen elsewhere).

The script never writes to the repository fixtures. All mutations are
in-memory manifest copies plus files under a TemporaryDirectory.

Usage:
    python3 -B docs/reports/11.019/replay.py [--root REPO_ROOT]

Exit code 0 means every acceptance case behaved as required.
Exit code 1 means at least one FAIL/DEFECT line was printed (the
nested-dependency cache-binding defect on the unpatched product).

If the product under test provides ``dependency_tree_digest``
(proposed fix in ``proposed-fix.patch``), cache records built by this
script include it and the nested cache cases are expected to pass.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RESULTS: list[str] = []


def _record(status: str, label: str, detail: str = "") -> None:
    RESULTS.append(status)
    suffix = f" :: {detail}" if detail else ""
    print(f"{status} {label}{suffix}", flush=True)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument("--child", default=None, help="internal: re-check a saved cache record")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    sys.path.insert(0, str(root))

    from ai_service.assets.permissions import (  # noqa: E402
        build_notice_bundle,
        check_cached_approval,
        compute_effective_permissions,
        evaluate_bundle,
        read_packaging_manifest,
        verify_content_hash,
    )

    try:
        from ai_service.assets.permissions import dependency_tree_digest
    except ImportError:  # unpatched product
        dependency_tree_digest = None  # type: ignore[assignment]

    if args.child:
        saved = json.loads(Path(args.child).read_text(encoding="utf-8"))
        outcome = check_cached_approval(saved["cached"], saved["asset"])
        print(f"CHILD valid={str(outcome['valid']).lower()} reason={outcome['reason']}")
        return 0

    fixture_dir = root / "tests" / "fixtures" / "asset_permissions"
    print(f"ROOT {root}")
    import ai_service.assets.permissions as perm

    print(f"MODULE {Path(perm.__file__).resolve()}")
    print(f"PATCHED {'yes' if dependency_tree_digest else 'no'}")

    def load(name: str) -> dict:
        return json.loads((fixture_dir / name).read_text(encoding="utf-8"))

    def digest_of(name: str) -> str:
        return _sha((fixture_dir / name).read_bytes())

    def make_cache(asset: dict) -> dict:
        cache = {
            "package_id": asset.get("package_id"),
            "revision": asset.get("revision"),
            "sha256": asset.get("sha256"),
            "decision": "allowed",
        }
        if dependency_tree_digest is not None:
            cache["dependencies_sha256"] = dependency_tree_digest(asset)
        return cache

    def all_deps(asset: dict, prefix: str = "") -> list[tuple[str, dict]]:
        found = []
        for dep in asset.get("dependencies", []) or []:
            path = f"{prefix}/{dep.get('path', '')}" if prefix else str(dep.get("path", ""))
            found.append((path, dep))
            found.extend(all_deps(dep, path))
        return found

    approved = load("approved_owned_model.json")
    blocked = load("blocked_unknown_texture_model.json")
    divergent = load("registry_divergent_model.json")

    # ── A. Fixture integrity: manifest digests match real bytes ──────────
    for name, manifest_sha in (
        ("owned_model.usda", approved["sha256"]),
        ("owned_texture.txt", approved["dependencies"][0]["sha256"]),
        ("unknown_texture.txt", blocked["dependencies"][0]["sha256"]),
    ):
        actual = digest_of(name)
        ok = actual == manifest_sha
        _record("PASS" if ok else "FAIL", f"A fixture digest {name}", f"manifest={manifest_sha} actual={actual}")

    # ── B. Denied fixture: unknown texture cannot bundle ─────────────────
    for action in ("view", "modify", "export", "redistribute", "train"):
        d = evaluate_bundle(blocked, action)
        ok = d["bundleable"] is False and d["effective"] == "unknown"
        _record("PASS" if ok else "FAIL", f"B blocked_unknown {action}", f"bundleable={d['bundleable']} effective={d['effective']}")
    d = evaluate_bundle(blocked, "export")
    refs = [r["path"] for r in d["references"]]
    _record("PASS" if "unknown_texture.txt" in refs else "FAIL", "B unknown reference retained", f"references={refs}")
    _record(
        "PASS" if any(r["source"] == "dependency" for r in d["all_reasons"]) else "FAIL",
        "B reason names dependency source",
        f"reasons={[(r['action'], r['source'], r['path']) for r in d['all_reasons'] if r['action'] == 'export']}",
    )

    # ── C. Approved fixture: owned texture bundles for every action ──────
    for action in ("view", "modify", "export", "redistribute"):
        d = evaluate_bundle(approved, action)
        ok = d["bundleable"] is True and d["effective"] == "allowed"
        _record("PASS" if ok else "FAIL", f"C approved_owned {action}", f"bundleable={d['bundleable']} effective={d['effective']}")

    # ── D. Replacement updates decision and notices; bundles deterministic
    bundle_blocked = build_notice_bundle(blocked)
    bundle_approved = build_notice_bundle(approved)
    _record(
        "PASS" if bundle_blocked["decisions"]["export"]["bundleable"] is False
        and bundle_approved["decisions"]["export"]["bundleable"] is True
        and bundle_blocked["decisions"]["redistribute"]["bundleable"] is False
        and bundle_approved["decisions"]["redistribute"]["bundleable"] is True
        else "FAIL",
        "D replacement flips export/redistribution decisions",
    )
    _record(
        "PASS" if bundle_blocked["notices"] != bundle_approved["notices"] else "FAIL",
        "D replacement updates notices",
        f"blocked_notices={bundle_blocked['notices']}",
    )
    _record(
        "PASS" if [r["path"] for r in bundle_approved["references"]] == ["owned_texture.txt"] else "FAIL",
        "D replacement updates references",
    )
    again = build_notice_bundle(copy.deepcopy(blocked))
    _record(
        "PASS" if json.dumps(again, sort_keys=True) == json.dumps(bundle_blocked, sort_keys=True) else "FAIL",
        "D notice bundle deterministic",
    )

    # ── E. Deliberately wrong control: model-only check would allow ──────
    naive = blocked["model_rights"]["export"]
    correct = evaluate_bundle(blocked, "export")
    _record(
        "PASS" if naive == "allowed" and correct["bundleable"] is False else "FAIL",
        "E negative control naive model-only check catches defect",
        f"naive_model_only={naive} dependency_aware_bundleable={correct['bundleable']}",
    )

    # ── F. Registry vs model rights stay per-action ──────────────────────
    comp = compute_effective_permissions(divergent)
    _record(
        "PASS" if comp["effective"]["redistribute"] == "denied" and comp["effective"]["train"] == "unknown"
        and comp["effective"]["view"] == "allowed" else "FAIL",
        "F registry/model rights distinguished",
        f"effective={comp['effective']}",
    )
    _record(
        "PASS" if evaluate_bundle(divergent, "view")["bundleable"] is True
        and evaluate_bundle(divergent, "redistribute")["bundleable"] is False else "FAIL",
        "F per-action bundling differs",
    )

    # ── G. Provider packaging parser (synthetic fixture only) ────────────
    parsed = read_packaging_manifest((fixture_dir / "provider_packaging.json").read_bytes())
    _record(
        "PASS" if parsed["package_id"] == "consumable_bearing_ball_a01"
        and parsed["rights"]["redistribute"] == "denied"
        and parsed["rights"]["export"] == "unknown" else "FAIL",
        "G provider_packaging parsed as synthetic offline record",
        f"package={parsed['package_id']} revision={parsed['revision']} rights={parsed['rights']}",
    )
    _record(
        "PASS" if parsed["raw"]["dependencies"][0]["sha256"] == "0" * 64 else "FAIL",
        "G provider dependency digest is the synthetic zero placeholder (no real payload claimed)",
    )

    # ── H. Root hash mismatch invalidates cached approval ────────────────
    cache = make_cache(approved)
    ok = check_cached_approval(cache, approved)
    _record("PASS" if ok["valid"] is True else "FAIL", "H unchanged root cache valid", f"reason={ok['reason']}")
    tampered = (fixture_dir / "owned_model.usda").read_bytes() + b"\n# tampered\n"
    bad = check_cached_approval(cache, approved, actual_bytes=tampered)
    _record(
        "PASS" if bad["valid"] is False and "hash mismatch" in bad["reason"] else "FAIL",
        "H tampered root bytes invalidate cache",
        f"valid={bad['valid']} reason={bad['reason']}",
    )
    asset2 = copy.deepcopy(approved)
    asset2["sha256"] = "0" * 64
    bad2 = check_cached_approval(cache, asset2)
    _record(
        "PASS" if bad2["valid"] is False and "hash mismatch" in bad2["reason"] else "FAIL",
        "H changed root sha invalidates cache",
        f"valid={bad2['valid']} reason={bad2['reason']}",
    )

    # ── I. Change each nested dependency, recompute digest, reconfirm ────
    print(f"DEPS approved={[p for p, _ in all_deps(approved)]} blocked={[p for p, _ in all_deps(blocked)]}")
    mutated_texture = (fixture_dir / "owned_texture.txt").read_bytes() + b"v2\n"
    unknown_bytes = (fixture_dir / "unknown_texture.txt").read_bytes()

    with tempfile.TemporaryDirectory(prefix="szm-11-019-") as tmp:
        # I1: depth-1 dependency bytes change, digest recomputed, rights kept allowed.
        tmp_file = Path(tmp) / "owned_texture.txt"
        tmp_file.write_bytes(mutated_texture)
        recomputed = _sha(tmp_file.read_bytes())
        m1 = copy.deepcopy(approved)
        m1["dependencies"][0]["sha256"] = recomputed
        e1 = evaluate_bundle(m1, "export")
        r1 = evaluate_bundle(m1, "redistribute")
        _record(
            "PASS" if e1["bundleable"] is True and r1["bundleable"] is True
            and e1["references"][0]["sha256"] == recomputed else "FAIL",
            "I1 dep bytes changed + digest recomputed: export/redistribute follow (allowed) rights",
            f"old={approved['dependencies'][0]['sha256']} new={recomputed} export={e1['bundleable']} redistribute={r1['bundleable']}",
        )
        c1 = check_cached_approval(cache, m1)
        _record(
            "PASS" if c1["valid"] is False else "DEFECT",
            "I1 dep-only digest change invalidates cached approval",
            f"valid={c1['valid']} reason={c1['reason']}",
        )

        # I2: nested-of-nested dependency added (real unknown_texture bytes + recomputed digest).
        m2 = copy.deepcopy(approved)
        m2["dependencies"][0]["dependencies"] = [{
            "path": "unknown_texture.txt",
            "kind": "texture",
            "owner": "unknown",
            "revision": "unknown",
            "evidence": "tests/fixtures/asset_permissions/unknown_texture.txt",
            "sha256": _sha(unknown_bytes),
            "rights": {a: "unknown" for a in ("view", "modify", "export", "redistribute", "train")},
        }]
        e2 = evaluate_bundle(m2, "export")
        r2 = evaluate_bundle(m2, "redistribute")
        paths2 = [r["path"] for r in e2["references"]]
        _record(
            "PASS" if e2["bundleable"] is False and e2["effective"] == "unknown"
            and r2["bundleable"] is False and "unknown_texture.txt" in paths2 else "FAIL",
            "I2 nested unknown dependency blocks export/redistribute, reference retained",
            f"export={e2['effective']}/{e2['bundleable']} redistribute={r2['effective']}/{r2['bundleable']} references={paths2}",
        )
        c2 = check_cached_approval(cache, m2)
        _record(
            "PASS" if c2["valid"] is False else "DEFECT",
            "I2 added nested dependency invalidates cached approval",
            f"valid={c2['valid']} reason={c2['reason']}",
        )

        # I3: approved texture replaced by unknown-rights texture (real bytes, recomputed digest).
        m3 = copy.deepcopy(approved)
        dep3 = m3["dependencies"][0]
        dep3.update({
            "path": "unknown_texture.txt",
            "owner": "unknown",
            "revision": "unknown",
            "evidence": "tests/fixtures/asset_permissions/unknown_texture.txt",
            "sha256": _sha(unknown_bytes),
            "rights": {a: "unknown" for a in ("view", "modify", "export", "redistribute", "train")},
        })
        e3 = evaluate_bundle(m3, "export")
        r3 = evaluate_bundle(m3, "redistribute")
        _record(
            "PASS" if e3["bundleable"] is False and r3["bundleable"] is False else "FAIL",
            "I3 replacement with unknown texture blocks export/redistribute",
            f"export={e3['effective']}/{e3['bundleable']} redistribute={r3['effective']}/{r3['bundleable']}",
        )
        c3 = check_cached_approval(cache, m3)
        _record(
            "PASS" if c3["valid"] is False else "DEFECT",
            "I3 replaced dependency invalidates cached approval",
            f"valid={c3['valid']} reason={c3['reason']}",
        )

        # I4 (observation): bytes changed but manifest digest NOT recomputed.
        stale_ok = verify_content_hash(approved["dependencies"][0]["sha256"], mutated_texture)
        e4 = evaluate_bundle(approved, "export")
        print(
            f"OBSERVATION I4 stale manifest digest: verify_content_hash(mutated_bytes)={stale_ok} "
            f"evaluate_bundle alone (no bytes supplied) bundleable={e4['bundleable']} "
            "evaluate_bundle is a manifest evaluator; byte checking is verify_content_hash/check_cached_approval(actual_bytes)"
        )

        # ── J. Reopen cache record in a fresh process ────────────────────
        saved = Path(tmp) / "cache-record.json"
        saved.write_text(json.dumps({"cached": cache, "asset": m1}), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--root", str(root), "--child", str(saved)],
            capture_output=True, text=True, check=False,
        )
        child_line = [ln for ln in proc.stdout.splitlines() if ln.startswith("CHILD")]
        expected_valid = "false" if dependency_tree_digest is not None else "true"
        _record(
            "PASS" if child_line and f"valid={expected_valid}" in child_line[0] else "FAIL",
            "J cache record reopened in fresh process gives same verdict",
            f"child={child_line} parent_valid={c1['valid']}",
        )

    # ── K. Unknown is never inferred as allowed (C3 controls) ────────────
    m_missing = copy.deepcopy(approved)
    del m_missing["dependencies"][0]["rights"]
    _record(
        "PASS" if evaluate_bundle(m_missing, "export")["effective"] == "unknown"
        and evaluate_bundle(m_missing, "export")["bundleable"] is False else "FAIL",
        "K missing dependency rights stay unknown",
    )
    m_bogus = copy.deepcopy(approved)
    m_bogus["dependencies"][0]["rights"]["export"] = "yes"
    _record(
        "PASS" if evaluate_bundle(m_bogus, "export")["effective"] == "unknown" else "FAIL",
        "K invalid rights value coerced to unknown, never allowed",
        f"effective={evaluate_bundle(m_bogus, 'export')['effective']}",
    )
    m_badsha = copy.deepcopy(approved)
    m_badsha["dependencies"][0]["sha256"] = "REPLACE_WITH_64_LOWERCASE_HEX"
    comp_bad = compute_effective_permissions(m_badsha)
    print(
        f"OBSERVATION K2 malformed dependency sha256: diagnostics={comp_bad['diagnostics']} "
        f"effective_export={comp_bad['effective']['export']} bundleable={evaluate_bundle(m_badsha, 'export')['bundleable']} "
        "(diagnostic recorded; rights-based decision unchanged)"
    )

    # ── L. Invalid inputs rejected, last good state untouched ────────────
    try:
        evaluate_bundle(approved, "delete")
        _record("FAIL", "L invalid action rejected")
    except ValueError as exc:
        _record("PASS", "L invalid action rejected", f"ValueError: {exc}")
    try:
        read_packaging_manifest(b"not json")
        _record("FAIL", "L malformed packaging rejected")
    except ValueError as exc:
        _record("PASS", "L malformed packaging rejected", f"ValueError: {exc}")
    _record(
        "PASS" if evaluate_bundle(approved, "export")["bundleable"] is True else "FAIL",
        "L last good approved fixture still bundles after rejected inputs",
    )

    fails = RESULTS.count("FAIL")
    defects = RESULTS.count("DEFECT")
    passes = RESULTS.count("PASS")
    print(f"SUMMARY pass={passes} fail={fails} defect={defects} total={len(RESULTS)}")
    return 1 if (fails or defects) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
