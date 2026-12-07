#!/usr/bin/env python3
"""Release gate for the OpenCascade CAD kernel (Plan 02 / CAD-01).

Runs the analytic benchmark, the STEP fixture round trip, tessellation quality
and the feature-edit acceptance checks, then writes a machine-readable record.
Exit codes:

    0  all checks passed
    1  a check failed
    2  the kernel is unavailable (capability missing; nothing is reported as passed)
    3  the kernel is unavailable but ``--allow-missing`` was given (reported skipped)

Usage::

    python scripts/cad/verify_kernel.py --require        # release gate
    python scripts/cad/verify_kernel.py --allow-missing  # local dev without OCP
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

EVIDENCE_DIR = ROOT / "agent_plans" / "roadmap_2026-12-06" / "evidence"
FIXTURE_DIR = ROOT / "ai_service" / "tests" / "fixtures" / "cad"


def _relative(actual: float, expected: float) -> float:
    if expected == 0:
        return abs(actual)
    return abs(actual - expected) / abs(expected)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify the SZM Forge CAD kernel")
    parser.add_argument("--require", action="store_true",
                        help="fail when the kernel is unavailable (release gate)")
    parser.add_argument("--allow-missing", action="store_true",
                        help="report the missing kernel as skipped instead of failing")
    parser.add_argument("--output", default=str(EVIDENCE_DIR / "cad_benchmark_results.json"))
    args = parser.parse_args()

    started = time.perf_counter()
    record: Dict[str, Any] = {
        "benchmark": "CAD-01",
        "plan": "agent_plans/roadmap_2026-12-06/files/Plan_02_CAD_and_Parametric_Geometry.md",
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host": {"python": sys.version.split()[0], "platform": sys.platform},
        "checks": [],
        "status": "failed",
    }

    try:
        from cad_kernel import exchange, occt, operations, properties, tessellate
        from cad_kernel.document import KernelDocument
        from cad_kernel.sketch import Sketch
    except Exception as exc:  # noqa: BLE001
        record["status"] = "kernel_unavailable"
        record["error"] = f"{type(exc).__name__}: {exc}"
        _write(record, args.output)
        print(f"kernel unavailable: {record['error']}", file=sys.stderr)
        return 2 if args.require else (3 if args.allow_missing else 1)

    info = occt.occt_info()
    record["kernel"] = {key: info[key] for key in ("kernel", "version", "bindings", "license")}
    if not info["available"]:
        record["status"] = "kernel_unavailable"
        record["error"] = info.get("error")
        _write(record, args.output)
        print(f"kernel unavailable: {record['error']}", file=sys.stderr)
        return 2 if args.require else (3 if args.allow_missing else 1)

    checks: List[Callable[[], Dict[str, Any]]] = []

    def check(name: str, description: str):
        def decorator(function):
            checks.append(lambda: _run(name, description, function))
            return function

        return decorator

    @check("CAD-01.box", "Box volume, area, centroid and centroidal inertia")
    def _box() -> Dict[str, Any]:
        report = properties.mass_properties(occt.make_box(10.0, 20.0, 30.0))
        volume = 6000.0
        expected = {
            "volume_mm3": volume,
            "surface_area_mm2": 2 * (200 + 600 + 300),
            "Ixx": volume * (20.0 ** 2 + 30.0 ** 2) / 12.0,
            "Iyy": volume * (10.0 ** 2 + 30.0 ** 2) / 12.0,
            "Izz": volume * (10.0 ** 2 + 20.0 ** 2) / 12.0,
        }
        measured = {
            "volume_mm3": report["volume_mm3"],
            "surface_area_mm2": report["surface_area_mm2"],
            "Ixx": report["inertia_mm5"][0][0],
            "Iyy": report["inertia_mm5"][1][1],
            "Izz": report["inertia_mm5"][2][2],
        }
        errors = {key: _relative(measured[key], expected[key]) for key in expected}
        return {"expected": expected, "measured": measured, "relative_error": errors,
                "passed": all(error <= 1e-8 for error in errors.values()),
                "tolerance": "relative 1e-8"}

    @check("CAD-01.curved", "Cylinder, sphere, torus and cone analytic properties")
    def _curved() -> Dict[str, Any]:
        results: Dict[str, Any] = {}
        passed = True
        cylinder = properties.mass_properties(occt.make_cylinder(5.0, 20.0))
        volume = math.pi * 25.0 * 20.0
        area = 2 * math.pi * 5.0 * 20.0 + 2 * math.pi * 25.0
        error_v = _relative(cylinder["volume_mm3"], volume)
        error_a = _relative(cylinder["surface_area_mm2"], area)
        results["cylinder"] = {"volume_error": error_v, "area_error": error_a}
        passed &= error_v <= 1e-8 and error_a <= 1e-8

        sphere = properties.mass_properties(occt.make_sphere(10.0))
        sphere_volume = 4.0 / 3.0 * math.pi * 1000.0
        error = _relative(sphere["volume_mm3"], sphere_volume)
        results["sphere"] = {"volume_error": error}
        passed &= error <= 1e-8

        torus = properties.mass_properties(occt.make_torus(20.0, 5.0))
        error = _relative(torus["volume_mm3"], 2 * math.pi ** 2 * 20.0 * 25.0)
        results["torus"] = {"volume_error": error}
        passed &= error <= 1e-8

        cone = properties.mass_properties(occt.make_cone(10.0, 4.0, 15.0))
        error = _relative(cone["volume_mm3"], math.pi * 15.0 / 3.0 * (100.0 + 40.0 + 16.0))
        results["cone"] = {"volume_error": error}
        passed &= error <= 1e-8
        return {"measured": results, "passed": passed, "tolerance": "relative 1e-8"}

    @check("CAD-01.booleans", "Cut/fuse/common volume identities on exact B-Rep")
    def _booleans() -> Dict[str, Any]:
        box = occt.make_box(20.0, 20.0, 20.0)
        drill = occt.make_cylinder(5.0, 20.0)
        quarter = math.pi * 25.0 * 20.0 / 4.0
        cut = properties.volume(operations.boolean("cut", box, drill))
        fuse = properties.volume(operations.boolean("fuse", box, drill))
        common = properties.volume(operations.boolean("common", box, drill))
        errors = {
            "cut": _relative(cut, 8000.0 - quarter),
            "fuse": _relative(fuse, 8000.0 + 3 * quarter),
            "common": _relative(common, quarter),
        }
        return {"measured": {"cut": cut, "fuse": fuse, "common": common},
                "relative_error": errors, "passed": all(error <= 1e-9 for error in errors.values()),
                "tolerance": "relative 1e-9 (both solids share the origin, so a quarter of the "
                             "cylinder intersects the box)"}

    @check("CAD-01.step_fixture", "STEP fixture import matches analytic mass properties")
    def _fixture() -> Dict[str, Any]:
        expected_path = FIXTURE_DIR / "expected_properties.json"
        data = json.loads(expected_path.read_text(encoding="utf-8"))
        fixture = data["fixtures"]["plate_with_hole"]
        imported = exchange.import_step(str(FIXTURE_DIR / fixture["file"]))
        measured = imported["mass_properties"]
        volume_error = _relative(measured["volume_mm3"], fixture["analytic"]["volume_mm3"])
        area_error = _relative(measured["surface_area_mm2"], fixture["analytic"]["surface_area_mm2"])
        return {
            "fixture": fixture["file"],
            "solids": imported["topology"]["solids"],
            "valid": imported["topology"]["valid"],
            "volume_relative_error": volume_error,
            "area_relative_error": area_error,
            "passed": imported["status"] == "success" and volume_error <= 1e-8 and area_error <= 1e-8,
            "tolerance": "relative 1e-8 (OCCT analytic integration)",
        }

    @check("CAD-01.step_round_trip", "STEP export/import preserves exact geometry")
    def _round_trip() -> Dict[str, Any]:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "roundtrip.step"
            result = exchange.round_trip_check(str(FIXTURE_DIR / "plate_with_hole.step"), str(output))
            passed = (
                result["status"] == "passed"
                and (result["volume_relative_error"] or 0) <= 1e-9
                and (result["area_relative_error"] or 0) <= 1e-9
                and (result["centroid_shift_mm"] or 0) <= 1e-6
            )
            result["passed"] = passed
            result["tolerance"] = "volume/area relative 1e-9, centroid shift <= 1e-6 mm"
            return result

    @check("CAD-01.tessellation", "Display mesh tracks the B-Rep volume")
    def _tessellation() -> Dict[str, Any]:
        shape = operations.boolean("cut", occt.make_box(20.0, 20.0, 20.0), occt.make_cylinder(5.0, 20.0))
        mesh = tessellate.tessellate(shape, deflection=0.05)
        quality = tessellate.tessellation_quality(mesh)
        return {"triangle_count": mesh["triangle_count"], "face_groups": len(mesh["face_groups"]),
                "mesh_volume_relative_error": quality["mesh_volume_relative_error"],
                "passed": quality["mesh_volume_relative_error"] < 1e-3
                and len(mesh["face_groups"]) == occt.count_subshapes(shape, "face"),
                "tolerance": "mesh volume within 0.1% of B-Rep; one group per B-Rep face"}

    @check("CAD-01.feature_edit", "Driving-dimension edit preserves topology identity")
    def _feature_edit() -> Dict[str, Any]:
        document = KernelDocument("verify")
        plate = document.add_box(60.0, 40.0, 10.0)
        hole = document.add_hole(plate.id, (10.0, 10.0, 0.0), 4.0)
        document.recompute()
        report = document.edit_parameter(plate.id, {"dz": 20.0})
        volume = document.mass_properties(hole.id)["volume_mm3"]
        expected_volume = 60.0 * 40.0 * 20.0 - math.pi * 16.0 * 20.0
        topology = document.topology_report(hole.id)
        return {
            "recompute_status": report["status"],
            "volume_relative_error": _relative(volume, expected_volume),
            "selection_stable": topology["selection_stable"],
            "created_faces": topology["created"],
            "removed_faces": topology["removed"],
            "passed": report["status"] == "ok"
            and _relative(volume, expected_volume) <= 1e-9
            and topology["selection_stable"],
            "tolerance": "volume relative 1e-9, no face created/removed",
        }

    @check("CAD-01.invalid_profile", "Open profile fails with an actionable diagnostic")
    def _invalid_profile() -> Dict[str, Any]:
        sketch = Sketch()
        a = sketch.add_point(0.0, 0.0)
        b = sketch.add_point(10.0, 0.0)
        sketch.add_line(a, b)
        report = sketch.validate_profile()
        diagnostics = [issue for issue in report["issues"] if "open profile" in issue]
        return {"valid": report["valid"], "diagnostics": report["issues"],
                "passed": report["valid"] is False and bool(diagnostics),
                "tolerance": "exact (profile must be rejected)"}

    @check("CAD-01.constraints", "Sketch constraint solver DOF accounting")
    def _constraints() -> Dict[str, Any]:
        sketch = Sketch()
        sketch.add_rectangle(50.0, 30.0)
        solution = sketch.solve()
        return {"status": solution["status"], "dof": solution["dof"],
                "max_residual": solution["max_residual"],
                "passed": solution["status"] == "fully_constrained" and solution["dof"] == 0
                and solution["max_residual"] <= 1e-9,
                "tolerance": "residual <= 1e-9, DOF == 0"}

    for run in checks:
        record["checks"].append(run())

    failures = [item["id"] for item in record["checks"] if not item["passed"]]
    record["summary"] = {
        "total": len(record["checks"]),
        "passed": len(record["checks"]) - len(failures),
        "failed": failures,
        "duration_s": round(time.perf_counter() - started, 3),
    }
    record["status"] = "passed" if not failures else "failed"
    _write(record, args.output)

    for item in record["checks"]:
        state = "PASS" if item["passed"] else "FAIL"
        print(f"[{state}] {item['id']}: {item['description']}")
    print(f"\n{record['summary']['passed']}/{record['summary']['total']} checks passed "
          f"({record['summary']['duration_s']} s)")
    print(f"record: {args.output}")
    return 0 if not failures else 1


def _run(name: str, description: str, function: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    started = time.perf_counter()
    try:
        payload = function()
    except Exception as exc:  # noqa: BLE001
        return {"id": name, "description": description, "passed": False,
                "error": f"{type(exc).__name__}: {exc}",
                "duration_ms": round((time.perf_counter() - started) * 1000.0, 3)}
    payload.setdefault("passed", False)
    payload.update({"id": name, "description": description,
                    "duration_ms": round((time.perf_counter() - started) * 1000.0, 3)})
    return payload


def _write(record: Dict[str, Any], path: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
