"""Verify centered cylinder/tube geometry on exact and mesh export routes."""
from __future__ import annotations

from io import BytesIO
from math import pi
from pathlib import Path
import tempfile

import pytest
import trimesh
from fastapi.testclient import TestClient

from cad_service.main import STEP_CAPABLE, app


client = TestClient(app)


@pytest.mark.parametrize(
    ("spec", "expected_xy", "height", "volume"),
    [
        ({"kind": "cylinder", "radius": 5, "height": 10}, 10, 10, pi * 25 * 10),
        ({"kind": "tube", "outer_radius": 6, "inner_radius": 2, "height": 10}, 12, 10, pi * (36 - 4) * 10),
    ],
    ids=["cylinder", "tube"],
)
def test_centered_primitives_export_stl_ply_and_step(spec, expected_xy, height, volume):
    # STL on an exact host uses the B-Rep tessellator; PLY uses the equivalent
    # mesh definition. Both must describe the same centered solid.
    for file_type in ("stl", "ply"):
        response = client.post("/cad/export", json={"spec": spec, "format": file_type})
        assert response.status_code == 200, response.text
        mesh = trimesh.load_mesh(BytesIO(response.content), file_type=file_type)
        assert mesh.is_volume
        # Polygonal tessellation approximates circular extrema; z is exact.
        assert mesh.bounds[:, 0] == pytest.approx([-expected_xy / 2, expected_xy / 2], abs=0.02)
        assert mesh.bounds[:, 1] == pytest.approx([-expected_xy / 2, expected_xy / 2], abs=0.02)
        assert mesh.bounds[:, 2] == pytest.approx([-height / 2, height / 2], abs=1e-3)

    mass = client.post("/cad/mass-properties", json={"spec": spec})
    assert mass.status_code == 200, mass.text
    assert mass.json()["center_of_mass_mm"][2] == pytest.approx(0, abs=1e-6)
    # The exact kernel reports analytic volume; the polygonal fallback is a
    # bounded approximation of circular faces at its fixed 64-section mesh.
    assert mass.json()["volume_mm3"] == pytest.approx(volume, rel=1e-8 if STEP_CAPABLE else 0.002)

    step = client.post("/cad/export", json={"spec": spec, "format": "step"})
    if not STEP_CAPABLE:
        assert step.status_code == 501, step.text
        assert step.json()["detail"]["capability"] == "exact_step_export"
        return

    assert step.status_code == 200, step.text
    assert step.headers["x-szm-geometry-representation"] == "exact_brep"
    assert b"ISO-10303-21" in step.content[:512]

    # Reopen with the independent OCP STEP reader and compare its exact bounds.
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    with tempfile.TemporaryDirectory(prefix="szm-primitive-step-") as temp_dir:
        step_path = Path(temp_dir) / "primitive.step"
        step_path.write_bytes(step.content)
        reader = STEPControl_Reader()
        assert reader.ReadFile(str(step_path)) == IFSelect_RetDone
        assert reader.TransferRoots() > 0
        shape = reader.OneShape()
        assert not shape.IsNull()
        assert BRepCheck_Analyzer(shape).IsValid()

        bounds = Bnd_Box()
        BRepBndLib.Add_s(shape, bounds)
        xmin, ymin, zmin, xmax, ymax, zmax = bounds.Get()
        assert (xmax - xmin, ymax - ymin, zmax - zmin) == pytest.approx(
            (expected_xy, expected_xy, height), abs=1e-4
        )
        assert (zmin, zmax) == pytest.approx((-height / 2, height / 2), abs=1e-4)

        properties = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, properties)
        assert properties.Mass() == pytest.approx(volume, rel=1e-8)
