#!/usr/bin/env python3
"""Independent OpenUSD world-width verification for SZM Forge job 1.008.

Reads USDA scenes with Pixar OpenUSD (`pxr`), deriving world-space dimensions
directly from transformed `UsdGeom.Mesh` vertex coordinates and the stage's
authored `metersPerUnit` metadata. Authored `extent` metadata and
`UsdGeom.BBoxCache` are recorded as diagnostics only and are never used as the
authoritative width measurement.

Optional dependency: `usd-core==26.11` (verification tool only, not a runtime
dependency of SZM Forge). Fails closed with exit code 2 if `pxr` is absent.

Examples:
  # Measure a single USDA file directly
  python export.py --usda path/to/scene.usda \
      --expect Box_1=0.100 --expect Cube_10x10=0.010 \
      --expect-ratio Box_1/Cube_10x10=10.0

  # Run the full 1.008 verification matrix (m stage, mm stage, passing
  # controls, spoofed-extent control, and unit-label corruption failures)
  python export.py --suite \
      --scene-usda path/to/artifacts/assignment-007/scene.usda \
      --square-control path/to/tests/fixtures/metrology/square_100mm.usda
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from pxr import Gf, Usd, UsdGeom, Vt
except ImportError as exc:
    print(
        json.dumps(
            {
                "ok": False,
                "status": "MISSING_DEPENDENCY",
                "error": f"OpenUSD Python bindings (pxr / usd-core==26.11) are unavailable: {exc}",
            },
            indent=2,
        )
    )
    raise SystemExit(2)


DEFAULT_LENGTH_TOL_M = 1e-7
DEFAULT_RATIO_TOL = 1e-5
DEFAULT_MPU_TOL = 1e-12


@dataclass(frozen=True)
class PartExpectation:
    prim_ref: str
    spans_m: tuple[float, float, float]


@dataclass(frozen=True)
class CenterExpectation:
    prim_ref: str
    center_m: tuple[float, float, float]


@dataclass(frozen=True)
class RatioExpectation:
    numerator_ref: str
    denominator_ref: str
    ratio: float


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_part_expectation(raw: str) -> PartExpectation:
    if "=" not in raw:
        raise ValueError(f"Expected PRIM=WIDTH or PRIM=DX,DY,DZ, got {raw!r}")
    prim_ref, spec = raw.split("=", 1)
    prim_ref = prim_ref.strip()
    parts = [p.strip() for p in spec.split(",")]
    if not prim_ref:
        raise ValueError(f"Empty prim reference in {raw!r}")
    if len(parts) == 1:
        val = float(parts[0])
        spans = (val, val, val)
    elif len(parts) == 3:
        spans = (float(parts[0]), float(parts[1]), float(parts[2]))
    else:
        raise ValueError(f"Expected 1 or 3 numeric values in {raw!r}")
    if not all(math.isfinite(v) and v >= 0.0 for v in spans):
        raise ValueError(f"Expected non-negative finite spans in {raw!r}")
    return PartExpectation(prim_ref=prim_ref, spans_m=spans)


def parse_center_expectation(raw: str) -> CenterExpectation:
    if "=" not in raw:
        raise ValueError(f"Expected PRIM=X,Y,Z, got {raw!r}")
    prim_ref, spec = raw.split("=", 1)
    prim_ref = prim_ref.strip()
    parts = [p.strip() for p in spec.split(",")]
    if not prim_ref or len(parts) != 3:
        raise ValueError(f"Expected PRIM=X,Y,Z, got {raw!r}")
    vals = tuple(float(p) for p in parts)
    if not all(math.isfinite(v) for v in vals):
        raise ValueError(f"Expected finite centre coordinates in {raw!r}")
    return CenterExpectation(prim_ref=prim_ref, center_m=vals)  # type: ignore[arg-type]


def parse_ratio_expectation(raw: str) -> RatioExpectation:
    if "=" not in raw or "/" not in raw.split("=", 1)[0]:
        raise ValueError(f"Expected NUM/DEN=VALUE, got {raw!r}")
    pair, val_str = raw.split("=", 1)
    num_ref, den_ref = pair.split("/", 1)
    num_ref, den_ref = num_ref.strip(), den_ref.strip()
    ratio = float(val_str.strip())
    if not num_ref or not den_ref or not math.isfinite(ratio) or ratio <= 0.0:
        raise ValueError(f"Invalid ratio expectation {raw!r}")
    return RatioExpectation(numerator_ref=num_ref, denominator_ref=den_ref, ratio=ratio)


def resolve_prim(stage: Usd.Stage, prim_ref: str) -> Usd.Prim:
    if prim_ref.startswith("/"):
        return stage.GetPrimAtPath(prim_ref)
    default_prim = stage.GetDefaultPrim()
    if default_prim and default_prim.IsValid():
        candidate = stage.GetPrimAtPath(default_prim.GetPath().AppendChild(prim_ref))
        if candidate and candidate.IsValid():
            return candidate
    return stage.GetPrimAtPath(f"/{prim_ref}")


def _finite_vec3(vec: Any) -> tuple[float, float, float]:
    out = (float(vec[0]), float(vec[1]), float(vec[2]))
    if not all(math.isfinite(c) for c in out):
        raise ValueError(f"Non-finite coordinate encountered: {out}")
    return out


def _aabb_from_points(points: list[tuple[float, float, float]]) -> tuple[list[float], list[float]]:
    wmin = [min(p[axis] for p in points) for axis in range(3)]
    wmax = [max(p[axis] for p in points) for axis in range(3)]
    return wmin, wmax


def _extent_world_aabb_diagnostic(
    mesh: UsdGeom.Mesh,
    local_to_world: Gf.Matrix4d,
    meters_per_unit: float,
    time_code: Usd.TimeCode,
) -> tuple[list[float], list[float]] | None:
    ext = mesh.GetExtentAttr().Get(time_code)
    if ext is None or len(ext) != 2:
        return None
    lo = _finite_vec3(ext[0])
    hi = _finite_vec3(ext[1])
    corners = [
        local_to_world.Transform(Gf.Vec3d(x, y, z))
        for x in (lo[0], hi[0])
        for y in (lo[1], hi[1])
        for z in (lo[2], hi[2])
    ]
    pts_m = [
        (float(c[0]) * meters_per_unit, float(c[1]) * meters_per_unit, float(c[2]) * meters_per_unit)
        for c in corners
    ]
    return _aabb_from_points(pts_m)


def measure_prim_from_vertices(
    stage: Usd.Stage,
    prim: Usd.Prim,
    meters_per_unit: float,
    time_code: Usd.TimeCode,
    xform_cache: UsdGeom.XformCache,
    bbox_cache_diag: UsdGeom.BBoxCache,
) -> dict[str, Any]:
    """Derive world AABB solely from mesh vertices and local-to-world transforms."""
    meshes = [p for p in Usd.PrimRange(prim) if p.IsActive() and p.IsA(UsdGeom.Mesh)]
    if not meshes:
        raise ValueError(f"No active UsdGeom.Mesh prim found under {prim.GetPath()}")

    all_world_pts_m: list[tuple[float, float, float]] = []
    ref_world_pts_m: list[tuple[float, float, float]] = []
    extent_corners_m: list[tuple[float, float, float]] = []
    has_all_extents = True
    total_vertices = 0
    total_faces = 0
    total_triangles = 0
    unreferenced_vertex_count = 0
    all_triangular = True
    signed_volume_m3 = 0.0
    mesh_paths: list[str] = []

    for mesh_prim in meshes:
        mesh_paths.append(str(mesh_prim.GetPath()))
        mesh = UsdGeom.Mesh(mesh_prim)
        points_attr = mesh.GetPointsAttr().Get(time_code)
        if points_attr is None or len(points_attr) == 0:
            raise ValueError(f"Mesh {mesh_prim.GetPath()} has no points")

        face_counts = mesh.GetFaceVertexCountsAttr().Get(time_code)
        face_indices = mesh.GetFaceVertexIndicesAttr().Get(time_code)
        if face_counts is None or face_indices is None or len(face_counts) == 0:
            raise ValueError(f"Mesh {mesh_prim.GetPath()} is missing face topology")
        if any(int(c) < 3 for c in face_counts):
            raise ValueError(f"Mesh {mesh_prim.GetPath()} has a face with fewer than 3 vertices")
        expected_indices = sum(int(c) for c in face_counts)
        if len(face_indices) != expected_indices:
            raise ValueError(
                f"Mesh {mesh_prim.GetPath()} faceVertexIndices length {len(face_indices)} != {expected_indices}"
            )
        n_pts = len(points_attr)
        used_indices: set[int] = set()
        for raw_idx in face_indices:
            idx = int(raw_idx)
            if idx < 0 or idx >= n_pts:
                raise ValueError(
                    f"Mesh {mesh_prim.GetPath()} faceVertexIndices entry {idx} out of range [0, {n_pts})"
                )
            used_indices.add(idx)

        local_to_world = xform_cache.GetLocalToWorldTransform(mesh_prim)
        mesh_world_pts_m: list[tuple[float, float, float]] = []
        for raw_pt in points_attr:
            x, y, z = _finite_vec3(raw_pt)
            transformed = local_to_world.Transform(Gf.Vec3d(x, y, z))
            mesh_world_pts_m.append(
                (
                    float(transformed[0]) * meters_per_unit,
                    float(transformed[1]) * meters_per_unit,
                    float(transformed[2]) * meters_per_unit,
                )
            )

        all_world_pts_m.extend(mesh_world_pts_m)
        ref_world_pts_m.extend(mesh_world_pts_m[i] for i in sorted(used_indices))
        unreferenced_vertex_count += n_pts - len(used_indices)
        total_vertices += n_pts
        total_faces += len(face_counts)
        total_triangles += sum(int(c) - 2 for c in face_counts)

        if all(int(c) == 3 for c in face_counts):
            for t in range(0, len(face_indices), 3):
                a = Gf.Vec3d(*mesh_world_pts_m[int(face_indices[t])])
                b = Gf.Vec3d(*mesh_world_pts_m[int(face_indices[t + 1])])
                c = Gf.Vec3d(*mesh_world_pts_m[int(face_indices[t + 2])])
                signed_volume_m3 += Gf.Dot(a, Gf.Cross(b, c)) / 6.0
        else:
            all_triangular = False

        ext_aabb = _extent_world_aabb_diagnostic(mesh, local_to_world, meters_per_unit, time_code)
        if ext_aabb is None:
            has_all_extents = False
        else:
            lo, hi = ext_aabb
            extent_corners_m.extend(
                [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            )

    # Use face-referenced vertices for authoritative world bounds so orphan
    # points cannot silently distort the part width.
    wmin, wmax = _aabb_from_points(ref_world_pts_m)
    all_min, all_max = _aabb_from_points(all_world_pts_m)
    spans = [wmax[i] - wmin[i] for i in range(3)]
    all_spans = [all_max[i] - all_min[i] for i in range(3)]
    center = [(wmin[i] + wmax[i]) / 2.0 for i in range(3)]

    extent_diag_spans: list[float] | None = None
    extent_max_diff: float | None = None
    if has_all_extents and extent_corners_m:
        emin, emax = _aabb_from_points(extent_corners_m)
        extent_diag_spans = [emax[i] - emin[i] for i in range(3)]
        extent_max_diff = max(
            abs(emin[i] - wmin[i]) for i in range(3)
        )
        extent_max_diff = max(
            extent_max_diff,
            max(abs(emax[i] - wmax[i]) for i in range(3)),
        )

    # Diagnostic only: OpenUSD BBoxCache prefers authored `extent` when present.
    bbox_range = bbox_cache_diag.ComputeWorldBound(prim).ComputeAlignedRange()
    bbox_lo, bbox_hi = bbox_range.GetMin(), bbox_range.GetMax()
    bbox_diag_spans = [(float(bbox_hi[i]) - float(bbox_lo[i])) * meters_per_unit for i in range(3)]

    return {
        "prim_path": str(prim.GetPath()),
        "mesh_paths": mesh_paths,
        "measurement_method": "UsdGeom.Mesh.points transformed by UsdGeom.XformCache.GetLocalToWorldTransform * metersPerUnit (extent ignored)",
        "vertex_count": total_vertices,
        "unreferenced_vertex_count": unreferenced_vertex_count,
        "face_count": total_faces,
        "triangle_count": total_triangles,
        "world_min_m": wmin,
        "world_max_m": wmax,
        "world_spans_m": spans,
        "world_spans_all_points_m": all_spans,
        "width_x_m": spans[0],
        "world_center_m": center,
        "signed_volume_m3": signed_volume_m3 if all_triangular else None,
        "diagnostic_authored_extent_spans_m": extent_diag_spans,
        "diagnostic_extent_vs_vertices_max_diff_m": extent_max_diff,
        "diagnostic_extent_matches_vertices": (
            extent_max_diff <= DEFAULT_LENGTH_TOL_M if extent_max_diff is not None else None
        ),
        "diagnostic_bbox_cache_spans_m": bbox_diag_spans,
    }


def _record_check(
    checks: list[dict[str, Any]],
    name: str,
    expected: Any,
    measured: Any,
    unit: str,
    passed: bool,
    tolerance: float | None = None,
    abs_error: float | None = None,
) -> None:
    entry: dict[str, Any] = {
        "name": name,
        "expected": expected,
        "measured": measured,
        "unit": unit,
        "status": "PASS" if passed else "FAIL",
    }
    if tolerance is not None:
        entry["tolerance"] = tolerance
    if abs_error is not None:
        entry["abs_error"] = abs_error
    checks.append(entry)


def inspect_stage(
    usda_path: Path,
    expectations: list[PartExpectation],
    center_expectations: list[CenterExpectation] | None = None,
    ratio_expectations: list[RatioExpectation] | None = None,
    expected_meters_per_unit: float | None = None,
    length_tol_m: float = DEFAULT_LENGTH_TOL_M,
    ratio_tol: float = DEFAULT_RATIO_TOL,
    check_extent_metadata: bool = False,
) -> dict[str, Any]:
    center_expectations = center_expectations or []
    ratio_expectations = ratio_expectations or []
    checks: list[dict[str, Any]] = []
    parts: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    if not usda_path.is_file():
        return {
            "ok": False,
            "status": "FAIL",
            "input_path": str(usda_path),
            "openusd_version": list(Usd.GetVersion()),
            "error": f"Input file does not exist: {usda_path}",
            "checks": [],
            "parts": {},
        }

    file_sha256 = sha256_file(usda_path)
    stage = Usd.Stage.Open(str(usda_path))
    if not stage:
        return {
            "ok": False,
            "status": "FAIL",
            "input_path": str(usda_path),
            "sha256": file_sha256,
            "openusd_version": list(Usd.GetVersion()),
            "error": f"OpenUSD could not open stage: {usda_path}",
            "checks": [],
            "parts": {},
        }

    has_authored_mpu = bool(stage.HasAuthoredMetadata("metersPerUnit"))
    meters_per_unit = float(UsdGeom.GetStageMetersPerUnit(stage))
    mpu_valid = has_authored_mpu and math.isfinite(meters_per_unit) and meters_per_unit > 0.0
    _record_check(
        checks,
        "stage.has_authored_metersPerUnit",
        True,
        has_authored_mpu,
        "bool",
        has_authored_mpu,
    )
    _record_check(
        checks,
        "stage.metersPerUnit_positive_finite",
        "> 0 and finite",
        meters_per_unit,
        "m/unit",
        math.isfinite(meters_per_unit) and meters_per_unit > 0.0,
    )
    if expected_meters_per_unit is not None:
        err = abs(meters_per_unit - expected_meters_per_unit)
        _record_check(
            checks,
            "stage.metersPerUnit",
            expected_meters_per_unit,
            meters_per_unit,
            "m/unit",
            mpu_valid and err <= DEFAULT_MPU_TOL,
            tolerance=DEFAULT_MPU_TOL,
            abs_error=err,
        )

    default_prim = stage.GetDefaultPrim()
    up_axis = str(UsdGeom.GetStageUpAxis(stage))
    time_code = Usd.TimeCode.Default()
    xform_cache = UsdGeom.XformCache(time_code)
    bbox_cache_diag = UsdGeom.BBoxCache(time_code, [UsdGeom.Tokens.default_], useExtentsHint=True)

    # Measure every requested prim (or every child mesh/xform under defaultPrim if none specified).
    requested_refs: list[str] = []
    for exp in expectations:
        if exp.prim_ref not in requested_refs:
            requested_refs.append(exp.prim_ref)
    for cexp in center_expectations:
        if cexp.prim_ref not in requested_refs:
            requested_refs.append(cexp.prim_ref)
    for rexp in ratio_expectations:
        for ref in (rexp.numerator_ref, rexp.denominator_ref):
            if ref not in requested_refs:
                requested_refs.append(ref)

    if not requested_refs:
        if default_prim and default_prim.IsValid():
            requested_refs = [str(child.GetPath()) for child in default_prim.GetChildren()]
        else:
            requested_refs = [str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]

    if mpu_valid:
        mpu_for_measure = meters_per_unit
    else:
        # Still measure using OpenUSD's effective value so error reports show the
        # resulting corrupted physical width alongside the missing-metadata check.
        mpu_for_measure = meters_per_unit if (math.isfinite(meters_per_unit) and meters_per_unit > 0.0) else 1.0

    for ref in requested_refs:
        prim = resolve_prim(stage, ref)
        if not prim or not prim.IsValid():
            errors.append(f"Missing prim: {ref}")
            _record_check(checks, f"{ref}.exists", True, False, "bool", False)
            continue
        try:
            measurement = measure_prim_from_vertices(
                stage, prim, mpu_for_measure, time_code, xform_cache, bbox_cache_diag
            )
            parts[ref] = measurement
            if check_extent_metadata and measurement["diagnostic_extent_vs_vertices_max_diff_m"] is not None:
                diff = measurement["diagnostic_extent_vs_vertices_max_diff_m"]
                _record_check(
                    checks,
                    f"{ref}.extent_matches_vertices",
                    0.0,
                    diff,
                    "m",
                    diff <= length_tol_m,
                    tolerance=length_tol_m,
                    abs_error=diff,
                )
        except Exception as exc:
            errors.append(f"Failed measuring {ref}: {exc}")
            _record_check(checks, f"{ref}.measurable", True, str(exc), "status", False)

    axis_names = ("x", "y", "z")
    for exp in expectations:
        m = parts.get(exp.prim_ref)
        if m is None:
            continue
        for axis in range(3):
            measured = m["world_spans_m"][axis]
            target = exp.spans_m[axis]
            err = abs(measured - target)
            _record_check(
                checks,
                f"{exp.prim_ref}.world_span_{axis_names[axis]}",
                target,
                measured,
                "m",
                err <= length_tol_m,
                tolerance=length_tol_m,
                abs_error=err,
            )

    for cexp in center_expectations:
        m = parts.get(cexp.prim_ref)
        if m is None:
            continue
        for axis in range(3):
            measured = m["world_center_m"][axis]
            target = cexp.center_m[axis]
            err = abs(measured - target)
            _record_check(
                checks,
                f"{cexp.prim_ref}.world_center_{axis_names[axis]}",
                target,
                measured,
                "m",
                err <= length_tol_m,
                tolerance=length_tol_m,
                abs_error=err,
            )

    for rexp in ratio_expectations:
        num = parts.get(rexp.numerator_ref)
        den = parts.get(rexp.denominator_ref)
        if num is None or den is None:
            continue
        den_w = den["width_x_m"]
        if den_w <= 0.0:
            _record_check(
                checks,
                f"ratio.{rexp.numerator_ref}/{rexp.denominator_ref}",
                rexp.ratio,
                "undefined (denominator <= 0)",
                "ratio",
                False,
                tolerance=ratio_tol,
            )
            continue
        measured_ratio = num["width_x_m"] / den_w
        err = abs(measured_ratio - rexp.ratio)
        _record_check(
            checks,
            f"ratio.{rexp.numerator_ref}/{rexp.denominator_ref}",
            rexp.ratio,
            measured_ratio,
            "ratio",
            err <= ratio_tol,
            tolerance=ratio_tol,
            abs_error=err,
        )

    ok = not errors and all(c["status"] == "PASS" for c in checks)
    return {
        "ok": ok,
        "status": "PASS" if ok else "FAIL",
        "input_path": str(usda_path),
        "sha256": file_sha256,
        "openusd_version": list(Usd.GetVersion()),
        "default_prim": str(default_prim.GetPath()) if (default_prim and default_prim.IsValid()) else None,
        "up_axis": up_axis,
        "has_authored_meters_per_unit": has_authored_mpu,
        "meters_per_unit": meters_per_unit,
        "length_tolerance_m": length_tol_m,
        "ratio_tolerance": ratio_tol,
        "errors": errors,
        "parts": parts,
        "checks": checks,
    }


def write_stage_variant(
    src_path: Path,
    dst_path: Path,
    target_meters_per_unit: float | None,
    scale_geometry: bool = False,
    extent_scale_only: float = 1.0,
) -> dict[str, Any]:
    """Create a temporary USDA variant using OpenUSD APIs without touching src."""
    src_stage = Usd.Stage.Open(str(src_path))
    if not src_stage:
        raise ValueError(f"OpenUSD cannot open source stage: {src_path}")
    old_mpu = float(UsdGeom.GetStageMetersPerUnit(src_stage))
    if not src_stage.Export(str(dst_path)):
        raise RuntimeError(f"Failed to export copy of {src_path} to {dst_path}")

    dst_stage = Usd.Stage.Open(str(dst_path))
    if not dst_stage:
        raise RuntimeError(f"OpenUSD cannot reopen temporary stage: {dst_path}")

    geom_scale = 1.0
    if scale_geometry:
        if target_meters_per_unit is None or target_meters_per_unit <= 0.0:
            raise ValueError("scale_geometry=True requires positive target_meters_per_unit")
        geom_scale = old_mpu / target_meters_per_unit

    for prim in dst_stage.Traverse():
        if prim.IsA(UsdGeom.Xformable) and geom_scale != 1.0:
            xformable = UsdGeom.Xformable(prim)
            for op in xformable.GetOrderedXformOps():
                op_type = op.GetOpType()
                if op_type == UsdGeom.XformOp.TypeTranslate:
                    val = op.Get()
                    if isinstance(val, Gf.Vec3f):
                        op.Set(Gf.Vec3f(val[0] * geom_scale, val[1] * geom_scale, val[2] * geom_scale))
                    elif isinstance(val, Gf.Vec3d):
                        op.Set(Gf.Vec3d(val[0] * geom_scale, val[1] * geom_scale, val[2] * geom_scale))
                    else:
                        raise TypeError(f"Unsupported translate value type on {prim.GetPath()}: {type(val)}")
                elif op_type in (
                    UsdGeom.XformOp.TypeRotateX,
                    UsdGeom.XformOp.TypeRotateY,
                    UsdGeom.XformOp.TypeRotateZ,
                    UsdGeom.XformOp.TypeRotateXYZ,
                    UsdGeom.XformOp.TypeScale,
                ):
                    continue
                else:
                    raise ValueError(f"Unsupported xformOp {op.GetOpName()} on {prim.GetPath()}")

        if prim.IsA(UsdGeom.Mesh):
            mesh = UsdGeom.Mesh(prim)
            if geom_scale != 1.0:
                pts = mesh.GetPointsAttr().Get()
                if pts is not None:
                    mesh.GetPointsAttr().Set(
                        Vt.Vec3fArray(
                            [Gf.Vec3f(float(p[0]) * geom_scale, float(p[1]) * geom_scale, float(p[2]) * geom_scale) for p in pts]
                        )
                    )
            ext_factor = geom_scale * extent_scale_only
            if ext_factor != 1.0:
                ext = mesh.GetExtentAttr().Get()
                if ext is not None:
                    mesh.GetExtentAttr().Set(
                        Vt.Vec3fArray(
                            [Gf.Vec3f(float(e[0]) * ext_factor, float(e[1]) * ext_factor, float(e[2]) * ext_factor) for e in ext]
                        )
                    )

    if target_meters_per_unit is None:
        dst_stage.ClearMetadata("metersPerUnit")
    else:
        UsdGeom.SetStageMetersPerUnit(dst_stage, target_meters_per_unit)

    dst_stage.GetRootLayer().Save()
    return {
        "source_path": str(src_path),
        "variant_path": str(dst_path),
        "variant_sha256": sha256_file(dst_path),
        "old_meters_per_unit": old_mpu,
        "target_meters_per_unit": target_meters_per_unit,
        "geometry_scale_factor": geom_scale,
        "extent_scale_only_factor": extent_scale_only,
    }


def run_suite(
    scene_usda: Path,
    square_control: Path | None,
    length_tol_m: float,
    ratio_tol: float,
    fixtures_dir: Path | None,
) -> dict[str, Any]:
    scene_sha_before = sha256_file(scene_usda)
    square_sha_before = sha256_file(square_control) if square_control is not None else None

    scene_expects = [
        PartExpectation("Box_1", (0.100, 0.100, 0.100)),
        PartExpectation("Cube_10x10", (0.010, 0.010, 0.010)),
    ]
    scene_centers = [
        CenterExpectation("Box_1", (0.442, 0.0, -0.442)),
        CenterExpectation("Cube_10x10", (-0.442, 0.005, 0.442)),
    ]
    scene_ratios = [RatioExpectation("Box_1", "Cube_10x10", 10.0)]
    square_expects = [PartExpectation("Square_100mm", (0.100, 0.100, 0.000))]

    cases: list[dict[str, Any]] = []

    def add_case(name: str, expected_ok: bool, result: dict[str, Any], variant: dict[str, Any] | None = None, description: str = "") -> None:
        cases.append(
            {
                "case": name,
                "description": description,
                "expected_status": "PASS" if expected_ok else "FAIL",
                "actual_status": result["status"],
                "exit_code": 0 if result["ok"] else 1,
                "behaved_as_expected": result["ok"] == expected_ok,
                "variant": variant,
                "result": result,
            }
        )

    temp_ctx = tempfile.TemporaryDirectory(prefix="szm_1008_") if fixtures_dir is None else None
    try:
        work_dir = fixtures_dir if fixtures_dir is not None else Path(temp_ctx.name)  # type: ignore[union-attr]
        work_dir.mkdir(parents=True, exist_ok=True)

        # 1. Original assignment-007 scene.usda (m stage, metersPerUnit = 1)
        res_m = inspect_stage(
            scene_usda,
            scene_expects,
            center_expectations=scene_centers,
            ratio_expectations=scene_ratios,
            expected_meters_per_unit=1.0,
            length_tol_m=length_tol_m,
            ratio_tol=ratio_tol,
        )
        add_case(
            "scene_stage_m",
            True,
            res_m,
            description="Original artifacts/assignment-007/scene.usda with metersPerUnit=1 (m stage).",
        )

        # 2. Equivalent mm stage (metersPerUnit = 0.001, coordinates x1000)
        mm_scene_path = work_dir / "scene_stage_mm.usda"
        mm_variant = write_stage_variant(scene_usda, mm_scene_path, 0.001, scale_geometry=True)
        res_mm = inspect_stage(
            mm_scene_path,
            scene_expects,
            center_expectations=scene_centers,
            ratio_expectations=scene_ratios,
            expected_meters_per_unit=0.001,
            length_tol_m=length_tol_m,
            ratio_tol=ratio_tol,
        )
        add_case(
            "scene_stage_mm",
            True,
            res_mm,
            variant=mm_variant,
            description="Rescaled equivalent of scene.usda with metersPerUnit=0.001 (mm stage, coords x1000).",
        )

        # 3. Spoofed extent metadata control (extent x1000, vertices untouched)
        spoofed_extent_path = work_dir / "scene_spoofed_extent.usda"
        spoof_variant = write_stage_variant(
            scene_usda, spoofed_extent_path, 1.0, scale_geometry=False, extent_scale_only=1000.0
        )
        res_spoof = inspect_stage(
            spoofed_extent_path,
            scene_expects,
            center_expectations=scene_centers,
            ratio_expectations=scene_ratios,
            expected_meters_per_unit=1.0,
            length_tol_m=length_tol_m,
            ratio_tol=ratio_tol,
        )
        add_case(
            "scene_spoofed_extent_ignored",
            True,
            res_spoof,
            variant=spoof_variant,
            description="Authored extent metadata inflated 1000x while mesh points remain untouched; vertex-derived widths still pass.",
        )

        # 4. Metre-label corruption on mm-scaled scene (metersPerUnit: 0.001 -> 1, geometry left in mm)
        corrupt_mm_to_m_path = work_dir / "scene_mm_relabelled_m.usda"
        corrupt_mm_variant = write_stage_variant(mm_scene_path, corrupt_mm_to_m_path, 1.0, scale_geometry=False)
        res_corrupt_mm_to_m = inspect_stage(
            corrupt_mm_to_m_path,
            scene_expects,
            center_expectations=scene_centers,
            ratio_expectations=scene_ratios,
            expected_meters_per_unit=None,  # Physical widths alone must reject this.
            length_tol_m=length_tol_m,
            ratio_tol=ratio_tol,
        )
        add_case(
            "corruption_mm_coords_relabelled_m",
            False,
            res_corrupt_mm_to_m,
            variant=corrupt_mm_variant,
            description="Metre-label corruption (F02): mm coordinates with metersPerUnit relabelled 0.001 -> 1 (measures 100 m and 10 m).",
        )

        # 5. Inverse unit-label corruption on original scene.usda (metersPerUnit: 1 -> 0.001)
        corrupt_m_to_mm_path = work_dir / "scene_m_relabelled_mm.usda"
        corrupt_m_variant = write_stage_variant(scene_usda, corrupt_m_to_mm_path, 0.001, scale_geometry=False)
        res_corrupt_m_to_mm = inspect_stage(
            corrupt_m_to_mm_path,
            scene_expects,
            center_expectations=scene_centers,
            ratio_expectations=scene_ratios,
            expected_meters_per_unit=None,
            length_tol_m=length_tol_m,
            ratio_tol=ratio_tol,
        )
        add_case(
            "corruption_m_coords_relabelled_mm",
            False,
            res_corrupt_m_to_mm,
            variant=corrupt_m_variant,
            description="Inverse unit-label corruption: metre coordinates with metersPerUnit relabelled 1 -> 0.001 (measures 0.0001 m and 0.00001 m).",
        )

        # 6. Missing/unauthored metersPerUnit metadata (OpenUSD silently defaults to 0.01)
        missing_mpu_path = work_dir / "scene_missing_metersPerUnit.usda"
        missing_mpu_variant = write_stage_variant(scene_usda, missing_mpu_path, None, scale_geometry=False)
        res_missing_mpu = inspect_stage(
            missing_mpu_path,
            scene_expects,
            center_expectations=scene_centers,
            ratio_expectations=scene_ratios,
            expected_meters_per_unit=None,
            length_tol_m=length_tol_m,
            ratio_tol=ratio_tol,
        )
        add_case(
            "corruption_missing_metersPerUnit",
            False,
            res_missing_mpu,
            variant=missing_mpu_variant,
            description="Unauthored metersPerUnit metadata removed (OpenUSD defaults to 0.01 m/unit).",
        )

        if square_control is not None:
            # 7. Accepted metrology mm-stage fixture control (square_100mm.usda)
            res_sq = inspect_stage(
                square_control,
                square_expects,
                expected_meters_per_unit=0.001,
                length_tol_m=length_tol_m,
                ratio_tol=ratio_tol,
            )
            add_case(
                "control_square_100mm_stage_mm",
                True,
                res_sq,
                description="PR #48 passing control tests/fixtures/metrology/square_100mm.usda (metersPerUnit=0.001).",
            )

            # 8. Metre-label corruption on square_100mm.usda (metersPerUnit: 0.001 -> 1)
            corrupt_sq_path = work_dir / "square_100mm_relabelled_m.usda"
            corrupt_sq_variant = write_stage_variant(square_control, corrupt_sq_path, 1.0, scale_geometry=False)
            res_corrupt_sq = inspect_stage(
                corrupt_sq_path,
                square_expects,
                expected_meters_per_unit=None,
                length_tol_m=length_tol_m,
                ratio_tol=ratio_tol,
            )
            add_case(
                "corruption_square_100mm_relabelled_m",
                False,
                res_corrupt_sq,
                variant=corrupt_sq_variant,
                description="Metre-label corruption on PR #48 square_100mm.usda (metersPerUnit 0.001 -> 1; measures 100 m).",
            )

        # Verify source files were never mutated.
        scene_sha_after = sha256_file(scene_usda)
        square_sha_after = sha256_file(square_control) if square_control is not None else None
        inputs_unchanged = (scene_sha_before == scene_sha_after) and (square_sha_before == square_sha_after)

        all_expected = inputs_unchanged and all(c["behaved_as_expected"] for c in cases)
        # Also confirm the spoofed-extent control truly proved BBoxCache would have been fooled.
        spoof_box = res_spoof["parts"].get("Box_1", {})
        bbox_fooled_check = (
            spoof_box.get("diagnostic_bbox_cache_spans_m", [0])[0] > 99.0
            and abs(spoof_box.get("width_x_m", 0) - 0.1) <= length_tol_m
        )
        return {
            "ok": all_expected,
            "status": "PASS" if all_expected else "FAIL",
            "mode": "suite",
            "openusd_version": list(Usd.GetVersion()),
            "inputs": {
                "scene_usda": str(scene_usda),
                "scene_usda_sha256_before": scene_sha_before,
                "scene_usda_sha256_after": scene_sha_after,
                "square_control": str(square_control) if square_control is not None else None,
                "square_control_sha256_before": square_sha_before,
                "square_control_sha256_after": square_sha_after,
                "inputs_unchanged": inputs_unchanged,
            },
            "spoofed_extent_bbox_cache_diverged_as_expected": bbox_fooled_check,
            "summary": {
                "total_cases": len(cases),
                "behaved_as_expected": sum(1 for c in cases if c["behaved_as_expected"]),
                "expected_pass_passed": sum(
                    1 for c in cases if c["expected_status"] == "PASS" and c["actual_status"] == "PASS"
                ),
                "expected_fail_failed": sum(
                    1 for c in cases if c["expected_status"] == "FAIL" and c["actual_status"] == "FAIL"
                ),
            },
            "cases": cases,
        }
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--usda", type=Path, help="Single USDA file to inspect")
    parser.add_argument(
        "--expect",
        action="append",
        default=[],
        metavar="PRIM=WIDTH_OR_DX,DY,DZ",
        help="Expected world span(s) in metres (repeatable)",
    )
    parser.add_argument(
        "--expect-center",
        action="append",
        default=[],
        metavar="PRIM=X,Y,Z",
        help="Expected world centre in metres (repeatable)",
    )
    parser.add_argument(
        "--expect-ratio",
        action="append",
        default=[],
        metavar="NUM/DEN=RATIO",
        help="Expected world X-width ratio (repeatable)",
    )
    parser.add_argument(
        "--expect-stage-units",
        choices=("m", "mm"),
        help="Require stage metersPerUnit to match 'm' (1.0) or 'mm' (0.001)",
    )
    parser.add_argument(
        "--check-extent",
        action="store_true",
        help="Also fail if diagnostic authored extent disagrees with vertex-derived bounds",
    )
    parser.add_argument("--tol", type=float, default=DEFAULT_LENGTH_TOL_M, help="Length tolerance in metres")
    parser.add_argument("--ratio-tol", type=float, default=DEFAULT_RATIO_TOL, help="Width-ratio tolerance")
    parser.add_argument("--suite", action="store_true", help="Run the full 1.008 positive and negative matrix")
    parser.add_argument("--scene-usda", type=Path, help="Path to artifacts/assignment-007/scene.usda (for --suite)")
    parser.add_argument("--square-control", type=Path, help="Optional path to square_100mm.usda (for --suite)")
    parser.add_argument("--write-fixtures-dir", type=Path, help="Optional temp directory to retain generated suite variants")
    parser.add_argument("--json", type=Path, help="Optional output file path for JSON report")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.suite:
        if args.scene_usda is None:
            parser.error("--suite requires --scene-usda")
        payload = run_suite(
            scene_usda=args.scene_usda,
            square_control=args.square_control,
            length_tol_m=args.tol,
            ratio_tol=args.ratio_tol,
            fixtures_dir=args.write_fixtures_dir,
        )
    else:
        if args.usda is None:
            parser.error("Specify --usda <file> or --suite --scene-usda <file>")
        expected_mpu = {"m": 1.0, "mm": 0.001}[args.expect_stage_units] if args.expect_stage_units else None
        payload = inspect_stage(
            usda_path=args.usda,
            expectations=[parse_part_expectation(x) for x in args.expect],
            center_expectations=[parse_center_expectation(x) for x in args.expect_center],
            ratio_expectations=[parse_ratio_expectation(x) for x in args.expect_ratio],
            expected_meters_per_unit=expected_mpu,
            length_tol_m=args.tol,
            ratio_tol=args.ratio_tol,
            check_extent_metadata=args.check_extent,
        )

    text = json.dumps(payload, indent=2, allow_nan=False) + "\n"
    sys.stdout.write(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding="utf-8")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
