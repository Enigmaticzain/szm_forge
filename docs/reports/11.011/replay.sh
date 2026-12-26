#!/usr/bin/env bash
# 11.011 · Replay mesh fallback and exact reader selection (report-only harness).
#
# Replays three protocol steps from agent_plans/sets/11/11.011.md against the
# current checkout, without editing any product file:
#   1. Start exact and mesh configurations independently.
#   2. Exercise occupied-port and absent-service cases.
#   3. Record capability, fallback and test verdict.
#
# Prerequisites (gitignored, local only):
#   .venv-cad   pinned exact runtime   (pip install -r cad_service/requirements.txt pytest httpx)
#   .glstub     load-time libGL stub   (scripts/build_libgl_stub.sh)
#   .venv       mesh-only runtime      (pip install -r cad_service/requirements-mesh.txt pytest httpx scipy)
#
# Usage:  bash docs/reports/11.011/replay.sh [evidence-dir]
# Output: one log per case plus summary.txt in the evidence dir.
# Exit:   0 when every case matched its expectation, 1 otherwise.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT" || exit 1
OUT="${1:-$ROOT/docs/reports/11.011/evidence}"
mkdir -p "$OUT" || exit 1

EXACT_PY="$ROOT/.venv-cad/bin/python"
MESH_PY="$ROOT/.venv/bin/python"
STUB="$ROOT/.glstub"
SUMMARY="$OUT/summary.txt"
: > "$SUMMARY"

REVISION="$(git rev-parse HEAD 2>/dev/null || echo unknown)"
BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)"
{
  echo "11.011 replay — $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "revision=$REVISION branch=$BRANCH"
  echo "host=$(uname -srm) python3=$(python3 --version 2>&1)"
} >> "$SUMMARY"

FAILURES=0
record() { # record <case-id> <PASS|FAIL|SKIP> <detail>
  printf '%s %s %s\n' "$1" "$2" "$3" >> "$SUMMARY"
  [ "$2" = "FAIL" ] && FAILURES=$((FAILURES + 1))
  echo "[11.011] $1 $2 — $3"
}

cleanup_pids=()
cleanup() {
  local pid
  for pid in "${cleanup_pids[@]:-}"; do kill "$pid" 2>/dev/null; done
  for pid in "${cleanup_pids[@]:-}"; do wait "$pid" 2>/dev/null; done
}
trap cleanup EXIT

# http_req METHOD URL BODY OUTPREFIX — writes PREFIX.status, PREFIX.headers,
# PREFIX.body (raw bytes; binary-safe). Status/headers keep replay checks off
# the body so multi-line or binary payloads cannot pollute them.
http_req() {
  python3 - "$1" "$2" "${3:-}" "$4" <<'PY'
import sys, urllib.request, urllib.error
method, url, body, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
req = urllib.request.Request(url, data=(body.encode() if body else None), method=method)
if body:
    req.add_header("content-type", "application/json")
status, text, hdrs = "ERR", b"", {}
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        status, text, hdrs = str(r.status), r.read(), dict(r.headers)
except urllib.error.HTTPError as e:
    status, text, hdrs = str(e.code), e.read(), dict(e.headers)
except Exception as e:
    text = f"{type(e).__name__}: {e}".encode()
open(out + ".status", "w").write(status)
open(out + ".body", "wb").write(text)
with open(out + ".headers", "w") as fh:
    for k, v in hdrs.items():
        fh.write(f"{k}: {v}\n")
print(status)
PY
}

status_of() { cat "$1.status"; }
body_of() { cat "$1.body"; }

# wait_health <port> <pidfile> — poll /cad/health until healthy or timeout.
wait_health() {
  local port="$1" pidfile="$2" i
  for i in $(seq 1 60); do
    kill -0 "$(cat "$pidfile" 2>/dev/null)" 2>/dev/null || return 1
    if python3 - "$port" <<'PY' 2>/dev/null
import json, sys, urllib.request
with urllib.request.urlopen(f"http://127.0.0.1:{sys.argv[1]}/cad/health", timeout=2) as r:
    d = json.load(r)
sys.exit(0 if d.get("status") == "healthy" and d.get("service") == "SZM_CAD_Kernel" else 1)
PY
    then return 0; fi
    sleep 0.5
  done
  return 1
}

start_service() { # start_service <python> <port> <tag> [LD_LIBRARY_PATH]
  local py="$1" port="$2" tag="$3" ld="${4:-}"
  local docdir log
  docdir="$(mktemp -d "${TMPDIR:-/tmp}/szm11011-docs-$tag.XXXXXXXX")"
  log="$OUT/service-$tag.log"
  if [ -n "$ld" ]; then
    LD_LIBRARY_PATH="$ld" SZM_CAD_DOCUMENT_DIR="$docdir" \
      "$py" -m uvicorn cad_service.main:app --app-dir "$ROOT" \
      --host 127.0.0.1 --port "$port" > "$log" 2>&1 &
  else
    SZM_CAD_DOCUMENT_DIR="$docdir" \
      "$py" -m uvicorn cad_service.main:app --app-dir "$ROOT" \
      --host 127.0.0.1 --port "$port" > "$log" 2>&1 &
  fi
  echo "$!" > "$log.pid"
  echo "$docdir" > "$log.docdir"
  cleanup_pids+=("$(cat "$log.pid")")
  wait_health "$port" "$log.pid"
}

stop_service() { # stop_service <tag>
  local tag="$1"
  local log="$OUT/service-$tag.log" pid docdir
  pid="$(cat "$log.pid" 2>/dev/null || true)"
  if [ -n "$pid" ]; then kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null; fi
  docdir="$(cat "$log.docdir" 2>/dev/null || true)"
  if [ -n "$docdir" ]; then rm -rf "$docdir" 2>/dev/null; fi
  rm -f "$log.pid" "$log.docdir"
}

BOX_JSON='{"spec":{"kind":"box","length":10,"width":10,"height":10}}'
STEP_JSON='{"spec":{"kind":"box","length":10,"width":10,"height":10},"format":"step"}'
STL_JSON='{"spec":{"kind":"box","length":10,"width":10,"height":10},"format":"stl"}'

# ---------------------------------------------------------------------------
# Step 1a — EXACT configuration, independently started.
# ---------------------------------------------------------------------------
echo "== exact configuration =="

if [ ! -x "$EXACT_PY" ]; then
  record "E0" "FAIL" ".venv-cad missing — exact environment not prepared"
else
  # E1: capability probe with the pinned kernel + libGL stub.
  if LD_LIBRARY_PATH="$STUB" "$EXACT_PY" -m cad_service.capability \
      > "$OUT/E1-capability-exact.json" 2> "$OUT/E1-capability-exact.err"; then
    E1_RC=0
  else E1_RC=$?; fi
  if [ "$E1_RC" -eq 0 ] \
     && grep -q '"exact_brep": true' "$OUT/E1-capability-exact.json" \
     && grep -q '"step_round_trip": true' "$OUT/E1-capability-exact.json" \
     && grep -q '"selected_backend": "opencascade"' "$OUT/E1-capability-exact.json" \
     && grep -q '"representation": "exact_brep"' "$OUT/E1-capability-exact.json"; then
    record "E1" "PASS" "capability probe exit=0; exact_brep=true step_round_trip=true backend=opencascade representation=exact_brep"
  else
    record "E1" "FAIL" "capability probe exit=$E1_RC (see E1-capability-exact.json/.err)"
  fi

  # E2: exact service — health endpoint reports the exact kernel.
  if start_service "$EXACT_PY" 18010 exact "$STUB"; then
    http_req GET "http://127.0.0.1:18010/cad/health" "" "$OUT/E2-health-exact" >/dev/null
    http_req GET "http://127.0.0.1:18010/cad/capabilities" "" "$OUT/E2-capabilities-exact" >/dev/null
    if [ "$(status_of "$OUT/E2-health-exact")" = 200 ] \
       && grep -q '"kernel":"opencascade"' "$OUT/E2-health-exact.body" \
       && grep -q '"step_capable":true' "$OUT/E2-health-exact.body" \
       && grep -q '"representation":"exact_brep"' "$OUT/E2-health-exact.body"; then
      record "E2" "PASS" "GET /cad/health -> 200 kernel=opencascade step_capable=true representation=exact_brep"
    else
      record "E2" "FAIL" "health response wrong (status=$(status_of "$OUT/E2-health-exact"); see E2-health-exact.body)"
    fi

    # E3: exact STEP export and exact mass properties.
    http_req POST "http://127.0.0.1:18010/cad/export" "$STEP_JSON" "$OUT/E3-step-export-exact" >/dev/null
    http_req POST "http://127.0.0.1:18010/cad/mass-properties" "$BOX_JSON" "$OUT/E3-mass-exact" >/dev/null
    E3_STATUS="$(status_of "$OUT/E3-step-export-exact")"
    if [ "$E3_STATUS" = 200 ] && head -c 40 "$OUT/E3-step-export-exact.body" | grep -q "ISO-10303-21"; then
      cp "$OUT/E3-step-export-exact.body" "$OUT/E3-box10-exact.step"
      record "E3a" "PASS" "POST /cad/export step -> 200 ISO-10303-21 bytes ($(wc -c < "$OUT/E3-step-export-exact.body") bytes; saved E3-box10-exact.step)"
    else
      record "E3a" "FAIL" "STEP export status=$E3_STATUS (see E3-step-export-exact.body)"
    fi
    if grep -q '"measurement_method":"OpenCascade_GProp"' "$OUT/E3-mass-exact.body" \
       && grep -q '"exact":true' "$OUT/E3-mass-exact.body" \
       && grep -q '"geometry_representation":"exact_brep"' "$OUT/E3-mass-exact.body"; then
      record "E3b" "PASS" "mass-properties exact=true method=OpenCascade_GProp representation=exact_brep"
    else
      record "E3b" "FAIL" "exact mass-properties labels wrong (see E3-mass-exact.body)"
    fi

    # E4: exact runtime labels mesh exports honestly (never as exact topology).
    http_req POST "http://127.0.0.1:18010/cad/export" "$STL_JSON" "$OUT/E4-stl-export-exact" >/dev/null
    E4_STATUS="$(status_of "$OUT/E4-stl-export-exact")"
    E4_LABEL="$(awk -F': ' 'tolower($1)=="x-szm-geometry-representation"{print $2}' "$OUT/E4-stl-export-exact.headers" | tr -d '\r')"
    E4_KERNEL="$(awk -F': ' 'tolower($1)=="x-szm-kernel"{print $2}' "$OUT/E4-stl-export-exact.headers" | tr -d '\r')"
    if [ "$E4_STATUS" = 200 ] && [ "$E4_LABEL" = "tessellated_from_exact_brep" ] && [ "$E4_KERNEL" = "opencascade" ]; then
      record "E4" "PASS" "stl export -> 200 header x-szm-geometry-representation=tessellated_from_exact_brep x-szm-kernel=opencascade"
    else
      record "E4" "FAIL" "stl export status=$E4_STATUS label='$E4_LABEL' kernel='$E4_KERNEL' (see E4-stl-export-exact.headers)"
    fi

    stop_service exact
  else
    record "E2" "FAIL" "exact service did not become healthy on 18010 (see service-exact.log)"
    for c in E3a E3b E4; do record "$c" "FAIL" "not run — exact service down"; done
  fi

  # X1: pinned exact venv WITHOUT the libGL stub — the missing-kernel control.
  if "$EXACT_PY" -c "import cadquery" > "$OUT/X1-import-nostub.out" 2>&1; then
    record "X1" "FAIL" "cadquery imported without libGL — missing-kernel control did not fail"
  else
    X1_ERR="$(tail -1 "$OUT/X1-import-nostub.out")"
    if printf '%s' "$X1_ERR" | grep -q "libGL.so.1"; then
      if "$EXACT_PY" -m cad_service.capability > "$OUT/X1-capability-nostub.json" 2>&1; then X1_RC=0; else X1_RC=$?; fi
      if [ "$X1_RC" -eq 2 ] && grep -q '"exact_brep": false' "$OUT/X1-capability-nostub.json" \
         && grep -q '"selected_backend": "manifold"' "$OUT/X1-capability-nostub.json"; then
        record "X1" "PASS" "pinned exact venv without libGL: import fails (libGL.so.1); capability exit=2 exact_brep=false backend=manifold"
      else
        record "X1" "FAIL" "import failed but capability exit=$X1_RC (see X1-capability-nostub.json)"
      fi
    else
      record "X1" "FAIL" "import failed for another reason: $X1_ERR"
    fi
  fi
fi

# ---------------------------------------------------------------------------
# Step 1b — MESH configuration, independently started (no CadQuery installed).
# ---------------------------------------------------------------------------
echo "== mesh configuration =="

if [ ! -x "$MESH_PY" ]; then
  record "M0" "FAIL" ".venv missing — mesh environment not prepared"
else
  # M1: capability probe in the mesh-only environment (must refuse exact claims).
  if "$MESH_PY" -m cad_service.capability > "$OUT/M1-capability-mesh.json" 2> "$OUT/M1-capability-mesh.err"; then M1_RC=0; else M1_RC=$?; fi
  if [ "$M1_RC" -eq 2 ] && grep -q '"exact_brep": false' "$OUT/M1-capability-mesh.json" \
     && grep -q '"selected_backend": "manifold"' "$OUT/M1-capability-mesh.json" \
     && grep -q '"representation": "triangulated_solid"' "$OUT/M1-capability-mesh.json" \
     && grep -q '"mesh_fallback": true' "$OUT/M1-capability-mesh.json"; then
    record "M1" "PASS" "capability probe exit=2; exact_brep=false backend=manifold representation=triangulated_solid mesh_fallback=true"
  else
    record "M1" "FAIL" "capability probe exit=$M1_RC (see M1-capability-mesh.json/.err)"
  fi

  # M2: mesh service — health reports honest fallback.
  if start_service "$MESH_PY" 18011 mesh; then
    http_req GET "http://127.0.0.1:18011/cad/health" "" "$OUT/M2-health-mesh" >/dev/null
    http_req GET "http://127.0.0.1:18011/cad/capabilities" "" "$OUT/M2-capabilities-mesh" >/dev/null
    if [ "$(status_of "$OUT/M2-health-mesh")" = 200 ] \
       && grep -q '"kernel":"manifold"' "$OUT/M2-health-mesh.body" \
       && grep -q '"step_capable":false' "$OUT/M2-health-mesh.body" \
       && grep -q '"representation":"triangulated_solid"' "$OUT/M2-health-mesh.body"; then
      record "M2" "PASS" "GET /cad/health -> 200 kernel=manifold step_capable=false representation=triangulated_solid"
    else
      record "M2" "FAIL" "health response wrong (status=$(status_of "$OUT/M2-health-mesh"); see M2-health-mesh.body)"
    fi

    # M3: missing kernel cannot produce an exact-geometry pass — STEP is 501.
    http_req POST "http://127.0.0.1:18011/cad/export" "$STEP_JSON" "$OUT/M3-step-export-mesh" >/dev/null
    M3_STATUS="$(status_of "$OUT/M3-step-export-mesh")"
    if [ "$M3_STATUS" = 501 ] && grep -q '"code":"exact_kernel_unavailable"' "$OUT/M3-step-export-mesh.body" \
       && grep -q '"step_capable":false' "$OUT/M3-step-export-mesh.body"; then
      record "M3" "PASS" "POST /cad/export step -> 501 code=exact_kernel_unavailable step_capable=false"
    else
      record "M3" "FAIL" "STEP export status=$M3_STATUS (see M3-step-export-mesh.body)"
    fi

    # M4: fallback measurement is visible and never labelled exact.
    http_req POST "http://127.0.0.1:18011/cad/mass-properties" "$BOX_JSON" "$OUT/M4-mass-mesh" >/dev/null
    if grep -q '"measurement_method":"mesh_integration"' "$OUT/M4-mass-mesh.body" \
       && grep -q '"geometry_representation":"triangulated_solid"' "$OUT/M4-mass-mesh.body" \
       && grep -q '"exact":false' "$OUT/M4-mass-mesh.body"; then
      record "M4" "PASS" "mass-properties exact=false method=mesh_integration representation=triangulated_solid"
    else
      record "M4" "FAIL" "fallback mass-properties labels wrong (see M4-mass-mesh.body)"
    fi

    # M5: mesh export carries honest representation headers.
    http_req POST "http://127.0.0.1:18011/cad/export" "$STL_JSON" "$OUT/M5-stl-export-mesh" >/dev/null
    M5_STATUS="$(status_of "$OUT/M5-stl-export-mesh")"
    M5_LABEL="$(awk -F': ' 'tolower($1)=="x-szm-geometry-representation"{print $2}' "$OUT/M5-stl-export-mesh.headers" | tr -d '\r')"
    M5_KERNEL="$(awk -F': ' 'tolower($1)=="x-szm-kernel"{print $2}' "$OUT/M5-stl-export-mesh.headers" | tr -d '\r')"
    if [ "$M5_STATUS" = 200 ] && [ "$M5_LABEL" = "triangulated_solid_fallback" ] && [ "$M5_KERNEL" = "manifold" ]; then
      record "M5" "PASS" "stl export -> 200 header x-szm-geometry-representation=triangulated_solid_fallback x-szm-kernel=manifold"
    else
      record "M5" "FAIL" "stl export status=$M5_STATUS label='$M5_LABEL' kernel='$M5_KERNEL' (see M5-stl-export-mesh.headers)"
    fi

    stop_service mesh
  else
    record "M2" "FAIL" "mesh service did not become healthy on 18011 (see service-mesh.log)"
    for c in M3 M4 M5; do record "$c" "FAIL" "not run — mesh service down"; done
  fi
fi

# ---------------------------------------------------------------------------
# Step 1c — test verdict for both configurations (fallback visibility included).
# ---------------------------------------------------------------------------
echo "== test verdicts =="
if [ -x "$EXACT_PY" ] && [ -d "$STUB" ]; then
  LD_LIBRARY_PATH="$STUB" "$EXACT_PY" -m pytest -q \
    tests/test_cad_capability_probe.py tests/test_cad_service_contract.py \
    > "$OUT/E5-pytest-exact.txt" 2>&1
  E5_RC=$?
  E5_TAIL="$(tail -3 "$OUT/E5-pytest-exact.txt" | tr '\n' ' ' | sed 's/[[:space:]]*$//')"
  if [ "$E5_RC" -eq 0 ]; then
    record "E5" "PASS" "pytest capability+contract in exact env exit=0 — $E5_TAIL"
  else
    record "E5" "FAIL" "pytest exact env exit=$E5_RC — $E5_TAIL"
  fi
else
  record "E5" "SKIP" "exact environment unavailable"
fi

if [ -x "$MESH_PY" ]; then
  "$MESH_PY" -m pytest -q tests/test_cad_capability_probe.py tests/test_cad_service_contract.py \
    > "$OUT/M6-pytest-mesh.txt" 2>&1
  M6_RC=$?
  M6_TAIL="$(tail -3 "$OUT/M6-pytest-mesh.txt" | tr '\n' ' ' | sed 's/[[:space:]]*$//')"
  if [ "$M6_RC" -eq 0 ]; then
    record "M6" "PASS" "pytest capability+contract in mesh env exit=0 — $M6_TAIL (exact-only cases must be skipped, not passed)"
  else
    record "M6" "FAIL" "pytest mesh env exit=$M6_RC — $M6_TAIL"
  fi
else
  record "M6" "SKIP" "mesh environment unavailable"
fi

# ---------------------------------------------------------------------------
# Step 2a — occupied port: a stale listener must not answer the product probe.
# ---------------------------------------------------------------------------
echo "== occupied port =="
DUMMY_LOG="$OUT/O1-stale-dummy.log"
: > "$DUMMY_LOG"
python3 - 8010 "$DUMMY_LOG" <<'PY' &
import json, sys
from http.server import BaseHTTPRequestHandler
from socketserver import TCPServer

port, log_path = int(sys.argv[1]), sys.argv[2]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        with open(log_path, "a") as fh:
            fh.write(f"GET {self.path}\n")
        if self.path in ("/cad/health", "/health"):
            # Deliberately STALE/fake answer: claims an exact kernel that is
            # not running. The product must never let this answer a probe.
            body = json.dumps({
                "status": "healthy", "service": "SZM_CAD_Kernel",
                "kernel": "opencascade", "step_capable": True,
                "note": "stale occupant — not the issued CAD service",
            }).encode()
        else:
            body = b"{}"
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

TCPServer.allow_reuse_address = True
srv = TCPServer(("127.0.0.1", port), Handler)
srv.serve_forever()
PY
DUMMY_PID=$!
cleanup_pids+=("$DUMMY_PID")
sleep 0.5

# Capture what the stale occupant would answer (for the record only).
http_req GET "http://127.0.0.1:8010/cad/health" "" "$OUT/O1-stale-answer" >/dev/null
if ! kill -0 "$DUMMY_PID" 2>/dev/null; then
  record "O1" "FAIL" "stale dummy failed to occupy 8010"
else
  # The product's isolated-start guard must refuse before any probe is sent.
  SZM_CAD_TEST_PYTHON="$MESH_PY" bash scripts/with_cad_service.sh true \
    > "$OUT/O1-with-cad-service.out" 2>&1
  O1_RC=$?
  O1_HITS="$(grep -c 'GET /cad/health' "$DUMMY_LOG" 2>/dev/null || echo 0)"
  if [ "$O1_RC" -ne 0 ] && grep -q "Cannot start isolated CAD reader on 8010" "$OUT/O1-with-cad-service.out"; then
    if [ "$O1_HITS" -le 1 ]; then  # <=1 = only our own capture above
      record "O1" "PASS" "with_cad_service.sh refused occupied 8010 (exit=$O1_RC); stale occupant received no readiness probe (health GETs=$O1_HITS)"
    else
      record "O1" "FAIL" "refused, but stale dummy logged $O1_HITS health GETs (expected <=1)"
    fi
  else
    record "O1" "FAIL" "with_cad_service.sh exit=$O1_RC did not refuse occupied port (see O1-with-cad-service.out)"
  fi
  kill "$DUMMY_PID" 2>/dev/null
  wait "$DUMMY_PID" 2>/dev/null
fi

# ---------------------------------------------------------------------------
# Step 2b — absent service: probes report unreachable, never exact.
# ---------------------------------------------------------------------------
echo "== absent service =="
http_req GET "http://127.0.0.1:18012/cad/health" "" "$OUT/A1-absent-probe" >/dev/null
A1_STATUS="$(status_of "$OUT/A1-absent-probe")"
A1_BODY="$(cat "$OUT/A1-absent-probe.body")"
if [ "$A1_STATUS" = "ERR" ] && printf '%s' "$A1_BODY" | grep -qE "URLError|ConnectionRefusedError|ConnectionError" \
   && ! printf '%s' "$A1_BODY" | grep -q "step_capable"; then
  record "A1" "PASS" "probe on absent 18012 -> ERR $A1_BODY (no capability answer possible)"
else
  record "A1" "FAIL" "unexpected absent-service answer: status=$A1_STATUS $A1_BODY"
fi

# ---------------------------------------------------------------------------
# Step 2c — requirement gates: missing kernel cannot satisfy the exact gate.
# ---------------------------------------------------------------------------
echo "== requirement gates =="
if [ -x "$MESH_PY" ]; then
  SZM_REQUIRE_MESH=1 SZM_CAD_TEST_PYTHON="$MESH_PY" \
    bash scripts/with_cad_service.sh true > "$OUT/G1-require-mesh.out" 2>&1
  G1_RC=$?
  if [ "$G1_RC" -eq 0 ]; then
    record "G1" "PASS" "SZM_REQUIRE_MESH=1 in mesh env: readiness accepted honest fallback (exit=0)"
  else
    record "G1" "FAIL" "SZM_REQUIRE_MESH=1 in mesh env exit=$G1_RC (see G1-require-mesh.out)"
  fi

  SZM_REQUIRE_EXACT=1 SZM_CAD_TEST_PYTHON="$MESH_PY" \
    bash scripts/with_cad_service.sh true > "$OUT/G2-require-exact-mesh.out" 2>&1
  G2_RC=$?
  if [ "$G2_RC" -ne 0 ] && grep -q "AssertionError" "$OUT/G2-require-exact-mesh.out"; then
    record "G2" "PASS" "SZM_REQUIRE_EXACT=1 in mesh env refused (exit=$G2_RC, readiness assertion on step_capable)"
  else
    record "G2" "FAIL" "SZM_REQUIRE_EXACT=1 in mesh env exit=$G2_RC — missing kernel passed the exact gate (see G2-require-exact-mesh.out)"
  fi
else
  record "G1" "SKIP" "mesh environment unavailable"
  record "G2" "SKIP" "mesh environment unavailable"
fi

if [ -x "$EXACT_PY" ] && [ -d "$STUB" ]; then
  SZM_REQUIRE_EXACT=1 SZM_CAD_TEST_PYTHON="$EXACT_PY" LD_LIBRARY_PATH="$STUB" \
    bash scripts/with_cad_service.sh true > "$OUT/G3-require-exact.out" 2>&1
  G3_RC=$?
  if [ "$G3_RC" -eq 0 ] && grep -q "CAD reader opencascade" "$OUT/G3-require-exact.out"; then
    record "G3" "PASS" "SZM_REQUIRE_EXACT=1 in exact env: readiness accepted exact kernel (exit=0)"
  else
    record "G3" "FAIL" "SZM_REQUIRE_EXACT=1 in exact env exit=$G3_RC (see G3-require-exact.out)"
  fi
else
  record "G3" "SKIP" "exact environment unavailable"
fi

# Normalize machine-specific workspace prefixes in captured logs (evidence hygiene).
grep -rl "$ROOT" "$OUT" 2>/dev/null | while IFS= read -r f; do
  sed -i "s|$ROOT|<repo-root>|g" "$f"
done

# ---------------------------------------------------------------------------
{
  echo ""
  echo "failures=$FAILURES"
} >> "$SUMMARY"
echo "== summary =="
cat "$SUMMARY"
[ "$FAILURES" -eq 0 ]
