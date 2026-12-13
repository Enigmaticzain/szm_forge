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
    app_command=(xvfb-run -a stdbuf -oL -eL "$binary")
elif [[ -n "${DISPLAY:-}" ]]; then
    app_command=(stdbuf -oL -eL "$binary")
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

env -u GSETTINGS_SCHEMA_DIR \
    -u GTK_EXE_PREFIX \
    -u GTK_IM_MODULE_FILE \
    -u GTK_MODULES \
    -u GTK_PATH \
    -u GDK_PIXBUF_MODULEDIR \
    -u GDK_PIXBUF_MODULE_FILE \
    -u GIO_MODULE_DIR \
    -u GIO_EXTRA_MODULES \
    -u SNAP \
    -u SNAP_LIBRARY_PATH \
    -u SNAP_NAME \
    -u SNAP_INSTANCE_NAME \
    -u SNAP_DATA \
    -u SNAP_COMMON \
    -u SNAP_USER_DATA \
    -u SNAP_USER_COMMON \
    -u SNAP_REAL_HOME \
    -u SNAP_UID \
    -u SNAP_EUID \
    -u LD_LIBRARY_PATH \
    -u LD_PRELOAD \
    HOME="$profile_dir" \
    XDG_CONFIG_HOME="$profile_dir/.config" \
    XDG_CACHE_HOME="$profile_dir/.cache" \
    XDG_DATA_HOME="$profile_dir/.local/share" \
    XDG_CONFIG_DIRS=/etc/xdg \
    XDG_DATA_DIRS=/usr/local/share:/usr/share \
    GSETTINGS_BACKEND=memory \
    GDK_BACKEND=x11 \
    timeout --signal=TERM --kill-after=5s 120s "${app_command[@]}" >"$app_log" 2>&1 &
app_pid=$!

ready=0
for _ in $(seq 1 100); do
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
if status.get("services", {}).get("embedded_api") != "running":
    raise SystemExit(f"Embedded API health is not reported as running: {status!r}")
if status.get("services", {}).get("external_engine_bridge") not in {"running", "unavailable"}:
    raise SystemExit(f"External engine bridge health is not explicit: {status!r}")
if status.get("capabilities", {}).get("legacy_unvalidated_ml") != "unavailable":
    raise SystemExit(f"Legacy unvalidated ML capability is not reported as unavailable: {status!r}")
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

fea_status="$(curl --silent --show-error --max-time 10 \
    -H 'Content-Type: application/json' \
    -d '{"component_id":101,"force_n":1000,"area_m2":0.05,"thickness_m":0.01}' \
    -o "$project_file" -w '%{http_code}' \
    "$api_url/api/simulation/fea/run")"
if [[ "$fea_status" -ne 503 && "$fea_status" -ne 200 ]]; then
    echo "Expected an explicit unavailable response or a real CalculiX result, got HTTP $fea_status." >&2
    cat "$project_file" >&2
    exit 1
fi
python3 - "$project_file" "$fea_status" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
if sys.argv[2] == "503":
    if response.get("status") != "unavailable" or "CalculiX" not in response.get("error", ""):
        raise SystemExit(f"Unavailable solver response is not explicit: {response!r}")
elif response.get("status") != "success" or response.get("engine_used") == "Analytical fallback":
    raise SystemExit(f"Solver success did not come from CalculiX: {response!r}")
PY

# Native sketch DTOs carry XY coordinates in millimetres and an extrusion depth
# in metres unless distance_unit is explicitly "mm". Verify the embedded C++
# bridge independently of the browser-side Three.js volume estimate.
sketch_fixture="$work_dir/native-sketch.json"
cat > "$sketch_fixture" <<'JSON'
{"units":"mm","plane":{"origin":[0,0,0],"normal":[0,0,1]},"entities":[
  {"id":1,"type":"line","p1":[0,0],"p2":[100,0]},
  {"id":2,"type":"line","p1":[100,0],"p2":[100,60]},
  {"id":3,"type":"line","p1":[100,60],"p2":[0,60]},
  {"id":4,"type":"line","p1":[0,60],"p2":[0,0]}
]}
JSON
for case in '0.006 m 6' '0.999 m 999' '1 m 1000' '1.001 m 1001' '6 mm 6'; do
    read -r distance distance_unit depth_mm <<< "$case"
    python3 - "$sketch_fixture" "$work_dir/native-sketch-request.json" "$distance" "$distance_unit" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    body = {"sketch": json.load(source), "distance": float(sys.argv[3])}
if sys.argv[4] != "legacy":
    body["distance_unit"] = sys.argv[4]
with open(sys.argv[2], "w", encoding="utf-8") as output:
    json.dump(body, output, allow_nan=False)
PY
    if [[ "$distance" == "0.006" && "$distance_unit" == "m" ]]; then
        # Keep the historical bare-metre UI DTO covered.
        python3 - "$sketch_fixture" "$work_dir/native-sketch-request.json" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    body = {"sketch": json.load(source), "distance": 0.006}
with open(sys.argv[2], "w", encoding="utf-8") as output:
    json.dump(body, output, allow_nan=False)
PY
    fi
    sketch_status="$(curl --silent --show-error --max-time 10 \
        -H 'Content-Type: application/json' --data-binary "@$work_dir/native-sketch-request.json" \
        -o "$project_file" -w '%{http_code}' "$api_url/api/sketch/extrude")"
    if [[ "$sketch_status" != 200 ]]; then
        echo "Native sketch extrusion failed (HTTP $sketch_status, distance=$distance $distance_unit)." >&2
        cat "$project_file" >&2
        exit 1
    fi
    python3 - "$project_file" "$depth_mm" <<'PY'
import json, math, sys
with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
expected = 100.0 * 60.0 * float(sys.argv[2]) / 1e9
observed = response.get("volume_m3")
if not response.get("ok") or not isinstance(observed, (int, float)) or not math.isclose(observed, expected, rel_tol=1e-8, abs_tol=1e-12):
    raise SystemExit(f"native sketch volume mismatch: expected {expected} m^3, got {response!r}")
PY
done

# Native raw observation endpoints must fail closed, even if a caller bypasses the UI.
for endpoint in start action; do
    observation_status="$(curl --silent --show-error --max-time 5 \
        -H 'Content-Type: application/json' -d '{}' \
        -o "$project_file" -w '%{http_code}' "$api_url/api/ai/observe/$endpoint")"
    if [[ "$observation_status" -ne 503 ]]; then
        echo "Raw observation $endpoint was not disabled (HTTP $observation_status)." >&2
        cat "$project_file" >&2
        exit 1
    fi
    python3 - "$project_file" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
if response.get("status") != "unavailable":
    raise SystemExit(f"Raw observation error is not explicit: {response!r}")
PY
done

SZM_PLAYWRIGHT_BASE_URL="$api_url" npm --prefix "new ui" run test:e2e -- \
    --reporter=line --output="$work_dir/playwright-results"

if ! stop_app; then
    exit 1
fi

smoke_succeeded=1
echo "Desktop launch, health, project update, solver error, and UI persistence smoke passed."
