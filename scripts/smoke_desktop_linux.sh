#!/usr/bin/env bash
set -euo pipefail

binary="${1:-build-final/SZM_Forge}"
api_url="${SZM_SMOKE_API_URL:-http://127.0.0.1:8000}"
smoke_tmp_dir="${SZM_SMOKE_TMP_DIR:-${TMPDIR:-/tmp}}"

if [[ ! -x "$binary" ]]; then
    echo "Desktop executable not found or not executable: $binary" >&2
    exit 2
fi

if command -v xvfb-run >/dev/null 2>&1; then
    app_command=(xvfb-run -a "$binary")
elif [[ -n "${DISPLAY:-}" ]]; then
    app_command=("$binary")
else
    echo "A display server or xvfb-run is required for the desktop smoke test." >&2
    exit 2
fi

python3 - "$api_url" <<'PY'
import socket
import sys
from urllib.parse import urlparse

url = urlparse(sys.argv[1])
if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost"}:
    raise SystemExit("Smoke API URL must use local HTTP.")
port = url.port or 80
with socket.socket() as connection:
    connection.settimeout(1)
    if connection.connect_ex((url.hostname, port)) == 0:
        raise SystemExit(f"Smoke API port is already in use: {url.hostname}:{port}")
PY

work_dir="$(mktemp -d "$smoke_tmp_dir/szm-forge-smoke.XXXXXX")"
app_log="$work_dir/app.log"
status_file="$work_dir/status.json"
project_file="$work_dir/project.json"
profile_dir="$work_dir/profile"
app_pid=""
smoke_succeeded=0

mkdir -p "$profile_dir/.config" "$profile_dir/.cache" "$profile_dir/.local/share"

stop_app() {
    local wait_status=0

    if ! kill -0 "$app_pid" 2>/dev/null; then
        echo "Desktop process exited before smoke verification completed." >&2
        return 1
    fi
    if ! kill -TERM "$app_pid"; then
        echo "Could not stop desktop smoke process $app_pid." >&2
        return 1
    fi

    set +e
    wait "$app_pid"
    wait_status=$?
    set -e
    app_pid=""

    if [[ "$wait_status" -ne 0 && "$wait_status" -ne 124 && "$wait_status" -ne 143 ]]; then
        echo "Desktop smoke process exited with status $wait_status during shutdown." >&2
        return 1
    fi
}

cleanup() {
    local wait_status=0

    if [[ -n "$app_pid" ]]; then
        if kill -0 "$app_pid" 2>/dev/null; then
            if ! kill -TERM "$app_pid"; then
                echo "Could not stop desktop smoke process $app_pid." >&2
            fi
        fi

        set +e
        wait "$app_pid"
        wait_status=$?
        set -e
        app_pid=""

        if [[ "$wait_status" -ne 0 && "$wait_status" -ne 124 && "$wait_status" -ne 143 ]]; then
            echo "Desktop smoke process exited with status $wait_status." >&2
            smoke_succeeded=0
        fi
    fi

    if [[ "$smoke_succeeded" -eq 1 ]]; then
        rm -rf -- "$work_dir"
    else
        echo "Desktop smoke failed. Application log: $app_log" >&2
        if [[ -f "$app_log" ]]; then
            cat "$app_log" >&2
        fi
    fi
}
trap cleanup EXIT

env \
    HOME="$profile_dir" \
    XDG_CONFIG_HOME="$profile_dir/.config" \
    XDG_CACHE_HOME="$profile_dir/.cache" \
    XDG_DATA_HOME="$profile_dir/.local/share" \
    timeout --signal=TERM --kill-after=5s 120s "${app_command[@]}" >"$app_log" 2>&1 &
app_pid=$!

ready=0
for _ in $(seq 1 45); do
    if ! kill -0 "$app_pid" 2>/dev/null; then
        echo "Desktop process exited before the API became ready." >&2
        exit 1
    fi
    if curl --fail --silent --show-error --max-time 2 "$api_url/api/status" -o "$status_file" 2>/dev/null; then
        ready=1
        break
    fi
    sleep 1
done

if [[ "$ready" -ne 1 ]]; then
    echo "Desktop API did not become ready at $api_url/api/status." >&2
    exit 1
fi

python3 - "$status_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as status_file:
    status = json.load(status_file)
if status.get("status") != "running" or status.get("engine") != "SZM Forge":
    raise SystemExit(f"Unexpected desktop API status: {status!r}")
PY

curl --fail --silent --show-error --max-time 5 "$api_url/" -o "$work_dir/index.html"
grep -q '<div id="root"></div>' "$work_dir/index.html"

curl --fail --silent --show-error --max-time 5 \
    -H 'Content-Type: application/json' \
    -d '{"name":"Plan 00 desktop smoke"}' \
    "$api_url/api/project/new" -o "$project_file"
python3 - "$project_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
if not response.get("ok") or response.get("projectName") != "Plan 00 desktop smoke":
    raise SystemExit(f"Project creation failed: {response!r}")
PY

curl --fail --silent --show-error --max-time 5 \
    -H 'Content-Type: application/json' \
    -d '{"type":"ladder","materialId":"MAT-STEEL-STRUCT","loadKg":100}' \
    "$api_url/api/project/furniture" -o "$project_file"
python3 - "$project_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
if not response.get("ok"):
    raise SystemExit(f"Furniture creation failed: {response!r}")
PY

curl --fail --silent --show-error --max-time 5 \
    -H 'Content-Type: application/json' \
    -d '{"loadKg":120}' \
    "$api_url/api/project/load" -o "$project_file"
python3 - "$project_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
if not response.get("ok") or response.get("loadKg") != 120:
    raise SystemExit(f"Load update failed: {response!r}")
PY

curl --fail --silent --show-error --max-time 5 "$api_url/api/project" -o "$project_file"
python3 - "$project_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as project_file:
    project = json.load(project_file)
if (
    project.get("projectName") != "Plan 00 desktop smoke"
    or project.get("furnitureType") != "ladder"
    or project.get("loadKg") != 120
    or project.get("hasFurniture") is not True
):
    raise SystemExit(f"Project read-back failed: {project!r}")
PY

if ! stop_app; then
    exit 1
fi

smoke_succeeded=1
echo "Desktop launch, UI serving, project creation, and project update smoke passed."
