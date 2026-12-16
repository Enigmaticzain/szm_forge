#!/usr/bin/env python3
"""SZM Forge 1.014 — two-session revision-contract runner (evidence, not product code).

Derives a two-session feature edit sequence from
  tests/test_cad_document_persistence.py  (stale expected_revision, reapply,
                                            invalid cut, reopen, stamps)
  tests/test_plate_extrusion.py           (feature command, feature_id stability,
                                            validation-before-commit, reopen)
and executes it against the pinned heads in isolated worktrees, plus the
datum-deletion leg against the source branch (the product has no feature graph).

Modes (one cad_service import per process; run with the venv python):
  product  --worktree PATH --out PATH     sequence P1+P2+P3fail on PR #48 head
  source   --worktree PATH --out PATH     datum-deletion sequence S1 on PR #37 head
  control  --wt48 PATH --wt37 PATH --out-dir PATH
        orchestrates both legs + the failure probe; exit 0 iff every step's
        measured result matches its expectation

Kernel: run under LD_LIBRARY_PATH pointing at a libGL.so.1 stub (see report.md)
so STEP_CAPABLE=True; without it the kernel-gated steps are recorded as 501.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

PLATE_EXPECTED_MM3 = 36000.0 - math.pi * 4.5 ** 2 * 6  # 35618.296492589 mm^3

PLATE_37_PAYLOAD = {
    "kind": "plate",
    "extrusion": {"kind": "sketch", "points": [[0, 0], [100, 0], [100, 60], [0, 60]],
                  "height": 6.0},
    "history": {"extrusion_id": "pad-7", "features": [
        {"kind": "hole", "id": "bore-A", "inputs": ["pad-7", "mid-4"],
         "diameter_mm": 9.0, "extent": "through_all", "suppressed": False},
        {"kind": "center_datum", "id": "mid-4", "inputs": ["pad-7"]},
    ]},
}

SKETCH_48 = {"kind": "sketch", "points": [[0, 0], [100, 0], [100, 60], [0, 60]],
             "height": 6, "closed": True}
INVALID_CUT = {"kind": "boolean", "op": "cut",
               "a": {"kind": "box", "length": 10, "width": 10, "height": 10},
               "b": {"kind": "box", "length": 30, "width": 30, "height": 30}}


# --------------------------------------------------------------------------- #
# Snapshot helpers                                                             #
# --------------------------------------------------------------------------- #

def digest(store, document_id: str) -> str:
    return hashlib.sha256(store._path(document_id).read_bytes()).hexdigest()


def snap(store, document_id: str) -> dict:
    doc = store.get(document_id)
    spec = doc.get("spec", {})
    return {
        "revision": doc["revision"],
        "sha256": digest(store, document_id),
        "spec_kind": spec.get("kind"),
        "feature_id": spec.get("feature_id"),
        "sketch_ref": spec.get("sketch_ref"),
        "thickness": spec.get("thickness"),
        "derived_mesh": doc.get("derived_mesh", {}).get("state"),
        "derived_mesh_src": doc.get("derived_mesh", {}).get("source_revision"),
        "derived_results": doc.get("derived_results", {}).get("state"),
        "derived_results_src": doc.get("derived_results", {}).get("source_revision"),
        "derived_measurements": doc.get("derived_measurements", {}).get("state"),
        "derived_measurements_src": doc.get("derived_measurements", {}).get("source_revision"),
        "audit_len": len(doc.get("write_audit", [])),
        "audit_last": (doc.get("write_audit") or [None])[-1],
    }


class Recorder:
    """Collects steps; each step records expected vs measured and an ok flag."""

    def __init__(self) -> None:
        self.steps: list[dict] = []

    def add(self, step_id: str, session: str, title: str, request: dict,
            expected: dict, may_change: list[str], must_not_change: list[str],
            measured: dict, ok: bool) -> None:
        self.steps.append({
            "id": step_id, "session": session, "title": title,
            "request": request, "expected": expected,
            "changes": {"may_change": may_change, "must_not_change": must_not_change},
            "measured": measured, "ok": bool(ok),
        })

    def dump(self, path: Path, meta: dict) -> None:
        path.write_text(json.dumps({**meta, "steps": self.steps}, indent=2,
                                   default=str) + "\n")


def close(a, b, tol=1e-6) -> bool:
    return abs(float(a) - float(b)) <= tol


# --------------------------------------------------------------------------- #
# Product leg: PR #48 @ 86967f4b9  (P1 sequence, P2 reapply, P3 failure)       #
# --------------------------------------------------------------------------- #

def run_product(worktree: str, out: Path) -> int:
    sys.path.insert(0, str(Path(worktree).resolve()))
    from fastapi.testclient import TestClient

    from cad_service import main
    from cad_service.documents import DocumentStore

    root = Path(tempfile.mkdtemp(prefix="szm-1014-product-")) / "docs"
    main.DOCUMENT_STORE = DocumentStore(root)
    client = TestClient(main.app)
    rec = Recorder()
    all_ok = True

    def step(sid, session, title, request, expected, may, must_not, measured, ok):
        nonlocal all_ok
        rec.add(sid, session, title, request, expected, may, must_not, measured, ok)
        all_ok = all_ok and ok
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}")

    # --- P1.0 create -------------------------------------------------------
    r = client.post("/cad/documents", json={
        "name": "two-session-plate", "spec": SKETCH_48, "density_kg_m3": 7850.0})
    doc = r.json()
    doc_id = doc["id"]
    s0 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 201 and s0["revision"] == 1
          and s0["derived_mesh"] == "not_generated"
          and s0["derived_results"] == "not_measured")
    step("P1.0", "-", "create sketch document (both sessions open at rev 1)",
         {"method": "POST", "route": "/cad/documents", "body_spec": "sketch 100x60x6 closed"},
         {"status": 201, "revision": 1, "derived_mesh": "not_generated",
          "derived_results": "not_measured"},
         ["document_id minted", "file digest D1 written", "derived stamps initialised"],
         [], {k: s0[k] for k in ("revision", "derived_mesh", "derived_results",
                                 "sha256", "spec_kind")}, ok)

    # --- P1.1 A establishes the extrusion feature --------------------------
    before = s0
    r = client.post(f"/cad/documents/{doc_id}/extrusion",
                    json={"expected_revision": 1, "thickness": 6})
    body = r.json()
    s1 = snap(main.DOCUMENT_STORE, doc_id)
    feature_id = s1["feature_id"]
    props = body.get("properties", {})
    ok = (r.status_code == 200 and s1["revision"] == 2
          and s1["spec_kind"] == "extrusion"
          and s1["feature_id"] and s1["sketch_ref"] == {"document_id": doc_id, "revision": 1}
          and s1["derived_mesh"] == "invalidated_by_source_revision"
          and s1["derived_results"] == "invalidated_by_source_revision"
          and s1["audit_len"] == 2 and s1["sha256"] != before["sha256"]
          and close(props.get("volume_mm3", 0), 36000.0))
    step("P1.1", "A", "establish extrusion feature at base rev 1",
         {"method": "POST", "route": f"/cad/documents/{doc_id}/extrusion",
          "body": {"expected_revision": 1, "thickness": 6.0}},
         {"status": 200, "revision": 2, "volume_mm3": 36000.0,
          "feature_id": "minted", "sketch_ref.revision": 1,
          "derived": "invalidated_by_source_revision", "audit_len": 2},
         ["revision 1->2", "spec sketch->extrusion", "digest D1->D2",
          "feature_id minted", "audit +1", "derived stamps -> invalidated"],
         ["document_id", "created_at", "material/density",
          "sketch_ref.document_id", "sketch_ref.revision(=1)"],
         {"status": r.status_code, "revision": s1["revision"],
          "volume_mm3": props.get("volume_mm3"), "feature_id": feature_id,
          "sketch_ref": s1["sketch_ref"], "derived_mesh": s1["derived_mesh"],
          "derived_results": s1["derived_results"], "audit_len": s1["audit_len"],
          "digest_changed": s1["sha256"] != before["sha256"]}, ok)

    # --- P1.2 B stale expected_revision ------------------------------------
    before = s1
    r = client.post(f"/cad/documents/{doc_id}/extrusion",
                    json={"expected_revision": 1, "thickness": 8})
    detail = r.json().get("detail", {})
    s2 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 409 and isinstance(detail, str)
          and "stale document revision 1" in detail
          and "current revision is 2" in detail
          and s2 == before)
    step("P1.2", "B", "stale expected_revision=1 rejected, nothing written",
         {"method": "POST", "route": f"/cad/documents/{doc_id}/extrusion",
          "body": {"expected_revision": 1, "thickness": 8.0}},
         {"status": 409, "detail": "string: 'stale document revision 1; current revision is 2'",
          "digest": "unchanged (D2)",
          "revision": 2, "audit_len": 2},
         [], ["everything: digest, revision, spec, feature_id, stamps, audit"],
         {"status": r.status_code, "detail_type": type(detail).__name__,
          "detail": detail,
          "snapshot_unchanged": s2 == before}, ok)

    # --- P1.3 B invalid cut -------------------------------------------------
    before = s2
    r = client.put(f"/cad/documents/{doc_id}",
                   json={"expected_revision": 2, "spec": INVALID_CUT})
    detail = r.json().get("detail", {})
    s3 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 422 and detail.get("error") == "geometry_build_failed"
          and detail.get("current_revision") == 2
          and s3["sha256"] == before["sha256"] and s3["revision"] == 2
          and s3["spec_kind"] == "extrusion" and s3["audit_len"] == 2)
    step("P1.3", "B", "invalid cut (10^3 box cut by 30^3 box) rejected before write",
         {"method": "PUT", "route": f"/cad/documents/{doc_id}",
          "body": {"expected_revision": 2, "spec": "boolean cut 10mm box by 30mm box"}},
         {"status": 422, "error": "geometry_build_failed", "current_revision": 2,
          "digest": "unchanged (D2)", "revision": 2, "audit_len": 2},
         [], ["everything: digest, revision, spec, feature_id, stamps, audit"],
         {"status": r.status_code, "error": detail.get("error"),
          "current_revision": detail.get("current_revision"),
          "digest_unchanged": s3["sha256"] == before["sha256"],
          "revision": s3["revision"], "audit_len": s3["audit_len"]}, ok)

    # --- P1.4 B invalid profile (open) -------------------------------------
    before = s3
    bad_profile = {"kind": "extrusion", "feature_id": feature_id,
                   "sketch_ref": {"document_id": doc_id, "revision": 1},
                   "profile": dict(SKETCH_48, closed=False),
                   "thickness": 6.0, "direction": "positive", "suppressed": False}
    r = client.put(f"/cad/documents/{doc_id}",
                   json={"expected_revision": 2, "spec": bad_profile})
    s4 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 422 and s4["sha256"] == before["sha256"]
          and s4["revision"] == 2 and s4["spec_kind"] == "extrusion")
    step("P1.4", "B", "open-profile save rejected, last valid solid untouched",
         {"method": "PUT", "route": f"/cad/documents/{doc_id}",
          "body": {"expected_revision": 2, "spec": "extrusion with profile.closed=false"}},
         {"status": 422, "digest": "unchanged (D2)", "revision": 2},
         [], ["everything: digest, revision, spec, feature_id, stamps, audit"],
         {"status": r.status_code, "detail": str(r.json().get("detail"))[:80],
          "digest_unchanged": s4["sha256"] == before["sha256"],
          "revision": s4["revision"]}, ok)

    # --- P1.5 A valid feature edit -----------------------------------------
    before = s4
    r = client.post(f"/cad/documents/{doc_id}/extrusion",
                    json={"expected_revision": 2, "thickness": 8})
    body = r.json()
    props = body.get("properties", {})
    s5 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 200 and s5["revision"] == 3
          and s5["feature_id"] == feature_id
          and s5["sketch_ref"] == {"document_id": doc_id, "revision": 1}
          and s5["thickness"] == 8.0
          and s5["derived_mesh"] == "invalidated_by_source_revision"
          and s5["audit_len"] == 3 and s5["sha256"] != before["sha256"]
          and close(props.get("volume_mm3", 0), 48000.0))
    step("P1.5", "A", "valid feature edit 6->8 mm at base rev 2",
         {"method": "POST", "route": f"/cad/documents/{doc_id}/extrusion",
          "body": {"expected_revision": 2, "thickness": 8.0}},
         {"status": 200, "revision": 3, "volume_mm3": 48000.0,
          "feature_id": "unchanged", "sketch_ref": "unchanged",
          "derived": "invalidated_by_source_revision", "audit_len": 3},
         ["revision 2->3", "thickness 6->8 mm", "digest D2->D3", "audit +1",
          "derived stamps -> invalidated"],
         ["document_id", "feature_id", "sketch_ref", "created_at", "material/density"],
         {"status": r.status_code, "revision": s5["revision"],
          "volume_mm3": props.get("volume_mm3"), "feature_id": s5["feature_id"],
          "sketch_ref": s5["sketch_ref"], "thickness": s5["thickness"],
          "derived_mesh": s5["derived_mesh"], "audit_len": s5["audit_len"],
          "digest_changed": s5["sha256"] != before["sha256"]}, ok)

    # --- P1.6 B reloads and measures at rev 3 ------------------------------
    reloaded = client.get(f"/cad/documents/{doc_id}").json()
    before_rev = snap(main.DOCUMENT_STORE, doc_id)
    r = client.post(f"/cad/documents/{doc_id}/mass-properties?expected_revision=3")
    body = r.json()
    meas = body.get("measurement", {})
    s6 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (reloaded["revision"] == 3 and r.status_code == 200
          and body.get("source_revision") == 3
          and close(meas.get("volume_mm3", 0), 48000.0)
          and close(meas.get("mass_kg", 0), 48000.0 * 1e-9 * 7850.0, 1e-9)
          and s6["derived_results"] == "current" and s6["derived_results_src"] == 3
          and s6["revision"] == 3 and s6["feature_id"] == feature_id
          and r.headers.get("x-szm-source-revision") == "3")
    step("P1.6", "B", "reload rev 3, measure; stamp current@3 without bumping revision",
         {"method": "POST", "route": f"/cad/documents/{doc_id}/mass-properties?expected_revision=3"},
         {"status": 200, "source_revision": 3, "volume_mm3": 48000.0,
          "mass_kg": 0.3768, "derived_results": "current@3",
          "revision": "stays 3 (stamp write only)"},
         ["digest (derived_results stamp fields only)",
          "derived_results not invalidated->current@3"],
         ["revision", "spec", "feature_id", "sketch_ref", "write_audit", "material"],
         {"status": r.status_code, "source_revision": body.get("source_revision"),
          "volume_mm3": meas.get("volume_mm3"), "mass_kg": meas.get("mass_kg"),
          "derived_results": s6["derived_results"],
          "derived_results_src": s6["derived_results_src"],
          "revision": s6["revision"],
          "digest_changed": s6["sha256"] != before_rev["sha256"],
          "audit_len": s6["audit_len"]}, ok)

    # --- P1.7 B mesh stamp --------------------------------------------------
    before = s6
    r = client.post(f"/cad/documents/{doc_id}/mesh?expected_revision=3")
    s7 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 200 and r.headers.get("x-szm-source-revision") == "3"
          and s7["derived_mesh"] == "current" and s7["derived_mesh_src"] == 3
          and s7["revision"] == 3 and s7["sha256"] != before["sha256"]
          and (r.content[:5] == b"solid" or len(r.content) > 84))
    step("P1.7", "B", "mesh export stamps derived_mesh current@3",
         {"method": "POST", "route": f"/cad/documents/{doc_id}/mesh?expected_revision=3"},
         {"status": 200, "x-szm-source-revision": "3",
          "derived_mesh": "current@3", "revision": "stays 3"},
         ["digest (derived_mesh stamp fields only)", "derived_mesh -> current@3"],
         ["revision", "spec", "feature_id", "write_audit"],
         {"status": r.status_code,
          "source_revision": r.headers.get("x-szm-source-revision"),
          "derived_mesh": s7["derived_mesh"], "derived_mesh_src": s7["derived_mesh_src"],
          "revision": s7["revision"], "bytes": len(r.content),
          "digest_changed": s7["sha256"] != before["sha256"]}, ok)

    # --- P1.8 reopen --------------------------------------------------------
    main.DOCUMENT_STORE = DocumentStore(root)  # process restart, same directory
    s8 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (s8["revision"] == 3 and s8["feature_id"] == feature_id
          and s8["sketch_ref"] == {"document_id": doc_id, "revision": 1}
          and s8["derived_results"] == "current" and s8["derived_results_src"] == 3
          and s8["derived_mesh"] == "current" and s8["derived_mesh_src"] == 3
          and s8["sha256"] == s7["sha256"])
    step("P1.8", "-", "reopen: fresh store over the same directory",
         {"method": "GET", "route": f"/cad/documents/{doc_id} (new DocumentStore)"},
         {"revision": 3, "feature_id": "survives", "sketch_ref": "survives",
          "derived stamps": "current@3 survive",
          "digest": "byte-identical (no rewrite)"},
         [], ["everything: read must not rewrite a v3 record"],
         {"revision": s8["revision"], "feature_id": s8["feature_id"],
          "sketch_ref": s8["sketch_ref"], "derived_mesh": s8["derived_mesh"],
          "derived_results": s8["derived_results"],
          "digest_unchanged": s8["sha256"] == s7["sha256"]}, ok)

    # --- P1.9 stale expected_revision after reopen -------------------------
    before = s8
    r = client.post(f"/cad/documents/{doc_id}/extrusion",
                    json={"expected_revision": 2, "thickness": 10})
    detail = r.json().get("detail", {})
    s9 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 409 and isinstance(detail, str)
          and "current revision is 3" in detail and s9 == before)
    step("P1.9", "B", "stale expected_revision=2 still rejected after reopen",
         {"method": "POST", "route": f"/cad/documents/{doc_id}/extrusion",
          "body": {"expected_revision": 2, "thickness": 10.0}},
         {"status": 409, "detail": "string naming current revision 3",
          "digest": "unchanged", "revision": 3},
         [], ["everything"],
         {"status": r.status_code, "detail_type": type(detail).__name__,
          "detail": detail,
          "snapshot_unchanged": s9 == before}, ok)

    # --- P2.0 B stale PUT: structured conflict payload -----------------------
    current_spec = client.get(f"/cad/documents/{doc_id}").json()["spec"]
    before = s9
    r = client.put(f"/cad/documents/{doc_id}",
                   json={"expected_revision": 2, "spec": current_spec})
    detail = r.json().get("detail", {})
    s9b = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 409 and isinstance(detail, dict)
          and detail.get("error") == "revision_conflict"
          and detail.get("expected_revision") == 2 and detail.get("current_revision") == 3
          and "reload" in detail.get("next_actions", {})
          and "reapply" in detail.get("next_actions", {})
          and s9b == before)
    step("P2.0", "B", "stale PUT reports the structured conflict payload",
         {"method": "PUT", "route": f"/cad/documents/{doc_id}",
          "body": {"expected_revision": 2, "spec": "current extrusion spec"}},
         {"status": 409, "detail": {"error": "revision_conflict", "expected": 2,
                                    "current": 3,
                                    "next_actions": ["reload", "reapply"]},
          "digest": "unchanged", "revision": 3},
         [], ["everything: digest, revision, spec, feature_id, stamps, audit"],
         {"status": r.status_code, "detail_type": type(detail).__name__,
          "error": detail.get("error") if isinstance(detail, dict) else None,
          "expected_revision": detail.get("expected_revision") if isinstance(detail, dict) else None,
          "current_revision": detail.get("current_revision") if isinstance(detail, dict) else None,
          "next_actions": sorted(detail.get("next_actions", {})) if isinstance(detail, dict) else None,
          "snapshot_unchanged": s9b == before}, ok)

    # --- P2.1 B explicit reapply -------------------------------------------
    before = s9
    reapplied_spec = {"kind": "extrusion", "feature_id": feature_id,
                      "sketch_ref": {"document_id": doc_id, "revision": 1},
                      "profile": SKETCH_48, "thickness": 10.0,
                      "direction": "positive", "suppressed": False}
    r = client.put(f"/cad/documents/{doc_id}",
                   json={"expected_revision": 2, "spec": reapplied_spec,
                         "on_conflict": "reapply"})
    s10 = snap(main.DOCUMENT_STORE, doc_id)
    audit = s10["audit_last"] or {}
    ok = (r.status_code == 200 and s10["revision"] == 4
          and r.headers.get("x-szm-conflict-override") == "true"
          and s10["feature_id"] == feature_id and s10["thickness"] == 10.0
          and audit.get("strategy") == "reapply" and audit.get("base_revision") == 2
          and audit.get("applied_revision") == 4 and audit.get("superseded_revision") == 3
          and s10["derived_results"] == "invalidated_by_source_revision"
          and s10["sha256"] != before["sha256"])
    step("P2.1", "B", "explicit reapply overwrites rev 3 and is audited",
         {"method": "PUT", "route": f"/cad/documents/{doc_id}",
          "body": {"expected_revision": 2, "spec": "extrusion thickness 10",
                   "on_conflict": "reapply"}},
         {"status": 200, "revision": 4, "x-szm-conflict-override": "true",
          "audit": {"strategy": "reapply", "base_revision": 2,
                    "superseded_revision": 3, "applied_revision": 4},
          "derived": "invalidated_by_source_revision"},
         ["revision 3->4", "thickness 8->10 mm", "digest D3->D4", "audit +1",
          "derived stamps -> invalidated"],
         ["document_id", "feature_id", "sketch_ref", "created_at"],
         {"status": r.status_code, "revision": s10["revision"],
          "conflict_override": r.headers.get("x-szm-conflict-override"),
          "feature_id": s10["feature_id"], "thickness": s10["thickness"],
          "audit_last": audit, "derived_results": s10["derived_results"]}, ok)

    # --- P2.2 measure after reapply + final reopen --------------------------
    r = client.post(f"/cad/documents/{doc_id}/mass-properties?expected_revision=4")
    meas = r.json().get("measurement", {})
    main.DOCUMENT_STORE = DocumentStore(root)
    s11 = snap(main.DOCUMENT_STORE, doc_id)
    audit = s11["audit_last"] or {}
    ok = (r.status_code == 200 and close(meas.get("volume_mm3", 0), 60000.0)
          and s11["revision"] == 4 and s11["thickness"] == 10.0
          and audit.get("strategy") == "reapply"
          and s11["derived_results"] == "current" and s11["derived_results_src"] == 4)
    step("P2.2", "A", "measure reapplied rev 4; audit and stamp survive reopen",
         {"method": "POST", "route": f"/cad/documents/{doc_id}/mass-properties?expected_revision=4",
          "then": "fresh DocumentStore over the same directory"},
         {"status": 200, "volume_mm3": 60000.0, "revision_after_reopen": 4,
          "audit strategy=reapply survives": True, "derived_results": "current@4"},
         ["derived_results -> current@4"],
         ["revision", "spec", "feature_id", "audit content"],
         {"status": r.status_code, "volume_mm3": meas.get("volume_mm3"),
          "revision_after_reopen": s11["revision"],
          "audit_last": audit, "derived_results": s11["derived_results"],
          "derived_results_src": s11["derived_results_src"]}, ok)

    # --- P3 datum payload is not representable on the product ---------------
    r = client.post("/cad/documents",
                    json={"name": "datum-plate", "spec": PLATE_37_PAYLOAD,
                          "density_kg_m3": 7850.0})
    files_now = sorted(p.name for p in root.glob("*.json"))
    ok = (r.status_code == 422
          and files_now == [f"{doc_id}.json"])
    step("P3.1", "-", "MEANINGFUL FAILURE: PlateSpec+datum payload rejected by product",
         {"method": "POST", "route": "/cad/documents",
          "body": "plate payload with center_datum history (PR #37)"},
         {"status": 422, "rejection": "kind plate not in #48 Spec union",
          "files": "no new document file written"},
         [], ["document set (no file added)", "existing document untouched"],
         {"status": r.status_code,
          "error_count": len(r.json().get("detail", [])) if isinstance(r.json().get("detail"), list) else None,
          "files_after": files_now}, ok)

    out.parent.mkdir(parents=True, exist_ok=True)
    rec.dump(out, {
        "job": "1.014", "leg": "product",
        "review_input": {"pr": 48, "sha": "86967f4b900bfefca1635a841a4810d6dd13e23f"},
        "source_tests": ["tests/test_cad_document_persistence.py",
                         "tests/test_plate_extrusion.py"],
        "document_id": doc_id, "feature_id": feature_id,
        "kernel_step_capable": bool(main.STEP_CAPABLE),
        "steps_ok": all_ok,
    })
    print(f"product leg: {'ALL OK' if all_ok else 'FAILURES'} -> {out}")
    return 0 if all_ok else 1


# --------------------------------------------------------------------------- #
# Source leg: PR #37 @ a9474cdcc  (S1 datum deletion + two-session)            #
# --------------------------------------------------------------------------- #

def run_source(worktree: str, out: Path) -> int:
    sys.path.insert(0, str(Path(worktree).resolve()))
    from fastapi.testclient import TestClient

    from cad_service import main
    from cad_service.documents import DocumentStore

    root = Path(tempfile.mkdtemp(prefix="szm-1014-source-")) / "docs"
    main.DOCUMENT_STORE = DocumentStore(root)
    client = TestClient(main.app)
    rec = Recorder()
    all_ok = True

    def step(sid, session, title, request, expected, may, must_not, measured, ok):
        nonlocal all_ok
        rec.add(sid, session, title, request, expected, may, must_not, measured, ok)
        all_ok = all_ok and ok
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}")

    def plate_without_datum() -> dict:
        payload = json.loads(json.dumps(PLATE_37_PAYLOAD))
        payload["history"]["features"] = [
            f for f in payload["history"]["features"] if f["kind"] != "center_datum"]
        return payload

    # --- S1.0 create plate with datum ---------------------------------------
    r = client.post("/cad/documents", json={
        "name": "datum-plate", "spec": PLATE_37_PAYLOAD, "density_kg_m3": 7850.0})
    doc = r.json()
    doc_id = doc["id"]
    report0 = doc.get("feature_report", {})
    s0 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 201 and s0["revision"] == 1
          and report0.get("needs_repair") is False
          and [f["id"] for f in report0.get("features", [])] == ["pad-7", "mid-4", "bore-A"]
          and s0["derived_measurements"] == "not_generated")
    step("S1.0", "-", "create plate document: datum + hole graph ready",
         {"method": "POST", "route": "/cad/documents",
          "body": "plate 100x60x6 with center_datum mid-4 and hole bore-A"},
         {"status": 201, "revision": 1, "feature_report": "ready (pad-7, mid-4, bore-A)",
          "derived_measurements": "not_generated"},
         ["document_id minted", "file digest E1 written"],
         [], {"status": r.status_code, "revision": s0["revision"],
              "report": report0, "derived_measurements": s0["derived_measurements"]}, ok)

    # --- S1.1 A measures at rev 1 -------------------------------------------
    r = client.post(f"/cad/documents/{doc_id}/mass-properties?expected_revision=1")
    body = r.json()
    bore = body.get("bore") or {}
    s1 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 200
          and close(body.get("volume_mm3", 0), PLATE_EXPECTED_MM3)
          and s1["derived_measurements"] == "current" and s1["derived_measurements_src"] == 1
          and s1["revision"] == 1
          and close(bore.get("diameter_mm", 0), 9.0)
          and all(close(a, b) for a, b in zip(bore.get("center_mm", [0] * 3), [50, 30, 3]))
          and bore.get("face_ref") == "bore-A/wall")
    step("S1.1", "A", "measure exact bore at rev 1 (OCCT)",
         {"method": "POST",
          "route": f"/cad/documents/{doc_id}/mass-properties?expected_revision=1"},
         {"status": 200, "volume_mm3": round(PLATE_EXPECTED_MM3, 6),
          "bore": {"diameter_mm": 9.0, "center_mm": [50, 30, 3],
                   "face_ref": "bore-A/wall"},
          "derived_measurements": "current@1", "revision": 1},
         ["digest (stamp fields)", "derived_measurements -> current@1"],
         ["revision", "spec", "feature ids", "write_audit"],
         {"status": r.status_code, "volume_mm3": body.get("volume_mm3"),
          "bore": bore, "derived_measurements": s1["derived_measurements"],
          "derived_measurements_src": s1["derived_measurements_src"],
          "revision": s1["revision"]}, ok)

    # --- S1.2 B deletes the supporting datum (competing edit at base 1) -----
    before = s1
    r = client.put(f"/cad/documents/{doc_id}",
                   json={"expected_revision": 1, "spec": plate_without_datum()})
    body = r.json()
    report = body.get("feature_report", {})
    hole_row = next((f for f in report.get("features", []) if f["id"] == "bore-A"), {})
    s2 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 200 and s2["revision"] == 2
          and report.get("needs_repair") is True
          and hole_row.get("status") == "needs_repair"
          and hole_row.get("blocked_by") == ["mid-4"]
          and s2["derived_measurements"] == "invalidated_by_source_revision"
          and s2["derived_mesh"] == "invalidated_by_source_revision"
          and s2["sha256"] != before["sha256"])
    step("S1.2", "B", "datum deletion: history saved, hole flagged for repair",
         {"method": "PUT", "route": f"/cad/documents/{doc_id}",
          "body": {"expected_revision": 1, "spec": "plate history without center_datum"}},
         {"status": 200, "revision": 2,
          "feature_report": "needs_repair; bore-A blocked_by [mid-4]",
          "derived stamps": "invalidated_by_source_revision"},
         ["revision 1->2", "digest E2->E3 (spec history)",
          "feature_report ready->needs_repair", "derived stamps -> invalidated"],
         ["document_id", "feature ids (pad-7, bore-A authored ids)",
          "hole diameter/extent", "material"],
         {"status": r.status_code, "revision": s2["revision"],
          "needs_repair": report.get("needs_repair"), "hole_row": hole_row,
          "derived_measurements": s2["derived_measurements"],
          "derived_mesh": s2["derived_mesh"],
          "digest_changed": s2["sha256"] != before["sha256"]}, ok)

    # --- S1.3 A stale expected_revision on product route --------------------
    before = s2
    r = client.post(f"/cad/documents/{doc_id}/mass-properties?expected_revision=1")
    s3 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 409 and s3 == before)
    step("S1.3", "A", "stale expected_revision=1 on measurement route after B's edit",
         {"method": "POST",
          "route": f"/cad/documents/{doc_id}/mass-properties?expected_revision=1"},
         {"status": 409, "digest": "unchanged", "revision": 2},
         [], ["everything"],
         {"status": r.status_code, "detail": str(r.json().get("detail"))[:90],
          "snapshot_unchanged": s3 == before}, ok)

    # --- S1.4 products blocked until repaired --------------------------------
    before = s3
    results = {}
    for product in ("mass-properties", "mesh"):
        r = client.post(f"/cad/documents/{doc_id}/{product}?expected_revision=2")
        results[product] = (r.status_code, r.json().get("detail"))
    s4 = snap(main.DOCUMENT_STORE, doc_id)
    detail = results["mass-properties"][1] or {}
    ok = (results["mass-properties"][0] == 422 and results["mesh"][0] == 422
          and isinstance(detail, dict) and detail.get("code") == "missing_feature_reference"
          and detail.get("needs_repair") is True
          and s4["sha256"] == before["sha256"] and s4["revision"] == 2)
    step("S1.4", "B", "invalid state blocks every product until repaired",
         {"method": "POST",
          "route": f"/cad/documents/{doc_id}/mass-properties?expected_revision=2 "
                   "and .../mesh?expected_revision=2"},
         {"status": 422, "routes": "mass-properties and mesh",
          "code": "missing_feature_reference",
          "digest": "unchanged", "revision": 2, "stamps": "not written"},
         [], ["everything: digest, revision, spec, stamps"],
         {"mass_properties_status": results["mass-properties"][0],
          "mesh_status": results["mesh"][0],
          "detail_code": detail.get("code") if isinstance(detail, dict) else None,
          "digest_unchanged": s4["sha256"] == before["sha256"],
          "revision": s4["revision"]}, ok)

    # --- S1.5 B repairs by restoring the datum -------------------------------
    before = s4
    r = client.put(f"/cad/documents/{doc_id}",
                   json={"expected_revision": 2, "spec": PLATE_37_PAYLOAD})
    body = r.json()
    report = body.get("feature_report", {})
    s5 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 200 and s5["revision"] == 3
          and report.get("needs_repair") is False
          and s5["derived_measurements"] == "invalidated_by_source_revision")
    step("S1.5", "B", "repair: datum restored, graph ready again",
         {"method": "PUT", "route": f"/cad/documents/{doc_id}",
          "body": {"expected_revision": 2, "spec": "full plate history"}},
         {"status": 200, "revision": 3, "feature_report": "ready",
          "derived stamps": "invalidated_by_source_revision"},
         ["revision 2->3", "digest E3->E4", "feature_report needs_repair->ready",
          "derived stamps -> invalidated"],
         ["document_id", "feature ids (pad-7, mid-4, bore-A identical)",
          "hole diameter", "material"],
         {"status": r.status_code, "revision": s5["revision"],
          "needs_repair": report.get("needs_repair"),
          "ids": [f.get("id") for f in report.get("features", [])],
          "derived_measurements": s5["derived_measurements"]}, ok)

    # --- S1.6 reopen ----------------------------------------------------------
    main.DOCUMENT_STORE = DocumentStore(root)
    doc = client.get(f"/cad/documents/{doc_id}").json()
    report = doc.get("feature_report", {})
    s6 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (doc["revision"] == 3 and report.get("needs_repair") is False
          and [f["id"] for f in report.get("features", [])] == ["pad-7", "mid-4", "bore-A"]
          and s6["sha256"] == s5["sha256"])
    step("S1.6", "-", "reopen: repair and stable ids survive a fresh store",
         {"method": "GET", "route": f"/cad/documents/{doc_id} (new DocumentStore)"},
         {"revision": 3, "feature_report": "ready",
          "ids": ["pad-7", "mid-4", "bore-A"], "digest": "byte-identical"},
         [], ["everything: read must not rewrite"],
         {"revision": doc["revision"], "ids": [f.get("id") for f in report.get("features", [])],
          "needs_repair": report.get("needs_repair"),
          "digest_unchanged": s6["sha256"] == s5["sha256"]}, ok)

    # --- S1.7 A measures after reopen: geometry identical to S1.1 ------------
    r = client.post(f"/cad/documents/{doc_id}/mass-properties?expected_revision=3")
    body = r.json()
    bore = body.get("bore") or {}
    s7 = snap(main.DOCUMENT_STORE, doc_id)
    ok = (r.status_code == 200
          and close(body.get("volume_mm3", 0), PLATE_EXPECTED_MM3)
          and close(bore.get("diameter_mm", 0), 9.0)
          and all(close(a, b) for a, b in zip(bore.get("center_mm", [0] * 3), [50, 30, 3]))
          and s7["derived_measurements"] == "current"
          and s7["derived_measurements_src"] == 3)
    step("S1.7", "A", "post-reopen measurement equals pre-deletion measurement",
         {"method": "POST",
          "route": f"/cad/documents/{doc_id}/mass-properties?expected_revision=3"},
         {"status": 200, "volume_mm3": round(PLATE_EXPECTED_MM3, 6),
          "bore": "identical to S1.1", "derived_measurements": "current@3"},
         ["digest (stamp fields)", "derived_measurements -> current@3"],
         ["revision", "spec", "feature ids", "volume", "bore position"],
         {"status": r.status_code, "volume_mm3": body.get("volume_mm3"),
          "bore": bore, "derived_measurements": s7["derived_measurements"],
          "derived_measurements_src": s7["derived_measurements_src"]}, ok)

    out.parent.mkdir(parents=True, exist_ok=True)
    rec.dump(out, {
        "job": "1.014", "leg": "source-datum",
        "review_input": {"pr": 37, "sha": "a9474cdccfae583483ab2ee634cef691738fd8b6",
                         "role": "source branch: only executable datum-deletion form"},
        "source_tests": ["tests/test_cad_plate_hole.py (datum deletion + repair)"],
        "document_id": doc_id,
        "kernel_step_capable": bool(main.STEP_CAPABLE),
        "expected_plate_volume_mm3": PLATE_EXPECTED_MM3,
        "steps_ok": all_ok,
    })
    print(f"source leg: {'ALL OK' if all_ok else 'FAILURES'} -> {out}")
    return 0 if all_ok else 1


# --------------------------------------------------------------------------- #
# Control orchestrator                                                         #
# --------------------------------------------------------------------------- #

def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def control(wt48: str, wt37: str, out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    results: list[tuple[str, bool, str]] = []

    code_p, out_p = _run([sys.executable, __file__, "product",
                          "--worktree", wt48, "--out", str(out_dir / "product_steps.json")])
    results.append(("P1+P2+P3 two-session product sequence", code_p == 0,
                    out_p.splitlines()[-1] if out_p else ""))
    code_s, out_s = _run([sys.executable, __file__, "source",
                          "--worktree", wt37, "--out", str(out_dir / "source_steps.json")])
    results.append(("S1 datum-deletion source sequence", code_s == 0,
                    out_s.splitlines()[-1] if out_s else ""))

    # Kernel control: STEP_CAPABLE must be true under the documented stub.
    code_k, out_k = _run([sys.executable, "-c",
                          "import sys; sys.path.insert(0, sys.argv[1]);"
                          "from cad_service import main;"
                          "print(int(bool(main.STEP_CAPABLE)))", wt48])
    results.append(("exact kernel gate active (STEP_CAPABLE=1)",
                    code_k == 0 and out_k.strip().endswith("1"), out_k.strip()[-20:]))

    width = max(len(n) for n, _, _ in results)
    failed = 0
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name.ljust(width)}  {detail}")
        failed += 0 if ok else 1
    print(f"\n{len(results) - failed}/{len(results)} control groups met")
    (out_dir / "control_summary.json").write_text(json.dumps(
        [{"name": n, "ok": o, "detail": d} for n, o, d in results], indent=2) + "\n")
    return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)

    p = sub.add_parser("product")
    p.add_argument("--worktree", required=True)
    p.add_argument("--out", required=True)

    p = sub.add_parser("source")
    p.add_argument("--worktree", required=True)
    p.add_argument("--out", required=True)

    p = sub.add_parser("control")
    p.add_argument("--wt48", required=True)
    p.add_argument("--wt37", required=True)
    p.add_argument("--out-dir", required=True)

    args = parser.parse_args()
    if args.mode == "product":
        return run_product(args.worktree, Path(args.out))
    if args.mode == "source":
        return run_source(args.worktree, Path(args.out))
    return control(args.wt48, args.wt37, Path(args.out_dir))


if __name__ == "__main__":
    raise SystemExit(main())
