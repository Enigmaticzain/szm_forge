#!/usr/bin/env bash
# code-review-graph: incremental update after write/replace (Gemini CLI hook)
# Must output ONLY JSON on stdout. Low-noise: no systemMessage.
set -euo pipefail

cat > /dev/null || true

repo="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -n "$repo" ]] && command -v code-review-graph >/dev/null 2>&1; then
    code-review-graph update --skip-flows --repo "$repo" >/dev/null 2>&1 || echo "Code Review Graph update failed; use targeted inspection." >&2
fi
echo '{"suppressOutput": true}'
exit 0
