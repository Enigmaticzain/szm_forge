#!/usr/bin/env bash
# One-shot local environment bootstrap for SZM Forge plan jobs.
#
# Agents kept stopping with `ModuleNotFoundError: No module named 'fastapi'`,
# `ImportError: libGL.so.1` or a missing frontend install because dependency
# setup was spread across docs and easy to skip. This script performs the
# pre-approved setup in one place and prints exactly what it did.
#
# Usage:
#   source scripts/bootstrap_agent_env.sh     # setup + export env (recommended)
#   scripts/bootstrap_agent_env.sh            # setup only, print exports
#   scripts/bootstrap_agent_env.sh --check    # read-only status, no changes
#
# Pre-approved by the working agreement: creating local virtual environments
# and installing pinned packages from requirements files (and npm ci inside
# the project's package directories) does not require owner approval.
# Heavyweight toolchains, large datasets and paid APIs still do.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Only tighten shell options when executed; never mutate a shell that sources us.
if [ "${BASH_SOURCE[0]:-$0}" = "$0" ]; then set -uo pipefail; fi
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1
SOURCED=0
[ "${BASH_SOURCE[0]:-$0}" != "$0" ] && SOURCED=1

CAD_VENV="$ROOT/.venv-cad"
AI_VENV="$ROOT/.venv"
STUB_DIR="$ROOT/.glstub"
STATUS=0

say() { printf '%s\n' "$*"; }
run_or_note() {
  # run_or_note <description> <command...>
  local desc="$1"; shift
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  would: $desc"
    return 0
  fi
  say "  running: $desc"
  if ! "$@"; then
    say "  FAILED: $desc"
    STATUS=1
  fi
}

say "SZM Forge agent environment bootstrap (root: $ROOT)"

# --- 1. CAD service venv: pins the contract suite and exact kernel depend on ---
if [ "$CHECK_ONLY" -eq 1 ]; then
  if [ -x "$CAD_VENV/bin/python" ] && "$CAD_VENV/bin/python" -c "import fastapi, pytest" 2>/dev/null; then
    say "  .venv-cad: present (fastapi, pytest importable)"
  else
    say "  .venv-cad: MISSING -> would create and install cad_service/requirements.txt"
  fi
else
  if [ ! -x "$CAD_VENV/bin/python" ]; then
    say "  creating $CAD_VENV"
    python3 -m venv "$CAD_VENV" || { say "  FAILED: venv creation"; STATUS=1; }
  fi
  if [ "$STATUS" -eq 0 ] && ! "$CAD_VENV/bin/python" -c "import fastapi, pytest, httpx" 2>/dev/null; then
    run_or_note "install pinned CAD requirements + pytest + httpx" \
      "$CAD_VENV/bin/pip" install --quiet -r "$ROOT/cad_service/requirements.txt" pytest 'httpx>=0.27,<0.28'
  fi
fi

# --- 2. libGL for the exact OpenCascade kernel (headless hosts) ---------------
HAVE_GL=0
if ldconfig -p 2>/dev/null | grep -q 'libGL\.so\.1'; then
  HAVE_GL=1
  say "  libGL.so.1: system library present"
elif [ -f "$STUB_DIR/libGL.so.1" ]; then
  HAVE_GL=1
  say "  libGL.so.1: using no-op stub at $STUB_DIR (headless kernel paths only)"
else
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  libGL.so.1: MISSING -> would run scripts/build_libgl_stub.sh (or apt: libgl1)"
  else
    run_or_note "build load-time libGL stub" "$ROOT/scripts/build_libgl_stub.sh" "$STUB_DIR"
    [ -f "$STUB_DIR/libGL.so.1" ] && HAVE_GL=1
  fi
fi

# --- 3. Frontend dependencies -------------------------------------------------
if [ -d "$ROOT/new ui/node_modules" ]; then
  say "  new ui/node_modules: present"
else
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  new ui/node_modules: MISSING -> would run npm ci (browser downloads skipped)"
  else
    run_or_note "npm ci in 'new ui' (browser downloads skipped: sandboxed networks block them)" \
      env PUPPETEER_SKIP_DOWNLOAD=1 PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 \
      npm --prefix "$ROOT/new ui" ci --no-audit --no-fund
  fi
fi

# --- 4. AI service venv (only the profiles that need it) ----------------------
if [ -x "$AI_VENV/bin/python" ] && "$AI_VENV/bin/python" -c "import fastapi, scipy" 2>/dev/null; then
  say "  .venv (ai_service): present"
else
  say "  .venv (ai_service): not set up. Only needed for 'forge_dev check python':"
  say "    python3 -m venv .venv && .venv/bin/pip install -r ai_service/requirements.txt pytest 'httpx>=0.27,<0.28'"
fi

# --- 5. Exports (effective when this file is sourced) -------------------------
if [ "$CHECK_ONLY" -eq 0 ]; then
  PATH="$CAD_VENV/bin:$PATH"
  [ "$HAVE_GL" -eq 1 ] && [ -d "$STUB_DIR" ] && LD_LIBRARY_PATH="$STUB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  export PATH LD_LIBRARY_PATH
  say ""
  say "Environment exported (when sourced):"
  say "  PATH starts with: $CAD_VENV/bin"
  [ "$HAVE_GL" -eq 1 ] && [ -d "$STUB_DIR" ] && say "  LD_LIBRARY_PATH includes: $STUB_DIR"
  say ""
  say "Verify, then run scoped checks:"
  say "  python -c 'import fastapi, cadquery; print(cadquery.__version__)'"
  say "  python3 scripts/forge_dev.py doctor"
  say "  python3 scripts/forge_dev.py check cad --run"
fi

if [ "$STATUS" -ne 0 ]; then
  say "Bootstrap finished WITH ERRORS (see FAILED lines above)."
else
  say "Bootstrap OK."
fi
[ "$SOURCED" -eq 1 ] && return "$STATUS" 2>/dev/null || exit "$STATUS"
