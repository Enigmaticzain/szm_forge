#!/usr/bin/env bash
# Launch the adjacent native executable with a candidate-owned profile.
set -euo pipefail

ROOT="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -n "${SZM_FORGE_PROFILE_DIR:-}" ]]; then
    PROFILE_ROOT="$SZM_FORGE_PROFILE_DIR"
elif [[ "$(basename "$(dirname "$ROOT")")" == "releases" ]]; then
    # Installed layout: <prefix>/releases/<content-id>/run-desktop.sh
    PROFILE_ROOT="$(dirname "$(dirname "$ROOT")")/profile"
else
    # Archive extracted beside a checkout or run directly from a staging tree.
    PROFILE_ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/szm-forge-app/profile"
fi

export XDG_CONFIG_HOME="${SZM_XDG_CONFIG_HOME:-$PROFILE_ROOT/config}"
export XDG_CACHE_HOME="${SZM_XDG_CACHE_HOME:-$PROFILE_ROOT/cache}"
export XDG_DATA_HOME="${SZM_XDG_DATA_HOME:-$PROFILE_ROOT/data}"
export SZM_FORGE_DATA_DIR="${SZM_FORGE_DATA_DIR:-$XDG_DATA_HOME/web-runtime}"
export SZM_MACHINE_DATA_DIR="${SZM_MACHINE_DATA_DIR:-$ROOT/machine_data}"
export SZM_FORGE_ROOT="$ROOT"
# Do not inherit a stale external UI override from another desktop installation.
export SZM_UI_DIST="$ROOT/ui"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME" "$XDG_DATA_HOME" "$SZM_FORGE_DATA_DIR"

cd "$XDG_DATA_HOME"
exec "$ROOT/SZM_Forge" "$@"
