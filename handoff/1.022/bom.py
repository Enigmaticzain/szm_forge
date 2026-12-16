#!/usr/bin/env python3
"""Independent decimal-reference controls for SZM Forge's assembly BOM.

Run from the product checkout under test, for example:
    python3 -B /path/to/handoff/1.022/bom.py

Uses Decimal for the analytic reference and the product's in-process HTTP API
for measured values. It intentionally does not round individual occurrences
before summing. No files are written by this control.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import sys
from typing import Any

# Resolve the tested checkout from the caller's cwd so this handoff can be run
# unchanged against an isolated/detached product worktree.
REPO_ROOT = Path.cwd().resolve()
sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from cad_service.main import app  # noqa: E402

D = Decimal
KG_PER_MM3_DENSITY_FACTOR = D("0.000000001")
TOL_KG = D("0.000000000001")
CUBE_10_MM = {"kind": "box", "length": 10, "width": 10, "height": 10}
CUBE_1_MM = {"kind": "box", "length": 1, "width": 1, "height": 1}


def expected_mass(volume_mm3: Decimal, density_kg_m3: Decimal) -> Decimal:
    """Convert mm³ × kg/m³ to kg exactly in base-10 arithmetic."""
    return volume_mm3 * density_kg_m3 * KG_PER_MM3_DENSITY_FACTOR


def as_decimal(value: Any) -> Decimal:
    """Convert a JSON/API number through its shortest decimal text."""
    return D(str(value))


def require_close(name: str, measured: Any, expected: Decimal) -> None:
    measured_decimal = as_decimal(measured)
    delta = abs(measured_decimal - expected)
    if delta > TOL_KG:
        raise AssertionError(
            f"{name}: expected {expected} kg, measured {measured_decimal} kg, "
            f"absolute difference {delta} kg > {TOL_KG} kg"
        )
    print(f"PASS {name}: expected={expected} kg measured={measured_decimal} kg")


class BomControl:
    def __init__(self) -> None:
        self.client = TestClient(app)

    def report(self, items: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
        response = self.client.post(
            "/cad/assembly-report",
            json={"spec": {"kind": "assembly", "items": items}, **extra},
        )
        if response.status_code != 200:
            raise AssertionError(
                f"POST /cad/assembly-report returned {response.status_code}: {response.text}"
            )
        return response.json()

    def mixed_density_order_controls(self) -> None:
        one_cube_mm3 = D("10") ** 3
        cases = (
            ((D("1000"), D("9000")), "1000 then 9000 kg/m³"),
            ((D("9000"), D("1000")), "9000 then 1000 kg/m³"),
        )
        for densities, description in cases:
            items = [
                {"label": f"cube-{i}", "spec": CUBE_10_MM}
                for i in range(2)
            ]
            report = self.report(
                items,
                item_densities=[
                    {"index": i, "density_kg_m3": int(density)}
                    for i, density in enumerate(densities)
                ],
            )
            expected_each = [expected_mass(one_cube_mm3, density) for density in densities]
            expected_total = sum(expected_each, D("0"))
            require_close(f"mixed cubes, {description}, total", report["total"]["mass_kg"], expected_total)
            line_sum = sum((as_decimal(row["total_mass_kg"]) for row in report["bom"]), D("0"))
            require_close(f"mixed cubes, {description}, BOM line sum", line_sum, expected_total)
            if len(report["bom"]) != 2:
                raise AssertionError(f"expected 2 material-specific rows, got {len(report['bom'])}")
            for index, expected in enumerate(expected_each):
                item = report["items"][index]
                row_id = report["item_to_bom_row"][str(index)]
                row = next((candidate for candidate in report["bom"] if candidate["row_id"] == row_id), None)
                if row is None or index not in row["item_indices"]:
                    raise AssertionError(f"occurrence {index} is not traceable to its BOM row")
                require_close(f"mixed cubes, {description}, occurrence {index}", item["mass_kg"], expected)

    def identical_material_grouping_control(self) -> None:
        items = [
            {
                "label": f"same-material-{i}",
                "spec": CUBE_10_MM,
                "material_id": "MAT-CONTROL-ALLOY",
                "material_grade": "control-grade",
                "density_kg_m3": 1000,
            }
            for i in range(2)
        ]
        report = self.report(items)
        expected = expected_mass(D("1000"), D("1000")) * D("2")
        if len(report["bom"]) != 1 or report["bom"][0]["quantity"] != 2:
            raise AssertionError("identical geometry/material/grade/density must form one quantity-2 row")
        require_close("identical material row", report["bom"][0]["total_mass_kg"], expected)
        require_close("identical material system total", report["total"]["mass_kg"], expected)

    def thousand_tiny_occurrences_control(self) -> None:
        # 15 × 64 + 40 = exactly 1,000 1 mm³ cubes. The sparse linear pattern
        # keeps copies distinct in space; 16 base items remain under the API's
        # 64 authored-item limit and 1,000 is under its 1,024 expanded limit.
        items = []
        for group, count in enumerate([64] * 15 + [40]):
            items.append({
                "label": f"tiny-batch-{group}",
                "spec": CUBE_1_MM,
                "x": float(group * 200),
                "material_id": "MAT-TINY-CONTROL",
                "material_grade": "tiny-grade",
                "density_kg_m3": 1000,
                "pattern": {"mode": "linear", "count": count, "dx": 2},
            })
        report = self.report(items)
        expected_each = expected_mass(D("1"), D("1000"))
        expected_total = expected_each * D("1000")
        if report["total"]["count"] != 1000:
            raise AssertionError(f"expected 1,000 expanded occurrences, got {report['total']['count']}")
        if len(report["bom"]) != 1 or report["bom"][0]["quantity"] != 1000:
            raise AssertionError("the 1,000 matching occurrences must aggregate into one BOM row")
        require_close("tiny unit mass", report["bom"][0]["unit_mass_kg"], expected_each)
        require_close("1,000 tiny occurrence BOM sum", report["bom"][0]["total_mass_kg"], expected_total)
        require_close("1,000 tiny occurrence system total", report["total"]["mass_kg"], expected_total)

        # Negative control: display-rounding each 1 microgram result to a
        # 0.001 kg display increment before aggregation loses all mass.
        individually_rounded = sum(
            (expected_each.quantize(D("0.001")) for _ in range(1000)), D("0")
        )
        aggregate_then_rounded = expected_total.quantize(D("0.001"))
        if individually_rounded != D("0") or aggregate_then_rounded != D("0.001"):
            raise AssertionError("round-before-sum negative control did not expose precision loss")
        print(
            "EXPECTED FAILURE (round each occurrence to 0.001 kg first): "
            f"{individually_rounded} kg vs expected aggregate {expected_total} kg; "
            f"round only after summing: {aggregate_then_rounded} kg"
        )

    def explicit_unknown_material_control(self) -> None:
        report = self.report([{
            "label": "unknown-density-cube",
            "spec": CUBE_10_MM,
            "material_id": "MAT-UNKNOWN-CONTROL",
            "material_grade": "unresolved-grade",
        }])
        item = report["items"][0]
        if item["density_status"] != "unknown" or item["density_kg_m3"] is not None:
            raise AssertionError(f"expected explicit unknown density status, got {item['density_status']}")
        if item["mass_kg"] is not None:
            raise AssertionError("unknown material must not be assigned an invented mass")
        if report["total"]["mass_complete"] or report["total"]["mass_kg"] is not None:
            raise AssertionError("unknown density must make the system mass visibly incomplete")
        if report["total"]["unknown_density_item_indices"] != [0]:
            raise AssertionError("unknown material occurrence is not explicitly indexed")
        print("PASS unknown material: unknown density is explicit; item/system mass remains null")

    @staticmethod
    def legacy_order_failure_control() -> None:
        """Show F06's shape-only/first-unit-mass aggregation as a negative control."""
        unit_masses = (D("0.001"), D("0.009"))
        expected = sum(unit_masses, D("0"))
        legacy_forward = unit_masses[0] * D("2")
        legacy_reverse = unit_masses[1] * D("2")
        if (legacy_forward, legacy_reverse) != (D("0.002"), D("0.018")):
            raise AssertionError("legacy F06 negative control no longer matches its documented arithmetic")
        if legacy_forward == expected or legacy_reverse == expected:
            raise AssertionError("legacy order-sensitive aggregation unexpectedly reconciled")
        print(
            "EXPECTED FAILURE (F06 legacy geometry-only row): "
            f"forward={legacy_forward} kg, reversed={legacy_reverse} kg, expected={expected} kg"
        )


def main() -> int:
    control = BomControl()
    control.mixed_density_order_controls()
    control.identical_material_grouping_control()
    control.thousand_tiny_occurrences_control()
    control.explicit_unknown_material_control()
    control.legacy_order_failure_control()
    print("PASS all decimal BOM controls")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
