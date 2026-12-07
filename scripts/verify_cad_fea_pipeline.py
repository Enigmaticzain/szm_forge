#!/usr/bin/env python3
"""End-to-end CAD -> Gmsh Tet4 mesh -> validated solver verification.

Stages:
  1. mesh         : real Gmsh/OpenCASCADE volumetric mesh of a prism
  2. export       : write mesh JSON + .msh + STEP B-Rep for the record
  3. compile      : build tests/test_cad_mesh_fea.cpp against the FEA module
  4. solve        : run the validated LinearStaticSolver and compare against
                    Euler-Bernoulli cantilever theory (deflection + stress)

Exit code 0 only when every stage succeeds. Artifacts go to build-cad/.
Gmsh must be importable (``pip install gmsh``); the wheel bundles libgmsh and
OpenCASCADE, but on minimal containers the GL/X11 libraries it links against
may need to be present.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build-cad"


def run(cmd: list[str], timeout: int = 900, env: dict | None = None) -> tuple[int, str]:
    proc = subprocess.run(
        cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, timeout=timeout, check=False,
    )
    return proc.returncode, proc.stdout


def find_include(header: str, candidates: list[str]) -> Path | None:
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate)
        if not path.is_absolute():
            path = ROOT / path
        for base in (path, path / "include"):
            if (base / header).is_file():
                return base
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--length", type=float, default=0.10)
    parser.add_argument("--width", type=float, default=0.05)
    parser.add_argument("--height", type=float, default=0.02)
    parser.add_argument("--size", type=float, default=0.0075, help="STEP round-trip mesh size")
    parser.add_argument("--sizes", default="0.010,0.0075,0.005,0.0035",
                        help="comma-separated mesh sizes for the convergence sweep")
    parser.add_argument("--force", type=float, default=-1000.0)
    parser.add_argument("--skip-compile", action="store_true")
    args = parser.parse_args()

    BUILD.mkdir(exist_ok=True)
    sys.path.insert(0, str(ROOT / "ai_service"))
    try:
        import cad_mesher
    except Exception as exc:  # pragma: no cover - environment dependent
        print(f"[1/4] Gmsh unavailable: {exc}")
        print("Install with: pip install gmsh (and the GL/X11 runtime libraries it links to)")
        return 2

    if not cad_mesher.gmsh_available():
        print("[1/4] Gmsh Python module present but libgmsh could not be loaded")
        return 2

    material = cad_mesher.MaterialAssignment(210e9, 0.3, 7850.0, 250e6)
    sizes = [float(value) for value in args.sizes.split(",") if value.strip()]
    sizes = sorted(sizes, reverse=True)

    meshes: list[tuple[float, dict, float]] = []
    for size in sizes:
        started = time.perf_counter()
        mesh = cad_mesher.mesh_box(
            args.length, args.width, args.height, cad_mesher.MeshSettings(size), material,
            total_force_n=(0.0, 0.0, args.force),
        )
        meshes.append((size, mesh, time.perf_counter() - started))
    (BUILD / "mesh.json").write_text(json.dumps(meshes[-1][1]), encoding="utf-8")

    meta = meshes[-1][1]["metadata"]
    print(f"[1/4] Gmsh {meta['mesher_version']} / {meta['kernel']} (mesh sizes "
          f"{', '.join(f'{size:g}' for size in sizes)} m):")
    for size, mesh, seconds in meshes:
        stats = mesh["metadata"]
        print(f"      size={size:g} m -> {stats['node_count']} nodes, "
              f"{stats['element_count']} Tet4, rel volume err "
              f"{stats['relative_volume_error']:.3e}, {seconds:.2f}s")

    step_path = BUILD / "cantilever.step"
    cad_mesher.export_step_box(args.length, args.width, args.height, str(step_path))
    step_mesh = cad_mesher.mesh_step(
        str(step_path), cad_mesher.MeshSettings(args.size), material,
        total_force_n=(0.0, 0.0, args.force))
    (BUILD / "step_mesh.json").write_text(json.dumps(step_mesh), encoding="utf-8")
    print(f"[2/4] STEP B-Rep round trip ({step_path.name}): "
          f"{step_mesh['metadata']['element_count']} Tet4, rel volume err "
          f"{step_mesh['metadata']['relative_volume_error']:.3e}")

    if args.skip_compile:
        print("[3/4] skipped compilation (--skip-compile)")
        return 0

    exe = BUILD / "test_cad_mesh_fea"
    if not exe.is_file() or args.skip_compile is False:
        eigen = find_include("Eigen/Dense", [
            os.environ.get("EIGEN_INCLUDE_DIR", ""),
            "codes/code 4/examples/ThirdPartyLibs/Eigen",
            "codes/code 4/examples/ThirdPartyLibs",
            "external/eigen", "/usr/include/eigen3", "/usr/local/include/eigen3",
        ])
        json_inc = find_include("nlohmann/json.hpp", [
            "build2/_deps/nlohmann_json-src/single_include",
            "codes/code 7/src/3rdParty/json/single_include",
            "/usr/include", "/usr/local/include",
        ])
        if eigen is None or json_inc is None:
            print(f"[3/4] Missing headers (Eigen={eigen}, nlohmann={json_inc})")
            return 2
        command = [
            "g++", "-std=c++20", "-O2", "-I", str(ROOT / "src"),
            "-I", str(eigen), "-I", str(json_inc),
            str(ROOT / "tests" / "test_cad_mesh_fea.cpp"),
            str(ROOT / "src" / "FEA" / "LinearSolver.cpp"),
            str(ROOT / "src" / "Materials" / "MaterialDatabase.cpp"),
            "-o", str(exe),
        ]
        rc, out = run(command, timeout=900)
        (BUILD / "compile.log").write_text(out, encoding="utf-8")
        if rc != 0:
            print("[3/4] Compilation failed:\n" + out[-4000:])
            return 1
        print("[3/4] Compiled tests/test_cad_mesh_fea.cpp")

    import re
    results = []
    failures = 0
    for size, mesh, _ in meshes:
        mesh_path = BUILD / f"mesh_{size:g}.json"
        mesh_path.write_text(json.dumps(mesh), encoding="utf-8")
        rc, out = run([str(exe), str(mesh_path)], timeout=900)
        (BUILD / f"solve_{size:g}.log").write_text(out, encoding="utf-8")
        deflection = re.search(r"deflection_rel_error=([0-9.eE+-]+)", out)
        stress = re.search(r"stress_rel_error=([0-9.eE+-]+)", out)
        displacement = re.search(r"max_displacement_m=([0-9.eE+-]+)", out)
        iterations = re.search(r"pcg_iterations=(\d+)", out)
        if rc != 0 or not deflection or not stress:
            failures += 1
            print(f"[4/4] size={size:g} FAILED (exit {rc}):\n{out[-2000:]}")
            continue
        results.append((size, mesh["metadata"]["element_count"],
                        float(displacement.group(1)), float(deflection.group(1)),
                        float(stress.group(1)), int(iterations.group(1))))
        print(f"[4/4] size={size:g} m: {mesh['metadata']['element_count']} Tet4, "
              f"tip deflection {float(displacement.group(1)):.6e} m "
              f"(rel err {float(deflection.group(1)):.3%}), peak stress "
              f"(rel err {float(stress.group(1)):.3%}), PCG {iterations.group(1)} it")

    if failures:
        return 1
    if len(results) >= 2:
        deflection_errors = [row[3] for row in results]
        monotone = all(later < earlier for earlier, later in zip(deflection_errors, deflection_errors[1:]))
        print(f"[4/4] refinement: deflection error "
              f"{' -> '.join(f'{value:.3%}' for value in deflection_errors)}")
        if not monotone:
            print("FAIL: deflection error does not decrease under refinement")
            return 1
    if results and results[-1][3] > 0.10:
        print("FAIL: finest mesh deflection error exceeds 10%")
        return 1
    print("CAD -> Gmsh Tet4 -> validated solver pipeline passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
