#!/usr/bin/env bash
# Start the real optional CAD sidecar only for this test run, inside the caller's network namespace.
set -euo pipefail
if (( $# == 0 )); then echo "Expected a test command" >&2; exit 2; fi
root="$(cd "$(dirname "$0")/.." && pwd)"
python_bin="${SZM_CAD_TEST_PYTHON:-python3}"
temp="$(mktemp -d "${TMPDIR:-/tmp}/szm-cad-check.XXXXXXXX")"
pid=""
cleanup() {
  local rc=$?
  trap - EXIT
  if [[ -n "$pid" ]]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  if (( rc != 0 )) && [[ -f "$temp/cad.log" ]]; then tail -70 "$temp/cad.log" >&2 || true; fi
  rm -rf -- "$temp"
  exit "$rc"
}
trap cleanup EXIT
export SZM_CAD_BASE_URL=http://127.0.0.1:8010
export SZM_CAD_SERVICE_URL="$SZM_CAD_BASE_URL"
export SZM_STARTER_STRICT=1
# Never let a previous build on this port answer the readiness probe.
"$python_bin" - <<'PYTHON'
import socket
import sys
with socket.socket() as probe:
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", 8010))
    except OSError as exc:
        sys.exit(f"Cannot start isolated CAD reader on 8010: {exc}")
PYTHON
SZM_CAD_DOCUMENT_DIR="$temp/documents" "$python_bin" -m uvicorn cad_service.main:app \
  --app-dir "$root" --host 127.0.0.1 --port 8010 >"$temp/cad.log" 2>&1 &
pid=$!
"$python_bin" - "$pid" <<'PY'
import json, os, sys, time, urllib.request
for attempt in range(90):
    os.kill(int(sys.argv[1]), 0)
    try:
        with urllib.request.urlopen("http://127.0.0.1:8010/cad/health", timeout=2) as response:
            result = json.load(response)
        assert result["status"] == "healthy" and result["service"] == "SZM_CAD_Kernel"
        if os.environ.get("SZM_REQUIRE_EXACT") == "1":
            assert result["step_capable"], result
        if os.environ.get("SZM_REQUIRE_MESH") == "1":
            assert not result["step_capable"] and result["kernel"] == "manifold", result
        print("CAD reader", result["kernel"], result["detail"])
        break
    except OSError:
        time.sleep(0.5)
else:
    sys.exit("CAD sidecar did not become healthy")
PY
kill -0 "$pid"
"$@"
kill -0 "$pid"
