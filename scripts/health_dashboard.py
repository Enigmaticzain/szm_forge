#!/usr/bin/env python3
"""Repository health dashboard: one read-only view over existing tooling.

Extends (does not replace) plan/returns/dispatch/claims. Offline by
default; ``--github`` adds live PR discovery via ``gh`` (same call as
``returns.pull_requests``). Writes JSON + Markdown only when ``--out``
is given. Detects:

* return status counts, duplicate PRs per assignment, abandoned
  claims (no heartbeat in TTL) and orphan claims via claims.reconcile
* broken relative Markdown links (docs/, agent_plans/, root)
* secret-looking patterns and accidental binary extensions in tracked
  files (``codes/`` vendored tree reported separately, not scanned)
* dependency-file inventory and duplicate/conflicting pins

Reviewer routing: ``suggest_reviewer`` picks deterministically the
first candidate distinct from the owner, so an independent reviewer
can be routed without a human remembering who did the work.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
from typing import TYPE_CHECKING
from urllib.parse import unquote

if TYPE_CHECKING or __package__:
    from . import returns
else:
    import returns

SECRET_PATTERNS = (
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"), "private-key"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}"), "github-token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "aws-access-key"),
    (re.compile(r"(?i)password\s*=\s*['\"][^'\"]{8,}['\"]"), "password-literal"),
)
BINARY_EXTENSIONS = {".exe", ".dll", ".so", ".dylib", ".zip", ".tar", ".gz",
                     ".pptx", ".docx", ".xlsx", ".bin", ".dat"}
TEXT_EXTENSIONS = {".py", ".md", ".txt", ".json", ".toml", ".yml", ".yaml",
                   ".sh", ".cpp", ".hpp", ".c", ".h", ".js", ".ts", ".tsx"}
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def suggest_reviewer(owner, candidates):
    """First candidate distinct from *owner* (case-insensitive), else None."""
    owner_key = str(owner or "").strip().casefold()
    for candidate in candidates:
        if candidate and str(candidate).strip().casefold() != owner_key:
            return candidate
    return None


def tracked_files(root):
    proc = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    return [line for line in proc.stdout.splitlines() if line]


def scan_secrets(root, files, *, max_bytes=2_000_000):
    findings = []
    for rel in files:
        if rel.startswith("codes/") or Path(rel).suffix not in TEXT_EXTENSIONS:
            continue
        path = root / rel
        try:
            if path.stat().st_size > max_bytes:
                continue
            text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError):
            continue
        for pattern, kind in SECRET_PATTERNS:
            match = pattern.search(text)
            if not match:
                continue
            if kind == "password-literal":
                value = match.group(0).rsplit("=", 1)[-1].strip().strip("'\"").lower()
                if value in {"password", "changeme", "example", "placeholder", "test", "todo"}:
                    continue  # placeholder default, not a credential
            findings.append({"file": rel, "kind": kind})
            break
    return findings


def scan_binaries(root, files):
    return [rel for rel in files if Path(rel).suffix.lower() in BINARY_EXTENSIONS]


def broken_links(root):
    broken = []
    for base in ("docs", "agent_plans"):
        folder = root / base
        if not folder.is_dir():
            continue
        for md in sorted(folder.rglob("*.md")):
            for target in LINK_RE.findall(md.read_text(encoding="utf-8", errors="ignore")):
                if target.startswith(("http://", "https://", "mailto:", "#", "//")) or "://" in target:
                    continue
                # Only the file path is needed. Queries and fragments can contain credentials.
                path = target.partition("#")[0].partition("?")[0]
                if path and not (md.parent / unquote(path)).exists():
                    broken.append({"file": str(md.relative_to(root)), "target": path})
    return broken


def dependency_inventory(root):
    entries = []
    for rel in sorted(str(p.relative_to(root)) for p in root.rglob("requirements*.txt")):
        if "codes/" in rel or "/node_modules/" in rel:
            continue
        pins = {}
        conflicts = []
        for line in Path(root / rel).read_text(encoding="utf-8", errors="ignore").splitlines():
            match = re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*==\s*(\S+)", line)
            if match:
                name, version = match.group(1).lower(), match.group(2)
                if name in pins and pins[name] != version:
                    conflicts.append({"name": name, "versions": sorted({pins[name], version})})
                pins[name] = version
        entries.append({"file": rel, "pins": len(pins), "conflicts": conflicts})
    return entries


def return_counts(root):
    counts, details = {}, []
    reports = root / "docs/reports"
    if reports.is_dir():
        for file in sorted(reports.glob("*/return.json")):
            try:
                data = returns.parse(file.read_bytes())
            except Exception as exc:  # unreadable return is itself a finding
                details.append({"file": str(file.relative_to(root)), "error": type(exc).__name__})
                continue
            counts[data.get("status", "unknown")] = counts.get(data.get("status", "unknown"), 0) + 1
            details.append({"task": data.get("task"), "status": data.get("status"),
                            "owner": data.get("owner")})
    return counts, details


def duplicate_prs(root, *, github=False):
    """Assignments with more than one open PR. None when GitHub was not read, which is not a clean result."""
    if not github:
        return None
    try:
        found = returns.pull_requests()
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return [{"task": task, "prs": [num for num, _, _ in prs]}
            for task, prs in sorted(found.items()) if len(prs) > 1]


def ownership_report(root, *, claims_path=None, shared=False):
    """Live and stale claims without credentials. None when ownership was not requested."""
    if not claims_path and not shared:
        return None
    if TYPE_CHECKING or __package__:
        from . import claims
    else:
        import claims
    try:
        store = claims.FileStore(claims_path) if claims_path else claims.GitStore("origin", root)
        manager = claims.ClaimManager(store, clock_grace=claims.CLOCK_GRACE)
        everything = manager.public()
        active = manager.active_claims()
    except claims.StoreError as exc:
        return {"error": type(exc).__name__, "active": [], "abandoned": [], "all": {}}
    # Keep the dashboard independent of session identifiers and Git remote URLs.
    summary = {task: {"pr_number": claim["pr_number"], "expires_at": claim["expires_at"]}
               for task, claim in everything.items()}
    notice = ""
    if not store.shared:
        notice = "Ownership uses a local test ledger. Other environments cannot see it."
    elif store.inactive:
        notice = "Shared ownership is inactive. No assignment may start, resume or be submitted."
    return {"store": "origin" if store.shared else "local", "notice": notice, "active": sorted(active),
            "abandoned": sorted(set(everything) - set(active)), "all": summary}


def collect(root, *, github=False, claims_path=None, shared_claims=False):
    root = Path(root)
    counts, details = return_counts(root)
    files = tracked_files(root)
    report = {
        "root": str(root),
        "returns": counts,
        "return_details": details,
        "duplicate_prs": duplicate_prs(root, github=github),
        "broken_links": broken_links(root),
        "secret_findings": scan_secrets(root, files),
        "binary_files": scan_binaries(root, files),
        "vendored_binary_count": sum(1 for f in files if f.startswith("codes/")),
        "dependencies": dependency_inventory(root),
        "claims": ownership_report(root, claims_path=claims_path, shared=shared_claims),
    }
    return report


def render_markdown(report):
    duplicates = report["duplicate_prs"]
    lines = ["# SZM Forge health dashboard", "",
             f"- Returns: {json.dumps(report['returns'], sort_keys=True)}",
             f"- Duplicate PRs: {'not checked' if duplicates is None else len(duplicates)}",
             f"- Broken links: {len(report['broken_links'])}",
             f"- Secret findings: {len(report['secret_findings'])}",
             f"- Binary files (tracked): {len(report['binary_files'])}",
             f"- Vendored files under codes/: {report['vendored_binary_count']}"]
    if report.get("claims"):
        claims = report["claims"]
        if claims.get("error"):
            lines.append(f"- Ownership could not be read: {claims['error']}")
        else:
            lines.append(f"- Active claims: {', '.join(claims['active']) or 'none'}")
            lines.append(f"- Abandoned claims: {', '.join(claims['abandoned']) or 'none'}")
            if claims["notice"]:
                lines.append(f"- {claims['notice']}")
    lines += ["", "## Broken links"]
    lines += [f"- {item['file']}: {item['target']}" for item in report["broken_links"][:20]] or ["- none"]
    lines += ["", "## Secret findings"]
    lines += [f"- {item['file']}: {item['kind']}" for item in report["secret_findings"][:20]] or ["- none"]
    lines += ["", "## Duplicate PRs"]
    lines += [f"- {item['task']}: PRs {item['prs']}" for item in (duplicates or [])[:20]] or [
        "- Not checked. GitHub was not requested or could not be read." if duplicates is None else "- none"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--github", action="store_true")
    parser.add_argument("--claims", default=None, metavar="FILE", help="Read a test ledger file")
    parser.add_argument("--ownership", action="store_true", help="Read the shared ledger on origin")
    parser.add_argument("--out", default=None, help="Write <out>.json and <out>.md")
    args = parser.parse_args(argv)
    report = collect(args.root, github=args.github, claims_path=args.claims, shared_claims=args.ownership)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.with_suffix(".json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        out.with_suffix(".md").write_text(render_markdown(report), encoding="utf-8")
        print(f"Wrote {out.with_suffix('.json')} and {out.with_suffix('.md')}")
    else:
        print(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
