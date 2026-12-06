#!/usr/bin/env bash
# Install missing official tools only. No logins, cloud jobs, or privileged changes.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  if command -v pipx >/dev/null 2>&1; then
    pipx install uv
  else
    printf '%s\n' 'Missing uv and pipx. Install uv using https://docs.astral.sh/uv/getting-started/installation/ then rerun.' >&2
    exit 1
  fi
fi
if ! command -v colab >/dev/null 2>&1; then
  uv tool install google-colab-cli
fi
# Kaggle has been observed importing six without installing it in its uv environment.
if ! command -v kaggle >/dev/null 2>&1; then
  uv tool install --with six kaggle
elif ! kaggle --version >/dev/null 2>&1; then
  printf '%s\n' 'Kaggle CLI failed its version check. If installed by uv, repair with: uv tool install --force --with six kaggle' >&2
fi
kaggle --version
if ! command -v codex >/dev/null 2>&1; then
  if command -v npm >/dev/null 2>&1; then
    npm install --global --prefix "$HOME/.local" @openai/codex
  else
    printf '%s\n' 'npm not found; install Codex using https://developers.openai.com/codex/cli/.' >&2
  fi
fi
printf '\nTool discovery (presence is not authentication):\n'
for tool in git python3 uv uvx codex colab kaggle gh opencode goose; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf '%s: %s\n' "$tool" "$(command -v "$tool")"
  else
    printf '%s: not found\n' "$tool"
  fi
done
printf '\nAdd $HOME/.local/bin to your PATH if needed. Authenticate manually; confirm no-extra-charge entitlement before running remote jobs.\n'
