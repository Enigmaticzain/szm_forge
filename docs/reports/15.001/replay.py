#!/usr/bin/env python3
"""Replay 15.001 from the repository root with the CAD Python environment."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from fastapi import HTTPException

from cad_service import standard_parts as sp

TOL_MM = 1e-6
MESH_TOL_MM = 1e-5


def close(actual: float, expected: float, tolerance: float = TOL_MM) -> None:
    assert abs(actual - expected) <= tolerance, (actual, expected, tolerance)


def _mesh_crest_centers(
    mesh: trimesh.Trimesh,
    angle_deg: float,
    r_major: float,
    r_minor: float,
    lead: float,
) -> list[float]:
    """Independently extract crest plateaus from one labelled ridge mesh."""
    depth = r_major - r_minor
    phi = math.radians(angle_deg)
    radial = np.array([math.cos(phi), math.sin(phi), 0.0])
    normal = np.array([-math.sin(phi), math.cos(phi), 0.0])
    segments = trimesh.intersections.mesh_plane(mesh, plane_normal=normal, plane_origin=[0, 0, 0])
    if segments is None or len(segments) == 0:
        return []
    p0, p1 = segments[:, 0, :], segments[:, 1, :]
    r0, r1 = p0 @ radial, p1 @ radial
    z0, z1 = p0[:, 2], p1[:, 2]
    mask = (
        (r0 >= r_major - 0.08 * depth) & (r1 >= r_major - 0.08 * depth)
        & (r0 <= r_major + 0.1 * depth) & (r1 <= r_major + 0.1 * depth)
        & (z0 >= -1e-4) & (z1 >= -1e-4) & (z0 <= 10.0 + 1e-4) & (z1 <= 10.0 + 1e-4)
    )
    intervals: list[tuple[float, float]] = []
    for a, b in zip(z0[mask], z1[mask]):
        lo, hi = sorted((float(a), float(b)))
        if hi - lo >= 1e-5:
            intervals.append((lo, hi))
    intervals.sort()
    merged: list[list[float]] = []
    for lo, hi in intervals:
        if merged and lo <= merged[-1][1] + lead * 0.08:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    inner = [(lo, hi) for lo, hi in merged if lo > lead * 0.05 and hi < 10.0 - lead * 0.05]
    if not inner:
        return []
    max_width = max(hi - lo for lo, hi in inner)
    return [0.5 * (lo + hi) for lo, hi in inner if hi - lo >= 0.4 * max_width]


def _measure_labelled_ridges() -> list[dict[str, Any]]:
    """Measure lead on separate ridge meshes, not on the nominal trace formula."""
    pitch = 1.25
    lead = 2.0 * pitch
    profile, r_major, r_minor = sp._thread_profile("iso", 8.0, pitch)
    profile[[0, 3], 0] -= max(0.01, r_minor * 0.003)
    clip = trimesh.creation.cylinder(radius=r_major + 0.5, height=10.0, sections=96)
    clip.apply_translation([0, 0, 5.0])
    evidence: list[dict[str, Any]] = []
    for left_hand in (False, True):
        for start_index in (0, 1):
            ridge = sp._helical_sweep(profile, lead, 15.0, spt=16, left_hand=left_hand)
            ridge.apply_translation([0, 0, -lead])
            ridge.apply_transform(trimesh.transformations.rotation_matrix(
                2.0 * math.pi * start_index / 2.0, [0, 0, 1]))
            ridge = trimesh.boolean.intersection([ridge, clip], engine="manifold")
            angles = (0.0, 90.0, 180.0, 270.0, 360.0)
            center_sets = [_mesh_crest_centers(ridge, angle, r_major, r_minor, lead) for angle in angles]
            assert all(len(centers) >= 2 for centers in center_sets), (left_hand, start_index, center_sets)
            for centers in center_sets:
                for first, second in zip(centers, centers[1:]):
                    close(second - first, lead, MESH_TOL_MM)
            # Follow the same turn by nearest crest at each successive quarter turn.
            # A single ridge has no other start with which to confuse the sequence.
            sequence = [center_sets[0][len(center_sets[0]) // 2]]
            for centers in center_sets[1:]:
                sequence.append(min(centers, key=lambda z: abs(z - sequence[-1])))
            signed_advance = sequence[-1] - sequence[0]
            close(signed_advance, -lead if left_hand else lead, MESH_TOL_MM)
            evidence.append({
                "hand": "left" if left_hand else "right",
                "start_index": start_index,
                "angles_deg": list(angles),
                "crest_z_mm": sequence,
                "signed_advance_mm": signed_advance,
                "measured_lead_from_spacings_mm": [
                    second - first for first, second in zip(center_sets[0], center_sets[0][1:])
                ],
                "method": "independent trimesh.mesh_plane intersections on one labelled ridge",
            })
    return evidence


def main() -> None:
    started = time.perf_counter()
    fixtures = sp.thread_profile_fixtures()
    single = sp.thread_axial_section("M8", 10.0)
    two = sp.thread_axial_section(fixtures["synthetic_two_start_m8"])
    left = sp.thread_axial_section(fixtures["synthetic_two_start_m8"], left_hand=True)

    close(single["nominal"]["pitch_mm"], 1.25)
    close(single["nominal"]["lead_mm"], 1.25)
    close(two["nominal"]["pitch_mm"], 1.25)
    close(two["nominal"]["lead_mm"], 2.50)
    close(two["measured"]["pitch_mm"], 1.25)
    for slice_data in two["slices"]:
        for start_section in slice_data["start_sections"]:
            close(start_section["measured"]["pitch_mm"], 1.25)
            close(start_section["measured"]["lead_mm"], 2.50)
    assert single["nominal"]["root_radius_mm"] is None
    assert single["nominal"]["root_radius_label"] == "unknown"
    assert single["nominal"]["root_radius"]["label"] == "unknown"
    assert single["width_at_reference"]["axial_measurement_direction"] == "+z"
    close(single["measured"]["thread_width_mm"], 0.625)
    close(single["measured"]["crest_shift_0_to_90_mm"], 0.3125)
    close(left["start_traces"][0]["signed_advance_mm"], -2.50)
    for trace in two["start_traces"]:
        close(trace["signed_advance_mm"], 2.50)
        close(trace["measured_lead_mm"], 2.50)
        close(trace["measured_lead_from_slice_mm"], 2.50)
        samples = {sample["angle_deg"]: sample["crest_z_mm"] for sample in trace["samples"]}
        assert {0.0, 90.0, 360.0}.issubset(samples)

    for name, internal in (("external_m8", False), ("internal_m8", True)):
        section = sp.thread_axial_section(fixtures[name])
        assert section["schema"] == "szm.thread-axial-section/1"
        assert section["engineering_record"]["schema"] == "szm.thread-profile/1"
        assert section["nominal"]["internal"] is internal

    base = fixtures["synthetic_two_start_m8"]
    invalid = {
        "inverted_major_pitch": {**base, "pitch_diameter_mm": 9.0},
        "inverted_pitch_minor": {**base, "minor_diameter_mm": 7.5},
        "zero_pitch": {**base, "pitch_mm": 0.0},
        "infeasible_root_radius": {**base, "root_radius_mm": 100.0},
    }
    rejected: dict[str, int] = {}
    good_fingerprint = single["fingerprint"]
    for name, profile in invalid.items():
        try:
            sp.make_thread_profile_record(profile)
        except HTTPException as exc:
            rejected[name] = exc.status_code
            assert exc.status_code == 422
        else:
            raise AssertionError(f"invalid profile accepted: {name}")
    assert single["fingerprint"] == good_fingerprint

    mesh, meta = sp.thread_solid("M8", 10.0, starts=2)
    assert mesh.is_watertight
    close(meta["thread_section"]["mesh_check"]["pitch_mm"], 1.25)
    close(meta["thread_section"]["mesh_check"]["lead_mm"], 2.50)
    mesh_start_traces = _measure_labelled_ridges()

    # A fit-class-only edit must invalidate dependent section results even though
    # the nominal geometry and pitch/lead stay unchanged.
    plain_spec = sp.ThreadSpec(kind="thread", size="M8", length=10.0, tolerance_class=None)
    fit_spec = sp.ThreadSpec(kind="thread", size="M8", length=10.0, tolerance_class="6g")
    _, plain_meta = sp.build_standard(plain_spec)
    _, fit_meta = sp.build_standard(fit_spec)
    plain_section = plain_meta["thread_section"]
    fit_section = fit_meta["thread_section"]
    assert plain_section["fingerprint"] != fit_section["fingerprint"]
    assert plain_section["engineering_record"]["revision"] != fit_section["engineering_record"]["revision"]
    assert fit_section["nominal"]["fit_class"] == "6g"
    assert fit_section["nominal"]["pitch_mm"] == plain_section["nominal"]["pitch_mm"]
    assert fit_section["nominal"]["lead_mm"] == plain_section["nominal"]["lead_mm"]

    evidence: dict[str, Any] = {
        "status": "pass",
        "tolerance_mm": TOL_MM,
        "mesh_tolerance_mm": MESH_TOL_MM,
        "single_m8": {
            "pitch_mm": single["nominal"]["pitch_mm"],
            "lead_mm": single["nominal"]["lead_mm"],
            "shift_0_to_90_mm": single["measured"]["crest_shift_0_to_90_mm"],
            "root_radius_label": single["nominal"]["root_radius_label"],
            "reference_width_mm": single["measured"]["thread_width_mm"],
        },
        "synthetic_two_start": {
            "pitch_mm": two["nominal"]["pitch_mm"],
            "lead_mm": two["nominal"]["lead_mm"],
            "signed_advances_mm": [t["signed_advance_mm"] for t in two["start_traces"]],
            "left_signed_advances_mm": [t["signed_advance_mm"] for t in left["start_traces"]],
            "slice_leads_mm": [t["measured_lead_from_slice_mm"] for t in two["start_traces"]],
        },
        "rejected_http_status": rejected,
        "last_good_fingerprint_unchanged": single["fingerprint"] == good_fingerprint,
        "mesh_start_traces": mesh_start_traces,
        "fit_class_invalidation": {
            "fingerprint_changed": plain_section["fingerprint"] != fit_section["fingerprint"],
            "revision_changed": plain_section["engineering_record"]["revision"] != fit_section["engineering_record"]["revision"],
            "fit_class": fit_section["nominal"]["fit_class"],
        },
        "mesh": {
            "watertight": mesh.is_watertight,
            "triangles": len(mesh.faces),
            "pitch_mm": meta["thread_section"]["mesh_check"]["pitch_mm"],
            "lead_mm": meta["thread_section"]["mesh_check"]["lead_mm"],
        },
        "section_json_bytes": len(json.dumps(two, separators=(",", ":")).encode()),
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 3),
    }
    print(json.dumps(evidence, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
