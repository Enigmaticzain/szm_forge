#!/usr/bin/env python3
"""Independent acceptance checks for assignment 018 (assembly world bounds).

This script does **not** import the Service's bounds helper. It:

1. posts fixtures to the running CAD service (or an in-process TestClient),
2. recomputes the expected world envelope from first principles with plain
   Python corner rotation, and
3. cross-checks the STL the service exports for the same assembly by parsing
   the binary STL itself and measuring its vertex extents.

If the exported geometry and the reported bounds disagree by more than the
tolerance, the check fails. Nothing is trusted from the report except the
numbers under test.

Usage
-----
    python3 scripts/verify_assembly_bounds_018.py                 # in-process
    python3 scripts/verify_assembly_bounds_018.py --url http://127.0.0.1:8010
    python3 scripts/verify_assembly_bounds_018.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from collections.abc import Sequence
from typing import Any

TOL = 1e-4  # mm — published values are rounded to 4 decimals

CUBE10 = {"kind": "box", "length": 10, "width": 10, "height": 10}
BLOCK = {"kind": "box", "length": 20, "width": 10, "height": 5}


# --------------------------------------------------------------------------
# transport
# --------------------------------------------------------------------------
def make_client(url: str | None):
    if url:
        import urllib.error
        import urllib.request

        base = url.rstrip("/")

        def post(path: str, body: dict[str, Any]) -> tuple[int, Any]:
            req = urllib.request.Request(
                base + path,
                data=json.dumps(body).encode(),
                headers={"content-type": "application/json"},
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    return resp.status, json.load(resp)
            except urllib.error.HTTPError as exc:  # pragma: no cover - live service
                return exc.code, json.load(exc)

        def post_bytes(path: str, body: dict[str, Any]) -> tuple[int, bytes]:
            req = urllib.request.Request(
                base + path,
                data=json.dumps(body).encode(),
                headers={"content-type": "application/json"},
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    return resp.status, resp.read()
            except urllib.error.HTTPError as exc:  # pragma: no cover - live service
                return exc.code, exc.read()

        return post, post_bytes

    import os
    import sys

    from fastapi.testclient import TestClient

    # allow `python3 scripts/verify_assembly_bounds_018.py` from the repo root
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from cad_service.main import app

    client = TestClient(app)

    def post(path: str, body: dict[str, Any]) -> tuple[int, Any]:
        resp = client.post(path, json=body)
        return resp.status_code, resp.json()

    def post_bytes(path: str, body: dict[str, Any]) -> tuple[int, bytes]:
        resp = client.post(path, json=body)
        return resp.status_code, resp.content

    return post, post_bytes


# --------------------------------------------------------------------------
# independent maths — plain python, no numpy
# --------------------------------------------------------------------------
Mat = list[list[float]]


def matmul(a: Mat, b: Mat) -> Mat:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def placement(x=0.0, y=0.0, z=0.0, rx=0.0, ry=0.0, rz=0.0) -> Mat:
    ax, ay, az = (math.radians(v) for v in (rx, ry, rz))
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    t = [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]
    mx = [[1, 0, 0, 0], [0, cx, -sx, 0], [0, sx, cx, 0], [0, 0, 0, 1]]
    my = [[cy, 0, sy, 0], [0, 1, 0, 0], [-sy, 0, cy, 0], [0, 0, 0, 1]]
    mz = [[cz, -sz, 0, 0], [sz, cz, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    return matmul(matmul(matmul(t, mz), my), mx)


def apply(m: Mat, p: Sequence[float]) -> list[float]:
    return [sum(m[i][j] * p[j] for j in range(3)) + m[i][3] for i in range(3)]


def box_points(size: Sequence[float]) -> list[list[float]]:
    sx, sy, sz = (s / 2.0 for s in size)
    return [[x * sx, y * sy, z * sz] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def expected_envelope(occurrences: list[tuple[Sequence[float], dict[str, float]]]) -> dict[str, list[float]]:
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for size, place in occurrences:
        m = placement(**place)
        for p in box_points(size):
            q = apply(m, p)
            for i in range(3):
                lo[i] = min(lo[i], q[i])
                hi[i] = max(hi[i], q[i])
    return {"min_mm": lo, "max_mm": hi, "size_mm": [hi[i] - lo[i] for i in range(3)]}


def stl_vertex_bounds(data: bytes) -> tuple[list[float], list[float]]:
    """Parse a binary STL and return the min/max of its vertices."""
    if len(data) < 84:
        raise ValueError("STL payload shorter than its header")
    count = struct.unpack("<I", data[80:84])[0]
    expected = 84 + count * 50
    if len(data) < expected:
        raise ValueError(f"binary STL truncated: {len(data)} < {expected}")
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for i in range(count):
        base = 84 + i * 50 + 12  # skip the normal
        for v in range(3):
            x, y, z = struct.unpack("<3f", data[base + v * 12: base + v * 12 + 12])
            for axis, value in enumerate((x, y, z)):
                lo[axis] = min(lo[axis], value)
                hi[axis] = max(hi[axis], value)
    return lo, hi


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------
class Results:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.failures = 0

    def check(self, name: str, observed, expected, note: str = "") -> None:
        ok = observed == expected
        if not ok:
            self.failures += 1
        self.rows.append({"check": name, "expected": expected, "observed": observed,
                          "pass": ok, "note": note})

    def close(self, name: str, observed: list[float], expected: list[float],
              tol: float = TOL, note: str = "") -> None:
        ok = len(observed) == len(expected) and all(
            abs(float(a) - float(b)) <= tol for a, b in zip(observed, expected))
        if not ok:
            self.failures += 1
        self.rows.append({"check": name, "expected": expected, "observed": observed,
                          "tolerance_mm": tol, "pass": ok, "note": note})


def item_payload(label: str, spec: dict[str, Any], **place) -> dict[str, Any]:
    return {"label": label, "spec": spec, **place}


def run(post, post_bytes, results: Results) -> None:
    # ---- 1. two 10 mm cubes at x = 0 and x = 100 -------------------------
    pair = {"kind": "assembly", "items": [
        item_payload("A", CUBE10, x=0.0),
        item_payload("B", CUBE10, x=100.0),
    ]}
    status, report = post("/cad/assembly-report", {"spec": pair})
    results.check("report HTTP status", status, 200)
    bounds = report["system"]["bounds"]
    results.close("two cubes min", bounds["min_mm"], [-5.0, -5.0, -5.0])
    results.close("two cubes max", bounds["max_mm"], [105.0, 5.0, 5.0])
    results.close("two cubes width", bounds["size_mm"], [110.0, 10.0, 10.0])
    results.check("frame label", report["frame"]["name"], "assembly_world")
    results.close("item B keeps local size", report["items"][1]["local_size_mm"], [10.0] * 3)

    ref = expected_envelope([((10, 10, 10), {}), ((10, 10, 10), {"x": 100.0})])
    results.close("independent two-cube envelope", bounds["size_mm"], ref["size_mm"])

    # ---- 2. insertion order independence --------------------------------
    reversed_pair = {"kind": "assembly", "items": list(reversed(pair["items"]))}
    status_r, report_r = post("/cad/assembly-report", {"spec": reversed_pair})
    results.check("reversed report HTTP status", status_r, 200)
    results.check("reversed bounds equal", report_r["system"]["bounds"], bounds)

    # ---- 3. rotated 20 x 10 x 5 block -----------------------------------
    rotated = {"kind": "assembly", "items": [item_payload("R", BLOCK, rz=90.0)]}
    status_rot, report_rot = post("/cad/assembly-report", {"spec": rotated})
    results.check("rotated report HTTP status", status_rot, 200)
    rot_bounds = report_rot["system"]["bounds"]
    results.close("rotated 90 deg size", rot_bounds["size_mm"], [10.0, 20.0, 5.0])
    results.close("rotated local size kept", report_rot["items"][0]["local_size_mm"], [20.0, 10.0, 5.0])
    volume = report_rot["items"][0]["volume_mm3"]
    results.close("rotated volume preserved", [volume], [20 * 10 * 5])

    ref_rot = expected_envelope([((20, 10, 5), {"rz": 90.0})])
    results.close("independent rotated envelope", rot_bounds["size_mm"], ref_rot["size_mm"])

    # ---- 4. exported geometry agrees with reported bounds ---------------
    status_stl, stl = post_bytes("/cad/export", {"spec": pair, "format": "stl"})
    results.check("STL export HTTP status", status_stl, 200)
    if status_stl == 200:
        stl_lo, stl_hi = stl_vertex_bounds(stl)
        stl_size = [stl_hi[i] - stl_lo[i] for i in range(3)]
        # float32 STL storage → compare at 1e-3 mm
        results.close("exported mesh extents match report", stl_size, bounds["size_mm"],
                      tol=1e-3, note="binary STL floats are 32-bit")
        results.close("exported mesh min matches report", stl_lo, bounds["min_mm"], tol=1e-3)
        results.close("exported mesh max matches report", stl_hi, bounds["max_mm"], tol=1e-3)

    # ---- 5. pattern occurrences ----------------------------------------
    linear = {"kind": "assembly", "items": [
        item_payload("P", CUBE10, pattern={"mode": "linear", "count": 3, "dx": 50.0}),
    ]}
    status_lin, report_lin = post("/cad/assembly-report", {"spec": linear})
    results.check("linear pattern HTTP status", status_lin, 200)
    results.close("linear pattern envelope", report_lin["system"]["bounds"]["size_mm"],
                  [110.0, 10.0, 10.0])
    results.check("linear pattern occurrence count", len(report_lin["items"]), 3)
    results.close("linear pattern last copy min x",
                  [report_lin["items"][2]["world_bounds"]["min_mm"][0]], [95.0])

    bolt = {"kind": "cylinder", "radius": 2.0, "height": 6.0}
    polar = {"kind": "assembly", "items": [
        item_payload("Q", bolt, pattern={"mode": "polar", "count": 4, "radius": 50.0, "start_deg": 0.0}),
    ]}
    status_pol, report_pol = post("/cad/assembly-report", {"spec": polar})
    results.check("polar pattern HTTP status", status_pol, 200)
    results.close("polar pattern envelope", report_pol["system"]["bounds"]["size_mm"],
                  [104.0, 104.0, 6.0])

    # ---- 6. dedicated bounds route matches the report -------------------
    mixed = {"kind": "assembly", "items": [
        item_payload("A", CUBE10, x=0.0, z=-2.5),
        item_payload("B", CUBE10, x=100.0, rz=30.0),
    ]}
    _status_m, report_m = post("/cad/assembly-report", {"spec": mixed})
    status_b, bounds_m = post("/cad/assembly-bounds", {"spec": mixed})
    results.check("bounds route HTTP status", status_b, 200)
    results.check("bounds route matches report", bounds_m["system"]["bounds"],
                  report_m["system"]["bounds"])

    # ---- 7. every transformed item box lies inside the assembly box -----
    containment = True
    for item in report_m["items"]:
        wb = item["world_bounds"]
        for axis in range(3):
            containment = containment and wb["min_mm"][axis] >= bounds_m["system"]["bounds"]["min_mm"][axis] - TOL
            containment = containment and wb["max_mm"][axis] <= bounds_m["system"]["bounds"]["max_mm"][axis] + TOL
    results.check("every occurrence inside assembly envelope", containment, True)

    # ---- 8. failing input is rejected, not silently measured -----------
    status_bad, body = post("/cad/assembly-report", {"spec": {"kind": "assembly", "items": [
        item_payload("bad", {"kind": "box", "length": -5, "width": 10, "height": 10}),
    ]}})
    results.check("invalid geometry rejected", status_bad, 422, note=str(body)[:120])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=None, help="live CAD service base URL")
    parser.add_argument("--json", default=None, help="write results to this path")
    args = parser.parse_args()

    post, post_bytes = make_client(args.url)
    results = Results()
    run(post, post_bytes, results)

    width = max(len(r["check"]) for r in results.rows)
    for row in results.rows:
        mark = "PASS" if row["pass"] else "FAIL"
        print(f"[{mark}] {row['check']:<{width}}  expected={row['expected']}  observed={row['observed']}")
    total = len(results.rows)
    print(f"\n{total - results.failures}/{total} checks passed "
          f"(tolerance {TOL} mm, float32 STL comparison 1e-3 mm)")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"checks": results.rows, "failures": results.failures,
                       "total": total}, fh, indent=2)
        print(f"results written to {args.json}")
    return 1 if results.failures else 0


if __name__ == "__main__":
    sys.exit(main())
