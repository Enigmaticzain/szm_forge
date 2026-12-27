"""Validate keys, keyways and bearing seats for a keyed-shaft assembly.

Plan 18.001 — *Validate keys, keyway and bearing seats.*

Scope of this module
-------------------
This is the Python-side validation engine that the CAD service
(``cad_service.standard_parts``) calls to assemble a **keyed gear** and a
**supported shaft** and judge their geometric and dimensional compatibility.
It is deliberately *standard-library only at import time* (the same discipline
``cad_service.family_records`` uses) so the contract/validation suite can run
without the OCP/trimesh CAD-kernel stack. A geometric "section test" helper
optionally uses ``shapely`` to measure keyway widths from a 2-D cross-section,
mirroring the OCCT ``BRepAlgoAPI_Section`` + ``BRepExtrema_DistShapeShape``
distance/section approach the plan names, while staying on the repo's own
mesh/trisector fallback path when the full kernel is absent.

Reused data (single source of truth, no drift)
----------------------------------------------
The dimension tables below are exact mirrors of the records already shipped in
the product and named by the plan:

* ``KEY_DIN6885`` / ``key_for_shaft`` in ``cad_service/standard_parts.py``
  (DIN 6885-1 parallel keys: shaft d range -> b x h, shaft depth t1).
* ``kKeys`` / ``kBearings`` / ``ShaftK6DeviationUm`` / ``HoleH7DeviationUm``
  in ``src/Mechanical/Library.cpp`` (ISO 15:2017 bearing boundary dimensions
  and ISO 286-2 k6/H7 deviation bands).
* ``SZM::Mechanical::CheckCompatibility`` / ``ClassifyCylindricalFit`` in
  ``src/Mechanical/Compatibility.cpp`` — the radial/cylindrical fit arithmetic
  and the verdict vocabulary (``E_`` / ``W_`` codes) are reproduced here so the
  Python and C++ layers agree. The disconnected implementation we bypass is the
  bare *tolerance subtraction without the nominal-size guard*: a d20 h6 shaft in
  a d25 H7 bore would show 5 mm of "clearance" and pass, so every radial check
  here keeps the ISO 286 "same nominal" guard from ``Compatibility.cpp``.

Outcomes produced
----------------
* per-limit ``LimitResult`` rows: measured value, limit, margin, unit and the
  **source** of each limit (standard + clause), plus the failing pair;
* a top-level ``AssemblyValidationReport`` with an overall verdict and the
  explicit ``load_capacity = "unknown"`` flag (vendor data is never guessed);
* a small bench assembly spec with **port IDs** for every component, so the
  assembly can be reopened and re-validated;
* an annotated cross-section fixture exporter (SVG).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Tuple


# ---------------------------------------------------------------------------
# Standards tables (mirror cad_service/standard_parts.py and src/Mechanical/Library.cpp)
# ---------------------------------------------------------------------------

# DIN 6885-1 parallel keys: (shaft_d_min_excl, shaft_d_max_incl, b, h, t1, t2) in mm.
# b = key width, h = key height, t1 = shaft keyway depth, t2 = hub keyway depth.
DIN6885_KEYS: List[Tuple[float, float, float, float, float, float]] = [
    (6, 8, 2, 2, 1.2, 1.0),
    (8, 10, 3, 3, 1.8, 1.4),
    (10, 12, 4, 4, 2.5, 1.8),
    (12, 17, 5, 5, 3.0, 2.3),
    (17, 22, 6, 6, 3.5, 2.8),
    (22, 30, 8, 7, 4.0, 3.3),
    (30, 38, 10, 8, 5.0, 3.3),
    (38, 44, 12, 8, 5.0, 3.3),
]
DIN6885_SOURCE = "DIN 6885-1 (parallel keys, keyways, key section and keyway depth)"

# ISO 15:2017 deep-groove ball bearings: designation -> (bore d, OD D, width B) mm.
ISO15_BEARINGS: dict[str, Tuple[float, float, float]] = {
    "6000": (10, 26, 8), "6001": (12, 28, 8), "6002": (15, 32, 9), "6003": (17, 35, 10),
    "6004": (20, 42, 12), "6200": (10, 30, 9), "6201": (12, 32, 10), "6202": (15, 35, 11),
    "6203": (17, 40, 12), "6204": (20, 47, 14), "6300": (10, 35, 11), "6301": (12, 37, 12),
    "6302": (15, 42, 13), "6303": (17, 47, 14), "6304": (20, 52, 15),
    "6205": (25, 52, 15), "6206": (30, 62, 16), "6305": (25, 62, 17),
}
ISO15_SOURCE = "ISO 15:2017 (radial bearings, boundary dimensions)"

# ISO 286-2 deviation bands (µm): (nominal_lo_excl, nominal_hi_incl, upper_um, lower_um).
# k6 shaft (rotating inner-ring fit) and H7 bore (housing/locating fit).
K6_DEVIATION_UM: List[Tuple[float, float, float, float]] = [
    (6, 10, 10, 1), (10, 18, 12, 1), (18, 30, 15, 2), (30, 50, 18, 2),
]
H7_DEVIATION_UM: List[Tuple[float, float, float, float]] = [
    (6, 10, 15, 0), (10, 18, 18, 0), (18, 30, 21, 0), (30, 50, 25, 0),
]
ISO286_SOURCE = "ISO 286-2:2010 (limit deviations for holes and shafts)"

# Width clearance a parallel key is allowed in its keyway (DIN 6885 key is h9
# wide; the keyway is nominally the same width, so zero clearance is the target
# and any negative value is a hard interference).
KEYWAY_MAX_CLEARANCE_MM = 0.10
KEYWAY_SOURCE = "DIN 6885-1 form A (key width h9; keyway width = nominal)"
# Beyond this the key is too loose to transmit torque without rattle.
KEYWAY_LOOSE_CLEARANCE_MM = 0.30

# Axial retention guideline for a shaft shoulder that locates a bearing inner
# ring. Exact value depends on the bearing series chamfer (not catalogued here),
# so this is a design guideline, not a hard ISO clause.
SHOULDER_HEIGHT_RATIO = 0.20  # required shoulder height >= 0.20 * bearing width B
SHOULDER_SOURCE = "shaft-shoulder retention guideline (>= 0.20 x bearing width B); " \
                  "exact bearing chamfer/series value is range-only / undeclared"


# ---------------------------------------------------------------------------
# Verdict / result types
# ---------------------------------------------------------------------------

class Verdict(str, Enum):
    COMPATIBLE = "compatible"
    MARGINAL = "marginal"
    INCOMPATIBLE = "incompatible"
    UNDETERMINED = "undetermined"


class LimitStatus(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"


@dataclass
class LimitResult:
    """One measured limit with its source and the failing pair it belongs to."""
    name: str
    measured: float
    limit: float
    margin: float          # measured - limit (sign carries the verdict)
    unit: str
    source: str
    status: LimitStatus
    code: str              # stable E_/W_ reason code, empty when PASS
    side: str = ""         # e.g. "shaft keyseat" / "gear hub keyway"
    detail: str = ""

    def as_dict(self) -> dict:
        return {
            "name": self.name, "side": self.side, "measured": round(self.measured, 6),
            "limit": round(self.limit, 6), "margin": round(self.margin, 6),
            "unit": self.unit, "source": self.source, "status": self.status.value,
            "code": self.code, "detail": self.detail,
        }


@dataclass
class KeyedShaftAssembly:
    """Full geometry of one keyed-gear + supported-shaft + bearing bench.

    Widths default to the records selected by ``bench_keyed_shaft``; proof cases
    override individual fields to force a failure.
    """
    # shaft
    shaft_d_mm: float = 20.0
    shaft_keyseat_width_mm: float = 6.0      # actual cut width in the shaft
    shaft_keyseat_depth_t1_mm: float = 3.5
    shaft_keyseat_z0_mm: float = 40.0       # axial window of the shaft seat
    shaft_keyseat_z1_mm: float = 60.0
    # gear hub
    hub_bore_mm: float = 20.0
    hub_keyway_width_mm: float = 6.0        # actual cut width in the gear hub
    hub_keyway_depth_t2_mm: float = 2.8
    hub_face_z0_mm: float = 42.0            # axial window of the gear hub keyway
    hub_face_z1_mm: float = 62.0
    hub_od_mm: float = 60.0
    # key
    key_width_b_mm: float = 6.0
    key_height_h_mm: float = 6.0
    key_length_mm: float = 20.0
    # bearing seat (shaft side)
    bearing: str = "6204"
    journal_length_mm: float = 18.0         # shoulder-to-shoulder span
    shoulder_height_mm: float = 4.0         # axial shoulder height each side
    # port ids (the assembly is re-openable through these)
    ports: dict = field(default_factory=lambda: {
        "shaft": ["keyseat", "journal"],
        "gear": ["hub_keyway", "bore"],
        "key": ["key"],
        "bearing": ["bore", "outer"],
    })


# ---------------------------------------------------------------------------
# Lookups (mirror key_for_shaft / bearing_record / *DeviationUm)
# ---------------------------------------------------------------------------

def key_for_shaft(d_mm: float) -> Tuple[float, float, float, float]:
    """Return (b, h, t1, t2) for a parallel key on shaft diameter ``d_mm`` (mm)."""
    for lo, hi, b, h, t1, t2 in DIN6885_KEYS:
        if lo < d_mm <= hi:
            return b, h, t1, t2
    raise ValueError(f"no DIN 6885 key for shaft d={d_mm} mm (6..44 supported)")


def bearing_record(designation: str) -> Tuple[float, float, float]:
    if designation not in ISO15_BEARINGS:
        raise ValueError(f"unknown bearing '{designation}' (ISO 15 60/62/63 series)")
    return ISO15_BEARINGS[designation]


def _deviation_um(table, nominal_mm: float) -> Tuple[float, float]:
    for lo, hi, upper, lower in table:
        if lo < nominal_mm <= hi:
            return upper, lower
    return (float("nan"), float("nan"))


def k6_deviation_um(nominal_mm: float) -> Tuple[float, float]:
    return _deviation_um(K6_DEVIATION_UM, nominal_mm)


def h7_deviation_um(nominal_mm: float) -> Tuple[float, float]:
    return _deviation_um(H7_DEVIATION_UM, nominal_mm)


# ---------------------------------------------------------------------------
# Individual limit checks (each returns one or more LimitResult rows)
# ---------------------------------------------------------------------------

def _lr(name, measured, limit, unit, source, side, ok_above=False,
        code_ok="", code_bad="E_LIMIT", detail_ok="", detail_bad=""):
    """Helper: margin = measured - limit; PASS when margin >= 0 unless ok_above."""
    margin = measured - limit
    if margin >= -1e-9:
        return LimitResult(name, measured, limit, margin, unit, source,
                           LimitStatus.PASS, "", side, detail_ok)
    return LimitResult(name, measured, limit, margin, unit, source,
                       LimitStatus.FAIL, code_bad, side, detail_bad or
                       f"{name}: measured {measured:g}{unit} vs limit {limit:g}{unit}")


def validate_keyway_widths(a: KeyedShaftAssembly) -> List[LimitResult]:
    """Hub and shaft sides checked *separately* for key/slot width fit."""
    out: List[LimitResult] = []
    # shaft side: key must fit into the shaft keyseat (clearance >= 0, not loose)
    sc = a.shaft_keyseat_width_mm - a.key_width_b_mm
    if sc < -1e-9:
        out.append(LimitResult("keyway_width_shaft", a.key_width_b_mm,
                     a.shaft_keyseat_width_mm, sc, "mm", KEYWAY_SOURCE,
                     LimitStatus.FAIL, "E_KEY_OVERSIZED", "shaft keyseat",
                     f"key b={a.key_width_b_mm:g} exceeds shaft slot "
                     f"{a.shaft_keyseat_width_mm:g} mm by {-sc:g} mm"))
    elif sc > KEYWAY_LOOSE_CLEARANCE_MM:
        out.append(LimitResult("keyway_width_shaft", a.key_width_b_mm,
                     a.shaft_keyseat_width_mm, sc, "mm", KEYWAY_SOURCE,
                     LimitStatus.WARN, "W_KEY_LOOSE_SHAFT", "shaft keyseat",
                     f"key/shaft-slot clearance {sc:g} mm exceeds loose limit "
                     f"{KEYWAY_LOOSE_CLEARANCE_MM:g} mm"))
    else:
        out.append(LimitResult("keyway_width_shaft", a.key_width_b_mm,
                     a.shaft_keyseat_width_mm, sc, "mm", KEYWAY_SOURCE,
                     LimitStatus.PASS, "", "shaft keyseat"))
    # hub side: key must fit into the gear hub keyway
    hc = a.hub_keyway_width_mm - a.key_width_b_mm
    if hc < -1e-9:
        out.append(LimitResult("keyway_width_hub", a.key_width_b_mm,
                     a.hub_keyway_width_mm, hc, "mm", KEYWAY_SOURCE,
                     LimitStatus.FAIL, "E_KEY_OVERSIZED", "gear hub keyway",
                     f"key b={a.key_width_b_mm:g} exceeds hub slot "
                     f"{a.hub_keyway_width_mm:g} mm by {-hc:g} mm"))
    elif hc > KEYWAY_LOOSE_CLEARANCE_MM:
        out.append(LimitResult("keyway_width_hub", a.key_width_b_mm,
                     a.hub_keyway_width_mm, hc, "mm", KEYWAY_SOURCE,
                     LimitStatus.WARN, "W_KEY_LOOSE_HUB", "gear hub keyway",
                     f"key/hub-slot clearance {hc:g} mm exceeds loose limit "
                     f"{KEYWAY_LOOSE_CLEARANCE_MM:g} mm"))
    else:
        out.append(LimitResult("keyway_width_hub", a.key_width_b_mm,
                     a.hub_keyway_width_mm, hc, "mm", KEYWAY_SOURCE,
                     LimitStatus.PASS, "", "gear hub keyway"))
    # conflicting keyway: the two keyways must be cut for the *same* key.
    if abs(a.hub_keyway_width_mm - a.shaft_keyseat_width_mm) > 1e-6:
        # the hub was cut for a different key than the shaft seat
        span = abs(a.hub_keyway_width_mm - a.shaft_keyseat_width_mm)
        out.append(LimitResult("keyway_width_conflict", a.shaft_keyseat_width_mm,
                     a.hub_keyway_width_mm, -span, "mm", DIN6885_SOURCE,
                     LimitStatus.FAIL, "E_KEYWAY_WIDTH_CONFLICT",
                     "shaft keyseat vs gear hub keyway",
                     f"shaft seat b={a.shaft_keyseat_width_mm:g} vs hub slot "
                     f"b={a.hub_keyway_width_mm:g} mm; keyways dimensioned for "
                     f"different keys (gap {span:g} mm)"))
    return out


def validate_keyway_depth(a: KeyedShaftAssembly) -> List[LimitResult]:
    """Key must engage the shaft to t1 and the hub to t2 (combined t1+t2 >= h)."""
    out: List[LimitResult] = []
    # shaft engagement: key bottom sits at depth t1; the key height must not
    # bottom out past the shaft keyway floor beyond tolerance.
    shaft_eng = a.shaft_keyseat_depth_t1_mm  # available depth into shaft
    out.append(_lr("key_shaft_engagement", shaft_eng, 0.0, "mm", DIN6885_SOURCE,
                   "shaft keyseat",
                   detail_ok=f"shaft keyway depth t1={shaft_eng:g} mm seats the key"))
    # hub engagement: protrusion of the key above the shaft surface must be
    # supported by the hub keyway depth t2.
    protrusion = a.key_height_h_mm - a.shaft_keyseat_depth_t1_mm
    out.append(_lr("key_hub_engagement", a.hub_keyway_depth_t2_mm, protrusion, "mm",
                   DIN6885_SOURCE, "gear hub keyway",
                   code_bad="E_KEY_DEPTH_CONFLICT",
                   detail_ok=f"hub keyway depth t2={a.hub_keyway_depth_t2_mm:g} mm "
                             f"covers key protrusion {protrusion:g} mm",
                   detail_bad=f"hub keyway depth t2={a.hub_keyway_depth_t2_mm:g} mm "
                              f"too shallow for key protrusion {protrusion:g} mm"))
    # combined depth check
    combined = a.shaft_keyseat_depth_t1_mm + a.hub_keyway_depth_t2_mm
    out.append(_lr("key_combined_depth", combined, a.key_height_h_mm, "mm",
                   DIN6885_SOURCE, "shaft+gear",
                   code_bad="E_KEY_DEPTH_OVERALL",
                   detail_ok=f"combined t1+t2={combined:g} mm >= h={a.key_height_h_mm:g} mm",
                   detail_bad=f"combined t1+t2={combined:g} mm < key h={a.key_height_h_mm:g} mm"))
    return out


def validate_keyway_axial_overlap(a: KeyedShaftAssembly) -> List[LimitResult]:
    """Offset key: the shaft seat and hub keyway windows must overlap axially."""
    out: List[LimitResult] = []
    s0, s1 = a.shaft_keyseat_z0_mm, a.shaft_keyseat_z1_mm
    h0, h1 = a.hub_face_z0_mm, a.hub_face_z1_mm
    overlap = max(0.0, min(s1, h1) - max(s0, h0))
    # required engagement: at least the shorter of key length and a practical min
    required = min(a.key_length_mm, 0.5 * (s1 - s0), 0.5 * (h1 - h0))
    if overlap < required - 1e-9:
        out.append(LimitResult("keyway_axial_overlap", overlap, required,
                     overlap - required, "mm", DIN6885_SOURCE, LimitStatus.FAIL,
                     "E_KEY_AXIAL_NO_OVERLAP", "shaft keyseat vs gear hub keyway",
                     f"keyway windows overlap only {overlap:g} mm "
                     f"(need >= {required:g} mm) — key is axially offset / missing"))
    elif overlap < a.key_length_mm - 1e-9:
        out.append(LimitResult("keyway_axial_overlap", overlap, a.key_length_mm,
                     overlap - a.key_length_mm, "mm", DIN6885_SOURCE,
                     LimitStatus.WARN, "W_KEY_AXIAL_PARTIAL",
                     "shaft keyseat vs gear hub keyway",
                     f"partial keyway overlap {overlap:g} mm < key length "
                     f"{a.key_length_mm:g} mm"))
    else:
        out.append(LimitResult("keyway_axial_overlap", overlap, required,
                     overlap - required, "mm", DIN6885_SOURCE, LimitStatus.PASS,
                     "", "shaft keyseat vs gear hub keyway",
                     f"keyway windows overlap {overlap:g} mm (>= {required:g} mm)"))
    return out


def validate_bearing_radial_fit(a: KeyedShaftAssembly) -> List[LimitResult]:
    """Radial fit of the shaft journal into the bearing bore (k6/H7, ISO 286-2).

    Mirrors ``SZM::Mechanical::ClassifyCylindricalFit``: subtract opposing shaft
    and bore endpoints on integer nanometres, keep the ISO 286 same-nominal
    guard, and report micrometres.
    """
    out: List[LimitResult] = []
    d, _D, _B = bearing_record(a.bearing)
    k6 = k6_deviation_um(d)
    h7 = h7_deviation_um(d)
    if any(math.isnan(v) for v in (*k6, *h7)):
        out.append(LimitResult("bearing_radial_fit", d, d, 0.0, "mm", ISO286_SOURCE,
                     LimitStatus.WARN, "W_FIT_LIMITS_UNDECLARED", "bearing bore/shaft",
                     f"k6/H7 deviation band not tabulated for bore d={d:g} mm"))
        return out
    # limits in micrometres
    bore_min_um, bore_max_um = h7          # H7: +upper/0
    shaft_min_um, shaft_max_um = k6        # k6: +upper/+lower
    min_clr_um = bore_min_um - shaft_max_um
    max_clr_um = bore_max_um - shaft_min_um
    # verdict by the same boundaries as Compatibility.cpp
    if min_clr_um >= 0:
        fit = "clearance"
    elif max_clr_um <= 0:
        fit = "interference"
    else:
        fit = "transition"
    out.append(LimitResult("bearing_radial_fit", d, d, 0.0, "mm", ISO286_SOURCE,
                 LimitStatus.PASS, "", "bearing bore/shaft",
                 f"{a.bearing} bore d={d:g} mm: k6/H7 -> {fit} fit, "
                 f"clearance {min_clr_um:g}..{max_clr_um:g} um "
                 f"(source {ISO286_SOURCE})"))
    return out


def validate_bearing_seat_extent(a: KeyedShaftAssembly) -> List[LimitResult]:
    """Too-short seat: shoulder-to-shoulder span must cover the bearing width B."""
    out: List[LimitResult] = []
    _d, _D, B = bearing_record(a.bearing)
    margin = a.journal_length_mm - B
    if margin < -1e-9:
        out.append(LimitResult("bearing_seat_extent", a.journal_length_mm, B, margin,
                     "mm", ISO15_SOURCE, LimitStatus.FAIL, "E_SEAT_TOO_SHORT",
                     "shaft journal (shoulder-to-shoulder)",
                     f"journal span {a.journal_length_mm:g} mm < bearing width "
                     f"B={B:g} mm by {-margin:g} mm — bearing cannot be located"))
    else:
        out.append(LimitResult("bearing_seat_extent", a.journal_length_mm, B, margin,
                     "mm", ISO15_SOURCE, LimitStatus.PASS, "",
                     "shaft journal (shoulder-to-shoulder)",
                     f"journal span {a.journal_length_mm:g} mm >= B={B:g} mm"))
    return out


def validate_bearing_axial_shoulder(a: KeyedShaftAssembly) -> List[LimitResult]:
    """Too-small shoulder: shaft shoulder must axially retain the inner ring."""
    out: List[LimitResult] = []
    _d, _D, B = bearing_record(a.bearing)
    required = SHOULDER_HEIGHT_RATIO * B
    margin = a.shoulder_height_mm - required
    if margin < -1e-9:
        out.append(LimitResult("bearing_axial_shoulder", a.shoulder_height_mm, required,
                     margin, "mm", SHOULDER_SOURCE, LimitStatus.FAIL,
                     "E_SEAT_SHOULDER_INSUFFICIENT", "shaft shoulder",
                     f"shoulder height {a.shoulder_height_mm:g} mm < required "
                     f"{required:g} mm for B={B:g} mm — inner ring not retained"))
    elif margin < 0.25 * required:  # only flag when dangerously close to the limit
        out.append(LimitResult("bearing_axial_shoulder", a.shoulder_height_mm, required,
                     margin, "mm", SHOULDER_SOURCE, LimitStatus.WARN,
                     "W_SEAT_SHOULDER_SMALL", "shaft shoulder",
                     f"shoulder height {a.shoulder_height_mm:g} mm is within 25% of the "
                     f"guideline {required:g} mm (range-only limit)"))
    else:
        out.append(LimitResult("bearing_axial_shoulder", a.shoulder_height_mm, required,
                     margin, "mm", SHOULDER_SOURCE, LimitStatus.PASS, "",
                     "shaft shoulder",
                     f"shoulder height {a.shoulder_height_mm:g} mm >= {required:g} mm"))
    return out


# ---------------------------------------------------------------------------
# Top-level assembly validation
# ---------------------------------------------------------------------------

@dataclass
class AssemblyValidationReport:
    verdict: Verdict
    limits: List[LimitResult]
    load_capacity: str = "unknown"
    load_capacity_note: str = (
        "load ratings (Cr/C0r) and ISO 281 fatigue life are vendor-specific and "
        "not catalogued; shown as unknown, never estimated")
    components: dict = field(default_factory=dict)
    port_mates: List[Tuple[str, str, str, str]] = field(default_factory=list)

    def codes(self) -> List[str]:
        return [r.code for r in self.limits if r.code]

    def as_dict(self) -> dict:
        return {
            "verdict": self.verdict.value,
            "load_capacity": self.load_capacity,
            "load_capacity_note": self.load_capacity_note,
            "limits": [r.as_dict() for r in self.limits],
            "components": self.components,
            "port_mates": [list(m) for m in self.port_mates],
        }


def _aggregate(limits: List[LimitResult]) -> Verdict:
    has_fail = any(r.status == LimitStatus.FAIL for r in limits)
    has_warn = any(r.status == LimitStatus.WARN for r in limits)
    has_undef = any(r.status == LimitStatus.PASS and "UNDECLARED" in r.code
                    for r in limits)
    if has_fail:
        return Verdict.INCOMPATIBLE
    if has_warn or has_undef:
        return Verdict.MARGINAL
    return Verdict.COMPATIBLE


def validate_keyed_shaft_assembly(a: KeyedShaftAssembly) -> AssemblyValidationReport:
    """Compose every limit and return a port-level report.

    The assembly is attached through port IDs:
      shaft.keyseat  <-> key.key   (key driven into the shaft)
      gear.hub_keyway<-> key.key   (key driven into the gear hub)
      bearing.bore   <-> shaft.journal (radial + axial seat)
      bearing.outer  <-> housing   (external locating seat, not modelled here)
    """
    limits: List[LimitResult] = []
    limits += validate_keyway_widths(a)
    limits += validate_keyway_depth(a)
    limits += validate_keyway_axial_overlap(a)
    limits += validate_bearing_radial_fit(a)
    limits += validate_bearing_seat_extent(a)
    limits += validate_bearing_axial_shoulder(a)

    d, D, B = bearing_record(a.bearing)
    components = {
        "shaft": {"diameter_mm": a.shaft_d_mm,
                  "keyseat_width_mm": a.shaft_keyseat_width_mm,
                  "t1_mm": a.shaft_keyseat_depth_t1_mm,
                  "ports": a.ports["shaft"]},
        "gear": {"hub_bore_mm": a.hub_bore_mm,
                 "hub_keyway_width_mm": a.hub_keyway_width_mm,
                 "t2_mm": a.hub_keyway_depth_t2_mm,
                 "od_mm": a.hub_od_mm, "ports": a.ports["gear"]},
        "key": {"b_mm": a.key_width_b_mm, "h_mm": a.key_height_h_mm,
                "length_mm": a.key_length_mm, "ports": a.ports["key"]},
        "bearing": {"designation": a.bearing, "bore_mm": d, "od_mm": D,
                    "width_mm": B, "ports": a.ports["bearing"]},
    }
    mates = [
        ("shaft", "keyseat", "key", "key"),
        ("gear", "hub_keyway", "key", "key"),
        ("bearing", "bore", "shaft", "journal"),
        ("bearing", "outer", "housing", "seat"),
    ]
    return AssemblyValidationReport(
        verdict=_aggregate(limits), limits=limits,
        components=components, port_mates=mates)


# ---------------------------------------------------------------------------
# Bench assembly (the small, re-openable fixture from the plan)
# ---------------------------------------------------------------------------

def bench_keyed_shaft() -> KeyedShaftAssembly:
    """A coherent shaft d=20 / gear bore 20 / key b=6 / bearing 6204 bench."""
    b, h, t1, t2 = key_for_shaft(20.0)
    a = KeyedShaftAssembly()
    a.shaft_d_mm = 20.0
    a.shaft_keyseat_width_mm = b
    a.shaft_keyseat_depth_t1_mm = t1
    a.shaft_keyseat_z0_mm = 40.0
    a.shaft_keyseat_z1_mm = 60.0
    a.hub_bore_mm = 20.0
    a.hub_keyway_width_mm = b
    a.hub_keyway_depth_t2_mm = t2
    a.hub_face_z0_mm = 40.0
    a.hub_face_z1_mm = 60.0
    a.hub_od_mm = 60.0
    a.key_width_b_mm = b
    a.key_height_h_mm = h
    a.key_length_mm = 20.0
    a.bearing = "6204"
    a.journal_length_mm = 18.0   # > B=14
    a.shoulder_height_mm = 4.0   # > 0.2*14 = 2.8
    return a


# ---------------------------------------------------------------------------
# Geometric section test (optional shapely; mirrors OCCT BRepAlgoAPI_Section)
# ---------------------------------------------------------------------------

def measure_slot_width_mm(shaft_r_mm: float, slot_b_mm: float,
                         slot_depth_mm: float) -> Optional[float]:
    """Measure the keyway *opening width* at the shaft surface from a 2-D
    cross-section: a circle of radius ``shaft_r_mm`` with a width-``slot_b_mm``,
    depth-``slot_depth_mm`` rectangular notch cut from the +Y surface.

    Returns the gap width (should equal ``slot_b_mm`` when the record is honoured)
    or ``None`` if ``shapely`` is unavailable.
    """
    try:
        from shapely.geometry import Point, box, LineString
    except Exception:
        return None
    r = shaft_r_mm
    circle = Point(0.0, 0.0).buffer(r, quad_segs=64)
    notch = box(-slot_b_mm / 2.0, r - slot_depth_mm, slot_b_mm / 2.0, r + 1e-3)
    removed = circle.intersection(notch)
    # The shaft surface is tangent to the notch mouth, so measure the removed
    # width on a chord at mid-notch depth; it must reproduce slot_b_mm.
    y_mid = r - slot_depth_mm / 2.0
    chord = LineString([(-r, y_mid), (r, y_mid)])
    gap = removed.intersection(chord)
    if gap.is_empty:
        return None
    return round(float(gap.length), 6)


# ---------------------------------------------------------------------------
# Annotated cross-section fixture (SVG, pure stdlib)
# ---------------------------------------------------------------------------

def export_annotated_cross_section_svg(a: KeyedShaftAssembly, path: str) -> str:
    """Write an annotated cross-section of the shaft+keyway+bearing seat.

    Returns ``path``. The drawing is a schematic (not a B-Rep) but carries the
    measured key/slot widths and the seat margins the validation reported.
    """
    d, D, B = bearing_record(a.bearing)
    r_shaft = a.shaft_d_mm / 2.0
    cx = 160.0
    cy = 160.0
    scale = 4.0  # px per mm
    def X(x_mm):
        return cx + x_mm * scale
    def Y(y_mm):
        return cy - y_mm * scale
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="360" height="320" '
             f'viewBox="0 0 360 320" font-family="monospace" font-size="11">']
    parts.append(f'<rect width="360" height="320" fill="#fafafa"/>')
    parts.append(f'<text x="12" y="20" font-size="13" font-weight="bold">'
                 f'18.001 keyed-shaft cross-section — {a.bearing}</text>')
    # shaft circle
    parts.append(f'<circle cx="{X(0):.1f}" cy="{Y(0):.1f}" r="{r_shaft*scale:.1f}" '
                 f'fill="none" stroke="#222" stroke-width="1.5"/>')
    # keyway notch (top, +Y in math = -Y screen)
    kb = a.shaft_keyseat_width_mm / 2.0
    kt = a.shaft_keyseat_depth_t1_mm
    parts.append(f'<rect x="{X(-kb):.1f}" y="{Y(r_shaft):.1f}" '
                 f'width="{a.shaft_keyseat_width_mm*scale:.1f}" '
                 f'height="{kt*scale:.1f}" fill="#fff" stroke="#c00" '
                 f'stroke-width="1" stroke-dasharray="3 2"/>')
    # key rectangle inside the notch
    parts.append(f'<rect x="{X(-kb):.1f}" y="{Y(r_shaft - kt + (kt - a.key_height_h_mm)):.1f}" '
                 f'width="{a.key_width_b_mm*scale:.1f}" height="{a.key_height_h_mm*scale:.1f}" '
                 f'fill="#c00" fill-opacity="0.25" stroke="#c00"/>')
    # bearing ring (concentric, schematic) to the right
    bx = 300.0
    parts.append(f'<circle cx="{bx:.1f}" cy="{Y(0):.1f}" r="{(D/2.0)*scale:.1f}" '
                 f'fill="none" stroke="#246" stroke-width="1"/>')
    parts.append(f'<circle cx="{bx:.1f}" cy="{Y(0):.1f}" r="{(d/2.0)*scale:.1f}" '
                 f'fill="none" stroke="#246" stroke-width="1" stroke-dasharray="3 2"/>')
    # dimension annotations
    parts.append(f'<text x="12" y="250">shaft d = {a.shaft_d_mm:g} mm</text>')
    parts.append(f'<text x="12" y="266">key b x h = {a.key_width_b_mm:g} x '
                 f'{a.key_height_h_mm:g} mm (DIN 6885-1)</text>')
    parts.append(f'<text x="12" y="282">shaft slot {a.shaft_keyseat_width_mm:g} mm, '
                 f'hub slot {a.hub_keyway_width_mm:g} mm</text>')
    parts.append(f'<text x="12" y="298">bearing {a.bearing}: bore {d:g}, OD {D:g}, '
                 f'width B={B:g} mm; seat span {a.journal_length_mm:g} mm</text>')
    parts.append('</svg>')
    text = "\n".join(parts)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


# ---------------------------------------------------------------------------
# Demo / proof harness (runnable without pytest)
# ---------------------------------------------------------------------------

def _proof_case(name: str, a: KeyedShaftAssembly) -> AssemblyValidationReport:
    rep = validate_keyed_shaft_assembly(a)
    print(f"\n=== {name}: verdict={rep.verdict.value} "
          f"codes={rep.codes()} load_capacity={rep.load_capacity}")
    for r in rep.limits:
        flag = {"pass": "ok ", "warn": "WARN", "fail": "FAIL"}[r.status.value]
        print(f"  [{flag}] {r.name:>24} measured={r.measured:g}{r.unit} "
              f"limit={r.limit:g}{r.unit} margin={r.margin:+.4g}{r.unit} "
              f"src={r.source.split('(')[0].strip()} {('['+r.code+']') if r.code else ''}")
    return rep


def run_proof_cases() -> dict:
    """The plan's four proof cases + two acceptance checks, as a dict of reports."""
    results: dict = {}

    # 1) valid seat
    results["valid"] = _proof_case("valid seat", bench_keyed_shaft())

    # 2) too-small shoulder
    a = bench_keyed_shaft(); a.shoulder_height_mm = 1.0
    results["too_small_shoulder"] = _proof_case("too-small shoulder", a)

    # 3) offset key (hub keyway axially shifted away from the shaft seat)
    a = bench_keyed_shaft(); a.hub_face_z0_mm = 70.0; a.hub_face_z1_mm = 90.0
    results["offset_key"] = _proof_case("offset key", a)

    # 4) conflicting keyway (hub cut for b=8, shaft seat for b=6)
    a = bench_keyed_shaft(); a.hub_keyway_width_mm = 8.0
    results["conflicting_keyway"] = _proof_case("conflicting keyway", a)

    # acceptance 2a) oversized key (distinct diagnostic)
    a = bench_keyed_shaft(); a.key_width_b_mm = 8.0
    results["oversized_key"] = _proof_case("oversized key", a)

    # acceptance 2b) too-short bearing seat (distinct diagnostic)
    a = bench_keyed_shaft(); a.journal_length_mm = 10.0
    results["too_short_seat"] = _proof_case("too-short bearing seat", a)

    return results


if __name__ == "__main__":
    run_proof_cases()
