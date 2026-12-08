#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
for path in archive/legacy-desktop-ui archive/recovered-ui-snapshot archive/imported-code/raw-bundles archive/hackathon-demo experimental/visualization-ui experimental/autonomous-ai-ui; do
    [[ -d "$path" ]] || { echo "Missing organized directory: $path"; exit 1; }
done
for path in old_versions temp_offline_extract upgrades "visualization new" szm-autonomous-offline-system webp_frames code code2 "code 3"; do
    if [[ -n "$(git ls-files -- "$path")" ]]; then
        echo "Obsolete tracked root path: $path"; exit 1
    fi
done
bash scripts/verify_imported_code_layout.sh
echo "Active desktop UI path references (tracked text; excludes vendor/archives/prototypes/bundles):"
set +e
git grep -I -l -F -e 'new ui' -e 'new%20ui' -e 'new\ ui' -- . \
    ':(exclude)codes/**' ':(exclude)external/**' ':(exclude)archive/**' \
    ':(exclude)experimental/**' ':(exclude)docs/history/**' \
    ':(exclude)new ui/dist/**' ':(exclude)webui/dist/**' \
    ':(exclude)*package-lock.json'
status=$?
set -e
if [[ "$status" -gt 1 ]]; then exit "$status"; fi
echo "Repository layout checks passed."
