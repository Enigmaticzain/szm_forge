#!/usr/bin/env python3
"""End-to-end smoke test of the CAD kernel over the real HTTP stack.

This drives exactly the requests the CadWorkbench "Parametric kernel document"
panel makes, so it verifies the whole chain:

    browser-style client -> dashboard proxy (/api/cad/*) -> cad_service -> OCCT

Usage (services already running):

    # through the Node dashboard/API proxy (default)
    python scripts/cad/smoke_http_flow.py

    # straight at the CAD service (no proxy)
    python scripts/cad/smoke_http_flow.py --base-url http://127.0.0.1:8010/cad/kernel

Exit codes: 0 all checks passed, 1 a check failed, 2 the service is unreachable.
"""

from __future__ import annotations

import argparse
import math
import sys

import requests

DEFAULT_BASE = "http://127.0.0.1:8000/api/cad/kernel"
VOLUME_REL = 1e-9


class Checker:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        self.failures: list[str] = []
        self.results: list[dict] = []

    def check(self, name: str, condition: bool, detail: str = "") -> None:
        status = "PASS" if condition else "FAIL"
        print(f"[{status}] {name}{(' — ' + detail) if detail else ''}")
        self.results.append({"name": name, "passed": bool(condition), "detail": detail})
        if not condition:
            self.failures.append(name)

    # -- HTTP helpers ------------------------------------------------------
    def post(self, path: str, payload: dict | None = None) -> requests.Response:
        return requests.post(self.base + path, json=payload or {}, timeout=120)

    def patch(self, path: str, payload: dict) -> requests.Response:
        return requests.patch(self.base + path, json=payload, timeout=120)

    def get(self, path: str, **params: object) -> requests.Response:
        return requests.get(self.base + path, params=params, timeout=120)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE)
    parser.add_argument("--json", dest="json_path", default="",
                        help="write a machine-readable result record to this path")
    args = parser.parse_args()
    c = Checker(args.base_url)

    try:
        info = c.get("/info")
    except requests.RequestException as exc:
        print(f"[FATAL] kernel service unreachable at {args.base_url}: {exc}")
        return 2
    c.check("service reachable", info.status_code == 200, f"HTTP {info.status_code}")
    if info.status_code != 200:
        return 1
    body = info.json()
    c.check("kernel reports OpenCASCADE", "OpenCASCADE" in str(body.get("kernel", "")), str(body.get("kernel")))
    c.check("exact B-Rep capability", bool(body.get("capabilities", {}).get("exact_brep")))

    document = c.post("/documents", {"name": "bracket-plate"})
    c.check("create document", document.status_code == 200, f"HTTP {document.status_code}")
    doc_id = document.json().get("document_id", "")

    plate = c.post(
        f"/documents/{doc_id}/features",
        {"kind": "box", "name": "Plate", "params": {"dx": 60, "dy": 40, "dz": 10}},
    )
    c.check("add box feature", plate.status_code == 200, f"HTTP {plate.status_code}")
    plate_id = plate.json()["feature"]["id"]

    hole = c.post(
        f"/documents/{doc_id}/features",
        {
            "kind": "hole",
            "name": "Mounting hole",
            "params": {"center": [10, 10, 0], "radius": 4},
            "inputs": [plate_id],
        },
    )
    c.check("add hole feature", hole.status_code == 200, f"HTTP {hole.status_code}")
    hole_id = hole.json()["feature"]["id"]

    props = c.get(f"/documents/{doc_id}/features/{hole_id}/properties").json()
    expected = 60 * 40 * 10 - math.pi * 4.0 ** 2 * 10
    volume = float(props["volume_mm3"])
    c.check(
        "plate-with-hole volume matches closed form",
        abs(volume - expected) <= VOLUME_REL * expected,
        f"{volume:.6f} mm^3 vs {expected:.6f}",
    )
    units = props.get("units", {})
    c.check("units declared in millimetres", units.get("length") == "mm", str(units.get("length")))

    mesh = c.get(f"/documents/{doc_id}/features/{hole_id}/mesh", deflection=0.1).json()
    c.check(
        "tessellation returns triangles with per-face groups",
        mesh["triangle_count"] > 0 and len(mesh.get("face_groups", [])) >= 7,
        f"{mesh['triangle_count']} triangles, {len(mesh.get('face_groups', []))} groups",
    )
    c.check("mesh normals present", len(mesh.get("normals", [])) == len(mesh.get("vertices", [])))

    topology = c.get(f"/documents/{doc_id}/features/{hole_id}/topology").json()
    c.check("imported/computed body is a valid solid", bool(topology["validity"]["valid"]))
    c.check("geometry available", bool(topology.get("geometry_available")))

    edited = c.patch(f"/documents/{doc_id}/features/{plate_id}", {"params": {"dz": 20}})
    c.check("dimension edit recomputes", edited.json()["recompute"]["status"] == "ok")
    after = c.get(f"/documents/{doc_id}/features/{hole_id}/properties").json()
    doubled = 2 * expected
    c.check(
        "driving dimension propagates to the hole body",
        abs(float(after["volume_mm3"]) - doubled) <= VOLUME_REL * doubled,
        f"{float(after['volume_mm3']):.6f} mm^3",
    )
    topology_after = c.get(f"/documents/{doc_id}/features/{hole_id}/topology").json()
    c.check("topology names survive the edit", bool(topology_after.get("selection_stable")))

    invalid = c.patch(f"/documents/{doc_id}/features/{plate_id}", {"params": {"dz": -5}})
    states = {entry["id"]: entry for entry in invalid.json()["recompute"]["features"]}
    c.check(
        "negative dimension is rejected with diagnostics",
        states[plate_id]["status"] == "error"
        and states[plate_id]["code"] == "geometry_failure"
        and bool(states[plate_id]["diagnostics"]),
        states[plate_id].get("message", ""),
    )
    c.check("dependent feature is skipped, not silently rebuilt", states[hole_id]["status"] == "skipped")

    stale = c.get(f"/documents/{doc_id}/features/{hole_id}/properties")
    c.check(
        "failed graph answers 422 instead of stale geometry",
        stale.status_code == 422 and stale.json().get("code") == "feature_unavailable",
        f"HTTP {stale.status_code}",
    )
    stale_topology = c.get(f"/documents/{doc_id}/features/{hole_id}/topology").json()
    c.check("topology report marks the snapshot stale", stale_topology.get("stale") is True)

    export_failed = c.post("/documents/%s/export" % doc_id, {"format": "step", "feature_id": plate_id})
    c.check("export refuses to write geometry after a failure", export_failed.status_code == 422)

    recovery = c.patch(f"/documents/{doc_id}/features/{plate_id}", {"params": {"dz": 25}})
    c.check("recovery edit recomputes", recovery.json()["recompute"]["status"] == "ok")
    recovered = c.get(f"/documents/{doc_id}/features/{hole_id}/properties").json()
    c.check("geometry is restored", float(recovered["volume_mm3"]) > 0)

    exported = c.post(f"/documents/{doc_id}/export", {"format": "step", "feature_id": hole_id})
    c.check("STEP export succeeds", exported.status_code == 200, f"HTTP {exported.status_code}")
    if exported.status_code == 200:
        payload = exported.json()
        c.check("STEP file written", int(payload.get("bytes", 0)) > 1000, f"{payload.get('bytes')} bytes")
        history = payload.get("declaration", {}).get("feature_history", "")
        c.check("history retention is declared", "flattened" in history, history)

    unsupported = c.post(f"/documents/{doc_id}/export", {"format": "iges", "feature_id": hole_id})
    c.check("unsupported export format answers 501", unsupported.status_code == 501, f"HTTP {unsupported.status_code}")

    if args.json_path:
        import json
        from datetime import datetime, timezone
        from pathlib import Path

        record = {
            "schema": 1,
            "kind": "cad_http_flow",
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "base_url": args.base_url,
            "total": len(c.results),
            "passed": sum(1 for item in c.results if item["passed"]),
            "failed": c.failures,
            "checks": c.results,
        }
        Path(args.json_path).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_path).write_text(json.dumps(record, indent=2) + "\n")
        print(f"wrote {args.json_path}")

    print()
    if c.failures:
        print(f"{len(c.failures)} check(s) failed: {', '.join(c.failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
