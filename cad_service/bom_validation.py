"""Reconcile component material totals without performing a geometric union.

The producer uses unrounded row quantities and kg/m³. Comparing the same
binary64 inputs after multiplication and fsum permits 1e-12 relative error
(> 4,000 machine epsilons). There is no absolute floor that turns zero into
a positive mass. This is an arithmetic check, not a CAD accuracy estimate.
"""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import math
import sys

MAX_ITEMS = 1024
REL = 1e-12


class EngineeringValueError(ValueError):
    """An engineering producer supplied a malformed or inconsistent result."""


def require(condition, reason):
    if not condition:
        raise EngineeringValueError(reason)


def number(value):
    return type(value) in (float, int) and -sys.float_info.max <= value <= sys.float_info.max


def positive(value, label):
    require(number(value) and value > 0, f"{label} must be finite and positive")
    return float(value)


def equal(actual, expected, label, *, absolute=0.0):
    require(number(actual) and number(expected)
            and math.isclose(actual, expected, rel_tol=REL, abs_tol=absolute),
            f"inconsistent {label}")


def _sum(parts):
    try:
        return math.fsum(parts)
    except OverflowError as exc:
        raise EngineeringValueError("BOM sum overflow") from exc


def _units(record):
    units = record.get("units", {})
    expected = {"volume": "mm^3", "mass": "kg", "density": "kg/m^3"}
    require(isinstance(units, dict) and all(k in expected and expected[k] == v for k, v in units.items()),
            "invalid BOM units")
    for name, unit in expected.items():
        require(record.get(name + "_unit", unit) == unit, f"invalid {name} unit")
    require("unit" not in record, "a BOM mixes dimensions and has no single unit")


def expanded_sources(document):
    """Resolve membership without invoking a geometry kernel on historical reads."""
    spec = document.get("spec")
    require(isinstance(spec, Mapping) and spec.get("kind") == "assembly"
            and document.get("unit", "mm") == "mm", "expected an assembly in mm")
    items = spec.get("items")
    require(isinstance(items, list) and items, "missing assembly items")
    if spec.get("mounting") is not None:
        # Reuse the bounded expansion for generated cuts and suppressed fasteners.
        from .main import AssemblySpec, _expand_items
        try:
            return [item.model_dump(mode="json") for item in _expand_items(AssemblySpec.model_validate(spec))]
        except Exception as exc:
            raise EngineeringValueError("invalid mount definitions") from exc
    sources = []
    for item in items:
        require(isinstance(item, Mapping) and isinstance(item.get("spec"), Mapping), "invalid assembly item")
        pattern = item.get("pattern")
        require(pattern is None or isinstance(pattern, Mapping), "invalid pattern")
        count = 1 if pattern is None else pattern.get("count", 2)
        require(type(count) is int and 1 <= count <= 64 and len(sources) + count <= MAX_ITEMS,
                "invalid pattern count")
        if pattern is None:
            sources.append(item)
        else:
            base = item.get("label") or "item"
            sources.extend({**item, "label": f"{base} #{i+1}"} for i in range(count))
    return sources


def source_density(item, default):
    density = item.get("density_kg_m3")
    if density is None and item.get("material_id") is None and item.get("material_grade") is None:
        density = default
    if density is not None:
        positive(density, "density")
    return density


def geometry_key(spec):
    text = json.dumps(spec, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode()).hexdigest()


def row_key(geometry_revision, material_id, grade, density):
    data = [geometry_revision, material_id, grade, density]
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(text.encode()).hexdigest()


def _indices(values, count):
    require(isinstance(values, list) and all(type(i) is int and 0 <= i < count for i in values)
            and len(set(values)) == len(values), "invalid or repeated BOM indices")
    return set(values)


def box_volume(spec):
    return math.prod(positive(spec.get(key), key) for key in ("length", "width", "height"))


def validate_bom(value, document=None):
    """Validate a full assembly bill or the compact schema-3 legacy representation."""
    require(isinstance(value, dict), "expected BOM object")
    rows, total = value.get("bom"), value.get("total")
    require(isinstance(total, dict) and isinstance(rows, list) and 0 < len(rows) <= MAX_ITEMS,
            "empty or malformed BOM")
    _units(value)
    _units(total)
    count = total.get("count")
    require(type(count) is int and len(rows) <= count <= MAX_ITEMS, "invalid component count")
    for rec in (value, total):
        require("row_count" not in rec or type(rec["row_count"]) is int and rec["row_count"] == len(rows),
                "wrong BOM row count")
    sources = expanded_sources(document) if document is not None else None
    if sources is not None:
        require(len(sources) == count, "BOM does not cover the source occurrences")

    volumes, masses = [], []
    seen, row_ids, unknown = set(), set(), set()
    # The original compact codec only supplied quantity and unit volume.
    # Permit it when the saved source unambiguously supplies the missing density.
    compact = len(rows) == 1 and isinstance(rows[0], dict) and set(rows[0]) == {"quantity", "unit_volume_mm3"}
    if compact:
        require(sources is not None and all(
            s.get(key) == sources[0].get(key)
            for s in sources for key in ("spec", "material_id", "material_grade")),
                "ambiguous compact BOM")
    revisions = {}
    for row in rows:
        require(isinstance(row, dict), "invalid BOM row")
        _units(row)
        qty = row.get("quantity")
        require(type(qty) is int and 0 < qty <= count, "invalid BOM quantity")
        volume = positive(row.get("unit_volume_mm3"), "unit volume")
        extended = positive(volume * qty, "extended volume")
        volumes.append(extended)
        if "total_volume_mm3" in row:
            equal(row["total_volume_mm3"], extended, "row volume")

        if compact:
            indices = set(range(count))
            density = source_density(sources[0], document.get("density_kg_m3"))
        else:
            indices = _indices(row.get("item_indices"), count)
            labels = row.get("item_labels")
            require(isinstance(labels, list) and len(labels) == qty and all(isinstance(s, str) for s in labels),
                    "invalid BOM labels")
            require({"density_kg_m3", "unit_mass_kg", "total_mass_kg", "known_total_mass_kg",
                     "material_id", "material_grade", "spec_kind", "density_status"} <= row.keys(),
                    "missing BOM row evidence")
            require(row.get("label") == labels[0].split(" #")[0], "wrong BOM row label")
            if sources is not None:
                for i, label in zip(row["item_indices"], labels):
                    require(label == (sources[i].get("label") or f"item-{i}"), "wrong occurrence label")
            density = row["density_kg_m3"]
            material, grade = row["material_id"], row["material_grade"]
            require(all(x is None or isinstance(x, str) for x in (material, grade)), "invalid material identity")
            status = ("unknown" if density is None else "unverified_material"
                      if material is not None or grade is not None else "assumption")
            require(row["density_status"] == status, "inconsistent density status")
            revision = row.get("geometry_revision")
            require(isinstance(revision, str) and len(revision) == 64
                    and all(c in "0123456789abcdef" for c in revision), "invalid geometry revision")
            key = row_key(revision, material, grade, density)
            require(row.get("row_id") == key and key not in row_ids, "invalid or duplicate BOM row identity")
            row_ids.add(key)
        require(len(indices) == qty and seen.isdisjoint(indices), "quantity or repeated occurrence")
        seen.update(indices)
        if sources is not None:
            for i in indices:
                source = sources[i]
                require(source_density(source, document.get("density_kg_m3")) == density,
                        "BOM density differs from source")
                if not compact:
                    # Pattern copies share an immutable spec for this call only.
                    spec_id = id(source["spec"])
                    if spec_id not in revisions:
                        revisions[spec_id] = geometry_key(source["spec"])
                    require(source.get("material_id") == material and source.get("material_grade") == grade
                            and source["spec"].get("kind") == row["spec_kind"]
                            and revisions[spec_id] == revision,
                            "BOM definition or material differs from source")
                if source["spec"].get("kind") == "box":
                    # Exact B-Rep display volumes have six fractional mm³ digits.
                    equal(volume, box_volume(source["spec"]), "box volume", absolute=5.01e-7)
        if density is None:
            unknown.update(indices)
            if not compact:
                require(row["unit_mass_kg"] is None and row["total_mass_kg"] is None,
                        "unknown density must keep mass unknown")
                equal(row["known_total_mass_kg"], 0, "unknown row known subtotal")
        else:
            unit_mass = positive(volume * 1e-9 * positive(density, "density"), "computed mass")
            mass = positive(unit_mass * qty, "extended mass")
            masses.append(mass)
            if not compact:
                equal(row["unit_mass_kg"], unit_mass, "mass from density and mm³")
                equal(row["total_mass_kg"], mass, "row mass")
                equal(row["known_total_mass_kg"], mass, "row known mass")

    require(len(seen) == count, "missing BOM occurrences")
    equal(total.get("volume_mm3"), _sum(volumes), "summed component volume")
    known = _sum(masses)
    if not compact or "known_mass_kg" in total:
        equal(total.get("known_mass_kg"), known, "known mass")
    if not compact or "unknown_density_item_indices" in total:
        require(_indices(total.get("unknown_density_item_indices"), count) == unknown,
                "wrong unknown-density membership")
    require(total.get("mass_complete") is (not unknown) and "mass_kg" in total,
            "invalid mass completeness")
    if unknown:
        require(total["mass_kg"] is None, "partial mass cannot be complete")
    else:
        equal(total["mass_kg"], known, "total mass")
