#!/usr/bin/env bash
# 11.022 · capture why the exact package bytes cannot be replayed in this sandbox.
set -uo pipefail
out="${1:-/tmp/package-replay-attempt.txt}"
{
  echo
  echo "# egress reachability probe from this sandbox (same host, same session)"
  for host in api.github.com github.com codeload.github.com pypi.org \
              productionresultssa1.blob.core.windows.net \
              objects.githubusercontent.com logs.githubusercontent.com; do
    code=$(timeout 15 curl -sS -o /dev/null -w '%{http_code}' "https://$host" 2>&1 | tail -1)
    printf '  %-52s %s\n' "$host" "$code"
  done
  echo
  echo "# package identity metadata read through api.github.com (reachable)"
  gh api repos/Enigmaticzain/szm_forge/actions/runs/50378905011 \
    --jq '"run=\(.id) head_sha=\(.head_sha) conclusion=\(.conclusion) created=\(.created_at)"'
  gh api repos/Enigmaticzain/szm_forge/actions/artifacts/17266345051 \
    --jq '"artifact=\(.id) name=\(.name) bytes=\(.size_in_bytes) expired=\(.expired) created=\(.created_at)"'
  gh api repos/Enigmaticzain/szm_forge/actions/jobs/155425659525 \
    --jq '"job=\(.id) conclusion=\(.conclusion) failed_steps=\([.steps[]|select(.conclusion!="success" and .conclusion!="skipped")]|length)"'
  echo "# identity steps inside that job, by recorded conclusion"
  gh api repos/Enigmaticzain/szm_forge/actions/jobs/155425659525 \
    --jq '.steps[] | select(.name | test("Compare downloaded|Download verified|Build AppImage|Package")) | "  \(.name): \(.conclusion)"'
  echo
  echo "# C++ toolchain probe (required for the native --verify-bundle resolver)"
  for bin in cmake ninja pkg-config gcc g++; do
    printf '  %-12s %s\n' "$bin" "$(command -v "$bin" 2>/dev/null || echo absent)"
  done
  echo "  apt mirrors: $(timeout 10 curl -sS -o /dev/null -w '%{http_code}' http://deb.debian.org 2>&1 | tail -1)"
} >> "$out" 2>&1
sed -i -E 's#/tmp/szm-10B\.[A-Za-z0-9]+#$SCRATCH#g' "$out"
echo "captured -> $out"
