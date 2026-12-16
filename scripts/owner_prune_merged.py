#!/usr/bin/env python3
"""One-shot owner-authorized deletion of the exact merged refs in the dated manifest.
No unique commits, protected branches, open PR heads/bases, or main are modified.
Remote-only: does not modify any user's local files, branches or worktrees.
"""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "Enigmaticzain/szm_forge"
MANIFEST = "docs/development/branch-prune-approved-2026-12-16.json"
WORKFLOW = ".github/workflows/owner-prune-2026-12-16.yml"
PERMANENT = {"main", "master", "develop", "development"}
SEARCH = ["AGENTS.md", "README.md", "CONTRIBUTING.md", "CMakeLists.txt",
          "agent_plans", ".github", ".agents", ".claude", ".gemini", ".cursor",
          ".kiro", ".qoder", ".roo", "scripts", "docs", "src", "ai_service",
          "cad_service", "new ui", "desktop-ui", "webui", "apps", "services",
          "engine", ":(exclude)" + MANIFEST, ":(exclude)" + WORKFLOW,
          ":(exclude)docs/development/REPOSITORY_CONSOLIDATION.md",
          ":(exclude)scripts/owner_prune_merged.py"]

def run(*args, allowed=(0,)):
    p = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    if p.returncode not in allowed:
        raise RuntimeError(f"{args[0]} command failed ({p.returncode}): {p.stderr.strip()}")
    return p

def heads():
    return {ref.removeprefix("refs/heads/"): sha for sha, ref in
            (line.split("\t", 1) for line in run("git", "ls-remote", "--heads", "origin").stdout.splitlines())}

def pr_refs():
    rows = json.loads(run("gh", "pr", "list", "--repo", REPO, "--state", "open",
                          "--limit", "1000", "--json", "headRefName,baseRefName").stdout)
    if len(rows) >= 1000:
        raise RuntimeError("Open PR enumeration may be incomplete")
    return {r[k] for r in rows for k in ("headRefName", "baseRefName")}

# Reviewed historical provenance is not a live branch dependency. Only
# these exact report/table lines, the example in the workflow description,
# and the recorded assignment-001 base label may be disregarded.
HISTORICAL_REPORT_BRANCHES = {
    "arena/b542ccbc-szm-forge", "arena/bcaac371-szm-forge",
    "arena/bf7e9fb9-szm-forge", "arena/c4164d50-szm-forge",
    "arena/c5180c44-szm-forge", "arena/1e8bd304-szm-forge",
    "arena/9f419b37-szm-forge", "arena/56452ae9-szm-forge",
    "arena/4837937c-szm-forge", "recovery/plan-01-unified-project",
    "refactor/arch-cleanup",
}
def historical_reference(name, path, line):
    if path == "docs/reports/INTEGRATED_BASELINE_REPORT.md" and name in HISTORICAL_REPORT_BRANCHES:
        return line.startswith("|") or line.startswith("- Unpublished Codex Plan 01")
    if path == ".github/workflows/full-build-release.yml" and name == "arena/4837937c-szm-forge":
        return line.strip().startswith('description: "Optional second branch to merge')
    if path == "docs/reports/assignment-001/manifest.json" and name == "integration/forge-folder-layout":
        return line.strip().rstrip(",") == '"base": "integration/forge-folder-layout"'
    return False

def references(name, revs):
    for rev in revs:
        p = run("git", "grep", "-I", "-n", "-F", "-e", name, rev, "--", *SEARCH, allowed=(0,1))
        for match in p.stdout.splitlines():
            fields = match.split(":", 3)
            if len(fields) == 4 and historical_reference(name, fields[1], fields[3]):
                print("Historical provenance retained:", fields[1], name)
                continue
            return match
    return None

def main():
    if os.environ.get("GITHUB_REPOSITORY") != REPO or os.environ.get("GITHUB_ACTOR") != "Enigmaticzain":
        raise RuntimeError("Wrong repository or owner; refusing mutation")
    expected = os.environ["APPROVED_MAIN"]
    manifest = json.loads((ROOT / MANIFEST).read_text())
    if manifest["repository"] != REPO:
        raise RuntimeError("Wrong manifest repository")
    if run("git", "rev-parse", "HEAD").stdout.strip() != expected:
        raise RuntimeError("Checkout does not match approved event")
    snap = heads()
    if snap.get("main") != expected:
        raise RuntimeError("Main moved after approval")
    product = json.loads((ROOT / "agent_plans/record.json").read_text())["product"]
    if run("git", "cat-file", "-e", product + "^{commit}", allowed=(0,1,128)).returncode:
        run("git", "fetch", "--no-tags", "--depth=1", "origin", product)
    active = pr_refs()
    eligible = []
    for name, sha in manifest["branches"].items():
        if name in PERMANENT or name.startswith("release/") or name in active or snap.get(name) != sha:
            print("KEEP", name, "(active/permanent/moved/missing)"); continue
        # Compare the exact current main and exact approved branch tip.
        ahead = run("gh", "api", f"repos/{REPO}/compare/{expected}...{sha}", "--jq", ".ahead_by").stdout.strip()
        if ahead != "0":
            print("KEEP", name, "(not an ancestor of main)"); continue
        ref = references(name, [expected, product])
        if ref:
            print("KEEP", name, "(referenced:", ref + ")"); continue
        eligible.append((name, sha))
    print("Eligible:", len(eligible), "of", len(manifest["branches"]))
    for name, sha in eligible:
        print("DELETE", name, sha)
    if not eligible:
        print("No eligible branches."); return
    # Abort the whole batch on any remote or PR change during the audit.
    if heads() != snap or pr_refs() != active:
        raise RuntimeError("Remote branch or PR state changed during audit")
    opts = [f"--force-with-lease=refs/heads/{name}:{sha}" for name, sha in eligible]
    refs = [f":refs/heads/{name}" for name, sha in eligible]
    # Exact compare-and-delete leases, never a branch content force-update.
    p = run("git", "push", "--atomic", *opts, "origin", *refs)
    print(p.stderr.strip())
    after = heads()
    if any(name in after for name, sha in eligible):
        raise RuntimeError("Post-delete verification failed")
    print(f"VERIFIED remote branch count: {len(snap)} -> {len(after)}")
    print("No unique source history deleted; all removed heads were ancestors of main.")

if __name__ == "__main__":
    main()
