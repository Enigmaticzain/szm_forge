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
## Objective and acceptance criteria
- [fill in]

## Completed work and relevant file ownership
- [fill in]

## Decisions and evidence
- [fill in; distinguish verified results from assumptions]

## Tests run (commands, exit status, evidence references)
- [fill in; no raw secret-bearing logs]

## Remaining steps, blockers, and exact next action
- [fill in]

## Cloud jobs / quota state
- [fill in; no credentials or session tokens]

## Next agent
Recheck HEAD and status, preserve existing changes, inspect affected paths only, and independently verify.
""".rstrip())
    return 0

if __name__ == "__main__":
    sys.exit(main())
