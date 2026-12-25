#!/usr/bin/env python3
"""Independent [C2] reviewer: add BOM line masses from recorded 11.012 evidence.

Standalone stdlib script written by the second reviewer. It does not import product
code, does not import check_measurements.py, and never reads the first reviewer's
independent-arithmetic.json. Every sum below is computed from raw saved project
specs, visible BOM table cells, and sidecar report records using Decimal.

Usage:
    python3 -B docs/reports/11.012/independent_reviewer_c2.py
    python3 -B docs/reports/11.012/independent_reviewer_c2.py --expect-edited-g 15.6
       (deliberately failing control: must exit 1)
"""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
DENSITY = {
    "MAT-SS-17-4PH": Decimal("7800"),
    "MAT-AL-6061-T6": Decimal("2700"),
}
MM3_TO_G_PER_KG_M3 = Decimal("0.000001")  # mm3 * 1e-9 m3/mm3 * 1000 g/kg


def read_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def dim_lines_g(length_mm, width_mm, height_mm, density_kg_m3):
    """Independent dimensional mass for a box: volume in mm3 -> grams."""
    volume = Decimal(str(length_mm)) * Decimal(str(width_mm)) * Decimal(str(height_mm))
    return volume * MM3_TO_G_PER_KG_M3 * Decimal(str(density_kg_m3)), volume


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-edited-g", type=Decimal, default=Decimal("10.5"),
                        help="Expected edited total in grams (wrong value triggers failing control)")
    args = parser.parse_args()

    results = []
    failures = []

    def check(name, got, expected, tol=Decimal("0")):
        def equal(a, b):
            if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
                return a == b
            try:
                return abs(Decimal(str(a)) - Decimal(str(b))) <= tol
            except Exception:
                return a == b

        if isinstance(got, list) and isinstance(expected, list):
            ok = len(got) == len(expected) and all(equal(a, b) for a, b in zip(got, expected))
        else:
            ok = equal(got, expected)
        results.append({"check": name, "observed": str(got), "expected": str(expected),
                        "tol_g": str(tol), "pass": ok})
        if not ok:
            failures.append(f"{name}: observed {got}, expected {expected}")

    # --- Method A: dimensional mass from saved CadWorkbench document specs --------
    doc_r1 = read_json("project/document-r1-two-steel-cubes.json")
    doc_r2 = read_json("project/document-r2-edited-aluminum.json")
    doc_r3 = read_json("project/document-r3-unknown-density.json")

    def dim_lines(doc):
        lines = []
        complete = True
        for item in doc["spec"]["items"]:
            s = item["spec"]
            density = item.get("density_kg_m3")
            if density is None:
                complete = False
                lines.append({"id": item["id"], "density_kg_m3": None, "mass_g": None,
                              "volume_mm3": str(dim_lines_g(s["length"], s["width"], s["height"], 0)[1])})
            else:
                mass_g, volume = dim_lines_g(s["length"], s["width"], s["height"], density)
                lines.append({"id": item["id"], "density_kg_m3": str(density),
                              "mass_g": mass_g, "volume_mm3": volume})
        return lines, complete

    r1_lines, r1_complete = dim_lines(doc_r1)
    r2_lines, r2_complete = dim_lines(doc_r2)
    r3_lines, r3_complete = dim_lines(doc_r3)
    r1_total = sum(x["mass_g"] for x in r1_lines)
    r2_total = sum(x["mass_g"] for x in r2_lines)
    r3_known = sum(x["mass_g"] for x in r3_lines if x["mass_g"] is not None)

    check("A1_document_r1_line_masses_g", [str(x["mass_g"]) for x in r1_lines], ["7.8", "7.8"])
    check("A2_document_r1_total_g", r1_total, Decimal("15.6"))
    check("A3_document_r2_line_masses_g", [str(x["mass_g"]) for x in r2_lines], ["7.8", "2.7"])
    check("A4_document_r2_total_g", r2_total, args.expect_edited_g)
    check("A5_document_r3_incomplete", r3_complete, False)
    check("A6_document_r3_known_sum_g", r3_known, Decimal("7.8"))
    check("A7_document_revisions", [doc_r1["revision"], doc_r2["revision"], doc_r3["revision"]],
          [1, 2, 3])
    check("A8_stable_occurrence_ids", [x["id"] for x in r1_lines], [x["id"] for x in r2_lines])
    check("A9_stable_occurrence_ids_unknown", [x["id"] for x in r2_lines], [x["id"] for x in r3_lines])

    # --- Method B: add visible BOM table cells from real-UI driver log -------------
    cadwb = read_json("evidence/cadwb-replay.json")
    steps = {s["label"]: s for s in cadwb["steps"]}

    def cell_sum(label):
        rows = steps[label]["visible"]["rows"]
        total = Decimal("0")
        cells = []
        for row in rows:
            qty = Decimal(row[1])
            unit = row[2]
            line = Decimal(unit) * qty
            cells.append({"item": row[0], "qty": row[1], "unit_kg": unit, "line_kg": str(line)})
            total += line
        return total, cells, steps[label]["visible"]["header"]

    s1_kg, s1_cells, s1_header = cell_sum("S1_initial_r1_two_steel_7800")
    s2_kg, s2_cells, s2_header = cell_sum("S2_unsaved_edit_box-b_aluminum_2700")
    s4_kg, s4_cells, s4_header = cell_sum("S4_reopened_r2_10.5g")
    s5_kg, s5_cells, s5_header = cell_sum("S5_fresh_browser_profile_r2")
    check("B1_visible_S1_row_sum_g", s1_kg * 1000, Decimal("15.6"))
    check("B2_visible_S2_row_sum_g", s2_kg * 1000, args.expect_edited_g)
    check("B3_visible_S4_reopen_sum_g", s4_kg * 1000, args.expect_edited_g)
    check("B4_visible_S5_fresh_context_sum_g", s5_kg * 1000, args.expect_edited_g)
    check("B5_visible_S1_header", s1_header, "Bill of materials · 2 items · 0.015600 kg")
    check("B6_visible_S2_header", s2_header, "Bill of materials · 2 items · 0.010500 kg")
    check("B7_visible_S4_header", s4_header, "Bill of materials · 2 items · 0.010500 kg")
    check("B8_visible_S5_header", s5_header, "Bill of materials · 2 items · 0.010500 kg")

    # Missing-density visible accounting must be incomplete, not 0 or fabricated.
    for label in ("S7_unknown_density_unsaved", "S8_unknown_density_reopened_r3",
                  "S10_fresh_context_reopened_r3_unknown"):
        vis = steps[label]["visible"]
        check(f"B9_{label}_header_incomplete", vis["header"],
              "Bill of materials · 2 items · mass unavailable (unknown density)")
        check(f"B10_{label}_unknown_row_dashes", any("—" in r[2] and "—" in r[3]
                                                    for r in vis["rows"]), True)
        check(f"B11_{label}_banner", vis["unknownBanner"],
              ["Unknown density: item indices 1"])
        check(f"B12_{label}_no_com", vis["hasCom"], False)
        known_cells = sum(Decimal(r[3]) for r in vis["rows"] if r[3] != "—")
        check(f"B13_{label}_known_line_g", known_cells * 1000, Decimal("7.8"))

    # --- Method C: dimensional sum from saved new ui .szm-project.json bodyParts --
    def new_ui_lines(rel):
        doc = read_json(rel)
        lines = []
        for part in doc["bodyParts"]:
            sz = part["size"]
            dens = DENSITY[part["materialId"]]
            mass_g, volume = dim_lines_g(sz["x"], sz["y"], sz["z"], dens)
            lines.append({"id": part["id"], "materialId": part["materialId"],
                          "volume_mm3": str(volume), "mass_g": str(mass_g)})
        contract = doc.get("partContract") or {}
        ids = [o["instanceId"] for o in contract.get("occurrences", [])]
        mats = [d["material"]["revision"] for d in contract.get("definitions", [])]
        return lines, ids, mats

    before_lines, before_ids, before_mats = new_ui_lines("project/bom-11.012-before.szm-project.json")
    edited_lines, edited_ids, edited_mats = new_ui_lines("project/bom-11.012-edited.szm-project.json")
    reopened_lines, reopened_ids, reopened_mats = new_ui_lines("project/bom-11.012-reopened.szm-project.json")
    check("C1_newui_before_lines_g", [x["mass_g"] for x in before_lines], ["7.8", "7.8"])
    check("C2_newui_before_total_g", sum(Decimal(x["mass_g"]) for x in before_lines), Decimal("15.6"))
    check("C3_newui_edited_lines_g", [x["mass_g"] for x in edited_lines], ["7.8", "2.7"])
    check("C4_newui_edited_total_g", sum(Decimal(x["mass_g"]) for x in edited_lines), args.expect_edited_g)
    check("C5_newui_reopened_total_g", sum(Decimal(x["mass_g"]) for x in reopened_lines),
          args.expect_edited_g)
    check("C6_newui_stable_part_ids", [edited_ids, reopened_ids],
          [edited_ids, edited_ids])
    check("C6b_newui_part_ids_nonempty", len(edited_ids) == 2 and len(reopened_ids) == 2, True)
    check("C7_newui_material_revisions", [edited_mats, reopened_mats],
          [[1, 2], [1, 2]])

    # --- Method D: sidecar report item/bom line sums ------------------------------
    for rel, expected_g in (("evidence/evidence-baseline-report.json", Decimal("15.6")),
                            ("evidence/evidence-after-report.json", args.expect_edited_g)):
        rep = read_json(rel)
        item_sum = sum(Decimal(str(i["mass_kg"])) * 1000 for i in rep["items"])
        bom_sum = sum(Decimal(str(r["unit_mass_kg"])) * r["quantity"] * 1000 for r in rep["bom"])
        total_g = Decimal(str(rep["total"]["mass_kg"])) * 1000
        tag = Path(rel).stem
        # Sidecar returns IEEE-754 floats; allow < 1e-9 g (1e-12 kg) rounding noise.
        float_tol = Decimal("1e-9")
        check(f"D1_{tag}_items_g", item_sum, expected_g, float_tol)
        check(f"D2_{tag}_bom_rows_g", bom_sum, expected_g, float_tol)
        check(f"D3_{tag}_service_total_g", total_g, expected_g, float_tol)
        check(f"D4_{tag}_mass_complete", rep["total"]["mass_complete"], True)

    missing = read_json("evidence/evidence-missing-density-report.json")
    check("D5_missing_density_total_null", missing["total"]["mass_kg"], None)
    check("D6_missing_density_incomplete", missing["total"]["mass_complete"], False)
    check("D7_missing_density_known_g",
          Decimal(str(missing["total"]["known_mass_kg"])) * 1000, Decimal("7.8"),
          Decimal("1e-9"))
    check("D8_missing_density_item_indices", missing["total"]["unknown_density_item_indices"], [1])
    check("D9_missing_density_unknown_row",
          sum(1 for r in missing["bom"] if r["unit_mass_kg"] is None), 1)

    # Stable BOM row IDs across the edit and reopen.
    steel_row = "8d535a45543fa3d38c3ff54175bffe76920dbfd03d5c011c11b506d323de0780"
    alu_row = "bf26bd36a23548a2542227eabe56bc2f855b23f9a2d65b697b2b43884484407e"
    check("E1_steel_row_s1_s2_s4_s5",
          [[r["bom_row_id"] for r in steps[k]["response"]["items"]]
           for k in ("S1_initial_r1_two_steel_7800", "S2_unsaved_edit_box-b_aluminum_2700",
                     "S4_reopened_r2_10.5g", "S5_fresh_browser_profile_r2")][0][0],
          steel_row)
    check("E2_steel_row_unchanged_all_saved_steps",
          all(steps[k]["response"]["items"][0]["bom_row_id"] == steel_row
              for k in ("S1_initial_r1_two_steel_7800", "S2_unsaved_edit_box-b_aluminum_2700",
                        "S4_reopened_r2_10.5g", "S5_fresh_browser_profile_r2")), True)
    check("E3_aluminum_row_stable_after_edit_and_reopen",
          [steps[k]["response"]["items"][1]["bom_row_id"]
           for k in ("S2_unsaved_edit_box-b_aluminum_2700",
                     "S4_reopened_r2_10.5g", "S5_fresh_browser_profile_r2")],
          [alu_row, alu_row, alu_row])

    payload = {
        "reviewer": "Independent reviewer (separate agent session, second reviewer for [C2])",
        "method": "Standalone stdlib Decimal sums of raw saved specs, visible BOM cells and sidecar reports; no product imports and no reuse of check_measurements.py or independent-arithmetic.json",
        "expect_edited_g": str(args.expect_edited_g),
        "failing_control": args.expect_edited_g != Decimal("10.5"),
        "check_count": len(results),
        "passed": sum(1 for r in results if r["pass"]),
        "failed": len(failures),
        "failures": failures,
        "checks": results,
        "methods": {
            "A_dimensional_saved_cadwb_docs_g": {
                "r1_lines": [str(x["mass_g"]) for x in r1_lines], "r1_total_g": str(r1_total),
                "r2_lines": [str(x["mass_g"]) for x in r2_lines], "r2_total_g": str(r2_total),
                "r3_known_g": str(r3_known), "r3_complete": r3_complete,
            },
            "B_visible_bom_cells": {"S1": s1_cells, "S2": s2_cells, "S4": s4_cells, "S5": s5_cells},
            "C_dimensional_newui_projects_g": {
                "before": [x["mass_g"] for x in before_lines],
                "edited": [x["mass_g"] for x in edited_lines],
                "reopened": [x["mass_g"] for x in reopened_lines],
            },
        },
    }
    out = ROOT / "evidence/independent-reviewer-c2.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"independent-reviewer-c2: {payload['passed']}/{payload['check_count']} passed, "
          f"{payload['failed']} failed; edited total observed {r2_total} g vs expected {args.expect_edited_g} g")
    for line in failures:
        print("FAIL:", line)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
