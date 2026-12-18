#!/usr/bin/env python3
"""Independent measurement oracle for tests/fixtures/metrology.

The generator is never imported. Reads DXF with ezdxf, STEP with the existing
OCCT WASM importer (Node), and optional USDA with OpenUSD. Fails closed on
missing dependencies or files; reports machine-readable discrepancies.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "tests/fixtures/metrology"


class Report:
    def __init__(self) -> None:
        self.discrepancies: list[dict[str, Any]] = []
        self.measurements: dict[str, Any] = {}

    def fail(self, path: str, expected: Any, actual: Any, code: str, tolerance: float = 0) -> None:
        # JSON reports remain parseable even for a malformed NaN/Inf observation.
        def safe(value: Any) -> Any:
            if isinstance(value, float) and not math.isfinite(value):
                return str(value)
            if isinstance(value, (list, tuple)):
                return [safe(x) for x in value]
            if isinstance(value, dict):
                return {str(k): safe(v) for k, v in value.items()}
            return value
        self.discrepancies.append({"path": path, "code": code, "expected": safe(expected),
                                   "actual": safe(actual), "tolerance": tolerance})

    def eq(self, path: str, expected: Any, actual: Any) -> None:
        if expected != actual:
            self.fail(path, expected, actual, "mismatch")

    def near(self, path: str, expected: float, actual: Any, tolerance: float) -> None:
        if isinstance(actual, bool) or not isinstance(actual, (int, float)) or not math.isfinite(actual):
            self.fail(path, expected, actual, "invalid_number", tolerance)
        elif abs(actual - expected) > tolerance:
            self.fail(path, expected, actual, "out_of_tolerance", tolerance)

    def vector(self, path: str, expected: Any, actual: Any, tolerance: float) -> None:
        if not isinstance(actual, (list, tuple)) or len(actual) != len(expected):
            self.fail(path, expected, actual, "invalid_vector", tolerance)
            return
        for i, (e, a) in enumerate(zip(expected, actual)):
            if isinstance(e, (list, tuple)):
                self.vector(f"{path}[{i}]", e, a, tolerance)
            else:
                self.near(f"{path}[{i}]", e, a, tolerance)

    def field(self, path: str, data: Any, key: str) -> Any:
        if not isinstance(data, dict) or key not in data:
            self.fail(f"{path}.{key}", "present", None, "missing_field")
            return None
        return data[key]

    def result(self) -> dict[str, Any]:
        return {"ok": not self.discrepancies, "discrepancies": self.discrepancies,
                "measurements": self.measurements}


def check_dxf(report: Report, filename: str, path: Path, expected: dict, tolerance: float) -> None:
    import ezdxf
    doc = ezdxf.readfile(path)
    audit = doc.audit()
    report.eq(f"{filename}.audit_errors", 0, len(audit.errors))
    unit_code = doc.header.get("$INSUNITS", 0)
    report.eq(f"{filename}.unit_code", {"mm": 4, "inch": 1}[expected["native_unit"]], unit_code)
    entities = list(doc.modelspace())
    report.eq(f"{filename}.entity_count", 1, len(entities))
    if len(entities) != 1 or entities[0].dxftype() != "LWPOLYLINE":
        report.fail(f"{filename}.entity", "one closed LWPOLYLINE", [e.dxftype() for e in entities], "invalid_entity")
        return
    poly = entities[0]
    report.eq(f"{filename}.closed", True, poly.closed)
    vertices = list(poly.get_points("xyb"))
    report.eq(f"{filename}.vertex_count", 4, len(vertices))
    if len(vertices) != 4:
        return
    report.eq(f"{filename}.straight_edges", True, all(b == 0 for _, _, b in vertices))
    # Convert by the ACTUAL declaration; a changed $INSUNITS cannot pass by
    # retaining numerically correct native coordinates.
    factor = {1: 25.4, 4: 1, 6: 1000}.get(unit_code)
    if factor is None:
        report.fail(f"{filename}.units", "inch, mm or m", unit_code, "unsupported_unit")
        return
    points = [(x * factor, y * factor) for x, y, _ in vertices]
    bounds = [[min(p[i] for p in points) for i in range(2)],
              [max(p[i] for p in points) for i in range(2)]]
    twice_area = sum(x * points[(i+1) % 4][1] - points[(i+1) % 4][0] * y
                     for i, (x, y) in enumerate(points))
    area = abs(twice_area) / 2
    report.vector(f"{filename}.bounds_mm", expected["bounds_mm"], bounds, tolerance)
    report.near(f"{filename}.area_mm2", expected["area_mm2"], area, 1e-5)
    report.eq(f"{filename}.ccw", True, twice_area > 0)
    report.measurements[filename] = {"bounds_mm": bounds, "area_mm2": area, "unit_code": unit_code}


def check_step(report: Report, filename: str, path: Path, expected: dict, tolerance: float) -> None:
    # OCCT is a separate implementation from the authored AP214 text. The
    # importer requests mm; declared STEP units are converted by the kernel.
    result = subprocess.run(["node", str(ROOT / "scripts/metrology_step_occt.cjs"), str(path)],
                            capture_output=True, text=True, timeout=40, check=True)
    observed = json.loads(result.stdout)
    report.eq(f"{filename}.solid_count", 1, observed["solid_count"])
    report.vector(f"{filename}.bounds_mm", expected["bounds_mm"], observed["bounds_mm"], tolerance)
    report.near(f"{filename}.volume_mm3", expected["volume_mm3"], observed["volume_mm3"], 1e-4)
    report.measurements[filename] = observed


def check_usd(report: Report, path: Path, expected: dict, declared_unit: str) -> None:
    from pxr import Usd, UsdGeom
    stage = Usd.Stage.Open(str(path))
    if not stage:
        raise ValueError("OpenUSD cannot open stage")
    unit = UsdGeom.GetStageMetersPerUnit(stage)
    report.eq("usd.authored_meters_per_unit", True, stage.HasAuthoredMetadata("metersPerUnit"))
    report.near("usd.meters_per_unit", {"mm": 0.001, "m": 1}[declared_unit], unit, 1e-12)
    meshes = [p for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
    report.eq("usd.item_count", expected["item_count"], len(meshes))
    prim = stage.GetPrimAtPath(expected["prim"])
    if not prim or not prim.IsA(UsdGeom.Mesh):
        report.fail("usd.prim", expected["prim"], None, "missing_prim")
        return
    # Compute bounds from actual points under full world transforms, not from
    # authored extent (which could be stale/false). OpenUSD supplies the matrix.
    matrix = UsdGeom.XformCache().GetLocalToWorldTransform(prim)
    points = UsdGeom.Mesh(prim).GetPointsAttr().Get()
    if not points:
        report.fail("usd.points", "nonempty Mesh points", None, "empty_mesh")
        return
    transformed = [matrix.Transform(p) for p in points]
    factor = unit * 1000.0  # stage coordinates -> millimetres
    bounds = [[min(p[i] for p in transformed) * factor for i in range(3)],
              [max(p[i] for p in transformed) * factor for i in range(3)]]
    report.vector("usd.world_bounds_mm", expected["bounds_mm"], bounds, 0.25)
    report.measurements["usd"] = {"meters_per_unit": unit, "world_bounds_mm": bounds,
                                  "item_count": len(meshes)}


def check_measurements(report: Report, path: Path, manifest: dict) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    report.eq("reported.unit", "mm", report.field("reported", data, "unit"))
    parts = report.field("reported", data, "parts")
    p = manifest["plate"]
    for name, volume, bounds in (("control", 36000, p["control_bounds_mm"]),
                                 ("drilled", 36000 - math.pi * 4.5**2 * 6, p["drilled_bounds_mm"])):
        item = report.field("reported.parts", parts, name)
        method = report.field(f"reported.parts.{name}", item, "method")
        report.eq(f"reported.parts.{name}.method_valid", True,
                  method in ("exact", "tessellated", "ui"))
        bound_tol = {"exact": 1e-6, "tessellated": 0.25, "ui": 0.05}.get(method, 0)
        volume_tol = 3.0 if method == "tessellated" else 1e-5
        report.vector(f"reported.parts.{name}.bounds_mm", bounds,
                      report.field(f"reported.parts.{name}", item, "bounds_mm"), bound_tol)
        report.near(f"reported.parts.{name}.volume_mm3", volume,
                    report.field(f"reported.parts.{name}", item, "volume_mm3"), volume_tol)
    assembly = report.field("reported", data, "assembly")
    ref = manifest["assembly"]
    report.eq("reported.assembly.item_count", ref["item_count"],
              report.field("reported.assembly", assembly, "item_count"))
    report.vector("reported.assembly.world_bounds_mm", ref["world_bounds_mm"],
                  report.field("reported.assembly", assembly, "world_bounds_mm"), 0.05)
    placements = report.field("reported.assembly", assembly, "placements_mm")
    report.eq("reported.assembly.ids", sorted(i["id"] for i in ref["items"]),
              sorted(placements) if isinstance(placements, dict) else None)
    reported_items = report.field("reported.assembly", assembly, "items")
    report.eq("reported.assembly.items_length", 6,
              len(reported_items) if isinstance(reported_items, list) else None)
    if isinstance(reported_items, list):
        by_id = {i.get("id"): i for i in reported_items if isinstance(i, dict)}
        report.eq("reported.assembly.item_ids", sorted(i["id"] for i in ref["items"]),
                  sorted(str(k) for k in by_id))
    else:
        by_id = {}
    for item in ref["items"]:
        report.vector(f"reported.assembly.placements_mm.{item['id']}", item["origin_mm"],
                      report.field("reported.assembly.placements_mm", placements, item["id"]), 0.05)
        actual_item = report.field("reported.assembly.items", by_id, item["id"])
        report.eq(f"reported.assembly.items.{item['id']}.part", item["part"],
                  report.field(f"reported.assembly.items.{item['id']}", actual_item, "part"))
        report.vector(f"reported.assembly.items.{item['id']}.bounds_mm", item["bounds_mm"],
                      report.field(f"reported.assembly.items.{item['id']}", actual_item, "bounds_mm"), 0.25)


def run(pack: Path, measurements: Path | None = None, usd: Path | None = None,
        usd_unit: str = "mm", usd_prim: str | None = None) -> dict[str, Any]:
    report = Report()
    try:
        manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
        report.eq("manifest.schema_version", 1, manifest.get("schema_version"))
        # Freeze the acceptance case independently of the fixture author.
        plate = manifest["plate"]
        for key, value in (("length_mm", 100), ("width_mm", 60), ("thickness_mm", 6),
                           ("hole_diameter_mm", 9)):
            report.near("plate." + key, value, plate.get(key), 1e-9)
        report.vector("plate.hole_center_mm", [0, 0], plate.get("hole_center_mm"), 1e-9)
        report.near("plate.control_volume_mm3", 36000, plate.get("control_volume_mm3"), 1e-6)
        report.near("plate.drilled_volume_mm3", 36000 - math.pi * 4.5**2 * 6,
                    plate.get("drilled_volume_mm3"), 1e-6)
        for name in ("control_bounds_mm", "drilled_bounds_mm"):
            report.vector("plate." + name, [[-50, -30, 0], [50, 30, 6]],
                          plate.get(name), 1e-9)
        assembly = manifest["assembly"]
        report.vector("assembly.world_bounds_mm", [[-50, -30, -6.9], [50, 30, 25]],
                      assembly.get("world_bounds_mm"), 1e-9)
        by_id = {i["id"]: i for i in assembly["items"]}
        for identifier, origin, bounds in (
            ("plate_lower", [0, 0, 0], [[-50, -30, 0], [50, 30, 6]]),
            ("plate_upper", [0, 0, 6], [[-50, -30, 6], [50, 30, 12]]),
        ):
            part = by_id.get(identifier, {})
            report.eq(f"assembly.{identifier}.part", "plate_drilled", part.get("part"))
            report.vector(f"assembly.{identifier}.origin_mm", origin, part.get("origin_mm"), 1e-9)
            report.vector(f"assembly.{identifier}.bounds_mm", bounds, part.get("bounds_mm"), 1e-9)
        report.eq("assembly.item_count", 6, assembly.get("item_count"))
        report.eq("assembly.items_length", 6, len(assembly["items"]))
        report.eq("assembly.unique_ids", 6, len({i["id"] for i in assembly["items"]}))
        report.eq("assembly.two_plates", 2, sum(i["part"] == "plate_drilled" for i in assembly["items"]))
        for axis in range(3):
            report.near(f"assembly.extent_min[{axis}]", min(i["bounds_mm"][0][axis] for i in assembly["items"]),
                        assembly["world_bounds_mm"][0][axis], 1e-9)
            report.near(f"assembly.extent_max[{axis}]", max(i["bounds_mm"][1][axis] for i in assembly["items"]),
                        assembly["world_bounds_mm"][1][axis], 1e-9)
        report.eq("assembly.handedness", True, "right-hand" in assembly.get("handedness", ""))
        for name, expected in manifest["inputs"].items():
            path = pack / name
            try:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                report.eq(f"{name}.sha256", expected["sha256"], digest)
                if name.endswith(".dxf"):
                    check_dxf(report, name, path, expected, 1e-6)
                else:
                    check_step(report, name, path, expected, 0.25)
            except Exception as exc:  # invalid external files/dependencies fail closed
                detail = exc.stderr if isinstance(exc, subprocess.CalledProcessError) else str(exc)
                report.fail(name, "readable and measurable", str(detail), "measurement_error")
        if measurements is not None:
            try:
                check_measurements(report, measurements, manifest)
            except Exception as exc:  # malformed external measurements fail closed
                report.fail("reported", "valid measurements", str(exc), "measurement_error")
        if usd is not None:
            try:
                reference = dict(manifest["usd_reference"])
                if usd_prim is not None:
                    reference["prim"] = usd_prim
                check_usd(report, usd, reference, usd_unit)
            except Exception as exc:  # malformed stages/missing OpenUSD fail closed
                report.fail("usd", "readable OpenUSD stage", str(exc), "measurement_error")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report.fail("pack", "valid fixture pack", str(exc), "invalid_pack")
    return report.result()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", type=Path, default=PACK)
    parser.add_argument("--measurements", type=Path, help="external result JSON (see fixture README)")
    parser.add_argument("--usd", type=Path, help="external USDA stage; defaults to reference square prim")
    parser.add_argument("--usd-unit", choices=("mm", "m"), default="mm")
    parser.add_argument("--usd-prim", help="Mesh prim to measure (e.g. /Scene/Square_100mm/Geom)")
    parser.add_argument("--json", type=Path, help="also write report JSON to this path")
    args = parser.parse_args()
    result = run(args.pack_dir, args.measurements, args.usd, args.usd_unit, args.usd_prim)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    print(text, end="")
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
