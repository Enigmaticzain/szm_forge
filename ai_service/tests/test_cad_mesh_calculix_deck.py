"""Deck generation from a *real* CAD mesh (Gmsh) for the CalculiX adapter.

The deck is not executed here (no ``ccx`` in the verification environment); the
test asserts the deterministic deck matches the mesh topology, material, boundary
conditions and loads exactly, so the only unverified step is CalculiX itself.
"""

from __future__ import annotations

import math

import pytest

cad_mesher = pytest.importorskip("cad_mesher")
calculix_fea = pytest.importorskip("calculix_fea")

pytestmark = pytest.mark.skipif(
    not cad_mesher.gmsh_available(),
    reason="gmsh wheel (libgmsh + OpenCASCADE) is not importable",
)


def _mesh_and_deck():
    material = cad_mesher.MaterialAssignment(210e9, 0.3, 7850.0, 250e6)
    mesh = cad_mesher.mesh_box(
        0.10, 0.05, 0.02, cad_mesher.MeshSettings(0.02), material,
        total_force_n=(0.0, 0.0, -1000.0),
    )
    model = calculix_fea.validate_static_model({
        **{key: mesh[key] for key in ("nodes", "elements", "boundary_conditions", "loads")},
        "youngs_modulus_pa": material.youngs_modulus_pa,
        "poissons_ratio": material.poissons_ratio,
        "density_kg_m3": material.density_kg_m3,
        "yield_strength_pa": material.yield_strength_pa,
    })
    return mesh, model, calculix_fea.build_calculix_deck(model)


def test_deck_encodes_the_real_gmsh_mesh_topology():
    mesh, model, deck = _mesh_and_deck()
    assert len(model.nodes) == len(mesh["nodes"])
    assert len(model.elements) == len(mesh["elements"])

    node_lines = []
    element_lines = []
    section = None
    for raw in deck.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("*"):
            section = line.split(",")[0].upper()
            continue
        if section == "*NODE":
            node_lines.append(line)
        elif section == "*ELEMENT":
            element_lines.append(line)

    assert len(node_lines) == len(mesh["nodes"])
    assert len(element_lines) == len(mesh["elements"])

    # Node coordinates round-trip at the deck's 12-significant-digit precision.
    for index, line in enumerate(node_lines):
        parts = [part.strip() for part in line.split(",")]
        assert int(parts[0]) == index + 1  # CalculiX node ids are 1-based
        expected = mesh["nodes"][index]
        for axis, value in enumerate(parts[1:4]):
            assert math.isclose(float(value), expected[axis], rel_tol=5e-12, abs_tol=1e-12)


def test_deck_encodes_material_boundary_conditions_and_loads():
    mesh, model, deck = _mesh_and_deck()
    upper = deck.upper()
    assert "*MATERIAL" in upper and "*ELASTIC" in upper
    assert "210000000000" in deck  # E in Pa, not GPa
    assert "*BOUNDARY" in upper and "*CLOAD" in upper

    fixed_lines = []
    load_lines = []
    section = None
    for raw in deck.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("*"):
            section = line.split(",")[0].upper()
            continue
        if section == "*BOUNDARY":
            fixed_lines.append(line)
        elif section == "*CLOAD":
            load_lines.append(line)

    # CalculiX writes one *BOUNDARY line per constrained DOF.
    fixed_nodes = {int(line.split(",")[0]) for line in fixed_lines}
    assert fixed_nodes == {bc["node_id"] + 1 for bc in mesh["boundary_conditions"]}
    assert len(fixed_lines) == 3 * len(mesh["boundary_conditions"])

    # One *CLOAD line per non-zero force component; all loads here are -Z.
    assert len(load_lines) == len([load for load in mesh["loads"]
                                   for value in load["force_n"] if value != 0.0])
    assert math.isclose(
        sum(float(line.split(",")[2]) for line in load_lines), -1000.0, rel_tol=1e-9
    )
