"""Feature graph: dependencies, recompute, editing, suppression, naming.

Levels covered: contract/unit + analytical benchmark (volumes) + integration
(document -> recompute -> measured result -> export).
"""

from __future__ import annotations

import json
import math

import pytest

from cad_kernel_support import assert_close, require_kernel

require_kernel()

from cad_kernel.document import KernelDocument  # noqa: E402
from cad_kernel.sketch import Sketch  # noqa: E402


def _plate_with_hole() -> tuple[KernelDocument, str, str]:
    document = KernelDocument("plate")
    plate = document.add_box(60.0, 40.0, 10.0, name="Plate")
    hole = document.add_hole(plate.id, (10.0, 10.0, 0.0), 4.0, name="Hole")
    report = document.recompute()
    assert report["status"] == "ok", report
    return document, plate.id, hole.id


def test_recompute_reports_each_feature():
    document, plate_id, hole_id = _plate_with_hole()
    states = {entry["id"]: entry["status"] for entry in document.last_recompute()["features"]}
    assert states[plate_id] == "ok"
    assert states[hole_id] == "ok"
    assert document.last_recompute()["failed"] == []


def test_driving_dimension_edit_updates_downstream_geometry():
    document, plate_id, hole_id = _plate_with_hole()
    report = document.edit_parameter(plate_id, {"dz": 20.0})
    assert report["status"] == "ok"
    expected = 60.0 * 40.0 * 20.0 - math.pi * 16.0 * 20.0
    assert_close(document.mass_properties(hole_id)["volume_mm3"], expected, rel=1e-9,
                 label="edited volume")
    # the edit recomputed the hole as well
    assert [entry["id"] for entry in report["features"]] == [plate_id, hole_id]


def test_topology_names_survive_dimension_edits():
    document, plate_id, hole_id = _plate_with_hole()
    before = document.topology_report(hole_id)
    assert before["faces"] == 7
    document.edit_parameter(plate_id, {"dx": 80.0})
    after = document.topology_report(hole_id)
    assert after["selection_stable"] is True, (after["created"], after["removed"])
    assert len(after["persistent"]) == 7


def test_parameter_edit_error_is_localised_not_silent():
    document, plate_id, hole_id = _plate_with_hole()
    # an impossible hole radius must fail at the hole feature only
    report = document.edit_parameter(hole_id, {"radius": -2.0})
    assert report["status"] == "error"
    entry = next(item for item in report["features"] if item["id"] == hole_id)
    assert entry["status"] == "error"
    assert entry["code"] in {"geometry_failure", "unexpected_error", "topology_failure"}
    # the unaffected upstream feature stays valid and still has geometry
    upstream = document.feature(plate_id)
    assert upstream.state["status"] == "ok"
    assert document.body(plate_id) is not None
    # dependents of a failed feature are skipped with an explanation
    downstream_document = KernelDocument("skip")
    base = downstream_document.add_box(20.0, 20.0, 20.0)
    hole = downstream_document.add_hole(base.id, (10.0, 10.0, 0.0), 2.0)
    fillet = downstream_document.add_fillet(hole.id, 1.0, where={"type": "line"})
    downstream_document.recompute()
    downstream_document.edit_parameter(base.id, {"dx": 0.0})
    report = downstream_document.last_recompute()
    states = {item["id"]: item["status"] for item in report["features"]}
    assert states[base.id] == "error"
    assert states[hole.id] == "skipped"
    assert states[fillet.id] == "skipped"


def test_suppression_rolls_back_geometry():
    document, _, hole_id = _plate_with_hole()
    report = document.set_suppressed(hole_id, True)
    assert report["status"] == "ok"
    assert document.feature(hole_id).state["status"] == "suppressed"
    with pytest.raises(Exception):
        document.body(hole_id)
    document.set_suppressed(hole_id, False)
    assert_close(document.mass_properties(hole_id)["volume_mm3"],
                 60.0 * 40.0 * 10.0 - math.pi * 16.0 * 10.0, rel=1e-9)


def test_boolean_feature_and_dependencies():
    document = KernelDocument("boolean")
    block = document.add_box(20.0, 20.0, 20.0)
    pin = document.add_cylinder(5.0, 20.0)
    cut = document.add_boolean("cut", block.id, pin.id)
    document.recompute()
    assert document.dependencies(cut.id) == [block.id, pin.id]
    assert set(document.dependents(block.id)) == {cut.id}
    # cylinder and box share the origin, so a quarter of the pin lies inside
    quarter_pin = math.pi * 25.0 * 20.0 / 4.0
    assert_close(document.mass_properties(cut.id)["volume_mm3"],
                 20.0 ** 3 - quarter_pin, rel=1e-9)


def test_fillet_chamfer_shell_are_valid_solids():
    document = KernelDocument("blends")
    block = document.add_box(40.0, 40.0, 20.0)
    fillet = document.add_fillet(block.id, 3.0, where={"type": "line"})
    document.recompute()
    assert document.feature(fillet.id).state["status"] == "ok", document.feature(fillet.id).state
    fused_volume = document.mass_properties(fillet.id)["volume_mm3"]
    assert fused_volume < 40.0 * 40.0 * 20.0
    assert fillet and fused_volume > 0.9 * 40.0 * 40.0 * 20.0

    document2 = KernelDocument("chamfer")
    base = document2.add_box(30.0, 30.0, 10.0)
    chamfer = document2.add_chamfer(base.id, 2.0, where={"type": "line"})
    document2.recompute()
    assert document2.feature(chamfer.id).state["status"] == "ok", document2.feature(chamfer.id).state

    document3 = KernelDocument("shell")
    box = document3.add_box(50.0, 50.0, 30.0)
    shell = document3.add_shell(box.id, 2.0, opening_face_ids=[1])
    document3.recompute()
    assert document3.feature(shell.id).state["status"] == "ok", document3.feature(shell.id).state
    volume = document3.mass_properties(shell.id)["volume_mm3"]
    assert 0 < volume < 50.0 * 50.0 * 30.0


def test_extrude_and_revolve_from_constrained_sketches():
    document = KernelDocument("sketch-features")

    rectangle = Sketch(name="Plate profile")
    rectangle.add_rectangle(50.0, 30.0)
    solution = rectangle.solve()
    assert solution["status"] == "fully_constrained"
    extrude = document.add_extrude(rectangle, 12.0)

    circle_profile = Sketch(name="Ring profile")
    centre = circle_profile.add_point(20.0, 0.0, fixed=True)
    circle_profile.add_circle(centre, 5.0)
    document.add_revolve(circle_profile, 360.0)

    document.recompute()
    states = [entry["status"] for entry in document.last_recompute()["features"]]
    assert states[0] == "ok", document.feature(extrude.id).state
    assert_close(document.mass_properties(extrude.id)["volume_mm3"], 50.0 * 30.0 * 12.0, rel=1e-9)
    # A revolved circle is a torus-like solid
    revolve_feature = document.features[-1]
    # revolution of a 5 mm circle whose centre is 20 mm from the axis -> torus
    assert_close(document.mass_properties(revolve_feature.id)["volume_mm3"],
                 2.0 * math.pi ** 2 * 20.0 * 5.0 ** 2, rel=1e-6)


def test_loft_between_two_sections():
    document = KernelDocument("loft")
    lower = Sketch(name="lower")
    lower.add_rectangle(20.0, 20.0)
    upper = Sketch(name="upper")
    centre = upper.add_point(0.0, 0.0, fixed=True)
    upper.add_circle(centre, 8.0)
    loft = document.add_loft([lower, upper], offsets=[0.0, 15.0])
    document.recompute()
    state = document.feature(loft.id).state
    assert state["status"] == "ok", state
    volume = document.mass_properties(loft.id)["volume_mm3"]
    # frustum-like solid: volume lies between the two section areas x height
    assert 20.0 * 20.0 * 15.0 * 0.5 < volume < 20.0 * 20.0 * 15.0


def test_sweep_along_polyline():
    document = KernelDocument("sweep")
    profile = Sketch(name="profile")
    centre = profile.add_point(0.0, 0.0, fixed=True)
    profile.add_circle(centre, 2.0)
    sweep = document.add_sweep(profile, [[0, 0, 0], [0, 0, 20], [20, 0, 20]])
    document.recompute()
    state = document.feature(sweep.id).state
    assert state["status"] == "ok", state
    assert document.mass_properties(sweep.id)["volume_mm3"] > 0


def test_invalid_sketch_feature_reports_actionable_error():
    document = KernelDocument("open-profile")
    sketch = Sketch(name="open")
    a = sketch.add_point(0.0, 0.0)
    b = sketch.add_point(10.0, 0.0)
    sketch.add_line(a, b)
    feature = document.add_extrude(sketch, 5.0)
    document.recompute()
    state = document.feature(feature.id).state
    assert state["status"] == "error"
    assert state["code"] == "invalid_profile"
    assert any("open profile" in message for message in state["diagnostics"])


def test_document_round_trip_preserves_feature_graph(tmp_path):
    document, plate_id, hole_id = _plate_with_hole()
    payload = json.loads(json.dumps(document.to_dict()))
    reopened = KernelDocument.from_dict(payload)
    assert [feature.kind for feature in reopened.features] == [f.kind for f in document.features]
    assert reopened.features[1].params["radius"] == 4.0
    report = reopened.recompute()
    assert report["status"] == "ok", report
    assert_close(reopened.mass_properties(hole_id)["volume_mm3"],
                 document.mass_properties(hole_id)["volume_mm3"], rel=1e-12)


def test_delete_with_dependents_is_refused():
    from cad_kernel.errors import KernelError

    document, plate_id, _ = _plate_with_hole()
    with pytest.raises(KernelError):
        document.delete_feature(plate_id)


def test_mass_properties_with_density_reports_mass():
    document = KernelDocument("density")
    block = document.add_box(10.0, 10.0, 10.0)
    document.recompute()
    report = document.mass_properties(block.id, density_kg_m3=7850.0)
    assert_close(report["mass_kg"], 1000.0 * 1e-9 * 7850.0, rel=1e-9, label="steel mass")
    assert report["units"]["inertia"] == "kg*mm^2"


# ---------------------------------------------------------------------------
# Invalid edits must fail loudly and must not keep serving stale geometry
# ---------------------------------------------------------------------------


def test_negative_dimension_is_reported_and_blocks_dependents():
    document, plate_id, hole_id = _plate_with_hole()
    report = document.edit_parameter(plate_id, {"dz": -5.0})
    assert report["status"] == "error"
    states = {entry["id"]: entry for entry in report["features"]}
    assert states[plate_id]["status"] == "error"
    assert states[plate_id]["code"] == "geometry_failure"
    assert "greater than 0 mm" in states[plate_id]["message"]
    assert states[plate_id]["diagnostics"]
    assert states[hole_id]["status"] == "skipped"
    assert states[hole_id]["blocked_by"] == [plate_id]
    assert states[hole_id]["code"] if "code" in states[hole_id] else True

    # the stale body of the dependent feature must be gone, not silently reused
    from cad_kernel.errors import KernelError

    with pytest.raises(KernelError):
        document.body(hole_id)
    topology = document.topology_report(hole_id)
    assert topology["geometry_available"] is False
    assert topology["stale"] is True


def test_recovery_after_invalid_edit_restores_geometry():
    document, plate_id, hole_id = _plate_with_hole()
    document.edit_parameter(plate_id, {"dz": -5.0})
    report = document.edit_parameter(plate_id, {"dz": 25.0})
    assert report["status"] == "ok", report
    assert document.topology_report(hole_id)["geometry_available"] is True
    volume = document.mass_properties(hole_id)["volume_mm3"]
    assert_close(volume, 60.0 * 40.0 * 25.0 - math.pi * 4.0 ** 2 * 25.0, rel=1e-9, label="recovered volume")


@pytest.mark.parametrize(
    "builder, message",
    [
        (lambda: __import__("cad_kernel.occt", fromlist=["occt"]).make_box(0.0, 10.0, 10.0), "box dx"),
        (lambda: __import__("cad_kernel.occt", fromlist=["occt"]).make_cylinder(-1.0, 10.0), "cylinder radius"),
        (lambda: __import__("cad_kernel.occt", fromlist=["occt"]).make_sphere(float("nan")), "finite"),
        (lambda: __import__("cad_kernel.occt", fromlist=["occt"]).make_torus(10.0, 12.0), "smaller than the major"),
    ],
)
def test_primitive_parameters_are_validated(builder, message):
    from cad_kernel.errors import GeometryFailure

    with pytest.raises(GeometryFailure) as excinfo:
        builder()
    assert message in str(excinfo.value)
