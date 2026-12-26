#!/usr/bin/env bash
# Run from a Forge task checkout. Leave its files, branch and index in place.
set -euo pipefail
target=${1:-next}
if [[ $# -gt 1 || ! "$target" =~ ^(next|[1-9][0-9]*B?|[1-9][0-9]*B?\.[0-9]{3})$ ]]; then
    echo "Use next, a batch like 11B, or a job like 11.001" >&2
    exit 2
fi
task_root=$(git rev-parse --show-toplevel)
cd "$task_root"
fetch=(--no-tags)
if [[ "$(git rev-parse --is-shallow-repository)" == true ]]; then
    fetch+=(--unshallow)
fi
git fetch "${fetch[@]}" origin refs/heads/main:refs/remotes/origin/main
revision=$(git rev-parse origin/main)
control=""
while IFS= read -r line; do
    [[ "$line" == worktree\ * ]] || continue
    candidate=${line#worktree }
    [[ -f "$candidate/scripts/dispatch.py" && -f "$candidate/agent_plans/README.md" ]] || continue
    [[ "$(git -C "$candidate" rev-parse HEAD)" == "$revision" ]] || continue
    [[ -z "$(git -C "$candidate" status --porcelain)" ]] || continue
    control="$candidate"
    break
done < <(git -c core.quotePath=false worktree list --porcelain)
if [[ -z "$control" ]]; then
    control=$(mktemp -d "${TMPDIR:-/tmp}/forge-control.XXXXXXXX")
    git worktree add --quiet --detach --no-checkout "$control" "$revision"
    git -C "$control" sparse-checkout set --no-cone '/AGENTS.md' '/README.md' '/scripts/' \
        '/agent_plans/' '/.agents/skills/' '/.claude/skills/' '/docs/engineering/' \
        '/docs/development/' '/docs/reports/' '/docs/agent-resource-sharing/'
    git -C "$control" checkout --quiet --detach "$revision"
fi
printf 'Current controls (use this path for tools): export CONTROL=%q\n' "$control"
printf 'Keep your task branch and local files in %q\n' "$task_root"
args=(--resume "$target" --live)
if [[ "$target" == next ]]; then
    args=(--next --live)
elif [[ "$target" != *.* ]]; then
    args=(--set "$target")
fi
python3 -B "$control/scripts/plan.py" "${args[@]}"
