#!/usr/bin/env python3
"""Model and dataset acquisition gate.

Every external AI asset must be described by an entry in ``security/models/``
before it may be loaded by SZM tooling. This script verifies a downloaded asset
against that entry without importing, executing or de-serialising it.

Entry schema (``security/models/<name>.json``)::

    {
      "id": "sentence-transformers/all-MiniLM-L6-v2",
      "source": "huggingface",
      "revision": "<40-hex commit sha>",
      "license": "apache-2.0",
      "format": "safetensors",
      "files": [{"path": "model.safetensors", "sha256": "...", "bytes": 90361056}],
      "permission_class": "read-only-inference",
      "trust_remote_code": false,
      "review": {"status": "approved", "owner": "@Enigmaticzain", "reviewed_on": "2026-12-27"}
    }

Usage::

    python3 scripts/security/model_registry.py verify security/models/minilm.json /downloads/minilm-l6
    python3 scripts/security/model_registry.py seal security/models/minilm.json /downloads/minilm-l6
    python3 scripts/security/model_registry.py list
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

import szm_security as sec  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_DIR = REPO_ROOT / "security" / "models"
POLICY_PATH = REPO_ROOT / "security" / "security-policy.json"
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_FIELDS = (
    "id", "source", "revision", "license", "format", "files", "permission_class",
    "trust_remote_code", "review",
)
PERMISSION_CLASSES = {"read-only-inference", "local-fine-tune", "evaluation-only"}


def load_policy() -> dict[str, Any]:
    return json.loads(POLICY_PATH.read_text(encoding="utf-8"))


def check_entry(entry: dict[str, Any], policy: dict[str, Any] | None = None) -> list[str]:
    """Return structural problems with a registry entry (no file access)."""
    policy = policy or load_policy()
    model_policy = policy.get("model_loading", {})
    problems: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in entry:
            problems.append(f"missing required field {field!r}")
    revision = str(entry.get("revision", ""))
    if revision and not COMMIT_SHA_RE.match(revision):
        problems.append("revision must be an immutable 40-character commit SHA, not a branch or tag")
    if entry.get("trust_remote_code") is not False:
        problems.append("trust_remote_code must be false; custom model code needs an owner-approved exception")
    if entry.get("permission_class") and entry["permission_class"] not in PERMISSION_CLASSES:
        problems.append(f"permission_class must be one of {sorted(PERMISSION_CLASSES)}")
    if not entry.get("license"):
        problems.append("license is required; unlicensed assets may not be promoted")
    review = entry.get("review") or {}
    if not isinstance(review, dict) or review.get("status") not in {"approved", "pending", "rejected"}:
        problems.append("review.status must be approved/pending/rejected")
    elif review.get("status") == "approved" and not review.get("owner"):
        problems.append("approved entries must record the reviewing owner")
    fmt = str(entry.get("format", "")).lower().lstrip(".")
    if fmt and fmt in {s.lstrip(".") for s in model_policy.get("rejected_formats", [])}:
        problems.append(f"format {fmt!r} is an unsafe serialisation format; use a data-only format")
    files = entry.get("files")
    if not isinstance(files, list) or not files:
        problems.append("files must list every expected artefact with sha256 and size")
    else:
        for item in files:
            if not isinstance(item, dict) or not SHA256_RE.match(str(item.get("sha256", ""))):
                problems.append(f"file entry needs a 64-character sha256: {item!r}")
            elif not isinstance(item.get("bytes"), int):
                problems.append(f"file entry needs a byte size: {item!r}")
    return problems


def verify_asset(entry: dict[str, Any], asset_dir: str | Path,
                 policy: dict[str, Any] | None = None) -> list[str]:
    """Verify a downloaded asset directory against a registry entry."""
    policy = policy or load_policy()
    problems = check_entry(entry, policy)
    root = Path(asset_dir)
    if not root.is_dir():
        problems.append(f"asset directory does not exist: {root}")
        return problems
    expected = {str(item.get("path")): item for item in entry.get("files", []) if isinstance(item, dict)}
    limits = sec.Limits.from_policy(policy)
    seen: set[str] = set()
    for relative, item in expected.items():
        ok, normalised = sec.safe_relative_path(relative)
        if not ok:
            problems.append(f"registry entry contains an unsafe path: {relative!r}")
            continue
        target = root / normalised
        if not target.is_file():
            problems.append(f"missing asset file: {relative}")
            continue
        seen.add(normalised)
        digest = sec.sha256_file(target)
        if digest != item.get("sha256"):
            problems.append(f"digest mismatch: {relative}")
        if target.stat().st_size != item.get("bytes"):
            problems.append(f"size mismatch: {relative}")
        inspection = sec.inspect_model_file(target, limits)
        if inspection.verdict == "rejected":
            problems.extend(f"{relative}: {finding['message']}" for finding in inspection.findings
                            if finding["severity"] == "error")
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            relative = path.relative_to(root).as_posix()
            if relative not in expected:
                problems.append(f"unexpected file in asset directory: {relative}")
    return problems


def seal_entry(entry: dict[str, Any], asset_dir: str | Path) -> dict[str, Any]:
    """Fill ``files`` from the downloaded asset (hashing only, no execution)."""
    root = Path(asset_dir)
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            files.append({
                "path": path.relative_to(root).as_posix(),
                "sha256": sec.sha256_file(path),
                "bytes": path.stat().st_size,
            })
    sealed = dict(entry)
    sealed["files"] = files
    return sealed


def list_entries(registry: Path = REGISTRY_DIR) -> list[dict[str, Any]]:
    entries = []
    if not registry.is_dir():
        return entries
    for path in sorted(registry.glob("*.json")):
        if path.name in {"template.json"}:
            continue
        try:
            entries.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError as exc:
            entries.append({"id": path.name, "error": f"invalid JSON: {exc}"})
    return entries


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SZM AI asset acquisition gate")
    sub = parser.add_subparsers(dest="command", required=True)

    verify = sub.add_parser("verify", help="verify a downloaded asset against its registry entry")
    verify.add_argument("entry")
    verify.add_argument("asset_dir")

    seal = sub.add_parser("seal", help="write sha256/size for a downloaded asset into its entry")
    seal.add_argument("entry")
    seal.add_argument("asset_dir")
    seal.add_argument("--write", action="store_true", help="update the entry file in place")

    sub.add_parser("list", help="list registered assets and their review status")

    args = parser.parse_args(argv)
    if args.command == "list":
        for entry in list_entries():
            review = (entry.get("review") or {}).get("status", "unreviewed")
            print(f"{entry.get('id', '?'):60s} {review:10s} trust_remote_code={entry.get('trust_remote_code')}")
        return 0

    entry_path = Path(args.entry)
    entry = json.loads(entry_path.read_text(encoding="utf-8"))
    if args.command == "seal":
        sealed = seal_entry(entry, args.asset_dir)
        payload = json.dumps(sealed, indent=2) + "\n"
        if args.write:
            entry_path.write_text(payload, encoding="utf-8")
            print(f"sealed {len(sealed['files'])} file(s) into {entry_path}")
        else:
            print(payload)
        return 0

    problems = verify_asset(entry, args.asset_dir)
    for problem in problems:
        print(f"REJECT: {problem}", file=sys.stderr)
    if not problems:
        print(f"ACCEPT: {entry.get('id')} matches {len(entry.get('files', []))} sealed file(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
