#!/usr/bin/env bash
# Install an extracted tarball under a disposable prefix and exercise the real
# packaged Node + AI + exact CAD stack without importing Python/Node from source.
set -euo pipefail

archive="${1:-}"
if [[ -z "$archive" || ! -f "$archive" ]]; then
    echo "usage: $0 BUNDLE.tar.gz" >&2
    exit 2
fi
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
smoke_tmp_dir="${SZM_SMOKE_TMP_DIR:-${TMPDIR:-/tmp}}"
web_port="${SZM_SMOKE_WEB_PORT:-18300}"
ai_port="${SZM_SMOKE_AI_PORT:-18301}"
cad_port="${SZM_SMOKE_CAD_PORT:-18310}"
node_stopped_port="${SZM_SMOKE_STOPPED_NODE_PORT:-18320}"
stack_timeout="${SZM_SMOKE_WEB_TIMEOUT_SECONDS:-600}"
teardown_grace="${SZM_SMOKE_TEARDOWN_GRACE_SECONDS:-10}"
for value in "$web_port" "$ai_port" "$cad_port" "$node_stopped_port" "$stack_timeout" "$teardown_grace"; do
    if [[ ! "$value" =~ ^[0-9]+$ ]]; then echo "Smoke ports/timeouts must be numeric." >&2; exit 2; fi
done
if [[ "$web_port" == "$ai_port" || "$web_port" == "$cad_port" || "$web_port" == "$node_stopped_port" \
   || "$ai_port" == "$cad_port" || "$ai_port" == "$node_stopped_port" || "$cad_port" == "$node_stopped_port" ]]; then
    echo "Smoke ports must be distinct." >&2
    exit 2
fi

work_dir="$(mktemp -d "$smoke_tmp_dir/szm-forge-web-smoke.XXXXXX")"
home="$work_dir/home"
profile="$work_dir/profile"
prefix="$work_dir/install"
log="$work_dir/run-web.log"
node_log="$work_dir/node-stopped-cad.log"
run_pid=""
node_pid=""
success=0
mkdir -p "$home" "$profile"

port_is_free() {
    python3 - "$1" <<'PY'
import socket, sys
with socket.socket() as sock:
    sock.settimeout(0.5)
    if sock.connect_ex(('127.0.0.1', int(sys.argv[1]))) == 0:
        raise SystemExit(1)
PY
}
for port in "$web_port" "$ai_port" "$cad_port" "$node_stopped_port"; do
    if ! port_is_free "$port"; then
        echo "Smoke port 127.0.0.1:$port is already occupied; not stopping another process." >&2
        exit 2
    fi
done

stop_pid() {
    local pid="$1" i state forced=0
    [[ -n "$pid" ]] || return 0
    if kill -0 "$pid" 2>/dev/null; then
        kill -TERM "$pid" 2>/dev/null || true
        for ((i = 0; i < teardown_grace * 10; i++)); do
            kill -0 "$pid" 2>/dev/null || break
            state="$(ps -o stat= -p "$pid" 2>/dev/null | tr -d ' ' || true)"
            [[ "$state" == Z* ]] && break
            sleep 0.1
        done
        state="$(ps -o stat= -p "$pid" 2>/dev/null | tr -d ' ' || true)"
        if kill -0 "$pid" 2>/dev/null && [[ "$state" != Z* ]]; then
            echo "Process $pid exceeded the ${teardown_grace}s shutdown grace." >&2
            kill -KILL "$pid" 2>/dev/null || true
            forced=1
        fi
    fi
    wait "$pid" 2>/dev/null || true
    if [[ "$forced" -eq 1 ]]; then return 1; fi
    return 0
}
cleanup() {
    local rc=$?
    trap - EXIT INT TERM
    if ! stop_pid "$node_pid"; then rc=1; fi
    if ! stop_pid "$run_pid"; then rc=1; fi
    if [[ "$success" -eq 1 && "$rc" -eq 0 ]]; then
        rm -rf -- "$work_dir"
    else
        echo "Packaged web smoke failed; retained local diagnostics at $work_dir" >&2
        [[ -f "$log" ]] && tail -120 "$log" >&2
        [[ -f "$node_log" ]] && tail -80 "$node_log" >&2
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

HOME="$home" XDG_DATA_HOME="$home/.local/share" \
    bash "$PROJECT_ROOT/scripts/install_desktop_linux.sh" "$archive" \
      --prefix "$prefix" --no-desktop-entry
release="$(readlink -f "$prefix/current")"
test -x "$release/run-web.sh"
test -f "$release/webui/backend/ecsInspector.js"
test -f "$release/cad_kernel/sketch.py"

# Do not allow the package process to inherit development import paths.
(
    cd /tmp
    exec env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV -u NODE_PATH \
      HOME="$home" XDG_DATA_HOME="$home/.local/share" \
      SZM_FORGE_PROFILE_DIR="$profile" \
      SZM_CAD_VENV_DIR="${SZM_CAD_VENV_DIR:-}" \
      SZM_AI_VENV_DIR="${SZM_AI_VENV_DIR:-}" \
      PORT="$web_port" AI_PORT="$ai_port" CAD_PORT="$cad_port" \
      HOST=127.0.0.1 AI_HOST=127.0.0.1 CAD_HOST=127.0.0.1 \
      timeout --signal=TERM --kill-after="${teardown_grace}s" "${stack_timeout}s" \
      "$release/run-web.sh" >"$log" 2>&1
) &
run_pid=$!

ready=0
for _ in $(seq 1 120); do
    if ! kill -0 "$run_pid" 2>/dev/null; then break; fi
    if curl --fail --silent --show-error --max-time 2 "http://127.0.0.1:${web_port}/health" -o "$work_dir/node-health.json" 2>/dev/null; then
        ready=1
        break
    fi
    sleep 1
done
if [[ "$ready" -ne 1 ]]; then echo "Packaged web services did not become ready." >&2; exit 1; fi

python3 - "$web_port" "$ai_port" "$cad_port" <<'PY'
import json, sys, urllib.request
web, ai, cad = map(int, sys.argv[1:])
def get(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, json.load(response)
assert get(f'http://127.0.0.1:{ai}/health')[0] == 200
cad_status, cad_health = get(f'http://127.0.0.1:{cad}/cad/health')
assert cad_status == 200
kernel = cad_health.get('kernel_identity', {})
assert kernel.get('exact_brep_available') is True and kernel.get('step_round_trip_qualified') is True, cad_health
system_status, system = get(f'http://127.0.0.1:{web}/api/system/health')
assert system_status == 200 and system['backend']['status'] == 'online', system
assert system['ai']['status'] == 'online' and system['cad']['status'] == 'online', system
print('service health:', json.dumps({
    'ai': system['ai']['status'], 'cad': system['cad']['status'],
    'kernel': kernel.get('selected_backend'),
    'cadquery': kernel.get('cadquery_version'),
    'ocp': kernel.get('ocp_package_version'),
}, sort_keys=True))
PY

# All three packaged services must bind loopback only by default.
for port in "$web_port" "$ai_port" "$cad_port"; do
    listener="$(ss -ltnH "sport = :$port")"
    if [[ -z "$listener" || "$listener" != *"127.0.0.1:$port"* || "$listener" == *"0.0.0.0:$port"* || "$listener" == *"[::]:$port"* ]]; then
        echo "Expected a loopback-only listener on $port, got: $listener" >&2
        exit 1
    fi
done

# The workshop is a large single-file bundle (~12 MiB); cap static transfers at
# 60s independently of service startup, browser and teardown deadlines.
curl --fail --silent --show-error --max-time 60 "http://127.0.0.1:${web_port}/" -o "$work_dir/dashboard.html"
curl --fail --silent --show-error --max-time 60 "http://127.0.0.1:${web_port}/workshop3d/" -o "$work_dir/workshop.html"
dashboard_sha="$(sha256sum "$work_dir/dashboard.html" | awk '{print $1}')"
workshop_sha="$(sha256sum "$work_dir/workshop.html" | awk '{print $1}')"
expected_dashboard_sha="$(sha256sum "$release/webui/dist/index.html" | awk '{print $1}')"
expected_workshop_sha="$(sha256sum "$release/ui/index.html" | awk '{print $1}')"
test "$dashboard_sha" = "$expected_dashboard_sha"
test "$workshop_sha" = "$expected_workshop_sha"

cad_venv="${SZM_CAD_VENV_DIR:-$profile/venvs/cad-exact}"
PYTHONPATH="$release:$release/ai_service" "$cad_venv/bin/python" - "$work_dir/plate-sketch.json" <<'PY'
import json, sys
from cad_kernel.sketch import Sketch
sketch = Sketch(name='plate-100x60')
sketch.add_point(0, 0, fixed=True, name='origin')
sketch.add_point(-1000, 0, fixed=True, name='hL')
sketch.add_point(1000, 0, fixed=True, name='hR')
sketch.add_point(0, -1000, fixed=True, name='vB')
sketch.add_point(0, 1000, fixed=True, name='vT')
hcl = sketch.add_line('hL', 'hR', construction=True)
vcl = sketch.add_line('vB', 'vT', construction=True)
sketch.add_point(-50, -30, name='p1')
sketch.add_point(50, -30, name='p2')
sketch.add_point(50, 30, name='p3')
sketch.add_point(-50, 30, name='p4')
sketch.add_line('p1', 'p2')
sketch.add_line('p2', 'p3')
sketch.add_line('p3', 'p4')
sketch.add_line('p4', 'p1')
sketch.add_constraint('symmetric', ['p1', 'p2', vcl])
sketch.add_constraint('symmetric', ['p4', 'p3', vcl])
sketch.add_constraint('symmetric', ['p1', 'p4', hcl])
sketch.add_constraint('symmetric', ['p2', 'p3', hcl])
sketch.add_constraint('distance', ['p1', 'p2'], value=100.0)
sketch.add_constraint('distance', ['p2', 'p3'], value=60.0)
with open(sys.argv[1], 'w', encoding='utf-8') as output:
    json.dump(sketch.to_dict(), output, allow_nan=False)
PY

# Exercise direct CAD, the new network-client alias, and the existing /api/cad route.
for route in /api/sketch/solve /cad/sketch/solve; do
    status="$(curl --silent --show-error --max-time 20 -H 'Content-Type: application/json' \
      --data-binary "@$work_dir/plate-sketch.json" -o "$work_dir/solve.json" -w '%{http_code}' \
      "http://127.0.0.1:${cad_port}${route}")"
    test "$status" = 200
    python3 - "$work_dir/solve.json" <<'PY'
import json,sys
j=json.load(open(sys.argv[1],encoding='utf-8'))
assert j['status']=='fully_constrained' and j['dof']==0, j
PY
done
for route in /api/sketch/solve /api/cad/sketch/solve; do
    status="$(curl --silent --show-error --max-time 20 -H 'Content-Type: application/json' \
      --data-binary "@$work_dir/plate-sketch.json" -o "$work_dir/solve-node.json" -w '%{http_code}' \
      "http://127.0.0.1:${web_port}${route}")"
    test "$status" = 200
    python3 - "$work_dir/solve-node.json" <<'PY'
import json,sys
j=json.load(open(sys.argv[1],encoding='utf-8'))
assert j['status']=='fully_constrained' and j['dof']==0, j
PY
done

make_extrusion_request() {
    local request_path="$1" distance="$2" unit="$3"
    python3 - "$work_dir/plate-sketch.json" "$request_path" "$distance" "$unit" <<'PY'
import json,sys
with open(sys.argv[1],encoding='utf-8') as source:
    body={'sketch':json.load(source),'distance':float(sys.argv[3])}
if sys.argv[4] != 'legacy': body['distance_unit']=sys.argv[4]
with open(sys.argv[2],'w',encoding='utf-8') as output: json.dump(body,output,allow_nan=False)
PY
}
assert_volume() {
    local url="$1" request_path="$2" expected="$3" output_path="$4"
    local status
    status="$(curl --silent --show-error --max-time 20 -H 'Content-Type: application/json' \
      --data-binary "@$request_path" -o "$output_path" -w '%{http_code}' "$url")"
    test "$status" = 200
    python3 - "$output_path" "$expected" <<'PY'
import json,math,sys
j=json.load(open(sys.argv[1],encoding='utf-8'))
expected=float(sys.argv[2])
assert j.get('ok') is True and math.isclose(j.get('volume_m3',float('nan')),expected,rel_tol=1e-8,abs_tol=1e-12), j
PY
}
make_extrusion_request "$work_dir/extrude-bare.json" 0.006 legacy
make_extrusion_request "$work_dir/extrude-mm.json" 6 mm
for route in /api/sketch/extrude /cad/sketch/extrude; do
    assert_volume "http://127.0.0.1:${cad_port}${route}" "$work_dir/extrude-bare.json" 0.000036 "$work_dir/direct-volume.json"
done
assert_volume "http://127.0.0.1:${web_port}/api/sketch/extrude" "$work_dir/extrude-bare.json" 0.000036 "$work_dir/node-volume.json"
assert_volume "http://127.0.0.1:${web_port}/api/cad/sketch/extrude" "$work_dir/extrude-bare.json" 0.000036 "$work_dir/node-legacy-volume.json"
assert_volume "http://127.0.0.1:${web_port}/api/sketch/extrude" "$work_dir/extrude-mm.json" 0.000036 "$work_dir/node-mm-volume.json"

make_extrusion_request "$work_dir/extrude-invalid.json" 6 inch
invalid_status="$(curl --silent --show-error --max-time 20 -H 'Content-Type: application/json' \
    --data-binary "@$work_dir/extrude-invalid.json" -o "$work_dir/invalid.json" -w '%{http_code}' \
    "http://127.0.0.1:${web_port}/api/sketch/extrude")"
test "$invalid_status" = 422
python3 - "$work_dir/invalid.json" <<'PY'
import json,sys
j=json.load(open(sys.argv[1],encoding='utf-8'))
detail=j.get('detail')
assert isinstance(detail,dict) and detail.get('code')=='invalid_distance_unit', j
PY

# Check an exact STEP exchange and reopen it with an independent OCP reader.
step_status="$(curl --silent --show-error --max-time 60 -H 'Content-Type: application/json' \
    -d '{"spec":{"kind":"box","length":10,"width":10,"height":10},"format":"step"}' \
    -o "$work_dir/cube.step" -w '%{http_code}' "http://127.0.0.1:${web_port}/api/cad/export")"
test "$step_status" = 200
grep -q 'ISO-10303-21' "$work_dir/cube.step"
PYTHONPATH="$release:$release/ai_service" "$cad_venv/bin/python" - "$work_dir/cube.step" <<'PY'
from pathlib import Path
import sys
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
path=Path(sys.argv[1])
reader=STEPControl_Reader()
assert reader.ReadFile(str(path)) == IFSelect_RetDone
assert reader.TransferRoots() > 0
shape=reader.OneShape()
assert not shape.IsNull() and BRepCheck_Analyzer(shape).IsValid()
props=GProp_GProps()
BRepGProp.VolumeProperties_s(shape,props)
assert abs(props.Mass()-1000.0) < 1e-6, props.Mass()
print('independent OCP STEP volume:', props.Mass(), 'mm^3')
PY

# The separate mesh-only environment must refuse STEP with a structured 501.
MESH_VENV="${SZM_MESH_VENV_DIR:-$profile/venvs/cad-mesh}"
if [[ -n "${SZM_MESH_PYTHON:-}" ]]; then
    MESH_PYTHON="$SZM_MESH_PYTHON"
else
    MESH_PYTHON="$MESH_VENV/bin/python"
    if [[ ! -x "$MESH_PYTHON" ]]; then
        "${SZM_PYTHON_BIN:-python3.12}" -m venv "$MESH_VENV"
        "$MESH_PYTHON" -m pip install --disable-pip-version-check -r "$release/cad_service/requirements-mesh-test.txt" pytest
    fi
fi
"$MESH_PYTHON" -m pip check
PYTHONPATH="$release:$release/ai_service" "$MESH_PYTHON" - <<'PY'
from fastapi.testclient import TestClient
from cad_service.main import STEP_CAPABLE, app
assert STEP_CAPABLE is False, 'mesh-only runtime unexpectedly loaded OCP'
response=TestClient(app).post('/cad/export',json={'spec':{'kind':'box','length':10,'width':10,'height':10},'format':'step'})
assert response.status_code==501, response.text
assert response.json()['detail']['code']=='exact_kernel_unavailable', response.text
print('mesh-only STEP refusal:', response.status_code, response.json()['detail']['code'])
PY

# Check the transient editor contract on the actual installed runtime.
python3 "$PROJECT_ROOT/scripts/check_sketch_units.py" --port "$cad_port"
python3 "$PROJECT_ROOT/scripts/check_sketch_units.py" --port "$web_port" --node

python3 "$PROJECT_ROOT/scripts/check_sketch_profiles.py" --plate "$work_dir/plate-sketch.json" \
    "http://127.0.0.1:$cad_port/api/sketch/extrude" "http://127.0.0.1:$cad_port/cad/sketch/extrude" \
    "http://127.0.0.1:$web_port/api/sketch/extrude" "http://127.0.0.1:$web_port/api/cad/sketch/extrude"

# Exercise the real package browser before shutting down the Node/CAD/AI stack.
# This checks both packaged HTML trees, splash/Settings identity, same-origin
# sketch traffic and same-origin asset/runtime failures.
SZM_PACKAGED_WEB_URL="http://127.0.0.1:${web_port}" \
node "$PROJECT_ROOT/new ui/scripts/smoke_packaged_web.mjs"
SZM_DASHBOARD_URL="http://127.0.0.1:${web_port}" \
SZM_PLAYWRIGHT_BASE_URL="http://127.0.0.1:${web_port}" \
SZM_CAD_SERVICE_URL="http://127.0.0.1:${cad_port}" \
npm --prefix "$PROJECT_ROOT/new ui" run test:e2e -- world-bounds.spec.ts \
    --reporter=line --retries=0 --output="$work_dir/world-bounds"

# The CAD/AI/Node processes are supervised by run-web.sh and must all exit cleanly.
stop_pid "$run_pid"
run_pid=""
for port in "$web_port" "$ai_port" "$cad_port"; do
    if ss -ltnH "sport = :$port" | grep -q .; then
        echo "Packaged service left a listener on port $port after shutdown." >&2
        exit 1
    fi
done

# Start only the packaged Node backend with CAD deliberately stopped; it must
# report 502 instead of silently substituting offline geometry.
node_cad_dead_port=$((cad_port + 1))
port_is_free "$node_cad_dead_port"
PERSIST_STATE=0 PORT="$node_stopped_port" HOST=127.0.0.1 \
  CAD_SERVICE_URL="http://127.0.0.1:${node_cad_dead_port}" \
  AI_SERVICE_URL="http://127.0.0.1:${ai_port}" \
  SZM_FORGE_DATA_DIR="$profile/stopped-node-data" \
  node "$release/webui/backend/server.js" >"$node_log" 2>&1 &
node_pid=$!
node_ready=0
for _ in $(seq 1 30); do
    if ! kill -0 "$node_pid" 2>/dev/null; then break; fi
    if curl --fail --silent --max-time 2 "http://127.0.0.1:${node_stopped_port}/health" >/dev/null 2>&1; then node_ready=1; break; fi
    sleep 1
done
test "$node_ready" -eq 1
stopped_status="$(curl --silent --show-error --max-time 10 -H 'Content-Type: application/json' \
  -d '{"sketch":{"units":"mm","entities":[]},"distance":0.006}' \
  -o "$work_dir/stopped-cad.json" -w '%{http_code}' \
  "http://127.0.0.1:${node_stopped_port}/api/sketch/extrude")"
test "$stopped_status" = 502
python3 - "$work_dir/stopped-cad.json" <<'PY'
import json,sys
j=json.load(open(sys.argv[1],encoding='utf-8'))
assert j.get('error')=='CAD kernel service unreachable',j
PY
stop_pid "$node_pid"
node_pid=""
if ss -ltnH "sport = :$node_stopped_port" | grep -q .; then
    echo "Node test server left a listener on port $node_stopped_port." >&2
    exit 1
fi

success=1
echo "Portable tarball web smoke passed (archive hash, exact CAD/STEP, mesh refusal, Node routes, UI hashes, browser assets, loopback, and shutdown)."
