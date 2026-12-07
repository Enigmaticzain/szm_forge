#!/usr/bin/env bash
# Deprecated unsafe historical helper; retained as a fail-closed entry point.
set -euo pipefail
printf '%s\n' 'This legacy helper is disabled. It must not mutate Git state.' 'Follow AGENTS.md: inspect the worktree, stage explicit paths, commit on your own branch, and open a reviewed PR.' >&2
exit 2
