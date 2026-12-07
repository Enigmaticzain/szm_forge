"""AI bridge CAD routes: real kernel import/export and STEP hierarchy parsing.

These replace the previous placeholder endpoints that answered ``status:
success`` with hardcoded strings. The tests assert real geometry comes back, and
that a missing kernel is reported as 503 rather than faked.
"""

from __future__ import annotations

import math

import pytest

from cad_kernel_support import FIXTURE_DIR, assert_close, require_kernel

require_kernel()

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

import external_engine_bridge as bridge  # noqa: E402

client = TestClient(bridge.app)


def test_cad_import_returns_real_tessellation():
    response = client.post("/cad/import", json={
        "file_path": str(FIXTURE_DIR / "plate_with_hole.step")
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["engine_used"].startswith("OpenCASCADE")
    assert payload["topology"]["solids"] == 1
    mesh = payload["mesh"]
    assert mesh["triangle_count"] > 0
    assert len(mesh["vertices"]) % 3 == 0 and len(mesh["vertices"]) > 0
    assert len(mesh["indices"]) == mesh["triangle_count"] * 3
    assert len(mesh["face_groups"]) == payload["topology"]["faces"]
    expected_volume = 60 * 40 * 10 - math.pi * 16 * 10
    assert_close(payload["mass_properties"]["volume_mm3"], expected_volume, rel=1e-8,
                 label="bridge import volume")


def test_cad_import_missing_file_is_error_not_success():
    response = client.post("/cad/import", json={"file_path": "/tmp/nope.step"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "exchange_failure"


def test_cad_export_writes_step_and_declares_history(tmp_path):
    target = tmp_path / "bridge_part.step"
    response = client.post("/cad/export", json={
        "spec": {"kind": "box", "length": 30, "width": 20, "height": 10},
        "format": "step",
        "output_path": str(target),
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["declaration"]["feature_history"] == "flattened"
    assert target.read_bytes().startswith(b"ISO-10303-21")
    assert_close(payload["manual_properties"]["volume_mm3"], 6000.0, rel=1e-12)


def test_cad_export_stl_is_binary_mesh(tmp_path):
    target = tmp_path / "bridge_part.stl"
    response = client.post("/cad/export", json={
        "spec": {"kind": "cylinder", "radius": 4, "height": 10},
        "format": "stl",
        "output_path": str(target),
    })
    assert response.status_code == 200
    data = target.read_bytes()
    assert int.from_bytes(data[80:84], "little") > 0


def test_cad_export_unsupported_format_is_501():
    response = client.post("/cad/export", json={
        "spec": {"kind": "box"}, "format": "iges", "output_path": "/tmp/x.igs"
    })
    assert response.status_code == 501


def test_step_assembly_parse_uses_kernel_and_keeps_names():
    response = client.post("/step/assembly/parse", json={
        "file_path": str(FIXTURE_DIR / "multi_part_assembly.step")
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["engine"].startswith("opencascade")
    assert payload["part_count"] >= 3

    def names(nodes):
        found, stack = [], list(nodes)
        while stack:
            node = stack.pop()
            found.append(node.get("name", ""))
            stack.extend(node.get("children", []))
        return found

    found = names(payload["tree"]["children"])
    assert "Block" in found and "Pin" in found, found


def test_step_assembly_parse_falls_back_to_text_parser(tmp_path, monkeypatch):
    """Without the kernel the route still parses product names, labelled honestly."""

    monkeypatch.setattr(bridge, "kernel_exchange", None)
    response = client.post("/step/assembly/parse", json={
        "file_path": str(FIXTURE_DIR / "multi_part_assembly.step")
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["engine"] == "ap214-text (no geometry)"
    assert payload["part_count"] >= 3


def test_cad_import_reports_503_without_kernel(monkeypatch):
    monkeypatch.setattr(bridge, "kernel_exchange", None)
    response = client.post("/cad/import", json={"file_path": "whatever.step"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "kernel_unavailable"
