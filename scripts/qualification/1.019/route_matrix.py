#!/usr/bin/env python3
"""Run from the target product checkout with PYTHONPATH=.; all data is temporary.

Exit 0 if every applicable safety assertion passes, 1 on any failure, 2 if
--backend does not match the active runtime. STEP in mesh mode is expected to
be unavailable, not treated as evidence of profile validation.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import trimesh
from fastapi.testclient import TestClient
from cad_service import main
from cad_service.documents import DocumentStore

POINTS = [[0, 0], [100, 0], [100, 60]]  # mm; area = 3000 mm²
OPEN = {"kind": "sketch", "points": POINTS, "height": 6, "closed": False}
CLOSED = dict(OPEN, closed=True)  # volume = 18000 mm³
VOLUME = 18000.0
BOWTIE = dict(CLOSED, points=[[0, 0], [100, 60], [0, 60], [100, 0]])


def main_run() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", required=True, choices=("exact", "mesh"))
    args = parser.parse_args()
    actual = "exact" if main.STEP_CAPABLE else "mesh"
    print(json.dumps({"requested_backend": args.backend, "active_backend": actual,
                      "kernel": main.KERNEL, "detail": main._KERNEL_DETAIL}))
    if actual != args.backend:
        print("ERROR: requested backend unavailable; no matrix run", file=sys.stderr)
        return 2
    failures = []

    def check(name, ok, **observed):
        print(json.dumps({"case": name, "pass": bool(ok), **observed}, default=str, sort_keys=True))
        if not ok:
            failures.append(name)

    def rejected(response):
        return (response.status_code == 422 and
                "open sketch perimeter" in response.text.lower() and
                "volume_mm3" not in response.text and "mass_kg" not in response.text)

    def volume_mesh(response):
        try:
            mesh = trimesh.load_mesh(io.BytesIO(response.content), file_type="stl")
            return bool(mesh.is_volume), float(mesh.volume), len(mesh.faces)
        except Exception:
            return False, None, None

    def summary(response):
        if "json" in response.headers.get("content-type", ""):
            return response.text[:400]
        return f"binary response: {len(response.content)} bytes"

    def snap(root):
        return {p.name: p.read_bytes() for p in Path(root).glob("*.json")}

    with tempfile.TemporaryDirectory(prefix="szm-route-matrix-") as root:
        with patch.object(main, "DOCUMENT_STORE", DocumentStore(root)):
            main.MESH_EXPORT_CACHE.clear()
            with TestClient(main.app) as client:
                for name, opened, closed in [
                    ("direct", OPEN, CLOSED),
                    ("translate", {"kind": "translate", "spec": OPEN, "z": 3},
                     {"kind": "translate", "spec": CLOSED, "z": 3}),
                    ("assembly", {"kind": "assembly", "items": [{"spec": OPEN}]},
                     {"kind": "assembly", "items": [{"spec": CLOSED}]}),
                ]:
                    bad = client.post("/cad/mass-properties", json={"spec": opened})
                    check(f"{name}: open mass rejects", rejected(bad), status=bad.status_code, response=summary(bad))
                    good = client.post("/cad/mass-properties", json={"spec": closed})
                    measured = good.json().get("volume_mm3") if good.status_code == 200 else None
                    check(f"{name}: closed mass", good.status_code == 200 and measured is not None and
                          abs(measured - VOLUME) <= 1e-4,
                          status=good.status_code, volume_mm3=measured)
                    for fmt in ("stl", "step"):
                        bad = client.post("/cad/export", json={"spec": opened, "format": fmt})
                        good = client.post("/cad/export", json={"spec": closed, "format": fmt})
                        if fmt == "step" and actual == "mesh":
                            for label, response in (("open", bad), ("closed", good)):
                                detail = response.json().get("detail", {}) if response.status_code == 501 else {}
                                check(f"{name}: {label} step unavailable", response.status_code == 501 and
                                      detail.get("reason_code") == "exact_kernel_unavailable",
                                      status=response.status_code, reason=detail.get("reason_code"),
                                      note="501 precedes geometry validation; not a profile rejection")
                        else:
                            check(f"{name}: open {fmt} rejects", rejected(bad), status=bad.status_code,
                                  response=summary(bad))
                            if fmt == "stl":
                                valid, volume, faces = volume_mesh(good) if good.status_code == 200 else (False, None, None)
                                check(f"{name}: closed stl", good.status_code == 200 and valid and
                                      volume is not None and abs(volume - VOLUME) <= 0.04,
                                      status=good.status_code, is_volume=valid, volume_mm3=volume, triangles=faces,
                                      representation=good.headers.get("x-szm-geometry-representation"))
                            else:
                                # Independent low-level reader; no inference from the writer's headers.
                                valid, volume, solids = False, None, 0
                                if good.status_code == 200:
                                    from OCP.BRepCheck import BRepCheck_Analyzer
                                    from OCP.BRepGProp import BRepGProp
                                    from OCP.GProp import GProp_GProps
                                    from OCP.IFSelect import IFSelect_RetDone
                                    from OCP.STEPControl import STEPControl_Reader
                                    from OCP.TopAbs import TopAbs_SOLID
                                    from OCP.TopExp import TopExp_Explorer
                                    step = Path(root) / "control.step"
                                    step.write_bytes(good.content)
                                    reader = STEPControl_Reader()
                                    if reader.ReadFile(str(step)) == IFSelect_RetDone and reader.TransferRoots() > 0:
                                        shape = reader.OneShape()
                                        valid = not shape.IsNull() and BRepCheck_Analyzer(shape).IsValid()
                                        props = GProp_GProps()
                                        BRepGProp.VolumeProperties_s(shape, props)
                                        volume = props.Mass()
                                        explorer = TopExp_Explorer(shape, TopAbs_SOLID)
                                        while explorer.More():
                                            solids += 1
                                            explorer.Next()
                                check(f"{name}: closed step", good.status_code == 200 and valid and solids == 1 and
                                      volume is not None and abs(volume - VOLUME) <= 1e-5,
                                      status=good.status_code, valid_brep=valid, solids=solids, volume_mm3=volume)

                for path, payload in (
                    ("/cad/mass-properties", {"spec": BOWTIE}),
                    ("/cad/export", {"spec": BOWTIE, "format": "stl"}),
                    ("/cad/documents", {"name": "Invalid bowtie", "spec": BOWTIE}),
                ):
                    before = snap(root)
                    invalid = client.post(path, json=payload)
                    check(f"bowtie: {path} rejects", invalid.status_code == 422 and
                          "volume_mm3" not in invalid.text and "mass_kg" not in invalid.text and
                          snap(root) == before, status=invalid.status_code, unchanged=snap(root) == before,
                          response=summary(invalid))
                if actual == "exact":
                    invalid = client.post("/cad/export", json={"spec": BOWTIE, "format": "step"})
                    check("bowtie: step rejects", invalid.status_code == 422,
                          status=invalid.status_code, response=summary(invalid))

                good = client.post("/cad/documents", json={"name": "Closed", "spec": CLOSED})
                check("closed validated create", good.status_code == 201, status=good.status_code)
                if good.status_code != 201:
                    print(json.dumps({"failures": failures}))
                    return 1
                doc = good.json()
                url = f"/cad/documents/{doc['id']}"
                edited = client.put(url, json={"expected_revision": doc["revision"],
                                               "spec": dict(CLOSED, height=8)})
                check("closed validated update", edited.status_code == 200 and
                      edited.json().get("revision") == doc["revision"] + 1 and
                      edited.json().get("spec", {}).get("height") == 8,
                      status=edited.status_code, revision=edited.json().get("revision"))
                if edited.status_code != 200:
                    print(json.dumps({"failures": failures}))
                    return 1
                doc = edited.json()
                before = snap(root)
                bad = client.post("/cad/documents", json={"name": "Open", "spec": OPEN})
                check("open validated create rejects without write", rejected(bad) and snap(root) == before,
                      status=bad.status_code, unchanged=snap(root) == before, response=summary(bad))
                url = f"/cad/documents/{doc['id']}"
                bad = client.put(url, json={"expected_revision": doc["revision"], "spec": OPEN})
                check("open validated update rejects without write", rejected(bad) and snap(root) == before,
                      status=bad.status_code, unchanged=snap(root) == before, response=summary(bad))
                drawing = client.post("/cad/documents", json={"name": "Open drawing", "spec": OPEN,
                                                               "validate_geometry": False})
                check("unvalidated drawing stored", drawing.status_code == 201, status=drawing.status_code)
                if drawing.status_code == 201:
                    saved = drawing.json()
                    drawing_url = f"/cad/documents/{saved['id']}"
                    # A new store instance models reopening from disk.
                    main.DOCUMENT_STORE = DocumentStore(root)
                    reopened = client.get(drawing_url)
                    reopened_spec = reopened.json().get("spec", {}) if reopened.status_code == 200 else {}
                    check("unvalidated drawing reopened", reopened.status_code == 200 and
                          reopened_spec.get("closed") is False and reopened_spec.get("points") == POINTS,
                          status=reopened.status_code, closed=reopened_spec.get("closed"),
                          points=reopened_spec.get("points"))
                    before = snap(root)
                    measured = client.post(drawing_url + "/mass-properties", params={"expected_revision": saved["revision"]})
                    check("stored open drawing measurement rejects without write", rejected(measured) and snap(root) == before,
                          status=measured.status_code, unchanged=snap(root) == before, response=measured.text[:400])
                    before = snap(root)
                    extruded = client.post(drawing_url + "/extrusion", json={"expected_revision": saved["revision"], "thickness": 6})
                    check("stored open drawing extrusion rejects without write", rejected(extruded) and snap(root) == before,
                          status=extruded.status_code, unchanged=snap(root) == before, response=extruded.text[:400])
    print(json.dumps({"failures": failures, "result": "PASS" if not failures else "FAIL"}))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main_run())
