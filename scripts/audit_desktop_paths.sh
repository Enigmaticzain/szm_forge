#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
test -f desktop-ui/package.json
test ! -d "new ui"
# Only active build and runtime paths. The control plan and historical reports
# intentionally reference the old path on the pinned receiving product.
set +e
git grep -I -n -F -e 'new ui' -e 'new%20ui' -e 'new\ ui' -- \
  CMakeLists.txt .gitignore .github/workflows src desktop-ui webui ai_service scripts tests \
  ':(exclude)scripts/audit_desktop_paths.sh' ':(exclude)scripts/plan.py' ':(exclude)scripts/owner_prune_merged.py' \
  ':(exclude)scripts/test_plan.py' ':(exclude)desktop-ui/dist/**' \
  ':(exclude)webui/dist/**' ':(exclude)*package-lock.json'
status=$?
set -e
if [[ "$status" == 0 ]]; then
  echo "Review obsolete desktop path references before accepting this migration."
  exit 1
elif [[ "$status" != 1 ]]; then
  exit "$status"
fi
echo "Desktop path audit passed."
