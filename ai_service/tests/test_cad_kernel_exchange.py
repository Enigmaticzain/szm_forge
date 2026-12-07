"""STEP/STL exchange: fixtures, round trip, history declarations, failures."""

from __future__ import annotations

import math

import pytest

from cad_kernel_support import FIXTURE_DIR, assert_close, load_expected, require_kernel

require_kernel()

from cad_kernel import exchange, occt, properties  # noqa: E402
from cad_kernel.errors import ExchangeFailure  # noqa: E402


def _all_names(nodes):
    found = []
    stack = list(nodes)
    while stack:
        node = stack.pop()
        found.append(node.get("name", ""))
        stack.extend(node.get("children", []))
    return found


def test_fixture_files_exist_and_are_step():
    expected = load_expected()
    for name in ("plate_with_hole", "multi_part_assembly"):
        path = FIXTURE_DIR / expected["fixtures"][name]["file"]
        assert path.is_file(), f"missing fixture {path}"
        text = path.read_text(encoding="utf-8", errors="replace")
        assert text.startswith("ISO-10303-21")
        assert "MILLI" in text.upper()


def test_step_header_parser_reads_real_values():
    path = str(FIXTURE_DIR / "plate_with_hole.step")
    header = exchange.read_step_header(path)
    assert header["schema"] and "AUTOMOTIVE_DESIGN" in header["schema"].upper() or header["schema"]
    assert header["entity_count"] > 50
    assert header["units"] == "mm"


def test_import_matches_analytic_properties():
    expected = load_expected()
    fixture = expected["fixtures"]["plate_with_hole"]
    imported = exchange.import_step(str(FIXTURE_DIR / fixture["file"]))

    assert imported["status"] == "success"
    assert imported["topology"]["solids"] == 1
    assert imported["topology"]["valid"] is True

    measured = imported["mass_properties"]
    tolerance = expected["tolerance"]
    assert_close(measured["volume_mm3"], fixture["analytic"]["volume_mm3"],
                 rel=tolerance["volume_relative"], label="fixture volume")
    assert_close(measured["surface_area_mm2"], fixture["analytic"]["surface_area_mm2"],
                 rel=tolerance["area_relative"], label="fixture area")


def test_step_round_trip_preserves_geometry(tmp_path):
    source = str(FIXTURE_DIR / "plate_with_hole.step")
    target = tmp_path / "roundtrip.step"
    result = exchange.round_trip_check(source, str(target))
    assert result["status"] == "passed"
    assert target.stat().st_size > 0
    assert result["volume_relative_error"] < 1e-9
    assert result["area_relative_error"] < 1e-9
    assert result["centroid_shift_mm"] is not None and result["centroid_shift_mm"] < 1e-6


def test_export_declares_retained_and_flattened_history(tmp_path):
    plate = occt.make_box(10.0, 10.0, 10.0)
    single = exchange.export_step(plate, str(tmp_path / "single.step"))
    declaration = single["declaration"]
    assert declaration["feature_history"] == "flattened"
    assert declaration["units"] == "mm"
    assert single["bytes"] > 0

    block = occt.make_box(20.0, 10.0, 5.0)
    pin = occt.make_cylinder(2.0, 20.0)
    assembly = exchange.export_step(None, str(tmp_path / "assembly.step"),
                                    named_shapes=[("Block", block), ("Pin", pin)])
    assert assembly["declaration"]["product_structure"] == "retained"
    assert assembly["declaration"]["feature_history"] == "flattened"
    assert assembly["parts"] == 2

    imported = exchange.import_step(str(tmp_path / "assembly.step"))
    assert imported["assembly"]["products"] >= 3
    names = _all_names(imported["assembly"]["roots"])
    assert "Block" in names and "Pin" in names, names


def test_export_stl_writes_real_triangles(tmp_path):
    shape = occt.make_box(10.0, 10.0, 10.0)
    target = tmp_path / "box.stl"
    result = exchange.export_stl(shape, str(target), deflection=0.5)
    assert result["bytes"] > 84  # header + count + triangles
    assert result["declaration"]["geometry"] == "triangulated mesh"
    data = target.read_bytes()
    triangle_count = int.from_bytes(data[80:84], "little")
    assert triangle_count == 12  # a box tessels to 2 triangles per face


def test_import_rejects_missing_and_empty_files(tmp_path):
    with pytest.raises(ExchangeFailure):
        exchange.import_step(str(tmp_path / "missing.step"))
    empty = tmp_path / "empty.step"
    empty.write_text("")
    with pytest.raises(ExchangeFailure):
        exchange.import_step(str(empty))
    junk = tmp_path / "junk.step"
    junk.write_text("not a step file\n")
    with pytest.raises(ExchangeFailure):
        exchange.import_step(str(junk))


def test_unsupported_format_reports_supported_list(tmp_path):
    path = tmp_path / "part.obj"
    path.write_text("v 0 0 0\n")
    from cad_kernel.errors import CapabilityUnavailable

    with pytest.raises(CapabilityUnavailable) as excinfo:
        exchange.import_file(str(path))
    assert any(".step" in item for item in excinfo.value.diagnostics)
    assert excinfo.value.http_status == 501


def test_export_rejects_unknown_schema(tmp_path):
    with pytest.raises(ExchangeFailure):
        exchange.export_step(occt.make_box(1, 1, 1), str(tmp_path / "x.step"), schema="AP999")


def test_assembly_fixture_volumes():
    expected = load_expected()
    fixture = expected["fixtures"]["multi_part_assembly"]
    imported = exchange.import_step(str(FIXTURE_DIR / fixture["file"]))
    assert imported["topology"]["solids"] >= 2
    measured = imported["mass_properties"]
    total_expected = fixture["expected"]["block_volume_mm3"] + fixture["expected"]["pin_volume_mm3"]
    assert_close(measured["volume_mm3"], total_expected, rel=1e-8, label="assembly volume")


def test_import_reports_units_and_kernel_version():
    imported = exchange.import_step(str(FIXTURE_DIR / "plate_with_hole.step"))
    assert imported["kernel"] == occt.KERNEL_NAME
    assert imported["units"]["length"] == "mm"
    assert imported["header"]["units"] == "mm"
    assert imported["assembly"]["products"] >= 1


def test_iges_missing_writer_path_raises(tmp_path):
    junk = tmp_path / "part.igs"
    junk.write_text("not iges\n")
    with pytest.raises(ExchangeFailure):
        exchange.import_iges(str(junk))
