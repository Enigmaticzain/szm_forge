#!/usr/bin/env python3
"""First-party dependency diff for pull requests.

Flags *newly introduced* dependency risk instead of only scanning the final
state: a new package source, a new install script, a package from a namespace
under active supply-chain attack, or a newly unpinned requirement.

Runs offline against git objects (no registry calls, no package execution), so a
pull request cannot influence what it inspects.

Usage::

    python3 scripts/security/dependency_diff.py --base origin/main
    python3 scripts/security/dependency_diff.py --base origin/main --json diff.json --fail-on error
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = REPO_ROOT / "security" / "security-policy.json"
SEVERITY_ORDER = {"info": 0, "warning": 1, "error": 2}
MANIFEST_PATTERNS = (
    r"(^|/)package-lock\.json$",
    r"(^|/)package\.json$",
    r"(^|/)requirements[^/]*\.txt$",
    r"(^|/)requirements/[^/]+\.txt$",
    r"(^|/)CMakeLists\.txt$",
)
VENDOR_PREFIXES = ("codes/", "external/", "external-", "archive/", "node_modules/")


@dataclass
class Finding:
    rule: str
    severity: str
    path: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"rule": self.rule, "severity": self.severity, "path": self.path, "message": self.message}


@dataclass
class DiffReport:
    base: str
    head: str
    findings: list[Finding] = field(default_factory=list)
    files: list[str] = field(default_factory=list)

    def add(self, rule: str, severity: str, path: str, message: str) -> None:
        self.findings.append(Finding(rule, severity, path, message))

    def worst(self) -> str:
        if not self.findings:
            return "none"
        return max((f.severity for f in self.findings), key=lambda s: SEVERITY_ORDER[s])

    def as_dict(self) -> dict[str, Any]:
        return {
            "base": self.base,
            "head": self.head,
            "files": self.files,
            "summary": {
                "errors": sum(1 for f in self.findings if f.severity == "error"),
                "warnings": sum(1 for f in self.findings if f.severity == "warning"),
                "worst": self.worst(),
            },
            "findings": [f.as_dict() for f in self.findings],
        }


def _git(*args: str, cwd: Path = REPO_ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=check)


def _show(ref: str, path: str, cwd: Path) -> str | None:
    result = _git("show", f"{ref}:{path}", cwd=cwd, check=False)
    return result.stdout if result.returncode == 0 else None


def changed_manifests(base: str, head: str = "HEAD", cwd: Path = REPO_ROOT) -> list[str]:
    result = _git("diff", "--name-only", f"{base}...{head}", cwd=cwd, check=False)
    if result.returncode != 0:
        result = _git("diff", "--name-only", base, head, cwd=cwd, check=False)
    if result.returncode != 0:
        raise SystemExit(f"cannot diff {base}...{head}: {result.stderr.strip()}")
    paths = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return [p for p in paths
            if not p.startswith(VENDOR_PREFIXES)
            and any(re.search(pattern, p) for pattern in MANIFEST_PATTERNS)]


def _lock_packages(text: str | None) -> dict[str, dict[str, Any]]:
    if not text:
        return {}
    try:
        lock = json.loads(text)
    except json.JSONDecodeError:
        return {}
    packages = lock.get("packages")
    if isinstance(packages, dict):
        return {str(k): v for k, v in packages.items() if isinstance(v, dict)}
    dependencies = lock.get("dependencies")
    if isinstance(dependencies, dict):  # lockfileVersion 1
        return {f"node_modules/{k}": v for k, v in dependencies.items() if isinstance(v, dict)}
    return {}


def _name_of(path_key: str, meta: dict[str, Any]) -> str:
    return str(meta.get("name") or path_key.split("node_modules/")[-1])


def diff_lockfile(report: DiffReport, path: str, before: str | None, after: str | None,
                  policy: dict[str, Any]) -> None:
    trusted = tuple(policy.get("trusted_npm_registries", ["https://registry.npmjs.org/"]))
    allow = policy.get("dependency_lifecycle_allowlist", {})
    intel = policy.get("shai_hulud", {})
    affected_versions = {tuple(pair) for pair in intel.get("affected_versions", [])}
    affected_namespaces = tuple(intel.get("affected_namespaces", []))
    watch_namespaces = tuple(intel.get("watch_namespaces", []))

    old = _lock_packages(before)
    new = _lock_packages(after)
    added_keys = sorted(set(new) - set(old))
    for key in added_keys:
        meta = new[key]
        name = _name_of(key, meta)
        version = str(meta.get("version", ""))
        resolved = str(meta.get("resolved", "") or "")
        report.add("ADD-INFO", "info", path, f"added {name}@{version}")
        if resolved and not any(resolved.startswith(prefix) for prefix in trusted):
            report.add("ADD001", "error", path,
                       f"new dependency {name}@{version} resolves outside the trusted registry: {resolved[:100]}")
        if not resolved and not meta.get("link"):
            report.add("ADD006", "warning", path,
                       f"new dependency {name}@{version} has no resolved source in the lockfile")
        if meta.get("hasInstallScript") and name not in allow:
            report.add("ADD002", "error", path,
                       f"new dependency {name}@{version} runs an install script and is not on the reviewed "
                       "lifecycle allowlist")
        if (name, version) in affected_versions:
            report.add("ADD003", "error", path,
                       f"new dependency {name}@{version} matches a known compromised version")
        elif name.startswith(affected_namespaces):
            report.add("ADD003", "error", path, f"new dependency {name}@{version} is from a compromised namespace")
        elif name.startswith(watch_namespaces):
            report.add("ADD007", "warning", path,
                       f"new dependency {name}@{version} is from a namespace under active watch")

    for key in sorted(set(old) - set(new)):
        meta = old[key]
        report.add("ADD-INFO", "info", path, f"removed {_name_of(key, meta)}@{meta.get('version', '')}")

    for key in sorted(set(old) & set(new)):
        before_meta, after_meta = old[key], new[key]
        if str(before_meta.get("integrity", "")) and not str(after_meta.get("integrity", "")):
            report.add("ADD004", "error", path,
                       f"integrity metadata was dropped for {_name_of(key, after_meta)}")
        if str(before_meta.get("resolved", "")) != str(after_meta.get("resolved", "")) and after_meta.get("resolved"):
            report.add("ADD005", "warning", path,
                       f"resolution source changed for {_name_of(key, after_meta)}: "
                       f"{before_meta.get('resolved', '')[:60]} -> {str(after_meta.get('resolved'))[:60]}")


def diff_package_json(report: DiffReport, path: str, before: str | None, after: str | None) -> None:
    def parse(text: str | None) -> dict[str, Any]:
        if not text:
            return {}
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {}

    old, new = parse(before), parse(after)
    for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        old_section = old.get(section) or {}
        new_section = new.get(section) or {}
        if not isinstance(new_section, dict):
            continue
        for name, spec in new_section.items():
            if name in old_section:
                continue
            report.add("ADD-INFO", "info", path, f"declared {section}.{name} = {spec}")
            if isinstance(spec, str) and re.match(r"^(https?:|git(?:\+|@|:)|file:|link:|portal:)", spec):
                report.add("ADD008", "error", path,
                           f"new dependency {name} is declared from a non-registry source: {spec[:80]}")
    scripts = new.get("scripts") or {}
    old_scripts = old.get("scripts") or {}
    for hook in ("preinstall", "install", "postinstall", "prepare"):
        if isinstance(scripts, dict) and scripts.get(hook) and scripts.get(hook) != old_scripts.get(hook):
            report.add("ADD009", "error", path,
                       f"package-level {hook} script was added or changed: {str(scripts[hook])[:120]}")


def diff_requirements(report: DiffReport, path: str, before: str | None, after: str | None,
                      policy: dict[str, Any]) -> None:
    trusted = [t.rstrip("/") for t in policy.get("trusted_pypi_indexes", ["https://pypi.org/simple"])]

    def lines(text: str | None) -> list[str]:
        return [ln.split("#", 1)[0].strip() for ln in (text or "").splitlines() if ln.split("#", 1)[0].strip()]

    old_lines, new_lines = lines(before), lines(after)
    for line in new_lines:
        if line in old_lines:
            continue
        lowered = line.lower()
        if any(marker in lowered for marker in ("--extra-index-url", "--index-url", "--trusted-host")):
            if not any(token in lowered for token in trusted):
                report.add("ADD010", "error", path, f"new untrusted package index: {line[:100]}")
            else:
                report.add("ADD-INFO", "info", path, f"index line added: {line[:100]}")
        elif re.match(r"^(-e|--editable)\b", lowered) or re.match(r"^[A-Za-z0-9_.\-\[\]]+\s*@\s*(https?|git|file)", line):
            report.add("ADD011", "error", path, f"new URL/VCS dependency: {line[:100]}")
        elif line.startswith(("git+", "http://", "https://", "file:")):
            report.add("ADD011", "error", path, f"new URL dependency: {line[:100]}")
        elif not line.startswith("-"):
            report.add("ADD-INFO", "info", path, f"requirement added: {line[:100]}")
            if "==" not in line:
                report.add("ADD012", "warning", path, f"new requirement is not exactly pinned: {line[:100]}")


def build_report(base: str, head: str = "HEAD", cwd: Path = REPO_ROOT,
                 policy: dict[str, Any] | None = None) -> DiffReport:
    policy = policy or json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    report = DiffReport(base=base, head=head)
    files = changed_manifests(base, head, cwd)
    report.files = files
    for path in files:
        base_name = posixpath.basename(path)
        before = _show(base, path, cwd)
        after = _show(head, path, cwd)
        if base_name == "package-lock.json":
            diff_lockfile(report, path, before, after, policy)
        elif base_name == "package.json":
            diff_package_json(report, path, before, after)
        elif base_name.startswith("requirements") or "/requirements/" in path:
            diff_requirements(report, path, before, after, policy)
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diff dependency risk introduced by a branch")
    parser.add_argument("--base", required=True, help="base ref, e.g. origin/main")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--repo", default=str(REPO_ROOT))
    parser.add_argument("--json", dest="json_out")
    parser.add_argument("--fail-on", choices=["error", "warning", "none"], default="error")
    args = parser.parse_args(argv)

    report = build_report(args.base, args.head, Path(args.repo))
    payload = report.as_dict()
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    for finding in report.findings:
        if finding.severity == "info":
            continue
        print(f"{finding.severity.upper():7s} {finding.rule:8s} {finding.path}: {finding.message}")
    errors = payload["summary"]["errors"]
    warnings = payload["summary"]["warnings"]
    print(f"\ndependency diff {args.base}...{args.head}: {len(report.files)} manifest(s) changed, "
          f"{errors} error(s), {warnings} warning(s)")
    threshold = {"error": 2, "warning": 1, "none": 99}[args.fail_on]
    worst = SEVERITY_ORDER.get(report.worst(), 0)
    return 1 if worst >= threshold else 0


if __name__ == "__main__":
    raise SystemExit(main())
