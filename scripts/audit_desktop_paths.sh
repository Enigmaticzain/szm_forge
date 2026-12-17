#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
test -f desktop-ui/package.json
test ! -d "new ui"
# The old path is legitimate only in historical plan, fixture tests and
# the old recovery manifest scanner. Never exclude an active runtime consumer.
set +e
git grep -I -n -F -e 'new ui' -e 'new%20ui' -e 'new\ ui' -- \
  CMakeLists.txt .gitignore .github/workflows src desktop-ui webui ai_service cad_service scripts tests \
  ':(exclude)scripts/audit_desktop_paths.sh' ':(exclude)scripts/plan.py' \
  ':(exclude)scripts/owner_prune_merged.py' ':(exclude)scripts/test_plan.py' \
  ':(exclude)scripts/test_agent_handoff.py' ':(exclude)scripts/test_repo_guard.py' \
  ':(exclude)desktop-ui/dist/**' ':(exclude)webui/dist/**' ':(exclude)*package-lock.json'
status=$?
set -e
if [[ "$status" == 0 ]]; then
  echo "Review obsolete desktop path references before accepting this migration."
  exit 1
elif [[ "$status" != 1 ]]; then
  exit "$status"
fi
echo "Desktop path audit passed."
