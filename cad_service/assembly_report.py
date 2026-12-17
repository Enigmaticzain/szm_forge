"""Stable material-aware BOM aggregation for assembly report occurrences."""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Iterable


def _spec_data(spec: Any) -> Any:
    if hasattr(spec, "model_dump"):
        return spec.model_dump(mode="json")
    return spec


def geometry_revision(spec: Any) -> str:
    """Content revision of the normalized spec actually measured by the report."""
    canonical = json.dumps(
        _spec_data(spec), sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def aggregate_bom(items: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[int, str]]:
    """Group measured occurrences by geometry content and material inputs.

    Each occurrence carries its unrounded volume and mass. Totals use
    ``math.fsum`` over those masses; unknown densities make the row total
    unknown instead of silently treating it as zero.
    """
    grouped: dict[str, dict[str, Any]] = {}
    item_to_row: dict[int, str] = {}

    for item in items:
        revision = geometry_revision(item["spec"])
        material_id = item.get("material_id")
        material_grade = item.get("material_grade")
        density = item.get("density_kg_m3")
        identity = json.dumps(
            [revision, material_id, material_grade, density],
            ensure_ascii=False, separators=(",", ":"), allow_nan=False,
        )
        row_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        item_to_row[item["index"]] = row_id

        row = grouped.get(row_id)
        if row is None:
            row = grouped[row_id] = {
                "row_id": row_id,
                "geometry_revision": revision,
                "label_candidates": set(),
                "spec_kind": getattr(item["spec"], "kind", None)
                    or _spec_data(item["spec"]).get("kind", "?"),
                "material_id": material_id,
                "material_grade": material_grade,
                "density_kg_m3": density,
                "density_status": item["density_status"],
                "quantity": 0,
                "unit_volume_mm3": item["volume_mm3"],
                "unit_mass_kg": item["mass_kg"],
                "item_indices": [],
                "item_labels": [],
                "_known_masses": [],
                "_has_unknown_mass": False,
            }
        row["quantity"] += 1
        row["label_candidates"].add(item["label"].split(" #")[0])
        row["item_indices"].append(item["index"])
        row["item_labels"].append(item["label"])
        if item["mass_kg"] is None:
            row["_has_unknown_mass"] = True
        else:
            row["_known_masses"].append(item["mass_kg"])

    rows = []
    for row_id in sorted(grouped):
        row = grouped[row_id]
        row["label"] = min(row.pop("label_candidates"))
        known_mass = math.fsum(row.pop("_known_masses"))
        incomplete = row.pop("_has_unknown_mass")
        row["known_total_mass_kg"] = known_mass
        row["total_mass_kg"] = None if incomplete else known_mass
        rows.append(row)
    return rows, item_to_row
