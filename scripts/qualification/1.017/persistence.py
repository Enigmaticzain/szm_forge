#!/usr/bin/env python3
"""Persistence verification for SZM Forge job 1.017 (F15 / PR #51 vs PR #48).

Seeds a temporary `DocumentStore` with:
  1. A legacy schema-v3 open sketch document (`closed=False`) simulating a
     drawing saved before F15 validation was enforced.
  2. A separate valid closed sketch document (`closed=True`, 100x60x6 mm right
     triangle, density 1000 kg/m^3 -> analytic 18000 mm^3, 0.018 kg).

Snapshots every saved `*.json` file (byte length + SHA-256) before and after
attempting measurement/extrusion/mesh export on the open document, reopens
through a brand-new `DocumentStore` instance, and verifies:
  - named HTTP 422 carrying `document_id`, `expected_revision`, and
    `"open sketch perimeter"` (and no `volume_mm3` / `mass_kg`),
  - byte-for-byte identity of every saved `*.json` file on disk,
  - no `derived_results` or `derived_mesh` cache stamp on the open document,
  - no leftover `.tmp` debris,
  - preservation and successful measurement of the separate valid document.

Also records diagnostic sub-checks for:
  - `POST /cad/documents` (`validate_geometry=True`) rejecting open creation,
  - `POST /cad/mass-properties` rejecting open sketches wrapped in `translate`,
    `assembly`, and `boolean` specs,
  - a raw schema-v2 legacy open JSON file (observing whether `_read_path()`
    triggers a schema v2 -> v3 rewrite even when measurement returns 422).

Run against an isolated product worktree with `cad_service/requirements-mesh.txt`
plus `httpx2` installed:
  PYTHONPATH=/tmp/szm-pr51 /tmp/szm-cad-venv/bin/python handoff/1.017/persistence.py --repo /tmp/szm-pr51
  PYTHONPATH=/tmp/szm-pr48 /tmp/szm-cad-venv/bin/python handoff/1.017/persistence.py --repo /tmp/szm-pr48
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any
from unittest.mock import patch


OPEN_TRIANGLE: dict[str, Any] = {
    "kind": "sketch",
    "points": [[0, 0], [100, 0], [100, 60]],
    "height": 6,
    "closed": False,
}
CLOSED_TRIANGLE: dict[str, Any] = {
    "kind": "sketch",
    "points": [[0, 0], [100, 0], [100, 60]],
    "height": 6,
    "closed": True,
}
VALID_DENSITY_KG_M3 = 1000.0
EXPECTED_VOLUME_MM3 = 100.0 * 60.0 * 6.0 / 2.0  # 18000.0 mm^3
EXPECTED_MASS_KG = EXPECTED_VOLUME_MM3 * 1e-9 * VALID_DENSITY_KG_M3  # 0.018 kg
VOLUME_TOL_MM3 = 1e-4
MASS_TOL_KG = 1e-6


def snapshot_json(root: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(root.rglob("*.json")):
        raw = path.read_bytes()
        rel = str(path.relative_to(root))
        out[rel] = {
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
    return out


def list_non_json(root: Path) -> list[str]:
    return sorted(
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and p.suffix != ".json"
    )


def list_temp_files(root: Path) -> list[str]:
    return sorted(
        str(p.relative_to(root))
        for p in root.rglob("*.tmp")
        if p.is_file()
    )


def git_head_info(repo: Path) -> dict[str, Any]:
    try:
        sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        return {"repo": str(repo), "head_sha": sha}
    except Exception as exc:  # pragma: no cover - defensive
        return {"repo": str(repo), "head_sha": None, "error": str(exc)}


def _is_named_open_422(status: int, body_text: str, body_json: Any, *, doc_id: str | None = None, rev: int | None = None) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if status != 422:
        reasons.append(f"expected HTTP 422, got {status}")
    if "volume_mm3" in body_text:
        reasons.append("response leaked volume_mm3")
    if "mass_kg" in body_text:
        reasons.append("response leaked mass_kg")
    detail = body_json.get("detail") if isinstance(body_json, dict) else None
    if "open sketch perimeter" not in str(detail):
        reasons.append(f"detail missing 'open sketch perimeter': {detail!r}")
    if doc_id is not None:
        if not isinstance(detail, dict):
            reasons.append(f"detail is not structured dict with document_id: {detail!r}")
        else:
            if detail.get("error") != "geometry_build_failed":
                reasons.append(f"detail.error != 'geometry_build_failed': {detail.get('error')!r}")
            if detail.get("document_id") != doc_id:
                reasons.append(f"detail.document_id {detail.get('document_id')!r} != {doc_id!r}")
            if rev is not None and detail.get("expected_revision") != rev:
                reasons.append(f"detail.expected_revision {detail.get('expected_revision')!r} != {rev!r}")
    return (not reasons), reasons


def _safe_json(resp: Any) -> Any:
    try:
        return resp.json()
    except Exception:
        return None


def _record(checks: list[dict[str, Any]], name: str, expected: Any, measured: Any, unit: str, passed: bool, notes: str = "") -> None:
    entry: dict[str, Any] = {
        "name": name,
        "expected": expected,
        "measured": measured,
        "unit": unit,
        "status": "PASS" if passed else "FAIL",
    }
    if notes:
        entry["notes"] = notes
    checks.append(entry)


def run_verification(repo: Path) -> dict[str, Any]:
    repo_resolved = repo.resolve()
    sys.path.insert(0, str(repo_resolved))

    from fastapi.testclient import TestClient  # noqa: PLC0415
    from cad_service import main  # noqa: PLC0415
    from cad_service.documents import DocumentStore  # noqa: PLC0415

    checks: list[dict[str, Any]] = []
    info = git_head_info(repo_resolved)

    with tempfile.TemporaryDirectory(prefix="szm_1017_") as tmp:
        tmp_root = Path(tmp)
        store_dir = tmp_root / "store_main"
        empty_dir = tmp_root / "store_create_refuse"
        v2_dir = tmp_root / "store_schema_v2"

        # ------------------------------------------------------------------
        # 1. Seed legacy schema-v3 open document + separate valid closed doc
        # ------------------------------------------------------------------
        seed_store = DocumentStore(store_dir)
        doc_open = seed_store.create("Legacy open drawing", OPEN_TRIANGLE, None, None)
        doc_valid = seed_store.create("Valid closed triangle", CLOSED_TRIANGLE, None, VALID_DENSITY_KG_M3)
        open_id = doc_open["id"]
        valid_id = doc_valid["id"]
        open_rel = f"{open_id}.json"
        valid_rel = f"{valid_id}.json"

        snap_initial = snapshot_json(store_dir)
        _record(
            checks,
            "seed.two_json_files_present",
            2,
            len(snap_initial),
            "files",
            len(snap_initial) == 2 and open_rel in snap_initial and valid_rel in snap_initial,
        )

        # ------------------------------------------------------------------
        # 2. Attempt extrusion, mass-properties, and mesh on open document
        # ------------------------------------------------------------------
        extrusion_obs: dict[str, Any]
        mass_obs: dict[str, Any]
        mesh_obs: dict[str, Any]

        with patch.object(main, "DOCUMENT_STORE", seed_store):
            with TestClient(main.app) as client:
                r_ext = client.post(
                    f"/cad/documents/{open_id}/extrusion",
                    json={"expected_revision": doc_open["revision"], "thickness": 6},
                )
                ext_json = _safe_json(r_ext)
                ext_ok, ext_reasons = _is_named_open_422(r_ext.status_code, r_ext.text, ext_json)
                snap_after_ext = snapshot_json(store_dir)
                _record(checks, "open.extrusion_refused_422", 422, r_ext.status_code, "http_status", ext_ok, "; ".join(ext_reasons))
                _record(checks, "open.extrusion_bytes_unchanged", snap_initial, snap_after_ext, "sha256_map", snap_after_ext == snap_initial)
                extrusion_obs = {"status_code": r_ext.status_code, "body": ext_json if ext_json is not None else r_ext.text}

                r_mass = client.post(
                    f"/cad/documents/{open_id}/mass-properties",
                    params={"expected_revision": doc_open["revision"]},
                )
                mass_json = _safe_json(r_mass)
                mass_ok, mass_reasons = _is_named_open_422(
                    r_mass.status_code, r_mass.text, mass_json, doc_id=open_id, rev=doc_open["revision"]
                )
                snap_after_mass = snapshot_json(store_dir)
                _record(checks, "open.mass_properties_named_422", "422 geometry_build_failed (named doc+rev)", f"{r_mass.status_code} ({'; '.join(mass_reasons) or 'ok'})", "http_status", mass_ok)
                _record(checks, "open.mass_properties_all_json_unchanged", snap_initial, snap_after_mass, "sha256_map", snap_after_mass == snap_initial)
                _record(checks, "open.mass_properties_open_file_unchanged", snap_initial[open_rel], snap_after_mass.get(open_rel), "bytes+sha256", snap_after_mass.get(open_rel) == snap_initial[open_rel])
                _record(checks, "open.mass_properties_valid_file_unchanged", snap_initial[valid_rel], snap_after_mass.get(valid_rel), "bytes+sha256", snap_after_mass.get(valid_rel) == snap_initial[valid_rel])
                _record(checks, "open.mass_properties_no_tmp_debris", [], list_temp_files(store_dir), "files", not list_temp_files(store_dir))
                mass_obs = {
                    "status_code": r_mass.status_code,
                    "detail_or_summary": (
                        mass_json.get("detail")
                        if isinstance(mass_json, dict) and "detail" in mass_json
                        else {
                            "volume_mm3": mass_json.get("measurement", {}).get("volume_mm3") if isinstance(mass_json, dict) else None,
                            "derived_results": mass_json.get("derived_results") if isinstance(mass_json, dict) else None,
                        }
                    ),
                }

                r_mesh = client.post(
                    f"/cad/documents/{open_id}/mesh",
                    params={"expected_revision": doc_open["revision"]},
                )
                mesh_json = _safe_json(r_mesh)
                mesh_ok, mesh_reasons = _is_named_open_422(r_mesh.status_code, r_mesh.text, mesh_json)
                snap_after_mesh = snapshot_json(store_dir)
                _record(checks, "open.mesh_refused_422", 422, r_mesh.status_code, "http_status", mesh_ok, "; ".join(mesh_reasons))
                _record(checks, "open.mesh_bytes_unchanged", snap_initial, snap_after_mesh, "sha256_map", snap_after_mesh == snap_initial)
                mesh_obs = {"status_code": r_mesh.status_code, "body": mesh_json if mesh_json is not None else r_mesh.text[:300]}

        non_json_after_attempts = list_non_json(store_dir)

        # ------------------------------------------------------------------
        # 3. Reopen through a brand-new DocumentStore instance
        # ------------------------------------------------------------------
        reopened_store = DocumentStore(store_dir)
        reopened_open = reopened_store.get(open_id)
        reopened_valid = reopened_store.get(valid_id)
        snap_after_reopen = snapshot_json(store_dir)

        open_dr = reopened_open.get("derived_results", {})
        open_dm = reopened_open.get("derived_mesh", {})
        _record(checks, "reopen.all_json_unchanged", snap_initial, snap_after_reopen, "sha256_map", snap_after_reopen == snap_initial)
        _record(checks, "reopen.open_revision_preserved", 1, reopened_open.get("revision"), "rev", reopened_open.get("revision") == 1)
        _record(checks, "reopen.open_closed_flag_preserved", False, reopened_open.get("spec", {}).get("closed"), "bool", reopened_open.get("spec", {}).get("closed") is False)
        _record(
            checks,
            "reopen.open_no_derived_results_stamp",
            {"state": "not_measured", "source_revision": None, "has_summary": False},
            {"state": open_dr.get("state"), "source_revision": open_dr.get("source_revision"), "has_summary": "summary" in open_dr},
            "cache_state",
            open_dr.get("state") == "not_measured" and open_dr.get("source_revision") is None and "summary" not in open_dr,
        )
        _record(
            checks,
            "reopen.open_no_derived_mesh_stamp",
            {"state": "not_generated", "source_revision": None},
            {"state": open_dm.get("state"), "source_revision": open_dm.get("source_revision")},
            "cache_state",
            open_dm.get("state") == "not_generated" and open_dm.get("source_revision") is None,
        )
        valid_dr_before = reopened_valid.get("derived_results", {})
        _record(
            checks,
            "reopen.valid_doc_preserved_unmeasured",
            {"revision": 1, "closed": True, "derived_state": "not_measured"},
            {"revision": reopened_valid.get("revision"), "closed": reopened_valid.get("spec", {}).get("closed"), "derived_state": valid_dr_before.get("state")},
            "state",
            reopened_valid.get("revision") == 1 and reopened_valid.get("spec", {}).get("closed") is True and valid_dr_before.get("state") == "not_measured",
        )

        # ------------------------------------------------------------------
        # 4. Passing control: measure separate valid closed document
        # ------------------------------------------------------------------
        with patch.object(main, "DOCUMENT_STORE", reopened_store):
            with TestClient(main.app) as client:
                r_valid = client.post(
                    f"/cad/documents/{valid_id}/mass-properties",
                    params={"expected_revision": reopened_valid["revision"]},
                )
                valid_json = _safe_json(r_valid) or {}
        valid_meas = valid_json.get("measurement", {}) if isinstance(valid_json, dict) else {}
        vol_mm3 = valid_meas.get("volume_mm3")
        mass_kg = valid_meas.get("mass_kg")
        vol_ok = isinstance(vol_mm3, (int, float)) and math.isfinite(vol_mm3) and abs(vol_mm3 - EXPECTED_VOLUME_MM3) <= VOLUME_TOL_MM3
        mass_ok_ctrl = isinstance(mass_kg, (int, float)) and math.isfinite(mass_kg) and abs(mass_kg - EXPECTED_MASS_KG) <= MASS_TOL_KG
        _record(checks, "control.valid_http_200", 200, r_valid.status_code, "http_status", r_valid.status_code == 200)
        _record(checks, "control.valid_volume_mm3", EXPECTED_VOLUME_MM3, vol_mm3, "mm^3", vol_ok)
        _record(checks, "control.valid_mass_kg", EXPECTED_MASS_KG, mass_kg, "kg", mass_ok_ctrl)

        third_store = DocumentStore(store_dir)
        valid_after = third_store.get(valid_id)
        open_after = third_store.get(open_id)
        snap_final = snapshot_json(store_dir)
        _record(
            checks,
            "control.valid_derived_results_stamped",
            {"state": "current", "source_revision": 1},
            {"state": valid_after.get("derived_results", {}).get("state"), "source_revision": valid_after.get("derived_results", {}).get("source_revision")},
            "cache_state",
            valid_after.get("derived_results", {}).get("state") == "current" and valid_after.get("derived_results", {}).get("source_revision") == 1,
        )
        _record(
            checks,
            "control.open_file_still_byte_identical_after_valid_measure",
            snap_initial[open_rel],
            snap_final.get(open_rel),
            "bytes+sha256",
            snap_final.get(open_rel) == snap_initial[open_rel] and open_after.get("derived_results", {}).get("state") == "not_measured",
        )

        # ------------------------------------------------------------------
        # 5. Stateless & creation route checks (F15 coverage)
        # ------------------------------------------------------------------
        stateless_results: list[dict[str, Any]] = []
        empty_store = DocumentStore(empty_dir)
        with patch.object(main, "DOCUMENT_STORE", empty_store):
            with TestClient(main.app) as client:
                r_create = client.post(
                    "/cad/documents",
                    json={"name": "Rejected open", "spec": OPEN_TRIANGLE, "validate_geometry": True},
                )
                create_json = _safe_json(r_create)
                create_ok, create_reasons = _is_named_open_422(r_create.status_code, r_create.text, create_json)
                create_files = snapshot_json(empty_dir) if empty_dir.exists() else {}
                _record(checks, "create.validate_geometry_refuses_open", 422, r_create.status_code, "http_status", create_ok, "; ".join(create_reasons))
                _record(checks, "create.no_json_file_written", 0, len(create_files), "files", len(create_files) == 0)

                wrapped_specs = [
                    ("sketch", OPEN_TRIANGLE),
                    ("translate", {"kind": "translate", "spec": OPEN_TRIANGLE, "z": 3}),
                    ("assembly_1", {"kind": "assembly", "items": [{"spec": OPEN_TRIANGLE}]}),
                    ("assembly_2", {"kind": "assembly", "items": [{"spec": OPEN_TRIANGLE}, {"spec": OPEN_TRIANGLE, "x": 120}]}),
                    ("boolean_cut", {"kind": "boolean", "op": "cut", "a": {"kind": "box", "length": 120, "width": 80, "height": 10}, "b": OPEN_TRIANGLE}),
                ]
                for label, spec in wrapped_specs:
                    r_w = client.post("/cad/mass-properties", json={"spec": spec})
                    w_json = _safe_json(r_w)
                    w_ok, w_reasons = _is_named_open_422(r_w.status_code, r_w.text, w_json)
                    _record(checks, f"stateless.{label}_refused_422", 422, r_w.status_code, "http_status", w_ok, "; ".join(w_reasons))
                    stateless_results.append(
                        {
                            "label": label,
                            "status_code": r_w.status_code,
                            "passed": w_ok,
                            "volume_mm3": w_json.get("volume_mm3") if isinstance(w_json, dict) else None,
                        }
                    )

        # ------------------------------------------------------------------
        # 6. Diagnostic: raw schema-v2 legacy open JSON file on disk
        #    DocumentStore._read_path() migrates schema < 3 -> 3 and rewrites.
        # ------------------------------------------------------------------
        v2_dir.mkdir(parents=True, exist_ok=True)
        v2_id = str(uuid.uuid4())
        v2_path = v2_dir / f"{v2_id}.json"
        v2_payload = {
            "schema_version": 2,
            "id": v2_id,
            "name": "Schema v2 open drawing",
            "revision": 1,
            "spec": OPEN_TRIANGLE,
            "material_id": None,
            "density_kg_m3": None,
            "created_at": "2026-12-13T00:00:00+00:00",
            "updated_at": "2026-12-13T00:00:00+00:00",
            "derived_mesh": {"state": "not_generated", "source_revision": None, "role": "surface_rendering_only", "valid_for_fea": False},
            "derived_results": {"state": "not_measured", "source_revision": None, "authority": "derived_measurement"},
            "write_audit": [],
        }
        v2_path.write_text(json.dumps(v2_payload, sort_keys=True, separators=(",", ":")), encoding="utf-8")
        v2_snap_before = snapshot_json(v2_dir)
        v2_store = DocumentStore(v2_dir)
        with patch.object(main, "DOCUMENT_STORE", v2_store):
            with TestClient(main.app) as client:
                r_v2 = client.post(f"/cad/documents/{v2_id}/mass-properties", params={"expected_revision": 1})
                v2_json = _safe_json(r_v2)
        v2_snap_after = snapshot_json(v2_dir)
        v2_reopened = DocumentStore(v2_dir).get(v2_id)
        v2_diag = {
            "document_id": v2_id,
            "http_status": r_v2.status_code,
            "bytes_before": v2_snap_before[f"{v2_id}.json"],
            "bytes_after": v2_snap_after[f"{v2_id}.json"],
            "bytes_identical": v2_snap_before == v2_snap_after,
            "schema_version_before": 2,
            "schema_version_after": v2_reopened.get("schema_version"),
            "derived_results_after": v2_reopened.get("derived_results"),
            "added_fields_note": "DocumentStore._read_path() migrates schema v0/v1/v2 -> v3 and writes back even when measurement returns 422.",
            "detail_or_volume": v2_json.get("detail") if isinstance(v2_json, dict) and "detail" in v2_json else (v2_json.get("measurement", {}).get("volume_mm3") if isinstance(v2_json, dict) else None),
        }

        all_passed = all(c["status"] == "PASS" for c in checks)
        return {
            "ok": all_passed,
            "status": "PASS" if all_passed else "FAIL",
            "repo": info,
            "kernel": main.KERNEL,
            "step_capable": bool(main.STEP_CAPABLE),
            "schema_version": DocumentStore.SCHEMA_VERSION,
            "open_document_id": open_id,
            "valid_document_id": valid_id,
            "snapshots": {
                "initial": snap_initial,
                "after_extrusion_attempt": snap_after_ext,
                "after_mass_properties_attempt": snap_after_mass,
                "after_mesh_attempt": snap_after_mesh,
                "after_reopen": snap_after_reopen,
                "after_valid_control_measure": snap_final,
                "non_json_entries_after_attempts": non_json_after_attempts,
            },
            "observations": {
                "open_extrusion": extrusion_obs,
                "open_mass_properties": mass_obs,
                "open_mesh": mesh_obs,
                "valid_control": {
                    "status_code": r_valid.status_code,
                    "volume_mm3": vol_mm3,
                    "expected_volume_mm3": EXPECTED_VOLUME_MM3,
                    "mass_kg": mass_kg,
                    "expected_mass_kg": EXPECTED_MASS_KG,
                    "geometry_representation": valid_meas.get("geometry_representation"),
                    "exact": valid_meas.get("exact"),
                    "derived_results_after": valid_after.get("derived_results"),
                },
                "stateless_wrapped": stateless_results,
            },
            "diagnostic_schema_v2_migration": v2_diag,
            "summary": {
                "total_checks": len(checks),
                "passed": sum(1 for c in checks if c["status"] == "PASS"),
                "failed": sum(1 for c in checks if c["status"] == "FAIL"),
            },
            "checks": checks,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, required=True, help="Path to isolated PR worktree (e.g. /tmp/szm-pr51 or /tmp/szm-pr48)")
    parser.add_argument("--json", type=Path, help="Optional path to save full JSON output")
    args = parser.parse_args()

    result = run_verification(args.repo)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    sys.stdout.write(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding="utf-8")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
