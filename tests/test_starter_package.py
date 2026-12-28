#!/usr/bin/env python3
"""11.003 · tests for the downloaded-build starter replay and receipts.

Fixtures are owned, synthetic and written under ``tmp_path``: a package
archive with an identity manifest (the same shape the release workflow
produces), a pinned job-code ledger, starter measurement files with the exact
schema ``engineering-starter.spec.ts`` writes, a supplemental observation
bundle and one edited assembly project file.

The negative controls are the point of the file: a stale UI under the correct
filename, a changed package byte, a wrong build id, a skipped mandatory test,
a blocked strict step, a fabricated solver success, a mass mismatch, a bad
mate and a stale field after reload must each fail.  Nothing in these tests
promotes a receipt.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import verify_starter_package as vsp  # noqa: E402

CANDIDATE_SHA = "b820db30d80e690c9a2c93386ebfff835a00dc05"
BUILD_ID = CANDIDATE_SHA
PACKAGE_DIGEST = "a" * 64  # replaced by the real archive digest in the fixtures
UI_DIGEST_INITIAL = "0" * 64


# ── fixture builders ─────────────────────────────────────────────────────────


def _ui_files() -> dict[str, bytes]:
    return {
        "index.html": b"<!doctype html><title>SZM Forge</title><div id=root></div>\n",
        "assets/app-0f3c.js": b"console.log('workshop');\n",
        "assets/app-0f3c.css": b":root{--forge-black:#000}\n",
    }


def build_package(tmp_path: Path, *, build_id: str = BUILD_ID,
                  candidate_sha: str = CANDIDATE_SHA,
                  ui_files: dict[str, bytes] | None = None,
                  declared_digest: str | None = None) -> dict[str, object]:
    """Create an extracted tree and a .tar.gz of it the way CI ships one."""
    files = dict(ui_files or _ui_files())
    tree = tmp_path / "tree"
    ui_root = tree / "SZM Forge" / "ui"
    for name, body in files.items():
        target = ui_root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    executable = tree / "SZM Forge" / "SZM_Forge"
    executable.write_bytes(
        b"#!/bin/sh\n# SZM_UI_LAYOUT=installed-v1\nSZM_BUILD_ID="
        + build_id.encode()
        + b"\n"
    )
    executable.chmod(0o755)
    measured, file_count, total_bytes = vsp.identity.tree_digest(ui_root)
    digest = declared_digest or measured
    manifest = {
        "schema": vsp.identity.MANIFEST_SCHEMA,
        "candidate_sha": candidate_sha,
        "build_id": build_id,
        "served_ui": {"path": "ui", "algorithm": vsp.identity.TREE_DIGEST_ALGORITHM,
                      "digest": measured},
    }
    manifest_path = tree / "SZM Forge" / "identity" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    archive = tmp_path / "szm-forge-linux-x86_64.tar.gz"
    with tarfile.open(archive, "w:gz") as handle:
        handle.add(tree / "SZM Forge", arcname="SZM Forge")
    return {
        "archive": archive,
        "ui_root": ui_root,
        "ui_digest": measured,
        "file_count": file_count,
        "total_bytes": total_bytes,
        "declared_digest": digest,
        "manifest": manifest_path,
    }


def rebundle(package: dict) -> dict:
    """Re-tar an edited extracted tree, exactly like a tampered download."""
    tree = Path(package["ui_root"]).parents[1]
    archive = Path(package["archive"])
    with tarfile.open(archive, "w:gz") as handle:
        handle.add(tree / "SZM Forge", arcname="SZM Forge")
    return package


def write_ledger(tmp_path: Path, package: dict[str, object], *,
                 job_code: str = "set10B/linux-x86_64/tar.gz",
                 package_digest: str | None = None,
                 ui_digest: str | None = None,
                 candidate_sha: str = CANDIDATE_SHA) -> Path:
    archive = Path(package["archive"])
    entry = {
        "candidate_sha": candidate_sha,
        "build_id": BUILD_ID,
        "package_sha256": package_digest or vsp.sha256_file(archive),
        "ui_digest": ui_digest or str(package["ui_digest"]),
        "artifact_url": "https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011/artifacts/17266345051",
        "built_from": candidate_sha,
    }
    ledger = {
        "schema": vsp.LEDGER_SCHEMA,
        "product": {
            "candidate_sha": candidate_sha,
            "source_report": "docs/reports/10B.001/progress.md",
        },
        "jobs": {job_code: entry},
    }
    path = tmp_path / "build-ledger.json"
    path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    return path


def connected_evidence_rows() -> tuple[list[dict], list[dict]]:
    """The strict connected ledger: 17 steps, 4 tests, every value measured."""
    outcomes = [
        {"step": step, "status": "pass", "note": f"{step} measured"}
        for step, _ in vsp.CONNECTED_REQUIRED_STEPS
    ]
    measurements = [
        {"step": "S1", "name": "served entry sha256", "value": "9f2c1e4b", "unit": "",
         "source": "GET /"},
        {"step": "S2", "name": "CAD kernel row", "value": "CONNECTED",
         "source": "Command Center · backend=opencascade"},
        {"step": "S3", "name": "example opened", "value": "Mixed-Unit Example", "unit": "",
         "source": "File dialog"},
        {"step": "S4", "name": "Manual Block 100 mm width", "value": "100.0", "unit": "mm",
         "expected": "100 mm", "source": "inspector WIDTH (X)"},
        {"step": "S4", "name": "Imported Cube 10 mm width", "value": "10.0", "unit": "mm",
         "expected": "10 mm", "source": "inspector WIDTH (X)"},
        {"step": "S4", "name": "Width ratio before editing", "value": "10.0000", "unit": ":1",
         "expected": "10 :1", "source": "inspector WIDTH (X)"},
        {"step": "S5", "name": "Manual Block mass", "value": "78.5", "unit": "g",
         "expected": "78.5", "source": "inspector mass · density 7850 kg/m³"},
        {"step": "S5b", "name": "10 mm steel primitive mass", "value": "7.85", "unit": "g",
         "expected": "7.85", "source": "POST http://127.0.0.1:8010/cad/mass-properties · "
                                     "method=analytic · kernel=opencascade"},
        {"step": "S6", "name": "assistant answer", "value": "78.5", "unit": "g",
         "expected": "78.5", "source": "SZM AI local resolver"},
        {"step": "S6b", "name": "local reply", "value": "The part weighs 78.5 g", "unit": "",
         "source": "SZM AI local fallback"},
        {"step": "S7", "name": "Mass after 100→200 mm edit", "value": "157.0", "unit": "g",
         "expected": "157", "source": "inspector mass"},
        {"step": "S8", "name": "Reopened large width", "value": "200.0", "unit": "mm",
         "expected": "200 mm", "source": "downloaded project file, fresh profile"},
        {"step": "S8", "name": "Reopened witness width", "value": "10.0", "unit": "mm",
         "expected": "10 mm", "source": "downloaded project file, fresh profile"},
        {"step": "S9", "name": "Baseline output", "value": "240", "unit": "rpm",
         "expected": "240", "source": "gearbox comparison panel"},
        {"step": "S9", "name": "Preview output", "value": "360", "unit": "rpm",
         "expected": "360", "source": "gearbox comparison panel"},
        {"step": "S9b", "name": "Persisted study speed", "value": "240", "unit": "rpm",
         "expected": "240", "source": "saved gearbox study"},
        {"step": "S10", "name": "M8 axial pitch", "value": "1.25", "unit": "mm",
         "expected": "1.25", "source": "thread section viewer"},
        {"step": "X1", "name": "Service mass, 10×10×10 mm cube", "value": "0.0078", "unit": "kg",
         "expected": "0.0078",
         "source": "POST http://127.0.0.1:8010/cad/mass-properties · method=analytic · "
                   "kernel=opencascade"},
        {"step": "X1", "name": "Service mass, 10×10×20 mm cube", "value": "0.0156", "unit": "kg",
         "expected": "0.0156",
         "source": "POST http://127.0.0.1:8010/cad/mass-properties · method=analytic · "
                   "kernel=opencascade"},
        {"step": "N1", "name": "Red control message", "value":
            "first failed step: N1 — save the project from the File dialog", "unit": "",
         "source": "gateControl on a display:none button"},
    ]
    return outcomes, measurements


def service_off_rows() -> tuple[list[dict], list[dict]]:
    outcomes = [
        {"step": step, "status": "pass", "note": f"{step} measured"}
        for step, _ in vsp.SERVICE_OFF_REQUIRED_STEPS
    ]
    measurements = [
        {"step": "F0", "name": "CAD service probe", "value": "unreachable at "
            "http://127.0.0.1:8010 (ECONNREFUSED)", "unit": "",
         "source": "http://127.0.0.1:8010/cad/health"},
        {"step": "F1", "name": "CAD kernel with service off", "value": "UNREACHABLE", "unit": "",
         "source": "Command Center · connection refused"},
        {"step": "F2", "name": "Edited width with service off", "value": "42", "unit": "mm",
         "expected": "42 mm", "source": "inspector WIDTH (X)"},
        {"step": "F2", "name": "Saved width with service off", "value": "42", "unit": "mm",
         "expected": "42 mm", "source": "downloaded project file"},
        {"step": "F3", "name": "Assistant reply with service off",
         "value": "I can see the part but the CAD service is unreachable", "unit": "",
         "source": "SZM AI local fallback"},
    ]
    return outcomes, measurements


def write_evidence(path: Path, *, mode: str, outcomes: list[dict],
                   measurements: list[dict], revision: str = CANDIDATE_SHA,
                   strict: bool = True, tally: dict | None = None) -> Path:
    counts = {"passed": 0, "failed": 0, "blocked": 0}
    for entry in outcomes:
        status = entry.get("status")
        if status == "pass":
            counts["passed"] += 1
        elif status == "fail":
            counts["failed"] += 1
        elif status == "blocked":
            counts["blocked"] += 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "recordedAt": "2026-12-20T10:00:00.000Z",
        "revision": revision,
        "strict": strict,
        "serviceOff": mode == "service_off",
        "tally": tally or counts,
        "outcomes": outcomes,
        "measurements": measurements,
    }, indent=2) + "\n", encoding="utf-8")
    return path


def connected_dir(tmp_path: Path, *, outcomes: list[dict] | None = None,
                  measurements: list[dict] | None = None,
                  revision: str = CANDIDATE_SHA) -> Path:
    base_outcomes, base_measurements = connected_evidence_rows()
    directory = tmp_path / "evidence-connected"
    titles = {
        "connected-release": (outcomes or base_outcomes, measurements or base_measurements),
        "connected-reachable-controls": (base_outcomes[:12],
                                         base_measurements[:6]),
        "connected-independent-check": (
            [row for row in (outcomes or base_outcomes) if row["step"] == "X1"],
            [row for row in (measurements or base_measurements) if row["step"] == "X1"],
        ),
        "negative-control": (
            [row for row in (outcomes or base_outcomes) if row["step"] == "N1"],
            [row for row in (measurements or base_measurements) if row["step"] == "N1"],
        ),
    }
    for slug, (rows, measured) in titles.items():
        if not rows and not measured:
            continue
        write_evidence(directory / f"starter-measurements-{slug}.json", mode="connected",
                       outcomes=rows, measurements=measured, revision=revision)
    return directory


def service_off_dir(tmp_path: Path, *, outcomes: list[dict] | None = None,
                    measurements: list[dict] | None = None,
                    revision: str = CANDIDATE_SHA) -> Path:
    rows, measured = service_off_rows()
    path = tmp_path / "evidence-service-off" / "starter-measurements-degradation.json"
    write_evidence(path, mode="service_off", outcomes=outcomes or rows,
                   measurements=measured if measurements is None else measurements,
                   revision=revision)
    return path.parent


#: One edited bolted assembly, authored the way the product persists it.
def edited_assembly(*, large_width_mm: float = 200.0, witness_x_m: float = 0.150,
                    bolt_revision: int = 2, stale: bool = False,
                    orphan_joint: bool = False) -> dict:
    definitions = [
        {
            "definitionId": "def-plate", "name": "Bolted plate",
            "source": {"kind": "legacy-scene-object", "shapeId": "shape-plate",
                       "fingerprint": "fp-plate"},
            "shapeRevision": 2,
            "material": {"materialId": "MAT-STEEL-STRUCT", "revision": 1,
                         "densityKgM3": 7850},
            "unit": "mm", "frame": "part-local",
            "spec": {"kind": "box", "length": large_width_mm, "width": 60, "height": 6},
        },
        {
            "definitionId": "def-witness", "name": "Imported witness cube",
            "source": {"kind": "cad-document", "documentId": "doc-step-1",
                       "documentRevision": 1},
            "shapeRevision": 1,
            "material": {"materialId": "MAT-STEEL-STRUCT", "revision": 1,
                         "densityKgM3": 7850},
            "unit": "m", "frame": "part-local",
            "spec": {"kind": "box", "length": 0.01, "width": 0.01, "height": 0.01},
        },
        {
            "definitionId": "def-bolt", "name": "M8 × 30 bolt",
            "source": {"kind": "legacy-scene-object", "shapeId": "shape-bolt",
                       "fingerprint": "fp-bolt"},
            "shapeRevision": bolt_revision,
            "material": {"materialId": "MAT-STEEL-STRUCT", "revision": 1,
                         "densityKgM3": 7850},
            "unit": "mm", "frame": "part-local",
            "spec": {"kind": "cylinder", "diameter": 8, "height": 30},
        },
    ]
    occurrences = [
        {
            "instanceId": "occ-plate-1", "definitionId": "def-plate", "name": "Plate 1",
            "revision": 3,
            "placement": {"frame": "world", "unit": "mm",
                          "translation": {"x": 0, "y": 0, "z": 3}},
        },
        {
            "instanceId": "occ-witness", "definitionId": "def-witness",
            "name": "Witness 10 mm",
            "revision": 2,
            "placement": {"frame": "world", "unit": "m",
                          "translation": {"x": witness_x_m, "y": 0, "z": 0.005}},
        },
        {
            "instanceId": "occ-bolt-1", "definitionId": "def-bolt", "name": "M8 bolt",
            "revision": 4,
            "placement": {"frame": "world", "unit": "mm",
                          "translation": {"x": -90, "y": 20, "z": 3},
                          "rotation": {"axis": {"x": 1, "y": 0, "z": 0}, "angleDeg": 90}},
        },
    ]
    results = [
        {
            "resultId": "res-plate-mass", "kind": "mass", "computedAt": "2026-12-20T09:00:00Z",
            "key": {"definitionId": "def-plate",
                    "shapeRevision": 1 if stale else 2,
                    "materialId": "MAT-STEEL-STRUCT", "materialRevision": 1,
                    "unit": "mm", "frame": "part-local"},
            "values": {"mass_kg": 0.5652},
        }
    ]
    joints = [
        {"id": "joint-bolt-1", "partAId": "occ-plate-1",
         "partBId": "occ-missing" if orphan_joint else "occ-bolt-1",
         "type": "bolt", "position": {"x": -90, "y": 20, "z": 3}, "size": 8},
    ]
    return {
        "version": 1,
        "savedAt": 1766300000000,
        "project": None,
        "members": [],
        "bodyParts": [],
        "bodyJoints": joints,
        "parts": [],
        "customMaterials": [
            {"id": "MAT-STEEL-STRUCT", "name": "AISI 1020 Steel", "density": 7850,
             "yieldStrength": 295, "restitution": 0.1, "color": "#4444ff",
             "category": "steel"},
        ],
        "partContract": {
            "contractVersion": 1,
            "defaultUnit": "mm",
            "worldFrame": "world",
            "definitions": definitions,
            "occurrences": occurrences,
            "results": results,
        },
    }


def write_assembly(tmp_path: Path, **kwargs) -> Path:
    path = tmp_path / kwargs.pop("name", "edited-assembly.json")
    path.write_text(json.dumps(edited_assembly(**kwargs), indent=2) + "\n", encoding="utf-8")
    return path


def write_observations(tmp_path: Path, *, sha: str = CANDIDATE_SHA,
                       cover_all: bool = True) -> Path:
    entries = []
    if cover_all:
        for spec in vsp.CHECK_SPECS:
            for observation in spec.observations:
                if observation.source != "supplemental":
                    continue
                entries.append({
                    "step": observation.vend,
                    "status": "pass",
                    "detail": f"{observation.description} — measured on the downloaded build",
                    "evidence": f"https://github.com/Enigmaticzain/szm_forge/pull/220#{observation.vend}",
                    "recorded_by": "11.003 fixture replay",
                })
    path = tmp_path / "observations.json"
    path.write_text(json.dumps({
        "schema": vsp.OBSERVATION_SCHEMA, "candidate_sha": sha,
        "observations": entries,
    }, indent=2) + "\n", encoding="utf-8")
    return path


def run_cli(tmp_path: Path, args: list[str]) -> tuple[int, dict]:
    out = tmp_path / "verdict.json"
    argv = [sys.executable, str(ROOT / "scripts" / "verify_starter_package.py"),
            *args, "--json-out", str(out)]
    proc = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, check=False,
                          env={**os.environ, "PYTHONPATH": str(ROOT / "scripts")})
    report = json.loads(out.read_text()) if out.is_file() else {}
    report["_stdout"] = proc.stdout
    report["_stderr"] = proc.stderr
    report["_exit"] = proc.returncode
    return proc.returncode, report


def base_args(tmp_path: Path, package: dict, ledger: Path, *,
              receipts: str = "receipts") -> list[str]:
    return [
        "--build-ledger", str(ledger),
        "--job-code", "set10B/linux-x86_64/tar.gz",
        "--candidate-sha", CANDIDATE_SHA,
        "--declared-ui-digest", str(package["ui_digest"]),
        "--package", str(package["archive"]),
        "--extract-dir", str(tmp_path / f"extracted-{receipts}"),
        "--receipts-dir", str(tmp_path / receipts),
        "--reviewer", "independent package verifier (fixture)",
        "--root", str(tmp_path),
    ]


# ── fixture: a complete, passing set of inputs ───────────────────────────────


@pytest.fixture()
def passing(tmp_path: Path) -> dict:
    package = build_package(tmp_path)
    ledger = write_ledger(tmp_path, package)
    record = tmp_path / "agent_plans" / "record.json"
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps({"decisions": []}, indent=2) + "\n", encoding="utf-8")
    return {
        "tmp": tmp_path,
        "package": package,
        "ledger": ledger,
        "record": record,
        "connected": connected_dir(tmp_path),
        "service_off": service_off_dir(tmp_path),
        "assembly": write_assembly(tmp_path),
        "observations": write_observations(tmp_path),
    }


def full_args(fixture: dict, *, assembly: Path | None = None,
              observations: Path | None = None) -> list[str]:
    tmp = fixture["tmp"]
    return [
        *base_args(tmp, fixture["package"], fixture["ledger"]),
        "--connected-evidence", str(fixture["connected"]),
        "--service-off-evidence", str(fixture["service_off"]),
        "--assembly", str(assembly or fixture["assembly"]),
        "--observations", str(observations or fixture["observations"]),
        "--expected-total-mass-kg", "0.5848875",
        "--expected-separation-m", "0.150",
        "--separation-pair", "occ-plate-1", "occ-witness",
        "--evidence-link", "https://github.com/Enigmaticzain/szm_forge/pull/220",
    ]


# ── the normal path ──────────────────────────────────────────────────────────


def test_downloaded_build_replay_exports_ordered_receipt_candidates(passing):
    code, report = run_cli(passing["tmp"], full_args(passing))

    assert code == 0, report["_stdout"] + report["_stderr"]
    assert report["verdict"] == "verified"
    assert report["build"]["candidate_sha"] == CANDIDATE_SHA
    assert report["build"]["job_code"] == "set10B/linux-x86_64/tar.gz"
    for gate in ("package", "connected", "service_off", "assembly"):
        assert report["gates"][gate]["status"] == "pass", (gate, report["gates"][gate])

    receipts = report["receipts"]
    assert receipts["count"] == len(vsp.CHECK_SPECS) == 10
    assert receipts["closed_candidates"] == 10
    assert receipts["withheld"] == 0

    directory = Path(receipts["path"]).parent
    names = sorted(path.name for path in directory.glob("*.json"))
    assert names == sorted(
        [f"{order:02d}-{spec.check}.json" for order, spec in
         enumerate(vsp.CHECK_SPECS, start=1)] + ["receipts-index.json"])
    first = json.loads((directory / "01-F18.json").read_text())
    last = json.loads((directory / "10-F28.json").read_text())
    assert first["check"] == "F18" and last["check"] == "F28"
    assert [first["order"], last["order"]] == [1, 10]
    for receipt in (first, last):
        assert receipt["decision"] == "candidate"
        assert receipt["promotion"] == "withheld"
        assert receipt["self_approved"] is False
        assert receipt["reviewer"] == "independent package verifier (fixture)"
        assert receipt["build"]["candidate_sha"] == CANDIDATE_SHA
        assert receipt["build"]["package_sha256"] == report["build"]["package_sha256"]
        assert receipt["failures"] == []
        assert receipt["evidence_links"]
    assert last["build"]["ui_digest"] == passing["package"]["ui_digest"]


def test_decision_record_is_never_written(passing):
    before = vsp.sha256_file(passing["record"])
    code, report = run_cli(passing["tmp"], full_args(passing))
    assert code == 0
    assert vsp.sha256_file(passing["record"]) == before
    assert report["decision_record"]["untouched"] is True
    assert report["decision_record"]["written"] is False


def test_missing_supplemental_evidence_withholds_instead_of_passing(passing):
    code, report = run_cli(
        passing["tmp"],
        [*full_args(passing), "--observations", str(passing["tmp"] / "absent.json")],
    )
    assert code == 2  # invalid input: the caller asked for a file that is not there
    assert report["verdict"] == "invalid"

    args = [arg for arg in full_args(passing)
            if arg not in ("--observations", str(passing["observations"]))]
    args = [str(passing["tmp"] / "receipts-2") if arg.endswith("/receipts") else arg
            for arg in args]
    code, report = run_cli(passing["tmp"], args)
    assert code == 0
    assert report["receipts"]["closed_candidates"] < 10
    withheld = [json.loads((Path(report["receipts"]["path"]).parent / name).read_text())
                for name in sorted(os.listdir(Path(report["receipts"]["path"]).parent))
                if name.startswith(tuple(f"{n:02d}" for n in range(1, 11)))]
    assert any(receipt["status"] == "withheld" for receipt in withheld)
    for receipt in withheld:
        if receipt["status"] == "withheld":
            assert receipt["unevidenced"], receipt["check"]
            assert receipt["promotion"] == "withheld"


# ── failing controls ────────────────────────────────────────────────────────


def test_stale_ui_under_the_correct_filename_fails(passing):
    package = passing["package"]
    stale = package["ui_root"] / "assets" / "app-0f3c.js"
    stale.write_bytes(b"console.log('an older build');\n")
    rebundle(package)
    code, report = run_cli(passing["tmp"], [*full_args(passing),
                                            "--extract-dir", str(passing["tmp"] / "ex2")])
    assert code == 1
    assert report["gates"]["package"]["status"] == "fail"
    reasons = " ".join(report["gates"]["package"]["reasons"])
    assert "served UI digest" in reasons or "served_digest" in reasons
    assert report["verdict"] == "mismatch"


def test_changed_package_byte_fails_the_pinned_digest(passing):
    archive = Path(passing["package"]["archive"])
    with archive.open("ab") as handle:
        handle.write(b"\0")
    code, report = run_cli(passing["tmp"], full_args(passing))
    assert code == 1
    reasons = " ".join(report["gates"]["package"]["reasons"])
    assert "does not match the pinned job code digest" in reasons


def test_wrong_build_id_fails(passing):
    # Self-consistent package, but its build id is not the pinned one.
    other = build_package(passing["tmp"] / "rebuilt", build_id="1" * 40)
    ledger = write_ledger(passing["tmp"] / "rebuilt", other)
    args = [
        *base_args(passing["tmp"], other, ledger, receipts="receipts-build-id"),
        "--connected-evidence", str(passing["connected"]),
        "--service-off-evidence", str(passing["service_off"]),
        "--assembly", str(passing["assembly"]),
        "--observations", str(passing["observations"]),
        "--expected-total-mass-kg", "0.5848875",
    ]
    code, report = run_cli(passing["tmp"], args)
    assert code == 1
    reasons = " ".join(report["gates"]["package"]["reasons"])
    assert "build_id_matches_expected" in reasons


def test_wrong_candidate_sha_is_refused_before_any_result_is_read(passing):
    args = [("2" * 40) if arg == CANDIDATE_SHA else arg for arg in full_args(passing)]
    code, report = run_cli(passing["tmp"], args)
    assert code == 2
    assert "resolves to build" in " ".join(report["failures"])


def test_evidence_from_another_build_fails(passing):
    other = connected_dir(passing["tmp"] / "other", revision="1" * 40)
    code, report = run_cli(
        passing["tmp"],
        [*full_args(passing), "--connected-evidence", str(other)],
    )
    assert code == 1
    reasons = " ".join(report["gates"]["connected"]["reasons"])
    assert "wrong build id" in reasons


def test_skipped_mandatory_test_fails(passing):
    connected = passing["connected"]
    (connected / "starter-measurements-negative-control.json").unlink()
    code, report = run_cli(passing["tmp"], full_args(passing))
    assert code == 1
    reasons = " ".join(report["gates"]["connected"]["reasons"])
    assert "no evidence file for the negative-control test" in reasons


def test_blocked_step_in_strict_mode_fails_and_names_the_first_step(passing):
    outcomes, measurements = connected_evidence_rows()
    outcomes = [dict(row) for row in outcomes]
    for row in outcomes:
        if row["step"] == "S8":
            row["status"] = "blocked"
            row["note"] = "first failed step: S8 — save and reopen"
    connected = connected_dir(passing["tmp"] / "blocked", outcomes=outcomes,
                              measurements=measurements)
    code, report = run_cli(passing["tmp"],
                           [*full_args(passing), "--connected-evidence", str(connected)])
    assert code == 1
    gate = report["gates"]["connected"]
    assert gate["first_failing_step"].startswith("S8")
    assert any("blocked" in reason for reason in gate["reasons"])


def test_fabricated_solver_success_is_rejected(passing):
    outcomes, measurements = connected_evidence_rows()
    measurements = [dict(row) for row in measurements]
    for row in measurements:
        if row["step"] == "X1":
            row["source"] = "stubbed solver fixture"
    connected = connected_dir(passing["tmp"] / "fabricated", outcomes=outcomes,
                              measurements=measurements)
    code, report = run_cli(passing["tmp"],
                           [*full_args(passing), "--connected-evidence", str(connected)])
    assert code == 1
    findings = report["gates"]["connected"]["findings"]
    assert any(finding["kind"] == "fabricated-solver-success" for finding in findings)


def test_mass_mismatch_and_stale_field_after_reload_are_rejected(passing):
    outcomes, measurements = connected_evidence_rows()
    measurements = [dict(row) for row in measurements]
    for row in measurements:
        if row["step"] == "S7":
            row["value"] = "78.5"  # the 100 mm mass survived an edit that doubled the volume
        if row["step"] == "S8" and "witness" in row["name"]:
            row["value"] = "100.0"  # stale field after reload
    connected = connected_dir(passing["tmp"] / "stale", outcomes=outcomes,
                              measurements=measurements)
    code, report = run_cli(passing["tmp"],
                           [*full_args(passing), "--connected-evidence", str(connected)])
    assert code == 1
    reasons = " ".join(report["gates"]["connected"]["reasons"])
    assert "mass/dimension mismatch" in reasons
    kinds = {finding["kind"] for finding in report["gates"]["connected"]["findings"]}
    assert "measurement-mismatch" in kinds


def test_pass_without_a_measurement_is_rejected(passing):
    outcomes, measurements = connected_evidence_rows()
    measurements = [row for row in measurements if row["step"] != "S10"]
    connected = connected_dir(passing["tmp"] / "unmeasured", outcomes=outcomes,
                              measurements=measurements)
    code, report = run_cli(passing["tmp"],
                           [*full_args(passing), "--connected-evidence", str(connected)])
    assert code == 1
    kinds = {finding["kind"] for finding in report["gates"]["connected"]["findings"]}
    assert "pass-without-measurement" in kinds


def test_tampered_tally_is_invalid_input(passing):
    outcomes, measurements = connected_evidence_rows()
    path = passing["connected"] / "starter-measurements-connected-release.json"
    write_evidence(path, mode="connected", outcomes=outcomes, measurements=measurements,
                   tally={"passed": 99, "failed": 0, "blocked": 0})
    code, report = run_cli(passing["tmp"], full_args(passing))
    assert code == 2
    assert "tally does not match" in " ".join(report["failures"])


# ── assembly inspection ─────────────────────────────────────────────────────


def test_assembly_inspection_recomputes_mass_bounds_and_units(tmp_path):
    from verify_starter_package import inspect_assembly

    report = inspect_assembly(edited_assembly())
    parts = {part["id"]: part for part in report["parts"]}
    plate = parts["occ-plate-1"]
    assert plate["unit"] == "mm"
    assert plate["volume_m3"] == pytest.approx(200 * 60 * 6 * 1e-9)
    assert plate["mass_kg"] == pytest.approx(0.5652, rel=1e-9)
    witness = parts["occ-witness"]
    assert witness["volume_m3"] == pytest.approx(1e-6)
    assert witness["mass_kg"] == pytest.approx(0.00785, rel=1e-9)
    # A rotated cylinder keeps a finite, enclosing box.
    bolt = parts["occ-bolt-1"]
    assert bolt["bounds_m"]["max"][0] - bolt["bounds_m"]["min"][0] > 0
    assert report["total_mass_kg"] == pytest.approx(0.5652 + 0.00785 + bolt["mass_kg"])
    assert parts["occ-witness"]["position_m"][0] == pytest.approx(0.150)
    assert parts["occ-plate-1"]["position_m"][0] == pytest.approx(0.0)
    envelope = report["envelope_m"]
    assert envelope["min"][0] == pytest.approx(-0.100)
    assert envelope["max"][0] == pytest.approx(0.155)
    assert report["stale_results"] == []
    assert all(joint["ok"] for joint in report["joints"])


def test_bad_mate_is_rejected(tmp_path):
    document = edited_assembly(orphan_joint=True)
    gate = vsp.evaluate_assembly(document)
    assert gate["status"] == "fail"
    assert any("bad mate" in reason for reason in gate["reasons"])


def test_stale_result_after_reload_is_rejected(tmp_path):
    document = edited_assembly(stale=True)
    gate = vsp.evaluate_assembly(document)
    assert gate["status"] == "fail"
    assert any("stale field after reload" in reason for reason in gate["reasons"])


def test_unknown_density_stays_unknown(tmp_path):
    document = edited_assembly()
    document["partContract"]["definitions"][0]["material"] = {
        "materialId": "MAT-UNKNOWN", "revision": 1}
    document["customMaterials"] = []
    document["partContract"]["results"] = []
    report = vsp.inspect_assembly(document)
    plate = next(part for part in report["parts"] if part["id"] == "occ-plate-1")
    assert plate["mass_kg"] is None
    assert plate["mass_status"] == "unknown"
    gate = vsp.evaluate_assembly(document)
    assert gate["status"] == "pass"  # nothing invented, nothing required

    gate = vsp.evaluate_assembly(document, expected_total_mass_kg=0.5706)
    assert gate["status"] == "fail"
    assert any("unknown mass" in reason for reason in gate["reasons"])  # noqa: E501


def test_legacy_part_without_a_unit_is_reported_not_guessed(tmp_path):
    document = {
        "version": 1,
        "bodyParts": [
            {"id": "occ-legacy", "name": "Untagged block", "type": "box",
             "position": {"x": 0, "y": 0, "z": 0},
             "size": {"x": 0.1, "y": 0.1, "z": 0.1}, "materialId": "MAT-STEEL-STRUCT"},
        ],
        "bodyJoints": [],
        "customMaterials": [{"id": "MAT-STEEL-STRUCT", "density": 7850}],
    }
    report = vsp.inspect_assembly(document)
    assert report["parts"][0]["unit_known"] is False
    assert report["parts"][0]["mass_kg"] == pytest.approx(7.85, rel=1e-9)
    gate = vsp.evaluate_assembly(document)
    # Honest about the legacy row: reported as unknown, never rewritten, and
    # the unit-bearing observation stays unevidenced.
    assert gate["status"] == "pass"
    assert gate["units_known"] is False
    assert gate["unknown_unit_parts"] == ["occ-legacy"]
    assert report["diagnostics"]


def test_assembly_mismatch_fails_the_run(passing):
    code, report = run_cli(
        passing["tmp"],
        [*full_args(passing), "--expected-total-mass-kg", "0.9"],
    )
    assert code == 1
    gate = report["gates"]["assembly"]
    assert gate["status"] == "fail"
    assert any("mass mismatch" in reason for reason in gate["reasons"])


# ── ledger resolution ──────────────────────────────────────────────────────


def test_unknown_job_code_is_refused(tmp_path, passing):
    code, report = run_cli(
        passing["tmp"],
        [
            *[arg for arg in full_args(passing)],
        ][:0] + [
            "--build-ledger", str(passing["ledger"]),
            "--job-code", "set10B/windows-x86_64/msix",
            "--candidate-sha", CANDIDATE_SHA,
            "--receipts-dir", str(passing["tmp"] / "r2"),
            "--reviewer", "independent package verifier (fixture)",
            "--root", str(passing["tmp"]),
        ],
    )
    assert code == 2
    assert "unknown job code" in " ".join(report["failures"])


def test_conflicting_ledger_builds_are_refused(tmp_path, passing):
    ledger = json.loads(Path(passing["ledger"]).read_text())
    ledger["jobs"]["set10B/linux-x86_64/appimage"] = {
        **ledger["jobs"]["set10B/linux-x86_64/tar.gz"],
        "candidate_sha": "9" * 40,
    }
    bad = tmp_path / "bad-ledger.json"
    bad.write_text(json.dumps(ledger), encoding="utf-8")
    code, report = run_cli(passing["tmp"], [
        *[arg for arg in base_args(passing["tmp"], passing["package"], bad)],
    ])
    assert code == 2
    assert "build ledger conflict" in " ".join(report["failures"])


# ── unavailable dependencies stay visible ──────────────────────────────────


def test_unavailable_replay_is_incomplete_not_a_pass(passing):
    code, report = run_cli(passing["tmp"], base_args(passing["tmp"], passing["package"],
                                                     passing["ledger"]))
    assert code == 3
    assert report["verdict"] == "incomplete"
    unavailable = " ".join(report["unavailable"])
    assert "no --package" not in unavailable
    assert "no connected starter evidence" in unavailable
    assert "no service_off starter evidence" in unavailable
    assert "no --assembly" in unavailable


def test_missing_playwright_runtime_is_reported_with_the_command(tmp_path):
    with pytest.raises(vsp.Incomplete) as excinfo:
        vsp.run_replay(
            ui_root=tmp_path,
            evidence_dir=tmp_path / "evidence",
            service_off=False,
            candidate_sha=CANDIDATE_SHA,
        )
    message = str(excinfo.value)
    assert "no node_modules/.bin/playwright" in message
    assert "npm ci" in message
    assert "engineering-starter" in message


def test_receipt_ordering_matches_the_register(passing):
    code, report = run_cli(passing["tmp"], full_args(passing))
    assert code == 0
    directory = Path(report["receipts"]["path"]).parent
    ordered = [json.loads((directory / f"{n:02d}-{spec.check}.json").read_text())
               for n, spec in enumerate(vsp.CHECK_SPECS, start=1)]
    assert [receipt["check"] for receipt in ordered] == [
        "F18", "F20", "F21", "F22", "F23", "F24", "F25", "F26", "F27", "F28"]
    assert [receipt["order"] for receipt in ordered] == list(range(1, 11))
    for receipt in ordered:
        assert receipt["schema"] == vsp.RECEIPT_SCHEMA
        assert receipt["job"] == "11.003"
        assert receipt["receiving_tasks"]
        assert isinstance(receipt["failures"], list)
        assert receipt["build"]["ui_digest"]


# ── owned product fixtures and earlier evidence ────────────────────────────

FIXTURES = ROOT / "new ui" / "tests" / "fixtures" / "assembly" / "5.002"


def test_owned_two_plate_fixtures_are_read_and_a_missing_part_is_a_bad_mate():
    valid = vsp.inspect_assembly(json.loads((FIXTURES / "two_plate_valid.v1.json").read_text()))
    assert {part["id"] for part in valid["parts"]} == {"plate-A", "plate-B"}
    assert valid["joints"] and all(joint["ok"] for joint in valid["joints"])
    # The rows are legacy and carry no unit tag.  The documented historical
    # interpretation is metres, so the raw 100/6/60 numbers read as 100 m —
    # physically nonsense for a plate, which is exactly why the reader marks
    # the frame unknown instead of inventing a 100 mm plate.
    assert valid["parts"][0]["size_m"] == pytest.approx([100.0, 6.0, 60.0])
    assert all(not part["unit_known"] for part in valid["parts"])
    # No material reference either, so the mass stays unknown.
    assert all(part["mass_kg"] is None for part in valid["parts"])
    assert valid["total_mass_kg"] is None

    broken = json.loads((FIXTURES / "two_plate_incompatible_missing_part.v1.json").read_text())
    gate = vsp.evaluate_assembly(broken)
    assert gate["status"] == "fail"
    assert any("bad mate" in reason for reason in gate["reasons"])


def test_owned_two_plate_fixtures_keep_the_wrong_hand_visible():
    document = json.loads((FIXTURES / "two_plate_incompatible_wrong_hand.v1.json").read_text())
    gate = vsp.evaluate_assembly(document)
    assert gate["status"] == "fail"
    assert any("wrong hand" in reason for reason in gate["reasons"])
    report = vsp.inspect_assembly(document)
    # The joint is still read (never silently dropped) and the hand conflict is
    # reported; the product-level hand control stays a supplemental observation.
    assert report["joints"]
    gates = {"assembly": vsp.evaluate_assembly(document)}
    receipts = vsp.build_receipts(
        gates=gates, observations={}, evidence_runs={"connected": []},
        reviewer="fixture reviewer",
        build={"candidate_sha": CANDIDATE_SHA, "build_id": BUILD_ID,
               "package_sha256": "a" * 64, "ui_digest": "b" * 64, "job_code": "x"},
    )
    f21 = next(receipt for receipt in receipts if receipt["check"] == "F21")
    assert f21["status"] == "withheld"
    assert any("R21-wrong-hand" in entry for entry in f21["unevidenced"])


def test_earlier_7_003_evidence_cannot_bind_a_build(tmp_path, passing):
    """The Set 7 measurement files predate the outcome ledger and build binding."""
    old = ROOT / "docs" / "reports" / "7.003" / "evidence" / "service-on"
    code, report = run_cli(passing["tmp"], [*full_args(passing),
                                            "--connected-evidence", str(old)])
    assert code == 2
    assert "is missing 'strict'" in " ".join(report["failures"])


def test_legacy_assembly_withholds_the_unit_observation(tmp_path):
    document = {
        "version": 1,
        "bodyParts": [
            {"id": "occ-legacy", "name": "Untagged block", "type": "box",
             "position": {"x": 0, "y": 0, "z": 0},
             "size": {"x": 0.1, "y": 0.1, "z": 0.1}, "materialId": "MAT-STEEL-STRUCT"},
        ],
        "bodyJoints": [],
        "customMaterials": [{"id": "MAT-STEEL-STRUCT", "density": 7850}],
    }
    gate = vsp.evaluate_assembly(document)
    assert gate["status"] == "pass" and gate["units_known"] is False
    receipts = vsp.build_receipts(
        gates={"assembly": gate}, observations={}, evidence_runs={"connected": []},
        reviewer="fixture reviewer",
        build={"candidate_sha": CANDIDATE_SHA, "build_id": BUILD_ID,
               "package_sha256": "a" * 64, "ui_digest": "b" * 64, "job_code": "x"},
    )
    f23 = next(receipt for receipt in receipts if receipt["check"] == "F23")
    units = next(entry for entry in f23["observations"] if entry["id"] == "R23-units")
    assert units["satisfied"] is False
    assert f23["status"] == "withheld"
