"""Independent OpenUSD replay for assignment 11.015 (report-only evidence).

This script is NOT product code. It reads the owned stages with the raw
``pxr`` API (stage metadata, prim traversal, ``BBoxCache.ComputeWorldBound``)
and compares the resulting Forge-frame world bounds, converted with the
stage-authored ``metresPerUnit``, against:

1. the other stage's bounds (1 m/unit Y-up vs 0.01 m/unit Z-up, same 100 mm box),
2. the analytic oracle ``tests/fixtures/usd_scene/provider_result.json``
   (authored independently of any reader), and
3. the product adapter ``ai_service.assets.usd_scene.import_usd_scene``.

A deliberately failing control (comparing raw stage units without the
metresPerUnit conversion) and the missing-scale negative control are included
so the tolerance check is proven able to fail / reject.

Run from the repository root with a Python that has ``usd-core`` installed:

    python3 -B docs/reports/11.015/replay_usd.py

Writes ``docs/reports/11.015/reader_output.json`` and prints a summary.
Exit code is non-zero if any required comparison exceeds 0.01 mm (1e-5 m)
or the missing-scale stage is not rejected by the product adapter.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
REPORT_DIR = Path(__file__).resolve().parent
STAGES_DIR = REPORT_DIR / "stages"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "usd_scene"
TOLERANCE_M = 1e-5  # 0.01 mm

STAGE_Y_UP = "engineering_scale_y_up.usda"
STAGE_Z_UP = "engineering_scale_z_up_cm.usda"
STAGE_NO_SCALE = "missing_scale.usda"
GEOMETRY = ("/World/Assembly/Occurrence/Visible", "/World/Assembly/Occurrence/Collider")


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def max_abs_diff(a, b) -> float:
    return max(abs(float(x) - float(y)) for x, y in zip(a, b))


def flatten_bounds(bounds: dict) -> list:
    return list(bounds["min_m"]) + list(bounds["max_m"])


def main() -> int:
    sys.path.insert(0, str(REPO_ROOT))
    from pxr import Gf, Usd, UsdGeom

    failures: list[str] = []

    def check(label: str, diff_m: float) -> dict:
        ok = diff_m <= TOLERANCE_M
        if not ok:
            failures.append(f"{label}: max diff {diff_m} m exceeds {TOLERANCE_M} m")
        return {"label": label, "max_abs_diff_m": diff_m, "max_abs_diff_mm": diff_m * 1000.0,
                "tolerance_m": TOLERANCE_M, "within_0.01mm": ok}

    # --- Stage identity: report copies must be byte-identical to owned fixtures.
    identity = {}
    for name in (STAGE_Y_UP, STAGE_Z_UP, STAGE_NO_SCALE):
        report_copy = STAGES_DIR / name
        fixture = FIXTURES / name
        identity[name] = {
            "report_sha256": sha256_of(report_copy),
            "fixture_sha256": sha256_of(fixture),
            "byte_identical_to_owned_fixture": report_copy.read_bytes() == fixture.read_bytes(),
        }
        if not identity[name]["byte_identical_to_owned_fixture"]:
            failures.append(f"{name}: report stage copy differs from owned fixture")

    # Forge frame is right-handed Z-up. A Y-up stage is mapped by +90 deg about X
    # (USD row-vector convention), then scaled by authored metresPerUnit.
    def forge_basis(up_axis: str):
        basis = Gf.Matrix4d(1)
        if up_axis == "Y":
            basis.SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 90.0))
        elif up_axis != "Z":
            raise ValueError(f"unsupported up axis {up_axis}")
        return basis

    def indep_read(stage_path: Path) -> dict:
        stage = Usd.Stage.Open(str(stage_path), load=Usd.Stage.LoadNone)
        assert stage is not None, f"stage failed to open: {stage_path}"
        mpu_authored = stage.HasAuthoredMetadata("metersPerUnit")
        mpu = float(UsdGeom.GetStageMetersPerUnit(stage))
        up = str(UsdGeom.GetStageUpAxis(stage))
        basis = forge_basis(up)
        cache = UsdGeom.BBoxCache(
            Usd.TimeCode.Default(), ["default", "render", "proxy", "guide"],
            useExtentsHint=True,
        )
        root = stage.GetDefaultPrim()
        # Occurrence hierarchy including instance proxies, plus prototype tree.
        occurrence_paths = [str(p.GetPath()) for p in Usd.PrimRange(root, Usd.TraverseInstanceProxies())]
        prototype_paths = [str(p.GetPath()) for p in Usd.PrimRange(stage.GetPrimAtPath("/Prototypes"))]
        prims = {str(p.GetPath()): p for p in Usd.PrimRange(root, Usd.TraverseInstanceProxies())}

        geometry = {}
        for geom_path in GEOMETRY:
            prim = prims.get(geom_path) or stage.GetPrimAtPath(geom_path)
            aligned = cache.ComputeWorldBound(prim).ComputeAlignedRange()
            corners_stage_units = [aligned.GetCorner(i) for i in range(8)]
            converted = []
            for corner in corners_stage_units:
                mapped = basis.Transform(corner)
                converted.append(tuple(float(mapped[i]) * mpu for i in range(3)))
            bounds_min = tuple(min(c[i] for c in converted) for i in range(3))
            bounds_max = tuple(max(c[i] for c in converted) for i in range(3))
            raw_min = tuple(min(float(c[i]) for c in corners_stage_units) for i in range(3))
            raw_max = tuple(max(float(c[i]) for c in corners_stage_units) for i in range(3))
            geometry[geom_path] = {
                "bounds_min_m": list(bounds_min),
                "bounds_max_m": list(bounds_max),
                "raw_stage_units_min": list(raw_min),
                "raw_stage_units_max": list(raw_max),
            }

        occ = prims["/World/Assembly/Occurrence"]
        local = UsdGeom.Xformable(occ).GetLocalTransformation()
        translation = local.ExtractTranslation()
        return {
            "stage_sha256": sha256_of(stage_path),
            "metersPerUnit_authored": mpu_authored,
            "metersPerUnit": mpu,
            "upAxis": up,
            "occurrence_hierarchy": occurrence_paths,
            "prototype_tree": prototype_paths,
            "occurrence_is_instance": bool(occ.IsInstance()),
            # pxr assigns generated /__Prototype_N names whose numbering varies
            # between processes; normalize it so this evidence file is stable.
            # The adapter resolves the authored identity (/Prototypes/Box).
            "occurrence_prototype_generated_normalized": re.sub(
                r"__Prototype_\d+", "__Prototype_N", str(occ.GetPrototype().GetPath())
            ),
            "occurrence_local_translation_stage_units": [float(translation[i]) for i in range(3)],
            "geometry": geometry,
        }

    y_up = indep_read(STAGES_DIR / STAGE_Y_UP)
    z_up = indep_read(STAGES_DIR / STAGE_Z_UP)

    comparisons = []
    for geom_path in GEOMETRY:
        a = flatten_bounds({"min_m": y_up["geometry"][geom_path]["bounds_min_m"],
                            "max_m": y_up["geometry"][geom_path]["bounds_max_m"]})
        b = flatten_bounds({"min_m": z_up["geometry"][geom_path]["bounds_min_m"],
                            "max_m": z_up["geometry"][geom_path]["bounds_max_m"]})
        kind = "visible" if geom_path.endswith("Visible") else "collider"
        comparisons.append(check(f"independent Y-up vs Z-up {kind} world bounds", max_abs_diff(a, b)))
        # Deliberately failing control: same comparison in RAW stage units (no mpu conversion).
        raw_a = list(y_up["geometry"][geom_path]["raw_stage_units_min"]) + list(y_up["geometry"][geom_path]["raw_stage_units_max"])
        raw_b = list(z_up["geometry"][geom_path]["raw_stage_units_min"]) + list(z_up["geometry"][geom_path]["raw_stage_units_max"])
        raw_diff = max_abs_diff(raw_a, raw_b)
        if raw_diff <= TOLERANCE_M:
            failures.append(f"control {geom_path}: raw-unit comparison unexpectedly passed")

    # Analytic oracle authored independently of any reader.
    oracle = json.loads((FIXTURES / "provider_result.json").read_text(encoding="utf-8"))
    oracle_bounds = {
        "/World/Assembly/Occurrence/Visible": (oracle["visible_bounds_min_m"], oracle["visible_bounds_max_m"]),
        "/World/Assembly/Occurrence/Collider": (oracle["collision_bounds_min_m"], oracle["collision_bounds_max_m"]),
    }
    for stage_label, stage_data in (("Y-up", y_up), ("Z-up", z_up)):
        for geom_path, (omin, omax) in oracle_bounds.items():
            got = list(stage_data["geometry"][geom_path]["bounds_min_m"]) + list(stage_data["geometry"][geom_path]["bounds_max_m"])
            want = list(omin) + list(omax)
            kind = "visible" if geom_path.endswith("Visible") else "collision"
            comparisons.append(check(f"independent {stage_label} vs analytic oracle {kind} bounds", max_abs_diff(got, want)))

    # Product adapter as a second reader; its bounds must agree with the independent reader.
    from ai_service.assets.usd_scene import import_usd_scene

    adapter = {}
    rights = {"view": "allowed", "collision": "allowed"}
    for name, indep in ((STAGE_Y_UP, y_up), (STAGE_Z_UP, z_up)):
        result = import_usd_scene(STAGES_DIR / name, package_id="box-100mm", rights=rights)
        occ = next(o for o in result.occurrences if o.path == "/World/Assembly/Occurrence")
        rec_vis = occ.visible_geometry[0] if occ.visible_geometry else None
        # Adapter stores per-geometry occurrences; collect them directly.
        vis_occ = next(o for o in result.occurrences if o.path.endswith("/Visible"))
        col_occ = next(o for o in result.occurrences if o.path.endswith("/Collider"))
        adapter[name] = {
            "status": result.status,
            "diagnostics": list(result.diagnostics),
            "source": result.source,
            "sha256": result.sha256,
            "occurrence_path": occ.path,
            "occurrence_parent": occ.parent,
            "prototype": occ.prototype,
            "prototype_chain": list(occ.prototype_chain),
            "translation_m": list(occ.translation_m),
            "rotation_xyzw": list(occ.rotation_xyzw),
            "bounds": {
                "/World/Assembly/Occurrence/Visible": {
                    "min_m": list(vis_occ.visible_geometry[0].bounds_min_m),
                    "max_m": list(vis_occ.visible_geometry[0].bounds_max_m),
                },
                "/World/Assembly/Occurrence/Collider": {
                    "min_m": list(col_occ.collision_geometry[0].bounds_min_m),
                    "max_m": list(col_occ.collision_geometry[0].bounds_max_m),
                },
            },
        }
        if result.status != "complete":
            failures.append(f"adapter {name}: status {result.status} != complete")
        for geom_path in GEOMETRY:
            got = flatten_bounds(adapter[name]["bounds"][geom_path])
            want = flatten_bounds({"min_m": indep["geometry"][geom_path]["bounds_min_m"],
                                   "max_m": indep["geometry"][geom_path]["bounds_max_m"]})
            kind = "visible" if geom_path.endswith("Visible") else "collider"
            comparisons.append(check(f"adapter vs independent {name} {kind} bounds", max_abs_diff(got, want)))

    # Negative control: missing scale declaration must be visible, never silently assumed.
    no_scale_stage = Usd.Stage.Open(str(STAGES_DIR / STAGE_NO_SCALE), load=Usd.Stage.LoadNone)
    fallback_mpu = float(UsdGeom.GetStageMetersPerUnit(no_scale_stage))
    adapter_no_scale = import_usd_scene(STAGES_DIR / STAGE_NO_SCALE, package_id="no-units", rights=rights)
    negative_control = {
        "stage": STAGE_NO_SCALE,
        "independent_reader": {
            "metersPerUnit_authored": no_scale_stage.HasAuthoredMetadata("metersPerUnit"),
            "usd_fallback_metersPerUnit": fallback_mpu,
            "note": "OpenUSD silently supplies 0.01 here; a reader assuming it would size the 100-unit cube as 1 m with no warning.",
        },
        "adapter": {
            "status": adapter_no_scale.status,
            "diagnostics": list(adapter_no_scale.diagnostics),
            "occurrences": len(adapter_no_scale.occurrences),
        },
        "rejected": adapter_no_scale.status == "review_required"
        and "missing_meters_per_unit_metadata" in adapter_no_scale.diagnostics
        and len(adapter_no_scale.occurrences) == 0,
    }
    if not negative_control["rejected"]:
        failures.append("missing-scale stage was not rejected as review_required by adapter")

    output = {
        "task": "11.015",
        "reader": "independent raw pxr script (this file) + product adapter import_usd_scene",
        "environment": {
            "python": sys.version.split()[0],
            "usd_core_version": importlib.metadata.version("usd-core"),
        },
        "tolerance_m": TOLERANCE_M,
        "stage_identity": identity,
        "independent_reader": {STAGE_Y_UP: y_up, STAGE_Z_UP: z_up},
        "adapter_reader": adapter,
        "comparisons": comparisons,
        "negative_control_missing_scale": negative_control,
        "verdict": "PASS" if not failures else "FAIL",
        "failures": failures,
    }
    out_path = REPORT_DIR / "reader_output.json"
    out_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")

    print(f"usd-core {output['environment']['usd_core_version']}  python {output['environment']['python']}")
    for c in comparisons:
        print(f"{'PASS' if c['within_0.01mm'] else 'FAIL'}  {c['label']}: max diff {c['max_abs_diff_mm']:.9f} mm")
    print(f"{'PASS' if negative_control['rejected'] else 'FAIL'}  missing-scale rejected: {negative_control['adapter']}")
    print(f"verdict: {output['verdict']}  -> {out_path}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
