from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List


ELEMENT_PROPERTY_TABLE: Dict[str, Dict[str, float]] = {
    # density kg/m^3, elastic modulus GPa, thermal conductivity W/(m*K), CTE 1/K, melt C
    "Al": {"density": 2700, "youngs": 69, "thermal": 237, "cte": 23.1e-6, "melt": 660},
    "Ti": {"density": 4507, "youngs": 116, "thermal": 21.9, "cte": 8.6e-6, "melt": 1668},
    "Fe": {"density": 7874, "youngs": 211, "thermal": 80, "cte": 11.8e-6, "melt": 1538},
    "Ni": {"density": 8908, "youngs": 200, "thermal": 90.9, "cte": 13.4e-6, "melt": 1455},
    "Cr": {"density": 7190, "youngs": 279, "thermal": 93.9, "cte": 4.9e-6, "melt": 1907},
    "Cu": {"density": 8960, "youngs": 117, "thermal": 401, "cte": 16.5e-6, "melt": 1085},
    "C": {"density": 2260, "youngs": 70, "thermal": 140, "cte": 2.0e-6, "melt": 3550},
    "Si": {"density": 2330, "youngs": 130, "thermal": 149, "cte": 2.6e-6, "melt": 1414},
    "Mg": {"density": 1738, "youngs": 45, "thermal": 156, "cte": 26e-6, "melt": 650},
    "Mn": {"density": 7470, "youngs": 198, "thermal": 7.8, "cte": 21.7e-6, "melt": 1246},
    "Mo": {"density": 10280, "youngs": 329, "thermal": 138, "cte": 4.8e-6, "melt": 2623},
    "W": {"density": 19250, "youngs": 411, "thermal": 174, "cte": 4.5e-6, "melt": 3422},
    "V": {"density": 6110, "youngs": 128, "thermal": 30.7, "cte": 8.4e-6, "melt": 1910},
    "B": {"density": 2340, "youngs": 400, "thermal": 27, "cte": 6e-6, "melt": 2076},
    "O": {"density": 1140, "youngs": 3, "thermal": 0.026, "cte": 50e-6, "melt": -219},
    "H": {"density": 0.09, "youngs": 0.001, "thermal": 0.18, "cte": 200e-6, "melt": -259},
}


@dataclass
class Constituent:
    symbol: str
    fraction: float


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "candidate"


def _positive(value: Any, fallback: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return fallback
    return parsed if math.isfinite(parsed) and parsed > 0 else fallback


def _normalize_constituents(raw_constituents: List[Dict[str, Any]]) -> List[Constituent]:
    constituents: List[Constituent] = []
    if not isinstance(raw_constituents, list):
        return constituents

    for item in raw_constituents:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol") or item.get("element") or item.get("name") or "").strip()
        if not symbol:
            continue
        # Normalize the label consistently with the Node endpoint, but retain
        # unknown names as submitted metadata rather than silently dropping the
        # caller's input. No property lookup or assessment is implied.
        symbol = symbol[0].upper() + symbol[1:].lower()
        fraction = _positive(item.get("fraction", item.get("percent", 0.0)), 0.0)
        if fraction > 0:
            constituents.append(Constituent(symbol=symbol, fraction=fraction))

    # Do not invent a default alloy when the caller supplied no usable
    # composition. The submitted input remains empty so it cannot be mistaken
    # for a measured or validated material.
    if not constituents:
        return []

    total = sum(item.fraction for item in constituents)
    if total <= 0:
        return []

    # Accept either fractions summing to 1 or percentages summing to 100.
    return [Constituent(item.symbol, item.fraction / total) for item in constituents]


class MaterialSynthesisEngine:
    """Composition lookup and an explicitly unavailable synthesis boundary."""

    optional_dependency_notes = {
        "rdkit": "Optional molecular featurization for polymers and organic additives.",
        "pymatgen": "Optional crystal/composition analysis for alloys and ceramics.",
        "matminer": "Optional featurizers and dataset-backed property models.",
        "mendeleev": "Element property database lookup.",
        "mp-api": "Materials Project online database (requires MP_API_KEY).",
    }

    @staticmethod
    def lookup_element(symbol: str) -> Dict[str, Any]:
        """Layered lookup: hardcoded → mendeleev → pymatgen."""
        sym = symbol.strip().capitalize()
        if sym in ELEMENT_PROPERTY_TABLE:
            return {"source": "hardcoded", "symbol": sym, "properties": ELEMENT_PROPERTY_TABLE[sym]}
        try:
            from mendeleev import element as mend_element
            el = mend_element(sym)
            return {
                "source": "mendeleev",
                "symbol": sym,
                "properties": {
                    "density": el.density or 0,
                    "atomic_mass": el.atomic_weight,
                    "melting_point": el.melting_point,
                },
            }
        except ImportError:
            pass
        except Exception:
            pass
        try:
            from pymatgen.core import Element
            el = Element(sym)
            return {"source": "pymatgen", "symbol": sym, "properties": {"atomic_mass": el.atomic_mass}}
        except ImportError:
            pass
        except Exception:
            pass
        return {"source": "none", "symbol": sym, "properties": {}}

    @staticmethod
    def lookup_formula(formula: str) -> Dict[str, Any]:
        """Lookup composition properties by chemical formula."""
        try:
            from pymatgen.core import Composition
            comp = Composition(formula)
            return {
                "source": "pymatgen",
                "formula": formula,
                "elements": {str(el): amt for el, amt in comp.items()},
                "weight": comp.weight,
            }
        except ImportError:
            return {"source": "hardcoded", "formula": formula, "message": "pymatgen not installed"}
        except Exception as exc:
            return {"source": "error", "formula": formula, "message": str(exc)}

    @staticmethod
    def synthesize(request: Dict[str, Any]) -> Dict[str, Any]:
        """Retain the requested composition without inventing an assessment.

        The old implementation multiplied heuristic property formulas and
        returned numeric viability scores. Those values are not measurements or
        validated design data. Until a validated material model is configured,
        this endpoint only normalizes the caller's composition and explicitly
        reports every assessment as unavailable.
        """
        name = str(request.get("name") or "").strip()
        family = str(request.get("family") or "").strip()
        process = str(request.get("process") or request.get("manufacturing_process") or "").strip()
        application = str(request.get("target_application") or request.get("targetApplication") or "").strip()
        constituents = _normalize_constituents(request.get("constituents") or [])
        composition = [
            {"symbol": item.symbol, "fraction": round(item.fraction, 4), "percent": round(item.fraction * 100, 2)}
            for item in constituents
        ]

        return {
            "status": "unavailable",
            "engine_used": "Unavailable — no validated material synthesis or property model",
            "target_application": application,
            "manufacturing_process": process,
            "viable": None,
            "viable_basis": "unavailable — no validated material assessment",
            "confidence": None,
            "confidence_status": "unavailable — no validated material assessment",
            "scores": {
                "manufacturing": None,
                "performance": None,
                "confidence": None,
            },
            "material": None,
            "property_status": "unavailable",
            "disclaimer": (
                "The submitted composition is retained as request metadata only. "
                "No material properties, viability assessment, or manufacturing "
                "recommendation was generated; catalog promotion is disabled."
            ),
            "recommendations": [],
            "input": {
                "name": name,
                "family": family,
                "constituents": composition,
            },
            "optional_dependency_notes": MaterialSynthesisEngine.optional_dependency_notes,
        }
