#!/usr/bin/env bash
# Code Review Graph session-start hook: stdout is JSON only.
set -euo pipefail
cat > /dev/null || true
repo="$(git rev-parse --show-toplevel 2>/dev/null || true)"
msg="Code Review Graph unavailable or outside a Git worktree; use targeted source inspection."
if [[ -n "$repo" ]] && command -v code-review-graph >/dev/null 2>&1; then
    if status="$(code-review-graph status --repo "$repo" 2>&1)"; then
        IFS= read -r msg <<< "$status" || true
    fi
fi
CRG_MSG="$msg" python3 -c '
import json, os
print(json.dumps({"systemMessage": os.environ.get("CRG_MSG", ""), "suppressOutput": True}))
' 2>/dev/null || echo '{"suppressOutput": true}'
exit 0
