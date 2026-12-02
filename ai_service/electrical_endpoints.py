"""
Electrical engineering module — calculator registry + real circuit solver + RF lab.

Sources (best-of-breed, all free):
  - lcapy 1.26 (MIT, David Chappell) — symbolic linear circuit analysis:
    modified nodal analysis operating point, transfer functions H(s), poles.
    Netlists use SPICE syntax (V1 1 0 dc 10 / R1 1 2 1k / C1 2 0 1u).
  - scikit-rf 2.3 (BSD-3-Clause) — RF network analysis: ABCD → S-parameter
    conversion, VSWR / return loss for lumped two-port filters and pads.
  - Standard references: IEC 60062 (resistor colour codes), ASTM B258 (AWG
    geometry), copper ρ = 1.724e-8 Ω·m, Horowitz & Hill (Art of Electronics)
    formulae for 555/ripple/regulator design.

Endpoints (proxied under /api/electrical/):
  GET  /api/electrical/calculators — registry metadata (schema-driven UI)
  POST /api/electrical/solve       — {id, params} → outputs + notes
  POST /api/electrical/circuit     — netlist → DC op point + H(s) + Bode + poles
  POST /api/electrical/rf          — lumped two-port → S-params, VSWR, losses
  GET  /api/electrical/presets     — example netlists + RF topologies
  GET  /api/electrical/status      — engine availability
"""

from __future__ import annotations

import logging
import math
import os
from typing import Any, Callable, Dict, List, Optional

# lcapy/matplotlib must never touch a display in the service process
os.environ.setdefault("MPLBACKEND", "Agg")

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()


def _out(label: str, value: Any, unit: str = "", note: str = "") -> Dict[str, Any]:
    return {"label": label, "value": value, "unit": unit, "note": note}


def _num(value: Optional[float], digits: int = 4) -> Any:
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value
    if math.isnan(value) or math.isinf(value):
        return None
    return round(value, digits)


def _p(params: Dict[str, Any], key: str, default: float = 0.0) -> float:
    v = params.get(key, default)
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Resistor colour-code tables (IEC 60062)
# ---------------------------------------------------------------------------

CC_DIGITS = {str(i): str(i) for i in range(10)}
CC_BAND = {"black": "0", "brown": "1", "red": "2", "orange": "3", "yellow": "4",
           "green": "5", "blue": "6", "violet": "7", "grey": "8", "white": "9"}
CC_MULT = {
    "black": "1", "brown": "10", "red": "100", "orange": "1e3", "yellow": "1e4",
    "green": "1e5", "blue": "1e6", "violet": "1e7", "grey": "1e8", "white": "1e9",
    "gold": "0.1", "silver": "0.01",
}
CC_TOL = {"brown": "1", "red": "2", "green": "0.5", "blue": "0.25", "violet": "0.1",
          "grey": "0.05", "gold": "5", "silver": "10", "none": "20"}

E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82]


def _nearest_e12(r: float) -> Optional[float]:
    if r <= 0:
        return None
    k = round(math.log10(r))
    best, best_d = None, None
    for base in E12:
        for mult in (10 ** (k - 1), 10 ** k, 10 ** (k + 1)):
            v = base * mult
            d = abs(math.log10(v / r))
            if best_d is None or d < best_d:
                best, best_d = v, d
    return best


# ---------------------------------------------------------------------------
# AWG wire table — geometry from the ASTM B258 formula, R from ρ_Cu/A
# ---------------------------------------------------------------------------

RHO_CU = 1.724e-8  # Ω·m at 20 °C


def _awg_diameter_mm(gauge: int) -> float:
    """d = 0.127 mm × 92^((36 − n)/39) — exact for any integer gauge."""
    return 0.127 * 92.0 ** ((36 - gauge) / 39.0)


def _awg_resistance_ohm_per_m(gauge: int) -> float:
    d = _awg_diameter_mm(gauge) * 1e-3
    return RHO_CU / (math.pi * d * d / 4.0)


# Typical free-air ampacity, 60 °C insulation, 30 °C rise (NEC-derived guide)
AWG_AMPS = {4: 85, 6: 65, 8: 50, 10: 40, 12: 30, 14: 25, 16: 22, 18: 18,
            20: 15, 22: 13, 24: 11, 26: 9, 28: 7, 30: 5}


# ---------------------------------------------------------------------------
# Calculator registry
# ---------------------------------------------------------------------------

class CalcSpec:
    def __init__(self, meta: Dict[str, Any], run: Callable[[Dict[str, Any]], Dict[str, Any]]):
        self.meta = meta
        self.run = run


CALCS: Dict[str, CalcSpec] = {}


def calc(meta: Dict[str, Any]):
    def deco(fn):
        CALCS[meta["id"]] = CalcSpec(meta, fn)
        return fn
    return deco


# ---- fundamentals ----------------------------------------------------------

@calc({
    "id": "ohm-law", "name": "Ohm's law / power wheel", "category": "Fundamentals",
    "description": "Any two of V, I, R, P → the other two.",
    "formula": "V = I·R, P = V·I = I²R = V²/R",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "V", "label": "Voltage", "unit": "V", "type": "number", "default": 12},
        {"key": "I", "label": "Current", "unit": "A", "type": "number", "default": 0},
        {"key": "R", "label": "Resistance", "unit": "Ω", "type": "number", "default": 240},
        {"key": "P", "label": "Power", "unit": "W", "type": "number", "default": 0},
    ],
})
def solve_ohm(p):
    V, I, R, P = (_p(p, "V"), _p(p, "I"), _p(p, "R"), _p(p, "P"))
    known = sum(1 for x in (V, I, R, P) if x != 0)
    if known < 2:
        raise HTTPException(status_code=400, detail="Provide exactly two known quantities")
    outs = []
    if V == 0 and I and R:
        V = I * R
    if V == 0 and P and I:
        V = P / I
    if V == 0 and P and R:
        V = math.sqrt(P * R)
    if I == 0 and V and R:
        I = V / R
    if I == 0 and P and V:
        I = P / V
    if I == 0 and P and R:
        I = math.sqrt(P / R)
    if R == 0 and V and I:
        R = V / I
    if R == 0 and P and I:
        R = P / (I * I)
    if R == 0 and V and P:
        R = V * V / P
    if P == 0 and V and I:
        P = V * I
    if P == 0 and I and R:
        P = I * I * R
    if P == 0 and V and R:
        P = V * V / R
    outs += [_out("Voltage", _num(V, 4), "V"), _out("Current", _num(I, 4), "A"),
             _out("Resistance", _num(R, 4), "Ω"), _out("Power", _num(P, 4), "W")]
    if P and P > 0.25:
        outs.append(_out("Min power rating", _num(P * 2, 3), "W", "50% derating → pick next up"))
    return {"outputs": outs, "notes": ["Ohm's law wheel — exactly two of the four were known."]}


@calc({
    "id": "voltage-divider", "name": "Voltage divider (with load)", "category": "Fundamentals",
    "description": "R1/R2 divider output, loaded by RL; includes output impedance.",
    "formula": "Vout = Vin·(R2∥RL)/(R1 + R2∥RL); Rout = R1∥R2",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "vin", "label": "Vin", "unit": "V", "type": "number", "default": 12},
        {"key": "r1", "label": "R1 (top)", "unit": "Ω", "type": "number", "default": 10000},
        {"key": "r2", "label": "R2 (bottom)", "unit": "Ω", "type": "number", "default": 10000},
        {"key": "rl", "label": "Load RL (0 = none)", "unit": "Ω", "type": "number", "default": 0},
    ],
})
def solve_divider(p):
    vin, r1, r2, rl = _p(p, "vin"), _p(p, "r1"), _p(p, "r2"), _p(p, "rl")
    if r1 <= 0 or r2 <= 0:
        raise HTTPException(status_code=400, detail="R1 and R2 must be > 0")
    r2eff = (r2 * rl / (r2 + rl)) if rl > 0 else r2
    vout = vin * r2eff / (r1 + r2eff)
    i_div = vin / (r1 + r2eff)
    rout = r1 * r2 / (r1 + r2)
    return {
        "outputs": [
            _out("Vout", _num(vout, 4), "V"),
            _out("Ratio", _num(vout / vin if vin else None, 4), "—"),
            _out("Divider current", _num(i_div * 1e3, 3), "mA"),
            _out("Output impedance", _num(rout, 2), "Ω", "stiff divider: Idiv ≥ 10× Iload"),
        ],
        "notes": ["Loaded output sags when RL is comparable to R2." if rl > 0 and rl < 10 * r2
                  else "Unloaded / stiff divider."],
    }


@calc({
    "id": "current-divider", "name": "Current divider", "category": "Fundamentals",
    "description": "Total current into two parallel resistors.",
    "formula": "I1 = Itot·R2/(R1+R2), I2 = Itot·R1/(R1+R2)",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "itot", "label": "Total current", "unit": "A", "type": "number", "default": 1},
        {"key": "r1", "label": "R1", "unit": "Ω", "type": "number", "default": 100},
        {"key": "r2", "label": "R2", "unit": "Ω", "type": "number", "default": 470},
    ],
})
def solve_current_divider(p):
    it, r1, r2 = _p(p, "itot"), _p(p, "r1"), _p(p, "r2")
    i1 = it * r2 / (r1 + r2)
    i2 = it * r1 / (r1 + r2)
    return {
        "outputs": [_out("I through R1", _num(i1, 5), "A"), _out("I through R2", _num(i2, 5), "A"),
                    _out("Parallel R", _num(r1 * r2 / (r1 + r2), 3), "Ω")],
        "notes": ["Check with the current-divider calculator or the circuit solver netlist."],
    }


@calc({
    "id": "resistor-network", "name": "Resistor series/parallel", "category": "Components",
    "description": "Combine a list of resistors in series or in parallel.",
    "formula": "series: ΣR; parallel: 1/Σ(1/R)",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "values", "label": "Values (Ω, comma-sep)", "unit": "Ω", "type": "number", "default": 100},
        {"key": "topology", "label": "Topology", "unit": "", "type": "select", "default": "parallel",
         "options": [{"value": "series", "label": "Series"}, {"value": "parallel", "label": "Parallel"}]},
    ],
})
def solve_resistor_network(p):
    raw = str(p.get("values", "100"))
    vals = []
    for tok in raw.replace(";", ",").split(","):
        tok = tok.strip()
        if not tok:
            continue
        mult = 1.0
        low = tok.lower()
        for suf, m in (("k", 1e3), ("m", 1e-3), ("meg", 1e6)):
            if low.endswith(suf):
                mult, tok = m, low[: -len(suf)]
                break
        vals.append(float(tok) * mult)
    if not vals:
        raise HTTPException(status_code=400, detail="No resistor values parsed")
    topo = str(p.get("topology", "parallel"))
    if topo == "series":
        rt = sum(vals)
    else:
        rt = 1.0 / sum(1.0 / v for v in vals)
    return {
        "outputs": [
            _out("Total R", _num(rt, 4), "Ω"),
            _out("Count", len(vals), "—"),
            _out("Spread", _num(max(vals) / min(vals) if min(vals) > 0 else None, 2), "×"),
        ],
        "notes": ["k = ×10³ suffix accepted (e.g. 4.7k, 100, 2.2M)."],
    }


@calc({
    "id": "wheatstone-bridge", "name": "Wheatstone bridge", "category": "Fundamentals",
    "description": "Balance condition and detector offset for a bridge with arms R1,R2 / R3,Rx.",
    "formula": "Balance: Rx = R2·R3/R1; Vout/Vs = R2/(R1+R2) − Rx/(R3+Rx)",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "r1", "label": "R1", "unit": "Ω", "type": "number", "default": 100},
        {"key": "r2", "label": "R2", "unit": "Ω", "type": "number", "default": 100},
        {"key": "r3", "label": "R3 (variable arm)", "unit": "Ω", "type": "number", "default": 100},
        {"key": "rx", "label": "Rx (unknown)", "unit": "Ω", "type": "number", "default": 100},
        {"key": "vs", "label": "Excitation Vs", "unit": "V", "type": "number", "default": 5},
    ],
})
def solve_wheatstone(p):
    r1, r2, r3, rx, vs = (_p(p, k) for k in ("r1", "r2", "r3", "rx", "vs"))
    if min(r1, r2, r3, rx) <= 0:
        raise HTTPException(status_code=400, detail="All resistances must be > 0")
    balanced = abs(rx - r2 * r3 / r1) < 1e-9 * max(rx, 1)
    rx_bal = r2 * r3 / r1
    vout = vs * (r2 / (r1 + r2) - rx / (r3 + rx))
    return {
        "outputs": [
            _out("Rx for balance", _num(rx_bal, 4), "Ω"),
            _out("Detector Vout", _num(vout * 1e3, 4), "mV"),
            _out("Offset vs excitation", _num(vout / vs if vs else None, 6), "—"),
            _out("Balanced?", "yes" if balanced else "no", "—",
                 "" if balanced else f"ΔRx = {rx - rx_bal:+.4g} Ω from balance"),
        ],
        "notes": ["Bridge sensors (strain gauges, RTDs) run slightly off balance — measure Vout, don't null it."],
    }


@calc({
    "id": "led-resistor", "name": "LED series resistor", "category": "Components",
    "description": "Current-limiting resistor for an LED from a supply rail.",
    "formula": "R = (Vsupply − Vf)/If; P = If²·R",
    "source": "Horowitz & Hill, Art of Electronics",
    "inputs": [
        {"key": "vs", "label": "Supply", "unit": "V", "type": "number", "default": 5},
        {"key": "vf", "label": "LED forward V", "unit": "V", "type": "number", "default": 2.0},
        {"key": "if_ma", "label": "LED current", "unit": "mA", "type": "number", "default": 15},
    ],
})
def solve_led(p):
    vs, vf, ifma = _p(p, "vs"), _p(p, "vf"), _p(p, "if_ma")
    if vs <= vf:
        raise HTTPException(status_code=400, detail="Supply must exceed LED forward voltage")
    i = ifma * 1e-3
    r = (vs - vf) / i
    e12 = _nearest_e12(r)
    p_r = i * i * r
    return {
        "outputs": [
            _out("R exact", _num(r, 2), "Ω"),
            _out("Nearest E12 (≥)", _num(e12, 1), "Ω"),
            _out("Actual current @ E12", _num((vs - vf) / e12 * 1e3 if e12 else None, 2), "mA"),
            _out("Resistor power", _num(p_r * 1e3, 2), "mW", "use ≥ 2× rating"),
        ],
        "notes": ["Vf: red ≈ 2.0 V, green ≈ 2.2 V, blue/white ≈ 3.2 V."],
    }


@calc({
    "id": "zener-regulator", "name": "Zener shunt regulator", "category": "Power",
    "description": "Series-R + Zener regulator: resistor, Zener power at no load.",
    "formula": "R = (Vin−Vz)/(Iload+Izmin); Pz(max) = Vz·(Vin−Vz)/R",
    "source": "Horowitz & Hill, Art of Electronics",
    "inputs": [
        {"key": "vin", "label": "Vin (must be > Vz)", "unit": "V", "type": "number", "default": 12},
        {"key": "vz", "label": "Zener voltage", "unit": "V", "type": "number", "default": 5.1},
        {"key": "iload_ma", "label": "Load current", "unit": "mA", "type": "number", "default": 10},
        {"key": "iz_ma", "label": "Zener keep-current", "unit": "mA", "type": "number", "default": 5},
    ],
})
def solve_zener(p):
    vin, vz, il, iz = _p(p, "vin"), _p(p, "vz"), _p(p, "iload_ma") * 1e-3, _p(p, "iz_ma") * 1e-3
    if vin <= vz:
        raise HTTPException(status_code=400, detail="Vin must exceed Vz")
    r = (vin - vz) / (il + iz)
    pz = vz * (vin - vz) / r
    pr = (vin - vz) ** 2 / r
    return {
        "outputs": [
            _out("Series R", _num(r, 2), "Ω", f"nearest E12 ≥: {_num(_nearest_e12(r), 1)} Ω"),
            _out("Zener power @ no-load", _num(pz * 1e3, 1), "mW", "size Zener ≥ this"),
            _out("R power (loaded)", _num(pr * 1e3, 1), "mW", ""),
            _out("R power @ no-load", _num((vin - vz) ** 2 / r * 1e3, 1), "mW", ""),
        ],
        "notes": ["Worst case for the Zener is zero load current — all current steers into it."],
    }


@calc({
    "id": "resistor-color-code", "name": "Resistor colour code (IEC 60062)", "category": "Components",
    "description": "Decode a 4-band resistor: two digits, multiplier, tolerance.",
    "formula": "R = (band1 band2) × multiplier ± tolerance",
    "source": "IEC 60062",
    "inputs": [
        {"key": "b1", "label": "Band 1 (digit)", "unit": "", "type": "select", "default": "brown",
         "options": [{"value": k, "label": f"{k} = {v}"} for k, v in CC_BAND.items()]},
        {"key": "b2", "label": "Band 2 (digit)", "unit": "", "type": "select", "default": "black",
         "options": [{"value": k, "label": f"{k} = {v}"} for k, v in CC_BAND.items()]},
        {"key": "b3", "label": "Band 3 (multiplier)", "unit": "", "type": "select", "default": "red",
         "options": [{"value": k, "label": f"{k} (×{float(v):g})"} for k, v in CC_MULT.items()]},
        {"key": "b4", "label": "Band 4 (tolerance)", "unit": "", "type": "select", "default": "gold",
         "options": [{"value": k, "label": f"{k} (±{v}%)" } for k, v in CC_TOL.items()]},
    ],
})
def solve_color_code(p):
    b1 = CC_BAND[str(p.get("b1", "brown"))]
    b2 = CC_BAND[str(p.get("b2", "black"))]
    mult = float(CC_MULT[str(p.get("b3", "red"))])
    tol = float(CC_TOL[str(p.get("b4", "gold"))])
    r = (int(b1) * 10 + int(b2)) * mult
    def fmt(x):
        for suf, m in (("MΩ", 1e6), ("kΩ", 1e3), ("Ω", 1.0), ("mΩ", 1e-3)):
            if x >= m:
                return f"{x / m:g} {suf}"
        return f"{x * 1e3:g} µΩ"
    e_family = "E24/E96 (2-digit bands)" if tol <= 2 else "E12 (±5–20%)"
    return {
        "outputs": [
            _out("Resistance", fmt(r), "—"),
            _out("Tolerance", tol, "%"),
            _out("Range", f"{fmt(r * (1 - tol / 100))} … {fmt(r * (1 + tol / 100))}", "—"),
            _out("Series family", e_family, "—"),
        ],
        "notes": ["Brown-black-red-gold = 1 kΩ ±5%."],
    }


@calc({
    "id": "awg-wire", "name": "AWG wire gauge (copper)", "category": "Components",
    "description": "Geometry from the ASTM B258 formula, DC resistance from ρ_Cu/A, voltage drop for a run.",
    "formula": "d = 0.127·92^((36−n)/39) mm; R = ρ/A; Vdrop = 2·L·I·R′",
    "source": "ASTM B258; copper ρ = 1.724e-8 Ω·m @20 °C",
    "inputs": [
        {"key": "gauge", "label": "AWG gauge", "unit": "", "type": "select", "default": "18",
         "options": [{"value": str(g), "label": f"{g} AWG"} for g in (4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28)]},
        {"key": "length_m", "label": "One-way length", "unit": "m", "type": "number", "default": 5},
        {"key": "current_a", "label": "Current", "unit": "A", "type": "number", "default": 2},
    ],
})
def solve_awg(p):
    g = int(float(p.get("gauge", 18)))
    length, current = _p(p, "length_m"), _p(p, "current_a")
    d = _awg_diameter_mm(g)
    rpm = _awg_resistance_ohm_per_m(g)
    vdrop = 2 * length * current * rpm
    ploss = 2 * length * current * current * rpm
    amp = AWG_AMPS.get(g)
    outs = [
        _out("Diameter", _num(d, 3), "mm"),
        _out("Cross-section", _num(math.pi * (d / 2) ** 2, 3), "mm²"),
        _out("DC resistance", _num(rpm * 1e3, 3), "mΩ/m"),
        _out("Typical ampacity", amp if amp else "—", "A", "free air, 60 °C insulation (guide)"),
        _out("Loop Vdrop", _num(vdrop * 1e3, 2), "mV", f"round trip {2 * length} m"),
        _out("Loop loss", _num(ploss, 4), "W"),
    ]
    if amp and current > amp:
        outs.append(_out("⚠ Over ampacity", f"needs ≥ {g - 2} AWG-ish", "—", "increase gauge or shorten run"))
    return {"outputs": outs, "notes": ["Copper at 20 °C; resistance rises ≈ 0.39 %/K."]}


@calc({
    "id": "capacitor-bank", "name": "Capacitor bank + energy", "category": "Components",
    "description": "Combine capacitors series/parallel and compute stored energy.",
    "formula": "series: 1/Σ(1/C); parallel: ΣC; E = ½CV²",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "values", "label": "Values (F or uF/nF, comma-sep)", "unit": "", "type": "number", "default": "100u,100u,10u"},
        {"key": "topology", "label": "Topology", "unit": "", "type": "select", "default": "parallel",
         "options": [{"value": "series", "label": "Series"}, {"value": "parallel", "label": "Parallel"}]},
        {"key": "v", "label": "Applied voltage", "unit": "V", "type": "number", "default": 400},
    ],
})
def solve_cap_bank(p):
    vals = []
    for tok in str(p.get("values", "100u")).replace(";", ",").split(","):
        tok = tok.strip().lower()
        if not tok:
            continue
        mult = 1.0
        for suf, m in (("uf", 1e-6), ("nf", 1e-9), ("pf", 1e-12), ("µf", 1e-6), ("u", 1e-6), ("n", 1e-9), ("p", 1e-12)):
            if tok.endswith(suf):
                mult, tok = m, tok[: -len(suf)]
                break
        vals.append(float(tok) * mult)
    if not vals:
        raise HTTPException(status_code=400, detail="No capacitor values parsed")
    topo = str(p.get("topology", "parallel"))
    c = sum(vals) if topo == "parallel" else 1.0 / sum(1.0 / v for v in vals)
    v = _p(p, "v")
    e = 0.5 * c * v * v
    return {
        "outputs": [
            _out("Total C", _num(c, 8), "F"),
            _out("Stored energy", _num(e, 4), "J", f"@ {v:g} V"),
            _out("Energy density", _num(e / c if c else None, 2), "J/F·…", ""),
        ],
        "notes": ["Series stacks share voltage — balance resistors required above ~50 V.",
                  "⚠ Energy > 10 J can be lethal; discharge before touching." if e > 10 else ""],
    }


# ---- timing & filters -------------------------------------------------------

@calc({
    "id": "rc-timing", "name": "RC time constant", "category": "Timing",
    "description": "Charge/discharge timing: 63.2 %/step, 5τ ≈ full.",
    "formula": "τ = R·C; t63 = τ; t99 ≈ 5τ; f_-3dB = 1/(2πRC)",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "r", "label": "R", "unit": "Ω", "type": "number", "default": 10000},
        {"key": "c", "label": "C", "unit": "F", "type": "number", "default": 1e-6},
    ],
})
def solve_rc(p):
    r, c = _p(p, "r"), _p(p, "c")
    tau = r * c
    fc = 1 / (2 * math.pi * tau)
    return {
        "outputs": [
            _out("Time constant τ", _num(tau, 6), "s"),
            _out("63.2 % (1τ)", _num(tau, 6), "s"),
            _out("99.3 % (5τ)", _num(5 * tau, 6), "s"),
            _out("−3 dB corner", _num(fc, 3), "Hz"),
        ],
        "notes": ["Same RC sets both timer and filter corner: fc = 1/(2πτ)."],
    }


@calc({
    "id": "ne555-astable", "name": "NE555 astable", "category": "Timing",
    "description": "Classic 555 astable frequency and duty cycle.",
    "formula": "f = 1.443/((Ra+2Rb)·C); D = (Ra+Rb)/(Ra+2Rb)",
    "source": "NE555 datasheet / Horowitz & Hill",
    "inputs": [
        {"key": "ra", "label": "Ra", "unit": "Ω", "type": "number", "default": 4700},
        {"key": "rb", "label": "Rb", "unit": "Ω", "type": "number", "default": 100000},
        {"key": "c", "label": "C", "unit": "F", "type": "number", "default": 1e-6},
    ],
})
def solve_555(p):
    ra, rb, c = _p(p, "ra"), _p(p, "rb"), _p(p, "c")
    f = 1.443 / ((ra + 2 * rb) * c)
    duty = (ra + rb) / (ra + 2 * rb) * 100
    return {
        "outputs": [
            _out("Frequency", _num(f, 3), "Hz"),
            _out("Period", _num(1 / f, 6), "s"),
            _out("Duty cycle (high)", _num(duty, 2), "%", "always > 50% in astable"),
            _out("Recommended C range", "1 nF … 100 µF", "—", "electrolytics leak → timing drift"),
        ],
        "notes": ["For < 50 % duty add a diode across Rb (steer charge through the diode)."],
    }


@calc({
    "id": "rl-timing", "name": "RL time constant", "category": "Timing",
    "description": "Inductive turn-on/turn-off transient.",
    "formula": "τ = L/R; i(t) = I∞(1−e^(−t/τ)); V_L = L·di/dt",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "l", "label": "L", "unit": "H", "type": "number", "default": 0.01},
        {"key": "r", "label": "R (loop)", "unit": "Ω", "type": "number", "default": 10},
        {"key": "v", "label": "Supply", "unit": "V", "type": "number", "default": 24},
    ],
})
def solve_rl(p):
    l, r, v = _p(p, "l"), _p(p, "r"), _p(p, "v")
    tau = l / r
    i_inf = v / r
    return {
        "outputs": [
            _out("τ = L/R", _num(tau, 6), "s"),
            _out("Final current", _num(i_inf, 4), "A"),
            _out("Energy stored", _num(0.5 * l * i_inf * i_inf, 5), "J"),
            _out("V spike @ 1 µs interrupt", _num(l * i_inf / 1e-6, 1), "V", "add flyback diode!"),
        ],
        "notes": ["Breaking an inductive current fast produces large L·di/dt spikes — always clamp with a diode/TVS."],
    }


@calc({
    "id": "lc-resonance", "name": "LC resonance & Q", "category": "Filters",
    "description": "Series/parallel LC resonant frequency, characteristic impedance and Q.",
    "formula": "f0 = 1/(2π√LC); Z0 = √(L/C); Q_series = Z0/R; BW = f0/Q",
    "source": "Standard circuit theory",
    "inputs": [
        {"key": "l", "label": "L", "unit": "H", "type": "number", "default": 1e-3},
        {"key": "c", "label": "C", "unit": "F", "type": "number", "default": 1e-9},
        {"key": "r", "label": "Series R (ESR)", "unit": "Ω", "type": "number", "default": 1},
    ],
})
def solve_lc(p):
    l, c, r = _p(p, "l"), _p(p, "c"), _p(p, "r")
    if l <= 0 or c <= 0:
        raise HTTPException(status_code=400, detail="L and C must be > 0")
    f0 = 1 / (2 * math.pi * math.sqrt(l * c))
    z0 = math.sqrt(l / c)
    q = z0 / r if r > 0 else float("inf")
    bw = f0 / q if r > 0 else None
    return {
        "outputs": [
            _out("Resonant f0", _num(f0, 2), "Hz"),
            _out("Z0 = √(L/C)", _num(z0, 2), "Ω"),
            _out("Q (series)", _num(q, 2), "—"),
            _out("Bandwidth", _num(bw, 2) if bw else None, "Hz"),
            _out("ω0", _num(2 * math.pi * f0, 1), "rad/s"),
        ],
        "notes": ["Try this netlist in the Circuit tab: V1 1 0 / L1 1 2 / C1 2 0, transfer 1→2."],
    }


@calc({
    "id": "rc-lowpass-design", "name": "RC filter design", "category": "Filters",
    "description": "Pick R and C for a target −3 dB corner (E12-friendly values).",
    "formula": "fc = 1/(2πRC)",
    "source": "Standard filter design practice",
    "inputs": [
        {"key": "fc", "label": "Target corner", "unit": "Hz", "type": "number", "default": 1000},
        {"key": "c_pref", "label": "Prefer C ≈", "unit": "F", "type": "number", "default": 1e-9},
    ],
})
def solve_rc_design(p):
    fc, cpref = _p(p, "fc"), _p(p, "c_pref")
    if fc <= 0 or cpref <= 0:
        raise HTTPException(status_code=400, detail="fc and C must be > 0")
    r = 1 / (2 * math.pi * fc * cpref)
    r12 = _nearest_e12(r)
    c_real = 1 / (2 * math.pi * r12 * fc) if r12 else None
    return {
        "outputs": [
            _out("R exact", _num(r, 2), "Ω"),
            _out("R (E12)", _num(r12, 1), "Ω"),
            _out("C exact", _num(cpref, 10), "F"),
            _out("fc with E12 R", _num(fc if r12 is None else 1 / (2 * math.pi * r12 * cpref), 3), "Hz"),
            _out("Slope", "−20 dB/dec", "—", "first order; cascade for steeper"),
        ],
        "notes": ["Keep R in 100 Ω … 1 MΩ so source/load don't shift the corner."],
    }


# ---- power -----------------------------------------------------------------

@calc({
    "id": "three-phase-power", "name": "Three-phase power", "category": "Power",
    "description": "Real/reactive/apparent power from line quantities.",
    "formula": "P = √3·VLL·I·cosφ; Q = √3·VLL·I·sinφ; S = √3·VLL·I",
    "source": "IEEE / IEC 60038 practice",
    "inputs": [
        {"key": "vll", "label": "Line-line voltage", "unit": "V", "type": "number", "default": 400},
        {"key": "i", "label": "Line current", "unit": "A", "type": "number", "default": 10},
        {"key": "pf", "label": "cos φ", "unit": "", "type": "number", "default": 0.85},
    ],
})
def solve_3phase(p):
    v, i, pf = _p(p, "vll"), _p(p, "i"), _p(p, "pf")
    if abs(pf) > 1:
        raise HTTPException(status_code=400, detail="cos φ must be within ±1")
    s = math.sqrt(3) * v * i
    pw = s * pf
    q = s * math.sin(math.acos(pf))
    return {
        "outputs": [
            _out("Active P", _num(pw, 1), "W"),
            _out("Reactive Q", _num(q, 1), "var"),
            _out("Apparent S", _num(s, 1), "VA"),
            _out("Phase angle φ", _num(math.degrees(math.acos(pf)), 2), "°"),
        ],
        "notes": ["Star: VLL = √3·Vphase; delta: Illine = √3·Iphase."],
    }


@calc({
    "id": "motor-current", "name": "Motor full-load current", "category": "Power",
    "description": "Line current from shaft power, with efficiency and power factor.",
    "formula": "1φ: I = P/(V·η·cosφ); 3φ: I = P/(√3·V·η·cosφ)",
    "source": "NEMA MG-1 / IEC 60034 conventions",
    "inputs": [
        {"key": "p_kw", "label": "Shaft power", "unit": "kW", "type": "number", "default": 5.5},
        {"key": "v", "label": "Voltage", "unit": "V", "type": "number", "default": 400},
        {"key": "phases", "label": "Phases", "unit": "", "type": "select", "default": "3",
         "options": [{"value": "1", "label": "Single-phase"}, {"value": "3", "label": "Three-phase"}]},
        {"key": "eff", "label": "Efficiency η", "unit": "", "type": "number", "default": 0.89},
        {"key": "pf", "label": "cos φ", "unit": "", "type": "number", "default": 0.85},
    ],
})
def solve_motor(p):
    pkw, v, eff, pf = _p(p, "p_kw"), _p(p, "v"), _p(p, "eff"), _p(p, "pf")
    phases = int(float(p.get("phases", 3)))
    pout = pkw * 1e3
    if min(v, eff, pf) <= 0:
        raise HTTPException(status_code=400, detail="V, η and cos φ must be > 0")
    i = pout / (v * eff * pf) if phases == 1 else pout / (math.sqrt(3) * v * eff * pf)
    return {
        "outputs": [
            _out("Full-load current", _num(i, 3), "A"),
            _out("Input power", _num(pout / eff, 1), "W"),
            _out("Locked-rotor (DOL)", _num(i * 7, 1), "A", "≈ 6–8× FLA; use soft-start/star-delta"),
            _out("Apparent S", _num(v * i if phases == 1 else math.sqrt(3) * v * i, 1), "VA"),
        ],
        "notes": ["IEC 60034: nameplate current at rated load, voltage and frequency."],
    }


@calc({
    "id": "battery-runtime", "name": "Battery capacity & runtime", "category": "Power",
    "description": "Watt-hours, C-rate current and runtime for a load.",
    "formula": "E = V·Ah; I = C-rate·Ah; t = Ah/I = 1/C-rate (h)",
    "source": "Battery datasheet conventions",
    "inputs": [
        {"key": "v", "label": "Pack voltage", "unit": "V", "type": "number", "default": 11.1},
        {"key": "ah", "label": "Capacity", "unit": "Ah", "type": "number", "default": 5},
        {"key": "load_w", "label": "Load power", "unit": "W", "type": "number", "default": 20},
        {"key": "cutoff", "label": "Usable fraction", "unit": "", "type": "number", "default": 0.8},
    ],
})
def solve_battery(p):
    v, ah, load, frac = _p(p, "v"), _p(p, "ah"), _p(p, "load_w"), _p(p, "cutoff", 0.8)
    if min(v, ah, load) <= 0:
        raise HTTPException(status_code=400, detail="V, Ah and load must be > 0")
    e = v * ah
    i = load / v
    t = (ah * frac) / i
    return {
        "outputs": [
            _out("Energy", _num(e, 2), "Wh"),
            _out("Load current", _num(i, 3), "A"),
            _out("C-rate", _num(i / ah, 3), "C"),
            _out("Runtime (usable)", _num(t, 2), "h", f"{frac * 100:g}% of nameplate"),
        ],
        "notes": ["Li-ion: 0.8 usable is typical; lead-acid sag hard above 0.5 C (Peukert)."],
    }


@calc({
    "id": "rectifier-ripple", "name": "Rectifier + reservoir ripple", "category": "Power",
    "description": "Capacitor-input rectifier DC level and ripple voltage.",
    "formula": "Vdc ≈ √2·Vac − n·Vd; Vripple(pp) = Iload/(f_ripple·C)",
    "source": "Horowitz & Hill, Art of Electronics",
    "inputs": [
        {"key": "vac", "label": "AC rms", "unit": "V", "type": "number", "default": 12},
        {"key": "line_hz", "label": "Line frequency", "unit": "Hz", "type": "number", "default": 50},
        {"key": "c", "label": "Reservoir C", "unit": "F", "type": "number", "default": 1000e-6},
        {"key": "iload_ma", "label": "Load current", "unit": "mA", "type": "number", "default": 100},
        {"key": "topo", "label": "Topology", "unit": "", "type": "select", "default": "bridge",
         "options": [{"value": "half", "label": "Half-wave (1 diode)"},
                     {"value": "bridge", "label": "Full-wave bridge (2 diodes)"},
                     {"value": "center", "label": "Centre-tap (2 diodes)"}]},
    ],
})
def solve_rectifier(p):
    vac, line, c, il = _p(p, "vac"), _p(p, "line_hz"), _p(p, "c"), _p(p, "iload_ma") * 1e-3
    topo = str(p.get("topo", "bridge"))
    if c <= 0:
        raise HTTPException(status_code=400, detail="C must be > 0")
    vpk = vac * math.sqrt(2)
    drops = 0.7 if topo == "half" else 1.4
    fr = line if topo == "half" else 2 * line
    vdc = max(vpk - drops, 0)
    ripple = il / (fr * c)
    return {
        "outputs": [
            _out("Peak", _num(vpk, 3), "V"),
            _out("Vdc (approx)", _num(vdc, 3), "V", f"−{drops:g} V diode drops"),
            _out("Ripple pp", _num(ripple * 1e3, 3), "mV", f"@ {fr:g} Hz ripple"),
            _out("Ripple %", _num(ripple / vdc * 100 if vdc else None, 3), "%"),
            _out("Peak diode current", _num(il * (1 + math.sqrt(vpk / max(ripple, 1e-9) / 2)) if ripple > 0 else il, 2), "A",
                 "short conduction angle → size diode ≥ 3× Iavg"),
        ],
        "notes": ["Bigger C → less ripple but taller, narrower diode current spikes."],
    }


@calc({
    "id": "transformer", "name": "Transformer ratio & impedance match", "category": "Magnetics",
    "description": "Turns ratio, current ratio and reflected impedance (ideal).",
    "formula": "N = Vp/Vs; Zp = N²·Zs; Is = Ip·N",
    "source": "Standard transformer theory",
    "inputs": [
        {"key": "vp", "label": "Primary V", "unit": "V", "type": "number", "default": 230},
        {"key": "vs", "label": "Secondary V", "unit": "V", "type": "number", "default": 12},
        {"key": "zs", "label": "Secondary load", "unit": "Ω", "type": "number", "default": 8},
        {"key": "ip_max_a", "label": "Max primary current", "unit": "A", "type": "number", "default": 1},
    ],
})
def solve_transformer(p):
    vp, vs, zs, ip = _p(p, "vp"), _p(p, "vs"), _p(p, "zs"), _p(p, "ip_max_a")
    if min(vp, vs, zs) <= 0:
        raise HTTPException(status_code=400, detail="Voltages and load must be > 0")
    n = vp / vs
    zp = n * n * zs
    pwr = vp * ip
    isec = pwr / vs
    return {
        "outputs": [
            _out("Turns ratio N", _num(n, 3), "—"),
            _out("Reflected Zp", _num(zp, 2), "Ω"),
            _out("Max VA", _num(pwr, 1), "VA"),
            _out("Secondary current @ max", _num(isec, 3), "A"),
            _out("Mains fuse (slow-blow)", _num(pwr / 230 * 1.6, 2), "A", "≈1.6× primary current"),
        ],
        "notes": ["Real transformers: +5–10 % regulation, magnetising current, leakage inductance."],
    }


@calc({
    "id": "skin-depth", "name": "Skin depth (copper/aluminium)", "category": "Magnetics",
    "description": "AC current confinement depth and litz-wire guidance.",
    "formula": "δ = √(ρ/(π·f·μ)); μ ≈ μ0 for Cu/Al",
    "source": "Standard eddy-current theory",
    "inputs": [
        {"key": "f", "label": "Frequency", "unit": "Hz", "type": "number", "default": 100e3},
        {"key": "mat", "label": "Material", "unit": "", "type": "select", "default": "copper",
         "options": [{"value": "copper", "label": "Copper (ρ=1.72e-8)"}, {"value": "aluminium", "label": "Aluminium (ρ=2.82e-8)"}]},
    ],
})
def solve_skin(p):
    f = _p(p, "f")
    mat = str(p.get("mat", "copper"))
    rho = 1.724e-8 if mat == "copper" else 2.82e-8
    mu0 = 4 * math.pi * 1e-7
    if f <= 0:
        raise HTTPException(status_code=400, detail="Frequency must be > 0")
    d = math.sqrt(rho / (math.pi * f * mu0))
    strand = 2 * d
    return {
        "outputs": [
            _out("Skin depth δ", _num(d * 1e3, 4), "mm"),
            _out("Litz strand Ø ≤", _num(strand * 1e3, 4), "mm", "≈ 2δ per strand"),
            _out("Ra/Rdc @ Ø=2δ conductor", "≈ 1.05", "—", "thin strands keep losses low"),
        ],
        "notes": ["Cu: 8.5 mm @ 60 Hz, 0.21 mm @ 1 MHz, 66 µm @ 10 MHz."],
    }


@calc({
    "id": "db-math", "name": "Decibel converter", "category": "Signals",
    "description": "Power or voltage/current ratios ↔ dB (and back).",
    "formula": "power: 10·log10(P2/P1); voltage: 20·log10(V2/V1)",
    "source": "ITU-T / standard acoustics & RF practice",
    "inputs": [
        {"key": "mode", "label": "Quantity", "unit": "", "type": "select", "default": "power",
         "options": [{"value": "power", "label": "Power ratio"}, {"value": "voltage", "label": "Voltage/current ratio"}]},
        {"key": "ratio", "label": "Ratio (or dB — see note)", "unit": "×", "type": "number", "default": 1000},
    ],
})
def solve_db(p):
    mode = str(p.get("mode", "power"))
    ratio = _p(p, "ratio")
    if ratio <= 0:
        raise HTTPException(status_code=400, detail="Ratio must be > 0")
    k = 10 if mode == "power" else 20
    db = k * math.log10(ratio)
    back = 10 ** (db / k)
    return {
        "outputs": [
            _out(f"{k}·log10(ratio)", _num(db, 3), "dB"),
            _out("Inverse of that dB", _num(back, 3), "×"),
            _out("dBm @ 1 mW ref", _num(db, 3), "dBm", "if ratio is power into 1 mW"),
        ],
        "notes": ["3 dB = ×2 power, 6 dB = ×2 voltage, 10 dB = ×10 power, 20 dB = ×10 voltage.",
                  "0 dBV = 1 V rms, 0 dBu = 0.775 V rms, 0 dBm = 1 mW."],
    }


@calc({
    "id": "delta-wye", "name": "Delta → wye conversion", "category": "Fundamentals",
    "description": "Convert a delta network (Rab, Rbc, Rca) to its wye equivalent.",
    "formula": "R1 = Rb·Rc/ΣR; cyclic",
    "source": "Standard network theory",
    "inputs": [
        {"key": "rab", "label": "R_ab", "unit": "Ω", "type": "number", "default": 100},
        {"key": "rbc", "label": "R_bc", "unit": "Ω", "type": "number", "default": 200},
        {"key": "rca", "label": "R_ca", "unit": "Ω", "type": "number", "default": 300},
    ],
})
def solve_delta_wye(p):
    rab, rbc, rca = _p(p, "rab"), _p(p, "rbc"), _p(p, "rca")
    s = rab + rbc + rca
    if s <= 0:
        raise HTTPException(status_code=400, detail="Resistances must be > 0")
    return {
        "outputs": [
            _out("R_a (at node a)", _num(rbc * rca / s, 3), "Ω"),
            _out("R_b (at node b)", _num(rab * rca / s, 3), "Ω"),
            _out("R_c (at node c)", _num(rab * rbc / s, 3), "Ω"),
            _out("Σ delta", _num(s, 2), "Ω"),
        ],
        "notes": ["Needed when a bridge can't be reduced by pure series/parallel rules."],
    }


@calc({
    "id": "opamp-gain", "name": "Op-amp gain + bandwidth", "category": "Signals",
    "description": "Inverting/non-inverting gain and closed-loop bandwidth from GBW.",
    "formula": "inv: −Rf/Rin; non-inv: 1+Rf/Rg; f_-3dB = GBW/|noise gain|",
    "source": "Op-amp datasheet theory (e.g. TL072, LM358, OPA134)",
    "inputs": [
        {"key": "topo", "label": "Topology", "unit": "", "type": "select", "default": "non-inverting",
         "options": [{"value": "inverting", "label": "Inverting"}, {"value": "non-inverting", "label": "Non-inverting"}]},
        {"key": "rf", "label": "Rf (feedback)", "unit": "Ω", "type": "number", "default": 100000},
        {"key": "rg", "label": "Rg / Rin", "unit": "Ω", "type": "number", "default": 10000},
        {"key": "gbw", "label": "Gain-bandwidth product", "unit": "Hz", "type": "number", "default": 1e6},
    ],
})
def solve_opamp(p):
    topo = str(p.get("topo", "non-inverting"))
    rf, rg, gbw = _p(p, "rf"), _p(p, "rg"), _p(p, "gbw")
    if rg <= 0:
        raise HTTPException(status_code=400, detail="Rg must be > 0")
    gain = (-rf / rg) if topo == "inverting" else (1 + rf / rg)
    ng = abs(gain) if topo == "inverting" else abs(gain)
    bw = gbw / ng if ng > 0 else gbw
    return {
        "outputs": [
            _out("Closed-loop gain", _num(gain, 3), "V/V"),
            _out("Gain (dB)", _num(20 * math.log10(abs(gain)), 2), "dB"),
            _out("Closed-loop BW", _num(bw, 1), "Hz", f"from GBW = {gbw:g} Hz"),
            _out("Input impedance", _num(rg if topo == "inverting" else 1e9, 1), "Ω",
                 "virtual ground" if topo == "inverting" else "very high"),
        ],
        "notes": ["Slew-rate limit: f_max = SR/(2π·Vpk) — check the datasheet at full amplitude."],
    }


@calc({
    "id": "shunt-resistor", "name": "Current-sense shunt", "category": "Power",
    "description": "Shunt resistor size for a full-scale sense voltage.",
    "formula": "R = Vfs/I; P = I²·R",
    "source": "Standard current sensing practice",
    "inputs": [
        {"key": "imax_a", "label": "Max current", "unit": "A", "type": "number", "default": 5},
        {"key": "vfs_mv", "label": "Full-scale sense V", "unit": "mV", "type": "number", "default": 100},
        {"key": "ppm", "label": "Tempco requirement", "unit": "ppm/K", "type": "select", "default": "50",
         "options": [{"value": "50", "label": "±50 ppm/K (thick film)"}, {"value": "15", "label": "±15 ppm/K (metal film)"},
                     {"value": "5", "label": "±5 ppm/K (metal foil/manganin)"}]},
    ],
})
def solve_shunt(p):
    imax, vfs = _p(p, "imax_a"), _p(p, "vfs_mv") * 1e-3
    if imax <= 0:
        raise HTTPException(status_code=400, detail="Current must be > 0")
    r = vfs / imax
    pw = imax * imax * r
    return {
        "outputs": [
            _out("Shunt R", _num(r * 1e3, 4), "mΩ"),
            _out("Dissipation @ Imax", _num(pw, 4), "W", "≥ 2× derate → hot layout"),
            _out("Amp gain for 1 V FS", _num(1.0 / vfs, 1), "×", "difference/inst amp (e.g. INA240)"),
            _out("Sense V @ 10% load", _num(vfs * 0.1 * 1e3, 2), "mV", "offset drift matters here"),
        ],
        "notes": ["4-wire (Kelvin) connections mandatory below ~10 mΩ.",
                  "Manganin/zero-ohm alloys beat thick film for tempco and thermal EMF."],
    }


# ---------------------------------------------------------------------------
# Registry endpoints
# ---------------------------------------------------------------------------

class SolveRequest(BaseModel):
    id: str = Field(..., min_length=1)
    params: Dict[str, Any] = Field(default_factory=dict)


@router.get("/api/electrical/calculators")
async def electrical_calculators():
    cats: Dict[str, List[Dict[str, Any]]] = {}
    for spec in CALCS.values():
        cats.setdefault(spec.meta["category"], []).append(
            {k: v for k, v in spec.meta.items() if k != "inputs"} | {"inputs": spec.meta.get("inputs", [])}
        )
    return {"count": len(CALCS), "categories": cats}


@router.post("/api/electrical/solve")
async def electrical_solve(req: SolveRequest):
    spec = CALCS.get(req.id)
    if spec is None:
        raise HTTPException(status_code=404, detail=f"Unknown calculator '{req.id}'")
    result = spec.run(req.params or {})
    return {
        "status": "success",
        "calculator": req.id,
        "name": spec.meta["name"],
        "inputs": req.params,
        "outputs": result.get("outputs", []),
        "notes": [n for n in result.get("notes", []) if n],
        "formula": spec.meta.get("formula", ""),
        "source": spec.meta.get("source", ""),
    }


# ---------------------------------------------------------------------------
# Circuit solver (lcapy MNA + symbolic transfer + Bode)
# ---------------------------------------------------------------------------

class CircuitRequest(BaseModel):
    netlist: str = Field(..., min_length=5, description="SPICE-style netlist")
    in_plus: str = "1"
    in_minus: str = "0"
    out_plus: str = ""
    out_minus: str = "0"
    f_start: float = 1.0
    f_stop: float = 1e6
    points: int = Field(121, ge=11, le=1001)


# ---- DC operating point: exact steady state (C open, L short) via numpy MNA --

_CC_SUFFIX = (("meg", 1e6), ("k", 1e3), ("m", 1e-3), ("u", 1e-6), ("µ", 1e-6),
              ("n", 1e-9), ("p", 1e-12), ("g", 1e9))


def _parse_value(tok: str) -> float:
    tok = tok.strip().lower()
    mult = 1.0
    for suf, m in _CC_SUFFIX:
        if tok.endswith(suf):
            mult, tok = m, tok[: -len(suf)]
            break
    return float(tok) * mult


def _parse_netlist(netlist: str) -> List[Dict[str, Any]]:
    """Parse SPICE-style netlist lines → element dicts (name, nodes, type, value)."""
    elements: List[Dict[str, Any]] = []
    for raw in netlist.splitlines():
        line = raw.split("*")[0].split(";")[0].strip()
        if not line:
            continue
        toks = line.replace("\t", " ").split()
        if len(toks) < 3:
            continue
        name = toks[0]
        n1, n2 = int(toks[1]), int(toks[2])
        etype = name[0].upper()
        if etype in ("H", "F", "E", "G"):
            raise HTTPException(
                status_code=422,
                detail=f"Controlled source '{name}' not supported by the DC MNA — "
                       "use linear R/L/C/V/I elements (transfer function still works).",
            )
        val = 0.0
        rest = toks[3:]
        i = 0
        while i < len(rest):
            t = rest[i].lower()
            if t in ("dc", "ac", "tran", "trans", "disto", "noise"):
                if i + 1 < len(rest):
                    if t == "dc":
                        val = _parse_value(rest[i + 1])
                    i += 2
                    continue
                i += 1
                continue
            try:
                val = _parse_value(rest[i])
            except ValueError:
                pass
            break
        elements.append({"name": name, "n1": n1, "n2": n2, "type": etype, "value": val})
    return elements


def _dc_operating_point(elements: List[Dict[str, Any]]) -> Dict[str, Any]:
    """MNA at DC steady state: capacitors open, inductors → 1 µΩ shorts.

    Unknowns: node voltages (ground excluded) + one current per voltage source.
    """
    import numpy as np

    nodes = sorted({e["n1"] for e in elements} | {e["n2"] for e in elements} | {0})
    if 0 not in nodes:
        raise HTTPException(status_code=422, detail="Netlist needs ground node 0")
    idx = {n: i for i, n in enumerate(sorted(x for x in nodes if x != 0))}
    nn = len(idx)
    vsrc = [e for e in elements if e["type"] == "V"]
    n = nn + len(vsrc)
    if n == 0:
        return {"node_voltages": {}, "currents": {}, "power_dissipation": {}}
    G = np.zeros((n, n))
    b = np.zeros(n)

    for e in elements:
        t, n1, n2, v = e["type"], e["n1"], e["n2"], e["value"]
        if t == "R":
            if v <= 0:
                raise HTTPException(status_code=422, detail=f"{e['name']}: R must be > 0")
            g = 1.0 / v
            if n1 != 0:
                G[idx[n1], idx[n1]] += g
            if n2 != 0:
                G[idx[n2], idx[n2]] += g
            if n1 != 0 and n2 != 0:
                G[idx[n1], idx[n2]] -= g
                G[idx[n2], idx[n1]] -= g
        elif t == "L":
            # DC steady state: short (regularised 1 µΩ to stay solvable)
            g = 1e6
            if n1 != 0:
                G[idx[n1], idx[n1]] += g
            if n2 != 0:
                G[idx[n2], idx[n2]] += g
            if n1 != 0 and n2 != 0:
                G[idx[n1], idx[n2]] -= g
                G[idx[n2], idx[n1]] -= g
        elif t == "C":
            continue  # open at DC
        elif t == "V":
            k = nn + vsrc.index(e)
            if n1 != 0:
                G[idx[n1], k] += 1.0
                G[k, idx[n1]] += 1.0
            if n2 != 0:
                G[idx[n2], k] -= 1.0
                G[k, idx[n2]] -= 1.0
            G[k, k] = 0.0
            b[k] = v  # v(n1) − v(n2) = V  (sign handled by zero-row stamp below)
        elif t == "I":
            # current flows from n1 to n2 through the source → injects +I at n2
            if n2 != 0:
                b[idx[n2]] += v
            if n1 != 0:
                b[idx[n1]] -= v

    # fix voltage-source rows: v(n1) − v(n2) = V (rebuild cleanly)
    for j, e in enumerate(vsrc):
        k = nn + j
        G[k, :] = 0.0
        if e["n1"] != 0:
            G[k, idx[e["n1"]]] += 1.0
        if e["n2"] != 0:
            G[k, idx[e["n2"]]] -= 1.0
        b[k] = e["value"]

    try:
        x = np.linalg.solve(G, b)
    except np.linalg.LinAlgError as exc:
        raise HTTPException(status_code=422, detail=f"singular MNA matrix: {exc}")

    vn = {str(node): float(x[i]) for node, i in idx.items()}
    vn["0"] = 0.0
    currents: Dict[str, float] = {}
    for e in elements:
        t, v1, v2 = e["type"], vn.get(str(e["n1"]), 0.0), vn.get(str(e["n2"]), 0.0)
        if t == "R":
            currents[e["name"]] = (v1 - v2) / e["value"]
        elif t == "L":
            currents[e["name"]] = (v1 - v2) * 1e6
        elif t == "C":
            currents[e["name"]] = 0.0
        elif t == "V":
            k = nn + vsrc.index(e)
            currents[e["name"]] = float(x[k])  # + = flowing n1→n2 through source
        elif t == "I":
            currents[e["name"]] = e["value"]
    # power delivered by each source (passive-sign convention → negative = delivering)
    power: Dict[str, float] = {}
    for j, e in enumerate(vsrc):
        v_across = vn.get(str(e["n1"]), 0.0) - vn.get(str(e["n2"]), 0.0)
        i_thru = currents[e["name"]]
        power[e["name"]] = -v_across * i_thru  # >0 → delivering
    for e in elements:
        if e["type"] == "I":
            v_across = vn.get(str(e["n1"]), 0.0) - vn.get(str(e["n2"]), 0.0)
            power[e["name"]] = -v_across * e["value"]
    return {"node_voltages": vn, "currents": currents, "power_dissipation": power}


@router.post("/api/electrical/circuit")
async def electrical_circuit(req: CircuitRequest):
    try:
        import lcapy  # noqa: F401  (heavy sympy import — keep lazy)
        from lcapy import Circuit
        import sympy
    except ImportError:
        raise HTTPException(status_code=503, detail="lcapy not installed")

    # --- DC operating point (our own MNA: C open, L short — exact steady state) ---
    elements = _parse_netlist(req.netlist)
    if not elements:
        raise HTTPException(status_code=422, detail="Netlist contains no elements")
    dc = _dc_operating_point(elements)
    node_voltages = {k: round(v, 8) for k, v in dc["node_voltages"].items()}
    branch_currents = {k: round(v, 8) for k, v in dc["currents"].items()}
    power = {k: round(v, 8) for k, v in dc["power_dissipation"].items()}

    # --- transfer function + Bode + poles via lcapy/sympy ---
    try:
        import warnings as _w
        with _w.catch_warnings():
            # lcapy warns when a voltage source sits across the transfer input nodes
            _w.simplefilter("ignore")
            cct = Circuit(req.netlist)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"netlist parse error: {exc}")

    # --- transfer function + Bode + poles ---
    transfer = None
    poles: List[Dict[str, Any]] = []
    bode = None
    out_plus = (req.out_plus or "").strip()
    if out_plus:
        try:
            import warnings as _w
            with _w.catch_warnings():
                _w.simplefilter("ignore")
                H = cct.transfer(int(req.in_plus), int(req.in_minus), int(out_plus), int(req.out_minus))
            transfer = str(H)
        except Exception as exc:
            logger.warning("transfer function failed: %s", exc)
            transfer = None
        if transfer:
            try:
                s = sympy.Symbol("s")
                He = sympy.parse_expr(transfer, local_dict={"s": s})
                if He.free_symbols - {s}:
                    raise ValueError(f"unexpected symbols: {He.free_symbols}")
                if s in He.free_symbols:
                    # poles from denominator
                    num, den = sympy.fraction(sympy.together(He))
                    poly = sympy.Poly(sympy.expand(den), s)
                    roots = poly.nroots(n=12) if poly.degree() > 0 else []
                    for r in roots:
                        r = complex(r)
                        mag = abs(r)
                        entry: Dict[str, Any] = {
                            "real": round(r.real, 6), "imag": round(abs(r.imag), 6),
                            "f_hz": round(mag / (2 * math.pi), 4),
                        }
                        if abs(r.imag) > 1e-12 and mag > 0:
                            zeta = -r.real / mag
                            entry["zeta"] = round(zeta, 5)
                            entry["q"] = round(1 / (2 * zeta), 3) if zeta > 1e-9 else None
                            entry["fn_hz"] = round(mag / (2 * math.pi), 4)
                        poles.append(entry)
                else:
                    # constant (frequency-independent) transfer
                    poles = [{"real": 0.0, "imag": 0.0, "f_hz": 0.0, "note": "flat — no reactive elements"}]
                # Bode sweep (works for constants too)
                import numpy as np
                f = np.logspace(math.log10(max(req.f_start, 1e-3)), math.log10(max(req.f_stop, req.f_start * 10)),
                                int(req.points))
                Hs = sympy.lambdify(s, He, "numpy")
                Hjw = np.asarray(Hs(1j * f * 2 * np.pi))
                bode = {
                    "f_hz": [round(float(x), 6) for x in f],
                    "mag_db": [round(float(20 * np.log10(abs(x) + 1e-300)), 4) for x in np.atleast_1d(Hjw)],
                    "phase_deg": [round(float(np.degrees(np.angle(x))), 3) for x in np.atleast_1d(Hjw)],
                }
                # DC gain
                try:
                    dc_gain = float(sympy.N(He.subs(s, 0)))
                    if math.isfinite(dc_gain):
                        bode["dc_gain"] = round(dc_gain, 6)
                except Exception:
                    pass
            except Exception as exc:
                logger.warning("poles/Bode evaluation failed: %s", exc)

    return {
        "status": "success",
        "engine_used": "numpy MNA DC operating point + lcapy/sympy transfer & Bode",
        "circuit_type": "dc+ac",
        "node_voltages": node_voltages,
        "currents": branch_currents,
        "power_dissipation": {k: round(v, 6) for k, v in power.items()},
        "transfer_function": transfer,
        "poles": poles,
        "bode": bode,
    }


# ---------------------------------------------------------------------------
# RF lab (scikit-rf ABCD→S for lumped two-ports)
# ---------------------------------------------------------------------------

RF_TOPOLOGIES = {
    "lp_T": {"label": "Low-pass T (L-C-L)", "kind": "filter",
             "desc": "Series L/2 – shunt C – series L/2. Third-order LC low-pass."},
    "lp_pi": {"label": "Low-pass π (C-L-C)", "kind": "filter",
              "desc": "Shunt C – series L – shunt C. Third-order LC low-pass."},
    "hp_T": {"label": "High-pass T (C-L-C)", "kind": "filter",
             "desc": "Series C/2 – shunt L – series C/2."},
    "hp_pi": {"label": "High-pass π (L-C-L)", "kind": "filter",
              "desc": "Shunt L – series C – shunt L."},
    "bp_series": {"label": "Band-pass (series LC)", "kind": "filter",
                  "desc": "Series resonant LC branch between the ports."},
    "att_T": {"label": "T attenuator pad", "kind": "pad",
              "desc": "Resistive T-pad: series R1=R3, shunt R2. Wideband, purely resistive."},
    "att_pi": {"label": "π attenuator pad", "kind": "pad",
               "desc": "Resistive π-pad: shunt arms + series arm. Matched at both ports."},
    "thru": {"label": "Through (reference)", "kind": "reference",
             "desc": "Ideal through connection — S21 = 0 dB baseline."},
}


class RFRequest(BaseModel):
    topology: str = "lp_T"
    z0: float = Field(50.0, gt=1)
    L_nH: float = Field(10.0, gt=0, description="inductance in nH")
    C_pF: float = Field(100.0, gt=0, description="capacitance in pF")
    R_ohm: float = Field(50.0, ge=0, description="pad resistance (attenuators)")
    att_db: float = Field(20.0, gt=0, description="target pad attenuation")
    f_start_hz: float = 1e6
    f_stop_hz: float = 1e9
    points: int = Field(161, ge=21, le=2001)


def _abcd(lumped: List[Dict[str, Any]], freqs) -> Any:
    """Cascade 2×2 ABCD matrices for a list of {'series': Z} / {'shunt': Y}.

    Z/Y callables receive the whole frequency array → (N, 2, 2) complex stack.
    """
    import numpy as np
    N = len(freqs)
    M = np.zeros((N, 2, 2), dtype=complex)
    M[:, 0, 0] = 1.0
    M[:, 1, 1] = 1.0
    for el in lumped:
        m = np.zeros((N, 2, 2), dtype=complex)
        m[:, 0, 0] = 1.0
        m[:, 1, 1] = 1.0
        if "series" in el:
            m[:, 0, 1] = np.asarray(el["series"](freqs), dtype=complex)
        else:
            m[:, 1, 0] = np.asarray(el["shunt"](freqs), dtype=complex)
        M = M @ m
    return M


def _abcd_to_s(M, z0: float):
    import numpy as np
    A, B, C, D = M[:, 0, 0], M[:, 0, 1], M[:, 1, 0], M[:, 1, 1]
    # symmetric reciprocal topologies → S11 = S22, S21 = S12
    delta = A + B / z0 + C * z0 + D
    s11 = (A + B / z0 - C * z0 - D) / delta
    s21 = 2.0 / delta
    return s11, s21


@router.post("/api/electrical/rf")
async def electrical_rf(req: RFRequest):
    try:
        import numpy as np
        import skrf as rf
    except ImportError:
        raise HTTPException(status_code=503, detail="scikit-rf not installed")
    topo = req.topology
    if topo not in RF_TOPOLOGIES:
        raise HTTPException(status_code=404, detail=f"Unknown topology '{topo}'")

    w = lambda f: 2j * np.pi * f  # noqa: E731
    L = req.L_nH * 1e-9
    C = req.C_pF * 1e-12
    if topo == "lp_T":
        lumped = [{"series": lambda f: w(f) * L / 2}, {"shunt": lambda f: w(f) * C},
                  {"series": lambda f: w(f) * L / 2}]
    elif topo == "lp_pi":
        lumped = [{"shunt": lambda f: w(f) * C}, {"series": lambda f: w(f) * L},
                  {"shunt": lambda f: w(f) * C}]
    elif topo == "hp_T":
        lumped = [{"series": lambda f: 1 / (w(f) * C / 2)}, {"shunt": lambda f: 1 / (w(f) * L)},
                  {"series": lambda f: 1 / (w(f) * C / 2)}]
    elif topo == "hp_pi":
        lumped = [{"shunt": lambda f: 1 / (w(f) * L)}, {"series": lambda f: 1 / (w(f) * C)},
                  {"shunt": lambda f: 1 / (w(f) * L)}]
    elif topo == "bp_series":
        lumped = [{"series": lambda f: w(f) * L + 1 / (w(f) * C)}]
    elif topo == "att_T":
        k = 10 ** (req.att_db / 20)  # voltage ratio
        r1 = req.z0 * (k - 1) / (k + 1)
        r2 = req.z0 * 2 * k / (k * k - 1)
        lumped = [{"series": lambda f, r1=r1: r1}, {"shunt": lambda f, r2=r2: 1 / r2},
                  {"series": lambda f, r1=r1: r1}]
    elif topo == "att_pi":
        k = 10 ** (req.att_db / 20)
        rp = req.z0 * (k + 1) / (k - 1)
        rs = req.z0 * (k * k - 1) / (2 * k)
        lumped = [{"shunt": lambda f, rp=rp: 1 / rp}, {"series": lambda f, rs=rs: rs},
                  {"shunt": lambda f, rp=rp: 1 / rp}]
    else:  # thru
        lumped = []

    f = np.logspace(math.log10(max(req.f_start_hz, 1e3)), math.log10(max(req.f_stop_hz, req.f_start_hz * 10)),
                    int(req.points))
    M = _abcd(lumped, f)
    s11, s21 = _abcd_to_s(M, req.z0)
    S = np.zeros((len(f), 2, 2), dtype=complex)
    S[:, 0, 0] = s11
    S[:, 0, 1] = s21
    S[:, 1, 0] = s21
    S[:, 1, 1] = s11

    import warnings
    with warnings.catch_warnings():
        # thru/ideal cases produce -inf dB and 1/0 VSWR warnings — expected
        warnings.simplefilter("ignore")
        net = rf.Network(frequency=rf.Frequency(f, npoints=len(f)), s=S, z0=req.z0)
        s21_db = np.asarray(net.s_db[:, 0, 1])
        s11_db = np.asarray(net.s_db[:, 0, 0])
        vswr = np.asarray(net.s_vswr[:, 0, 0])
        rl = np.abs(np.asarray(net.s_db[:, 0, 0]))

    # feature extraction
    info: Dict[str, Any] = {}
    kind = RF_TOPOLOGIES[topo]["kind"]
    try:
        if kind == "filter" and topo in ("lp_T", "lp_pi"):
            idx = np.where(s21_db > -3.0)[0]
            if len(idx):
                i = idx[-1]
                info["cutoff_hz"] = float(f[i])
                info["passband_insertion_loss_db"] = float(s21_db[0])
                info["stopband_atten_db"] = float(s21_db[-1])
        elif kind == "filter" and topo in ("hp_T", "hp_pi"):
            idx = np.where(s21_db > -3.0)[0]
            if len(idx):
                info["cutoff_hz"] = float(f[idx[0]])
                info["stopband_atten_db"] = float(s21_db[0])
        elif topo == "bp_series":
            i = int(np.argmax(s21_db))
            info["center_hz"] = float(f[i])
            info["center_insertion_loss_db"] = float(s21_db[i])
            above = np.where(s21_db > s21_db[i] - 3.0)[0]
            if len(above):
                info["bandwidth_hz"] = float(f[above[-1]] - f[above[0]])
                info["q"] = float(f[i] / max(f[above[-1]] - f[above[0]], 1e-9))
        elif kind == "pad":
            info["designed_atten_db"] = req.att_db
            info["actual_atten_db"] = float(-s21_db[len(f) // 2])
            info["return_loss_db"] = float(rl[len(f) // 2])
            info["flatness_db"] = float(np.max(s21_db) - np.min(s21_db))
    except Exception:
        pass

    def _clean_db(x: Any) -> Optional[float]:
        x = float(x)
        if math.isnan(x) or math.isinf(x):
            return None  # -inf dB (ideal thru stopband) → JSON null
        return round(x, 4)

    def _clean_vswr(x: Any) -> Optional[float]:
        x = float(x)
        if math.isnan(x) or math.isinf(x) or x < 1.0:
            # |Γ| ≥ 1 numerically → VSWR blows up or flips sign; passive bound is 1
            return 1.0 if not (math.isnan(x) or math.isinf(x)) else None
        return round(min(x, 9999.0), 4)

    return {
        "status": "success",
        "engine_used": "scikit-rf (BSD-3) ABCD→S, lumped elements",
        "topology": topo,
        "topology_label": RF_TOPOLOGIES[topo]["label"],
        "z0_ohm": req.z0,
        "summary": {k: _num(v, 5) for k, v in info.items()},
        "frequency_hz": [float(f"{x:.6g}") for x in f],
        "s21_db": [_clean_db(x) for x in s21_db],
        "s11_db": [_clean_db(x) for x in s11_db],
        "vswr": [_clean_vswr(x) for x in vswr],
        # complex reflection coefficient for the Smith chart
        "s11_complex": [[round(float(x.real), 6), round(float(x.imag), 6)] for x in s11],
    }


# ---------------------------------------------------------------------------
# Presets + status
# ---------------------------------------------------------------------------

CIRCUIT_PRESETS = {
    "voltage-divider": {
        "label": "Voltage divider 12 V → 8 V",
        "netlist": "V1 1 0 dc 10\nR1 1 2 100\nR2 2 0 400",
        "in_plus": "1", "in_minus": "0", "out_plus": "2", "out_minus": "0",
        "note": "MNA gives V(2) = 8 V; transfer(1,0,2,0) = 0.8.",
    },
    "rc-lowpass": {
        "label": "RC low-pass 1 kHz",
        "netlist": "V1 1 0 dc 0\nR1 1 2 1k\nC1 2 0 1u",
        "in_plus": "1", "in_minus": "0", "out_plus": "2", "out_minus": "0",
        "f_start": 10, "f_stop": 1e6,
        "note": "H(s) = 1000/(s+1000) → fc = 159 Hz, −20 dB/dec.",
    },
    "rlc-bandpass": {
        "label": "Series RLC band-pass (V across R)",
        "netlist": "V1 1 0 dc 0\nR1 1 2 100\nL1 2 3 1m\nC1 3 0 100n",
        "in_plus": "1", "in_minus": "0", "out_plus": "1", "out_minus": "2",
        "f_start": 1e3, "f_stop": 1e6,
        "note": "f0 = 15.9 kHz; series-resonator Q = ω0L/R = 10, but the V(R)/Vs band-pass transfer has Q = 1 (ζ = 0.5).",
    },
    "rc-highpass": {
        "label": "RC high-pass 1 kHz",
        "netlist": "V1 1 0 dc 0\nC1 1 2 1u\nR1 2 0 1k",
        "in_plus": "1", "in_minus": "0", "out_plus": "2", "out_minus": "0",
        "f_start": 10, "f_stop": 1e6,
        "note": "H(s) = s/(s+1000) — zero at DC, pole at 159 Hz.",
    },
    "wheatstone-bridge": {
        "label": "Unbalanced Wheatstone bridge",
        "netlist": "V1 1 0 dc 5\nR1 1 2 100\nR2 2 0 100\nR3 1 3 100\nR4 3 0 110",
        "in_plus": "1", "in_minus": "0", "out_plus": "2", "out_minus": "3",
        "note": "Detector voltage V(2)−V(3): R4 = 110 Ω vs 100 Ω balance → small offset.",
    },
    "loaded-divider": {
        "label": "Divider sagging under 1 kΩ load",
        "netlist": "V1 1 0 dc 12\nR1 1 2 10k\nR2 2 0 10k\nRL 2 0 1k",
        "in_plus": "1", "in_minus": "0", "out_plus": "2", "out_minus": "0",
        "note": "Unloaded 6 V → loaded 1.09 V. Stiff dividers need Idiv ≥ 10× Iload.",
    },
    "current-source-parallel": {
        "label": "Current source into parallel R's",
        "netlist": "I1 0 1 dc 0.01\nR1 1 0 470\nR2 1 0 1k",
        "in_plus": "1", "in_minus": "0", "out_plus": "", "out_minus": "0",
        "note": "10 mA splits 6.8/3.2 mA — compare with the current-divider calculator.",
    },
}


@router.get("/api/electrical/presets")
async def electrical_presets():
    return {
        "circuits": CIRCUIT_PRESETS,
        "rf_topologies": RF_TOPOLOGIES,
        "rf_defaults": {
            "lp_T": {"L_nH": 47.0, "C_pF": 220.0},
            "lp_pi": {"L_nH": 47.0, "C_pF": 220.0},
            "hp_T": {"L_nH": 100.0, "C_pF": 100.0},
            "hp_pi": {"L_nH": 100.0, "C_pF": 100.0},
            "bp_series": {"L_nH": 100.0, "C_pF": 100.0, "f_start_hz": 1e6, "f_stop_hz": 1e8},
            "att_T": {"att_db": 20.0},
            "att_pi": {"att_db": 10.0},
        },
    }


@router.get("/api/electrical/status")
async def electrical_status():
    status: Dict[str, Any] = {}
    try:
        import lcapy
        status["lcapy"] = True
    except ImportError:
        status["lcapy"] = None
    try:
        import skrf
        status["scikit_rf"] = skrf.__version__
    except ImportError:
        status["scikit_rf"] = None
    try:
        import sympy
        status["sympy"] = sympy.__version__
    except ImportError:
        status["sympy"] = None
    status["calculators"] = len(CALCS)
    status["ngspice"] = None  # PySpice needs the ngspice binary — lcapy covers linear circuits
    return status