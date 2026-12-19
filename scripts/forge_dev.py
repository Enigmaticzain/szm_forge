#!/usr/bin/env python3
"""SZM Forge developer entry point. Preview by default; never installs or changes Git."""
from __future__ import annotations

import argparse
import ctypes.util
import importlib.util
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("ui", "ui-build", "e2e", "python", "cad", "native", "integration", "physics", "bench")
CAD_BOOTSTRAP = "source scripts/bootstrap_agent_env.sh"


def commands(profile: str, jobs: int, root: Path = ROOT) -> list[list[str]]:
    """Return argv lists (no shell evaluation)."""
    ui = root / "new ui"
    build = root / "build-dev-lightweight"
    npm = ["npm", "--prefix", str(ui)]
    options = {
        "ui": [[str(ui / "node_modules" / ".bin" / "tsc"), "--noEmit", "-p", str(ui / "tsconfig.json")],
               npm + ["test"]],
        "ui-build": [npm + ["run", "build"]],
        "e2e": [npm + ["run", "test:e2e"]],
        "python": [[sys.executable, "-m", "pytest", "ai_service/tests", "-q", "--tb=short"]],
        "cad": [[sys.executable, "-m", "pytest", "tests/test_cad_service_contract.py", "-q", "--tb=short"]],
        "native": [
            ["cmake", "-S", str(root), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release",
             "-DSZM_BUILD_FULL_DESKTOP=OFF", "-DBUILD_TESTING=ON"],
            ["cmake", "--build", str(build), "--parallel", str(jobs)],
            ["ctest", "--test-dir", str(build), "--output-on-failure"],
        ],
        "integration": [["bash", "scripts/run_ci_checks.sh"]],
        "physics": [[sys.executable, "scripts/verify_plan04_physics.py", "--jobs", str(jobs)]],
        # CPU-first offline desktop benchmark (plan 7.002): clean-profile smoke
        # with network isolation, RSS/CPU sampling, frame times and workloads.
        # Requires a built build-final/SZM_Forge, xvfb-run and Playwright
        # browsers; results land in SZM_SMOKE_BENCH_OUT (set below if unset).
        "bench": [["bash", str(root / "scripts" / "smoke_desktop_linux.sh"),
                   str(root / "build-final" / "SZM_Forge")]],
    }
    return options[profile]


def doctor(root: Path = ROOT) -> int:
    print(f"Repository: {root}")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print("Machine (declared benchmark reference, read-only):")
    os_pretty = "unknown"
    try:
        with open("/etc/os-release", encoding="utf-8") as stream:
            for line in stream:
                if line.startswith("PRETTY_NAME="):
                    os_pretty = line.split("=", 1)[1].strip().strip('"')
                    break
    except OSError:
        pass
    cpu_model = "unknown"
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as stream:
            for line in stream:
                if line.startswith("model name"):
                    cpu_model = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    ram_kib = None
    try:
        with open("/proc/meminfo", encoding="ascii") as stream:
            for line in stream:
                if line.startswith("MemTotal:"):
                    ram_kib = int(line.split()[1])
                    break
    except OSError:
        pass
    print(f"  os: {os_pretty}")
    print(f"  cpu: {cpu_model} ({os.cpu_count()} logical cores)")
    print(f"  ram: {ram_kib} KiB" if ram_kib else "  ram: unknown")
    print("Tools (availability only, not a version or capability guarantee):")
    for name in ("git", "cmake", "ctest", "g++", "node", "npm", "code-review-graph", "ccx", "ngspice"):
        print(f"  {name}: {'available' if shutil.which(name) else 'not found'}")
    print("Python packages (importable in this interpreter; never auto-installed):")
    for module, hint in (
        ("fastapi", "CAD/AI service contract suite needs it"),
        ("pytest", "test runner"),
        ("cadquery", "exact OpenCascade kernel (pinned by cad_service/requirements.txt)"),
        ("httpx", "FastAPI TestClient transport"),
    ):
        try:
            found = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            found = False
        note = "available" if found else f"MISSING -> {hint}"
        print(f"  {module}: {note}")
    gl_library = ctypes.util.find_library("GL") or ctypes.util.find_library("OpenGL")
    if not gl_library:
        print("  libGL.so.1: not found (exact kernel cannot load yet)")
        print(f"    -> system: sudo apt-get install -y libgl1   (preferred)")
        print(f"    -> or headless stub: scripts/build_libgl_stub.sh (visualization untested)")
    print(f"  One-shot environment setup: {CAD_BOOTSTRAP}")
    if not shutil.which("git"):
        return 1
    for args in (["rev-parse", "--show-toplevel"], ["rev-parse", "--abbrev-ref", "HEAD"],
                 ["rev-parse", "HEAD"], ["status", "--short", "--untracked-files=normal"],
                 ["worktree", "list"]):
        print("$ git " + shlex.join(args), flush=True)
        result = subprocess.run(["git", *args], cwd=root)
        if result.returncode:
            return result.returncode
    print("Locally known origin/main (not fetched):", flush=True)
    result = subprocess.run(["git", "rev-parse", "--verify", "refs/remotes/origin/main"],
                            cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    print(result.stdout.strip() if not result.returncode else "unavailable; fetch when authorized")
    return 0


def check(profile: str, jobs: int, run: bool, root: Path = ROOT) -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(root), str(root / "ai_service")])
    env["SZM_BUILD_JOBS"] = str(jobs)
    if profile == "python":
        print("PYTHONPATH=" + shlex.quote(env["PYTHONPATH"]))
    if profile in ("native", "integration", "physics"):
        print(f"Build jobs: {jobs}; native configuration can fetch CMake dependencies.")
    if profile == "bench":
        env.setdefault(
            "SZM_SMOKE_BENCH_OUT",
            str(Path(tempfile.gettempdir()) / "szm-forge-bench"),
        )
        print("Benchmark profile: needs a built build-final/SZM_Forge, xvfb-run,")
        print("an isolated network namespace (unshare or passwordless sudo) and Playwright browsers.")
        print("Results: " + env["SZM_SMOKE_BENCH_OUT"] + "/bench.json")
    print(f"Working directory: {root}")
    for argv in commands(profile, jobs, root):
        print("$ " + shlex.join(argv), flush=True)
        if not run:
            continue
        try:
            result = subprocess.run(argv, cwd=root, env=env)
        except OSError as exc:
            print(f"Cannot run required command: {exc}", file=sys.stderr)
            return 1
        if result.returncode:
            print(f"FAILED: exit {result.returncode}; stopping this profile.", file=sys.stderr)
            return result.returncode if result.returncode > 0 else 1
    print("Profile passed." if run else "Preview only; no checks executed. Add --run to execute.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Read-only local worktree and tool diagnostics")
    checks = sub.add_parser("check", help="Preview or execute one scoped validation profile")
    checks.add_argument("profile", choices=PROFILES)
    checks.add_argument("--run", action="store_true", help="Execute commands instead of printing them")
    checks.add_argument("--jobs", type=int, default=2, help="Native/physics parallelism (default: 2)")
    args = parser.parse_args()
    if args.command == "doctor":
        return doctor()
    if not 1 <= args.jobs <= 64:
        parser.error("--jobs must be between 1 and 64")
    return check(args.profile, args.jobs, args.run)


if __name__ == "__main__":
    raise SystemExit(main())
