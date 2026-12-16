#!/usr/bin/env python3
"""Print local Git metadata and a truthful handoff; no file bodies, network or writes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

def git(*args, cwd=None, optional=False):
    result = subprocess.run(["git", "--no-optional-locks", *args], cwd=cwd,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    if result.returncode:
        if optional:
            return None
        raise subprocess.CalledProcessError(result.returncode, "git")
    return result.stdout.decode("utf-8", errors="backslashreplace").rstrip("\n")

def show_paths(title, lines):
    print("\n" + title)
    for line in lines.splitlines() if lines else ["(clean)"]:
        print("    " + line)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True, help="Single-plan job ID or approved maintenance ID")
    parser.add_argument("--base", help="Exact approved base commit or locally available ref")
    parser.add_argument("--target", help="Approved target branch (not inferred from upstream)")
    parser.add_argument("--unresolved", action="append", default=[], help="Non-sensitive outstanding check; repeat")
    args = parser.parse_args()
    if not args.task.strip() or (args.target is not None and not args.target.strip()):
        parser.error("task and supplied target must not be blank")
    try:
        root = git("rev-parse", "--show-toplevel", optional=True)
        if root is None:
            print("Cannot inspect Git worktree; run inside a Git repository.", file=sys.stderr)
            return 1
        head = git("rev-parse", "--verify", "HEAD", cwd=root, optional=True)
        if not head:
            print("Git worktree has an unborn HEAD (no commits); handoff unavailable.", file=sys.stderr)
            return 1
        branch = git("symbolic-ref", "--short", "-q", "HEAD", cwd=root, optional=True)
        upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}", cwd=root, optional=True)
        configured = git("config", "--get", f"branch.{branch}.merge", cwd=root, optional=True) if branch else None
        if args.base:
            base = git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}", cwd=root, optional=True)
            if not base:
                print("Approved base cannot be resolved locally; no inferred replacement.", file=sys.stderr)
                return 2
            base_label = "explicit; confirm against issued assignment"
        elif upstream:
            base = git("merge-base", head, upstream, cwd=root, optional=True)
            base_label = "inferred from upstream, NOT approved"
        else:
            base, base_label = None, "unknown; supply --base"
        status = git("-c", "core.quotePath=true", "status", "--porcelain=v1", "--untracked-files=all", cwd=root)
        committed = git("-c", "core.quotePath=true", "diff", "--no-renames", "--name-status", base, head, "--", cwd=root) if base else None
    except (OSError, subprocess.CalledProcessError):
        print("Cannot inspect Git worktree; no verified handoff recorded.", file=sys.stderr)
        return 1
    print("# Agent handoff (LOCAL; review before sharing)")
    print("\nTask:", json.dumps(args.task))
    print("Branch:", json.dumps(branch if branch else "DETACHED HEAD"))
    print("HEAD:", head)
    print("Base SHA:", base or "[unknown]", "(" + base_label + ")")
    print("Target branch:", json.dumps(args.target) if args.target else "[owner confirmation required]")
    print("Upstream:", json.dumps(upstream) if upstream else ("unavailable (configured ref missing)" if configured else "absent"))
    show_paths("Changed paths (metadata only):", status)
    show_paths("Committed paths since base (metadata only):", committed if committed is not None else "(unknown; provide --base)")
    print("\n## Single-plan job ID (N.XXX) and authorized scope")
    print("- Objective / acceptance criteria / owner: [fill in]")
    print("- Approved write paths and dependencies: [fill in]")
    print("- Decisions, source revisions, license and reuse: [fill in]")
    print("\n## Verification")
    print("- Passed: [exact commands, exit codes, evidence]")
    print("- Failed: [fill in]")
    print("- Skipped / blocked / not run: [fill in]")
    if status:
        print("- Dirty worktree: uncommitted changes remain; preserve them.")
    if not base or not args.base:
        print("- Base not explicitly verified against the issued task.")
    if not args.target:
        print("- Target requires owner confirmation.")
    for item in args.unresolved:
        print("- Unresolved:", json.dumps(item))
    print("\n## Remaining steps and next agent")
    print("- Exact next action, resource/quota state and blockers: [fill in; no secrets]")
    print("- Recheck HEAD and status; preserve changes and independently verify. This template is not task acceptance.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
