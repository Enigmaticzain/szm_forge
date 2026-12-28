#!/usr/bin/env python3
"""11.004 clean-state pattern replay with independent measurement.

Report-only evidence for assignment 11.004 (Replay pattern positions and
fastener quantities) on the issued Set 11 source
``6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd``.  The script edits no product
files: every measurement is taken through the public cad_service API in a
temporary document directory, and the expected values are recomputed here
from first principles (not by calling product placement helpers).

Run from the issued product worktree (any clean checkout of the base):

    PYTHONPATH="$PWD" LD_LIBRARY_PATH="$PWD/.glstub${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
      .venv-cad/bin/python docs/reports/11.004/replay_pattern.py \
        --expect-sha 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd

Exit code 0 means every required check passed and every deliberate failing
control failed as expected.  Observed values are written next to this file
under ``evidence/replay_observed.json`` (override with ``--evidence``).

The reopen check runs in a second OS process so the document is read back
from disk by a fresh interpreter, not from in-process state.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

TOL_POS_MM = 1e-9      # placement agreement, millimetres
TOL_ANG_DEG = 1e-9     # angular agreement, degrees
TOL_RIM_MM = 1e-5      # bore-rim centre agreement, millimetres
MIN_RIM_POINTS = 32    # rim sample count required by the 10.001 workflow


# --------------------------------------------------------------------------
# independent reference model (no product imports)
# --------------------------------------------------------------------------
def linear_positions(x0: float, y0: float, pitch: float, count: int) -> list[tuple[float, float]]:
    """Anchor occurrence 1 at (x0, y0) and step by pitch along +X."""
    return [(x0 + i * pitch, y0) for i in range(count)]


def polar_positions(cx: float, cy: float, radius: float, count: int) -> list[tuple[float, float]]:
    """Occurrence k at start angle 0 + 360*k/count degrees about (cx, cy)."""
    out = []
    for k in range(count):
        ang = math.radians(360.0 * k / count)
        out.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang)))
    return out


def angle_step_deg(points: list[tuple[float, float]], center: tuple[float, float]) -> list[float]:
    """Signed turn angle (degrees) between consecutive radius vectors."""
    steps = []
    for i in range(len(points)):
        a = points[i]
        b = points[(i + 1) % len(points)]
        v = (a[0] - center[0], a[1] - center[1])
        w = (b[0] - center[0], b[1] - center[1])
        cross = v[0] * w[1] - v[1] * w[0]
        dot = v[0] * w[0] + v[1] * w[1]
        steps.append(math.degrees(math.atan2(cross, dot)))
    return steps


def close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def positions_close(observed: list[tuple[float, float]],
                    expected: list[tuple[float, float]],
                    tol: float = TOL_POS_MM) -> bool:
    if len(observed) != len(expected):
        return False
    return all(close(o[0], e[0], tol) and close(o[1], e[1], tol)
               for o, e in zip(observed, expected))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Ledger:
    """Ordered record of required checks and deliberate failing controls."""

    def __init__(self) -> None:
        self.checks: list[dict] = []
        self.controls: list[dict] = []
        self.trace: list[dict] = []

    def check(self, name: str, expected: str, observed: str, ok: bool) -> bool:
        self.checks.append({
            "name": name, "expected": expected, "observed": observed,
            "result": "pass" if ok else "fail",
        })
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {observed}")
        return ok

    def control(self, name: str, wrong_assertion: str, holds: bool,
                observed: str) -> bool:
        # The assertion is deliberately wrong; it must NOT hold, proving the
        # measurement discriminates between a working and a broken product.
        failed_as_expected = not holds
        self.controls.append({
            "name": name, "deliberately_wrong_assertion": wrong_assertion,
            "observed": observed, "assertion_held": holds,
            "result": "pass" if failed_as_expected else "fail",
        })
        print(f"  [{'CONTROL-OK' if failed_as_expected else 'CONTROL-BROKEN'}] "
              f"{name}: {wrong_assertion} -> held={holds}")
        return failed_as_expected

    @property
    def ok(self) -> bool:
        return (all(c["result"] == "pass" for c in self.checks)
                and all(c["result"] == "pass" for c in self.controls))


def http(call, label: str, ledger: Ledger) -> object:
    response = call()
    ledger.trace.append({
        "step": label,
        "status": response.status_code,
        "body": _summarise(response),
    })
    return response


def _summarise(response) -> object:
    try:
        data = response.json()
    except Exception:  # noqa: BLE001 - binary mesh bodies are not JSON
        return f"<{len(getattr(response, 'content', b''))} bytes>"
    return data


# --------------------------------------------------------------------------
# phase B: reopen in a fresh process
# --------------------------------------------------------------------------
def phase_b(args: argparse.Namespace) -> int:
    from fastapi.testclient import TestClient
    from cad_service import main

    snapshot = json.loads(Path(args.snapshot).read_text())
    main.DOCUMENT_STORE = main.DocumentStore(args.store)
    client = TestClient(main.app)
    result: dict = {"pid": os.getpid(), "phase_a_pid": args.phase_a_pid,
                    "distinct_process": os.getpid() != args.phase_a_pid}
    doc = client.get(f"/cad/documents/{snapshot['document_id']}")
    result["get_status"] = doc.status_code
    document = doc.json()
    result["revision"] = document.get("revision")
    result["spec_matches_original"] = document.get("spec") == snapshot["original_spec"]
    source = {"document_id": snapshot["document_id"],
              "expected_revision": snapshot["expect_revision"]}
    report_response = client.post("/cad/assembly-report", json=source)
    result["report_status"] = report_response.status_code
    report = report_response.json()
    items = report.get("items", [])
    result["occurrence_ids"] = [i.get("occurrence_id") for i in items]
    result["fastener_quantity"] = _fastener_quantity(report)
    result["fastener_positions"] = _fastener_positions(report)
    expected = snapshot["expect_report"]
    result["ids_match_rev1"] = result["occurrence_ids"] == expected["occurrence_ids"]
    result["quantity_match_rev1"] = result["fastener_quantity"] == expected["fastener_quantity"]
    result["positions_match_rev1"] = positions_close(
        [tuple(p) for p in result["fastener_positions"]],
        [tuple(p) for p in expected["fastener_positions"]])
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n")
    return 0 if all((result["distinct_process"], result["get_status"] == 200,
                    result["spec_matches_original"], result["ids_match_rev1"],
                    result["quantity_match_rev1"], result["positions_match_rev1"])) else 1


def _fastener_quantity(report: dict) -> int | None:
    for row in report.get("bom", []):
        if row.get("spec_kind") == "fastener":
            return row.get("quantity")
    return None


def _fastener_positions(report: dict) -> list[tuple[float, float]]:
    out = []
    for item in report.get("items", []):
        if item.get("occurrence_id") == "plate":
            continue
        matrix = item["world_matrix"]
        out.append((matrix[0][3], matrix[1][3]))
    return out


# --------------------------------------------------------------------------
# phase A: the replay itself
# --------------------------------------------------------------------------
def phase_a(args: argparse.Namespace) -> int:
    from fastapi.testclient import TestClient
    from cad_service import main

    ledger = Ledger()
    script_dir = Path(__file__).resolve().parent
    evidence_path = Path(args.evidence) if args.evidence else (
        script_dir / "evidence" / "replay_observed.json")

    # -- 0. issued source and input verification --------------------------
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=False).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                           text=True, check=False).stdout.strip()
    ledger.check(
        "issued-source",
        f"product worktree HEAD == {args.expect_sha} with a clean tree",
        f"HEAD={head}; git status --porcelain={dirty!r}",
        head == args.expect_sha and dirty == "")

    plate_path = Path(args.plate)
    spec = json.loads(plate_path.read_text())
    mount = spec["mounting"]
    ledger.check(
        "input-10.001-fixture",
        "input 10.001 plate.json: mounting pitch_mm=40, count=2, diameter_mm=6, "
        "definition_id=mount on one 120x80x8 box",
        f"{plate_path}: mounting={json.dumps(mount, sort_keys=True)}; "
        f"items={[i['id'] for i in spec['items']]}",
        mount == {"definition_id": "mount", "pitch_mm": 40, "count": 2,
                  "diameter_mm": 6}
        and spec["items"][0]["spec"] == {"kind": "box", "length": 120,
                                         "width": 80, "height": 8})

    original_spec = json.loads(json.dumps(spec))  # deep copy for later comparison

    # -- clean-state fixture in a temporary document directory -------------
    store_dir = Path(tempfile.mkdtemp(prefix="szm-11004-store-"))
    main.DOCUMENT_STORE = main.DocumentStore(store_dir)
    client = TestClient(main.app)

    capabilities = client.get("/cad/capabilities")
    ledger.trace.append({"step": "GET /cad/capabilities", "status": capabilities.status_code,
                         "body": capabilities.json()})

    created = http(lambda: client.post("/cad/documents",
                                       json={"name": "11.004-pattern", "spec": spec}),
                   "POST /cad/documents (clean state)", ledger)
    ledger.check("create-document", "document created at schema_version 3 / revision 1",
                 f"status={created.status_code} schema_version="
                 f"{created.json().get('schema_version')} revision={created.json().get('revision')}",
                 created.status_code == 201 and created.json()["schema_version"] == 3
                 and created.json()["revision"] == 1)
    doc_id = created.json()["id"]
    spec_at_create = created.json()["spec"]  # plate.json after schema normalization
    url = f"/cad/documents/{doc_id}"
    store_file = store_dir / f"{doc_id}.json"

    def report_at(revision: int, label: str) -> dict:
        response = http(lambda: client.post("/cad/assembly-report",
                                            json={"document_id": doc_id,
                                                  "expected_revision": revision}),
                        f"POST /cad/assembly-report @{label}", ledger)
        assert response.status_code == 200, response.text
        return response.json()

    def put_spec(revision: int, next_spec: dict, label: str):
        response = http(lambda: client.put(url, json={"expected_revision": revision,
                                                      "spec": next_spec}),
                        f"PUT /cad/documents {label}", ledger)
        return response

    # -- 1. two occurrences (linear, pitch 40) -----------------------------
    rev1 = report_at(1, "rev1 two occurrences")
    ids1 = [i["occurrence_id"] for i in rev1["items"]]
    qty1 = _fastener_quantity(rev1)
    pos1 = _fastener_positions(rev1)
    expect1 = linear_positions(-20.0, 0.0, 40.0, 2)
    ledger.check("two-occurrence-quantity-ids",
                 "fastener quantity == 2; occurrence IDs == [plate, mount#1, mount#2]",
                 f"quantity={qty1}; ids={ids1}", qty1 == 2
                 and ids1 == ["plate", "mount#1", "mount#2"])
    ledger.check("two-occurrence-positions",
                 f"independent linear model {expect1} within {TOL_POS_MM} mm",
                 f"observed={pos1}", positions_close(pos1, expect1))
    ledger.control(
        "two-occurrence-wrong-model",
        "positions_close(OBS_POS1, [(-20.0, 0.0), (20.5, 0.0)])",
        positions_close(pos1, [(-20.0, 0.0), (20.5, 0.0)]),
        f"observed={pos1}")

    # derived-result invalidation, as in the 10.001 workflow
    recompute = http(lambda: client.post(f"{url}/derived/recompute",
                                         json={"kind": "envelope", "result_id": "bbox"}),
                     "POST derived/recompute @rev1", ledger)
    ledger.check("derived-envelope-recompute",
                 "envelope recompute succeeds at rev1",
                 f"status={recompute.status_code}", recompute.status_code in (200, 201))

    # -- 2. four occurrences (polar bolt circle, 90 degrees apart) ---------
    polar_spec = json.loads(json.dumps(original_spec))
    polar_spec["mounting"] = {"definition_id": "mount", "mode": "polar", "count": 4,
                              "pitch_mm": 40, "radius_mm": 20, "x": 5, "y": 4,
                              "diameter_mm": 8, "suppressed": []}
    response = put_spec(1, polar_spec, "rev2 four polar occurrences")
    ledger.check("polar-put-accepted",
                 "polar count=4 mounting edit accepted at revision 1",
                 f"status={response.status_code} revision={response.json().get('revision')}",
                 response.status_code == 200 and response.json()["revision"] == 2)
    rev2 = report_at(2, "rev2 four occurrences")
    ids2 = [i["occurrence_id"] for i in rev2["items"]]
    qty2 = _fastener_quantity(rev2)
    pos2 = _fastener_positions(rev2)
    expect2 = polar_positions(5.0, 4.0, 20.0, 4)
    ledger.check("four-occurrence-quantity-ids",
                 "fastener quantity == 4; occurrence IDs == [plate, mount#1..mount#4]",
                 f"quantity={qty2}; ids={ids2}", qty2 == 4
                 and ids2 == ["plate", "mount#1", "mount#2", "mount#3", "mount#4"])
    ledger.check("four-occurrence-positions",
                 f"independent polar model {expect2} within {TOL_POS_MM} mm",
                 f"observed={pos2}", positions_close(pos2, expect2))
    steps = angle_step_deg(pos2, (5.0, 4.0))
    ledger.check(
        "four-occurrence-90-degree-spacing",
        f"consecutive radius-vector turn angles all == 90 deg within {TOL_ANG_DEG} deg",
        f"turn angles={[round(s, 15) for s in steps]}",
        all(close(s, 90.0, TOL_ANG_DEG) for s in steps))
    radii = [math.hypot(p[0] - 5.0, p[1] - 4.0) for p in pos2]
    ledger.check("four-occurrence-bolt-circle-radius",
                 f"every occurrence lies on radius 20 mm within {TOL_POS_MM} mm",
                 f"radii={radii}", all(close(r, 20.0, TOL_POS_MM) for r in radii))
    ledger.control(
        "four-occurrence-wrong-angle",
        "all(close(s, 89.0, 1e-9) for s in ANGLES)",
        all(close(s, 89.0, TOL_ANG_DEG) for s in steps),
        f"turn angles={steps}")

    # bore rims: every fastener must sit on its drilled hole (input 10.005 theme)
    mesh = http(lambda: client.post(f"{url}/mesh?expected_revision=2"),
                "POST mesh @rev2", ledger)
    rim_ok, rim_detail = _rim_check(mesh.content, expect2, radius=(8 + 1) / 2, plate_half=4.0)
    ledger.check("polar-fasteners-sit-on-drilled-holes",
                 f"each of 4 bore rims has >={MIN_RIM_POINTS} points centred on the "
                 f"fastener axis within {TOL_RIM_MM} mm on both plate faces",
                 rim_detail, rim_ok)

    # -- 3. pitch edit 40 mm -> 45 mm (single variable vs the clean state) -
    pitch_spec = json.loads(json.dumps(original_spec))
    pitch_spec["mounting"]["pitch_mm"] = 45
    response = put_spec(2, pitch_spec, "rev3 pitch 40->45")
    ledger.check("pitch-edit-put-accepted",
                 "pitch_mm 40 -> 45 edit accepted at revision 2",
                 f"status={response.status_code} revision={response.json().get('revision')}",
                 response.status_code == 200 and response.json()["revision"] == 3)
    rev3 = report_at(3, "rev3 pitch 45")
    ids3 = [i["occurrence_id"] for i in rev3["items"]]
    qty3 = _fastener_quantity(rev3)
    pos3 = _fastener_positions(rev3)
    expect3 = linear_positions(-20.0, 0.0, 45.0, 2)
    spacing1 = pos1[1][0] - pos1[0][0]
    spacing3 = pos3[1][0] - pos3[0][0]
    ledger.check(
        "pitch-40-becomes-45",
        f"spacing {spacing1} -> 45 mm within {TOL_POS_MM} mm; occurrence 1 stays at "
        f"(-20, 0); occurrence 2 moves +5 mm; quantity stays 2; IDs unchanged",
        f"spacing_before={spacing1} spacing_after={spacing3} "
        f"pos_before={pos1} pos_after={pos3} quantity={qty3} ids={ids3}",
        close(spacing3, 45.0, TOL_POS_MM) and close(spacing1, 40.0, TOL_POS_MM)
        and positions_close(pos3, expect3) and qty3 == 2
        and ids3 == ["plate", "mount#1", "mount#2"])
    derived = http(lambda: client.get(f"{url}/derived"), "GET derived @rev3", ledger)
    ledger.check("derived-invalidated-by-pitch-edit",
                 "derived results report recompute_required after the pitch edit",
                 f"recompute_required={derived.json().get('recompute_required')}",
                 derived.json().get("recompute_required") is True)
    ledger.control(
        "pitch-edit-wrong-spacing",
        "close(SPACING3, 40.0, 1e-9)",
        close(spacing3, 40.0, TOL_POS_MM),
        f"spacing_after={spacing3}")
    ledger.control(
        "pitch-edit-wrong-centered-model",
        "positions_close(OBS_POS3, [(-22.5, 0.0), (22.5, 0.0)])",
        positions_close(pos3, [(-22.5, 0.0), (22.5, 0.0)]),
        f"observed={pos3} (a centred model would predict [(-22.5, 0.0), (22.5, 0.0)])")

    # -- 4. suppress one instance ------------------------------------------
    suppress_spec = json.loads(json.dumps(pitch_spec))
    suppress_spec["mounting"]["suppressed"] = [2]
    response = put_spec(3, suppress_spec, "rev4 suppress instance 2")
    ledger.check("suppress-put-accepted",
                 "suppression of instance 2 accepted at revision 3",
                 f"status={response.status_code} revision={response.json().get('revision')}",
                 response.status_code == 200 and response.json()["revision"] == 4)
    rev4 = report_at(4, "rev4 one fastener left")
    ids4 = [i["occurrence_id"] for i in rev4["items"]]
    qty4 = _fastener_quantity(rev4)
    pos4 = _fastener_positions(rev4)
    ledger.check(
        "suppression-quantity-one-stable-ids",
         "after suppressing instance 2: fastener quantity == 1, remaining occurrence "
         "is the stable first ID mount#1 at (-20, 0), source definition_id stays "
         "'mount', plate occurrence unchanged",
         f"quantity={qty4}; ids={ids4}; positions={pos4}; "
         f"source_definition={suppress_spec['mounting']['definition_id']}",
         qty4 == 1 and ids4 == ["plate", "mount#1"]
         and positions_close(pos4, [(-20.0, 0.0)])
         and rev4["items"][0]["occurrence_id"] == "plate")
    ledger.control(
        "suppression-wrong-quantity",
        "QTY4 == 2",
        qty4 == 2,
        f"quantity_after_suppression={qty4}")

    # suppression must remove the second bore from the saved geometry
    mesh4 = http(lambda: client.post(f"{url}/mesh?expected_revision=4"),
                 "POST mesh @rev4", ledger)
    rim4_ok, rim4_detail = _rim_check(mesh4.content, [(-20.0, 0.0)], radius=3.5,
                                      plate_half=4.0, absent=[(25.0, 0.0)])
    ledger.check("suppressed-instance-has-no-bore",
                 "exactly the single active bore is present and no rim exists at the "
                 "suppressed position (25, 0) within "
                 f"{TOL_RIM_MM} mm",
                 rim4_detail, rim4_ok)

    # -- 5. undo: restore the original source definition -------------------
    response = put_spec(4, original_spec, "rev5 undo to original spec")
    ledger.check("undo-put-accepted",
                 "restoring the original spec accepted at revision 4",
                 f"status={response.status_code} revision={response.json().get('revision')}",
                 response.status_code == 200 and response.json()["revision"] == 5)
    restored_spec = response.json().get("spec")
    authored_fields_preserved = (
        all(restored_spec["mounting"].get(k) == v for k, v in original_spec["mounting"].items())
        and restored_spec["items"][0]["id"] == original_spec["items"][0]["id"]
        and restored_spec["items"][0]["label"] == original_spec["items"][0]["label"]
        and restored_spec["items"][0]["spec"] == original_spec["items"][0]["spec"])
    ledger.check("undo-preserves-source-definition",
                 "undo restores the source definition: stored spec deep-equals the "
                 "spec held at document creation (plate.json after schema "
                 "normalisation) and every authored plate.json field "
                 "(mounting count/definition_id/diameter_mm/pitch_mm, item "
                 "id/label/spec) is preserved unchanged",
                 f"equal_to_create_spec={restored_spec == spec_at_create}; "
                 f"authored_fields_preserved={authored_fields_preserved}",
                 restored_spec == spec_at_create and authored_fields_preserved)
    rev5 = report_at(5, "rev5 after undo")
    ids5 = [i["occurrence_id"] for i in rev5["items"]]
    qty5 = _fastener_quantity(rev5)
    pos5 = _fastener_positions(rev5)
    ledger.check("undo-preserves-occurrence-identity",
                 "after undo: quantity 2, IDs [plate, mount#1, mount#2], positions "
                 f"identical to the clean-state snapshot within {TOL_POS_MM} mm",
                 f"quantity={qty5}; ids={ids5}; positions={pos5}",
                 qty5 == 2 and ids5 == ids1 and positions_close(pos5, pos1))

    # -- 6. deliberately invalid cases must leave the last good state ------
    good_hash = sha256_file(store_file)
    good_document = client.get(url).json()

    invalid_suppressed = json.loads(json.dumps(original_spec))
    invalid_suppressed["mounting"]["suppressed"] = [3]  # count is 2
    response = put_spec(5, invalid_suppressed, "negative: suppressed=[3] with count=2")
    ledger.check("negative-out-of-range-suppression-rejected",
                 "PUT with suppressed index outside the pattern is rejected (422)",
                 f"status={response.status_code} detail={response.json().get('detail')!r}",
                 response.status_code == 422)

    invalid_pitch = json.loads(json.dumps(original_spec))
    invalid_pitch["mounting"]["pitch_mm"] = 2  # holes would collide
    response = put_spec(5, invalid_pitch, "negative: pitch_mm=2 collision")
    ledger.check("negative-colliding-pitch-rejected",
                 "PUT with colliding hole pitch is rejected (422)",
                 f"status={response.status_code} detail={response.json().get('detail')!r}",
                 response.status_code == 422)

    stateless = http(lambda: client.post("/cad/assembly-report",
                                         json={"spec": invalid_suppressed}),
                     "negative: report on invalid spec", ledger)
    ledger.check("negative-stateless-report-rejected",
                 "stateless assembly-report with an invalid mounting spec is rejected (422)",
                 f"status={stateless.status_code} detail="
                 f"{stateless.json().get('detail')!r}",
                 stateless.status_code == 422)

    after_document = client.get(url).json()
    after_hash = sha256_file(store_file)
    after_report = report_at(5, "rev5 after negatives")
    ledger.check(
        "negative-retains-last-good-state",
        "after every rejected write: stored bytes sha256 unchanged, revision still 5, "
        "spec unchanged, assembly-report identical to the pre-failure snapshot",
        f"sha256_before={good_hash[:16]}... sha256_after={after_hash[:16]}... "
        f"revision={after_document.get('revision')} spec_equal="
        f"{after_document.get('spec') == spec_at_create} "
        f"ids_equal={[i['occurrence_id'] for i in after_report['items']] == ids5} "
        f"quantity={_fastener_quantity(after_report)}",
        good_hash == after_hash and after_document == good_document
        and after_document.get("revision") == 5
        and after_document.get("spec") == spec_at_create
        and [i["occurrence_id"] for i in after_report["items"]] == ids5
        and _fastener_quantity(after_report) == qty5)

    # -- 7. reopen in a second OS process ----------------------------------
    snapshot = {
        "document_id": doc_id,
        "expect_revision": 5,
        "original_spec": spec_at_create,
        "expect_report": {"occurrence_ids": ids1, "fastener_quantity": qty1,
                          "fastener_positions": [list(p) for p in pos1]},
    }
    snap_file = Path(tempfile.mkdtemp(prefix="szm-11004-snap-")) / "snapshot.json"
    snap_file.write_text(json.dumps(snapshot))
    out_file = snap_file.parent / "reopen.json"
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--phase-b",
         "--store", str(store_dir), "--snapshot", str(snap_file),
         "--out", str(out_file), "--phase-a-pid", str(os.getpid())],
        capture_output=True, text=True, check=False)
    reopen = json.loads(out_file.read_text()) if out_file.exists() else {
        "error": (proc.stderr or proc.stdout)[-2000:]}
    ledger.trace.append({"step": "phase B reopen (second OS process)",
                         "status": proc.returncode, "body": reopen})
    ledger.check(
        "reopen-preserves-source-and-occurrence-identity",
        "fresh process reopens the saved document: revision 5, spec deep-equals the "
        "original source definition, occurrence IDs/quantity/positions identical to "
        "the clean-state snapshot within "
        f"{TOL_POS_MM} mm",
        f"pid={reopen.get('pid')} (phase A pid {os.getpid()}, distinct="
        f"{reopen.get('distinct_process')}); revision={reopen.get('revision')}; "
        f"spec_matches_original={reopen.get('spec_matches_original')}; "
        f"ids={reopen.get('occurrence_ids')}; quantity={reopen.get('fastener_quantity')}; "
        f"ids_match_rev1={reopen.get('ids_match_rev1')} "
        f"quantity_match_rev1={reopen.get('quantity_match_rev1')} "
        f"positions_match_rev1={reopen.get('positions_match_rev1')}",
        proc.returncode == 0 and reopen.get("distinct_process") is True
        and reopen.get("spec_matches_original") is True
        and reopen.get("ids_match_rev1") is True
        and reopen.get("quantity_match_rev1") is True
        and reopen.get("positions_match_rev1") is True)

    # -- evidence ------------------------------------------------------------
    import importlib.metadata as md
    environment = {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "packages": {name: _version(name) for name in
                     ("fastapi", "pydantic", "numpy", "trimesh", "cadquery",
                      "manifold3d", "shapely", "pytest")},
        "product_git_head": head,
        "expect_sha": args.expect_sha,
        "product_tree_dirty": bool(dirty),
        "testclient_pid": os.getpid(),
    }
    evidence = {
        "task": "11.004",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "environment": environment,
        "fixture": {"plate_path": str(plate_path), "spec_as_authored": original_spec,
                    "spec_at_create": spec_at_create},
        "measurements": {
            "rev1_two_occurrences": {"quantity": qty1, "ids": ids1,
                                     "positions_mm": [list(p) for p in pos1],
                                     "expected_mm": [list(p) for p in expect1]},
            "rev2_four_polar": {"quantity": qty2, "ids": ids2,
                                "positions_mm": [list(p) for p in pos2],
                                "expected_mm": [list(p) for p in expect2],
                                "turn_angles_deg": steps, "radii_mm": radii},
            "rev3_pitch_45": {"quantity": qty3, "ids": ids3,
                              "positions_mm": [list(p) for p in pos3],
                              "expected_mm": [list(p) for p in expect3],
                              "spacing_before_mm": spacing1,
                              "spacing_after_mm": spacing3},
            "rev4_suppressed": {"quantity": qty4, "ids": ids4,
                                "positions_mm": [list(p) for p in pos4]},
            "rev5_undo": {"quantity": qty5, "ids": ids5,
                          "positions_mm": [list(p) for p in pos5]},
            "negatives": {"store_sha256_before": good_hash,
                          "store_sha256_after": after_hash,
                          "revision_after": after_document.get("revision")},
        },
        "reopen": reopen,
        "checks": ledger.checks,
        "deliberate_failing_controls": ledger.controls,
        "trace": ledger.trace,
        "summary": {"checks": len(ledger.checks),
                    "passed": sum(c["result"] == "pass" for c in ledger.checks),
                    "failed": sum(c["result"] == "fail" for c in ledger.checks),
                    "controls": len(ledger.controls),
                    "controls_passed": sum(c["result"] == "pass" for c in ledger.controls),
                    "all_ok": ledger.ok},
    }
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n")
    print(f"\n{evidence['summary']['passed']}/{evidence['summary']['checks']} checks, "
          f"{evidence['summary']['controls_passed']}/{evidence['summary']['controls']} "
          f"deliberate controls behaved as expected")
    print(f"evidence: {evidence_path}")
    return 0 if ledger.ok else 1


def _version(name: str) -> str | None:
    import importlib.metadata as md
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


def _rim_check(stl_bytes: bytes, centers: list[tuple[float, float]], *,
               radius: float, plate_half: float,
               absent: list[tuple[float, float]] | None = None) -> tuple[bool, str]:
    """Independently read the saved STL and locate every bore rim.

    Mirrors the 10.001 workflow (largest connected shell is the plate; both
    faces must carry a full rim centred on each expected hole axis) without
    reusing product report matrices.
    """
    import numpy as np
    import trimesh
    mesh = trimesh.load_mesh(io.BytesIO(stl_bytes), file_type="stl")
    body = max(mesh.split(), key=lambda shell: shell.volume)
    notes = []
    ok = True
    for center in centers:
        face_ok = True
        for z in (-plate_half, plate_half):
            face = body.vertices[np.isclose(body.vertices[:, 2], z), :2]
            distances = np.linalg.norm(face - np.asarray(center), axis=1)
            rim = face[np.isclose(distances, radius, atol=TOL_RIM_MM, rtol=0)]
            if len(rim) < MIN_RIM_POINTS:
                face_ok = False
                notes.append(f"z={z} center={center} rim_points={len(rim)}")
                continue
            rim_centre = (rim.min(axis=0) + rim.max(axis=0)) / 2
            if not (close(float(rim_centre[0]), center[0], TOL_RIM_MM)
                    and close(float(rim_centre[1]), center[1], TOL_RIM_MM)):
                face_ok = False
                notes.append(f"z={z} center={center} rim_centre="
                             f"({rim_centre[0]:.6f}, {rim_centre[1]:.6f})")
        ok = ok and face_ok
        notes.append(f"bore@{center}: {'ok' if face_ok else 'BAD'}")
    for center in (absent or []):
        found_any = False
        for z in (-plate_half, plate_half):
            face = body.vertices[np.isclose(body.vertices[:, 2], z), :2]
            distances = np.linalg.norm(face - np.asarray(center), axis=1)
            if np.any(np.isclose(distances, radius, atol=TOL_RIM_MM, rtol=0)):
                found_any = True
        if found_any:
            ok = False
            notes.append(f"unexpected rim at suppressed position {center}")
        else:
            notes.append(f"no rim at suppressed position {center}: ok")
    return ok, "; ".join(notes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase-b", action="store_true",
                        help="internal: reopen check in a fresh process")
    parser.add_argument("--store", default="")
    parser.add_argument("--snapshot", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--phase-a-pid", type=int, default=0)
    parser.add_argument("--expect-sha",
                        default="6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd")
    parser.add_argument("--plate", default="docs/reports/10.001/plate.json",
                        help="input 10.001 fixture (relative to the product worktree)")
    parser.add_argument("--evidence", default="",
                        help="where to write replay_observed.json")
    args = parser.parse_args()
    if args.phase_b:
        return phase_b(args)
    return phase_a(args)


if __name__ == "__main__":
    sys.exit(main())
