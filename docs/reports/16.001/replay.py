#!/usr/bin/env python3
"""Read-only 16.001 evidence replay; writes JSON, never an acceptance record.

Run from the repository root with the project virtual environment, for example:
  PYTHONPATH=. python -B docs/reports/16.001/replay.py --output "$TMPDIR/16.001-worker.json"
Set SZM_FORGE_ROOT and PYTHONPATH to a disposable combined worktree to replay
 the proposed overlapping hunks without applying them to the worker branch.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

import numpy as np
import trimesh
from fastapi.testclient import TestClient

DEFAULT_ROOT = Path(__file__).resolve().parents[3]
ROOT = Path(os.environ.get("SZM_FORGE_ROOT", DEFAULT_ROOT)).resolve()
sys.path.insert(0, str(ROOT))

from cad_service import main  # noqa: E402
from cad_service import standard_parts as sp  # noqa: E402


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def response_record(response) -> dict:
    return {
        "status": response.status_code,
        "bytes": len(response.content),
        "sha256": digest(response.content),
        "headers": {
            key: response.headers.get(key)
            for key in (
                "x-szm-mesh-cache", "x-szm-geometry-representation",
                "x-szm-display-representation", "x-szm-family-revision",
                "x-szm-source-revision-key",
            )
        },
    }


def rod(display: str, *, length: float = 10.0, left_hand: bool = False):
    return sp.FastenerSpec(
        part="threaded_rod", size="M8", length=length,
        display=display, left_hand=left_hand,
    )


def export_mesh(client: TestClient, spec, *, source_revision: str):
    response = client.post("/cad/export", json={
        "spec": spec.model_dump(mode="json"), "format": "stl",
        "source_revision": source_revision,
    })
    if response.status_code != 200:
        raise RuntimeError(f"STL export failed: {response.status_code} {response.text}")
    mesh = trimesh.load(io.BytesIO(response.content), file_type="stl")
    if not isinstance(mesh, trimesh.Trimesh):
        raise RuntimeError("STL did not load as one trimesh")
    return response, mesh


def export_evidence(client: TestClient) -> dict:
    sp.clear_standard_part_mesh_cache()
    main.MESH_EXPORT_CACHE.clear()
    detailed = rod("helical")
    simplified = rod("simplified")
    source = "16.001:M8:right:display-switch"

    first, detailed_mesh = export_mesh(client, detailed, source_revision=source)
    simple_response, simple_mesh = export_mesh(client, simplified, source_revision=source)
    second, detailed_mesh_again = export_mesh(client, detailed, source_revision=source)

    # Metadata comes from the actual representation-aware builder, while the
    # export response record preserves the HTTP headers available in this tree.
    _, detailed_meta = sp.build_standard(detailed)
    _, simple_meta = sp.build_standard(simplified)
    detailed_check = sp.thread_axial_section(
        "M8", 10, left_hand=False, display="helical", mesh=detailed_mesh,
    )
    simple_check = sp.thread_axial_section(
        "M8", 10, left_hand=False, display="helical", mesh=simple_mesh,
    )
    wrong_pitch_mesh = detailed_mesh.copy()
    wrong_pitch_mesh.apply_scale([1.0, 1.0, 2.0])
    wrong_pitch_check = sp.thread_axial_section(
        "M8", 10, left_hand=False, display="helical", mesh=wrong_pitch_mesh,
    )["mesh_check"]
    dc = detailed_check["mesh_check"]
    sc = simple_check["mesh_check"]
    major_tol = sp.THREAD_DISPLAY_TOLERANCE_MM
    pitch_tol = sp.THREAD_DISPLAY_PITCH_TOLERANCE_MM
    detailed_dimensions = {
        "extents_mm": [float(v) for v in detailed_mesh.extents],
        "major_diameter_mm": dc["major_diameter_mm"] if dc else None,
        "pitch_mm": dc["pitch_mm"] if dc else None,
        "watertight": bool(detailed_mesh.is_watertight),
        "winding_consistent": bool(detailed_mesh.is_winding_consistent),
        "volume_mm3": float(detailed_mesh.volume),
    }
    detailed_dimensions["major_within_fixture_tolerance"] = bool(
        dc and abs(dc["major_diameter_mm"] - 8.0) <= major_tol
    )
    detailed_dimensions["pitch_within_fixture_tolerance"] = bool(
        dc and dc["pitch_mm"] is not None and abs(dc["pitch_mm"] - 1.25) <= pitch_tol
    )

    hands = {}
    for left_hand, hand in ((False, "right"), (True, "left")):
        spec = rod("helical", left_hand=left_hand)
        response, mesh = export_mesh(client, spec, source_revision=f"16.001:M8:{hand}")
        section = sp.thread_axial_section(
            "M8", 10, left_hand=left_hand, display="helical", mesh=mesh,
        )
        check = section["mesh_check"]
        capabilities = client.post("/cad/export/capabilities", json={
            "spec": spec.model_dump(mode="json"), "source_revision": f"16.001:M8:{hand}",
        })
        step = client.post("/cad/export", json={
            "spec": spec.model_dump(mode="json"), "format": "step",
            "source_revision": f"16.001:M8:{hand}",
        })
        hands[hand] = {
            "export": response_record(response),
            "triangles": int(len(mesh.faces)),
            "vertices": int(len(mesh.vertices)),
            "extents_mm": [float(v) for v in mesh.extents],
            "watertight": bool(mesh.is_watertight),
            "winding_consistent": bool(mesh.is_winding_consistent),
            "nominal_hand": section["nominal"]["hand"],
            "mesh_check": check,
            "major_within_fixture_tolerance": bool(
                check and abs(check["major_diameter_mm"] - 8.0) <= major_tol
            ),
            "pitch_within_fixture_tolerance": bool(
                check and check["pitch_mm"] is not None
                and abs(check["pitch_mm"] - 1.25) <= pitch_tol
            ),
            "capabilities_status": capabilities.status_code,
            "step_capability": capabilities.json()["exports"]["step"],
            "step_request": {
                "status": step.status_code,
                "reason_code": step.json().get("detail", {}).get("reason_code"),
                "required_representation": step.json().get("detail", {}).get("required_representation"),
                "geometry_representation": step.json().get("detail", {}).get("geometry_representation"),
            },
        }

    assembly_exports = {}
    for label, displays in (
        ("simplified", ("simplified", "simplified")),
        ("helical", ("helical", "helical")),
        ("mixed", ("simplified", "helical")),
    ):
        assembly = main.AssemblySpec(items=[
            main.AssemblyItem(id="rod-a", spec=rod(displays[0], length=10)),
            main.AssemblyItem(id="rod-b", spec=rod(displays[1], length=12), x=100),
        ])
        response = client.post("/cad/export", json={
            "spec": assembly.model_dump(mode="json"), "format": "stl",
            "source_revision": "16.001:assembly-metadata",
        })
        assembly_exports[label] = {
            **response_record(response),
            "display_representation": response.headers.get("x-szm-display-representation"),
            "family_revision": response.headers.get("x-szm-family-revision"),
        }
    family_revisions = [entry["family_revision"] for entry in assembly_exports.values()]
    assembly_metadata = {
        "exports": assembly_exports,
        "display_labels": {
            label: entry["display_representation"] for label, entry in assembly_exports.items()
        },
        "family_revisions": family_revisions,
        "family_revision_equal": (
            len(set(family_revisions)) == 1 if all(family_revisions) else None
        ),
        "headers_present": all(
            entry["display_representation"] is not None and entry["family_revision"] is not None
            for entry in assembly_exports.values()
        ),
        "helical_differs_from_simplified": (
            assembly_exports["helical"]["sha256"] != assembly_exports["simplified"]["sha256"]
        ),
    }

    return {
        "display_switch": {
            "detailed_first": response_record(first),
            "simplified": response_record(simple_response),
            "detailed_after_switch": response_record(second),
            "detailed_bytes_unchanged_after_switch": first.content == second.content,
            "detailed_and_simplified_bytes_differ": first.content != simple_response.content,
            "detailed_triangles": int(len(detailed_mesh.faces)),
            "simplified_triangles": int(len(simple_mesh.faces)),
            "detailed_vertices": int(len(detailed_mesh.vertices)),
            "simplified_vertices": int(len(simple_mesh.vertices)),
            "detailed_builder_representation": detailed_meta["display_cache"]["representation"],
            "simplified_builder_representation": simple_meta["display_cache"]["representation"],
            "same_family_revision": (
                detailed_meta["display_cache"]["family_revision"]
                == simple_meta["display_cache"]["family_revision"]
            ),
            "distinct_cache_keys": (
                detailed_meta["display_cache"]["cache_key"]
                != simple_meta["display_cache"]["cache_key"]
            ),
            "detailed_dimensions": detailed_dimensions,
            "deliberate_wrong_tessellation_control": {
                "input": "simplified envelope passed to the helical mesh axial check",
                "mesh_check": sc,
                "correctly_fails_detailed_claim": bool(
                    sc is None or sc.get("pitch_mm") is None
                    or abs(sc["pitch_mm"] - 1.25) > pitch_tol
                ),
                "scaled_pitch_control": {
                    "input": "detailed mesh with Z scale 2.0",
                    "measured_pitch_mm": wrong_pitch_check["pitch_mm"] if wrong_pitch_check else None,
                    "nominal_pitch_mm": 1.25,
                    "outside_fixture_tolerance": bool(
                        wrong_pitch_check and wrong_pitch_check.get("pitch_mm") is not None
                        and abs(wrong_pitch_check["pitch_mm"] - 1.25) > pitch_tol
                    ),
                },
            },
        },
        "hands": hands,
        "assembly_metadata": assembly_metadata,
        "left_right_exports_differ": hands["left"]["export"]["sha256"] != hands["right"]["export"]["sha256"],
        "opposite_crest_shift_signs": bool(
            (hands["left"]["mesh_check"] or {}).get("shift_0_to_90_mm") is not None
            and (hands["right"]["mesh_check"] or {}).get("shift_0_to_90_mm") is not None
            and hands["left"]["mesh_check"]["shift_0_to_90_mm"]
            * hands["right"]["mesh_check"]["shift_0_to_90_mm"] < 0
        ),
        "tolerances_mm": {
            "major_diameter": major_tol,
            "pitch": pitch_tol,
            "scope": detailed_check["display_tolerance"]["scope"],
        },
    }


def assembly_fixture(display: str):
    specs = [rod(display, length=10), rod(display, length=12)]
    items = [
        main.AssemblyItem(
            id="rod-a", label="M8 rod A", spec=specs[0],
            x=10, y=-20, z=3, rx=15, ry=-25, rz=35,
            pattern=main.ItemPattern(mode="linear", count=50, dx=12, dy=1, dz=0.5),
        ),
        main.AssemblyItem(
            id="rod-b", label="M8 rod B", spec=specs[1],
            x=1000, y=200, z=-5, rx=-10, ry=20, rz=-30,
            pattern=main.ItemPattern(mode="polar", count=50, radius=75, start_deg=15),
        ),
    ]
    return main.AssemblySpec(items=items), specs


def report_request(client: TestClient, assembly):
    response = client.post("/cad/assembly-report", json={
        "spec": assembly.model_dump(mode="json"), "density_kg_m3": 7850,
    })
    if response.status_code != 200:
        raise RuntimeError(f"assembly report failed: {response.status_code} {response.text[:1000]}")
    return response.json()


def report_signature(report: dict) -> dict:
    selected = []
    for index in (0, 49, 50, 99):
        row = report["items"][index]
        matrix = np.asarray(row["world_matrix"], dtype=float)
        selected.append({
            "occurrence_id": row["occurrence_id"],
            "world_matrix": row["world_matrix"],
            "placement": row["placement"],
            "axes": {
                "x": matrix[:3, 0].tolist(),
                "y": matrix[:3, 1].tolist(),
                "z": matrix[:3, 2].tolist(),
            },
        })
    return {
        "ids": [row["occurrence_id"] for row in report["items"]],
        "transforms": [row["world_matrix"] for row in report["items"]],
        "selected": selected,
        "bom_counts": [
            {"label": row["label"], "quantity": row["quantity"], "item_indices": row["item_indices"]}
            for row in report["bom"]
        ],
        "bom_row_ids": [row["row_id"] for row in report["bom"]],
        "geometry_revisions": sorted({row["geometry_revision"] for row in report["items"]}),
        "total_count": report["total"]["count"],
    }


def benchmark_evidence(client: TestClient) -> dict:
    original_uncached = sp._build_standard_uncached
    build_log: list[dict] = []

    def recording_uncached(spec):
        started = time.perf_counter()
        mesh, meta = original_uncached(spec)
        family_revision, cache_key = sp._standard_cache_identity(spec)
        build_log.append({
            "size": spec.size, "length_mm": spec.length, "left_hand": spec.left_hand,
            "display": spec.display,
            "vertices": int(len(mesh.vertices)), "triangles": int(len(mesh.faces)),
            "generation_time_s": time.perf_counter() - started,
            "family_revision": family_revision,
            "cache_key": cache_key,
        })
        return mesh, meta

    sp._build_standard_uncached = recording_uncached
    reports = {}
    signatures = {}
    modes = {}
    try:
        for display in ("helical", "simplified"):
            assembly, specs = assembly_fixture(display)
            sp.clear_standard_part_mesh_cache()
            main.MESH_EXPORT_CACHE.clear()
            build_log.clear()
            started = time.perf_counter()
            cold = report_request(client, assembly)
            cold_seconds = time.perf_counter() - started
            cold_builds = list(build_log)
            for build in cold_builds:
                build["occurrence_count"] = sum(
                    (item.pattern.count if item.pattern else 1)
                    for item in assembly.items
                    if item.spec.length == build["length_mm"]
                )
            cold_telemetry = sp.standard_part_mesh_cache_telemetry()

            started = time.perf_counter()
            hit = report_request(client, assembly)
            hit_seconds = time.perf_counter() - started
            hit_builds = list(build_log)
            hit_telemetry = sp.standard_part_mesh_cache_telemetry()
            # A direct repeated build exposes the per-mesh cache-hit timing that
            # the aggregate report timer does not contain.
            hit_mesh_metadata = [sp.build_standard(spec)[1]["display_cache"] for spec in specs]
            reports[display] = cold
            signatures[display] = report_signature(cold)
            modes[display] = {
                "unique_definitions": len(specs),
                "occurrences": cold["total"]["count"],
                "cold_report_seconds": cold_seconds,
                "cache_hit_report_seconds": hit_seconds,
                "cold_unique_mesh_builds": cold_builds,
                "additional_builds_on_cache_hit_report": len(hit_builds) - len(cold_builds),
                "cache_telemetry_after_cold": cold_telemetry,
                "cache_telemetry_after_hit": hit_telemetry,
                "direct_cache_hit_metadata": hit_mesh_metadata,
                "report_triangles_per_occurrence": sorted({row["triangles"] for row in cold["items"]}),
                "unique_mesh_triangles_total": sum(build["triangles"] for build in cold_builds),
                "unique_mesh_vertices_total": sum(build["vertices"] for build in cold_builds),
                "scene_triangle_instances": sum(row["triangles"] for row in cold["items"]),
                "scene_vertex_instances": sum(
                    build["vertices"] * build["occurrence_count"] for build in cold_builds
                ),
                "report_vertices_note": "unique vertex counts are recorded in cold_unique_mesh_builds; occurrences share meshes",
            }
    finally:
        sp._build_standard_uncached = original_uncached

    report_peak_rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    whole_assembly_mass = {}
    for display in ("helical", "simplified"):
        assembly, _ = assembly_fixture(display)
        sp.clear_standard_part_mesh_cache()
        main.MESH_EXPORT_CACHE.clear()
        started = time.perf_counter()
        response = client.post("/cad/mass-properties", json={
            "spec": assembly.model_dump(mode="json"), "density_kg_m3": 7850,
        })
        whole_assembly_mass[display] = {
            "status": response.status_code,
            "seconds": time.perf_counter() - started,
            "response_bytes": len(response.content),
            "peak_rss_kib_after_probe": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "peak_rss_mib_after_probe": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
            "note": "Diagnostic comparison of the former whole-assembly measurement path; not an acceptance threshold.",
        }
        if response.status_code != 200:
            whole_assembly_mass[display]["error"] = response.text[:1000]

    helical = signatures["helical"]
    simplified = signatures["simplified"]
    comparison = {
        "ids_equal": helical["ids"] == simplified["ids"],
        "transforms_equal": helical["transforms"] == simplified["transforms"],
        "selected_ids_axes_transforms_equal": helical["selected"] == simplified["selected"],
        "bom_counts_equal": helical["bom_counts"] == simplified["bom_counts"],
        "bom_row_ids_equal": helical["bom_row_ids"] == simplified["bom_row_ids"],
        "geometry_revisions_equal": helical["geometry_revisions"] == simplified["geometry_revisions"],
        "unique_occurrence_ids": len(set(helical["ids"])),
        "helical_total_count": helical["total_count"],
        "simplified_total_count": simplified["total_count"],
        "helical_bom_counts": helical["bom_counts"],
        "simplified_bom_counts": simplified["bom_counts"],
        "helical_selected": helical["selected"],
        "simplified_selected": simplified["selected"],
        "helical_geometry_revisions": helical["geometry_revisions"],
        "simplified_geometry_revisions": simplified["geometry_revisions"],
        "helical_bom_row_ids": helical["bom_row_ids"],
        "simplified_bom_row_ids": simplified["bom_row_ids"],
        "note": (
            "The worker tree intentionally leaves assembly_report.py read-only. "
            "A geometry-revision difference is a known overlapping-path gap; "
            "the disposable combined proposal is replayed separately."
        ),
    }
    return {
        "fixture": {
            "items": 2, "copies_per_item": 50, "occurrences": 100,
            "ids": ["rod-a#1..#50", "rod-b#1..#50"],
            "linear_pattern": {"dx_mm": 12, "dy_mm": 1, "dz_mm": 0.5},
            "polar_pattern": {"radius_mm": 75, "start_deg": 15},
            "density_kg_m3": 7850,
            "lengths_mm": [10, 12],
        },
        "modes": modes,
        "comparison": comparison,
        "whole_assembly_mass_properties": whole_assembly_mass,
        "peak_rss_kib": report_peak_rss_kib,
        "peak_rss_mib": report_peak_rss_kib / 1024.0,
        "memory_scope": "process high-water mark for imports, export probes and report/instancing measurements; the later whole-assembly diagnostic has separate high-water values",
    }


def main_entry() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    client = TestClient(main.app)
    capability_report = main._get_capabilities()
    source_files = {}
    for relative in (
        "cad_service/standard_parts.py", "cad_service/documents.py",
        "cad_service/main.py", "cad_service/assembly_report.py",
        "webui/src/components/CadWorkbench.tsx", "tests/test_standard_part_display_cache.py",
    ):
        path = ROOT / relative
        if path.is_file():
            source_files[relative] = digest(path.read_bytes())
    result = {
        "task": "16.001",
        "status": "draft_partial_not_integrated",
        "source_root": str(ROOT),
        "head": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current") or "detached",
        "source_diff_sha256": digest(subprocess.check_output([
            "git", "-C", str(ROOT), "diff", "--binary", "--", "cad_service", "webui/src", "tests",
        ])),
        "worktree_diff_sha256": digest(subprocess.check_output(["git", "-C", str(ROOT), "diff", "--binary"])),
        "source_files": source_files,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "trimesh": trimesh.__version__,
            "numpy": np.__version__,
            "manifold3d_available": sp._manifold3d is not None,
            "manifold3d_version": getattr(sp._manifold3d, "__version__", "unknown"),
            "cad_kernel": main.KERNEL,
            "kernel_detail": main._KERNEL_DETAIL,
            "exact_kernel_import_error": capability_report.get("exact_kernel", {}).get("import_error"),
            "native_libraries_all_required_present": capability_report.get("native_libraries", {}).get("all_required_present"),
            "step_capable": bool(main.STEP_CAPABLE),
            "standard_part_cache_limits": {
                "max_bytes": sp._STANDARD_PART_MESH_CACHE.max_bytes,
                "max_entry_bytes": sp._STANDARD_PART_MESH_CACHE.max_entry_bytes,
                "max_entries": sp._STANDARD_PART_MESH_CACHE.max_entries,
            },
            "export_cache_limits": {
                "max_bytes": main.MESH_EXPORT_CACHE.max_bytes,
                "max_entry_bytes": main.MESH_EXPORT_CACHE.max_entry_bytes,
            },
        },
        "commands": [
            "PYTHONPATH=. python -B docs/reports/16.001/replay.py --output docs/reports/16.001/evidence-worker.json",
            "PYTHONPATH=. python -B -m pytest tests/test_standard_part_display_cache.py tests/test_cad_thread_contract.py tests/test_thread_section.py tests/test_cad_catalog_contract.py -q",
            "cd webui && npx tsc --noEmit && npm run build",
        ],
        "export": export_evidence(client),
        "benchmark": benchmark_evidence(client),
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "output": str(output), "head": result["head"],
        "detailed_bytes_unchanged_after_switch": result["export"]["display_switch"]["detailed_bytes_unchanged_after_switch"],
        "ids_equal": result["benchmark"]["comparison"]["ids_equal"],
        "transforms_equal": result["benchmark"]["comparison"]["transforms_equal"],
        "bom_counts_equal": result["benchmark"]["comparison"]["bom_counts_equal"],
        "geometry_revisions_equal": result["benchmark"]["comparison"]["geometry_revisions_equal"],
        "peak_rss_mib": result["benchmark"]["peak_rss_mib"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main_entry())
