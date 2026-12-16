#!/usr/bin/env python3
"""Independently inspect Assignment 003's mixed-unit USDA with OpenUSD.

The default prim names match the Chromium scenario in
desktop-ui/tests/e2e/cad-units-usd.spec.ts. The optional `usd-core` package is a
verification tool only; it is not a SZM Forge runtime dependency.

Run with OpenUSD Python bindings installed:
  .venv/bin/python scripts/verify_assignment_003_usd.py <path-to-exported-usda>
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from pxr import Usd, UsdGeom


def world_bounds(stage: Usd.Stage, prim_name: str) -> tuple[tuple[float, ...], tuple[float, ...]]:
    prim = stage.GetPrimAtPath(f"/Scene/{prim_name}")
    if not prim or not prim.IsValid():
        raise AssertionError(f"Missing USDA prim /Scene/{prim_name}")
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
    bounds = cache.ComputeWorldBound(prim).ComputeAlignedRange()
    lower, upper = bounds.GetMin(), bounds.GetMax()
    spans = tuple(float(upper[axis] - lower[axis]) for axis in range(3))
    center = tuple(float((upper[axis] + lower[axis]) / 2.0) for axis in range(3))
    return spans, center


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("usda", type=Path, help="Chromium-exported mixed-unit USDA file")
    parser.add_argument("--manual-prim", default="Box_1")
    parser.add_argument("--control-prim", default="Cube_10x10")
    parser.add_argument("--tolerance", type=float, default=1e-7)
    args = parser.parse_args()

    raw = args.usda.read_bytes()
    stage = Usd.Stage.Open(str(args.usda))
    if not stage:
        raise AssertionError(f"OpenUSD could not open {args.usda}")
    meters_per_unit = float(UsdGeom.GetStageMetersPerUnit(stage))
    assert abs(meters_per_unit - 1.0) <= args.tolerance, meters_per_unit

    manual_spans, manual_center = world_bounds(stage, args.manual_prim)
    control_spans, control_center = world_bounds(stage, args.control_prim)
    assert all(abs(span - 0.1) <= args.tolerance for span in manual_spans), manual_spans
    assert abs(manual_center[0] - 0.05) <= args.tolerance, manual_center
    assert all(abs(span - 0.01) <= args.tolerance for span in control_spans), control_spans

    print(
        json.dumps(
            {
                "openusd_version": Usd.GetVersion(),
                "usda_sha256": hashlib.sha256(raw).hexdigest(),
                "metersPerUnit": meters_per_unit,
                "manual_block": {"prim": args.manual_prim, "world_spans_m": manual_spans, "center_m": manual_center},
                "imported_10mm_control": {"prim": args.control_prim, "world_spans_m": control_spans, "center_m": control_center},
                "result": "PASS",
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
