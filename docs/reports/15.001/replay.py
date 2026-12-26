#!/usr/bin/env python3
"""Replay 15.001 from the repository root with the CAD Python environment."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from fastapi import HTTPException

from cad_service import standard_parts as sp

TOL_MM = 1e-6


def close(actual: float, expected: float) -> None:
    assert abs(actual - expected) <= TOL_MM, (actual, expected, TOL_MM)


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

    evidence: dict[str, Any] = {
        "status": "pass",
        "tolerance_mm": TOL_MM,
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
