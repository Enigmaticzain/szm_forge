"""
Chemistry module endpoints — real chemistry from free, open sources.

Sources (best-of-breed, all free):
  - Bowserinator/Periodic-Table-JSON (CC BY-SA 3.0), vendored at
    data/chemistry/periodic_table.json — 118 elements × 36 fields
    (masses, densities, melt/boil, shells, ionization energies, CPK
    colours, table positions, discovery data)
  - mendeleev (MIT) — rich element property database: descriptions,
    commercial uses, price, top producers, heat capacities, conductivities,
    crustal abundance, electron configuration, isotopes
  - RDKit (BSD-3-Clause) — SMILES parsing, molecular descriptors
    (MolWt, TPSA, LogP, HBD/HBA, rings), formula generation, InChIKey,
    and 3D conformer embedding for ball-and-stick rendering

All endpoints live under /api/chemistry/* (proxied by the node backend).
"""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Dataset (vendored Bowserinator periodic table, CC BY-SA 3.0)
# ---------------------------------------------------------------------------

DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "chemistry" / "periodic_table.json"
ATTRIBUTION = (
    "Element data: Bowserinator/Periodic-Table-JSON (CC BY-SA 3.0) · "
    "enrichment: mendeleev (MIT) · molecules: RDKit (BSD-3)"
)

_dataset_cache: Optional[List[Dict[str, Any]]] = None
_by_symbol: Dict[str, Dict[str, Any]] = {}


def _load_dataset() -> List[Dict[str, Any]]:
    global _dataset_cache, _by_symbol
    if _dataset_cache is None:
        try:
            raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
            elements = raw.get("elements", raw) if isinstance(raw, dict) else raw
            _dataset_cache = [e for e in elements if isinstance(e, dict) and e.get("symbol")]
            # cpk-hex in the source dataset has no '#' prefix — normalise once
            for e in _dataset_cache:
                cpk = e.get("cpk-hex")
                if isinstance(cpk, str) and cpk and not cpk.startswith("#"):
                    e["cpk-hex"] = f"#{cpk}"
            _by_symbol = {str(e["symbol"]).lower(): e for e in _dataset_cache}
            logger.info("Chemistry dataset: %d elements from %s", len(_dataset_cache), DATASET_PATH)
        except Exception as exc:
            logger.error("Failed to load periodic table dataset: %s", exc)
            _dataset_cache = []
    return _dataset_cache


def _dataset_element(symbol: str) -> Optional[Dict[str, Any]]:
    _load_dataset()
    return _by_symbol.get(str(symbol).strip().lower())


CATEGORY_MAP = {
    "diatomic nonmetal": "Nonmetal",
    "polyatomic nonmetal": "Nonmetal",
    "noble gas": "Noble gas",
    "alkali metal": "Alkali metal",
    "alkaline earth metal": "Alkaline earth metal",
    "metalloid": "Metalloid",
    "halogen": "Halogen",
    "transition metal": "Transition metal",
    "post-transition metal": "Post-transition metal",
    "lanthanide": "Lanthanide",
    "actinide": "Actinide",
    "unknown": "Unknown",
    "unknown prediction properties": "Unknown",
}


def _compact_element(e: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "number": e.get("number"),
        "symbol": e.get("symbol"),
        "name": e.get("name"),
        "category": e.get("category"),
        "categoryShort": CATEGORY_MAP.get(str(e.get("category", "")).lower(), "Unknown"),
        "state": e.get("phase") or e.get("state"),
        "atomicMass": e.get("atomic_mass"),
        "density": e.get("density"),
        "melt": e.get("melt"),
        "boil": e.get("boil"),
        "electronegativity": e.get("electronegativity_pauling"),
        "xpos": e.get("xpos"),
        "ypos": e.get("ypos"),
        "cpkColor": e.get("cpk-hex"),
        "summary": (e.get("summary") or "")[:220],
    }


# ---------------------------------------------------------------------------
# mendeleev enrichment (optional — degrade gracefully)
# ---------------------------------------------------------------------------

def _mendeleev_enrich(symbol: str) -> Dict[str, Any]:
    try:
        from mendeleev import element as mend_element

        el = mend_element(symbol)
        if el is None:
            return {}
        return {
            "description": getattr(el, "description", None),
            "uses": getattr(el, "uses", None),
            "nameOrigin": getattr(el, "name_origin", None),
            "discoveryYear": getattr(el, "discovery_year", None),
            "discoverers": getattr(el, "discoverers", None),
            "enPauling": getattr(el, "en_pauling", None),
            "electronAffinity": getattr(el, "electron_affinity", None),
            "specificHeatCapacity": getattr(el, "specific_heat_capacity", None),
            "molarHeatCapacity": getattr(el, "molar_heat_capacity", None),
            "thermalConductivity": getattr(el, "thermal_conductivity", None),
            "abundanceCrust": getattr(el, "abundance_crust", None),
            "abundanceSea": getattr(el, "abundance_sea", None),
            "pricePerKg": getattr(el, "price_per_kg", None),
            "atomicRadius": getattr(el, "atomic_radius", None),
            "vdwRadius": getattr(el, "vdw_radius", None),
            "electronConfiguration": getattr(el, "econf", None),
            "latticeStructure": getattr(el, "lattice_structure", None),
            "isRadioactive": getattr(el, "is_radioactive", None),
            "top3Producers": getattr(el, "top_3_producers", None),
            "recyclingRate": getattr(el, "recycling_rate", None),
            "isotopes": [
                {"mass": getattr(i, "mass", None), "abundance": getattr(i, "abundance", None)}
                for i in list(getattr(el, "isotopes", []) or [])[:8]
            ],
        }
    except Exception as exc:
        logger.warning("mendeleev enrichment failed for %s: %s", symbol, exc)
        return {}


# Properties exposed to the compare tool: (mendeleev attr, dataset key, unit)
COMPARE_PROPERTIES = {
    "atomic_weight": ("atomic_weight", "atomic_mass", "g/mol"),
    "density": ("density", "density", "g/cm³"),
    "melting_point": ("melting_point", "melt", "K"),
    "boiling_point": ("boiling_point", "boil", "K"),
    "specific_heat_capacity": ("specific_heat_capacity", "specific_heat_capacity", "J/(g·K)"),
    "molar_heat_capacity": ("molar_heat_capacity", None, "J/(mol·K)"),
    "thermal_conductivity": ("thermal_conductivity", "thermal_conductivity", "W/(m·K)"),
    "electronegativity_pauling": ("en_pauling", "electronegativity_pauling", "—"),
    "abundance_crust": ("abundance_crust", None, "ppm"),
    "price_per_kg": ("price_per_kg", None, "USD/kg"),
    "atomic_radius": ("atomic_radius", "atomic_radius", "pm"),
    "electron_affinity": ("electron_affinity", "electron_affinity", "eV"),
}


# ---------------------------------------------------------------------------
# Formula parsing (fallback when no SMILES is given)
# ---------------------------------------------------------------------------

_FORMULA_TOKEN = re.compile(r"([A-Z][a-z]?)(\d*)")


def _parse_formula(formula: str) -> Dict[str, int]:
    counts: Counter = Counter()
    pos = 0
    while pos < len(formula):
        m = _FORMULA_TOKEN.match(formula, pos)
        if not m or not m.group(1):
            raise ValueError(f"Cannot parse formula near: {formula[pos:]!r}")
        symbol, num = m.group(1), m.group(2)
        if not _dataset_element(symbol):
            raise ValueError(f"Unknown element symbol: {symbol}")
        counts[symbol] += int(num) if num else 1
        pos = m.end()
    if not counts:
        raise ValueError("Empty formula")
    return dict(counts)


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class MoleculeRequest(BaseModel):
    input: str = Field(..., min_length=1, max_length=200)
    kind: str = Field(default="auto", description="auto | smiles | formula")
    embed3d: bool = True


class CompareRequest(BaseModel):
    symbols: List[str] = Field(..., min_length=2, max_length=6)
    properties: List[str] = Field(default_factory=lambda: list(COMPARE_PROPERTIES)[:6])


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/chemistry/status")
async def chemistry_status():
    _load_dataset()
    status: Dict[str, Any] = {
        "status": "ok",
        "elements": len(_dataset_cache),
        "dataset": str(DATASET_PATH),
        "attribution": ATTRIBUTION,
        "rdkit": False,
        "mendeleev": False,
    }
    try:
        import rdkit

        status["rdkit"] = True
        status["rdkit_version"] = rdkit.__version__
    except ImportError:
        status["rdkit_detail"] = "not installed — formula fallback only"
    try:
        import mendeleev

        status["mendeleev"] = True
        status["mendeleev_version"] = mendeleev.__version__
    except ImportError:
        status["mendeleev_detail"] = "not installed — dataset fields only"
    return status


@router.get("/api/chemistry/elements")
async def chemistry_elements():
    _load_dataset()
    return {
        "count": len(_dataset_cache),
        "attribution": ATTRIBUTION,
        "elements": [_compact_element(e) for e in _dataset_cache],
    }


@router.get("/api/chemistry/elements/{symbol}")
async def chemistry_element_detail(symbol: str):
    base = _dataset_element(symbol)
    if base is None:
        raise HTTPException(status_code=404, detail=f"Unknown element '{symbol}'")
    detail = _compact_element(base)
    detail.update(
        {
            "shells": base.get("shells"),
            "electronConfiguration": base.get("electron_configuration_semantic")
            or base.get("electron_configuration"),
            "block": base.get("block"),
            "group": base.get("group"),
            "period": base.get("period"),
            "appearance": base.get("appearance"),
            "ionizationEnergies": (base.get("ionization_energies") or [])[:6],
            "discoveredBy": base.get("discovered_by"),
            "summary": base.get("summary"),
        }
    )
    detail["enrichment"] = _mendeleev_enrich(symbol)
    return detail


@router.post("/api/chemistry/molecule")
async def chemistry_molecule(request: MoleculeRequest):
    raw = request.input.strip()
    kind = request.kind.lower().strip()
    if kind == "auto":
        kind = "formula" if re.fullmatch(r"[A-Z][a-z]?\d*(?:[A-Z][a-z]?\d*)+", raw) and not any(
            c in raw for c in "=#()[]"
        ) else "smiles"

    looks_like_formula = bool(re.fullmatch(r"(?:[A-Z][a-z]?\d*)+", raw))

    # ---- formula path (no RDKit needed) ----
    if kind == "formula" or (kind == "auto" and looks_like_formula and not request.embed3d):
        try:
            counts = _parse_formula(raw)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        dataset = _load_dataset()
        mass_by_symbol = {str(e.get("symbol")): e.get("atomic_mass") for e in dataset}
        total = 0.0
        composition = []
        for sym, n in sorted(counts.items()):
            mass = mass_by_symbol.get(sym) or 0.0
            total += mass * n
            composition.append({"symbol": sym, "count": n, "massContribution": round(mass * n, 4)})
        return {
            "status": "success",
            "engine": "formula-parser",
            "input": raw,
            "kind": "formula",
            "formula": raw,
            "molecularWeight": round(total, 4),
            "composition": composition,
            "structure3d": None,
            "note": "Formula mode — use a SMILES for bonding, descriptors and 3D structure.",
        }

    # ---- SMILES path (RDKit) ----
    try:
        from rdkit import Chem
        from rdkit.Chem import Descriptors, Lipinski, rdMolDescriptors, inchi
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail="RDKit is not installed — SMILES analysis unavailable (formula mode works).",
        )

    mol = Chem.MolFromSmiles(raw)
    if mol is None:
        # maybe the user typed a formula into SMILES mode
        if looks_like_formula:
            try:
                counts = _parse_formula(raw)
            except ValueError:
                pass
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"'{raw}' is not a valid SMILES. It looks like a chemical formula — retry with kind='formula'.",
                )
        raise HTTPException(status_code=400, detail=f"Invalid SMILES: {raw}")

    composition_counts = Counter(atom.GetSymbol() for atom in mol.GetAtoms())
    dataset = _load_dataset()
    cpk = {str(e.get("symbol")): e.get("cpk-hex") for e in dataset}
    radius_by_symbol = {str(e.get("symbol")): e.get("atomic_mass") for e in dataset}

    result: Dict[str, Any] = {
        "status": "success",
        "engine": "rdkit",
        "input": raw,
        "kind": "smiles",
        "formula": rdMolDescriptors.CalcMolFormula(mol),
        "molecularWeight": round(Descriptors.MolWt(mol), 4),
        "exactMass": round(Descriptors.ExactMolWt(mol), 4),
        "heavyAtoms": mol.GetNumHeavyAtoms(),
        "rings": rdMolDescriptors.CalcNumRings(mol),
        "rotatableBonds": rdMolDescriptors.CalcNumRotatableBonds(mol),
        "hBondDonors": Lipinski.NumHDonors(mol),
        "hBondAcceptors": Lipinski.NumHAcceptors(mol),
        "tpsa": round(Descriptors.TPSA(mol), 2),
        "logp": round(Descriptors.MolLogP(mol), 3),
        "canonicalSmiles": Chem.MolToSmiles(mol),
        "inchiKey": inchi.MolToInchiKey(mol),
        "composition": [
            {
                "symbol": sym,
                "count": n,
                "massContribution": round((radius_by_symbol.get(sym) or 0.0) * n, 4),
            }
            for sym, n in sorted(composition_counts.items())
        ],
        "structure3d": None,
    }

    if request.embed3d:
        try:
            from rdkit.Chem import AllChem

            mol3d = Chem.Mol(mol)
            mol3d = Chem.AddHs(mol3d)
            status = AllChem.EmbedMolecule(mol3d, randomSeed=42)
            if status == 0:
                try:
                    AllChem.MMFFOptimizeMolecule(mol3d, maxIters=200)
                except Exception:
                    AllChem.UFFOptimizeMolecule(mol3d)
            conf = mol3d.GetConformer()
            atoms = []
            for atom in mol3d.GetAtoms():
                pos = conf.GetAtomPosition(atom.GetIdx())
                sym = atom.GetSymbol()
                atoms.append(
                    {
                        "symbol": sym,
                        "x": round(pos.x, 3),
                        "y": round(pos.y, 3),
                        "z": round(pos.z, 3),
                        "color": cpk.get(sym) or "#9aa4b2",
                    }
                )
            bonds = [
                [b.GetBeginAtomIdx(), b.GetEndAtomIdx(), str(b.GetBondType()).split(".")[-1]]
                for b in mol3d.GetBonds()
            ]
            result["structure3d"] = {"atoms": atoms, "bonds": bonds}
        except Exception as exc:
            logger.warning("3D embedding failed for %s: %s", raw, exc)
            result["structure3d_error"] = str(exc)

    return result


@router.post("/api/chemistry/compare")
async def chemistry_compare(request: CompareRequest):
    _load_dataset()
    props = [p for p in request.properties if p in COMPARE_PROPERTIES]
    if not props:
        raise HTTPException(
            status_code=400,
            detail=f"No valid properties. Choose from: {list(COMPARE_PROPERTIES)}",
        )

    rows = []
    for symbol in request.symbols:
        base = _dataset_element(symbol)
        if base is None:
            raise HTTPException(status_code=404, detail=f"Unknown element '{symbol}'")
        values: Dict[str, Optional[float]] = {}
        mend = None
        try:
            from mendeleev import element as mend_element

            mend = mend_element(symbol)
        except Exception:
            mend = None
        for prop in props:
            mend_attr, dataset_key, _unit = COMPARE_PROPERTIES[prop]
            value = None
            if mend is not None:
                value = getattr(mend, mend_attr, None)
            if value is None and dataset_key:
                value = base.get(dataset_key)
            if isinstance(value, (int, float)):
                values[prop] = round(float(value), 4)
        rows.append(
            {
                "symbol": base.get("symbol"),
                "name": base.get("name"),
                "cpkColor": base.get("cpk-hex"),
                "values": values,
            }
        )

    return {
        "status": "success",
        "properties": [
            {"key": p, "unit": COMPARE_PROPERTIES[p][2]} for p in props
        ],
        "rows": rows,
        "attribution": ATTRIBUTION,
    }
