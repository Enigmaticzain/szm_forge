#!/usr/bin/env bash
# code-review-graph: session start status (Gemini CLI hook)
# Must output ONLY JSON on stdout. Logs go to stderr. Never blocks the session.
set -euo pipefail

cat > /dev/null || true

repo="$(git rev-parse --show-toplevel 2>/dev/null || true)"
msg="Code Review Graph unavailable or outside a Git worktree; use targeted source inspection."
if [[ -n "$repo" ]] && command -v code-review-graph >/dev/null 2>&1; then
    if status="$(code-review-graph status --repo "$repo" 2>&1)"; then
        msg="${status%%

CRG_MSG="$msg" python3 -c '
import json,os
m=os.environ.get("CRG_MSG","")
print(json.dumps({"systemMessage":m,"suppressOutput":True}))
' 2>/dev/null || echo '{"suppressOutput": true}'
exit 0
\n'*}"
    fi
fi

CRG_MSG="$msg" python3 -c '
import json,os
m=os.environ.get("CRG_MSG","")
print(json.dumps({"systemMessage":m,"suppressOutput":True}))
' 2>/dev/null || echo '{"suppressOutput": true}'
exit 0
