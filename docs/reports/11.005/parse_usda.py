#!/usr/bin/env python3
"""11.005 independent USDA parser (stdlib only, no product code).

Parses the exported .usda text, converts every authored value to metres via
the stage metersPerUnit, and asserts the brief's three numbers:
  manual block 100 mm -> 0.1 m extent, translate 0.05 m (50 mm POS X edit)
  imported STEP cube 10 mm -> 0.01 m extent, translate 0.15 m (0.10 m + 50 mm)
A deliberately wrong expectation (imported == 0.1 m) is also evaluated and
must FAIL, proving the assertions discriminate scale errors.

Usage: python3 parse_usda.py export.usda [more.usda ...]
Exit 0 only if every required assertion passes for every file.
"""
import json
import re
import sys
from pathlib import Path

VEC = r"\(\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*\)"
TOL_M = 1e-4  # 0.1 mm; exporter rounds to 6 significant digits


def parse(text: str) -> dict:
    m = re.search(r"metersPerUnit\s*=\s*([\d.eE+-]+)", text)
    mpu = float(m.group(1)) if m else None
    prims = {}
    starts = [(m.group(1), m.start()) for m in re.finditer(r'def Xform "([^"]+)"', text)]
    slices = [(name, text[s:(starts[i + 1][1] if i + 1 < len(starts) else len(text))])
              for i, (name, s) in enumerate(starts)]
    for name, body in slices:
        tm = re.search(r"xformOp:translate\s*=\s*" + VEC, body)
        em = re.search(r"extent\s*=\s*\[\s*" + VEC + r"\s*,\s*" + VEC + r"\s*\]", body)
        points = re.search(r"point3f\[\] points = \[(.*?)\]\s*\n", body, re.S)
        plist = [tuple(float(v) for v in t) for t in re.findall(VEC, points.group(1))] if points else []
        prim = {}
        if tm:
            prim["translate_authored"] = [float(v) for v in tm.groups()]
        if em:
            lo = [float(v) for v in em.groups()[:3]]
            hi = [float(v) for v in em.groups()[3:]]
            prim["extent_authored"] = [lo, hi]
            prim["extent_size_authored"] = [hi[i] - lo[i] for i in range(3)]
        if plist:
            prim["points_bounds_size_authored"] = [
                max(p[i] for p in plist) - min(p[i] for p in plist) for i in range(3)]
            prim["point_count"] = len(plist)
        prims[name] = prim
    if mpu is not None:
        for prim in prims.values():
            for k in ("translate_authored", "extent_size_authored", "points_bounds_size_authored"):
                if k in prim:
                    prim[k.removesuffix("_authored") + "_m"] = [v * mpu for v in prim[k]]
    return {"metersPerUnit": mpu, "prims": prims}


def close(a, b, tol=TOL_M):
    return a is not None and all(abs(x - y) <= tol for x, y in zip(a, b))


def main(paths):
    ok_all = True
    for path in paths:
        text = Path(path).read_text(encoding="utf-8")
        got = parse(text)
        checks = []
        def rec(name, passed, observed):
            checks.append({"check": name, "pass": bool(passed), "observed": observed})

        rec("metersPerUnit == 1", got["metersPerUnit"] == 1, got["metersPerUnit"])
        man = got["prims"].get("Manual_Block_100_mm", {})
        imp = got["prims"].get("Imported_Cube_10_mm", {})
        rec("manual extent == 0.1 m (100 mm)", close(man.get("extent_size_m"), [0.1, 0.1, 0.1]), man.get("extent_size_m"))
        rec("manual points bounds == 0.1 m", close(man.get("points_bounds_size_m"), [0.1, 0.1, 0.1]), man.get("points_bounds_size_m"))
        rec("manual translate == (0.05,0,0) m (50 mm edit)", close(man.get("translate_m"), [0.05, 0, 0]), man.get("translate_m"))
        rec("imported extent == 0.01 m (10 mm)", close(imp.get("extent_size_m"), [0.01, 0.01, 0.01]), imp.get("extent_size_m"))
        rec("imported points bounds == 0.01 m", close(imp.get("points_bounds_size_m"), [0.01, 0.01, 0.01]), imp.get("points_bounds_size_m"))
        rec("imported translate == (0.15,0,0) m (0.10 + 0.05 move)", close(imp.get("translate_m"), [0.15, 0, 0]), imp.get("translate_m"))
        # Deliberately failing control: the 100 mm mis-scale of the imported cube.
        rec("CONTROL imported extent == 0.1 m must fail", not close(imp.get("extent_size_m"), [0.1, 0.1, 0.1]), imp.get("extent_size_m"))
        required = [c for c in checks if not c["check"].startswith("CONTROL")]
        control = [c for c in checks if c["check"].startswith("CONTROL")][0]
        passed = all(c["pass"] for c in required) and control["pass"]
        ok_all &= passed
        print(json.dumps({"file": str(path), "pass": passed, "parsed": got, "checks": checks}, indent=2))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["export.usda"]))
