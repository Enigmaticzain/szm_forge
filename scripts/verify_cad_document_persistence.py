#!/usr/bin/env python3
"""Independent live check for CAD document persistence (Assignment 010).

Runs against a real CAD service over HTTP, not the in-process test client.

Three phases so a reviewer can restart the service between them and prove the
state came from disk:

    # 1. service (separate terminal)
    .venv/bin/uvicorn cad_service.main:app --host 127.0.0.1 --port 8010

    # 2. two-session conflict, first editor's 6 -> 8 mm change
    python3 scripts/verify_cad_document_persistence.py --phase write

    # 3. restart the service, then confirm the change survived
    python3 scripts/verify_cad_document_persistence.py \\
        --phase verify --document-id <id> --expect-revision 2 --expect-height 8

    # 4. optional explicit reapply with its write-audit record
    python3 scripts/verify_cad_document_persistence.py --phase reapply --document-id <id>

Standard library only. Exit status 0 means every checked expectation held.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from typing import Any, Optional

PLATE_6MM = {"kind": "box", "length": 60, "width": 40, "height": 6}
PLATE_8MM = {"kind": "box", "length": 60, "width": 40, "height": 8}
PLATE_9MM = {"kind": "box", "length": 60, "width": 40, "height": 9}
PLATE_10MM = {"kind": "box", "length": 60, "width": 40, "height": 10}
PLATE_FACE_MM2 = 60 * 40
MATERIAL_ID = "MAT-STEEL-STRUCT"
DENSITY = 7850.0

FAILURES: list[str] = []
CHECKS = 0


def check(label: str, condition: bool, detail: Any = "") -> None:
    global CHECKS
    CHECKS += 1
    if condition:
        print(f"PASS  {label}")
        return
    FAILURES.append(label)
    print(f"FAIL  {label}  {detail}")


def call(method: str, url: str, body: Optional[dict] = None) -> tuple[int, Any, dict[str, str]]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        request.add_header("content-type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
            headers = {key.lower(): value for key, value in response.headers.items()}
            try:
                return response.status, json.loads(raw), headers
            except json.JSONDecodeError:
                return response.status, raw, headers
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        headers = {key.lower(): value for key, value in exc.headers.items()}
        try:
            return exc.code, json.loads(raw), headers
        except json.JSONDecodeError:
            return exc.code, raw, headers


def detail_of(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict) and isinstance(payload.get("detail"), dict):
        return payload["detail"]
    return {}


def phase_write(base: str) -> int:
    status, health, _ = call("GET", f"{base}/cad/health")
    check("service answers /cad/health", status == 200, status)
    print(f"      kernel={health.get('kernel') if isinstance(health, dict) else '?'}")

    status, plate, _ = call(
        "POST",
        f"{base}/cad/documents",
        {"name": "bolted-plate", "spec": PLATE_6MM, "material_id": MATERIAL_ID, "density_kg_m3": DENSITY},
    )
    check("create the 6 mm plate fixture", status == 201 and plate["revision"] == 1, (status, plate))
    check("plate spec is 60 x 40 x 6 mm", plate["spec"] == PLATE_6MM, plate["spec"])
    document_id = plate["id"]

    # Session A changes 6 mm -> 8 mm on the revision it opened.
    status, saved, headers = call(
        "PUT", f"{base}/cad/documents/{document_id}", {"expected_revision": 1, "spec": PLATE_8MM}
    )
    check("session A saves 6 -> 8 mm", status == 200 and saved["revision"] == 2, (status, saved))
    check("derived mesh invalidated by the edit", saved["derived_mesh"]["state"] == "invalidated_by_source_revision")
    check("derived measurements invalidated by the edit", saved["derived_results"]["state"] == "invalidated_by_source_revision")

    # Session B still holds revision 1.
    status, conflict, _ = call(
        "PUT", f"{base}/cad/documents/{document_id}", {"expected_revision": 1, "spec": PLATE_10MM}
    )
    body = detail_of(conflict)
    check("session B gets HTTP 409", status == 409, status)
    check("conflict names the expected revision", body.get("expected_revision") == 1, body)
    check("conflict names the current revision", body.get("current_revision") == 2, body)
    check("conflict offers reload and reapply", set(body.get("next_actions", {})) == {"reload", "reapply"}, body)

    status, stored, headers = call("GET", f"{base}/cad/documents/{document_id}")
    check("stale write did not change the stored spec", stored["spec"] == PLATE_8MM, stored.get("spec"))
    check("stored revision is still 2", stored["revision"] == 2, stored.get("revision"))
    check("document revision header echoes the store", headers.get("x-szm-document-revision") == "2", headers)

    probe_status, probe, _ = call("GET", f"{base}/cad/documents/{document_id}/revision")
    check("revision probe reports 2", probe_status == 200 and probe.get("revision") == 2, probe)

    measure_status, measured, measure_headers = call(
        "POST", f"{base}/cad/documents/{document_id}/mass-properties?expected_revision=2"
    )
    check("measure the 8 mm revision", measure_status == 200, (measure_status, measured))
    volume = measured.get("measurement", {}).get("volume_mm3")
    check(
        f"8 mm plate volume is {PLATE_FACE_MM2 * 8} mm^3",
        volume is not None and abs(volume - PLATE_FACE_MM2 * 8) < 0.5,
        volume,
    )
    check("measurement stamp is derived, not authority", measure_headers.get("x-szm-measurement-authority") == "derived")
    check("measurement record is current at revision 2", measured.get("derived_results", {}).get("state") == "current")

    stale_status, _, _ = call("POST", f"{base}/cad/documents/{document_id}/mass-properties?expected_revision=1")
    check("measuring a stale revision is refused", stale_status == 409, stale_status)

    print(f"\nDOCUMENT_ID={document_id}")
    print("REVISION=2 HEIGHT=8")
    return 0


def phase_verify(base: str, document_id: str, expect_revision: int, expect_height: float) -> int:
    status, stored, headers = call("GET", f"{base}/cad/documents/{document_id}")
    check("saved document reopens after the restart", status == 200, (status, stored))
    check(f"revision survived the restart as {expect_revision}", stored.get("revision") == expect_revision, stored.get("revision"))
    check(f"plate height survived the restart as {expect_height} mm", stored.get("spec", {}).get("height") == expect_height, stored.get("spec"))
    check("material identity survived the restart", stored.get("material_id") == MATERIAL_ID, stored.get("material_id"))
    check("density survived the restart", stored.get("density_kg_m3") == DENSITY, stored.get("density_kg_m3"))
    check("document revision header matches", headers.get("x-szm-document-revision") == str(expect_revision), headers)
    print(f"      derived_mesh={stored.get('derived_mesh')}")
    print(f"      derived_results={stored.get('derived_results')}")

    measure_status, measured, _ = call(
        "POST", f"{base}/cad/documents/{document_id}/mass-properties?expected_revision={expect_revision}"
    )
    expected_volume = PLATE_FACE_MM2 * expect_height
    volume = measured.get("measurement", {}).get("volume_mm3") if measure_status == 200 else None
    check("re-measure the recovered revision", measure_status == 200, (measure_status, measured))
    check(f"recovered volume is {expected_volume} mm^3", volume is not None and abs(volume - expected_volume) < 0.5, volume)
    return 0


def phase_reapply(base: str, document_id: str) -> int:
    status, stored, _ = call("GET", f"{base}/cad/documents/{document_id}")
    base_revision = stored["revision"]

    status, moved, _ = call(
        "PUT", f"{base}/cad/documents/{document_id}", {"expected_revision": base_revision, "spec": PLATE_9MM}
    )
    check("another session moves the document first", status == 200, (status, moved))
    moved_revision = moved["revision"]

    status, conflict, _ = call(
        "PUT", f"{base}/cad/documents/{document_id}", {"expected_revision": base_revision, "spec": PLATE_10MM}
    )
    check("a stale save still conflicts", status == 409, status)

    status, reapplied, headers = call(
        "PUT",
        f"{base}/cad/documents/{document_id}",
        {"expected_revision": base_revision, "spec": PLATE_10MM, "on_conflict": "reapply"},
    )
    check("explicit reapply is accepted", status == 200, (status, reapplied))
    check("reapply advanced the revision", reapplied.get("revision") == moved_revision + 1, reapplied.get("revision"))
    check("reapply wrote the local definition", reapplied.get("spec") == PLATE_10MM, reapplied.get("spec"))
    check("override is reported in the headers", headers.get("x-szm-conflict-override") == "true", headers)
    audit = (reapplied.get("write_audit") or [{}])[-1]
    check("write audit records the reapply strategy", audit.get("strategy") == "reapply", audit)
    check("write audit records the discarded revision", audit.get("superseded_revision") == moved_revision, audit)
    print(f"\nDOCUMENT_ID={document_id}")
    print(f"REVISION={reapplied['revision']} HEIGHT=10")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://127.0.0.1:8010")
    parser.add_argument("--phase", choices=("write", "verify", "reapply"), default="write")
    parser.add_argument("--document-id", default="")
    parser.add_argument("--expect-revision", type=int, default=0)
    parser.add_argument("--expect-height", type=float, default=0.0)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    if args.phase == "write":
        phase_write(base)
    elif args.phase == "verify":
        if not args.document_id or not args.expect_revision or not args.expect_height:
            parser.error("--phase verify needs --document-id, --expect-revision and --expect-height")
        phase_verify(base, args.document_id, args.expect_revision, args.expect_height)
    else:
        if not args.document_id:
            parser.error("--phase reapply needs --document-id")
        phase_reapply(base, args.document_id)

    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("failed checks:")
        for failure in FAILURES:
            print(f"  - {failure}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
