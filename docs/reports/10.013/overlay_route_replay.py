"""10.013 overlay replay — exercise the proposed route hook end to end.

The hook is ``docs/reports/10.013/route-hook.diff`` applied to
``cad_service/main.py`` (a shared file outside this job's scope). Run this
script only while the diff is applied, then revert:

    git apply docs/reports/10.013/route-hook.diff
    python3 -B docs/reports/10.013/overlay_route_replay.py [out.json]
    git apply -R docs/reports/10.013/route-hook.diff

It drives the real ``POST /cad/assembly-clash`` route with the TestClient,
including the saved-document revision flow, mate-rule rejection and a
reopen-in-a-fresh-process repeat, and writes a JSON receipt.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore

REPO_ROOT = Path(__file__).resolve().parents[3]

results: list[dict] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    results.append({"name": name, "pass": bool(condition), "detail": detail})
    print(("PASS " if condition else "FAIL ") + name + (f" :: {detail}" if detail else ""))


def two_cubes(spacing: float) -> dict:
    return {
        "kind": "assembly",
        "items": [
            {"id": "cube-a", "label": "cube-a",
             "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}},
            {"id": "cube-b", "label": "cube-b", "x": spacing,
             "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}},
        ],
    }


def only_row(payload: dict) -> dict:
    rows = payload["clashes"] or payload["contacts"] or payload["near_contacts"]
    assert len(rows) == 1, payload
    return rows[0]


def main_body() -> int:
    client = TestClient(main.app)
    print(f"kernel={main.KERNEL} step_capable={main.STEP_CAPABLE}")

    with tempfile.TemporaryDirectory(prefix="szm-10013-store-") as store_dir:
        store = DocumentStore(store_dir)
        with patch.object(main, "DOCUMENT_STORE", store):
            # --- cube sweep through the live route -----------------------
            for spacing, state in ((10.5, "separated"), (10.0, "touching"),
                                   (9.5, "intersecting")):
                response = client.post("/cad/assembly-clash", json={
                    "spec": two_cubes(spacing), "tolerance_mm": 0.01,
                })
                check(f"route spacing {spacing} -> {state}",
                      response.status_code == 200, response.text[:200])
                if response.status_code != 200:
                    continue
                payload = response.json()
                row = only_row(payload)
                check(f"route spacing {spacing} state",
                      row["classification"] == state,
                      json.dumps({k: row.get(k) for k in
                                  ("classification", "distance_mm",
                                   "overlap_volume_mm3")}))
                check(f"route spacing {spacing} retains pair IDs",
                      row["occurrence_id_i"] == "cube-a"
                      and row["occurrence_id_j"] == "cube-b")
                check(f"route spacing {spacing} units+tolerance+representation",
                      row["units"] == {"length": "mm", "volume": "mm³"}
                      and row["tolerance_mm"] == 0.01
                      and row["geometry_representation"]
                      in ("opencascade_brep", "triangulated_solid"),
                      row["geometry_representation"])
            gap = only_row(client.post("/cad/assembly-clash", json={
                "spec": two_cubes(10.5), "tolerance_mm": 0.01}).json())
            check("route gap is 0.5 mm",
                  abs(gap.get("clearance_mm", -1) - 0.5) < 1e-4,
                  str(gap.get("clearance_mm")))
            overlap = only_row(client.post("/cad/assembly-clash", json={
                "spec": two_cubes(9.5), "tolerance_mm": 0.01}).json())
            check("route overlap is 50 mm³",
                  abs(overlap.get("overlap_volume_mm3", -1) - 50.0) < 1e-3,
                  str(overlap.get("overlap_volume_mm3")))

            # --- same pair after rotation --------------------------------
            rotated_spec = two_cubes(9.5)
            rotated_spec["items"][1]["rz"] = 90.0  # cube-invariant rotation
            rotated = only_row(client.post("/cad/assembly-clash", json={
                "spec": rotated_spec}).json())
            check("route rotated cube pair still intersects 50 mm³",
                  rotated["classification"] == "intersecting"
                  and abs(rotated["overlap_volume_mm3"] - 50.0) < 1e-3,
                  str(rotated.get("overlap_volume_mm3")))

            # --- saved document + revision flow --------------------------
            created = client.post("/cad/documents", json={
                "name": "contact-assembly", "spec": two_cubes(9.5)})
            check("route saves assembly document", created.status_code == 201,
                  created.text[:200])
            if created.status_code == 201:
                document = created.json()
                stale = client.post("/cad/assembly-clash", json={
                    "document_id": document["id"], "expected_revision": 2})
                check("route rejects stale revision with 409",
                      stale.status_code == 409, stale.text[:200])
                missing = client.post("/cad/assembly-clash", json={
                    "document_id": document["id"]})
                check("route requires expected_revision with 422",
                      missing.status_code == 422, missing.text[:200])
                by_doc = client.post("/cad/assembly-clash", json={
                    "document_id": document["id"], "expected_revision": 1})
                check("route classifies saved assembly at revision 1",
                      by_doc.status_code == 200
                      and by_doc.json()["revision"] == 1
                      and only_row(by_doc.json())["classification"] == "intersecting",
                      by_doc.text[:200])

                # Reopen the store in a FRESH process and repeat the check.
                replay = subprocess.run(
                    [sys.executable, "-B", str(Path(__file__).with_name(
                        "overlay_reopen_process.py")), store_dir,
                     document["id"]],
                    capture_output=True, text=True, cwd=str(REPO_ROOT),
                    timeout=300,
                )
                check("route reopen in another process repeats the verdict",
                      replay.returncode == 0
                      and "reopened_intersecting_50" in replay.stdout,
                      (replay.stdout + replay.stderr)[-400:])

            # --- mate rules ----------------------------------------------
            mate_spec = two_cubes(10.0)
            mate_spec["mate_rules"] = [{"occurrence_a": "cube-a",
                                        "occurrence_b": "cube-b"}]
            mate = client.post("/cad/assembly-clash", json={"spec": mate_spec})
            check("route mate rule moves touching pair to exclusions",
                  mate.status_code == 200
                  and mate.json()["contacts"] == []
                  and len(mate.json()["mate_exclusions"]) == 1,
                  mate.text[:200])
            bad_mate = client.post("/cad/assembly-clash", json={
                "spec": {**two_cubes(10.0),
                         "mate_rules": [{"occurrence_a": "cube-a",
                                         "occurrence_b": "ghost"}]}})
            check("route rejects unknown mate occurrence with 422",
                  bad_mate.status_code == 422, bad_mate.text[:200])
            intersecting_with_mate = two_cubes(9.5)
            intersecting_with_mate["mate_rules"] = [
                {"occurrence_a": "cube-a", "occurrence_b": "cube-b"}]
            still = client.post("/cad/assembly-clash",
                                json={"spec": intersecting_with_mate})
            check("route mate rule never hides interference",
                  still.status_code == 200
                  and still.json()["clash_count"] == 1
                  and still.json()["mate_exclusions"] == [],
                  still.text[:200])

    failed = [r for r in results if not r["pass"]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else None
    code = main_body()
    if out:
        Path(out).write_text(json.dumps(
            {"step_capable": main.STEP_CAPABLE, "kernel": main.KERNEL,
             "results": results}, indent=2), encoding="utf-8")
        print(f"receipt: {out}")
    sys.exit(code)
