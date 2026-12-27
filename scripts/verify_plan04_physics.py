#!/usr/bin/env python3
"""Plan 04 — single-command physics validation, containment & fail-visibly verifier.

Pure Python 3 standard library (no pip packages required for core + C++ checks).
If pytest (and fastapi/httpx) are installed in .venv or the active interpreter, the
full pytest suite (including HTTP containment tests) is executed as well.

Stages:
  1. python_benchmarks   : `python -m solvers benchmarks` (21 fixtures, Tiers 2-4)
  2. python_cli_negative : CLI rejects UNAVAILABLE solver & ambiguous/bad inputs (exit != 0)
  3. python_pytest       : test_plan04_*.py + test_group04_fea.py + test_group05_cfd.py
  4. cpp_plan04          : tests/plan04/plan04_cpp_tests.cpp (118 checks + measured metrics)
  5. cpp_main_test       : tests/main_test.cpp regression suite (106 checks incl. T09/T13/T13B)
  6. mutation_checks     : 2 deliberate C++ mutants MUST fail (missing conv area; silent 200 GPa)
  7. external_solvers    : real gmsh/ccx/ngspice smoke fixtures via
                           scripts/verify_external_solvers.py (12.003). Missing
                           binaries are reported missing, or fail the stage
                           when --require-all is given.

All build artifacts go to git-ignored build-plan04/ (never touches tracked build2/).
Exit code 0 iff every executed stage passes; writes build-plan04/verification_summary.json.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build-plan04"

PLAN04_CPP_TUS = [
    "src/FEA/LinearSolver.cpp",
    "src/FEA/CalculiXModalSolver.cpp",
    "src/FEA/CalculiXThermalSolver.cpp",
    "src/Electrical/MNASolver.cpp",
    "src/Electrical/NgspiceCircuitSolver.cpp",
    "src/Materials/MaterialDatabase.cpp",
    "src/Thermal/ThermalSolver.cpp",
    "src/Physics/RigidBody.cpp",
]

MAIN_TEST_EXTRA_TUS = [
    "src/Core/Logger.cpp",
    "src/Core/ExternalEngineManager.cpp",
    "src/Core/Phase5PhysicsIntegration.cpp",
    "src/Graphics/Camera.cpp",
    "src/Graphics/MeshGenerator.cpp",
    "src/Workshop3D/PartLibrary.cpp",
    "src/Workshop3D/AssemblyManager.cpp",
    "src/Workshop3D/CADImporter.cpp",
    "src/Workshop3D/WorkshopManager.cpp",
    "src/Workshop3D/WorkshopSceneSync.cpp",
    "src/CAD/CADIntegration.cpp",
    "src/FEA/CalculiXPipeline.cpp",
    "src/FEA/MeshQuality.cpp",
    "src/FEA/VolumetricMesher.cpp",
    "src/Physics/CollisionDetection.cpp",
    "src/Physics/PhysicsEngine.cpp",
    "src/Math/ConstraintSolver.cpp",
    "src/Assembly/AssemblyGraph.cpp",
    "src/Assembly/AttachmentManager.cpp",
    "src/Assembly/KinematicSolver.cpp",
    "src/Assembly/InterferenceCheck.cpp",
    "src/Simulation/SimulationEngine.cpp",
    "src/Simulation/Scheduler.cpp",
    "src/Simulation/CouplingManager.cpp",
    "src/Simulation/BridgeClient.cpp",
    "src/Scene/Scene.cpp",
    "src/Scene/SceneSystems.cpp",
    "src/Scene/ComponentCatalog.cpp",
    "src/Data/SceneGraph.cpp",
    "src/Input/InputManager.cpp",
    "src/Input/SpaceMouseDriver.cpp",
    "src/Geometry/SolidBody.cpp",
    "src/Geometry/BRepQueries.cpp",
    "src/Geometry/TopologyValidator.cpp",
    "src/Geometry/AABB.cpp",
    "src/Geometry/ExtrudeOp.cpp",
    "src/Geometry/operations/BooleanOp.cpp",
    "src/Geometry/operations/RevolveOp.cpp",
    "src/Geometry/Sketch/Sketch2D.cpp",
    "src/Geometry/Sketch/ConstraintSolver2D.cpp",
]


def run_cmd(cmd: List[str], env: Optional[dict] = None, timeout: int = 300) -> Tuple[int, str]:
    proc = subprocess.run(
        cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, timeout=timeout, check=False,
    )
    return proc.returncode, proc.stdout


def find_include(rel_header: str, candidates: List[str]) -> Optional[Path]:
    for c in candidates:
        p = Path(c)
        if not p.is_absolute():
            p = ROOT / p
        if (p / rel_header).is_file():
            return p
    return None


def discover_includes() -> Dict[str, Path]:
    env_eigen = os.environ.get("EIGEN_INCLUDE_DIR")
    inc: Dict[str, Path] = {"src": ROOT / "src"}
    eigen = find_include("Eigen/Dense", [
        env_eigen or "",
        "codes/code 4/examples/ThirdPartyLibs/Eigen",
        "codes/code 4/examples/ThirdPartyLibs",
        "external/eigen",
        "/usr/include/eigen3",
        "/usr/local/include/eigen3",
    ])
    entt = find_include("entt/entt.hpp", [
        "codes/entt-main/single_include", "codes/entt-main/src", "external/entt/single_include", "/usr/include",
    ])
    json_inc = find_include("nlohmann/json.hpp", [
        "build2/_deps/nlohmann_json-src/single_include",
        "codes/code 7/src/3rdParty/json/single_include",
        "/usr/include", "/usr/local/include",
    ])
    httplib_inc = find_include("httplib.h", [
        "build2/_deps/cpp_httplib-src", "external/cpp-httplib", "/usr/include", "/usr/local/include",
    ])
    for name, p in (("eigen", eigen), ("entt", entt), ("nlohmann_json", json_inc), ("httplib", httplib_inc)):
        if p is not None:
            inc[name] = p
    return inc


def newest_mtime(paths: List[Path]) -> float:
    newest = 0.0
    for p in paths:
        if p.is_file():
            newest = max(newest, p.stat().st_mtime)
        elif p.is_dir():
            for sub in p.rglob("*.hpp"):
                if sub.is_file():
                    newest = max(newest, sub.stat().st_mtime)
    return newest


def compile_objects(
    tus: List[str], obj_dir: Path, inc: Dict[str, Path], jobs: int = 2, opt: str = "-O2", extra_defs: Optional[List[str]] = None
) -> List[Path]:
    obj_dir.mkdir(parents=True, exist_ok=True)
    hdr_mtime = newest_mtime([ROOT / "src"])
    flags = ["-std=c++20", opt, "-g0"] + (extra_defs or ["-DNDEBUG"])
    for p in inc.values():
        flags += ["-I", str(p)]

    pending: List[Tuple[Path, Path]] = []
    outputs: List[Path] = []
    for tu in tus:
        src = ROOT / tu
        obj = obj_dir / (tu.replace("/", "_") + ".o")
        outputs.append(obj)
        if not obj.exists() or src.stat().st_mtime > obj.stat().st_mtime or hdr_mtime > obj.stat().st_mtime:
            pending.append((src, obj))

    cxx = os.environ.get("CXX", "g++")

    def compile_one(item: Tuple[Path, Path]) -> Tuple[Path, int, str]:
        src, obj = item
        rc, out = run_cmd([cxx] + flags + ["-c", str(src), "-o", str(obj)], timeout=600)
        return obj, rc, out

    if pending:
        print(f"  Compiling {len(pending)} C++ TU(s) ({opt}, -j{jobs})...", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            for obj, rc, out in pool.map(compile_one, pending):
                if rc != 0:
                    raise RuntimeError(f"C++ compilation failed for {obj.name}:\n{out}")
    return outputs


def git_sha() -> str:
    rc, out = run_cmd(["git", "rev-parse", "HEAD"])
    return out.strip() if rc == 0 else "unknown"


def stage_python_benchmarks(summary: dict) -> bool:
    print("\n[1/7] Python reference benchmarks (stdlib CLI, 21 fixtures)...", flush=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    out_json = BUILD / "python_benchmarks.json"
    env = dict(os.environ, PYTHONPATH=str(ROOT / "ai_service"))
    with tempfile.TemporaryDirectory(prefix="p04-verify-state-") as state_dir:
        rc, out = run_cmd(
            [sys.executable, "-m", "solvers", "--state-dir", state_dir, "benchmarks", "--out", str(out_json)],
            env=env, timeout=120,
        )
    if rc != 0 or not out_json.is_file():
        print(out)
        summary["python_benchmarks"] = {"ok": False, "output_tail": out[-2000:]}
        return False
    data = json.loads(out_json.read_text(encoding="utf-8"))
    s = data.get("summary", {})
    ok = s.get("failed", 1) == 0 and s.get("passed", 0) == s.get("total", 0) and s.get("total", 0) == 21
    summary["python_benchmarks"] = {"ok": ok, "summary": s, "report": str(out_json.relative_to(ROOT))}
    print(f"  Benchmarks: {s.get('passed')}/{s.get('total')} passed in {s.get('total_wall_time_s', 0):.3f}s", flush=True)
    return ok


def stage_python_cli_negative(summary: dict) -> bool:
    print("\n[2/7] Python CLI fail-visibly negative controls...", flush=True)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "ai_service"))
    checks = {}
    with tempfile.TemporaryDirectory(prefix="p04-verify-neg-") as state_dir:
        base = [sys.executable, "-m", "solvers", "--state-dir", state_dir]
        beam_valid_tail = '"width": 0.05, "height": 0.02, "youngs_modulus": 210e9, "tip_force": -100}'
        cases = {
            "unavailable_contact": ["validate", "mechanics.contact.friction", "--input", "{}"],
            "unknown_solver": ["validate", "nonexistent.solver", "--input", "{}"],
            "negative_length_beam": ["validate", "beam.cantilever.analytic", "--input",
                '{"length": -1, ' + beam_valid_tail],
            "bad_unit_mm_for_youngs": ["validate", "beam.cantilever.analytic", "--input",
                '{"length": 1.0, "width": 0.05, "height": 0.02, "youngs_modulus": {"value": 210, "unit": "mm"}, "tip_force": -100}'],
        }

        all_ok = True
        for name, args in cases.items():
            rc, out = run_cmd(base + args, env=env, timeout=30)
            parsed = None
            start_j, end_j = out.find("{"), out.rfind("}")
            if start_j >= 0 and end_j > start_j:
                try:
                    parsed = json.loads(out[start_j:end_j + 1])
                except json.JSONDecodeError:
                    parsed = None
            rejected = rc != 0 and isinstance(parsed, dict) and parsed.get("ok") is False
            checks[name] = {"rejected": rejected, "exit_code": rc, "error_code": (parsed or {}).get("error", {}).get("code")}
            all_ok = all_ok and rejected
    summary["python_cli_negative"] = {"ok": all_ok, "checks": checks}
    print(f"  CLI negative controls: {sum(1 for c in checks.values() if c['rejected'])}/{len(checks)} rejected with structured errors", flush=True)
    return all_ok


def pick_pytest_python() -> Optional[Path]:
    venv_py = ROOT / ".venv" / "bin" / "python"
    for cand in ([venv_py] if venv_py.is_file() else []) + [Path(sys.executable)]:
        rc, _ = run_cmd([str(cand), "-c", "import pytest"], timeout=15)
        if rc == 0:
            return cand
    return None


def stage_python_pytest(summary: dict) -> bool:
    print("\n[3/7] Python pytest suite (contracts, solvers, benchmarks, jobs, HTTP containment)...", flush=True)
    py = pick_pytest_python()
    if py is None:
        print("  pytest not installed — skipped (stdlib benchmark + CLI checks already ran).", flush=True)
        summary["python_pytest"] = {"ok": True, "skipped": True, "reason": "pytest not installed"}
        return True
    env = dict(os.environ, PYTHONPATH=str(ROOT / "ai_service"))
    tests = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "ai_service" / "tests").glob("test_plan04_*.py"))
    tests += ["ai_service/tests/test_group04_fea.py", "ai_service/tests/test_group05_cfd.py"]
    rc, out = run_cmd([str(py), "-m", "pytest", *tests, "-q", "--tb=short"], env=env, timeout=300)
    (BUILD / "pytest.log").write_text(out, encoding="utf-8")
    m = re.search(r"(\d+) passed", out)
    passed = int(m.group(1)) if m else 0
    ok = rc == 0 and passed >= 77
    summary["python_pytest"] = {"ok": ok, "interpreter": str(py.relative_to(ROOT)) if py.is_relative_to(ROOT) else str(py),
                                "passed": passed, "exit_code": rc}
    print(f"  pytest: {passed} passed (exit {rc})", flush=True)
    if not ok:
        print(out[-3000:])
    return ok


def stage_cpp_plan04(summary: dict, inc: Dict[str, Path], jobs: int) -> bool:
    print("\n[4/7] C++ Plan 04 validation suite (tests/plan04/plan04_cpp_tests.cpp)...", flush=True)
    if "eigen" not in inc:
        summary["cpp_plan04"] = {"ok": False, "reason": "Eigen3 headers not found (set EIGEN_INCLUDE_DIR or install libeigen3-dev)"}
        print("  ERROR: Eigen3 headers not found", flush=True)
        return False
    if "nlohmann_json" not in inc:
        summary["cpp_plan04"] = {"ok": False, "reason": "nlohmann/json.hpp not found"}
        return False
    try:
        objs = compile_objects(PLAN04_CPP_TUS, BUILD / "verify_obj", inc, jobs=jobs)
        exe = BUILD / "verify_plan04_cpp"
        flags = ["-std=c++20", "-O2", "-DNDEBUG"]
        for p in inc.values():
            flags += ["-I", str(p)]
        cxx = os.environ.get("CXX", "g++")
        rc, out = run_cmd([cxx] + flags + ["tests/plan04/plan04_cpp_tests.cpp"] + [str(o) for o in objs] +
                          ["-o", str(exe), "-lpthread"], timeout=300)
        if rc != 0:
            raise RuntimeError(out)
        rc, out = run_cmd([str(exe)], timeout=180)
    except Exception as exc:
        summary["cpp_plan04"] = {"ok": False, "error": str(exc)[-3000:]}
        print(f"  ERROR: {exc}", flush=True)
        return False
    (BUILD / "plan04_cpp_tests.log").write_text(out, encoding="utf-8")
    metrics = {}
    for line in out.splitlines():
        if line.startswith("METRIC:"):
            metrics.update(json.loads(line[len("METRIC:"):]))
    m = re.search(r"Plan 04 C\+\+ Results: (\d+) passed, (\d+) failed", out)
    passed = int(m.group(1)) if m else 0
    failed = int(m.group(2)) if m else -1
    ok = rc == 0 and failed == 0 and passed >= 118
    cxx_version = subprocess.run([os.environ.get("CXX", "g++"), "--version"],
                                 capture_output=True, text=True).stdout.splitlines()[:1]
    summary["cpp_plan04"] = {"ok": ok, "passed": passed, "failed": failed, "metrics": metrics,
                             "cxx_version": cxx_version[0] if cxx_version else "unknown",
                             "includes": {k: str(v.relative_to(ROOT)) if v.is_relative_to(ROOT) else str(v) for k, v in inc.items()}}
    print(f"  C++ Plan 04: {passed} passed, {failed} failed", flush=True)
    if not ok:
        print(out[-3000:])
        # Name each failing check as an annotation (log/artifact access is
        # not always possible after the run).
        for line in out.splitlines():
            if "[FAIL]" in line:
                print(f"::error title=plan04 cpp_plan04 check::{line.strip()[:300]}", flush=True)
    return ok


def stage_cpp_main_test(summary: dict, inc: Dict[str, Path], jobs: int) -> bool:
    print("\n[5/7] C++ legacy regression suite (tests/main_test.cpp)...", flush=True)
    needed = ("eigen", "entt", "nlohmann_json", "httplib")
    missing = [k for k in needed if k not in inc]
    if missing:
        print(f"  Skipped: missing headers {missing}", flush=True)
        summary["cpp_main_test"] = {"ok": True, "skipped": True, "missing": missing}
        return True
    try:
        all_tus = sorted(set(PLAN04_CPP_TUS + MAIN_TEST_EXTRA_TUS))
        objs = compile_objects(all_tus, BUILD / "main_test_obj", inc, jobs=jobs, opt="-O0", extra_defs=["-DSZM_HEADLESS=1"])
        exe = BUILD / "verify_main_test"
        flags = ["-std=c++20", "-O0", "-g0", "-DSZM_HEADLESS=1"]
        for p in inc.values():
            flags += ["-I", str(p)]
        cxx = os.environ.get("CXX", "g++")
        rc, out = run_cmd([cxx] + flags + ["tests/main_test.cpp"] + [str(o) for o in objs] +
                          ["-o", str(exe), "-lpthread"], timeout=300)
        if rc != 0:
            raise RuntimeError(out)
        rc, out = run_cmd([str(exe)], timeout=180)
    except Exception as exc:
        summary["cpp_main_test"] = {"ok": False, "error": str(exc)[-3000:]}
        print(f"  ERROR: {exc}", flush=True)
        return False
    (BUILD / "main_test.log").write_text(out, encoding="utf-8")
    m = re.search(r"Results: (\d+) passed, (\d+) failed", out)
    passed = int(m.group(1)) if m else 0
    failed = int(m.group(2)) if m else -1
    ok = rc == 0 and failed == 0 and passed >= 106
    summary["cpp_main_test"] = {"ok": ok, "passed": passed, "failed": failed}
    print(f"  main_test: {passed} passed, {failed} failed", flush=True)
    return ok


def stage_mutations(summary: dict, inc: Dict[str, Path], jobs: int) -> bool:
    print("\n[6/7] Fail-visibly C++ mutation checks (mutants MUST fail)...", flush=True)
    if "eigen" not in inc or not (BUILD / "verify_obj").is_dir():
        summary["mutation_checks"] = {"ok": True, "skipped": True, "reason": "C++ stage unavailable"}
        return True
    mut_dir = BUILD / "verify_mutants"
    mut_dir.mkdir(parents=True, exist_ok=True)
    obj_dir = BUILD / "verify_obj"

    mut_inc = dict(inc)
    mut_inc["thermal_dir"] = ROOT / "src" / "Thermal"
    mut_inc["fea_dir"] = ROOT / "src" / "FEA"
    flags = ["-std=c++20", "-O2", "-DNDEBUG"]
    for p in mut_inc.values():
        flags += ["-I", str(p)]
    base_objs = list(obj_dir.glob("*.o"))
    results = {}

    # Mutant A: drop convection area factor.
    th_src = (ROOT / "src/Thermal/ThermalSolver.cpp").read_text(encoding="utf-8")
    target_a = "const double hA = static_cast<double>(bc.convectionCoeff) * static_cast<double>(bc.area);"
    assert target_a in th_src, "Mutant A anchor missing"
    mut_a = mut_dir / "ThermalSolver_no_area.cpp"
    mut_a.write_text(th_src.replace(target_a, "const double hA = static_cast<double>(bc.convectionCoeff);"), encoding="utf-8")

    # Mutant B: restore silent 200 GPa material default.
    fe_src = (ROOT / "src/FEA/LinearSolver.cpp").read_text(encoding="utf-8")
    target_b = 'const double E = mat->youngsModulus * 1e9; // MaterialDatabase stores GPa'
    assert target_b in fe_src, "Mutant B anchor missing"
    fe_mut = re.sub(
        r'if \(!mat\) \{.*?\n    \}\n    const double E = mat->youngsModulus \* 1e9; // MaterialDatabase stores GPa\n'
        r'    const double nu = mat->poissonsRatio;',
        'const double E = mat ? mat->youngsModulus * 1e9 : 200e9;\n    const double nu = mat ? mat->poissonsRatio : 0.30;',
        fe_src, count=1, flags=re.S,
    )
    assert fe_mut != fe_src, "Mutant B replacement did not apply"
    mut_b = mut_dir / "LinearSolver_silent_mat.cpp"
    mut_b.write_text(fe_mut, encoding="utf-8")

    cxx = os.environ.get("CXX", "g++")
    for name, mut_cpp, excl in (
        ("missing_convection_area", mut_a, "src_Thermal_ThermalSolver.cpp.o"),
        ("silent_200gpa_material", mut_b, "src_FEA_LinearSolver.cpp.o"),
    ):
        mut_obj = mut_dir / (name + ".o")
        rc, out = run_cmd([cxx] + flags + ["-c", str(mut_cpp), "-o", str(mut_obj)], timeout=300)
        if rc != 0:
            results[name] = {"killed": False, "stage": "compile", "error": out[-1000:]}
            continue
        exe = mut_dir / ("test_" + name)
        link_objs = [str(o) for o in base_objs if o.name != excl] + [str(mut_obj)]
        rc, out = run_cmd([cxx] + flags + ["tests/plan04/plan04_cpp_tests.cpp"] + link_objs +
                          ["-o", str(exe), "-lpthread"], timeout=300)
        if rc != 0:
            results[name] = {"killed": False, "stage": "link", "error": out[-1000:]}
            continue
        rc, out = run_cmd([str(exe)], timeout=120)
        m = re.search(r"Plan 04 C\+\+ Results: (\d+) passed, (\d+) failed", out)
        failed = int(m.group(2)) if m else -1
        killed = rc != 0 and failed > 0
        results[name] = {"killed": killed, "exit_code": rc, "failed_checks": failed}
        print(f"  Mutant {name}: {'KILLED' if killed else 'SURVIVED (ERROR!)'} ({failed} failing checks)", flush=True)

    ok = all(r.get("killed") for r in results.values()) and len(results) == 2
    summary["mutation_checks"] = {"ok": ok, "mutants": results}
    return ok



def stage_external_solvers(summary: dict, require_all: bool) -> bool:
    print("\n[7/7] External real-binary solvers (gmsh / CalculiX / ngspice; 12.003)...", flush=True)
    cmd = [sys.executable, str(ROOT / "scripts" / "verify_external_solvers.py")]
    if require_all:
        cmd.append("--require-all")
    rc, out = run_cmd(cmd, timeout=300)
    (BUILD / "external_solvers.log").write_text(out, encoding="utf-8")
    # Forward to stdout so ::error:: annotations and results land in the job
    # log (previously swallowed into the artifact only).
    print(out, flush=True)
    parsed: dict = {}
    try:
        parsed = json.loads(out[out.index("{"):]) if "{" in out else {}
    except json.JSONDecodeError:
        parsed = {}
    summary["external_solvers"] = {"ok": rc == 0, "require_all": require_all, "results": parsed}
    for name, row in sorted(parsed.items()):
        print(f"  {name}: {row.get('status')} {row.get('metric', row.get('reason', row.get('error', '')))}", flush=True)
    return rc == 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-main-test", action="store_true", help="Skip full tests/main_test.cpp build (saves ~60s)")
    ap.add_argument("--skip-mutations", action="store_true", help="Skip C++ mutation kill checks")
    ap.add_argument("--require-all", action="store_true", help="Missing external solver binaries (gmsh/ccx/ngspice) fail stage 7 (12.003)")
    ap.add_argument("--skip-external", action="store_true", help="Skip the external real-binary solver stage")
    ap.add_argument("--jobs", type=int, default=2, help="Max parallel g++ processes (default 2 for <=4 GiB RAM)")
    ap.add_argument("--out", default=str(BUILD / "verification_summary.json"), help="Output JSON summary path")
    args = ap.parse_args()

    t0 = time.monotonic()
    BUILD.mkdir(parents=True, exist_ok=True)
    inc = discover_includes()
    summary: dict = {
        "plan": "04-validated-physics-and-simulation",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_sha(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "disclaimer": "Validation evidence only; does NOT constitute safety or regulatory certification.",
    }
    named_stages = [
        ("python_benchmarks", stage_python_benchmarks(summary)),
        ("python_cli_negative", stage_python_cli_negative(summary)),
        ("python_pytest", stage_python_pytest(summary)),
        ("cpp_plan04", stage_cpp_plan04(summary, inc, max(1, args.jobs))),
        ("cpp_main_test", (True if args.skip_main_test else stage_cpp_main_test(summary, inc, max(1, args.jobs)))),
        ("cpp_mutations", (True if args.skip_mutations else stage_mutations(summary, inc, max(1, args.jobs)))),
        ("external_solvers", (True if args.skip_external else stage_external_solvers(summary, args.require_all))),
    ]
    stages = [ok for _, ok in named_stages]
    # Workflow annotations survive even when job logs/artifacts cannot be
    # fetched afterwards; name every failed stage with its summary slice.
    for stage_name, stage_ok in named_stages:
        if not stage_ok:
            detail = " ".join(json.dumps(summary.get(stage_name, {}), default=str).split())[:600]
            print(f"::error title=plan04 stage {stage_name}::{detail}", flush=True)
    summary["wall_time_s"] = round(time.monotonic() - t0, 3)
    summary["ok"] = all(stages)
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("\n" + "=" * 60)
    print(f"Plan 04 verification: {'PASS' if summary['ok'] else 'FAIL'} in {summary['wall_time_s']:.1f}s")
    print(f"Summary JSON: {out_path.relative_to(ROOT)}")
    print("=" * 60)
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
