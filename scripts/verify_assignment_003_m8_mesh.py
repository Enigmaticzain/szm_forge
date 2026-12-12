#!/usr/bin/env python3
"""Independently measure both handed M8 threaded-rod PLY meshes.

The check queries the supported CAD service endpoint, reloads the exported PLY with
trimesh, fits the helical crest phase across 137 independent axial cross-sections,
and checks the major diameter, span, fitted pitch, and signed winding. It deliberately
measures the mesh instead of trusting the standard-part metadata.

Run from the repository root with the CAD test dependencies installed, for example:
  PYTHONPATH=.:ai_service .venv/bin/python scripts/verify_assignment_003_m8_mesh.py
"""
from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ai_service"))

from fastapi.testclient import TestClient  # noqa: E402
from cad_service.main import app  # noqa: E402

ROD_LENGTH_MM = 20.0
NOMINAL_MAJOR_DIAMETER_MM = 8.0
NOMINAL_PITCH_MM = 1.25
SECTION_Z_MM = np.linspace(1.5, 18.5, 137)
CREST_RADIUS_THRESHOLD_MM = 3.95


def measure_hand(client: TestClient, left_hand: bool) -> dict[str, object]:
    hand = "left" if left_hand else "right"
    spec_response = client.post(
        "/cad/standard-part",
        json={
            "part": "threaded_rod",
            "params": {"size": "M8", "length": ROD_LENGTH_MM, "left_hand": left_hand},
        },
    )
    assert spec_response.status_code == 200, spec_response.text
    spec = spec_response.json()

    mesh_response = client.post(
        "/cad/export", json={"spec": spec["spec"], "format": "ply"}
    )
    assert mesh_response.status_code == 200, mesh_response.text
    mesh = trimesh.load_mesh(BytesIO(mesh_response.content), file_type="ply")

    phase_angles: list[float] = []
    outer_radii: list[float] = []
    for z_mm in SECTION_Z_MM:
        segments = trimesh.intersections.mesh_plane(
            mesh, plane_normal=[0.0, 0.0, 1.0], plane_origin=[0.0, 0.0, float(z_mm)]
        )
        xy = segments.reshape(-1, 3)[:, :2]
        radii = np.linalg.norm(xy, axis=1)
        crest = xy[radii > CREST_RADIUS_THRESHOLD_MM]
        assert len(crest), f"{hand}: no major-diameter crest at z={z_mm:.6f} mm"
        crest_center = crest.mean(axis=0)
        phase_angles.append(float(np.arctan2(crest_center[1], crest_center[0])))
        outer_radii.append(float(radii.max()))

    unwrapped_phase = np.unwrap(phase_angles)
    slope, intercept = np.polyfit(SECTION_Z_MM, unwrapped_phase, 1)
    fitted_phase = slope * SECTION_Z_MM + intercept
    residual_sum = float(np.sum((unwrapped_phase - fitted_phase) ** 2))
    total_sum = float(np.sum((unwrapped_phase - unwrapped_phase.mean()) ** 2))
    fit_r_squared = 1.0 - residual_sum / total_sum
    fitted_pitch_mm = 2.0 * np.pi / abs(float(slope))
    turns_over_full_rod = abs(float(slope)) * ROD_LENGTH_MM / (2.0 * np.pi)
    major_diameter_range_mm = [2.0 * min(outer_radii), 2.0 * max(outer_radii)]

    report: dict[str, object] = {
        "hand": hand,
        "declared_pitch_mm": spec["computed"]["pitch_mm"],
        "mesh_bounds_mm": mesh.bounds.tolist(),
        "mesh_extents_mm": mesh.extents.tolist(),
        "triangles": len(mesh.faces),
        "watertight": bool(mesh.is_watertight),
        "section_fit_pitch_mm": fitted_pitch_mm,
        "signed_phase_slope_rad_per_mm": float(slope),
        "phase_fit_r_squared": fit_r_squared,
        "cross_section_major_diameter_range_mm": major_diameter_range_mm,
        "full_rod_turns_from_fit": turns_over_full_rod,
    }

    assert np.allclose(mesh.extents, [8.0, 8.0, ROD_LENGTH_MM], atol=1e-8), report
    assert np.allclose(
        major_diameter_range_mm,
        [NOMINAL_MAJOR_DIAMETER_MM, NOMINAL_MAJOR_DIAMETER_MM],
        atol=1e-8,
    ), report
    assert abs(fitted_pitch_mm - NOMINAL_PITCH_MM) < 0.001, report
    assert (float(slope) > 0.0) != left_hand, report
    assert fit_r_squared > 0.99, report
    assert abs(turns_over_full_rod - ROD_LENGTH_MM / NOMINAL_PITCH_MM) < 0.01, report
    assert bool(mesh.is_watertight), report
    return report


def main() -> int:
    with TestClient(app) as client:
        reports = [measure_hand(client, left_hand=False), measure_hand(client, left_hand=True)]
    print(
        json.dumps(
            {
                "measurement": "exported M8 PLY cross-sections (137 planes, z=1.5..18.5 mm)",
                "mesh_loader": f"trimesh {trimesh.__version__}",
                "numpy": np.__version__,
                "result": "PASS",
                "hands": reports,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
