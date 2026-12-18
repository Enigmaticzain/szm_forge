"""Exact-kernel service oracles for the 10.014 project BOM replay.

The paired Playwright test owns the browser-authored project file, material edit,
gear comparison and fresh-profile round trip. These tests independently pin the
actual assembly-report endpoint's geometry, density and row-identity behavior.
"""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from cad_service import main


BOX = {"kind": "box", "length": 10, "width": 10, "height": 10}
STEEL = "MAT-SS-17-4PH"
ALUMINUM = "MAT-AL-6061-T6"


@pytest.fixture(scope="module")
def cad_client():
    """Use the real endpoint and exact B-rep kernel; don't mock its result path."""
    if main.cq is None:
        pytest.skip("Exact replay requires the OpenCascade-enabled .venv-cad environment.")
    with TestClient(main.app) as client:
        yield client


def occurrence(label: str, *, density: float | None = 7800, material: str = STEEL) -> dict[str, Any]:
    item: dict[str, Any] = {
        "label": label,
        "spec": BOX,
        "material_id": material,
        "x": 0 if label == "box-a" else 20,
    }
    if density is not None:
        item["density_kg_m3"] = density
    return item


def assembly_report(client: TestClient, items: list[dict[str, Any]]) -> dict[str, Any]:
    response = client.post("/cad/assembly-report", json={"spec": {"kind": "assembly", "items": items}})
    assert response.status_code == 200, response.text
    return response.json()


def assert_exact_box(item: dict[str, Any]) -> None:
    assert item["geometry_representation"] == "exact_brep"
    assert item["measurement_method"] == "OpenCascade_GProp"
    assert item["volume_mm3"] == pytest.approx(1000.0, abs=1e-8)


def expected_mass_kg(volume_mm3: float, density_kg_m3: float) -> float:
    """Independent dimensional reduction: mm³ × 1e-9 m³/mm³ × kg/m³."""
    return volume_mm3 * 1e-9 * density_kg_m3


def test_two_identical_project_occurrences_start_at_15_point_6_grams(cad_client: TestClient) -> None:
    report = assembly_report(cad_client, [occurrence("box-a"), occurrence("box-b")])

    expected_each = expected_mass_kg(1000.0, 7800)
    assert report["geometry_representation"] == "exact_brep"
    assert report["measurement_method"] == "OpenCascade_GProp"
    assert report["total"]["count"] == 2
    assert report["total"]["mass_complete"] is True
    assert report["total"]["unknown_density_item_indices"] == []
    assert report["total"]["mass_kg"] * 1000 == pytest.approx(15.6, abs=1e-9)
    assert len(report["items"]) == 2
    for item in report["items"]:
        assert_exact_box(item)
        assert item["density_kg_m3"] == 7800
        assert item["mass_kg"] == pytest.approx(expected_each, abs=1e-12)

    assert len(report["bom"]) == 1
    row = report["bom"][0]
    assert row["quantity"] == 2
    assert row["material_id"] == STEEL
    assert row["density_kg_m3"] == 7800
    assert row["unit_mass_kg"] == pytest.approx(expected_each, abs=1e-12)
    assert row["total_mass_kg"] * 1000 == pytest.approx(15.6, abs=1e-9)
    assert set(row["item_indices"]) == {0, 1}
    assert row["item_labels"] == ["box-a", "box-b"]
    assert report["item_to_bom_row"] == {"0": row["row_id"], "1": row["row_id"]}


def test_changing_one_authored_material_splits_rows_and_yields_10_point_5_grams(
    cad_client: TestClient,
) -> None:
    before = assembly_report(cad_client, [occurrence("box-a"), occurrence("box-b")])
    after = assembly_report(cad_client, [
        occurrence("box-a"),
        occurrence("box-b", density=2700, material=ALUMINUM),
    ])

    expected_steel = expected_mass_kg(1000.0, 7800)
    expected_aluminum = expected_mass_kg(1000.0, 2700)
    assert after["total"]["count"] == 2
    assert after["total"]["mass_complete"] is True
    assert after["total"]["mass_kg"] * 1000 == pytest.approx(10.5, abs=1e-9)
    assert len(after["bom"]) == 2
    assert_exact_box(after["items"][0])
    assert_exact_box(after["items"][1])
    assert after["items"][0]["mass_kg"] == pytest.approx(expected_steel, abs=1e-12)
    assert after["items"][1]["mass_kg"] == pytest.approx(expected_aluminum, abs=1e-12)
    assert after["items"][0]["density_kg_m3"] == 7800
    assert after["items"][1]["density_kg_m3"] == 2700

    row_by_index = {
        index: next(row for row in after["bom"] if index in row["item_indices"])
        for index in range(2)
    }
    assert len({row["row_id"] for row in row_by_index.values()}) == 2
    assert row_by_index[0]["row_id"] == before["bom"][0]["row_id"]
    assert row_by_index[0]["item_labels"] == ["box-a"]
    assert row_by_index[0]["quantity"] == 1
    assert row_by_index[0]["total_mass_kg"] == pytest.approx(expected_steel, abs=1e-12)
    assert row_by_index[1]["row_id"] != row_by_index[0]["row_id"]
    assert row_by_index[1]["material_id"] == ALUMINUM
    assert row_by_index[1]["density_kg_m3"] == 2700
    assert row_by_index[1]["item_labels"] == ["box-b"]
    assert row_by_index[1]["quantity"] == 1
    assert row_by_index[1]["total_mass_kg"] == pytest.approx(expected_aluminum, abs=1e-12)
    assert after["item_to_bom_row"] == {
        "0": row_by_index[0]["row_id"],
        "1": row_by_index[1]["row_id"],
    }


def test_missing_density_keeps_known_mass_but_rejects_a_complete_total(cad_client: TestClient) -> None:
    report = assembly_report(cad_client, [
        occurrence("box-a"),
        occurrence("box-b", density=None, material="MAT-UNKNOWN"),
    ])

    assert report["total"]["count"] == 2
    assert report["total"]["mass_complete"] is False
    assert report["total"]["mass_kg"] is None
    assert report["total"]["known_mass_kg"] == pytest.approx(expected_mass_kg(1000, 7800), abs=1e-12)
    assert report["total"]["unknown_density_item_indices"] == [1]
    assert report["items"][0]["mass_kg"] == pytest.approx(expected_mass_kg(1000, 7800), abs=1e-12)
    assert report["items"][1]["mass_kg"] is None
    assert report["items"][1]["density_kg_m3"] is None
    unknown_row = next(row for row in report["bom"] if row["item_indices"] == [1])
    assert unknown_row["item_labels"] == ["box-b"]
    assert unknown_row["unit_mass_kg"] is None
    assert unknown_row["total_mass_kg"] is None
    assert unknown_row["density_kg_m3"] is None
