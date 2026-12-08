#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
for path in desktop-ui archive/legacy-desktop-ui archive/recovered-ui-snapshot archive/imported-code/raw-bundles archive/hackathon-demo experimental/visualization-ui experimental/autonomous-ai-ui; do
    [[ -d "$path" ]] || { echo "Missing organized directory: $path"; exit 1; }
done
for path in "new ui" old_versions temp_offline_extract upgrades "visualization new" szm-autonomous-offline-system webp_frames code code2 "code 3" scrub.py; do
    if [[ -n "$(git ls-files -- "$path")" ]]; then
        echo "Obsolete tracked root path: $path"; exit 1
    fi
done
bash scripts/verify_imported_code_layout.sh
echo "Checking active application/build paths for stale desktop-ui references..."
set +e
git grep -I -l -F -e 'new ui' -e 'new%20ui' -e 'new\ ui' -- \
    CMakeLists.txt .github/workflows .gitignore src desktop-ui webui ai_service scripts \
    ':(exclude)scripts/audit_repository_layout.sh' \
    ':(exclude)desktop-ui/dist/**' ':(exclude)webui/dist/**' \
    ':(exclude)*package-lock.json'
status=$?
set -e
if [[ "$status" -eq 0 ]]; then
    echo "Obsolete active desktop UI paths found; use desktop-ui/."; exit 1
elif [[ "$status" -gt 1 ]]; then exit "$status"; fi
echo "Repository layout checks passed. Historical reports may retain original paths."
