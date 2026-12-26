"""Versioned parametric family generator for standard parts (Assignment 14.001).

Standard-library only so contract tests and regeneration jobs run without the
full CAD kernel stack (fastapi/trimesh/numpy/shapely/OCP).

Separates:
* **Family recipe definitions** (typed dimension names, units, allowed ranges,
  standard revision, recipe version).
* **Authored instance parameters** (preserved verbatim with source units).
* **Canonical variant key & recipe hash** (deterministic SHA-256 over canonical
  JSON in mm).
* **Keyed shape cache** (indexed by recipe_hash + geometry_kernel_version +
  representation_mode, independent of authored parameters).

Reference inspiration:
* cq_warehouse ``Screw`` / ``Bearing`` parameter-table-to-factory separation
  (Apache-2.0, rev a57bb7a24762d367d66369f280a24c38a64e73dd).
* SZM Forge ``cad_service/standard_parts.py`` ISO/DIN/ASME tables.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

# ---------------------------------------------------------------------------
# Unit conversion (canonical internal unit: mm)
# ---------------------------------------------------------------------------

UNIT_TO_MM: Dict[str, float] = {
    "mm": 1.0,
    "cm": 10.0,
    "m": 1000.0,
    "in": 25.4,
    "inch": 25.4,
}


class FamilyValidationError(ValueError):
    """Raised when a family variant fails validation before builder invocation."""

    def __init__(self, message: str, *, code: str = "validation_error",
                 family_id: Optional[str] = None, field_name: Optional[str] = None) -> None:
        super().__init__(message)
        self.code = code
        self.family_id = family_id
        self.field_name = field_name


def to_mm(value: float, unit: str = "mm", *, field_name: str = "value") -> float:
    """Convert a finite numeric value from *unit* to millimetres."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FamilyValidationError(
            f"{field_name} must be a finite number",
            code="invalid_type",
            field_name=field_name,
        )
    fval = float(value)
    if not math.isfinite(fval):
        raise FamilyValidationError(
            f"{field_name} must be finite (got {value!r})",
            code="non_finite",
            field_name=field_name,
        )
    key = unit.strip().lower()
    factor = UNIT_TO_MM.get(key)
    if factor is None:
        raise FamilyValidationError(
            f"unsupported unit {unit!r} for {field_name} (supported: {sorted(UNIT_TO_MM)})",
            code="unsupported_unit",
            field_name=field_name,
        )
    return fval * factor


# ---------------------------------------------------------------------------
# Standard dimension tables (mirrors cad_service/standard_parts.py)
# ---------------------------------------------------------------------------

METRIC_PITCH: Dict[str, float] = {
    "M2": 0.4, "M2.5": 0.45, "M3": 0.5, "M4": 0.7, "M5": 0.8, "M6": 1.0,
    "M8": 1.25, "M10": 1.5, "M12": 1.75, "M14": 2.0, "M16": 2.0, "M18": 2.5,
    "M20": 2.5, "M22": 2.5, "M24": 3.0, "M27": 3.0, "M30": 3.5, "M33": 3.5,
    "M36": 4.0,
}

HEX_BOLT_HEAD: Dict[str, Tuple[float, float]] = {
    "M3": (5.5, 2.4), "M4": (7.0, 2.8), "M5": (8.0, 3.5), "M6": (10.0, 4.0),
    "M8": (13.0, 5.3), "M10": (16.0, 6.4), "M12": (18.0, 7.5), "M14": (21.0, 8.8),
    "M16": (24.0, 10.0), "M18": (27.0, 11.5), "M20": (30.0, 12.5),
    "M22": (32.0, 14.0), "M24": (36.0, 15.0), "M27": (41.0, 17.0),
    "M30": (46.0, 19.0), "M33": (50.0, 21.0), "M36": (55.0, 23.0),
}

WASHER_125A: Dict[str, Tuple[float, float, float]] = {
    "M3": (3.2, 7.0, 0.5), "M4": (4.3, 9.0, 0.8), "M5": (5.3, 10.0, 1.0),
    "M6": (6.4, 12.0, 1.6), "M8": (8.4, 16.0, 1.6), "M10": (10.5, 20.0, 2.0),
    "M12": (13.0, 24.0, 2.5), "M14": (15.0, 28.0, 2.5), "M16": (17.0, 30.0, 3.0),
    "M18": (19.0, 34.0, 3.0), "M20": (21.0, 37.0, 3.0), "M22": (23.0, 39.0, 3.0),
    "M24": (26.0, 44.0, 4.0), "M27": (30.0, 50.0, 4.0), "M30": (33.0, 56.0, 4.0),
    "M36": (39.0, 66.0, 5.0),
}

HEX_BOLT_LENGTH_MM: Tuple[float, float] = (8.0, 400.0)
DEFAULT_KERNEL_VERSION = "manifold-trimesh-1"
DEFAULT_REPRESENTATION_MODE = "simplified"


def _parse_metric_size(size: str) -> Tuple[str, float, float]:
    """Return (base_size, diameter_mm, pitch_mm) for a metric size string."""
    s = re.sub(r"\s+", "", str(size)).replace("×", "x").upper()
    m = re.fullmatch(r"M(\d+(?:\.\d+)?)(?:X(\d+(?:\.\d+)?))?", s)
    if not m:
        raise FamilyValidationError(
            f"unsupported size {size!r} (expected metric designation such as 'M8' or 'M10x1.25')",
            code="unsupported_size",
            field_name="size",
        )
    d = float(m.group(1))
    base = f"M{d:g}"
    if m.group(2):
        p = float(m.group(2))
    else:
        p = METRIC_PITCH.get(base)  # type: ignore[assignment]
        if p is None:
            raise FamilyValidationError(
                f"unsupported metric size {size!r}",
                code="unsupported_size",
                field_name="size",
            )
    if not (math.isfinite(d) and d > 0 and math.isfinite(p) and p > 0):
        raise FamilyValidationError(
            f"diameter and pitch must be positive and finite for {size!r}",
            code="invalid_dimension",
            field_name="size",
        )
    return base, d, p


# ---------------------------------------------------------------------------
# Typed recipe definitions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ParameterSpec:
    name: str
    param_type: str  # "str" | "float" | "bool"
    unit: str = "mm"
    required: bool = True
    default: Any = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    options: Optional[Tuple[str, ...]] = None


@dataclass(frozen=True)
class FamilyRecipe:
    family_id: str
    category: str
    part: str
    standard: str
    standard_revision: str
    recipe_version: int
    parameters: Tuple[ParameterSpec, ...]

    def spec_map(self) -> Dict[str, ParameterSpec]:
        return {p.name: p for p in self.parameters}


HEX_BOLT_RECIPE = FamilyRecipe(
    family_id="family.fastener.hex_bolt",
    category="fastener",
    part="hex_bolt",
    standard="ISO 4017 / DIN 933",
    standard_revision="2022-r1",
    recipe_version=1,
    parameters=(
        ParameterSpec(
            name="size",
            param_type="str",
            unit="1",
            required=True,
            default="M8",
            options=tuple(sorted(HEX_BOLT_HEAD.keys())),
        ),
        ParameterSpec(
            name="length",
            param_type="float",
            unit="mm",
            required=True,
            default=30.0,
            min_value=HEX_BOLT_LENGTH_MM[0],
            max_value=HEX_BOLT_LENGTH_MM[1],
        ),
        ParameterSpec(
            name="pitch",
            param_type="float",
            unit="mm",
            required=False,
            default=None,
            min_value=0.25,
            max_value=10.0,
        ),
        ParameterSpec(
            name="thread",
            param_type="str",
            unit="1",
            required=False,
            default="full",
            options=("full", "partial"),
        ),
        ParameterSpec(
            name="prop_class",
            param_type="str",
            unit="1",
            required=False,
            default="8.8",
            options=("4.6", "5.8", "8.8", "10.9", "12.9"),
        ),
    ),
)

WASHER_RECIPE = FamilyRecipe(
    family_id="family.fastener.washer",
    category="fastener",
    part="washer",
    standard="DIN 125A",
    standard_revision="2022-r1",
    recipe_version=1,
    parameters=(
        ParameterSpec(
            name="size",
            param_type="str",
            unit="1",
            required=True,
            default="M8",
            options=tuple(sorted(WASHER_125A.keys())),
        ),
    ),
)

FAMILY_RECIPES: Dict[str, FamilyRecipe] = {
    HEX_BOLT_RECIPE.family_id: HEX_BOLT_RECIPE,
    WASHER_RECIPE.family_id: WASHER_RECIPE,
}


# ---------------------------------------------------------------------------
# Canonical hashing & keyed shape cache
# ---------------------------------------------------------------------------

def canonical_json(data: Mapping[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def compute_recipe_hash(
    family_id: str,
    standard_revision: str,
    recipe_version: int,
    canonical_params: Mapping[str, Any],
) -> str:
    payload = {
        "family_id": family_id,
        "standard_revision": standard_revision,
        "recipe_version": recipe_version,
        "parameters": dict(canonical_params),
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def encode_variant_key(
    family_id: str,
    standard_revision: str,
    recipe_version: int,
    recipe_hash: str,
) -> str:
    return f"{family_id}@{standard_revision}/v{recipe_version}:{recipe_hash[:16]}"


def shape_cache_key(
    recipe_hash: str,
    kernel_version: str = DEFAULT_KERNEL_VERSION,
    representation_mode: str = DEFAULT_REPRESENTATION_MODE,
) -> str:
    payload = {
        "recipe_hash": recipe_hash,
        "kernel_version": kernel_version,
        "representation_mode": representation_mode,
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


@dataclass
class ShapeCacheEntry:
    cache_key: str
    recipe_hash: str
    kernel_version: str
    representation_mode: str
    bounds_mm: Dict[str, Any]
    metadata: Dict[str, Any]


@dataclass
class ShapeCache:
    """In-memory keyed shape cache independent of authored instance parameters."""

    _entries: Dict[str, ShapeCacheEntry] = field(default_factory=dict)
    hits: int = 0
    misses: int = 0

    def get(self, key: str) -> Optional[ShapeCacheEntry]:
        entry = self._entries.get(key)
        if entry is not None:
            self.hits += 1
        else:
            self.misses += 1
        return entry

    def put(self, entry: ShapeCacheEntry) -> None:
        self._entries[entry.cache_key] = entry

    def __len__(self) -> int:
        return len(self._entries)


# ---------------------------------------------------------------------------
# Validation & analytical geometry bounds
# ---------------------------------------------------------------------------

def _validate_and_normalize(
    recipe: FamilyRecipe,
    params: Mapping[str, Any],
    units: Optional[Mapping[str, str]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Validate *params* against *recipe* and return (authored, canonical_mm)."""
    units = units or {}
    authored: Dict[str, Any] = {}
    canonical: Dict[str, Any] = {}
    specs = recipe.spec_map()

    for name, spec in specs.items():
        if name in params and params[name] is not None:
            raw_val = params[name]
        elif spec.default is not None:
            raw_val = spec.default
        elif spec.required:
            raise FamilyValidationError(
                f"missing required parameter {name!r} for {recipe.family_id}",
                code="missing_parameter",
                family_id=recipe.family_id,
                field_name=name,
            )
        else:
            continue

        unit = units.get(name, spec.unit)
        authored[name] = {"value": raw_val, "unit": unit}

        if spec.param_type == "str":
            if not isinstance(raw_val, str) or not raw_val.strip():
                raise FamilyValidationError(
                    f"{name!r} must be a non-empty string",
                    code="invalid_type",
                    family_id=recipe.family_id,
                    field_name=name,
                )
            val_str = raw_val.strip()
            if name != "size" and spec.options and val_str not in spec.options:
                raise FamilyValidationError(
                    f"unsupported value {val_str!r} for {name!r} (allowed: {spec.options})",
                    code="unsupported_option",
                    family_id=recipe.family_id,
                    field_name=name,
                )
            canonical[name] = val_str
        elif spec.param_type == "float":
            val_mm = to_mm(raw_val, unit, field_name=name)
            if spec.min_value is not None and val_mm < spec.min_value:
                raise FamilyValidationError(
                    f"{name} {val_mm:g} mm is below minimum {spec.min_value:g} mm",
                    code="out_of_range",
                    family_id=recipe.family_id,
                    field_name=name,
                )
            if spec.max_value is not None and val_mm > spec.max_value:
                raise FamilyValidationError(
                    f"{name} {val_mm:g} mm exceeds maximum {spec.max_value:g} mm",
                    code="out_of_range",
                    family_id=recipe.family_id,
                    field_name=name,
                )
            canonical[name] = round(val_mm, 6)
        elif spec.param_type == "bool":
            if not isinstance(raw_val, bool):
                raise FamilyValidationError(
                    f"{name!r} must be a bool",
                    code="invalid_type",
                    family_id=recipe.family_id,
                    field_name=name,
                )
            canonical[name] = raw_val

    # Family-specific table validation
    if recipe.part == "hex_bolt":
        base, d, default_pitch = _parse_metric_size(canonical["size"])
        if base not in HEX_BOLT_HEAD:
            raise FamilyValidationError(
                f"unsupported hex_bolt size {canonical['size']!r}",
                code="unsupported_size",
                family_id=recipe.family_id,
                field_name="size",
            )
        canonical["size"] = base
        canonical["diameter_mm"] = round(d, 6)
        if "pitch" not in canonical:
            canonical["pitch"] = round(default_pitch, 6)
    elif recipe.part == "washer":
        base, _, _ = _parse_metric_size(canonical["size"])
        if base not in WASHER_125A:
            raise FamilyValidationError(
                f"unsupported washer size {canonical['size']!r}",
                code="unsupported_size",
                family_id=recipe.family_id,
                field_name="size",
            )
        canonical["size"] = base

    return authored, canonical


def _compute_bounds_mm(recipe: FamilyRecipe, canonical: Mapping[str, Any]) -> Dict[str, Any]:
    if recipe.part == "hex_bolt":
        s, k = HEX_BOLT_HEAD[canonical["size"]]
        r = s / math.sqrt(3.0)
        length = float(canonical["length"])
        return {
            "min": [round(-r, 6), round(-s / 2.0, 6), round(-k, 6)],
            "max": [round(r, 6), round(s / 2.0, 6), round(length, 6)],
            "size": [round(2.0 * r, 6), round(s, 6), round(length + k, 6)],
            "unit": "mm",
        }
    if recipe.part == "washer":
        d1, d2, t = WASHER_125A[canonical["size"]]
        return {
            "min": [round(-d2 / 2.0, 6), round(-d2 / 2.0, 6), 0.0],
            "max": [round(d2 / 2.0, 6), round(d2 / 2.0, 6), round(t, 6)],
            "size": [round(d2, 6), round(d2, 6), round(t, 6)],
            "bore_mm": d1,
            "unit": "mm",
        }
    raise FamilyValidationError(f"no bounds calculator for {recipe.family_id}")


# ---------------------------------------------------------------------------
# Public generator & regeneration job
# ---------------------------------------------------------------------------

def generate_variant(
    family_id: str,
    params: Mapping[str, Any],
    *,
    units: Optional[Mapping[str, str]] = None,
    cache: Optional[ShapeCache] = None,
    kernel_version: str = DEFAULT_KERNEL_VERSION,
    representation_mode: str = DEFAULT_REPRESENTATION_MODE,
    builder: Optional[Callable[[FamilyRecipe, Mapping[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Validate, hash, look up / populate shape cache, and return variant record."""
    recipe = FAMILY_RECIPES.get(family_id)
    if recipe is None:
        raise FamilyValidationError(
            f"unknown family_id {family_id!r} (supported: {sorted(FAMILY_RECIPES)})",
            code="unknown_family",
            family_id=family_id,
        )

    authored, canonical = _validate_and_normalize(recipe, params, units=units)
    recipe_hash = compute_recipe_hash(
        recipe.family_id,
        recipe.standard_revision,
        recipe.recipe_version,
        canonical,
    )
    variant_key = encode_variant_key(
        recipe.family_id,
        recipe.standard_revision,
        recipe.recipe_version,
        recipe_hash,
    )
    c_key = shape_cache_key(recipe_hash, kernel_version, representation_mode)

    cached = cache.get(c_key) if cache is not None else None
    cache_hit = cached is not None

    if cached is None:
        bounds = _compute_bounds_mm(recipe, canonical)
        metadata = builder(recipe, canonical) if builder is not None else {
            "standard": recipe.standard,
            "standard_revision": recipe.standard_revision,
        }
        entry = ShapeCacheEntry(
            cache_key=c_key,
            recipe_hash=recipe_hash,
            kernel_version=kernel_version,
            representation_mode=representation_mode,
            bounds_mm=bounds,
            metadata=metadata,
        )
        if cache is not None:
            cache.put(entry)
    else:
        entry = cached

    return {
        "family_id": recipe.family_id,
        "standard": recipe.standard,
        "standard_revision": recipe.standard_revision,
        "recipe_version": recipe.recipe_version,
        "variant_key": variant_key,
        "recipe_hash": recipe_hash,
        "cache_key": c_key,
        "cache_hit": cache_hit,
        "kernel_version": kernel_version,
        "representation_mode": representation_mode,
        "authored_parameters": authored,
        "canonical_parameters_mm": canonical,
        "bounds_mm": entry.bounds_mm,
        "metadata": entry.metadata,
    }


def regenerate_variants(
    requests: List[Mapping[str, Any]],
    *,
    cache: Optional[ShapeCache] = None,
    kernel_version: str = DEFAULT_KERNEL_VERSION,
    representation_mode: str = DEFAULT_REPRESENTATION_MODE,
) -> List[Dict[str, Any]]:
    """Batch regeneration job returning deterministic variant records."""
    if cache is None:
        cache = ShapeCache()
    results: List[Dict[str, Any]] = []
    for req in requests:
        results.append(
            generate_variant(
                str(req["family_id"]),
                req.get("params", {}),
                units=req.get("units"),
                cache=cache,
                kernel_version=kernel_version,
                representation_mode=representation_mode,
            )
        )
    return results
