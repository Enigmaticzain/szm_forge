#!/usr/bin/env bash
# Run the installed dashboard + workshop + exact CAD + AI stack from a bundle.
set -euo pipefail

ROOT="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
install_only=0
if [[ "${1:-}" == "--install-only" ]]; then
    install_only=1
    shift
fi
if [[ $# -ne 0 ]]; then
    echo "usage: $0 [--install-only]" >&2
    exit 2
fi

if [[ -n "${SZM_FORGE_PROFILE_DIR:-}" ]]; then
    PROFILE_ROOT="$SZM_FORGE_PROFILE_DIR"
elif [[ "$(basename "$(dirname "$ROOT")")" == "releases" ]]; then
    PROFILE_ROOT="$(dirname "$(dirname "$ROOT")")/profile"
else
    PROFILE_ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/szm-forge-app/profile"
fi
export XDG_CONFIG_HOME="${SZM_XDG_CONFIG_HOME:-$PROFILE_ROOT/config}"
export XDG_CACHE_HOME="${SZM_XDG_CACHE_HOME:-$PROFILE_ROOT/cache}"
export XDG_DATA_HOME="${SZM_XDG_DATA_HOME:-$PROFILE_ROOT/data}"
export SZM_FORGE_DATA_DIR="${SZM_FORGE_DATA_DIR:-$XDG_DATA_HOME/webui-backend}"
export SZM_CAD_DOCUMENT_DIR="${SZM_CAD_DOCUMENT_DIR:-$XDG_DATA_HOME/cad-documents}"
export SZM_DASHBOARD_DIST="${SZM_DASHBOARD_DIST:-$ROOT/webui/dist}"
export SZM_WORKSHOP3D_DIST="${SZM_WORKSHOP3D_DIST:-$ROOT/ui}"
mkdir -p "$PROFILE_ROOT/logs" "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME" "$XDG_DATA_HOME" \
    "$SZM_FORGE_DATA_DIR" "$SZM_CAD_DOCUMENT_DIR"

if ! command -v node >/dev/null 2>&1; then
    echo "Error: Node.js (>=20) is required for the web stack." >&2
    exit 1
fi

requested_python="${SZM_PYTHON_BIN:-python3.12}"
if [[ "$requested_python" == */* ]]; then
    PYTHON_BIN="$requested_python"
else
    PYTHON_BIN="$(command -v "$requested_python" || true)"
fi
if [[ -z "$PYTHON_BIN" || ! -x "$PYTHON_BIN" ]]; then
    echo "Error: Python 3.12 is required for the pinned CAD/AI runtime environments." >&2
    exit 1
fi

CAD_VENV_DIR="${SZM_CAD_VENV_DIR:-$PROFILE_ROOT/venvs/cad-exact}"
AI_VENV_DIR="${SZM_AI_VENV_DIR:-$PROFILE_ROOT/venvs/ai}"

prepare_venv() {
    local venv_dir="$1"
    local requirements="$2"
    if [[ ! -x "$venv_dir/bin/python" ]]; then
        if [[ -e "$venv_dir" ]]; then
            echo "Error: incomplete Python environment at $venv_dir." >&2
            return 1
        fi
        mkdir -p "$(dirname "$venv_dir")"
        "$PYTHON_BIN" -m venv "$venv_dir"
        "$venv_dir/bin/python" -m pip install --disable-pip-version-check --upgrade pip
        "$venv_dir/bin/python" -m pip install --disable-pip-version-check -r "$requirements"
    fi
    if [[ ! -x "$venv_dir/bin/uvicorn" ]]; then
        echo "Error: uvicorn missing from $venv_dir; environment does not match its requirements." >&2
        return 1
    fi
    "$venv_dir/bin/python" -m pip check
}

prepare_venv "$CAD_VENV_DIR" "$ROOT/cad_service/requirements.txt"
prepare_venv "$AI_VENV_DIR" "$ROOT/ai_service/requirements/base.txt"

PYTHONPATH="$ROOT:$ROOT/ai_service" "$CAD_VENV_DIR/bin/python" - <<'PY'
from importlib.metadata import version
import cadquery
import OCP
assert version('cadquery') == '2.8.0', version('cadquery')
assert version('cadquery-ocp') == '7.9.3.1.1', version('cadquery-ocp')
print('CAD runtime: exact_brep, cadquery', cadquery.__version__, 'OCP', OCP.__version__)
PY
PYTHONPATH="$ROOT:$ROOT/ai_service" "$CAD_VENV_DIR/bin/python" -m cad_service.capability
PYTHONPATH="$ROOT:$ROOT/ai_service" "$AI_VENV_DIR/bin/python" - <<'PY'
from importlib.metadata import version
assert version('fastapi') == '0.104.0', version('fastapi')
assert version('numpy') == '2.2.6', version('numpy')
import ai_service.main
print('AI runtime:', 'FastAPI', version('fastapi'), 'NumPy', version('numpy'), 'routes', len(ai_service.main.app.routes))
PY

if [[ "$install_only" -eq 1 ]]; then
    echo "Pinned exact CAD and separate AI environments are ready under $PROFILE_ROOT/venvs."
    exit 0
fi

CAD_PORT="${CAD_PORT:-8010}"
AI_PORT="${AI_PORT:-8001}"
WEB_PORT="${PORT:-8000}"
CAD_HOST="${CAD_HOST:-127.0.0.1}"
AI_HOST="${AI_HOST:-127.0.0.1}"
WEB_HOST="${HOST:-127.0.0.1}"
STARTUP_TIMEOUT_SECONDS="${SZM_WEB_STARTUP_TIMEOUT_SECONDS:-60}"
TEARDOWN_GRACE_SECONDS="${SZM_WEB_TEARDOWN_GRACE_SECONDS:-10}"
for value in "$CAD_PORT" "$AI_PORT" "$WEB_PORT" "$STARTUP_TIMEOUT_SECONDS" "$TEARDOWN_GRACE_SECONDS"; do
    if [[ ! "$value" =~ ^[0-9]+$ ]]; then
        echo "Error: ports and timeouts must be numeric whole values." >&2
        exit 2
    fi
done
if [[ "$CAD_PORT" == "$AI_PORT" || "$CAD_PORT" == "$WEB_PORT" || "$AI_PORT" == "$WEB_PORT" ]]; then
    echo "Error: CAD_PORT, AI_PORT and PORT must be distinct." >&2
    exit 2
fi

# Keep generated geometry and other relative-path outputs in this candidate's
# profile rather than the immutable install directory or caller's CWD.
cd "$XDG_DATA_HOME"
PIDS=()
cleanup() {
    local result=$?
    local pid i state shutdown_failed=0
    trap - EXIT INT TERM
    for pid in "${PIDS[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
    for pid in "${PIDS[@]}"; do
        for ((i = 0; i < TEARDOWN_GRACE_SECONDS * 10; i++)); do
            kill -0 "$pid" 2>/dev/null || break
            state="$(ps -o stat= -p "$pid" 2>/dev/null | tr -d ' ' || true)"
            [[ "$state" == Z* ]] && break
            sleep 0.1
        done
        state="$(ps -o stat= -p "$pid" 2>/dev/null | tr -d ' ' || true)"
        if kill -0 "$pid" 2>/dev/null && [[ "$state" != Z* ]]; then
            echo "Service process $pid exceeded the ${TEARDOWN_GRACE_SECONDS}s shutdown grace." >&2
            kill -KILL "$pid" 2>/dev/null || true
            shutdown_failed=1
        fi
        wait "$pid" 2>/dev/null || true
    done
    if [[ "$shutdown_failed" -eq 1 ]]; then result=1; fi
    exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

wait_for_http() {
    local url="$1"
    local name="$2"
    local pid="$3"
    "$PYTHON_BIN" - "$url" "$name" "$pid" "$STARTUP_TIMEOUT_SECONDS" <<'PY'
import sys, time, urllib.error, urllib.request
url, name, pid, timeout_s = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
deadline = time.monotonic() + timeout_s
last = 'not responding'
while time.monotonic() < deadline:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            if response.status == 200:
                print(f'{name} ready: {url}')
                raise SystemExit(0)
            last = f'HTTP {response.status}'
    except urllib.error.HTTPError as error:
        last = f'HTTP {error.code}'
    except Exception as error:
        last = str(error)
    try:
        import os
        os.kill(pid, 0)
    except OSError:
        raise SystemExit(f'{name} exited before readiness: {last}')
    time.sleep(0.25)
raise SystemExit(f'{name} did not become ready within {timeout_s}s: {last}')
PY
}

PYTHONPATH="$ROOT:$ROOT/ai_service" "$CAD_VENV_DIR/bin/uvicorn" cad_service.main:app \
    --host "$CAD_HOST" --port "$CAD_PORT" >"$PROFILE_ROOT/logs/cad.log" 2>&1 &
CAD_PID=$!
PIDS+=("$CAD_PID")
PYTHONPATH="$ROOT:$ROOT/ai_service" "$AI_VENV_DIR/bin/uvicorn" ai_service.main:app \
    --host "$AI_HOST" --port "$AI_PORT" >"$PROFILE_ROOT/logs/ai.log" 2>&1 &
AI_PID=$!
PIDS+=("$AI_PID")

wait_for_http "http://127.0.0.1:${CAD_PORT}/cad/health" "CAD" "$CAD_PID"
wait_for_http "http://127.0.0.1:${AI_PORT}/health" "AI" "$AI_PID"

PORT="$WEB_PORT" HOST="$WEB_HOST" \
AI_SERVICE_URL="http://127.0.0.1:${AI_PORT}" \
CAD_SERVICE_URL="http://127.0.0.1:${CAD_PORT}" \
SZM_FORGE_DATA_DIR="$SZM_FORGE_DATA_DIR" \
SZM_DASHBOARD_DIST="$SZM_DASHBOARD_DIST" \
SZM_WORKSHOP3D_DIST="$SZM_WORKSHOP3D_DIST" \
node "$ROOT/webui/backend/server.js" >"$PROFILE_ROOT/logs/node.log" 2>&1 &
NODE_PID=$!
PIDS+=("$NODE_PID")
wait_for_http "http://127.0.0.1:${WEB_PORT}/health" "Node backend" "$NODE_PID"
"$PYTHON_BIN" - "http://127.0.0.1:${WEB_PORT}/api/system/health" <<'PY'
import json, sys, urllib.request
with urllib.request.urlopen(sys.argv[1], timeout=5) as response:
    data=json.load(response)
if data.get('ai', {}).get('status') != 'online' or data.get('cad', {}).get('status') != 'online':
    raise SystemExit(f'Unified health did not report both local services online: {data!r}')
print('Unified health: Node, AI and CAD are online and reachable on loopback.')
PY

echo "Dashboard:   http://127.0.0.1:${WEB_PORT}/"
echo "Workshop 3D: http://127.0.0.1:${WEB_PORT}/workshop3d/"
wait -n "${PIDS[@]}"
