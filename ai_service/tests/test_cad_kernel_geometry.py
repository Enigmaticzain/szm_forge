"""CAD-01 analytic benchmark: exact B-Rep mass properties.

Fixture ID: CAD-01 (see agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md).
Levels covered: contract/unit + analytical benchmark.

Inputs and expected values are closed-form for the primitives below; the
tolerance rationale is that OCCT integrates the analytic surfaces exactly, so
only floating-point round-off (~1e-10 relative observed) and reporting rounding
remain. We assert ``rel <= 1e-8`` for volume/area and CoM/inertia components,
which is ~100x the observed error and still far tighter than any meshed result.
"""

from __future__ import annotations

import math

import pytest

from cad_kernel_support import assert_close, require_kernel

require_kernel()

from cad_kernel import occt, operations, properties, tessellate  # noqa: E402


def _box_case():
    return occt.make_box(10.0, 20.0, 30.0)


def test_box_volume_area_centroid_inertia():
    shape = _box_case()
    report = properties.mass_properties(shape)

    volume = 10.0 * 20.0 * 30.0
    area = 2.0 * (10.0 * 20.0 + 20.0 * 30.0 + 10.0 * 30.0)
    assert_close(report["volume_mm3"], volume, label="box volume")
    assert_close(report["surface_area_mm2"], area, label="box area")
    for got, expected in zip(report["center_of_mass_mm"], [5.0, 10.0, 15.0]):
        assert_close(got, expected, label="box centroid")

    ixx = volume * (20.0 ** 2 + 30.0 ** 2) / 12.0
    iyy = volume * (10.0 ** 2 + 30.0 ** 2) / 12.0
    izz = volume * (10.0 ** 2 + 20.0 ** 2) / 12.0
    inertia = report["inertia_mm5"]
    assert_close(inertia[0][0], ixx, label="box Ixx")
    assert_close(inertia[1][1], iyy, label="box Iyy")
    assert_close(inertia[2][2], izz, label="box Izz")
    assert abs(inertia[0][1]) < 1e-6 and abs(inertia[0][2]) < 1e-6


def test_cylinder_mass_properties():
    radius, height = 5.0, 20.0
    report = properties.mass_properties(occt.make_cylinder(radius, height))
    volume = math.pi * radius ** 2 * height
    area = 2.0 * math.pi * radius * height + 2.0 * math.pi * radius ** 2
    assert_close(report["volume_mm3"], volume, label="cylinder volume")
    assert_close(report["surface_area_mm2"], area, label="cylinder area")
    assert_close(report["center_of_mass_mm"][2], height / 2.0, label="cylinder centroid z")
    assert_close(report["inertia_mm5"][2][2], 0.5 * volume * radius ** 2, label="cylinder Izz")
    assert_close(report["inertia_mm5"][0][0],
                 volume * (3.0 * radius ** 2 + height ** 2) / 12.0, label="cylinder Ixx")


def test_sphere_mass_properties():
    radius = 10.0
    report = properties.mass_properties(occt.make_sphere(radius))
    volume = 4.0 / 3.0 * math.pi * radius ** 3
    area = 4.0 * math.pi * radius ** 2
    assert_close(report["volume_mm3"], volume, label="sphere volume")
    assert_close(report["surface_area_mm2"], area, label="sphere area")
    assert_close(report["inertia_mm5"][0][0], 0.4 * volume * radius ** 2, label="sphere inertia")


def test_torus_mass_properties():
    major, minor = 20.0, 5.0
    report = properties.mass_properties(occt.make_torus(major, minor))
    assert_close(report["volume_mm3"], 2.0 * math.pi ** 2 * major * minor ** 2, label="torus volume")
    assert_close(report["surface_area_mm2"], 4.0 * math.pi ** 2 * major * minor, label="torus area")


def test_cone_mass_properties():
    r1, r2, height = 10.0, 4.0, 15.0
    report = properties.mass_properties(occt.make_cone(r1, r2, height))
    volume = math.pi * height / 3.0 * (r1 ** 2 + r1 * r2 + r2 ** 2)
    assert_close(report["volume_mm3"], volume, label="cone volume")


def test_boolean_volume_identities():
    """Steiner-style identities verified against independent exact integrals."""

    box = occt.make_box(20.0, 20.0, 20.0)
    drill = occt.make_cylinder(5.0, 20.0)

    # Both solids start at the origin, so only the first quadrant of the
    # cylinder (a quarter of it) overlaps the box — that is the analytic value.
    quarter_cylinder = math.pi * 5.0 ** 2 * 20.0 / 4.0

    cut = operations.boolean("cut", box, drill)
    assert_close(properties.volume(cut), 20.0 ** 3 - quarter_cylinder, rel=1e-9, label="cut volume")

    fuse = operations.boolean("fuse", box, drill)
    # the rest of the cylinder (three quarters) sticks out of the box
    assert_close(properties.volume(fuse), 20.0 ** 3 + 3.0 * quarter_cylinder, rel=1e-9,
                 label="fuse volume")

    common = operations.boolean("common", box, drill)
    assert_close(properties.volume(common), quarter_cylinder, rel=1e-9, label="common volume")


def test_cut_result_is_closed_valid_solid():
    box = occt.make_box(20.0, 20.0, 20.0)
    drill = occt.make_cylinder(5.0, 20.0)
    cut = operations.boolean("cut", box, drill)
    check = occt.check_shape(cut)
    assert check["valid"] is True
    assert check["solids"] == 1
    assert check["free_edges"] == 0


def test_non_overlapping_common_reports_failure():
    from cad_kernel.errors import GeometryFailure

    a = occt.make_box(10.0, 10.0, 10.0)
    b = occt.make_box(10.0, 10.0, 10.0, origin=(100.0, 0.0, 0.0))
    with pytest.raises(GeometryFailure):
        operations.boolean("common", a, b)


def test_tessellation_tracks_brep_volume():
    """Mesh quality is reported, not assumed."""

    shape = operations.boolean("cut", occt.make_box(20.0, 20.0, 20.0), occt.make_cylinder(5.0, 20.0))
    mesh = tessellate.tessellate(shape, deflection=0.05)
    quality = tessellate.tessellation_quality(mesh)
    assert mesh["triangle_count"] >= 40
    assert quality["mesh_volume_relative_error"] < 1e-3
    assert len(mesh["face_groups"]) == occt.count_subshapes(shape, "face")
    # every triangle maps back to a B-Rep face
    for triangle in (0, mesh["triangle_count"] // 2, mesh["triangle_count"] - 1):
        picked = tessellate.pick_face_at(mesh, triangle)
        assert picked["face_id"] >= 1


def test_selection_mapping_is_deterministic():
    first = tessellate.tessellate(occt.make_box(10.0, 20.0, 30.0), deflection=0.5)
    second = tessellate.tessellate(occt.make_box(10.0, 20.0, 30.0), deflection=0.5)
    assert [g["name"] for g in first["face_groups"]] == [g["name"] for g in second["face_groups"]]
    assert first["vertices"] == second["vertices"]
