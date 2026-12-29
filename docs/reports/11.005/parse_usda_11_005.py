#!/usr/bin/env python3
"""Independent USDA/project unit parser for 11.005 (stdlib only).

Parses the browser-downloaded USDA text and the saved project JSON without
importing any SZM Forge product code, converts every stage value to metres
(value * metersPerUnit), and checks:

  * stage metersPerUnit == 1 (metre stage)
  * manual Box_1: size 0.1 m per axis, translate x 0.05 m (the 50 mm move)
  * imported Cube_10x10: size 0.01 m per axis
  * USDA points bounds agree with the authored extent per prim
  * stored project values agree after applying each part's lengthUnit
    (manual part stored in mm, imported part stored in m)

Exit 0 iff every check passes; exit 1 otherwise (used for the deliberate
failing-control run against a mutated USDA copy).

Usage:
  python3 parse_usda_11_005.py USDA PROJECT_JSON [--product-sha SHA] [--out JSON]
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

TOL_M = 1e-6  # USDA numbers are written at 6 significant digits (fmt toPrecision(6))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prim_name(raw: str) -> str:
    """USD prim sanitisation, reimplemented independently for name matching."""
    name = re.sub(r"[^A-Za-z0-9_]", "_", raw).strip("_")
    if name and name[0].isdigit():
        name = "_" + name
    return name


def parse_usda(text: str):
    m = re.search(r"metersPerUnit\s*=\s*([0-9.eE+-]+)", text)
    meters_per_unit = float(m.group(1)) if m else None
    prims = {}
    # Split on Xform prim openings; the Scene prim has no translate/extent.
    blocks = re.split(r'def Xform "([^"]+)"', text)
    # blocks: [pre, name1, body1, name2, body2, ...]
    for i in range(1, len(blocks), 2):
        name, body = blocks[i], blocks[i + 1]
        if "xformOp:translate" not in body:
            continue
        tr = re.search(
            r"xformOp:translate\s*=\s*\(\s*([^,]+),\s*([^,]+),\s*([^)]+)\)", body
        )
        translate = [float(tr.group(j)) for j in (1, 2, 3)] if tr else None
        ex = re.search(
            r"extent\s*=\s*\[\(\s*([^,]+),\s*([^,]+),\s*([^)]+)\),\s*"
            r"\(\s*([^,]+),\s*([^,]+),\s*([^)]+)\)\]",
            body,
        )
        extent = (
            [float(ex.group(j)) for j in (1, 2, 3)],
            [float(ex.group(j)) for j in (4, 5, 6)],
        ) if ex else None
        pts_m = re.search(r"point3f\[\] points\s*=\s*\[(.*?)\]\s*\n", body, re.S)
        points = []
        if pts_m:
            for pm in re.finditer(
                r"\(\s*([^,()]+),\s*([^,()]+),\s*([^,()]+)\)", pts_m.group(1)
            ):
                points.append(tuple(float(pm.group(j)) for j in (1, 2, 3)))
        prims[name] = {"translate_stage": translate, "extent_stage": extent,
                       "points_stage": points}
    return meters_per_unit, prims


def storage_to_metres(part: dict) -> dict:
    unit = part.get("lengthUnit")
    factor = {"mm": 0.001, "m": 1.0}.get(unit)
    if factor is None:
        raise ValueError(f"part {part.get('name')!r} has unrecorded/unknown lengthUnit {unit!r}")
    return {
        "lengthUnit": unit,
        "size_m": [part["size"][a] * factor for a in "xyz"],
        "position_m": [part["position"][a] * factor for a in "xyz"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("usda")
    ap.add_argument("project")
    ap.add_argument("--product-sha", default="6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    usda_path, project_path = Path(args.usda), Path(args.project)
    text = usda_path.read_text(encoding="utf-8")
    meters_per_unit, prims = parse_usda(text)
    project = json.loads(project_path.read_text(encoding="utf-8"))

    checks = []

    def check(name, observed, expected, tol):
        ok = (
            observed is not None
            and len(observed) == len(expected)
            and all(abs(a - e) <= tol for a, e in zip(observed, expected))
        )
        checks.append({"check": name, "observed": observed,
                       "expected": expected, "tolerance": tol, "pass": bool(ok)})
        return ok

    def check_scalar(name, observed, expected, tol):
        ok = observed is not None and abs(observed - expected) <= tol
        checks.append({"check": name, "observed": observed,
                       "expected": expected, "tolerance": tol, "pass": bool(ok)})
        return ok

    result = {
        "product_sha": args.product_sha,
        "usda_sha256": sha256(usda_path),
        "project_sha256": sha256(project_path),
        "metersPerUnit": meters_per_unit,
        "prims_stage": {},
        "prims_metres": {},
        "stored_project_metres": {},
        "checks": checks,
        "pass": False,
    }

    check_scalar("stage metersPerUnit == 1 (metre stage)", meters_per_unit, 1.0, 0.0)

    for part in project["bodyParts"]:
        result["stored_project_metres"][part["id"]] = {
            "name": part["name"], **storage_to_metres(part)}

    for name, data in prims.items():
        conv = meters_per_unit or 1.0
        extent = data["extent_stage"]
        size_m = [(extent[1][a] - extent[0][a]) * conv for a in range(3)] if extent else None
        tr_m = [v * conv for v in data["translate_stage"]] if data["translate_stage"] else None
        if data["points_stage"]:
            mins = [min(p[a] for p in data["points_stage"]) * conv for a in range(3)]
            maxs = [max(p[a] for p in data["points_stage"]) * conv for a in range(3)]
            points_size_m = [maxs[a] - mins[a] for a in range(3)]
        else:
            mins = maxs = points_size_m = None
        result["prims_stage"][name] = {
            "translate": data["translate_stage"], "extent": extent}
        result["prims_metres"][name] = {
            "translate_m": tr_m, "size_m_from_extent": size_m,
            "size_m_from_points": points_size_m,
            "points_bounds_m": [mins, maxs]}

    expectations = {
        "Box_1": {"size_m": [0.1, 0.1, 0.1], "translate_m": [0.05, 0.0, 0.0],
                  "project_name": "Box 1"},
        "Cube_10x10": {"size_m": [0.01, 0.01, 0.01], "translate_m": [0.0, 0.0, 0.0],
                       "project_name": "Cube 10x10"},
    }
    for prim, exp in expectations.items():
        got = result["prims_metres"].get(prim)
        if got is None:
            check(f"{prim} size (extent, metres)", None, exp["size_m"], TOL_M)
            check(f"{prim} translate (metres)", None, exp["translate_m"], TOL_M)
            continue
        check(f"{prim} size from extent (metres)", got["size_m_from_extent"],
              exp["size_m"], TOL_M)
        check(f"{prim} size from points bounds (metres)", got["size_m_from_points"],
              exp["size_m"], TOL_M)
        check(f"{prim} translate (metres)", got["translate_m"],
              exp["translate_m"], TOL_M)
        # Cross-check stored project values (after lengthUnit conversion).
        part = next(p for p in project["bodyParts"] if p["name"] == exp["project_name"])
        stored = result["stored_project_metres"][part["id"]]
        check(f"{prim} stored size converted to metres == USDA size",
              stored["size_m"], got["size_m_from_extent"], TOL_M)
        check(f"{prim} stored position converted to metres == USDA translate",
              stored["position_m"], got["translate_m"], TOL_M)

    result["pass"] = all(c["pass"] for c in checks) and len(checks) > 0
    rendered = json.dumps(result, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    print(rendered)
    for c in checks:
        print(f"{'PASS' if c['pass'] else 'FAIL'}  {c['check']}: "
              f"observed={c['observed']} expected={c['expected']} tol={c['tolerance']}")
    print("OVERALL " + ("PASS" if result["pass"] else "FAIL"))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
