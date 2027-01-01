#!/usr/bin/env bash
set -Eeuo pipefail

# Surface the exact failing line as a GitHub annotation when running in CI
# (readable through the Checks API); prints nothing extra elsewhere.
if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    trap 'printf "::error title=smoke failure at line %s::%s\n" "$LINENO" "${BASH_COMMAND:0:600}" >&2' ERR
fi

# SZM Forge desktop smoke + CPU-first offline resource benchmark (plan 7.002).
#
# The whole run re-execs itself inside a network namespace that contains only
# loopback (SZM_SMOKE_NETNS=1), so the application, the Playwright browser and
# every check execute with network access disabled: there is no route and no
# interface other than lo.  Set SZM_SMOKE_NETNS=0 only for local debugging; the
# run then records isolation=disabled and the enforcement gate refuses it.
#
# Benchmark outputs (machine config, artifact digest, cold/warm timings, RSS and
# CPU samples, frame times, plate/pattern/solver/cancellation costs) are merged
# into bench.json by bench_tool.  Set SZM_SMOKE_BENCH_OUT=<dir> to keep the
# results (plus the Playwright cold-start trace) and SZM_SMOKE_BENCH_ENFORCE=1
# to fail the run when a declared regression threshold is exceeded.
# Thresholds (env, defaults in bench_tool):
#   SZM_SMOKE_BENCH_MAX_COLD_MS  SZM_SMOKE_BENCH_MAX_WARM_MS
#   SZM_SMOKE_BENCH_MAX_APP_PEAK_MB  SZM_SMOKE_BENCH_MAX_FRAME_P95_MS
#   SZM_SMOKE_BENCH_MAX_CANCEL_MS  SZM_SMOKE_BENCH_MAX_PATTERN_TOTAL_MS
#
# Standalone gate (used by CI controls, no app launch):
#   bash scripts/smoke_desktop_linux.sh --bench-gate path/to/bench.json

# ---------------------------------------------------------------------------
# Shared benchmark helper (python on stdin).  Modes:
#   init <bench_dir> <artifact> <revision> <isolation>
#   event <bench_dir> <name> <value>
#   marker <bench_dir> <name>
#   finalize <bench_dir> [--enforce|--best-effort]
#   gate <bench.json>
# ---------------------------------------------------------------------------
bench_tool() {
    python3 - "$@" <<'PYEOF'
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "szm-forge.bench/1"


# Budgets are set from the first enforced observations on the reference
# machine (see docs/engineering/RESOURCE_BUDGET.md): cold774-4393 ms,
# warm261-529 ms, app VmHWM18-206 MB, scene p9567-117 ms, cancel54-57 ms,
# pattern5-8 ms. Limits keep roughly3x headroom for shared-runner variance.
def thresholds():
    return {
        "cold_ready_ms": int(os.environ.get("SZM_SMOKE_BENCH_MAX_COLD_MS", "12000")),
        "warm_ready_ms": int(os.environ.get("SZM_SMOKE_BENCH_MAX_WARM_MS", "5000")),
        "app_peak_rss_mb": int(os.environ.get("SZM_SMOKE_BENCH_MAX_APP_PEAK_MB", "512")),
        "frame_p95_ms": int(os.environ.get("SZM_SMOKE_BENCH_MAX_FRAME_P95_MS", "180")),
        "cancel_latency_ms": int(os.environ.get("SZM_SMOKE_BENCH_MAX_CANCEL_MS", "500")),
        "pattern_total_ms": int(os.environ.get("SZM_SMOKE_BENCH_MAX_PATTERN_TOTAL_MS", "1000")),
    }


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def machine_info():
    info = {
        "kernel": platform.release(),
        "arch": platform.machine(),
        "python": platform.python_version(),
    }
    try:
        with open("/etc/os-release", encoding="utf-8") as stream:
            for line in stream:
                if line.startswith("PRETTY_NAME="):
                    info["os"] = line.split("=", 1)[1].strip().strip('"')
                    break
    except OSError:
        info["os"] = platform.platform()
    cpu_model = "unknown"
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as stream:
            for line in stream:
                if line.startswith("model name"):
                    cpu_model = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    info["cpu_model"] = cpu_model
    info["cpu_cores"] = os.cpu_count()
    try:
        with open("/proc/meminfo", encoding="ascii") as stream:
            for line in stream:
                if line.startswith("MemTotal:"):
                    info["ram_bytes"] = int(line.split()[1]) * 1024
                    break
    except OSError:
        info["ram_bytes"] = None
    try:
        info["node"] = subprocess.run(
            ["node", "--version"], capture_output=True, text=True, timeout=15
        ).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        info["node"] = None
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW", "GITHUB_SHA"):
        value = os.environ.get(key)
        if value:
            info[key.lower()] = value
    return info


def net_interfaces():
    names = []
    try:
        with open("/proc/net/dev", encoding="ascii") as stream:
            for line in stream.read().splitlines()[2:]:
                names.append(line.split(":")[0].strip())
    except OSError:
        pass
    return sorted(names)


def lo_bytes():
    rx = tx = None
    try:
        with open("/proc/net/dev", encoding="ascii") as stream:
            for line in stream.read().splitlines()[2:]:
                name, rest = line.split(":", 1)
                if name.strip() == "lo":
                    fields = rest.split()
                    rx, tx = int(fields[0]), int(fields[8])
    except (OSError, IndexError, ValueError):
        pass
    return {"rx": rx, "tx": tx}


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, ValueError):
        return default


def read_jsonl(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        pass
    except OSError:
        pass
    return rows


def append_jsonl(path, payload):
    with open(path, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(payload, separators=(",", ":")) + "\n")
        stream.flush()


def evaluate(bench, limits):
    """Regression checks shared by finalize (enforce) and --bench-gate."""
    startup = bench.get("startup") or {}
    memory = bench.get("memory") or {}
    frames = bench.get("frames") or {}
    workloads = bench.get("workloads") or {}
    network = bench.get("network") or {}
    probe = bench.get("ui_probe") or {}

    frame_p95 = None
    for key in ("scene", "idle"):
        value = (frames.get(key) or {}).get("p95_ms")
        if value is not None:
            frame_p95 = value
            break

    checks = [
        {"name": "cold_ready_ms", "value": startup.get("cold_ready_ms"),
         "limit": limits["cold_ready_ms"]},
        {"name": "warm_ready_ms", "value": startup.get("warm_ready_ms"),
         "limit": limits["warm_ready_ms"]},
        # Gate on the kernel's VmHWM high-water mark:200 ms sampling can
        # miss the short startup transient that the sampled peak undercounts.
        {"name": "app_peak_rss_mb",
         "value": (memory.get("peak_app_vmrss_high_water_mb")
                   if memory.get("peak_app_vmrss_high_water_mb") is not None
                   else memory.get("peak_app_rss_mb")),
         "limit": limits["app_peak_rss_mb"]},
        {"name": "frame_p95_ms", "value": frame_p95,
         "limit": limits["frame_p95_ms"]},
        {"name": "cancel_latency_ms",
         "value": (workloads.get("cancel") or {}).get("latency_ms"),
         "limit": limits["cancel_latency_ms"]},
        {"name": "pattern_total_ms",
         "value": (workloads.get("pattern") or {}).get("total_ms"),
         "limit": limits["pattern_total_ms"]},
    ]
    for check in checks:
        value = check["value"]
        check["ok"] = (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and value <= check["limit"]
        )
    checks.append({
        "name": "network_isolation",
        "value": (
            f"{network.get('isolation')} "
            f"(external interfaces: {network.get('external_interfaces')})"
        ),
        "limit": "netns with no external interfaces",
        "ok": network.get("isolation") == "netns"
        and not network.get("external_interfaces"),
    })
    checks.append({
        "name": "fixture_restored_after_reopen",
        "value": probe.get("fixture_restored"),
        "limit": True,
        "ok": probe.get("fixture_restored") is True,
    })
    return checks


def print_checks(checks):
    for check in checks:
        status = "OK  " if check["ok"] else "FAIL"
        print(f"  [{status}] {check['name']}: {check['value']} (limit {check['limit']})")


def write_summary_md(bench, checks):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    lines = ["", "### SZM Forge desktop resource benchmark (7.002)", ""]
    lines.append("| Metric | Measured | Budget | Status |")
    lines.append("|---|---:|---:|---|")
    for check in checks:
        lines.append(
            f"| {check['name']} | {check['value']} | {check['limit']} | "
            f"{'pass' if check['ok'] else '**FAIL**'} |"
        )
    machine = bench.get("machine") or {}
    artifact = bench.get("artifact") or {}
    lines.append("")
    lines.append(
        f"- Machine: {machine.get('os')} · {machine.get('cpu_model')} · "
        f"{machine.get('cpu_cores')} cores · {machine.get('ram_bytes')} bytes RAM"
    )
    lines.append(
        f"- Artifact: `{artifact.get('path')}` sha256 `{artifact.get('sha256')}` "
        f"({artifact.get('size_bytes')} bytes) revision `{bench.get('revision')}`"
    )
    lines.append(f"- Isolation: {(bench.get('network') or {}).get('isolation')}")
    with open(summary_path, "a", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


def mode_init(bench_dir, artifact, revision, isolation):
    bench_dir = Path(bench_dir)
    bench_dir.mkdir(parents=True, exist_ok=True)
    artifact_info = {"path": artifact, "exists": os.path.isfile(artifact)}
    if artifact_info["exists"]:
        artifact_info["size_bytes"] = os.path.getsize(artifact)
        artifact_info["sha256"] = sha256_file(artifact)
        artifact_info["kind"] = (
            "appimage" if artifact.endswith(".AppImage") else "elf-binary"
        )
    if not revision:
        try:
            revision = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True, text=True, timeout=15, check=True,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            revision = None
    meta = {
        "schema": SCHEMA,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": machine_info(),
        "artifact": artifact_info,
        "revision": revision or None,
        "network": {
            "isolation": "netns" if isolation == "1" else "disabled",
            "interfaces_at_start": net_interfaces(),
            "lo_bytes_at_start": lo_bytes(),
        },
        "thresholds": thresholds(),
        "pattern_count": int(os.environ.get("SZM_BENCH_PATTERN_COUNT", "8")),
    }
    with open(bench_dir / "meta.json", "w", encoding="utf-8") as stream:
        json.dump(meta, stream, indent=2, sort_keys=True)
        stream.write("\n")


def mode_event(bench_dir, name, value):
    try:
        value = float(value)
        if value.is_integer():
            value = int(value)
    except (TypeError, ValueError):
        pass
    append_jsonl(Path(bench_dir) / "events.jsonl",
                 {"kind": "event", "name": name, "value": value,
                  "t": time.time()})


def mode_marker(bench_dir, name):
    append_jsonl(Path(bench_dir) / "events.jsonl",
                 {"kind": "marker", "name": name, "t": time.time()})


def build_bench(bench_dir):
    bench_dir = Path(bench_dir)
    meta = read_json(bench_dir / "meta.json", {})
    events = read_jsonl(bench_dir / "events.jsonl")
    samples = read_jsonl(bench_dir / "samples.jsonl")
    probe = read_json(bench_dir / "probe.json", {})
    plate = read_json(bench_dir / "plate.json", {})
    pattern = read_json(bench_dir / "pattern.json", {})
    cancel = read_json(bench_dir / "cancel.json", {})
    fea = read_json(bench_dir / "fea.json", {})
    project_fixture = read_json(bench_dir / "project_fixture.json", {})

    scalars = {e["name"]: e["value"] for e in events if e.get("kind") == "event"}
    markers = {e["name"]: e["t"] for e in events if e.get("kind") == "marker"}

    # ---- memory / CPU from /proc samples --------------------------------
    memory = {"samples": len(samples)}
    if samples:
        ready_t = markers.get("ready")
        workloads_start_t = markers.get("workloads_start")
        cold_stop_t = markers.get("cold_stop")

        def app_kb(sample):
            return sample.get("app_kb")

        idle = None
        if ready_t is not None:
            for sample in samples:
                if sample.get("t", 0) >= ready_t and (
                    workloads_start_t is None or sample.get("t", 0) < workloads_start_t
                ):
                    if app_kb(sample):
                        idle = sample
                        break
        steady = None
        if cold_stop_t is not None:
            for sample in reversed(samples):
                if sample.get("t", 0) < cold_stop_t and app_kb(sample):
                    steady = sample
                    break

        clock_ticks = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        cpu_seconds = 0.0
        previous = None
        for sample in samples:
            ticks = sample.get("app_ticks")
            if (
                previous is not None
                and ticks is not None
                and previous.get("app_ticks") is not None
                and previous.get("app_pid") == sample.get("app_pid")
                and ticks >= previous["app_ticks"]
            ):
                cpu_seconds += (ticks - previous["app_ticks"]) / clock_ticks
            if ticks is not None:
                previous = sample

        app_rss_values = [v for v in (app_kb(s) for s in samples) if v]
        memory.update({
            "idle_app_rss_mb": round(app_kb(idle) / 1024, 1) if idle and app_kb(idle) else None,
            "steady_app_rss_mb": round(app_kb(steady) / 1024, 1) if steady and app_kb(steady) else None,
            "peak_app_rss_mb": (
                round(max(app_rss_values) / 1024, 1) if app_rss_values else None
            ),
            "peak_app_vmrss_high_water_mb": round(
                max((s.get("app_hwm_kb") or 0) for s in samples) / 1024, 1
            ),
            "peak_process_tree_rss_mb": round(
                max((s.get("tree_kb") or 0) for s in samples) / 1024, 1
            ),
            "peak_browser_rss_mb": round(
                max((s.get("browser_kb") or 0) for s in samples) / 1024, 1
            ),
            "peak_xvfb_rss_mb": round(
                max((s.get("xvfb_kb") or 0) for s in samples) / 1024, 1
            ),
            "app_cpu_seconds": round(cpu_seconds, 2),
            "sample_interval_ms": 200,
        })

    network = dict(meta.get("network") or {})
    network["interfaces_at_end"] = net_interfaces()
    network["lo_bytes_at_end"] = lo_bytes()
    external = [
        name for name in network.get("interfaces_at_end", [])
        if name not in ("lo",)
    ]
    network["external_interfaces"] = external
    start_lo = network.get("lo_bytes_at_start") or {}
    end_lo = network.get("lo_bytes_at_end") or {}
    if start_lo.get("rx") is not None and end_lo.get("rx") is not None:
        network["loopback_rx_bytes"] = end_lo["rx"] - start_lo["rx"]
        network["loopback_tx_bytes"] = end_lo["tx"] - start_lo["tx"]
    network["external_bytes"] = 0 if network.get("isolation") == "netns" else None

    bench = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "revision": meta.get("revision"),
        "machine": meta.get("machine"),
        "artifact": meta.get("artifact"),
        "network": network,
        "thresholds": meta.get("thresholds") or thresholds(),
        "startup": {
            "cold_ready_ms": scalars.get("cold_ready_ms"),
            "warm_ready_ms": scalars.get("warm_ready_ms"),
            "shutdown_cold_ms": scalars.get("shutdown_cold_ms"),
            "shutdown_warm_ms": scalars.get("shutdown_warm_ms"),
            "warm_project_readback_ms": scalars.get("warm_project_readback_ms"),
            "ui_cold_ready_ms": probe.get("cold_ui_ready_ms"),
            "ui_reopen_ready_ms": probe.get("reopen_ui_ready_ms"),
            "ui_fixture_restore_ms": probe.get("fixture_restore_ms"),
            "navigation": probe.get("navigation"),
        },
        "memory": memory,
        "frames": {
            "idle": probe.get("frames_idle_ms"),
            "scene": probe.get("frames_scene_ms"),
            "note": (
                "rAF frame intervals in Chromium on the declared reference "
                "machine (Xvfb display); first two intervals dropped."
            ),
        },
        "workloads": {
            "plate": plate or None,
            "pattern": pattern or None,
            "cancel": cancel or None,
            "fea_unavailable": fea or None,
        },
        "ui_probe": probe or None,
        "fixture": {
            "project": project_fixture or None,
            "ui_snapshot": probe.get("fixture"),
            "pattern_count": (pattern or {}).get("count")
            or meta.get("pattern_count"),
        },
        "exit": {"smoke_succeeded": bool(scalars.get("smoke_succeeded"))},
    }
    bench["checks"] = evaluate(bench, thresholds())
    bench["all_checks_ok"] = all(check["ok"] for check in bench["checks"])
    return bench


def mode_finalize(bench_dir, *flags):
    enforce = "--enforce" in flags
    best_effort = "--best_effort" in flags or "--best-effort" in flags
    bench = build_bench(bench_dir)
    out_dir = os.environ.get("SZM_SMOKE_BENCH_OUT", "").strip()
    written = []
    if out_dir:
        target = Path(out_dir)
        target.mkdir(parents=True, exist_ok=True)
        bench_path = target / "bench.json"
        with open(bench_path, "w", encoding="utf-8") as stream:
            json.dump(bench, stream, indent=2, sort_keys=True)
            stream.write("\n")
        written.append(str(bench_path))
        for extra in ("probe.json", "cold-start.trace.zip", "meta.json",
                      "samples.jsonl", "events.jsonl", "plate.json",
                      "pattern.json", "cancel.json", "fea.json"):
            source = Path(bench_dir) / extra
            if source.is_file():
                shutil.copy2(source, target / extra)
                written.append(str(target / extra))
    print("Desktop resource benchmark (plan 7.002):")
    print(f"  bench.json: {written[0] if written else '(set SZM_SMOKE_BENCH_OUT to keep)'}")
    print_checks(bench["checks"])
    write_summary_md(bench, bench["checks"])
    if enforce and not best_effort and not bench["all_checks_ok"]:
        failed = [c["name"] for c in bench["checks"] if not c["ok"]]
        print("BUDGET GATE FAILED: " + ", ".join(failed), file=sys.stderr)
        return 1
    return 0


def mode_gate(bench_path):
    bench = read_json(bench_path, None)
    if not isinstance(bench, dict):
        print(f"Cannot read bench JSON: {bench_path}", file=sys.stderr)
        return 2
    checks = evaluate(bench, thresholds())
    print(f"Gate evaluation of {bench_path}:")
    print_checks(checks)
    if all(check["ok"] for check in checks):
        print("Gate passed.")
        return 0
    print("Gate FAILED.", file=sys.stderr)
    return 1


def main():
    mode = sys.argv[1]
    if mode == "init":
        mode_init(*sys.argv[2:])
        return 0
    if mode == "event":
        mode_event(*sys.argv[2:])
        return 0
    if mode == "marker":
        mode_marker(*sys.argv[2:])
        return 0
    if mode == "finalize":
        return mode_finalize(*sys.argv[2:])
    if mode == "gate":
        return mode_gate(*sys.argv[2:])
    print(f"Unknown bench_tool mode: {mode}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
PYEOF
}

if [[ "${1:-}" == "--bench-gate" ]]; then
    gate_file="${2:?--bench-gate requires a path to bench.json}"
    bench_tool gate "$gate_file"
    exit $?
fi

binary="${1:-build-final/SZM_Forge}"
api_url="${SZM_SMOKE_API_URL:-http://127.0.0.1:8000}"
api_port="${SZM_SMOKE_API_PORT:-$(python3 -c 'import sys; from urllib.parse import urlparse; print(urlparse(sys.argv[1]).port or 80)' "$api_url")}"
smoke_tmp_dir="${SZM_SMOKE_TMP_DIR:-${TMPDIR:-/tmp}}"
startup_timeout_seconds="${SZM_SMOKE_STARTUP_TIMEOUT_SECONDS:-90}"
data_timeout_seconds="${SZM_SMOKE_DATA_TIMEOUT_SECONDS:-20}"
playwright_timeout_seconds="${SZM_SMOKE_PLAYWRIGHT_TIMEOUT_SECONDS:-600}"
app_timeout_seconds="${SZM_SMOKE_APP_TIMEOUT_SECONDS:-${SZM_SMOKE_APP_TIMEOUT_S:-780}}"
teardown_grace_seconds="${SZM_SMOKE_TEARDOWN_GRACE_SECONDS:-10}"
if [[ ! "$api_port" =~ ^[0-9]+$ ]] || (( api_port < 1 || api_port > 65535 )); then
    echo "Smoke API port must be an integer between 1 and 65535." >&2
    exit 2
fi
for timeout_value in "$startup_timeout_seconds" "$data_timeout_seconds" "$playwright_timeout_seconds" "$app_timeout_seconds" "$teardown_grace_seconds"; do
    if [[ ! "$timeout_value" =~ ^[1-9][0-9]*$ ]]; then
        echo "Smoke timeout values must be positive whole seconds." >&2
        exit 2
    fi
done
if (( app_timeout_seconds < startup_timeout_seconds + data_timeout_seconds + playwright_timeout_seconds + 20 )); then
    echo "App lifetime must cover startup, data readiness, Playwright deadline and teardown margin." >&2
    exit 2
fi

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(dirname "$script_dir")"

# Fetch the pinned Playwright browser build (chromium + headless shell) while
# the network is still available; the run below re-execs into a namespace with
# no egress, and the runner cache does not always carry the shell variant.
# Invoke the pinned package's CLI directly: `npx playwright` resolves to
# @playwright/test's newer nested copy, whose browser revision differs from
# the playwright@1.52.0 that the probe loads via NODE_PATH.
if [[ -z "${SZM_SMOKE_NETNS:-}" && -f "$repo_root/new ui/node_modules/playwright/cli.js" ]] \
    && command -v node >/dev/null 2>&1; then
    if ! node "$repo_root/new ui/node_modules/playwright/cli.js" install chromium; then
        echo "Playwright browser install failed; the UI probe will not be able to launch." >&2
        exit 2
    fi
fi

# ---------------------------------------------------------------------------
# Network isolation: re-exec this script inside a namespace with only loopback.
# ---------------------------------------------------------------------------
if [[ "${SZM_SMOKE_NETNS:-}" != "1" && "${SZM_SMOKE_NETNS:-}" != "0" ]]; then
    # Preferred: a root-owned namespace with privileges dropped back to the
    # calling user, so the application runs with its normal uid (the WebKit
    # webview refuses to run as root).
    if command -v sudo >/dev/null 2>&1 && sudo -n -E true 2>/dev/null \
        && command -v unshare >/dev/null 2>&1 && command -v ip >/dev/null 2>&1 \
        && command -v setpriv >/dev/null 2>&1; then
        echo "Re-executing inside a root network namespace via sudo (loopback only, no egress); dropping back to uid $(id -u)."
        exec sudo -n -E unshare -n sh -c \
            'ip link set lo up || exit 1; u=$1; g=$2; shift 2; exec setpriv --reuid="$u" --regid="$g" --clear-groups env SZM_SMOKE_NETNS=1 bash "$0" "$@"' \
            "$0" "$(id -u)" "$(id -g)" "$@"
    fi
    if command -v unshare >/dev/null 2>&1 && command -v ip >/dev/null 2>&1 \
        && unshare -Urn true 2>/dev/null; then
        echo "Re-executing inside an isolated network namespace (loopback only, no egress)."
        exec unshare -Urn sh -c \
            'ip link set lo up || exit 1; export SZM_SMOKE_NETNS=1; exec bash "$0" "$@"' \
            "$0" "$@"
    fi
    echo "Network isolation is unavailable: sudo -n -E unshare and unshare -Urn both failed." >&2
    echo "Set SZM_SMOKE_NETNS=0 to run without isolation (recorded as disabled and rejected by the budget gate)." >&2
    exit 2
fi
if [[ "${SZM_SMOKE_NETNS:-}" == "0" ]]; then
    echo "WARNING: SZM_SMOKE_NETNS=0 — running WITHOUT network isolation; acceptance evidence requires isolation." >&2
fi

if [[ ! -x "$binary" ]]; then
    echo "Desktop executable not found or not executable: $binary" >&2
    exit 2
fi
binary="$(realpath "$binary")"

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
app_warm_log="$work_dir/app_warm.log"
status_file="$work_dir/status.json"
project_file="$work_dir/project.json"
profile_dir="$work_dir/profile"
bench_dir="$work_dir/bench"
app_pid=""
sampler_pid=""
smoke_succeeded=0
READY_MS=""

mkdir -p "$profile_dir/.config" "$profile_dir/.cache" "$profile_dir/.local/share" "$bench_dir"

bench_tool init "$bench_dir" "$binary" "${SZM_SMOKE_ARTIFACT_REVISION:-}" \
    "${SZM_SMOKE_NETNS:-0}"

# ---------------------------------------------------------------------------
# Background /proc sampler: process-tree RSS, app RSS/high-water, CPU ticks.
# ---------------------------------------------------------------------------
start_sampler() {
    python3 - "$bench_dir/samples.jsonl" "$$" "${app_pid:-0}" <<'PY' &
import json
import os
import sys
import time
from pathlib import Path

out_path, root_pid = Path(sys.argv[1]), int(sys.argv[2])
# Second root: the app launcher (timeout) subtree, so the application stays
# visible even if its parent chain detaches from the script.
app_root = int(sys.argv[3]) if len(sys.argv) > 3 else 0
clock_ticks = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
BROWSER_NAMES = {"chrome", "chromium", "headless_shell", "chrome_crashpad_handler"}


def snapshot():
    procs = {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        pid = int(entry)
        try:
            with open(f"/proc/{pid}/status", encoding="utf-8", errors="replace") as stream:
                name = ppid = rss = hwm = None
                for line in stream:
                    if line.startswith("Name:"):
                        name = line.split()[1]
                    elif line.startswith("PPid:"):
                        ppid = int(line.split()[1])
                    elif line.startswith("VmRSS:"):
                        rss = int(line.split()[1])
                    elif line.startswith("VmHWM:"):
                        hwm = int(line.split()[1])
                        # NOTE: /proc/<pid>/status lists VmHWM before VmRSS;
                        # never break here or VmRSS is never read.
            ticks = None
            with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as stream:
                data = stream.read()
            tail = data[data.rfind(")") + 2:].split()
            if len(tail) > 12:
                ticks = int(tail[11]) + int(tail[12])
            procs[pid] = {"name": name, "ppid": ppid, "rss": rss or 0,
                          "hwm": hwm or 0, "ticks": ticks}
        except (OSError, ValueError, IndexError):
            continue
    return procs


def tree_of(root, procs):
    children = {}
    for pid, info in procs.items():
        children.setdefault(info["ppid"], []).append(pid)
    seen, stack = set(), [root]
    while stack:
        pid = stack.pop()
        if pid in seen or pid not in procs:
            continue
        seen.add(pid)
        stack.extend(children.get(pid, []))
    return seen


while True:
    try:
        procs = snapshot()
        members = tree_of(root_pid, procs)
        if app_root:
            members |= tree_of(app_root, procs)
        # The sampler itself is a child of the script; exclude it.
        members.discard(os.getpid())
        tree_kb = sum(procs[pid]["rss"] for pid in members if pid in procs)
        app_pids = [pid for pid in members
                    if (procs[pid]["name"] or "").lower().startswith("szm_forge")]
        browser_kb = sum(procs[pid]["rss"] for pid in members
                         if (procs[pid]["name"] or "") in BROWSER_NAMES)
        xvfb_kb = sum(procs[pid]["rss"] for pid in members
                      if (procs[pid]["name"] or "") == "Xvfb")
        app = procs[app_pids[0]] if app_pids else None
        row = {
            "t": time.time(),
            "tree_kb": tree_kb,
            "browser_kb": browser_kb,
            "xvfb_kb": xvfb_kb,
            "nprocs": len(members),
            "app_pid": app_pids[0] if app_pids else None,
            "app_kb": app["rss"] if app else None,
            "app_hwm_kb": app["hwm"] if app else None,
            "app_ticks": app["ticks"] if app else None,
        }
        if app is None and members:
            # Diagnosis aid while the app cannot be identified: which process
            # names are actually present in the tree.
            row["member_names"] = sorted(
                {(procs[pid]["name"] or "?") for pid in members if pid in procs}
            )[:24]
        with open(out_path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
    except OSError:
        pass
    time.sleep(0.2)
PY
    sampler_pid=$!
}

stop_sampler() {
    if [[ -n "${sampler_pid:-}" ]]; then
        kill "$sampler_pid" 2>/dev/null || true
        wait "$sampler_pid" 2>/dev/null || true
        sampler_pid=""
    fi
}

# ---------------------------------------------------------------------------
# App lifecycle
# ---------------------------------------------------------------------------
launch_app() {
    local log_file="$1"
    (
        cd "$work_dir"
        exec env -u GSETTINGS_SCHEMA_DIR \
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
            -u SZM_MACHINE_DATA_DIR \
            -u SZM_FORGE_ROOT \
            -u SZM_UI_DIST \
            HOME="$profile_dir" \
            SZM_FORGE_PROFILE_DIR="$profile_dir" \
            XDG_CONFIG_HOME="$profile_dir/.config" \
            XDG_CACHE_HOME="$profile_dir/.cache" \
            XDG_DATA_HOME="$profile_dir/.local/share" \
            SZM_FORGE_DATA_DIR="$profile_dir/.local/share/szm-forge" \
            SZM_BENCH_STRUCTURAL_SWEEP=1 \
            SZM_API_PORT="$api_port" \
            XDG_CONFIG_DIRS=/etc/xdg \
            XDG_DATA_DIRS=/usr/local/share:/usr/share \
            GSETTINGS_BACKEND=memory \
            GDK_BACKEND=x11 \
            timeout --signal=TERM --kill-after="${teardown_grace_seconds}s" "${app_timeout_seconds}s" "${app_command[@]}"
    ) >"$log_file" 2>&1 &
    app_pid=$!
}

wait_api_ready() {
    local t0 t1
    t0=$(date +%s%3N)
    READY_MS=""
    for _ in $(seq 1 "$startup_timeout_seconds"); do
        if ! kill -0 "$app_pid" 2>/dev/null; then
            echo "Desktop process exited before the API became ready." >&2
            return 1
        fi
        if curl --fail --silent --show-error --max-time 2 "$api_url/api/status" -o "$status_file" 2>/dev/null; then
            t1=$(date +%s%3N)
            READY_MS=$((t1 - t0))
            return 0
        fi
        sleep 1
    done
    echo "Desktop API did not become ready at $api_url/api/status." >&2
    return 1
}

terminate_app() {
    local label="${1:-cold}"
    local wait_status=0
    local forced=0
    local i
    local t0 t1

    if [[ -z "$app_pid" ]]; then
        return 0
    fi
    t0=$(date +%s%3N)
    if kill -0 "$app_pid" 2>/dev/null; then
        if ! kill -TERM "$app_pid"; then
            echo "Could not stop desktop smoke process $app_pid." >&2
            return 1
        fi
        for ((i = 0; i < teardown_grace_seconds * 10; i++)); do
            if ! kill -0 "$app_pid" 2>/dev/null; then break; fi
            sleep 0.1
        done
        if kill -0 "$app_pid" 2>/dev/null; then
            echo "Desktop smoke process exceeded the ${teardown_grace_seconds}s teardown grace; sending SIGKILL." >&2
            kill -KILL "$app_pid" 2>/dev/null || true
            forced=1
        fi
    fi

    set +e
    wait "$app_pid"
    wait_status=$?
    set -e
    t1=$(date +%s%3N)
    app_pid=""
    bench_tool event "$bench_dir" "shutdown_${label}_ms" "$((t1 - t0))" || true

    if [[ "$forced" -eq 1 ]]; then return 1; fi
    if [[ "$wait_status" -ne 0 && "$wait_status" -ne 124 && "$wait_status" -ne 143 ]]; then
        echo "Desktop smoke process exited with status $wait_status during shutdown." >&2
        return 1
    fi
}

stop_app() {
    if [[ -z "$app_pid" ]] || ! kill -0 "$app_pid" 2>/dev/null; then
        echo "Desktop process exited before smoke verification completed." >&2
        return 1
    fi
    terminate_app "${1:-cold}"
}

# ---------------------------------------------------------------------------
# Cleanup / finalization
# ---------------------------------------------------------------------------
cleanup() {
    local rc=$?
    local gate_rc=0
    trap - EXIT

    if [[ -n "$app_pid" ]] && ! terminate_app cleanup; then
        smoke_succeeded=0
        rc=1
    fi
    stop_sampler

    if [[ -d "$bench_dir" ]]; then
        if [[ "$smoke_succeeded" -eq 1 ]]; then
            if ! bench_tool finalize "$bench_dir" --enforce; then
                gate_rc=1
            fi
        else
            bench_tool finalize "$bench_dir" --best-effort || true
        fi
    fi

    if [[ "$smoke_succeeded" -eq 1 && "$gate_rc" -eq 0 ]]; then
        rm -rf -- "$work_dir"
    else
        if [[ "$smoke_succeeded" -ne 1 ]]; then
            echo "Desktop smoke failed. Application log: $app_log" >&2
            if [[ -f "$app_log" ]]; then
                cat "$app_log" >&2
            fi
        fi
        if [[ "$gate_rc" -ne 0 ]]; then
            echo "Desktop smoke passed its functional checks but exceeded the declared resource budget." >&2
            rc=1
        fi
    fi

    exit "$rc"
}
trap cleanup EXIT

# ---------------------------------------------------------------------------
# Cold launch
# ---------------------------------------------------------------------------
launch_app "$app_log"
start_sampler

if ! wait_api_ready; then
    exit 1
fi
bench_tool event "$bench_dir" cold_ready_ms "$READY_MS"

# ---------------------------------------------------------------------------
# Existing functional checks (unchanged semantics)
# ---------------------------------------------------------------------------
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
build = status.get("build", {})
ui = build.get("ui", {})
if (
    not build.get("native", {}).get("git_sha")
    or ui.get("same_commit_as_native") is not True
    or ui.get("manifest_matches_served_bytes") is not True
    or build.get("warning") != ""
):
    raise SystemExit(f"Desktop native/UI build identity is inconsistent: {build!r}")
PY

# The desktop intentionally does no learning at startup. Exercise the same
# executable and installed parser inside the isolated namespace after cold start.
(
    cd "$work_dir"
    env -u SZM_MACHINE_DATA_DIR -u SZM_FORGE_ROOT HOME="$profile_dir" \
        timeout --kill-after="${teardown_grace_seconds}s" "${data_timeout_seconds}s" \
        "$binary" --verify-machine-samples > "$work_dir/samples.json"
)
python3 "$repo_root/scripts/check_machine_samples.py" "$work_dir/samples.json"

curl --fail --silent --show-error --max-time 5 "$api_url/" -o "$work_dir/index.html"
grep -q '<div id="root"></div>' "$work_dir/index.html"

bench_tool marker "$bench_dir" ready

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
python3 - "$project_file" "$bench_dir" <<'PY'
import hashlib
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

# Record the exact native fixture payloads used by this run.
fixtures = {
    "project_new": '{"name":"Plan 00 desktop smoke"}',
    "project_furniture": '{"type":"ladder","materialId":"MAT-STEEL-STRUCT","loadKg":100}',
    "project_load": '{"loadKg":120}',
}
record = {
    name: {
        "bytes": len(payload.encode()),
        "sha256": hashlib.sha256(payload.encode()).hexdigest(),
        "payload": payload,
    }
    for name, payload in fixtures.items()
}
with open(sys.argv[2] + "/project_fixture.json", "w", encoding="utf-8") as out:
    json.dump(record, out, indent=2, sort_keys=True)
PY

curl --fail --silent --show-error --max-time 5 \
    -H 'Content-Type: application/json' \
    -d '{"id":"release_smoke","name":"Isolated smoke machine"}' \
    "$api_url/api/machine/config" -o "$project_file"
python3 - "$project_file" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
if not response.get("ok") or response.get("id") != "release_smoke":
    raise SystemExit(f"Machine configuration write failed: {response!r}")
PY
if [[ ! -f "$profile_dir/.local/share/szm-forge/machine-configs/machine_release_smoke.json" \
    || -e "$work_dir/machine_data/machine_release_smoke.json" ]]; then
    echo "Machine configuration did not stay in the isolated XDG profile." >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# Optional engine unavailable (CalculiX FEA without bridge or solver)
# ---------------------------------------------------------------------------
fea_out="$(curl --silent --show-error --max-time 10 \
    -H 'Content-Type: application/json' \
    -d '{"component_id":101,"force_n":1000,"area_m2":0.05,"thickness_m":0.01}' \
    -o "$project_file" -w '%{http_code} %{time_total}' \
    "$api_url/api/simulation/fea/run")"
fea_status="${fea_out%% *}"
fea_seconds="${fea_out##* }"
if [[ "$fea_status" -ne 503 && "$fea_status" -ne 200 ]]; then
    echo "Expected an explicit unavailable response or a real CalculiX result, got HTTP $fea_status." >&2
    cat "$project_file" >&2
    exit 1
fi
python3 - "$project_file" "$fea_status" "$fea_seconds" "$bench_dir" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as response_file:
    response = json.load(response_file)
if sys.argv[2] == "503":
    if response.get("status") != "unavailable" or "CalculiX" not in response.get("error", ""):
        raise SystemExit(f"Unavailable solver response is not explicit: {response!r}")
elif response.get("status") != "success" or response.get("engine_used") == "Analytical fallback":
    raise SystemExit(f"Solver success did not come from CalculiX: {response!r}")

try:
    latency_ms = round(float(sys.argv[3]) * 1000.0, 2)
except ValueError:
    latency_ms = None
with open(sys.argv[4] + "/fea.json", "w", encoding="utf-8") as out:
    json.dump(
        {
            "http_status": int(sys.argv[2]),
            "latency_ms": latency_ms,
            "status": response.get("status"),
            "error": response.get("error"),
            "note": (
                "Optional CalculiX engine unavailable: explicit503, no fallback "
                "fabricated; core editing continues without it."
            ),
        },
        out,
        indent=2,
        sort_keys=True,
    )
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
for case in '0.006 legacy 6' '0.999 m 999' '1 m 1000' '1.001 m 1001' '6 mm 6'; do
    read -r distance distance_unit depth_mm <<< "$case"
    python3 - "$sketch_fixture" "$work_dir/native-sketch-request.json" "$distance" "$distance_unit" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    sketch = json.load(source)
if sys.argv[4] == "legacy":
    # Previous desktop SketchDto omitted units; preserve the established mm coordinates.
    sketch.pop("units", None)
body = {"sketch": sketch, "distance": float(sys.argv[3])}
if sys.argv[4] != "legacy":
    body["distance_unit"] = sys.argv[4]
with open(sys.argv[2], "w", encoding="utf-8") as output:
    json.dump(body, output, allow_nan=False)
PY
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

python3 "$repo_root/scripts/check_sketch_profiles.py" "$api_url/api/sketch/extrude"

for case in '0 m' '-0.006 m' 'nan m' '1 inch'; do
    read -r distance distance_unit <<< "$case"
    python3 - "$sketch_fixture" "$work_dir/native-sketch-request.json" "$distance" "$distance_unit" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    body = {"sketch": json.load(source), "distance": sys.argv[3] if sys.argv[3] == "nan" else float(sys.argv[3]), "distance_unit": sys.argv[4]}
with open(sys.argv[2], "w", encoding="utf-8") as output:
    json.dump(body, output, allow_nan=False)
PY
    invalid_status="$(curl --silent --show-error --max-time 10 \
        -H 'Content-Type: application/json' --data-binary "@$work_dir/native-sketch-request.json" \
        -o "$project_file" -w '%{http_code}' "$api_url/api/sketch/extrude")"
    if [[ "$invalid_status" -ne 422 ]]; then
        echo "Native sketch invalid input was not rejected (HTTP $invalid_status, distance=$distance $distance_unit)." >&2
        cat "$project_file" >&2
        exit 1
    fi
done
python3 - "$sketch_fixture" "$work_dir/native-sketch-request.json" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    sketch = json.load(source)
sketch["units"] = "inch"
with open(sys.argv[2], "w", encoding="utf-8") as output:
    json.dump({"sketch": sketch, "distance": 0.006, "distance_unit": "m"}, output, allow_nan=False)
PY
invalid_sketch_units_status="$(curl --silent --show-error --max-time 10 \
    -H 'Content-Type: application/json' --data-binary "@$work_dir/native-sketch-request.json" \
    -o "$project_file" -w '%{http_code}' "$api_url/api/sketch/extrude")"
if [[ "$invalid_sketch_units_status" -ne 422 ]]; then
    echo "Native sketch units were not validated (HTTP $invalid_sketch_units_status)." >&2
    cat "$project_file" >&2
    exit 1
fi
for invalid_kind in distance-unit-type sketch-unit-type depth-underflow; do
    python3 - "$sketch_fixture" "$work_dir/native-sketch-request.json" "$invalid_kind" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    sketch = json.load(source)
kind = sys.argv[3]
body = {"sketch": sketch, "distance": 0.006, "distance_unit": "m"}
if kind == "distance-unit-type":
    body["distance_unit"] = []
elif kind == "sketch-unit-type":
    sketch["units"] = {}
elif kind == "depth-underflow":
    body["distance"] = 5e-324
    body["distance_unit"] = "mm"
with open(sys.argv[2], "w", encoding="utf-8") as output:
    json.dump(body, output, allow_nan=False)
PY
    type_status="$(curl --silent --show-error --max-time 10 \
        -H 'Content-Type: application/json' --data-binary "@$work_dir/native-sketch-request.json" \
        -o "$project_file" -w '%{http_code}' "$api_url/api/sketch/extrude")"
    if [[ "$type_status" -ne 422 ]]; then
        echo "Native sketch validation did not reject $invalid_kind (HTTP $type_status)." >&2
        cat "$project_file" >&2
        exit 1
    fi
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

# ---------------------------------------------------------------------------
# Benchmark workloads: plate, repeated mounting pattern, cancellation.
# ---------------------------------------------------------------------------
bench_tool marker "$bench_dir" workloads_start
python3 - "$api_url" "$bench_dir" "${SZM_BENCH_PATTERN_COUNT:-8}" <<'PY'
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

api = sys.argv[1]
bench = Path(sys.argv[2])
mounts = int(sys.argv[3])

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path, payload, timeout=30.0):
    request = urllib.request.Request(
        api + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.perf_counter()
    with opener.open(request, timeout=timeout) as response:
        body = response.read()
        code = response.status
    elapsed = (time.perf_counter() - start) * 1000.0
    return code, json.loads(body), elapsed


def get(path, timeout=10.0):
    start = time.perf_counter()
    with opener.open(api + path, timeout=timeout) as response:
        body = response.read()
        code = response.status
    elapsed = (time.perf_counter() - start) * 1000.0
    return code, json.loads(body), elapsed


def write(name, data):
    with open(bench / name, "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


def approx(actual, expected, rel_tol):
    return abs(actual - expected) / expected <= rel_tol


# --- Plate: 200 x 100 mm rectangle, 5 mm extrusion, metres -----------------
plate_sketch = {
    "units": "m",
    "entities": [
        {"id": 1, "type": "line", "p1": [0.0, 0.0], "p2": [0.2, 0.0]},
        {"id": 2, "type": "line", "p1": [0.2, 0.0], "p2": [0.2, 0.1]},
        {"id": 3, "type": "line", "p1": [0.2, 0.1], "p2": [0.0, 0.1]},
        {"id": 4, "type": "line", "p1": [0.0, 0.1], "p2": [0.0, 0.0]},
    ],
    "constraints": [
        {"id": 1, "type": "coincident", "entity1": 1, "sub1": 1, "entity2": 2, "sub2": 0},
        {"id": 2, "type": "coincident", "entity1": 2, "sub1": 1, "entity2": 3, "sub2": 0},
        {"id": 3, "type": "coincident", "entity1": 3, "sub1": 1, "entity2": 4, "sub2": 0},
        {"id": 4, "type": "coincident", "entity1": 4, "sub1": 1, "entity2": 1, "sub2": 0},
    ],
}
plate_bytes = len(json.dumps(plate_sketch, separators=(",", ":")).encode())
code, solve, solve_ms = post("/api/sketch/solve", plate_sketch)
if code != 200:
    raise SystemExit(f"plate solve HTTP {code}: {solve!r}")
plate = {
    "name": "plate",
    "sketch_bytes": plate_bytes,
    "solve_ms": round(solve_ms, 2),
    "solved": solve.get("solved"),
    "dof": solve.get("dof"),
}
expected_plate_volume = 0.2 * 0.1 * 0.005
code, extrude, extrude_ms = post(
    "/api/sketch/extrude", {"sketch": plate_sketch, "distance": 0.005, "distance_unit": "m"}
)
if code != 200 or not extrude.get("ok"):
    raise SystemExit(f"plate extrude HTTP {code}: {extrude!r}")
volume = float(extrude.get("volume_m3", -1))
if not approx(volume, expected_plate_volume, 0.01):
    raise SystemExit(
        f"plate volume {volume} m^3 outside 1% of {expected_plate_volume} m^3"
    )
plate.update({
    "extrude_ms": round(extrude_ms, 2),
    "face_count": extrude.get("face_count"),
    "vertex_count": extrude.get("vertex_count"),
    "volume_m3": volume,
    "expected_volume_m3": expected_plate_volume,
    "volume_rel_tol": 0.01,
    "total_ms": round(solve_ms + extrude_ms, 2),
})
write("plate.json", plate)

# --- Repeated mounting pattern: N circle mount features --------------------
radius_m = 0.004
height_m = 0.005
expected_mount_volume = math.pi * radius_m * radius_m * height_m
ops = []
pattern_start = time.perf_counter()
for index in range(mounts):
    cx = 0.03 + (index % 4) * 0.04
    cy = 0.03 + (index // 4) * 0.04
    sketch = {
        "units": "m",
        "entities": [
            {"id": 1, "type": "circle", "p1": [cx, cy], "p2": [cx + radius_m, cy]}
        ]
    }
    code, solve, solve_ms = post("/api/sketch/solve", sketch)
    if code != 200:
        raise SystemExit(f"pattern[{index}] solve HTTP {code}: {solve!r}")
    code, extrude, extrude_ms = post(
        "/api/sketch/extrude", {"sketch": sketch, "distance": height_m, "distance_unit": "m"}
    )
    if code != 200 or not extrude.get("ok"):
        raise SystemExit(f"pattern[{index}] extrude HTTP {code}: {extrude!r}")
    volume = float(extrude.get("volume_m3", -1))
    if not approx(volume, expected_mount_volume, 0.015):
        raise SystemExit(
            f"pattern[{index}] volume {volume} m^3 outside 1.5% of "
            f"{expected_mount_volume} m^3"
        )
    ops.append({
        "index": index,
        "solve_ms": round(solve_ms, 2),
        "extrude_ms": round(extrude_ms, 2),
        "volume_m3": volume,
    })
pattern_total_ms = (time.perf_counter() - pattern_start) * 1000.0
extrude_times = sorted(op["extrude_ms"] for op in ops)
median = (
    extrude_times[len(extrude_times) // 2]
    if len(extrude_times) % 2
    else (extrude_times[len(extrude_times) // 2 - 1] + extrude_times[len(extrude_times) // 2]) / 2
)
pattern = {
    "name": "repeated_mounting_pattern",
    "count": mounts,
    "radius_m": radius_m,
    "height_m": height_m,
    "expected_mount_volume_m3": expected_mount_volume,
    "volume_rel_tol": 0.015,
    "total_ms": round(pattern_total_ms, 2),
    "extrude_ms_median": median,
    "extrude_ms_max": max(extrude_times),
    "ops": ops,
}
write("pattern.json", pattern)

def verify_sweep_isolation():
    _, snapshot, _ = get("/api/simulation/status")
    if any(item["name"] == "SZM benchmark beam" for item in snapshot["components"]):
        raise SystemExit("Benchmark work leaked into live component telemetry")


# The unconfigured stress backend must keep failing closed. Exercise the same
# native queue and cancel API with an explicitly enabled, finite beam sweep.
try:
    post("/api/simulation/submit", {"componentId": 1, "simulationType": "stress"})
except urllib.error.HTTPError as error:
    refusal = json.loads(error.read())
    if error.code != 503 or refusal.get("status") != "unavailable" or refusal.get("ok") is not False:
        raise SystemExit(f"Unexpected stress refusal: {error.code} {refusal!r}")
else:
    raise SystemExit("Unconfigured stress solver accepted a job")

code, submitted, submit_ms = post(
    "/api/simulation/submit", {"simulationType": "benchmark-structural-sweep"},
)
if code != 200 or not submitted.get("ok") or not submitted.get("jobId"):
    raise SystemExit(f"benchmark submit failed HTTP {code}: {submitted!r}")
job_id = submitted["jobId"]
time.sleep(0.25)
_, running, _ = get(f"/api/simulation/job/{job_id}")
if running.get("status") != "running" or not 0 < running.get("progress", 0) < 1:
    raise SystemExit(f"No active structural sweep to cancel: {running!r}")
verify_sweep_isolation()
cancel_start = time.perf_counter()
code, cancelled, cancel_ms = post(
    "/api/simulation/cancel", {"jobId": job_id}
)
if code != 200 or cancelled.get("cancelled") is not True:
    raise SystemExit(f"simulation cancel rejected HTTP {code}: {cancelled!r}")
accept_ms = (time.perf_counter() - cancel_start) * 1000.0
status = progress = None
deadline = time.perf_counter() + 5.0
while time.perf_counter() < deadline:
    _, body, _ = get(f"/api/simulation/job/{job_id}")
    status = body.get("status")
    progress = body.get("progress")
    if status == "cancelled" and (progress or 0) == 0:
        break
    time.sleep(0.01)
latency_ms = (time.perf_counter() - cancel_start) * 1000.0
if status != "cancelled" or (progress or 0) != 0:
    raise SystemExit(
        f"job {job_id} did not reach cancelled/idle state (status={status!r}, "
        f"progress={progress!r})"
    )
time.sleep(1.0)
_, final_body, _ = get(f"/api/simulation/job/{job_id}")
final_status = final_body.get("status")
verify_sweep_isolation()
if final_status != "cancelled":
    raise SystemExit(f"job {job_id} left the cancelled state: {final_status!r}")
cancel = {
    "name": "cancellation",
    "workload": "structural load sweep",
    "progress_before_cancel": running["progress"],
    "job_id": job_id,
    "submit_ms": round(submit_ms, 2),
    "accept_ms": round(accept_ms, 2),
    "latency_ms": round(latency_ms, 2),
    "definition": (
        "cancel POST issued -> job status observable as cancelled with "
        "progress0 (worker acknowledged); re-checked stable after1s"
    ),
    "final_status": final_status,
    "stable_after_1s": True,
}
write("cancel.json", cancel)
PY
bench_tool marker "$bench_dir" workloads_end

# ---------------------------------------------------------------------------
# UI probe: cold navigation, frame times, fixture save, project reopen.
# Reuses the Playwright package pinned by the repository (see REUSE.md) with a
# bounded navigation probe; the trace is kept as cold-start evidence.
# ---------------------------------------------------------------------------
probe_script="$bench_dir/probe.cjs"
cat >"$probe_script" <<'PROBEJS'
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { chromium } = require('playwright');

const BASE = process.argv[2];
const OUT_DIR = process.argv[3];

function stats(deltas) {
  const values = deltas.slice(2).map(v => Math.round(v * 100) / 100).filter(v => v >= 0);
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const pick = q => sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))];
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  return {
    count: values.length,
    mean_ms: Math.round(mean * 100) / 100,
    p50_ms: pick(0.5),
    p95_ms: pick(0.95),
    max_ms: sorted[sorted.length - 1],
  };
}

async function sampleFrames(page, windowMs) {
  const deltas = await page.evaluate(ms => new Promise(resolve => {
    const out = [];
    let last = performance.now();
    const end = last + ms;
    const tick = t => {
      out.push(t - last);
      last = t;
      if (t < end && out.length < 900) requestAnimationFrame(tick);
      else resolve(out);
    };
    requestAnimationFrame(tick);
  }), windowMs);
  return stats(deltas);
}

async function main() {
  const result = { schema: 'szm-forge.bench.probe/1' };
  let browser;
  try {
    browser = await chromium.launch();
  } catch (error) {
    // Fall back to the full chromium build on the Xvfb display when the
    // headless-shell variant is missing from the runner cache.
    if (!String(error).includes("Executable doesn't exist")) throw error;
    browser = await chromium.launch({ headless: false });
  }
  try {
    const context = await browser.newContext({ baseURL: BASE });
    await context.tracing.start({ screenshots: false, snapshots: false, sources: false });
    const page = await context.newPage();

    // Cold UI navigation: first browser load of the served application.
    let start = Date.now();
    await page.goto('/', { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.getByRole('button', { name: 'CREATION MODULES' })
      .waitFor({ state: 'visible', timeout: 60000 });
    result.cold_ui_ready_ms = Date.now() - start;
    result.navigation = await page.evaluate(() => {
      const [entry] = performance.getEntriesByType('navigation');
      if (!entry) return null;
      return {
        response_end_ms: Math.round(entry.responseEnd),
        dom_interactive_ms: Math.round(entry.domInteractive),
        dom_content_loaded_ms: Math.round(entry.domContentLoadedEventEnd),
        load_event_ms: Math.round(entry.loadEventEnd),
        transfer_bytes: entry.transferSize || 0,
      };
    });

    result.frames_idle_ms = await sampleFrames(page, 3000);

    // Create the fixture part with the same selectors as project-file.spec.ts.
    await page.getByRole('button', { name: 'CREATION MODULES' }).click();
    await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
    await page.getByRole('button', { name: 'MESH', exact: true }).click();
    await page.getByRole('button', { name: 'Block', exact: true }).click();
    await page.getByRole('button', { name: 'SPAWN' }).click();
    await page.getByRole('button', { name: 'Box 1', exact: true })
      .waitFor({ state: 'visible', timeout: 30000 });

    result.frames_scene_ms = await sampleFrames(page, 3000);

    // Debounced auto-persist is400 ms; wait for the snapshot to land.
    await page.waitForTimeout(1500);
    const fixtureRaw = await page.evaluate(
      () => localStorage.getItem('szm_forge_project_v1')
    );
    if (!fixtureRaw) throw new Error('fixture was not auto-persisted to localStorage');
    result.fixture = {
      bytes: Buffer.byteLength(fixtureRaw, 'utf8'),
      sha256: crypto.createHash('sha256').update(fixtureRaw, 'utf8').digest('hex'),
    };

    // Project reopen: reload the application and wait for the restored part.
    start = Date.now();
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: 'CREATION MODULES' })
      .waitFor({ state: 'visible', timeout: 60000 });
    result.reopen_ui_ready_ms = Date.now() - start;

    start = Date.now();
    await page.getByRole('button', { name: 'CREATION MODULES' }).click();
    await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
    await page.getByRole('button', { name: 'Box 1', exact: true })
      .waitFor({ state: 'visible', timeout: 30000 });
    result.fixture_restore_ms = Date.now() - start;
    result.fixture_restored = true;

    await context.tracing.stop({ path: path.join(OUT_DIR, 'cold-start.trace.zip') });
  } finally {
    await browser.close();
  }
  fs.writeFileSync(
    path.join(OUT_DIR, 'probe.json'),
    JSON.stringify(result, null, 2) + '\n'
  );
}

main().catch(error => {
  console.error('probe failed:', error);
  process.exit(1);
});
PROBEJS

if ! NODE_PATH="$repo_root/new ui/node_modules" node "$probe_script" "$api_url" "$bench_dir"; then
    echo "Desktop UI benchmark probe failed." >&2
    exit 1
fi
bench_tool marker "$bench_dir" probe_end

# ---------------------------------------------------------------------------
# Playwright end-to-end suite (existing checks, now running offline)
# ---------------------------------------------------------------------------
e2e_rc=0
timeout --signal=TERM --kill-after="${teardown_grace_seconds}s" "${playwright_timeout_seconds}s" \
    env SZM_PLAYWRIGHT_BASE_URL="$api_url" SZM_PLAYWRIGHT_REQUIRE_NATIVE_IDENTITY=1 \
    SZM_CAD_SIDECAR_LOG="$work_dir/cad-sidecar.log" \
    bash "$repo_root/scripts/with_cad_service.sh" npm --prefix "$repo_root/new ui" run test:e2e -- \
    --reporter=line --output="$work_dir/playwright-results" --retries=0 --trace=retain-on-failure || e2e_rc=$?
if (( e2e_rc != 0 )); then
    echo "Playwright e2e wrapper exited $e2e_rc. See the e2e output above, cad-sidecar.log in the diagnostics artifact, and the CAD sidecar annotations." >&2
    exit "$e2e_rc"
fi

bench_tool marker "$bench_dir" e2e_end

# ---------------------------------------------------------------------------
# Cold shutdown, then a warm restart against the same clean profile
# ---------------------------------------------------------------------------
bench_tool marker "$bench_dir" cold_stop
if ! stop_app cold; then
    exit 1
fi

launch_app "$app_warm_log"
if ! wait_api_ready; then
    exit 1
fi
bench_tool event "$bench_dir" warm_ready_ms "$READY_MS"

python3 - "$status_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as status_file:
    status = json.load(status_file)
if status.get("status") != "running" or status.get("engine") != "SZM Forge":
    raise SystemExit(f"Unexpected desktop API status after warm restart: {status!r}")
if status.get("services", {}).get("embedded_api") != "running":
    raise SystemExit(f"Embedded API health is not running after warm restart: {status!r}")
PY

warm_t0=$(date +%s%3N)
curl --fail --silent --show-error --max-time 5 "$api_url/api/project" -o "$project_file"
warm_t1=$(date +%s%3N)
bench_tool event "$bench_dir" warm_project_readback_ms "$((warm_t1 - warm_t0))"
python3 - "$project_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as project_file:
    project = json.load(project_file)
if "projectName" not in project or "loadKg" not in project:
    raise SystemExit(f"Warm project read-back is not a project state: {project!r}")
PY

if ! stop_app warm; then
    exit 1
fi
if [[ -e "$work_dir/machine_learning_patterns.json" ]]; then
    echo "Desktop wrote learned-pattern output into its current working directory instead of user data." >&2
    exit 1
fi

smoke_succeeded=1
bench_tool event "$bench_dir" smoke_succeeded 1
echo "Desktop launch, identity, machine data, native sketch units, project update, solver error, UI persistence, offline benchmark, and warm restart smoke passed."
