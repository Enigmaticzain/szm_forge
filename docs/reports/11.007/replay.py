#!/usr/bin/env python3
"""11.007 · Replay finite placements and world bounds (report-only evidence).

Independent replay for the 11.007 brief. It exercises the product path
``POST /cad/assembly-report``, ``POST /cad/assembly-bounds`` and the document
store through the real FastAPI application, compares every measurement with an
independent plain-Python 8-corner transform written here (it never imports
``cad_service.bounds`` for the reference), and reopens the saved document in a
second OS process.

Run from the product root (no product file is modified):

    python3 -B docs/reports/11.007/replay.py --json docs/reports/11.007/evidence.json

Requirements: numpy, fastapi, trimesh, shapely, manifold3d (cad_service runtime).
A temporary document directory is used, so no user CAD document is touched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------------------
# independent reference (plain Python, no cad_service imports)
# ---------------------------------------------------------------------------
def _mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def ref_placement(x=0.0, y=0.0, z=0.0, rx=0.0, ry=0.0, rz=0.0):
    ax, ay, az = (math.radians(v) for v in (rx, ry, rz))
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    t = [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]
    mx = [[1, 0, 0, 0], [0, cx, -sx, 0], [0, sx, cx, 0], [0, 0, 0, 1]]
    my = [[cy, 0, sy, 0], [0, 1, 0, 0], [-sy, 0, cy, 0], [0, 0, 0, 1]]
    mz = [[cz, -sz, 0, 0], [sz, cz, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    return _mm(_mm(_mm(t, mz), my), mx)


def ref_aabb(size, **place):
    m = ref_placement(**place)
    hx, hy, hz = (s / 2.0 for s in size)
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for ix in (-1, 1):
        for iy in (-1, 1):
            for iz in (-1, 1):
                p = [ix * hx, iy * hy, iz * hz]
                q = [sum(m[i][j] * p[j] for j in range(3)) + m[i][3] for i in range(3)]
                for i in range(3):
                    lo[i] = min(lo[i], q[i])
                    hi[i] = max(hi[i], q[i])
    return lo, hi


def ref_stored_envelope(items):
    """Envelope of a stored assembly spec's items, straight from raw JSON."""
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for it in items:
        s = it["spec"]
        rlo, rhi = ref_aabb((s["length"], s["width"], s["height"]),
                            x=it["x"], y=it["y"], z=it["z"],
                            rx=it["rx"], ry=it["ry"], rz=it["rz"])
        for i in range(3):
            lo[i] = min(lo[i], rlo[i])
            hi[i] = max(hi[i], rhi[i])
    return lo, hi


# ---------------------------------------------------------------------------
# replay (fresh process, temporary document directory)
# ---------------------------------------------------------------------------
def run_replay(docs: str) -> dict:
    os.environ["SZM_CAD_DOCUMENT_DIR"] = docs
    from fastapi.testclient import TestClient
    from cad_service import main

    client = TestClient(main.app)
    results: list[dict] = []
    trace: list[dict] = []          # complete request/response pairs
    key_trace: list[dict] = []      # selected full bodies for the report

    def call(method, path, body=None, raw=None, record=True, key=False):
        if raw is not None:
            resp = client.request(method, path, content=raw,
                                  headers={"content-type": "application/json"})
        elif body is not None:
            resp = client.request(method, path, json=body)
        else:
            resp = client.request(method, path)
        is_json = resp.headers.get("content-type", "").startswith("application/json")
        entry = {
            "request": {"method": method, "path": path,
                        "body": body if raw is None else raw.decode()},
            "response": {"status": resp.status_code,
                         "body": resp.json() if is_json else resp.text[:200]},
        }
        if record:
            trace.append(entry)
        if key:
            key_trace.append(entry)
        return resp

    def check(name, ok, observed, expected, note=""):
        results.append({"check": name, "pass": bool(ok), "observed": observed,
                        "expected": expected, "note": note})
        print(("PASS" if ok else "FAIL"), name, "| observed=", json.dumps(observed))

    def box(label, size, **place):
        return {"label": label, "spec": {"kind": "box", "length": size[0],
                                         "width": size[1], "height": size[2]}, **place}

    # ---- 1. two 10 mm cubes 100 mm apart span 110 mm ----------------------
    pair_items = [box("cube-a", (10, 10, 10), x=0.0), box("cube-b", (10, 10, 10), x=100.0)]
    pair_spec = {"kind": "assembly", "items": pair_items}
    r = call("POST", "/cad/assembly-report", {"spec": pair_spec}, key=True)
    rep = r.json()
    b = rep["system"]["bounds"]
    check("two 10mm cubes HTTP 200", r.status_code == 200, r.status_code, 200)
    check("two cubes span 110mm", b["size_mm"] == [110.0, 10.0, 10.0], b["size_mm"], [110.0, 10.0, 10.0])
    check("two cubes min", b["min_mm"] == [-5.0, -5.0, -5.0], b["min_mm"], [-5.0, -5.0, -5.0])
    check("two cubes max", b["max_mm"] == [105.0, 5.0, 5.0], b["max_mm"], [105.0, 5.0, 5.0])
    check("local size of cube-b stays 10mm", rep["items"][1]["local_size_mm"] == [10.0, 10.0, 10.0],
          rep["items"][1]["local_size_mm"], [10.0, 10.0, 10.0])
    check("cube-b world box is 95..105",
          rep["items"][1]["world_bounds"]["min_mm"] == [95.0, -5.0, -5.0]
          and rep["items"][1]["world_bounds"]["max_mm"] == [105.0, 5.0, 5.0],
          rep["items"][1]["world_bounds"], "min [95,-5,-5] max [105,5,5]")
    (a_lo, a_hi), (b_lo, b_hi) = ref_aabb((10, 10, 10)), ref_aabb((10, 10, 10), x=100.0)
    ref_lo = [min(a_lo[i], b_lo[i]) for i in range(3)]
    ref_hi = [max(a_hi[i], b_hi[i]) for i in range(3)]
    ref_size = [round(ref_hi[i] - ref_lo[i], 4) for i in range(3)]
    check("independent ref 110mm", ref_size == [110.0, 10.0, 10.0], ref_size, [110.0, 10.0, 10.0])
    r2 = call("POST", "/cad/assembly-report",
              {"spec": {"kind": "assembly", "items": list(reversed(pair_items))}})
    check("reversed order same envelope", r2.json()["system"]["bounds"] == b,
          r2.json()["system"]["bounds"], b)
    rb = call("POST", "/cad/assembly-bounds", {"spec": pair_spec})
    check("assembly-bounds route matches report",
          rb.status_code == 200 and rb.json()["system"]["bounds"] == b,
          rb.json().get("system", {}).get("bounds"), b)

    # ---- 2. quarter-turn interchanges unequal sides ----------------------
    for axis, place, expect in [
        ("Z", {"rz": 90.0}, [10.0, 20.0, 5.0]),
        ("Y", {"ry": 90.0}, [5.0, 10.0, 20.0]),
        ("X", {"rx": 90.0}, [20.0, 5.0, 10.0]),
    ]:
        spec = {"kind": "assembly", "items": [box("block", (20, 10, 5), **place)]}
        rr = call("POST", "/cad/assembly-report", {"spec": spec}, key=(axis == "Z")).json()
        got = rr["system"]["bounds"]["size_mm"]
        rlo, rhi = ref_aabb((20, 10, 5), **place)
        ref = [round(rhi[i] - rlo[i], 4) for i in range(3)]
        check(f"quarter-turn {axis}: world size", got == expect, got, expect)
        check(f"quarter-turn {axis}: independent ref", [round(x, 4) for x in got] == ref, got, ref)
        check(f"quarter-turn {axis}: local size kept", rr["items"][0]["local_size_mm"] == [20.0, 10.0, 5.0],
              rr["items"][0]["local_size_mm"], [20.0, 10.0, 5.0])
        check(f"quarter-turn {axis}: volume preserved", abs(rr["items"][0]["volume_mm3"] - 1000.0) < 1e-6,
              rr["items"][0]["volume_mm3"], 1000.0)

    # ---- 3. nonfinite placement rejection --------------------------------
    base_json = json.dumps({"spec": {"kind": "assembly", "items": [
        {"label": "bad", "x": 0.0, "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}}]}})
    for token in ["NaN", "Infinity", "-Infinity", "1e999"]:
        raw = base_json.replace('"x": 0.0', '"x": ' + token).encode()
        for path in ("/cad/assembly-report", "/cad/assembly-bounds"):
            resp = call("POST", path, raw=raw, key=(token == "NaN"))
            body = resp.json()
            check(f"nonfinite x={token} on {path} -> 422 with explicit finite error",
                  resp.status_code == 422 and "finite" in json.dumps(body).lower(),
                  {"status": resp.status_code, "detail": body.get("detail")},
                  {"status": 422, "detail_contains": "finite"})
    overflow_spec = {"spec": {"kind": "assembly", "items": [
        {"label": "huge", "x": 1.5e308, "spec": {"kind": "box", "length": 1e308, "width": 10, "height": 10}}]}}
    resp = call("POST", "/cad/assembly-report", overflow_spec, key=True)
    check("finite inputs that overflow during transform -> 422",
          resp.status_code == 422 and "overflow" in str(resp.json().get("detail", "")).lower(),
          {"status": resp.status_code, "detail": resp.json().get("detail")},
          {"status": 422, "detail_contains": "overflow"})

    # ---- 4. invalid placement writes nothing / leaves state intact -------
    before = sorted(p.name for p in Path(docs).iterdir())
    bad_create = json.dumps({"name": "bad create", "spec": {"kind": "assembly", "items": [
        {"label": "bad", "x": 0.0, "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}}]}})
    bad_create = bad_create.replace('"x": 0.0', '"x": NaN', 1).encode()
    r = call("POST", "/cad/documents", raw=bad_create)
    check("POST nonfinite assembly document -> 422", r.status_code == 422,
          {"status": r.status_code, "detail": r.json().get("detail")}, {"status": 422})
    after = sorted(p.name for p in Path(docs).iterdir())
    check("rejected create writes no file", after == before, after, before)

    r = call("POST", "/cad/documents", {"name": "11.007 replay doc", "spec": pair_spec}, key=True)
    doc = r.json()
    check("create document 201 rev1", r.status_code == 201 and doc.get("revision") == 1,
          r.status_code, 201)
    doc_path = Path(docs) / f"{doc['id']}.json"
    sha_before = hashlib.sha256(doc_path.read_bytes()).hexdigest()
    bad_update = json.dumps({"expected_revision": 1, "spec": {"kind": "assembly", "items": [
        {"label": "bad", "x": 0.0, "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}}]}})
    bad_update = bad_update.replace('"x": 0.0', '"x": NaN', 1).encode()
    r = call("PUT", f"/cad/documents/{doc['id']}", raw=bad_update, key=True)
    check("invalid placement update rejected 422",
          r.status_code == 422 and "finite" in str(r.json().get("detail", "")).lower(),
          {"status": r.status_code, "detail": r.json().get("detail")}, {"status": 422})
    sha_after = hashlib.sha256(doc_path.read_bytes()).hexdigest()
    check("rejected update leaves stored bytes unchanged", sha_before == sha_after, sha_after, sha_before)
    reopened = call("GET", f"/cad/documents/{doc['id']}").json()
    check("reopened revision still 1", reopened["revision"] == 1, reopened["revision"], 1)
    check("reopened spec unchanged", reopened["spec"] == doc["spec"],
          "equal" if reopened["spec"] == doc["spec"] else "differs", "equal")
    rr = call("POST", "/cad/assembly-report", {"document_id": doc["id"], "expected_revision": 1})
    check("report from saved document matches inline spec report", rr.json()["system"]["bounds"] == b,
          rr.json()["system"]["bounds"], b)
    r = call("POST", "/cad/assembly-report", {"document_id": doc["id"], "expected_revision": 7})
    check("stale revision report -> 409", r.status_code == 409,
          {"status": r.status_code, "detail": r.json().get("detail")}, {"status": 409})

    # negative geometry on update must not replace the last valid persisted state
    bad_geom = {"expected_revision": 1, "spec": {"kind": "assembly", "items": [
        {"label": "a", "x": 0.0, "spec": {"kind": "box", "length": -5, "width": 10, "height": 10}}]}}
    r = call("PUT", f"/cad/documents/{doc['id']}", body=bad_geom)
    check("invalid geometry update -> 422", r.status_code == 422, r.status_code, 422)
    check("invalid geometry leaves stored bytes unchanged",
          hashlib.sha256(doc_path.read_bytes()).hexdigest() == sha_before,
          hashlib.sha256(doc_path.read_bytes()).hexdigest(), sha_before)

    # ---- 5. save an edit (rev 2), reopen in a second process ---------------
    edited_items = [box("cube-a", (10, 10, 10), x=0.0), box("cube-b", (10, 10, 10), x=40.0)]
    r = call("PUT", f"/cad/documents/{doc['id']}",
             {"expected_revision": 1, "spec": {"kind": "assembly", "items": edited_items}}, key=True)
    check("valid edit accepted 200 rev2", r.status_code == 200 and r.json()["revision"] == 2,
          r.status_code, 200)
    saved = json.loads(doc_path.read_text())
    check("stored file revision 2", saved["revision"] == 2, saved["revision"], 2)
    lo, hi = ref_stored_envelope(saved["spec"]["items"])
    disk_size = [round(hi[i] - lo[i], 4) for i in range(3)]
    rr = call("POST", "/cad/assembly-report",
              {"document_id": doc["id"], "expected_revision": 2}).json()
    check("reopened world bounds, independent ref 50mm",
          rr["system"]["bounds"]["size_mm"] == disk_size == [50.0, 10.0, 10.0],
          {"service": rr["system"]["bounds"]["size_mm"], "independent": disk_size},
          [50.0, 10.0, 10.0])

    # ---- 6. failing control: local-only aggregation under-reports ----------
    import numpy as np
    from cad_service import main as _main
    spec_obj = _main.AssemblySpec.model_validate(pair_spec)
    llo = np.full(3, np.inf)
    lhi = np.full(3, -np.inf)
    for it in _main._expand_items(spec_obj):
        mesh = _main._build_mesh(it.spec)
        mlo, mhi = mesh.bounds
        llo = np.minimum(llo, mlo)
        lhi = np.maximum(lhi, mhi)
    control_size = [round(float(x), 4) for x in (lhi - llo)]
    check("failing control: local-only aggregation reports 10 mm, not 110 mm",
          control_size == [10.0, 10.0, 10.0] and control_size != [110.0, 10.0, 10.0],
          control_size, [10.0, 10.0, 10.0])

    # ---- 7. second OS process reopens the saved document ------------------
    re_proc = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve()), "--reopen-only", docs],
        capture_output=True, text=True, check=False,
    )
    try:
        second = json.loads(re_proc.stdout)
    except json.JSONDecodeError:
        second = {"checks": [], "error": re_proc.stdout[-500:] + re_proc.stderr[-500:]}
    for row in second.get("checks", []):
        check("fresh process: " + row["check"], row["pass"], row["observed"], row["expected"])

    return {"results": results, "trace": trace, "key_trace": key_trace,
            "document_id": doc["id"], "kernel": main.KERNEL,
            "checks_passed": sum(1 for x in results if x["pass"]), "checks_total": len(results)}


def run_reopen_only(docs: str) -> dict:
    """Second OS process: reopen the persisted document and recheck bounds."""
    os.environ["SZM_CAD_DOCUMENT_DIR"] = docs
    from fastapi.testclient import TestClient
    from cad_service import main
    client = TestClient(main.app)
    out = {"checks": []}

    def check(name, ok, observed, expected):
        out["checks"].append({"check": name, "pass": bool(ok),
                              "observed": observed, "expected": expected})

    for f in sorted(Path(docs).glob("*.json")):
        doc = json.loads(f.read_text())
        if doc.get("name") != "11.007 replay doc":
            continue
        r = client.get(f"/cad/documents/{doc['id']}")
        got = r.json()
        check("reopened document loads", r.status_code == 200 and got["revision"] == doc["revision"],
              {"status": r.status_code, "revision": got["revision"]},
              {"status": 200, "revision": doc["revision"]})
        rr = client.post("/cad/assembly-report",
                         json={"document_id": doc["id"], "expected_revision": doc["revision"]})
        rep = rr.json()
        lo, hi = ref_stored_envelope(doc["spec"]["items"])
        ref_size = [round(hi[i] - lo[i], 4) for i in range(3)]
        check("world bounds equal independent envelope",
              rep["system"]["bounds"]["size_mm"] == ref_size,
              {"service": rep["system"]["bounds"]["size_mm"], "independent": ref_size}, "equal")
        check("bounds are 50 x 10 x 10 mm", rep["system"]["bounds"]["size_mm"] == [50.0, 10.0, 10.0],
              rep["system"]["bounds"]["size_mm"], [50.0, 10.0, 10.0])
        check("document id and revision echoed",
              rep.get("document_id") == doc["id"] and rep.get("revision") == doc["revision"],
              {"document_id": rep.get("document_id"), "revision": rep.get("revision")},
              {"document_id": doc["id"], "revision": doc["revision"]})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", default=None, help="write evidence JSON here")
    parser.add_argument("--reopen-only", default=None, metavar="DOCS_DIR")
    args = parser.parse_args()
    if args.reopen_only:
        print(json.dumps(run_reopen_only(args.reopen_only)))
        return 0
    docs = tempfile.mkdtemp(prefix="szm11007-")
    data = run_replay(docs)
    data["documents_dir"] = docs  # local scratch path; not a repository path
    failed = [x for x in data["results"] if not x["pass"]]
    print(f"\n{data['checks_passed']}/{data['checks_total']} checks passed")
    if args.json:
        Path(args.json).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"evidence written to {args.json}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
