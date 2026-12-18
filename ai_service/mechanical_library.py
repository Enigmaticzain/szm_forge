"""
SZM Forge — Python mirror of the Plan 03A mechanical component library.

Authority and scope
-------------------
The **C++ module** (`src/Mechanical/`) is the authoritative implementation of
the part/port contract and the standards data. This module is a read-only
mirror for the FastAPI service and the UI:

* it re-implements the *same* compatibility rules so they are exercisable
  without a C++ build (CI, notebooks, web clients);
* it is checked against C++-produced JSON by
  `ai_service/tests/test_mechanical_library.py` (schema + record parity);
* it adds nothing that the C++ side does not have. If a rule is missing here,
  that is a bug, not a feature.

Units: SI everywhere (metres, kilograms, radians). Catalogue tables are
authored in millimetres and converted exactly once, in the builder functions.

Status: implemented + tested at the contract level (batch 03A). No UI wiring
and no solver integration is implied by this file.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Literal, Optional, Tuple

SCHEMA_VERSION = "1.0.0"

MM = 1e-3
UM = 1e-6
PI = math.pi

PortKind = Literal[
    "shaft",
    "bore",
    "keyway",
    "key",
    "gear_mesh",
    "sprocket",
    "chain",
    "bolt_pattern",
    "thread",
    "mounting_face",
    "timing_pulley",
    "spring_seat",
    "fluid_port",
    "signal_port",
]

Verdict = Literal["compatible", "marginal", "incompatible", "undetermined"]
FitClass = Literal["clearance", "transition", "interference", "size_mismatch", "undetermined"]


# ---------------------------------------------------------------------------
#  Sources (mirrors SZM::Mechanical::LibrarySources)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SourceRef:
    key: str
    title: str
    url: str
    checked_date: str
    notes: str = ""


SOURCES: Dict[str, SourceRef] = {
    "ISO15-2017": SourceRef(
        "ISO15-2017",
        "ISO 15:2017 — Rolling bearings — Radial bearings — Boundary dimensions, general plan",
        "https://www.iso.org/standard/64152.html",
        "2026-12-07",
        "Boundary dimensions only; load ratings are vendor data and are not catalogued.",
    ),
    "ISO4017-2022": SourceRef(
        "ISO4017-2022",
        "ISO 4017:2022 — Fasteners — Hexagon head screws — Product grades A and B",
        "https://www.iso.org/standard/78597.html",
        "2026-12-07",
        "P, s, k for M6..M20 checked against two independent dimension tables.",
    ),
    "ISO4762-2004": SourceRef(
        "ISO4762-2004",
        "ISO 4762:2004 — Hexagon socket head cap screws",
        "https://www.iso.org/standard/37329.html",
        "2026-12-07",
        "P, dk, k and socket size for M6..M12.",
    ),
    "ISO273-1979": SourceRef(
        "ISO273-1979",
        "ISO 273:1979 — Fasteners — Clearance holes for bolts and screws",
        "https://www.iso.org/standard/4213.html",
        "2026-12-07",
        "Medium (H13) clearance series M6..M20.",
    ),
    "ISO286-2-2010": SourceRef(
        "ISO286-2-2010",
        "ISO 286-2:2010 — ISO code system for tolerances on linear sizes — Tables of limit deviations",
        "https://www.iso.org/standard/45925.html",
        "2026-12-07",
        "k6 shaft and H7 hole deviations for the 6-10, 10-18 and 18-30 mm bands.",
    ),
    "DIN6885-1": SourceRef(
        "DIN6885-1",
        "DIN 6885-1 — Parallel keys, keyways, key section and keyway depth",
        "https://www.din.de/en/getting-involved/standards-committees/naw/din-standards",
        "2026-12-07",
        "Section/depth table cross-checked against three independent summaries.",
    ),
    "ISO54-1996": SourceRef(
        key="ISO54-1996",
        title=(
            "ISO 54:1996 — Cylindrical gears for general engineering and for heavy "
            "engineering — Modules"
        ),
        url="https://www.iso.org/standard/22741.html",
        checked_date="2026-12-07",
        notes="Series 1 preferred modules only; Series 2 deliberately not used.",
    ),
    "ISO53-1998": SourceRef(
        key="ISO53-1998",
        title=(
            "ISO 53:1998 — Cylindrical gears for general and heavy engineering — "
            "Standard basic rack tooth profile"
        ),
        url="https://www.iso.org/standard/22643.html",
        checked_date="2026-12-07",
        notes=(
            "Table 2 proportions: aP 20 deg, haP 1m, cP 0.25m, hfP 1.25m, rfP 0.38m."
        ),
    ),
    "ISO606-2015": SourceRef(
        "ISO606-2015",
        "ISO 606:2015 — Short-pitch transmission precision roller chains and sprockets",
        "https://www.iso.org/standard/60200.html",
        "2026-12-07",
        "B-series pitch, roller diameter and inner width, 06B..12B.",
    ),
}


# ---------------------------------------------------------------------------
#  Contract dataclasses
# ---------------------------------------------------------------------------

@dataclass
class Tolerance:
    nominal: float
    upper: float = 0.0
    lower: float = 0.0

    @property
    def declared(self) -> bool:
        return not (self.upper == 0.0 and self.lower == 0.0)

    @property
    def min(self) -> float:
        return self.nominal + self.lower

    @property
    def max(self) -> float:
        return self.nominal + self.upper


@dataclass
class Frame:
    origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    axis: Tuple[float, float, float] = (0.0, 0.0, 1.0)
    ref_dir: Tuple[float, float, float] = (1.0, 0.0, 0.0)


@dataclass
class Port:
    id: str
    kind: PortKind
    gender: str = "neutral"
    size: Tolerance = field(default_factory=lambda: Tolerance(0.0))
    count: int = 0
    module: float = 0.0
    pressure_angle_rad: float = 0.0
    helix_angle_rad: float = 0.0
    attributes: Dict[str, float] = field(default_factory=dict)
    reference: str = ""
    frame: Frame = field(default_factory=Frame)
    notes: str = ""


@dataclass
class PartDefinition:
    part_id: str
    name: str
    category: str
    standard: str
    revision: str
    source_key: str
    parameters: Dict[str, float] = field(default_factory=dict)
    ports: List[Port] = field(default_factory=list)
    unsupported: List[str] = field(default_factory=list)
    mass: Optional[dict] = None
    notes: str = ""

    def find_port(self, port_id: str) -> Optional[Port]:
        for port in self.ports:
            if port.id == port_id:
                return port
        return None


# ---------------------------------------------------------------------------
#  Geometry helpers (mirror SZM::Mechanical::geometry)
# ---------------------------------------------------------------------------

def gear_reference_diameter(module: float, teeth: int, helix_angle_rad: float = 0.0) -> float:
    return module * teeth / math.cos(helix_angle_rad)


def gear_base_diameter(reference_diameter: float, pressure_angle_rad: float) -> float:
    return reference_diameter * math.cos(pressure_angle_rad)


def gear_tip_diameter(module: float, teeth: int, helix_angle_rad: float = 0.0,
                      addendum: float = 1.0) -> float:
    return gear_reference_diameter(module, teeth, helix_angle_rad) + 2.0 * addendum * module


def gear_root_diameter(module: float, teeth: int, helix_angle_rad: float = 0.0,
                       dedendum: float = 1.25) -> float:
    return gear_reference_diameter(module, teeth, helix_angle_rad) - 2.0 * dedendum * module


def gear_centre_distance(module: float, teeth_a: int, teeth_b: int,
                         beta_a: float = 0.0, beta_b: float = 0.0) -> float:
    return 0.5 * (gear_reference_diameter(module, teeth_a, beta_a)
                  + gear_reference_diameter(module, teeth_b, beta_b))


def sprocket_pitch_diameter(chain_pitch: float, teeth: int) -> float:
    if teeth < 3:
        return 0.0
    return chain_pitch / math.sin(PI / teeth)


def timing_pulley_pitch_diameter(belt_pitch: float, teeth: int) -> float:
    return belt_pitch * teeth / PI


def solid_cylinder(radius: float, height: float, density: float) -> dict:
    volume = PI * radius * radius * height
    mass = volume * density
    i_axial = 0.5 * mass * radius * radius
    i_transverse = mass * (3.0 * radius * radius + height * height) / 12.0
    return {
        "volume_m3": volume,
        "mass_kg": mass,
        "inertia": [i_transverse, i_transverse, i_axial, 0.0, 0.0, 0.0],
        "provenance": "derived",
        "method": "idealised solid cylinder",
    }


# ---------------------------------------------------------------------------
#  Fit and compatibility rules (mirror SZM::Mechanical::Compatibility)
# ---------------------------------------------------------------------------

def classify_cylindrical_fit(hole: Tolerance, shaft: Tolerance) -> Tuple[FitClass, float, float]:
    if not hole.declared or not shaft.declared:
        return "undetermined", 0.0, 0.0
    min_clearance = hole.min - shaft.max
    max_clearance = hole.max - shaft.min
    # A fit is only meaningful for parts sharing a nominal size: in ISO 286 both
    # members of a fit have the same nominal (an H7 hole and an h6 shaft on 20 mm
    # are both 20.000 mm) and the deviations carry the play. Without this guard a
    # d20 shaft in a d25 bore computes 5 mm of "clearance" and passes, though the
    # shaft would fall straight through.
    if abs(hole.nominal - shaft.nominal) > 0.5e-3:
        return "size_mismatch", min_clearance, max_clearance
    if min_clearance >= -1e-12:
        return "clearance", min_clearance, max_clearance
    if max_clearance <= 1e-12:
        return "interference", min_clearance, max_clearance
    return "transition", min_clearance, max_clearance


def _issue(code: str, detail: str) -> dict:
    return {"code": code, "detail": detail}


def check_compatibility(a: Port, b: Port, *, accept_transition_fit: bool = False,
                        axial_seat_slack: float = 1e-3,
                        module_tolerance: float = 1e-9) -> dict:
    """Mirror of CheckCompatibility(); returns the same verdict/issue schema."""
    result: Dict[str, Any] = {
        "verdict": "undetermined",
        "fitClass": "undetermined",
        "minClearance": 0.0,
        "maxClearance": 0.0,
        "centreDistance": 0.0,
        "issues": [],
        "notes": [],
    }

    kinds = {a.kind, b.kind}

    def incompatible(code: str, detail: str) -> dict:
        result["verdict"] = "incompatible"
        result["issues"].append(_issue(code, detail))
        return result

    def undetermined(code: str, detail: str) -> dict:
        result["verdict"] = "undetermined"
        result["issues"].append(_issue(code, detail))
        return result

    if kinds == {"shaft", "bore"}:
        shaft = a if a.kind == "shaft" else b
        bore = b if a.kind == "shaft" else a
        fit, min_c, max_c = classify_cylindrical_fit(bore.size, shaft.size)
        result.update(fitClass=fit, minClearance=min_c, maxClearance=max_c)
        if fit == "undetermined":
            if shaft.size.nominal > bore.size.nominal + 1e-12:
                return incompatible(
                    "E_FIT_INTERFERENCE",
                    f"shaft nominal {shaft.size.nominal * 1000:.4f} mm exceeds bore nominal "
                    f"{bore.size.nominal * 1000:.4f} mm",
                )
            return undetermined(
                "E_FIT_LIMITS_UNDECLARED",
                "bore and/or shaft declare no limit deviations; a fit cannot be asserted",
            )
        if fit == "size_mismatch":
            return incompatible(
                "E_FIT_SIZE_MISMATCH",
                f"nominal sizes differ by "
                f"{abs(bore.size.nominal - shaft.size.nominal) * 1000:.4f} mm: "
                "different size bands, not a fit",
            )
        if fit == "interference":
            return incompatible(
                "E_FIT_INTERFERENCE",
                f"interference of {-max_c * 1000:.4f} mm to {-min_c * 1000:.4f} mm",
            )
        if fit == "transition":
            result["verdict"] = "compatible" if accept_transition_fit else "marginal"
            result["notes"].append(
                f"transition fit (clearance {min_c * 1000:.4f} mm to {max_c * 1000:.4f} mm)"
            )
            if not accept_transition_fit:
                result["issues"].append(_issue(
                    "W_FIT_TRANSITION",
                    "transition fit: sometimes clearance, sometimes press",
                ))
            return result
        result["verdict"] = "compatible"
        return result

    if kinds == {"key", "keyway"}:
        key = a if a.kind == "key" else b
        keyway = b if a.kind == "key" else a
        fit, min_c, max_c = classify_cylindrical_fit(keyway.size, key.size)
        result.update(fitClass=fit, minClearance=min_c, maxClearance=max_c)
        if fit == "size_mismatch":
            return incompatible(
                "E_FIT_SIZE_MISMATCH",
                f"nominal key widths differ by "
                f"{abs(keyway.size.nominal - key.size.nominal) * 1000:.4f} mm: different size bands")
        if fit == "undetermined":
            result["verdict"] = "undetermined"
            result["issues"].append(_issue(
                "E_FIT_LIMITS_UNDECLARED", "key/keyway width limits are not declared"))
        elif fit == "interference":
            return incompatible("E_FIT_INTERFERENCE", "key wider than keyway")
        elif fit == "transition":
            result["verdict"] = "marginal"
        else:
            result["verdict"] = "compatible"
        key_height = key.attributes.get("height_m")
        shaft_depth = keyway.attributes.get("keyway_depth_m")
        hub_depth = keyway.attributes.get("hub_depth_m")
        if key_height and shaft_depth is not None and hub_depth is not None:
            available = shaft_depth + hub_depth
            if key_height > available + 1e-9:
                return incompatible(
                    "E_KEY_CONFLICT",
                    f"key height {key_height * 1000:.3f} mm exceeds combined depth "
                    f"{available * 1000:.3f} mm",
                )
        return result

    if a.kind == b.kind == "gear_mesh":
        if a.module <= 0 or b.module <= 0:
            return undetermined("E_GEAR_MODULE_MISSING", "both gear ports must declare a module")
        if abs(a.module - b.module) > module_tolerance:
            return incompatible(
                "E_GEAR_MODULE_MISMATCH",
                f"modules {a.module * 1000:.4f} mm and {b.module * 1000:.4f} mm do not mesh",
            )
        if abs(a.pressure_angle_rad - b.pressure_angle_rad) > 1e-6:
            return incompatible("E_GEAR_PRESSURE_ANGLE_MISMATCH", "pressure angles differ")
        spur_a = abs(a.helix_angle_rad) < 1e-9
        spur_b = abs(b.helix_angle_rad) < 1e-9
        if spur_a != spur_b:
            return incompatible("E_GEAR_HELIX_MISMATCH", "spur cannot mesh with helical")
        if not spur_a and abs(a.helix_angle_rad - b.helix_angle_rad) > 1e-6:
            return incompatible("E_GEAR_HELIX_ANGLE_MISMATCH", "helix angles differ")
        result["verdict"] = "compatible"
        result["centreDistance"] = 0.5 * (a.size.nominal + b.size.nominal)
        result["notes"].append(f"centre distance {result['centreDistance'] * 1000:.4f} mm")
        return result

    if kinds == {"sprocket", "chain"} or kinds == {"timing_pulley", "chain"}:
        sprocket = a if a.kind in {"sprocket", "timing_pulley"} else b
        chain = b if a.kind == "sprocket" or a.kind == "timing_pulley" else a
        if sprocket.kind == "timing_pulley":
            return undetermined(
                "E_UNSUPPORTED_PAIR",
                "timing belts are not modelled in batch 03A; use a roller chain",
            )
        pitch = sprocket.attributes.get("chain_pitch_m")
        if pitch is None:
            return undetermined("E_SPROCKET_PITCH_UNDECLARED", "sprocket has no chain_pitch_m")
        if abs(pitch - chain.size.nominal) > 1e-9:
            return incompatible(
                "E_CHAIN_PITCH_MISMATCH",
                f"sprocket pitch {pitch * 1000:.3f} mm vs chain pitch "
                f"{chain.size.nominal * 1000:.3f} mm",
            )
        roller_s = sprocket.attributes.get("roller_diameter_m")
        roller_c = chain.attributes.get("roller_diameter_m")
        if roller_s is None or roller_c is None:
            return undetermined("E_ROLLER_UNDECLARED", "roller diameter missing")
        if abs(roller_s - roller_c) > 1e-9:
            return incompatible("E_CHAIN_ROLLER_MISMATCH", "roller diameters differ")
        result["verdict"] = "compatible"
        result["notes"].append(f"roller chain {chain.id} accepted by sprocket {sprocket.id}")
        return result

    if kinds == {"bolt_pattern", "thread"}:
        pattern = a if a.kind == "bolt_pattern" else b
        thread = b if a.kind == "bolt_pattern" else a
        if abs(pattern.size.nominal - thread.size.nominal) > 1e-9:
            return incompatible(
                "E_FASTENER_SIZE_MISMATCH",
                f"pattern expects M{pattern.size.nominal * 1000:.1f} but fastener is "
                f"M{thread.size.nominal * 1000:.1f}",
            )
        pitch_t = thread.attributes.get("pitch_m")
        pitch_p = pattern.attributes.get("pitch_m")
        if pitch_t is None:
            return undetermined("E_THREAD_PITCH_UNDECLARED", "fastener has no pitch")
        if pitch_p is not None and abs(pitch_p - pitch_t) > 1e-9:
            return incompatible("E_THREAD_PITCH_MISMATCH", "pitch mismatch")
        clearance = pattern.attributes.get("clearance_hole_m")
        if clearance is None:
            return undetermined("E_CLEARANCE_HOLE_UNDECLARED", "pattern has no clearance_hole_m")
        if clearance <= thread.size.nominal:
            return incompatible(
                "E_CLEARANCE_HOLE_TOO_SMALL",
                "clearance hole is not larger than the thread nominal",
            )
        result["verdict"] = "compatible"
        return result

    if a.kind == b.kind == "mounting_face":
        wa, ha = a.attributes.get("face_width_m"), a.attributes.get("face_height_m")
        wb, hb = b.attributes.get("face_width_m"), b.attributes.get("face_height_m")
        if None in (wa, ha, wb, hb):
            return undetermined("E_FACE_SIZE_UNDECLARED", "mounting face size incomplete")
        if abs(wa - wb) > 1e-9 or abs(ha - hb) > 1e-9:
            return incompatible("E_FACE_SIZE_MISMATCH", "mounting faces differ in size")
        result["verdict"] = "compatible"
        return result

    if a.kind == b.kind:
        return undetermined("E_COMPAT_RULE_MISSING", f"no rule for two '{a.kind}' ports")
    return incompatible(
        "E_PORT_KIND_MISMATCH", f"'{a.kind}' cannot mate with '{b.kind}'")


# ---------------------------------------------------------------------------
#  Catalogue (mirrors SZM::Mechanical::Library)
# ---------------------------------------------------------------------------

_BEARINGS = [
    # number, d, D, B  (mm)
    ("6000", 10, 26, 8), ("6001", 12, 28, 8), ("6002", 15, 32, 9),
    ("6003", 17, 35, 10), ("6004", 20, 42, 12),
    ("6200", 10, 30, 9), ("6201", 12, 32, 10), ("6202", 15, 35, 11),
    ("6203", 17, 40, 12), ("6204", 20, 47, 14),
    ("6300", 10, 35, 11), ("6301", 12, 37, 12), ("6302", 15, 42, 13),
    ("6303", 17, 47, 14), ("6304", 20, 52, 15),
    # Added for the 03D gearbox: 25 mm and 30 mm bores (ISO 15 dimensions).
    ("6205", 25, 52, 15), ("6206", 30, 62, 16), ("6305", 25, 62, 17),
]

_HEX_BOLTS = [
    # size, d, pitch, s, k, socket, clearance (ISO 273 medium), mm
    ("M6", 6, 1.0, 10, 4.0, 0, 6.6), ("M8", 8, 1.25, 13, 5.3, 0, 9.0),
    ("M10", 10, 1.5, 16, 6.4, 0, 11.0), ("M12", 12, 1.75, 18, 7.5, 0, 13.5),
    ("M16", 16, 2.0, 24, 10.0, 0, 17.5), ("M20", 20, 2.5, 30, 12.5, 0, 22.0),
]

_SOCKET_HEAD = [
    ("M6", 6, 1.0, 10, 6, 5, 6.6), ("M8", 8, 1.25, 13, 8, 6, 9.0),
    ("M10", 10, 1.5, 16, 10, 8, 11.0), ("M12", 12, 1.75, 18, 12, 10, 13.5),
]

# shaft range (exclusive min, inclusive max), b, h, t1, t2  (mm)
_KEYS = [
    (6, 8, 2, 2, 1.2, 1.0), (8, 10, 3, 3, 1.8, 1.4),
    (10, 12, 4, 4, 2.5, 1.8), (12, 17, 5, 5, 3.0, 2.3),
    (17, 22, 6, 6, 3.5, 2.8), (22, 30, 8, 7, 4.0, 3.3),
    (30, 38, 10, 8, 5.0, 3.3), (38, 44, 12, 8, 5.0, 3.3),
]

_CHAINS = [
    # designation, pitch, roller, inner width, pin (mm)
    ("06B", 9.525, 6.35, 5.72, 3.28), ("08B", 12.700, 8.51, 7.75, 4.45),
    ("10B", 15.875, 10.16, 9.65, 5.08), ("12B", 19.050, 12.07, 11.68, 5.72),
]

_STANDARD_LENGTHS = (16, 20, 25, 30, 40, 50, 60)


def _shaft_k6_um(nominal_mm: float) -> Tuple[float, float]:
    if 6.0 < nominal_mm <= 10.0:
        return 10.0, 1.0
    if 10.0 < nominal_mm <= 18.0:
        return 12.0, 1.0
    if 18.0 < nominal_mm <= 30.0:
        return 15.0, 2.0
    raise ValueError(f"k6 not tabulated for {nominal_mm} mm in this catalogue")


def _hole_h7_um(nominal_mm: float) -> Tuple[float, float]:
    if 6.0 < nominal_mm <= 10.0:
        return 15.0, 0.0
    if 10.0 < nominal_mm <= 18.0:
        return 18.0, 0.0
    if 18.0 < nominal_mm <= 30.0:
        return 21.0, 0.0
    raise ValueError(f"H7 not tabulated for {nominal_mm} mm in this catalogue")


def _cylindrical_port(port_id: str, kind: PortKind, gender: str, diameter_m: float,
                      width_m: float, upper_um: float, lower_um: float) -> Port:
    return Port(
        id=port_id,
        kind=kind,
        gender=gender,
        size=Tolerance(diameter_m, upper_um * UM, lower_um * UM),
        attributes={"width_m": width_m},
    )


def _make_bearing(row: Tuple[str, float, float, float]) -> PartDefinition:
    number, d_mm, D_mm, B_mm = row
    d, D, B = d_mm * MM, D_mm * MM, B_mm * MM
    k6 = _shaft_k6_um(d_mm)
    h7 = _hole_h7_um(d_mm)
    bore = _cylindrical_port("bore", "bore", "female", d, B, h7[0], h7[1])
    bore.reference = "H7"
    bore.attributes["recommended_shaft_fit_upper_m"] = k6[0] * UM
    bore.attributes["recommended_shaft_fit_lower_m"] = k6[1] * UM
    outer = _cylindrical_port("outer", "shaft", "male", D, B, 0.0, 0.0)
    outer.reference = "ISO 15 outside diameter (limits not declared)"
    return PartDefinition(
        part_id=f"BRG-{number}",
        name=f"Deep groove ball bearing {number}",
        category="bearing",
        standard="ISO 15:2017",
        revision="2026-12-07",
        source_key="ISO15-2017",
        parameters={"bore_d_m": d, "outside_D_m": D, "width_B_m": B},
        ports=[bore, outer],
        unsupported=[
            "load ratings (Cr/C0r) are vendor data",
            "fatigue life (ISO 281) is a calculation, not a catalogue field",
            "inner-ring fillet and chamfer geometry",
        ],
        mass=None,
        notes="Boundary dimensions only; mass and load capacity are vendor data.",
    )


def _make_fastener(row: Tuple[str, float, float, float, float, float, float],
                   length_mm: float, socket_head: bool) -> PartDefinition:
    size, d, pitch, s, k, socket, clearance = row
    prefix = "FST-ISO4762-" if socket_head else "FST-ISO4017-"
    parameters = {
        "nominal_diameter_m": d * MM,
        "pitch_m": pitch * MM,
        "length_m": length_mm * MM,
        "head_height_k_m": k * MM,
        "head_across_flats_s_m": s * MM,
    }
    if socket_head:
        parameters["socket_size_m"] = socket * MM
    thread = Port(
        id="thread",
        kind="thread",
        gender="male",
        size=Tolerance(d * MM),
        attributes={"pitch_m": pitch * MM, "length_m": length_mm * MM},
        reference=f"{size} coarse (6g)",
    )
    pattern = Port(
        id="clearance_pattern",
        kind="bolt_pattern",
        count=1,
        size=Tolerance(d * MM),
        attributes={"clearance_hole_m": clearance * MM, "pitch_m": pitch * MM},
        reference="ISO 273 medium",
    )
    return PartDefinition(
        part_id=f"{prefix}{size}x{int(length_mm)}",
        name=("Socket head cap screw " if socket_head else "Hexagon head screw ")
        + f"{size}x{int(length_mm)}",
        category="fastener",
        standard="ISO 4762:2004" if socket_head else "ISO 4017:2022",
        revision="2026-12-07",
        source_key="ISO4762-2004" if socket_head else "ISO4017-2022",
        parameters=parameters,
        ports=[thread, pattern],
        unsupported=[
            "thread helix geometry",
            "property-class strength values",
            "coating and friction coefficients",
        ],
        mass=None,
    )


def _make_key(row: Tuple[float, float, float, float, float, float],
              length_mm: float) -> PartDefinition:
    lo, hi, b, h, t1, t2 = row
    b_i, h_i = int(b), int(h)
    key = Port(
        id="key",
        kind="key",
        gender="male",
        # Width is h9 per DIN 6885-1 (0 / -0.030 for b<=6, 0 / -0.036 for b=8);
        # leaving it exact made the key/keyway fit undetermined and diverged from C++.
        size=Tolerance(b * MM, 0.0, -0.030e-3 if b <= 6.0 else -0.036e-3),
        attributes={"height_m": h * MM, "length_m": length_mm * MM},
        reference="DIN 6885-1 form A",
        frame=Frame(axis=(0.0, 1.0, 0.0)),
    )
    return PartDefinition(
        part_id=f"KEY-DIN6885-{b_i}x{h_i}x{int(length_mm)}",
        name=f"Parallel key {b_i}x{h_i}x{int(length_mm)}",
        category="key",
        standard="DIN 6885-1",
        revision="2026-12-07",
        source_key="DIN6885-1",
        parameters={
            "width_b_m": b * MM,
            "height_h_m": h * MM,
            "length_m": length_mm * MM,
            "shaft_depth_t1_m": t1 * MM,
            "hub_depth_t2_m": t2 * MM,
            "shaft_range_min_m": lo * MM,
            "shaft_range_max_m": hi * MM,
        },
        ports=[key],
        unsupported=["form B/C end shapes", "keyway fillet radii"],
        mass=None,
    )


def _make_chain(row: Tuple[str, float, float, float, float]) -> PartDefinition:
    designation, pitch, roller, inner_width, pin = row
    port = Port(
        id="roller_chain",
        kind="chain",
        size=Tolerance(pitch * MM),
        attributes={"roller_diameter_m": roller * MM, "inner_width_m": inner_width * MM},
        reference=f"ISO 606 B-series {designation}",
        frame=Frame(axis=(1.0, 0.0, 0.0)),
    )
    return PartDefinition(
        part_id=f"CHN-ISO606-{designation}",
        name=f"Roller chain {designation} (per metre)",
        category="chain",
        standard="ISO 606:2015",
        revision="2026-12-07",
        source_key="ISO606-2015",
        parameters={
            "pitch_m": pitch * MM,
            "roller_diameter_m": roller * MM,
            "inner_width_m": inner_width * MM,
            "pin_diameter_m": pin * MM,
        },
        ports=[port],
        unsupported=["per-metre mass", "minimum tensile strength", "pin/bush clearances"],
        mass=None,
    )


# ---------------------------------------------------------------------------
#  Spur gears (03D prerequisite) — geometry only, ISO 54 modules + ISO 53 rack
# ---------------------------------------------------------------------------
# Mirrors SZM::Mechanical::MakeGear. Mass is Derived from the ISO 53 annulus
# geometry with an explicit plain-carbon-steel density; tooth rating, involute
# flank geometry and bore interfaces are NOT modelled and are listed as
# unsupported on every record.

# (module_mm, teeth, face_width_mm, bore_mm, keyway_b_mm). The bore is a *design
# selection for the 03D shaft layout*, not a standard value; keyway width follows
# DIN 6885-1 for the bore band (bore 20 -> b 6, bore 25 -> b 8).
_GEARS: List[Tuple[float, int, float, float, float]] = [
    (2.0, 20, 20.0, 20.0, 6.0), (2.0, 24, 20.0, 20.0, 6.0),
    (2.0, 32, 20.0, 25.0, 8.0), (2.0, 48, 20.0, 25.0, 8.0),
    (2.0, 50, 20.0, 25.0, 8.0), (2.0, 60, 20.0, 25.0, 8.0),
    (3.0, 20, 30.0, 20.0, 6.0), (3.0, 24, 30.0, 20.0, 6.0),
    (3.0, 32, 30.0, 25.0, 8.0), (3.0, 48, 30.0, 25.0, 8.0),
    (3.0, 50, 30.0, 25.0, 8.0),
    (1.5, 20, 15.0, 15.0, 5.0), (1.5, 40, 15.0, 20.0, 6.0),
]

_GEAR_PRESSURE_ANGLE = 20.0 * PI / 180.0
_GEAR_DENSITY = 7850.0  # kg/m^3, plain carbon steel assumption


def _format_gear_module(module_mm: float) -> str:
    whole = int(module_mm)
    if abs(module_mm - whole) < 1e-9:
        return str(whole)
    return f"{module_mm:g}"


def _make_gear(row: Tuple[float, int, float, float, float]) -> PartDefinition:
    module_mm, teeth, width_mm, bore_mm, keyway_mm = row
    module = module_mm * MM
    pitch = module * teeth
    tip = pitch + 2.0 * module
    root = pitch - 2.5 * module
    width = width_mm * MM
    bore = bore_mm * MM

    area_root = 0.25 * PI * root * root
    area_teeth = 0.5 * 0.25 * PI * (tip * tip - root * root)
    # Mass is the toothed annulus minus the hub bore, which the record now carries.
    area_bore = 0.25 * PI * bore * bore
    mass = (area_root + area_teeth - area_bore) * width * _GEAR_DENSITY
    radius = 0.5 * root
    bore_radius = 0.5 * bore

    # H7 upper deviation for the bore band (ISO 286-2).
    h7_upper = 25e-6 if bore_mm > 30.0 else 21e-6 if bore_mm > 18.0 else 18e-6
    bore_port = Port(
        id="bore",
        kind="bore",
        gender="female",
        size=Tolerance(bore, h7_upper, 0.0),
        attributes={"width_m": width},
        reference="H7 (designer-selected seat)",
        notes="hub bore selected for the 03D shaft layout",
        frame=Frame(axis=(0.0, 0.0, 1.0)),
    )
    keyway = Port(
        id="keyway",
        kind="keyway",
        gender="female",
        size=Tolerance(keyway_mm * MM, 0.0, -0.030e-3 if keyway_mm <= 6.0 else -0.036e-3),
        attributes={
            "height_m": (6.0 if keyway_mm <= 6.0 else 7.0) * MM,
            # Only the hub depth: the shaft slot depth belongs to the shaft, and
            # declaring both here makes the matcher double-count the allowance.
            "hub_depth_m": (2.8 if keyway_mm <= 6.0 else 3.3) * MM,
        },
        reference="DIN 6885-1 hub keyway (modelled as N9)",
        notes="hub keyway; shaft seat depth is defined by the shaft part",
        frame=Frame(axis=(0.0, 1.0, 0.0)),
    )

    mesh = Port(
        id="mesh",
        kind="gear_mesh",
        gender="neutral",
        size=Tolerance(pitch),
        count=teeth,
        module=module,
        pressure_angle_rad=_GEAR_PRESSURE_ANGLE,
        helix_angle_rad=0.0,
        attributes={"face_width_m": width},
        reference="ISO 54:1996 + ISO 53:1998",
        notes="standard basic rack profile, no profile shift",
        frame=Frame(axis=(0.0, 0.0, 1.0)),
    )
    return PartDefinition(
        part_id=f"GEAR-M{_format_gear_module(module_mm)}-Z{teeth}",
        name=f"Spur gear m{_format_gear_module(module_mm)} z{teeth} (standard, x=0)",
        category="gear",
        standard="ISO 54:1996 + ISO 53:1998",
        revision="2026-12-07",
        source_key="ISO54-1996",
        parameters={
            "module_m": module,
            "teeth": float(teeth),
            "pitch_diameter_m": pitch,
            "tip_diameter_m": tip,
            "root_diameter_m": root,
            "whole_depth_m": 2.25 * module,
            "addendum_m": module,
            "dedendum_m": 1.25 * module,
            "bottom_clearance_m": 0.25 * module,
            "basic_rack_fillet_radius_m": 0.38 * module,
            "pressure_angle_rad": _GEAR_PRESSURE_ANGLE,
            "helix_angle_rad": 0.0,
            "face_width_m": width,
            "profile_shift": 0.0,
            "circular_pitch_m": PI * module,
        },
        ports=[mesh, bore_port, keyway],
        unsupported=[
            "involute tooth flank geometry",
            "allowable torque / bending and contact stress (ISO 6336 / DIN 3990)",
            "accuracy grade (ISO 1328)",
            "material and heat treatment",
            "profile shift (all records are x = 0)",
        ],
        mass={
            "mass_kg": mass,
            "center_of_mass": [0.0, 0.0, 0.0],
            "inertia": [
                # Ixx = Izz/2 + m b^2/12 = m(3R^2 + 3r^2 + b^2)/12
                0.5 * (0.5 * mass * (radius * radius + bore_radius * bore_radius))
                + mass * width * width / 12.0,
                0.5 * (0.5 * mass * (radius * radius + bore_radius * bore_radius))
                + mass * width * width / 12.0,
                0.5 * mass * (radius * radius + bore_radius * bore_radius),
                0.0,
                0.0,
                0.0,
            ],
            "provenance": "derived",
            "method": (
                f"derived: ISO 53 annular disc, density {_GEAR_DENSITY} kg/m^3 "
                "(plain carbon steel assumption); m = rho*(A_root + A_teeth - A_bore)*b"
            ),
        },
        notes=(
            "z < 17: a standard (unshifted) gear undercuts at 20 deg pressure angle"
            if teeth < 17
            else "standard unshifted spur gear; geometry from ISO 53 basic rack"
        ),
    )


_SHAFTS: List[Tuple[str, str, list, list, str]] = [
    # (part_id, name, journals, keyways, note)
    # Journal = (port_id, diameter_mm, width_mm, purpose); keyway = (port_id, b_mm).
    # Seat widths match the mating part's face width because the 03A seat-width
    # rule rejects larger differences; in this layout a journal IS the gear seat.
    (
        "SHAFT-03D-INPUT",
        "03D input shaft (d20 h6, z20 pinion seat)",
        [
            ("journal_input_gear", 20.0, 20.0, "z20 pinion seat, d20 = z20 bore"),
            ("journal_bearing", 20.0, 14.0, "d20 h6 bearing seat for 6204 (20x47x14)"),
        ],
        [("keyway_gear", 6.0)],
        "Design-selected for the 03D layout: pinion bore 20 mm, 6204 bearings.",
    ),
    (
        "SHAFT-03D-INTERMEDIATE",
        "03D intermediate shaft (stepped d20/d25 h6)",
        [
            ("journal_wheel", 25.0, 20.0, "z50 wheel seat, d25 = z50 bore"),
            ("journal_pinion", 20.0, 20.0, "z20 pinion seat, d20 = z20 bore"),
            ("journal_bearing_a", 20.0, 14.0, "d20 h6 bearing seat for 6204"),
            ("journal_bearing_b", 20.0, 14.0, "d20 h6 bearing seat for 6204"),
        ],
        [("keyway_wheel", 8.0), ("keyway_pinion", 6.0)],
        "Stepped so the z50 wheel and z20 pinion sit on distinct diameters.",
    ),
    (
        "SHAFT-03D-OUTPUT",
        "03D output shaft (d25 h6, z48 wheel seat)",
        [
            ("journal_wheel", 25.0, 20.0, "z48/z32 wheel seat, d25 = bore"),
            ("journal_bearing", 25.0, 15.0, "d25 h6 bearing seat for 6205 (25x52x15)"),
        ],
        [("keyway_wheel", 8.0)],
        "Output shaft for the 6:1 layout; the 4:1 variant uses the same shaft with z32.",
    ),
]


def _make_shaft(part_id: str, name: str, journals: list, keyways: list,
                note: str) -> PartDefinition:
    ports: List[Port] = []
    total_length = sum(j[2] for j in journals)

    def h6_lower(diameter_mm: float) -> float:
        if diameter_mm > 30.0:
            return -16e-6
        if diameter_mm > 18.0:
            return -13e-6
        if diameter_mm > 10.0:
            return -11e-6
        return -9e-6

    for port_id, diameter_mm, width_mm, purpose in journals:
        ports.append(Port(
            id=port_id,
            kind="shaft",
            gender="male",
            size=Tolerance(diameter_mm * MM, 0.0, h6_lower(diameter_mm)),
            attributes={"width_m": width_mm * MM},
            reference="h6 (ISO 286-2)",
            notes=purpose,
            frame=Frame(axis=(0.0, 0.0, 1.0)),
        ))
    for port_id, width_mm in keyways:
        ports.append(Port(
            id=port_id,
            kind="keyway",
            gender="female",
            size=Tolerance(width_mm * MM, 0.0,
                           -0.030e-3 if width_mm <= 6.0 else -0.036e-3),
            attributes={
                "height_m": (6.0 if width_mm <= 6.0 else 7.0) * MM,
                "keyway_depth_m": (3.5 if width_mm <= 6.0 else 4.0) * MM,
            },
            reference="DIN 6885-1 shaft seat N9",
            notes="shaft keyway; the hub depth is defined by the mating gear",
            frame=Frame(axis=(0.0, 1.0, 0.0)),
        ))
    return PartDefinition(
        part_id=part_id,
        name=name,
        category="shaft",
        standard="ISO 286-2:2010 (fits) + ISO 15:2017 (journal diameters)",
        revision="2026-12-07",
        source_key="ISO286-2-2010",
        parameters={"total_length_m": total_length * MM,
                    "journal_count": float(len(journals))},
        ports=ports,
        unsupported=["full stepped profile / fillets", "shoulders and bearing nut threads",
                     "material and heat treatment", "torsional deflection"],
        mass=None,
        notes=note,
    )


def build_catalogue() -> List[PartDefinition]:
    parts: List[PartDefinition] = []
    parts.extend(_make_bearing(row) for row in _BEARINGS)
    for socket_head, table in ((False, _HEX_BOLTS), (True, _SOCKET_HEAD)):
        for row in table:
            d = row[1]
            for length in _STANDARD_LENGTHS:
                if length <= d * 2.0:
                    continue
                parts.append(_make_fastener(row, length, socket_head))
    for row in _KEYS:
        b = row[2]
        for length in (20, 32, 40, 56):
            if length < b * 3.0 or length > b * 12.0:
                continue
            parts.append(_make_key(row, length))
    parts.extend(_make_chain(row) for row in _CHAINS)
    parts.extend(_make_gear(row) for row in _GEARS)
    parts.extend(_make_shaft(*row) for row in _SHAFTS)
    return parts


CATALOGUE: List[PartDefinition] = build_catalogue()
_BY_ID: Dict[str, PartDefinition] = {part.part_id: part for part in CATALOGUE}


def find_part(part_id: str) -> Optional[PartDefinition]:
    return _BY_ID.get(part_id)


def parts_by_category(category: str) -> List[PartDefinition]:
    return [part for part in CATALOGUE if not category or part.category == category]


def categories() -> List[str]:
    return sorted({part.category for part in CATALOGUE})


def validate_catalogue() -> List[str]:
    """Return issue strings; empty means every record is traceable and complete."""
    issues: List[str] = []
    for part in CATALOGUE:
        if part.source_key not in SOURCES:
            issues.append(f"{part.part_id}: E_PART_SOURCE_UNKNOWN")
        if not part.ports:
            issues.append(f"{part.part_id}: E_PART_NO_PORTS")
        if not part.unsupported:
            issues.append(f"{part.part_id}: E_PART_UNSUPPORTED_UNDECLARED")
        if part.mass is not None and part.mass.get("provenance") == "unavailable":
            issues.append(f"{part.part_id}: E_PART_MASS_UNLABELED")
    return issues


# ---------------------------------------------------------------------------
#  API payloads
# ---------------------------------------------------------------------------

def _tolerance_payload(tol: Tolerance) -> dict:
    return {
        "nominal": tol.nominal,
        "upper": tol.upper,
        "lower": tol.lower,
        "min": tol.min,
        "max": tol.max,
        "declared": tol.declared,
    }


def _frame_payload(frame: Frame) -> dict:
    return {"origin": list(frame.origin), "axis": list(frame.axis), "refDir": list(frame.ref_dir)}


def port_payload(port: Port) -> dict:
    return {
        "id": port.id,
        "kind": port.kind,
        "gender": port.gender,
        "frame": _frame_payload(port.frame),
        "size": _tolerance_payload(port.size),
        "count": port.count,
        "module": port.module,
        "pressureAngleRad": port.pressure_angle_rad,
        "helixAngleRad": port.helix_angle_rad,
        "attributes": dict(port.attributes),
        "reference": port.reference,
        "notes": port.notes,
    }


def part_payload(part: PartDefinition) -> dict:
    return {
        "partId": part.part_id,
        "name": part.name,
        "category": part.category,
        "standard": part.standard,
        "revision": part.revision,
        "sourceKey": part.source_key,
        "parameters": dict(part.parameters),
        "ports": [port_payload(port) for port in part.ports],
        "datums": [],
        "mass": part.mass,
        "unsupported": list(part.unsupported),
        "notes": part.notes,
    }


def catalogue_payload(category: str = "") -> dict:
    return {
        "schema": SCHEMA_VERSION,
        "unitSystem": "SI",
        "sources": [
            {
                "key": source.key,
                "title": source.title,
                "url": source.url,
                "checkedDate": source.checked_date,
                "notes": source.notes,
            }
            for source in SOURCES.values()
        ],
        "categories": categories(),
        "parts": [part_payload(part) for part in parts_by_category(category)],
    }
