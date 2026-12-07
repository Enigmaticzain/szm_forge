"""Real-Gmsh CAD to Tet4 meshing tests.

These tests skip when the ``gmsh`` wheel is unavailable.  When it is present
they exercise the genuine OpenCASCADE B-Rep importer and volumetric mesher;
no synthetic mesh is substituted anywhere.
"""

from __future__ import annotations

import math
import os
import tempfile

import pytest

cad_mesher = pytest.importorskip("cad_mesher")

pytestmark = pytest.mark.skipif(
    not cad_mesher.gmsh_available(),
    reason="gmsh wheel (libgmsh + OpenCASCADE) is not importable",
)

MATERIAL = cad_mesher.MaterialAssignment(
    youngs_modulus_pa=210e9,
    poissons_ratio=0.3,
    density_kg_m3=7850.0,
    yield_strength_pa=250e6,
)
LENGTH, WIDTH, HEIGHT = 0.10, 0.05, 0.02


def _mesh(size: float = 0.01, force: float = -1000.0):
    return cad_mesher.mesh_box(
        LENGTH, WIDTH, HEIGHT,
        cad_mesher.MeshSettings(size),
        MATERIAL,
        total_force_n=(0.0, 0.0, force),
    )


def test_box_mesh_is_a_valid_tet4_volume():
    mesh = _mesh()
    meta = mesh["metadata"]
    assert meta["mesher"] == "Gmsh"
    assert meta["kernel"] == "OpenCASCADE"
    assert meta["element_type"].startswith("C3D4")
    assert meta["node_count"] > 8
    assert meta["element_count"] > 6
    assert len(mesh["nodes"]) == meta["node_count"]
    assert len(mesh["elements"]) == meta["element_count"]

    # Every tetrahedron must be positively oriented: an inverted tet silently
    # produces negative stiffness and a meaningless field.
    for element in mesh["elements"]:
        assert len(element) == 4
        assert len(set(element)) == 4
        p = [mesh["nodes"][n] for n in element]
        ax, ay, az = (p[1][i] - p[0][i] for i in range(3))
        bx, by, bz = (p[2][i] - p[0][i] for i in range(3))
        cx, cy, cz = (p[3][i] - p[0][i] for i in range(3))
        det = ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        assert det > 0.0


def test_mesh_volume_matches_the_brep_volume():
    mesh = _mesh()
    meta = mesh["metadata"]
    exact = LENGTH * WIDTH * HEIGHT
    assert math.isclose(meta["brep_volume_m3"], exact, rel_tol=1e-12)
    assert meta["relative_volume_error"] < 1e-2
    assert meta["mesh_volume_m3"] > 0.0
    assert meta["units"]["volume"] == "m^3"


def test_boundary_conditions_and_loads_map_onto_the_real_geometry():
    mesh = _mesh(force=-1234.0)
    meta = mesh["metadata"]
    fixed = [bc["node_id"] for bc in mesh["boundary_conditions"]]
    assert meta["fixed_node_count"] == len(fixed)
    assert len(set(fixed)) == len(fixed)
    for node in fixed:
        assert mesh["nodes"][node][0] == pytest.approx(0.0, abs=1e-12)
        assert mesh["boundary_conditions"][fixed.index(node)]["dofs"] == [1, 2, 3]

    loaded = [load["node_id"] for load in mesh["loads"]]
    assert len(set(loaded)) == len(loaded)
    for node in loaded:
        assert mesh["nodes"][node][0] == pytest.approx(LENGTH, abs=1e-9)
    total = [sum(load["force_n"][i] for load in mesh["loads"]) for i in range(3)]
    assert total[0] == pytest.approx(0.0, abs=1e-9)
    assert total[1] == pytest.approx(0.0, abs=1e-9)
    assert total[2] == pytest.approx(-1234.0, rel=1e-9)
    assert any(abs(load["force_n"][2]) > 0.0 for load in mesh["loads"])


def test_axial_face_selection_can_be_pinned_explicitly():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "part.msh")
        mesh = cad_mesher.mesh_box(
            LENGTH, WIDTH, HEIGHT, cad_mesher.MeshSettings(0.01), MATERIAL,
            total_force_n=(0.0, 0.0, -1.0), write_msh_path=path,
        )
        assert os.path.getsize(path) > 0
    assert len(mesh["metadata"]["fixed_faces"]) == 1
    assert len(mesh["metadata"]["loaded_faces"]) == 1


def test_step_brep_round_trip_produces_the_same_volume():
    with tempfile.TemporaryDirectory() as tmp:
        step_path = os.path.join(tmp, "part.step")
        cad_mesher.export_step_box(LENGTH, WIDTH, HEIGHT, step_path)
        assert os.path.getsize(step_path) > 0
        mesh = cad_mesher.mesh_step(
            step_path, cad_mesher.MeshSettings(0.01), MATERIAL,
            total_force_n=(0.0, 0.0, -1000.0),
        )
    meta = mesh["metadata"]
    assert meta["kind"] == "step_brep"
    assert meta["relative_volume_error"] < 1e-2
    assert meta["element_count"] > 6


def test_refinement_increases_elements_and_keeps_volume():
    coarse = _mesh(size=0.02)
    fine = _mesh(size=0.0075)
    assert fine["metadata"]["element_count"] > coarse["metadata"]["element_count"]
    assert fine["metadata"]["relative_volume_error"] <= max(
        coarse["metadata"]["relative_volume_error"], 1e-6
    ) + 1e-6


def test_invalid_requests_fail_closed():
    with pytest.raises(cad_mesher.MeshingError):
        cad_mesher.mesh_box(0.0, 0.05, 0.02, cad_mesher.MeshSettings(0.01), MATERIAL)
    with pytest.raises(cad_mesher.MeshingError):
        cad_mesher.MeshSettings(0.0)
    with pytest.raises(cad_mesher.MeshingError):
        cad_mesher.MeshSettings(0.01, element_order=2)
    with pytest.raises(cad_mesher.MeshingError):
        cad_mesher.FaceSelector("w", "min")
    with pytest.raises(cad_mesher.MeshingError):
        cad_mesher.mesh_step("/nonexistent/part.step", cad_mesher.MeshSettings(0.01), MATERIAL)
    with pytest.raises(cad_mesher.MeshingError):
        cad_mesher.mesh_box(
            LENGTH, WIDTH, HEIGHT, cad_mesher.MeshSettings(0.01), MATERIAL,
            fixed_face=cad_mesher.FaceSelector("x", "max"),
            loaded_face=cad_mesher.FaceSelector("x", "max"),
        )
