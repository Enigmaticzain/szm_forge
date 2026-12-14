#!/usr/bin/env python3
"""Print a local handoff template. No writes, network, environment or file-content collection."""
import argparse
import json
import subprocess
import sys

def git(*args):
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout.decode("utf-8", errors="replace").rstrip("\n")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True, help="Non-sensitive task identifier")
    args = parser.parse_args()
    try:
        branch = git("rev-parse", "--abbrev-ref", "HEAD")
        head = git("rev-parse", "HEAD")
        status = git("-c", "core.quotePath=true", "status", "--short", "--untracked-files=normal")
    except (OSError, subprocess.CalledProcessError):
        print("Cannot inspect Git worktree; run inside a Git repository.", file=sys.stderr)
        return 1
    print("# Agent handoff (LOCAL; review before sharing)")
    print("\nTask:", json.dumps(args.task))
    print("Branch:", json.dumps(branch))
    print("HEAD:", head)
    print("\nChanged paths (metadata only):")
    for line in status.splitlines() or ["(clean)"]:
        print("    " + line)
    print("""
## Assignment and integration
- Named owner / next owner: [fill in]
- Roadmap plan and stable batch ID: [fill in]
- Approved base SHA: [full SHA; do not infer from a stale local ref]
- Exact head SHA (reported above): [confirm]
- Approved target branch: [fill in]
- Related/dependent PRs (`Depends on #NN`): [fill in]

## Objective, acceptance criteria, and write ownership
- [fill in]
- Expected and actual changed paths; shared-file coordination: [fill in]

## Completed work, decisions, and evidence
- [distinguish verified results from assumptions; include licenses, provenance, user flow, limits]

## Tests and workflow evidence
- Passed: [command, exit status, exact SHA]
- Failed: [command, exit status, safe summary]
- Skipped / blocked / not run: [reason; do not label as passed]
- CI links and artifact IDs: [fill in; never paste raw secret-bearing logs]

## Remaining steps, blockers, and exact next action
- [one safe next action and owner]

## Resource / authorization state
- Build parallelism, runtime, data/model use, cloud quota, or device reservation: [fill in]
- [no credentials, session tokens, private data, or unsupported claims]

## Next agent
Recheck branch, exact HEAD and status; preserve existing changes and other worktrees; inspect affected paths only; independently verify the evidence and current PR target.
""".rstrip())
    return 0

if __name__ == "__main__":
    sys.exit(main())
