#!/usr/bin/env python3
"""11.012 independent Decimal arithmetic over recorded product measurements.

Pure Python stdlib (decimal/json/argparse) — never imports cad_service or product code.
Adds line masses from:
  1. Measured sidecar per-item volumes x item densities (OpenCascade volume_mm3 * density_kg_m3),
  2. BOM rows returned by /cad/assembly-report (unit_mass_kg * quantity summed over rows),
  3. new ui 'Part evidence' DOM strings ('Mass X g') recorded by the browser driver,
  4. Authored project bodyParts sizes (10 x 10 x 10 mm) times physical densities
     (7800 kg/m3 steel, 2700 kg/m3 aluminum — brief/PROJECT_MEMORY.md reference arithmetic).

Usage:
  python3 check_measurements.py --out independent-arithmetic.json        # real check (exit 0 on pass)
  python3 check_measurements.py --expect-edited-g 15.6                   # failing control (exit 1)
"""
import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

MM3_TO_M3 = Decimal("1e-9")
KG_TO_G = Decimal("1000")
TOL_KG = Decimal("1e-9")  # 1e-6 g float tolerance vs exact Decimal expectation (values differ by 5 g otherwise)
MATERIAL_DENSITIES = {
    "MAT-SS-17-4PH": Decimal("7800"),   # 17-4 PH stainless, kg/m^3 (brief reference arithmetic)
    "MAT-AL-6061-T6": Decimal("2700"),  # 6061-T6 aluminum, kg/m^3 (brief reference arithmetic)
}


def dec(v):
    return Decimal(str(v))


def sum_items_dimensional(items):
    """Sum volume_mm3 * 1e-9 * density_kg_m3 per item in kg; None if any density is unknown."""
    known = Decimal("0")
    complete = True
    for it in items:
        d = it.get("density_kg_m3")
        if d is None:
            complete = False
        else:
            known += dec(it["volume_mm3"]) * MM3_TO_M3 * dec(d)
    return (known if complete else None), known, complete


def sum_bom_rows(bom):
    """Add BOM row masses (unit_mass_kg * quantity); incomplete if any row mass is None."""
    known = Decimal("0")
    complete = True
    for row in bom:
        u = row.get("unit_mass_kg")
        if u is None:
            complete = False
        else:
            known += dec(u) * Decimal(int(row["quantity"]))
    return (known if complete else None), known, complete


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--evidence-dir", type=Path, default=here / "evidence")
    ap.add_argument("--project-dir", type=Path, default=here / "project")
    ap.add_argument("--expect-initial-g", default="15.6")
    ap.add_argument("--expect-edited-g", default="10.5")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    exp_initial_g = Decimal(args.expect_initial_g)
    exp_edited_g = Decimal(args.expect_edited_g)
    failures = []
    out = {"checks": []}

    def record(name, ok, detail):
        out["checks"].append({"name": name, "pass": bool(ok), **detail})
        if not ok:
            failures.append(f"{name}: {detail}")
        status = "PASS" if ok else "FAIL"
        print(f"{status} {name}: {detail}")

    cadwb = json.loads((args.evidence_dir / "cadwb-replay.json").read_text(encoding="utf-8"))
    by_label = {s["label"]: s for s in cadwb["steps"]}

    for label, want_g, complete_expected in [
        ("S1_initial_r1_two_steel_7800", exp_initial_g, True),
        ("S2_unsaved_edit_box-b_aluminum_2700", exp_edited_g, True),
        ("S4_reopened_r2_10.5g", exp_edited_g, True),
        ("S5_fresh_browser_profile_r2", exp_edited_g, True),
        ("S7_unknown_density_unsaved", None, False),
        ("S8_unknown_density_reopened_r3", None, False),
        ("S10_fresh_context_reopened_r3_unknown", None, False),
    ]:
        resp = by_label[label]["response"]
        vis = by_label[label]["visible"]
        items_sum_kg, items_known_kg, items_complete = sum_items_dimensional(resp["items"])
        bom_sum_kg, bom_known_kg, bom_complete = sum_bom_rows(resp["bom"])
        t = resp["total"]
        common = {
            "itemsDimensionalSumKg": str(items_sum_kg) if items_sum_kg is not None else None,
            "itemsPartialKnownKg": str(items_known_kg),
            "bomRowsSumKg": str(bom_sum_kg) if bom_sum_kg is not None else None,
            "bomPartialKnownKg": str(bom_known_kg),
            "serviceTotalMassKg": t["mass_kg"],
            "mass_complete": t["mass_complete"],
            "unknownIndices": t["unknown_density_item_indices"],
            "visibleHeader": vis["header"],
        }
        if complete_expected:
            want_kg = want_g / KG_TO_G
            shown_kg = dec(vis["header"].split("·")[-1].strip().split()[0])
            ok = (
                items_complete and bom_complete and t["mass_complete"] and t["mass_kg"] is not None
                and abs(items_sum_kg - want_kg) <= TOL_KG and abs(bom_sum_kg - want_kg) <= TOL_KG
                and abs(dec(t["mass_kg"]) - want_kg) <= TOL_KG and shown_kg == want_kg
            )
            record(label, ok, common)
        else:
            unknown_row_shows_dash = any(
                ("unknown" in " ".join(r)) and r[-1] == "—" and r[-2] == "—"
                for r in vis["rows"]
            )
            ok = (
                not items_complete and not bom_complete and t["mass_complete"] is False
                and t["mass_kg"] is None and t["unknown_density_item_indices"] == [1]
                and vis["header"] == "Bill of materials · 2 items · mass unavailable (unknown density)"
                and abs(items_known_kg * KG_TO_G - Decimal("7.8")) <= TOL_KG * KG_TO_G
                and abs(bom_known_kg * KG_TO_G - Decimal("7.8")) <= TOL_KG * KG_TO_G
                and unknown_row_shows_dash and not vis["hasCom"]
            )
            record(label, ok, common)

    # Independent arithmetic from authored .szm-project.json bodyParts (10x10x10 mm) + physical densities.
    proj = json.loads((args.project_dir / "bom-11.012-edited.szm-project.json").read_text(encoding="utf-8"))
    part_masses_g = []
    for b in proj["bodyParts"]:
        s = b["size"]
        vol_m3 = (dec(s["x"]) / Decimal(1000)) * (dec(s["y"]) / Decimal(1000)) * (dec(s["z"]) / Decimal(1000))
        rho = MATERIAL_DENSITIES[b["materialId"]]
        part_masses_g.append(vol_m3 * rho * KG_TO_G)
    proj_sum_g = sum(part_masses_g, Decimal("0"))
    record("szm_project_bodyParts_independent_sum_g", proj_sum_g == exp_edited_g and sorted(part_masses_g) == sorted([Decimal("7.8"), Decimal("2.7")]),
           {"lineMassesG": [str(x) for x in part_masses_g], "sumG": str(proj_sum_g), "expectedG": str(exp_edited_g)})

    # Independent parse of 'Mass X g' strings shown in new ui Part evidence DOM.
    nui = json.loads((args.evidence_dir / "new-ui-replay.json").read_text(encoding="utf-8"))["summary"]
    def grams_from_dom(status_list):
        vals = []
        for s in status_list:
            m = re.search(r"Mass ([0-9.]+) g\b", s)
            vals.append(Decimal(m.group(1)) if m else None)
        return vals
    base_dom = grams_from_dom(nui["domStatusBaseline"])
    reopen_dom = grams_from_dom(nui["domStatusReopened"])
    record("new_ui_dom_mass_grams_added", sum(base_dom, Decimal("0")) == Decimal("15.6") and sum(reopen_dom, Decimal("0")) == exp_edited_g,
           {"baselineLineGrams": [str(x) for x in base_dom], "baselineSumG": str(sum(base_dom, Decimal("0"))),
            "reopenedLineGrams": [str(x) for x in reopen_dom], "reopenedSumG": str(sum(reopen_dom, Decimal("0"))), "expectedEditedG": str(exp_edited_g)})

    # Stable IDs summary check (row_id and occurrence instance ids across reopen + item 1 edit).
    stable_ids = (
        nui["steelRowIdStableAcrossBaselineEditReopen"] is True
        and nui["aluminumRowIdStableAcrossSaveReopen"] is True
        and cadwb["summary"]["steelRowIdUnchangedEverywhere"] is True
        and nui["occurrenceInstanceIdsBaseline"] == nui["occurrenceInstanceIdsEdited"] == nui["occurrenceInstanceIdsReopened"]
        and nui["materialRevisionsReopened"] == [1, 2]
    )
    record("stable_ids_across_edit_save_reopen", stable_ids, {
        "steelRowId": cadwb["summary"]["steelRowId"], "aluRowId": cadwb["summary"]["aluRowId"],
        "occurrenceInstanceIds": nui["occurrenceInstanceIdsReopened"],
        "materialRevisionsReopened": nui["materialRevisionsReopened"],
    })

    out["pass"] = not failures
    out["failures"] = failures
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    if failures:
        print(f"INDEPENDENT_CHECK_FAILED ({len(failures)} failing assertions)", file=sys.stderr)
        for f in failures:
            print("  - " + str(f)[:300], file=sys.stderr)
        return 1
    print("INDEPENDENT_CHECK_OK (Decimal exact sums: 15.6 g -> 10.5 g; unknown density -> incomplete total, partial known 7.8 g)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
