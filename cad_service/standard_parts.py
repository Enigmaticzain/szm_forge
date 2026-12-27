"""
SZM Forge — CAD standard-parts library for the kernel service.

Goal: parametric, standards-referenced machine-design parts so the CAD
workbench can model *any* machine — fasteners, gears, shafts, bearings,
springs, chains, timing pulleys, structural profiles — as first-class
spec kinds that flow through the existing mass-properties / export /
section / interference / DXF routes.

Data sources (all free / open):
  - ISO 261 (metric preferred sizes & pitches), ISO 262, ISO 898-1
    (bolt classes / proof stresses), ISO 4014/4017 + DIN 931/933 (hex
    bolts), ISO 4032 / DIN 934 (hex nuts), DIN 125A (washers),
    ISO 4762 / DIN 912 (socket head cap screws), DIN 913/914 (set screws)
  - ISO 6885? no — DIN 6885-1 (parallel keys & shaft keyways)
  - ISO 15 (deep-groove ball bearing boundary dimensions, 68/69/60/62/63)
  - ISO 4361-ish involute spur geometry per AGMA 2001 / ISO 21771
    conventions (20 deg full-depth, ha* = 1, hf* = 1.25)
  - ISO 606 (roller chain pitches & roller diameters)
  - HTD/T/XL timing-belt systems (Gates/IBM standard course values;
    simplified tooth forms — layout & clash use, not production)
  - EN 10034 (IPE), EN 10056-1/-2 (HEA/HEB/UPN/angles), EN 10219/10210
    (RHS/SHS/CHS) nominal dimensions; section properties computed
    exactly from the polygon (no table lookup for I/A)
  - Generic T-slot extrusion practice (2020/3030/4040/4545)

Units: mm everywhere (MPa for stresses, N/mm for rates).

Run context: imported by cad_service.main; builders return trimesh meshes.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

import numpy as np
import trimesh
from fastapi import HTTPException
from pydantic import BaseModel, Field
from shapely.geometry import Polygon, Point
from shapely.validation import make_valid

# ---------------------------------------------------------------------------
# Standard dimension tables
# ---------------------------------------------------------------------------

# ISO 261 metric coarse pitches (mm); fine pitches appended per size
METRIC_PITCH = {
    "M2": 0.4, "M2.5": 0.45, "M3": 0.5, "M4": 0.7, "M5": 0.8, "M6": 1.0,
    "M8": 1.25, "M10": 1.5, "M12": 1.75, "M14": 2.0, "M16": 2.0, "M18": 2.5,
    "M20": 2.5, "M22": 2.5, "M24": 3.0, "M27": 3.0, "M30": 3.5, "M33": 3.5,
    "M36": 4.0, "M39": 4.0, "M42": 4.5, "M45": 4.5, "M48": 5.0,
    "M52": 5.0, "M56": 5.5, "M60": 5.5, "M64": 6.0,
}
FINE_PITCH = {
    "M8x1": (8.0, 1.0), "M10x1.25": (10.0, 1.25), "M10x1": (10.0, 1.0),
    "M12x1.5": (12.0, 1.5), "M12x1.25": (12.0, 1.25), "M14x1.5": (14.0, 1.5),
    "M16x1.5": (16.0, 1.5), "M18x1.5": (18.0, 1.5), "M20x1.5": (20.0, 1.5),
    "M20x1": (20.0, 1.0), "M22x1.5": (22.0, 1.5), "M24x2": (24.0, 2.0),
    "M24x1.5": (24.0, 1.5), "M27x2": (27.0, 2.0), "M30x2": (30.0, 2.0),
    "M30x1.5": (30.0, 1.5), "M33x2": (33.0, 2.0), "M36x2": (36.0, 2.0),
    "M36x1.5": (36.0, 1.5),
}
# UNC / UNF (inches): label -> (major dia mm, tpi)
IMPERIAL_THREAD = {
    "#6-32": (3.505, 32), "#8-32": (4.166, 32), "#10-24": (4.826, 24),
    "#10-32": (4.826, 32),
    "1/4-20": (6.350, 20), "1/4-28": (6.350, 28),
    "5/16-18": (7.938, 18), "3/8-16": (9.525, 16), "3/8-24": (9.525, 24),
    "7/16-14": (11.113, 14), "1/2-13": (12.700, 13), "1/2-20": (12.700, 20),
    "5/8-11": (15.875, 11), "5/8-18": (15.875, 18),
    "3/4-10": (19.050, 10), "3/4-16": (19.050, 16),
    "7/8-9": (22.225, 9), "1-8": (25.400, 8), "1-12": (25.400, 12),
    "1-14": (25.400, 14),
}

def thread_diameter_pitch(size: str) -> Tuple[float, float]:
    """Resolve a thread designation to (major dia mm, pitch mm)."""
    s = re.sub(r"\s+", "", size).replace("×", "x")
    m = re.fullmatch(r"M(\d+(?:\.\d+)?)(?:x(\d+(?:\.\d+)?))?", s, re.IGNORECASE)
    if m:
        d = float(m.group(1))
        if m.group(2):
            p = float(m.group(2))
        else:
            p = METRIC_PITCH.get(s.upper())
            if p is None:
                raise HTTPException(422, f"unknown thread size '{size}'")
        if not all(math.isfinite(x) and x > 0 for x in (d, p)):
            raise HTTPException(422, "thread diameter and pitch must be positive and finite")
        if m.group(2):
            coarse = METRIC_PITCH.get(f"M{d:g}")
            fine_ok = any(
                fine_d == d and fine_p == p
                for fine_d, fine_p in FINE_PITCH.values()
            )
            if p != coarse and not fine_ok:
                raise HTTPException(422, f"unsupported metric pitch {p:g} mm for M{d:g}")
        return d, p
    key = s.upper().replace(" ", "")
    if key in IMPERIAL_THREAD:
        d, tpi = IMPERIAL_THREAD[key]
        return d, 25.4 / tpi
    if key in FINE_PITCH:
        return FINE_PITCH[key]
    raise HTTPException(422, f"unknown thread size '{size}' (try 'M8', 'M10x1.25', '1/4-20')")


def thread_base_designation(size: str) -> str:
    """Head/table lookup key for a thread designation.

    Metric fine designations (M8x1) share the coarse head of their nominal
    diameter (M8); inch designations are used verbatim because the UNC and UNF
    head tables are keyed by the full designation.
    """
    s = re.sub(r"\s+", "", size.strip().upper()).replace("×", "X")
    if s.startswith("M"):
        return re.split(r"[xX]", s)[0]
    return s


# ASME B18.2.1 finished hex cap screws (inch series): thread designation ->
# (s across flats mm, k head height mm). Basic (nominal) values from Table 1;
# the same head geometry applies to UNC and UNF designations of one nominal
# diameter. Shared by the builder and the catalogue so an advertised inch
# hex-bolt designation always has a real head table entry.
HEX_BOLT_HEAD_IMPERIAL = {
    "1/4-20": (11.113, 4.140), "1/4-28": (11.113, 4.140),
    "5/16-18": (12.700, 5.359), "5/16-24": (12.700, 5.359),
    "3/8-16": (14.288, 6.172), "3/8-24": (14.288, 6.172),
    "7/16-14": (15.875, 7.391), "7/16-20": (15.875, 7.391),
    "1/2-13": (19.050, 8.204), "1/2-20": (19.050, 8.204),
    "5/8-11": (23.813, 10.236), "5/8-18": (23.813, 10.236),
    "3/4-10": (28.575, 12.268), "3/4-16": (28.575, 12.268),
    "7/8-9": (33.338, 14.300), "1-8": (38.100, 15.926), "1-12": (38.100, 15.926),
}
# ASME B18.2.2 finished hex nuts (inch): designation -> (s across flats, m)
HEX_NUT_IMPERIAL = {
    "1/4-20": (11.113, 5.556), "1/4-28": (11.113, 5.556),
    "5/16-18": (13.493, 6.985), "5/16-24": (13.493, 6.985),
    "3/8-16": (15.875, 8.255), "3/8-24": (15.875, 8.255),
    "7/16-14": (18.257, 9.525), "7/16-20": (18.257, 9.525),
    "1/2-13": (19.050, 11.113), "1/2-20": (19.050, 11.113),
    "5/8-11": (23.813, 13.492), "5/8-18": (23.813, 13.492),
    "3/4-10": (28.575, 16.663), "3/4-16": (28.575, 16.663),
}
# ANSI/ASME B18.22.1 Type A plain washers (inch):
# designation -> (d1 bore, d2 outer, s thickness) mm
WASHER_B18_22_1 = {
    "1/4-20": (7.14, 17.46, 1.65), "1/4-28": (7.14, 17.46, 1.65),
    "5/16-18": (8.73, 20.64, 1.65), "5/16-24": (8.73, 20.64, 1.65),
    "3/8-16": (10.31, 23.81, 2.06), "3/8-24": (10.31, 23.81, 2.06),
    "7/16-14": (11.91, 26.99, 2.06), "7/16-20": (11.91, 26.99, 2.06),
    "1/2-13": (13.49, 30.16, 2.77), "1/2-20": (13.49, 30.16, 2.77),
    "5/8-11": (16.66, 34.93, 2.77), "5/8-18": (16.66, 34.93, 2.77),
    "3/4-10": (20.64, 41.28, 3.68), "3/4-16": (20.64, 41.28, 3.68),
}
# ANSI/ASME B18.3 socket head cap screws, inch (basic): (dk, k, socket s) mm
SHCS_IMPERIAL = {
    "1/4-20": (9.525, 6.35, 4.763), "5/16-18": (11.113, 7.938, 5.556),
    "3/8-16": (14.288, 9.525, 6.35), "7/16-14": (15.875, 11.113, 7.938),
    "1/2-13": (19.050, 12.700, 9.525),
}

# ISO 4017 / DIN 933 hex bolt heads: size -> (s across flats, k head height)
HEX_BOLT_HEAD = {
    "M3": (5.5, 2.4), "M4": (7.0, 2.8), "M5": (8.0, 3.5), "M6": (10.0, 4.0),
    "M8": (13.0, 5.3), "M10": (16.0, 6.4), "M12": (18.0, 7.5), "M14": (21.0, 8.8),
    "M16": (24.0, 10.0), "M18": (27.0, 11.5), "M20": (30.0, 12.5),
    "M22": (32.0, 14.0), "M24": (36.0, 15.0), "M27": (41.0, 17.0),
    "M30": (46.0, 19.0), "M33": (50.0, 21.0), "M36": (55.0, 23.0),
}
# ISO 4032 / DIN 934 hex nuts: size -> (s, m) — typical values
HEX_NUT = {
    "M3": (5.5, 2.4), "M4": (7.0, 3.2), "M5": (8.0, 4.7), "M6": (10.0, 5.2),
    "M8": (13.0, 6.5), "M10": (16.0, 8.4), "M12": (18.0, 10.8), "M14": (21.0, 12.8),
    "M16": (24.0, 14.8), "M18": (27.0, 15.8), "M20": (30.0, 16.4),
    "M22": (32.0, 19.4), "M24": (36.0, 21.5), "M27": (41.0, 23.8),
    "M30": (46.0, 25.6), "M33": (50.0, 28.7), "M36": (55.0, 31.0),
}
# DIN 125A washers: size -> (d1 bore, d2 outer, s thickness)
WASHER_125A = {
    "M3": (3.2, 7.0, 0.5), "M4": (4.3, 9.0, 0.8), "M5": (5.3, 10.0, 1.0),
    "M6": (6.4, 12.0, 1.6), "M8": (8.4, 16.0, 1.6), "M10": (10.5, 20.0, 2.0),
    "M12": (13.0, 24.0, 2.5), "M14": (15.0, 28.0, 2.5), "M16": (17.0, 30.0, 3.0),
    "M18": (19.0, 34.0, 3.0), "M20": (21.0, 37.0, 3.0), "M22": (23.0, 39.0, 3.0),
    "M24": (26.0, 44.0, 4.0), "M27": (30.0, 50.0, 4.0), "M30": (33.0, 56.0, 4.0),
    "M36": (39.0, 66.0, 5.0),
}
# ISO 4762 socket head cap screws: size -> (dk head dia, k head height, socket s)
SHCS = {
    "M3": (5.5, 3.0, 2.5), "M4": (7.0, 4.0, 3.0), "M5": (8.5, 5.0, 4.0),
    "M6": (10.0, 6.0, 5.0), "M8": (13.0, 8.0, 6.0), "M10": (16.0, 10.0, 8.0),
    "M12": (18.0, 12.0, 10.0), "M14": (21.0, 14.0, 12.0), "M16": (24.0, 16.0, 14.0),
    "M18": (27.0, 18.0, 14.0), "M20": (30.0, 20.0, 17.0), "M24": (36.0, 24.0, 19.0),
}
# ISO 898-1: property class -> (min UTS MPa, proof stress MPa)
BOLT_CLASS = {
    "4.6": (400.0, 225.0), "5.8": (500.0, 380.0), "8.8": (800.0, 600.0),
    "10.9": (1000.0, 830.0), "12.9": (1200.0, 970.0),
}
# DIN 6885-1 parallel keys: shaft d range -> (key b x h, shaft depth t1)
KEY_DIN6885 = [
    ((6, 8), (2, 2, 1.2)), ((8, 10), (3, 3, 1.8)), ((10, 12), (4, 4, 2.5)),
    ((12, 17), (5, 5, 3.0)), ((17, 22), (6, 6, 3.5)), ((22, 30), (8, 7, 4.0)),
    ((30, 38), (10, 8, 5.0)), ((38, 44), (12, 8, 5.0)), ((44, 50), (14, 9, 5.5)),
    ((50, 58), (16, 10, 6.0)), ((58, 65), (18, 11, 7.0)), ((65, 75), (20, 12, 7.5)),
    ((75, 85), (22, 14, 9.0)), ((85, 95), (25, 14, 9.0)), ((95, 110), (28, 16, 10.0)),
]

def key_for_shaft(d: float) -> Tuple[float, float, float]:
    for (lo, hi), vals in KEY_DIN6885:
        if lo <= d < hi or (d == hi and hi == 110):
            return vals
    if d < 6:
        return (2, 2, 1.2)
    raise HTTPException(422, f"no DIN 6885 key for shaft d={d} mm (6..110 supported)")


# ISO 15 deep-groove ball bearings: designation -> (bore d, OD D, width B)
BEARINGS = {
    "6800": (10, 19, 5), "6801": (12, 21, 5), "6802": (15, 24, 5),
    "6803": (17, 26, 5), "6804": (20, 32, 7), "6805": (25, 37, 7),
    "6806": (30, 42, 7), "6807": (35, 47, 7), "6808": (40, 52, 7),
    "6809": (45, 58, 7), "6810": (50, 65, 7), "6811": (55, 72, 8),
    "6812": (60, 78, 10), "6813": (65, 85, 10),
    "6900": (10, 22, 6), "6901": (12, 24, 6), "6902": (15, 28, 7),
    "6903": (17, 30, 7), "6904": (20, 37, 9), "6905": (25, 42, 9),
    "6906": (30, 47, 9), "6907": (35, 55, 10), "6908": (40, 62, 12),
    "6909": (45, 68, 13), "6910": (50, 72, 12),
    "6000": (10, 26, 8), "6001": (12, 28, 8), "6002": (15, 32, 9),
    "6003": (17, 35, 10), "6004": (20, 42, 12), "6005": (25, 47, 12),
    "6006": (30, 55, 13), "6007": (35, 62, 14), "6008": (40, 68, 15),
    "6009": (45, 75, 16), "6010": (50, 80, 16),
    "6200": (10, 30, 9), "6201": (12, 32, 10), "6202": (15, 35, 11),
    "6203": (17, 40, 12), "6204": (20, 47, 14), "6205": (25, 52, 15),
    "6206": (30, 62, 16), "6207": (35, 72, 17), "6208": (40, 80, 18),
    "6209": (45, 85, 19), "6210": (50, 90, 20), "6211": (55, 100, 21),
    "6212": (60, 110, 22),
    "6300": (10, 35, 11), "6301": (12, 37, 12), "6302": (15, 42, 13),
    "6303": (17, 47, 14), "6304": (20, 52, 15), "6305": (25, 62, 17),
    "6306": (30, 72, 19), "6307": (35, 80, 21), "6308": (40, 90, 23),
    "6309": (45, 100, 25), "6310": (50, 110, 27),
}

# ISO 606 roller chain: code -> (pitch p, roller dia dr)
CHAIN = {
    "#25": (7.938, 3.96), "#35": (9.525, 5.64), "#40": (12.700, 7.92),
    "#50": (15.875, 10.16), "#60": (19.050, 11.91), "#80": (25.400, 15.88),
    "#100": (31.750, 19.05),
}

# Timing pulley systems: (pitch mm, pitch-line-differential mm, groove depth mm,
# groove shape). PLD per belt-maker courses; depths typical catalog values.
TIMING = {
    "HTD-3M": (3.0, 0.251, 1.29, "round"),
    "HTD-5M": (5.0, 0.571, 2.06, "round"),
    "HTD-8M": (8.0, 0.686, 3.36, "round"),
    "T5": (5.0, 0.168, 1.19, "trapezoid"),
    "T10": (10.0, 0.93, 2.5, "trapezoid"),
    "AT10": (10.0, 0.93, 2.5, "trapezoid"),
    "XL": (5.08, 0.254, 1.4, "trapezoid"),
    "L": (9.525, 0.254, 1.5, "trapezoid"),
    "H": (22.225, 0.635, 2.5, "trapezoid"),
}

# Structural sections (h, b, tw, tf, r) — EN 10034 / EN 10056 nominal
IPE = {
    100: (100, 55, 4.1, 5.7, 7), 120: (120, 64, 4.4, 6.3, 7),
    140: (140, 73, 4.7, 6.9, 7), 160: (160, 82, 5.0, 7.4, 9),
    180: (180, 91, 5.3, 8.0, 9), 200: (200, 100, 5.6, 8.5, 10),
    220: (220, 110, 5.9, 9.2, 10), 240: (240, 120, 6.2, 9.8, 10),
    270: (270, 135, 6.6, 10.2, 12.5), 300: (300, 150, 7.1, 10.7, 12.5),
    330: (330, 160, 7.5, 11.5, 13.5), 360: (360, 170, 8.0, 12.7, 13.5),
    400: (400, 180, 8.6, 13.5, 16.5), 450: (450, 190, 9.4, 14.6, 18),
    500: (500, 200, 10.2, 16.0, 21), 550: (550, 210, 11.1, 17.2, 24),
    600: (600, 220, 12.0, 19.0, 24),
}
HEA = {
    100: (96, 100, 5.0, 8.0, 12), 120: (114, 120, 5.0, 8.0, 12),
    140: (133, 140, 5.5, 8.5, 12), 160: (152, 160, 6.0, 9.0, 15),
    180: (171, 180, 6.0, 9.5, 15), 200: (190, 200, 6.5, 10.0, 15),
    220: (212, 220, 7.0, 11.0, 18), 240: (232, 240, 7.5, 12.0, 18),
    260: (252, 260, 8.0, 12.5, 18), 280: (272, 280, 8.5, 13.0, 18),
    300: (290, 300, 9.0, 14.0, 19),
}
HEB = {
    100: (100, 100, 6.0, 10.0, 12), 120: (120, 120, 6.0, 11.0, 15),
    140: (140, 140, 7.0, 12.0, 15), 160: (160, 160, 8.0, 13.0, 15),
    180: (180, 180, 8.5, 14.0, 18), 200: (200, 200, 9.0, 15.0, 18),
    220: (220, 220, 9.5, 16.0, 18), 240: (240, 240, 10.0, 17.0, 21),
    260: (260, 260, 10.0, 17.5, 24), 280: (270, 280, 10.5, 18.0, 24),
    300: (300, 300, 11.0, 19.0, 27),
}
UPN = {  # (h, b, tw, tf, r)
    80: (80, 45, 5.2, 8.0, 9), 100: (100, 50, 6.0, 8.5, 10),
    120: (120, 55, 6.5, 9.5, 11), 140: (140, 60, 7.0, 10.5, 12),
    160: (160, 65, 7.5, 11.5, 13), 180: (180, 70, 8.0, 12.5, 14),
    200: (200, 75, 8.5, 13.5, 15), 250: (250, 90, 10.0, 16.0, 16),
    300: (300, 100, 11.0, 19.0, 16),
}
ANGLES = {30: 3.0, 40: 4.0, 50: 5.0, 60: 6.0, 70: 7.0, 80: 8.0,
          90: 9.0, 100: 10.0, 120: 12.0, 150: 15.0}  # equal-leg L: leg -> t
SHS = [(20, 2.0), (25, 2.5), (30, 3.0), (40, 4.0), (50, 4.0), (60, 5.0),
       (80, 5.0), (100, 6.0), (120, 6.0), (150, 8.0), (200, 8.0), (250, 10.0)]
RHS = [(80, 40, 4.0), (100, 50, 5.0), (120, 60, 5.0), (120, 80, 6.0),
       (150, 100, 6.0), (160, 80, 6.0), (200, 100, 6.0), (200, 150, 8.0)]
CHS = [(21.3, 2.6), (26.9, 2.6), (33.7, 3.2), (42.4, 3.2), (48.3, 3.6),
       (60.3, 4.0), (76.1, 4.5), (88.9, 5.0), (114.3, 6.3), (139.7, 6.3),
       (168.3, 8.0), (219.1, 8.0), (273.0, 10.0)]

T_SLOT = {2020: 6.0, 3030: 8.0, 4040: 10.0, 4545: 12.0}  # nominal slot width


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def _clean_poly(pts: List[Tuple[float, float]]) -> Polygon:
    """Dedupe consecutive duplicates, build a valid polygon (largest part)."""
    out: List[Tuple[float, float]] = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-7:
            out.append((float(p[0]), float(p[1])))
    if len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= 1e-7:
        out.pop()
    if len(out) < 3:
        raise HTTPException(422, "degenerate polygon (< 3 distinct points)")
    poly = Polygon(out)
    if not poly.is_valid:
        poly = make_valid(poly)
    if poly.geom_type == "MultiPolygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    return poly


def _bore_hole(bore: float, rim_radius: float, what: str) -> Polygon:
    """Circular bore for a rim of radius `rim_radius`, with an explicit refusal.

    A bore that reaches the rim (tooling or a mistyped value) leaves no closed
    cross-section; without this guard shapely silently returns a multipart
    polygon and the failure surfaces later as 'extrude error: Vertices must be
    (n,2)', which tells the operator nothing actionable.
    """
    if bore <= 0:
        raise HTTPException(422, f"{what} bore must be > 0")
    if rim_radius <= 0 or bore / 2.0 >= rim_radius:
        raise HTTPException(
            422,
            f"{what} bore {bore:g} mm does not fit: it must be smaller than "
            f"2 x the rim radius ({2 * rim_radius:g} mm); reduce the bore or "
            "increase the module/teeth",
        )
    return Point(0, 0).buffer(bore / 2.0, resolution=48)


def _extrude(poly: Polygon, height: float) -> trimesh.Trimesh:
    if height <= 0:
        raise HTTPException(422, "extrude height must be > 0")
    try:
        return trimesh.creation.extrude_polygon(poly, float(height))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"extrude error: {exc}") from exc


def _hex_prism(across_flats: float, height: float, z0: float = 0.0) -> trimesh.Trimesh:
    r = across_flats / math.sqrt(3.0)  # circumradius from across-flats
    pts = [(r * math.cos(math.pi / 6 + k * math.pi / 3),
            r * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]
    m = _extrude(_clean_poly(pts), height)
    m.apply_translation([0, 0, z0])
    return m


def _union(meshes: List[trimesh.Trimesh]) -> trimesh.Trimesh:
    meshes = [m for m in meshes if m is not None and len(m.faces)]
    if not meshes:
        raise HTTPException(422, "nothing to fuse")
    if len(meshes) == 1:
        return meshes[0]
    try:
        return trimesh.boolean.union(meshes, engine="manifold")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"fuse error: {exc}") from exc


def _cut(base: trimesh.Trimesh, tool: trimesh.Trimesh) -> trimesh.Trimesh:
    try:
        return trimesh.boolean.difference([base, tool], engine="manifold")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"cut error: {exc}") from exc


def _intersect(a: trimesh.Trimesh, b: trimesh.Trimesh) -> trimesh.Trimesh:
    try:
        return trimesh.boolean.intersection([a, b], engine="manifold")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"intersect error: {exc}") from exc


def _helix_phase_sign(left_hand: bool) -> float:
    """Angular sign convention shared by _helical_sweep and axial section sampling.

    Both hands advance in +Z by `pitch` per full turn. Right-hand sweeps +theta
    (CCW viewed from +Z); left-hand sweeps -theta (CW viewed from +Z).
    """
    return -1.0 if left_hand else 1.0


def _helix_turn_center_z(turn_index: int, pitch: float, angle_deg: float, left_hand: bool) -> float:
    """Axial center Z (mm) where turn `turn_index` crosses radial azimuth `angle_deg`."""
    return (turn_index + _helix_phase_sign(left_hand) * (angle_deg / 360.0)) * pitch


def _helical_sweep(profile: np.ndarray, pitch: float, length: float,
                   spt: int = 16, left_hand: bool = False) -> trimesh.Trimesh:
    """Sweep a closed (r, z) profile along a helix of the given pitch/length."""
    profile = np.asarray(profile, dtype=float)
    if pitch <= 0 or length <= 0:
        raise HTTPException(422, "pitch and length must be > 0")
    turns = length / pitch
    n_steps = max(int(math.ceil(turns * spt)), 12)
    n = len(profile)
    theta = np.linspace(0.0, turns * 2.0 * math.pi, n_steps + 1)
    # At n_steps endpoints the angular sweep spans exactly length/pitch turns,
    # so this advances to the requested positive-Z length for either hand.
    zc = theta / (2.0 * math.pi) * pitch
    theta = theta * _helix_phase_sign(left_hand)  # Reverse winding while advancing toward +Z.
    verts: List[List[float]] = []
    for i in range(n_steps + 1):
        c, s = math.cos(theta[i]), math.sin(theta[i])
        for pr, pz in profile:
            verts.append([pr * c, pr * s, zc[i] + pz])
    faces: List[List[int]] = []
    for i in range(n_steps):
        for j in range(n):
            j2 = (j + 1) % n
            a = i * n + j
            b = i * n + j2
            c2 = (i + 1) * n + j2
            d = (i + 1) * n + j
            faces.append([a, b, c2])
            faces.append([a, c2, d])
    # end caps: fan from a centroid vertex per end ring
    base = len(verts)
    c0 = profile.mean(axis=0)
    verts.append([c0[0], 0.0, c0[1]])
    verts.append([c0[0] * math.cos(theta[-1]), c0[0] * math.sin(theta[-1]), zc[-1] + c0[1]])
    for j in range(n):
        j2 = (j + 1) % n
        faces.append([base, j2, j])
        faces.append([base + 1, n_steps * n + j, n_steps * n + j2])
    mesh = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
    trimesh.repair.fix_normals(mesh)
    return mesh


PROFILE_ANGLE_DEG = {"iso": 60.0, "trapezoidal": 30.0, "acme": 29.0}
NUT_DISPLAY_CLEARANCE_MM = 0.08  # radial mesh allowance, not a fit tolerance
ThreadDisplay = Literal["helical", "simplified"]
THREAD_SECTION_SCHEMA = "szm.thread-axial-section/1"
THREAD_SECTION_ANGLES_DEG: Tuple[float, ...] = (0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0)
_CQ_WAREHOUSE_ISO_REF: Dict[str, Any] = {
    "project": "cq_warehouse",
    "symbol": "IsoThread",
    "revision": "a57bb7a24762d367d66369f280a24c38a64e73dd",
    "license": "Apache-2.0",
    "basis": (
        "ISO 68-1 basic external profile: H = P/(2*tan(30 deg)), "
        "d1 = d - 2*(5/8)*H, apex_width = P/8, root_width = 3*P/4"
    ),
    "reference_only": True,
}


def _thread_profile(kind: str, d: float, p: float) -> Tuple[np.ndarray, float, float]:
    """Axial cross-section (r, z) of one thread turn. Returns (profile, r_maj, r_min)."""
    r_maj = d / 2.0
    if kind == "iso":  # 60 deg V, ISO 68 truncated
        h = 0.6134 * p
        r_min = r_maj - h
        crest_half = p / 16.0                      # crest flat ~ p/8
        root_half = crest_half + h * math.tan(math.radians(PROFILE_ANGLE_DEG["iso"] / 2))
        root_half = min(root_half, p * 0.48)
    elif kind == "trapezoidal":  # Tr, 30 deg included (ISO 2901/2904)
        h = 0.5 * p + 0.25
        r_min = r_maj - h
        crest_half = p / 4.0
        root_half = min(crest_half + h * math.tan(math.radians(PROFILE_ANGLE_DEG["trapezoidal"] / 2)), p * 0.48)
    elif kind == "acme":  # 29 deg included
        h = 0.5 * p
        r_min = r_maj - h
        crest_half = p * 0.371 / 2.0 * 0.5 * 2  # ~0.371p crest
        crest_half = p * 0.1855
        root_half = min(crest_half + h * math.tan(math.radians(PROFILE_ANGLE_DEG["acme"] / 2)), p * 0.48)
    else:
        raise HTTPException(422, f"unknown thread profile '{kind}'")
    if r_min <= 0.2:
        raise HTTPException(422, f"thread d={d} pitch={p} degenerate")
    profile = np.array([
        [r_min, -root_half], [r_maj, -crest_half],
        [r_maj, crest_half], [r_min, root_half],
    ])
    return profile, r_maj, r_min


def _thread_from_dp(d: float, p: float, length: float, profile_kind: str = "iso",
                    left_hand: bool = False, spt: int = 16,
                    clearance: float = 0.0, display: ThreadDisplay = "helical") -> trimesh.Trimesh:
    """Display proxy from explicit (major diameter, pitch); never a tolerance model."""
    if (not all(math.isfinite(x) and x > 0 for x in (d, p, length))
            or length / p > 2000):
        raise HTTPException(422, "positive finite thread dimensions and at most 2000 turns required")
    prof, r_maj, r_min = _thread_profile(profile_kind, d + 2 * clearance, p)
    if display == "simplified":
        # Nominal outer envelope for a male part; smooth minor bore for a nut.
        return _axial_cylinder(r_min if clearance else r_maj, length)
    # Embed the ridge at the root so the swept flats overlap the faceted core.
    prof[[0, 3], 0] -= max(0.01, r_min * 0.003)
    ridge = _helical_sweep(prof, p, length + 2 * p, spt=spt, left_hand=left_hand)
    ridge.apply_translation([0, 0, -p])
    core = _axial_cylinder(r_min, length)
    # Stagger facet seams to avoid near-coincident vertices at sweep stations.
    core.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 97, [0, 0, 1]))
    solid = _union([core, ridge])
    return _intersect(solid, _axial_cylinder(r_maj + 0.5, length, sections=96))


def _axial_cylinder(radius: float, length: float, z0: float = 0.0, sections: int = 64):
    mesh = trimesh.creation.cylinder(radius=radius, height=length, sections=sections)
    mesh.apply_translation([0, 0, z0 + length / 2.0])
    return mesh


def _clip_axial_polyline(
    points: Sequence[Tuple[float, float]],
    z_min: float,
    z_max: float,
    r_sign: float,
) -> List[List[float]]:
    """Clip an ordered (z, r) half-profile polyline to [z_min, z_max] and sign r."""
    out: List[Tuple[float, float]] = []

    def _emit(zv: float, rv: float) -> None:
        if out and abs(zv - out[-1][0]) < 1e-12 and abs(rv - out[-1][1]) < 1e-12:
            return
        out.append((zv, rv))

    for idx in range(len(points) - 1):
        z0, r0 = points[idx]
        z1, r1 = points[idx + 1]
        if (z0 < z_min and z1 < z_min) or (z0 > z_max and z1 > z_max):
            continue
        t0, t1 = 0.0, 1.0
        dz = z1 - z0
        if abs(dz) > 1e-15:
            if z0 < z_min:
                t0 = max(t0, (z_min - z0) / dz)
            elif z0 > z_max:
                t0 = max(t0, (z_max - z0) / dz)
            if z1 < z_min:
                t1 = min(t1, (z_min - z0) / dz)
            elif z1 > z_max:
                t1 = min(t1, (z_max - z0) / dz)
        if t1 < t0 - 1e-12:
            continue
        t0 = min(max(t0, 0.0), 1.0)
        t1 = min(max(t1, 0.0), 1.0)
        _emit(z0 + t0 * dz, r0 + t0 * (r1 - r0))
        _emit(z0 + t1 * dz, r0 + t1 * (r1 - r0))

    return [[round(zv, 6), round(r_sign * rv, 6)] for zv, rv in out]


def _extract_complete_crests(
    half_pts: Sequence[Sequence[float]],
    r_max: float,
    r_min: float,
) -> List[Tuple[float, float, float, float, float, float]]:
    """Return complete interior teeth (z_a, r_a, z_b, z_c, z_d, r_d) from unsigned-r samples."""
    depth = r_max - r_min
    if depth <= 1e-6 or len(half_pts) < 4:
        return []
    tol = max(1e-4, depth * 1e-4)
    teeth: List[Tuple[float, float, float, float, float, float]] = []
    n = len(half_pts)
    for i in range(1, n - 2):
        zb, rb = half_pts[i]
        zc, rc = half_pts[i + 1]
        if rb >= r_max - tol and rc >= r_max - tol and zc > zb + 1e-6:
            za, ra = half_pts[i - 1]
            zd, rd = half_pts[i + 2]
            if ra <= r_min + tol and rd <= r_min + tol:
                teeth.append((za, ra, zb, zc, zd, rd))
    return teeth


def _measure_axial_slice(
    upper_mm: Sequence[Sequence[float]],
    lower_mm: Sequence[Sequence[float]],
    z_min: float,
    z_max: float,
) -> Dict[str, Any]:
    """Measure pitch, diameters, flank angle, and crests directly from sampled slice vertices."""
    if not upper_mm or not lower_mm:
        return {
            "major_diameter_mm": None,
            "minor_diameter_mm": None,
            "thread_depth_mm": None,
            "pitch_mm": None,
            "profile_angle_deg": None,
            "crest_width_mm": None,
            "root_width_mm": None,
            "crest_count": 0,
            "crest_z_mm": [],
            "crest_spacings_mm": [],
            "opposite_crest_z_mm": [],
            "opposite_side_offset_mm": None,
        }
    upper_r = [pt[1] for pt in upper_mm]
    lower_abs = [[pt[0], abs(pt[1])] for pt in lower_mm]
    lower_r = [pt[1] for pt in lower_abs]
    r_max = max(max(upper_r), max(lower_r))
    r_min = min(min(upper_r), min(lower_r))
    depth = r_max - r_min

    # Smooth envelope (no helical tooth relief)
    if depth <= 1e-6:
        return {
            "major_diameter_mm": round(2.0 * r_max, 6),
            "minor_diameter_mm": None,
            "thread_depth_mm": 0.0,
            "pitch_mm": None,
            "profile_angle_deg": None,
            "crest_width_mm": None,
            "root_width_mm": None,
            "crest_count": 0,
            "crest_z_mm": [],
            "crest_spacings_mm": [],
            "opposite_crest_z_mm": [],
            "opposite_side_offset_mm": None,
        }

    tol = max(1e-4, depth * 1e-4)
    upper_teeth = _extract_complete_crests(upper_mm, r_max, r_min)
    lower_teeth = _extract_complete_crests(lower_abs, r_max, r_min)

    # Fallback: include crest flats whose flanks are not clipped even if one root touches window edge
    if not upper_teeth:
        for i in range(1, len(upper_mm) - 2):
            zb, rb = upper_mm[i]
            zc, rc = upper_mm[i + 1]
            if rb >= r_max - tol and rc >= r_max - tol and zc > zb + 1e-6:
                za, ra = upper_mm[i - 1]
                zd, rd = upper_mm[i + 2]
                if ra < rb - tol and rd < rc - tol:
                    upper_teeth.append((za, ra, zb, zc, zd, rd))

    crest_z = [0.5 * (t[2] + t[3]) for t in upper_teeth]
    opp_crest_z = [0.5 * (t[2] + t[3]) for t in lower_teeth]
    spacings = [crest_z[i + 1] - crest_z[i] for i in range(len(crest_z) - 1)]
    pitch_meas = sum(spacings) / len(spacings) if spacings else None

    angles: List[float] = []
    crest_widths: List[float] = []
    root_widths: List[float] = []
    for za, ra, zb, zc, zd, rd in upper_teeth:
        crest_widths.append(zc - zb)
        dr_l = r_max - ra
        dr_r = r_max - rd
        if dr_l > 1e-6 and dr_r > 1e-6:
            a_l = math.degrees(math.atan2(abs(zb - za), dr_l))
            a_r = math.degrees(math.atan2(abs(zd - zc), dr_r))
            angles.append(a_l + a_r)
        if ra <= r_min + tol and rd <= r_min + tol:
            root_widths.append(zd - za)

    opp_offset: Optional[float] = None
    if crest_z and opp_crest_z:
        c_mid = crest_z[len(crest_z) // 2]
        nearest = min(opp_crest_z, key=lambda co: (abs(co - c_mid), co))
        opp_offset = nearest - c_mid

    has_interior_root = any(
        z_min - 1e-6 <= pt[0] <= z_max + 1e-6 and pt[1] <= r_min + tol
        for pt in list(upper_mm) + lower_abs
    )
    return {
        "major_diameter_mm": round(2.0 * r_max, 6),
        "minor_diameter_mm": round(2.0 * r_min, 6) if has_interior_root else None,
        "thread_depth_mm": round(depth, 6),
        "pitch_mm": round(pitch_meas, 6) if pitch_meas is not None else None,
        "profile_angle_deg": round(sum(angles) / len(angles), 6) if angles else None,
        "crest_width_mm": round(sum(crest_widths) / len(crest_widths), 6) if crest_widths else None,
        "root_width_mm": round(sum(root_widths) / len(root_widths), 6) if root_widths else None,
        "crest_count": len(crest_z),
        "crest_z_mm": [round(z, 6) for z in crest_z],
        "crest_spacings_mm": [round(s, 6) for s in spacings],
        "opposite_crest_z_mm": [round(z, 6) for z in opp_crest_z],
        "opposite_side_offset_mm": round(opp_offset, 6) if opp_offset is not None else None,
    }


def _signed_crest_shift(
    ref_crests: Sequence[float],
    cur_crests: Sequence[float],
    tie_sign: float,
) -> Optional[float]:
    """Nearest signed axial crest shift from ref_crests to cur_crests (mm)."""
    if not ref_crests or not cur_crests:
        return None
    c0 = ref_crests[len(ref_crests) // 2]
    deltas = [c - c0 for c in cur_crests]
    best = min(deltas, key=lambda d: (round(abs(d), 9), -d * tie_sign))
    return round(best, 6)


def _measure_mesh_axial_check(
    mesh: trimesh.Trimesh,
    pitch: float,
    r_maj: float,
    r_min: float,
    z_min: float,
    z_max: float,
    threaded_len: float,
    spt: int,
    left_hand: bool,
) -> Optional[Dict[str, Any]]:
    """Cross-check axial section directly against trimesh.intersections.mesh_plane (no scipy)."""
    depth = max(r_maj - r_min, 1e-4)

    scan_lo = max(0.0, z_min - 0.6 * pitch)
    scan_hi = min(threaded_len, z_max + 0.6 * pitch)

    def _slice_crests(phi_deg: float) -> Optional[Tuple[float, float, List[float]]]:
        phi = math.radians(phi_deg)
        u = np.array([math.cos(phi), math.sin(phi), 0.0])
        n = np.array([-math.sin(phi), math.cos(phi), 0.0])
        segs = trimesh.intersections.mesh_plane(mesh, plane_normal=n, plane_origin=[0.0, 0.0, 0.0])
        if segs is None or len(segs) == 0:
            return None
        p0 = segs[:, 0, :]
        p1 = segs[:, 1, :]
        r0 = p0 @ u
        r1 = p1 @ u
        z0 = p0[:, 2]
        z1 = p1[:, 2]
        in_win = (
            (np.maximum(r0, r1) > r_min * 0.5)
            & (np.minimum(z0, z1) >= scan_lo - 1e-4)
            & (np.maximum(z0, z1) <= scan_hi + 1e-4)
        )
        if not np.any(in_win):
            return None
        r_vals = np.concatenate([r0[in_win], r1[in_win]])
        r_vals_pos = r_vals[(r_vals > r_min * 0.5) & (r_vals <= r_maj + 0.1 * depth)]
        if len(r_vals_pos) == 0:
            return None
        r_obs_max = float(r_vals_pos.max())
        r_obs_min = float(r_vals_pos.min())
        # Collect segments lying along the crest plateau to avoid splitting wide flat crests
        thresh = r_obs_max - 0.08 * depth
        crest_mask = in_win & (r0 >= thresh) & (r1 >= thresh) & (r0 <= r_maj + 0.1 * depth)
        intervals: List[Tuple[float, float]] = []
        for a, b in zip(z0[crest_mask], z1[crest_mask]):
            lo, hi = (float(a), float(b)) if a <= b else (float(b), float(a))
            if hi - lo >= max(1e-5, pitch * 0.01):
                intervals.append((lo, hi))
        if not intervals:
            return r_obs_max, r_obs_min, []
        intervals.sort()
        merged: List[List[float]] = [[intervals[0][0], intervals[0][1]]]
        for lo, hi in intervals[1:]:
            if lo <= merged[-1][1] + pitch * 0.08:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        # Keep only complete interior crest plateaus inside [z_min, z_max]
        inner = [
            (lo, hi)
            for lo, hi in merged
            if lo > z_min + pitch * 0.05 and hi < z_max - pitch * 0.05
        ]
        if not inner:
            return r_obs_max, r_obs_min, []
        max_w = max(hi - lo for lo, hi in inner)
        centers = [0.5 * (lo + hi) for lo, hi in inner if (hi - lo) >= 0.4 * max_w]
        return r_obs_max, r_obs_min, centers

    s0 = _slice_crests(0.0)
    s90 = _slice_crests(90.0)
    if s0 is None:
        return None
    r_obs_max, r_obs_min, c0 = s0
    spacings = [c0[i + 1] - c0[i] for i in range(len(c0) - 1)]
    shift_0_90 = (
        _signed_crest_shift(c0, s90[2], _helix_phase_sign(left_hand))
        if s90 is not None else None
    )
    return {
        "method": "trimesh.intersections.mesh_plane",
        "angles_deg": [0.0, 90.0],
        "spt": spt,
        "major_diameter_mm": round(2.0 * r_obs_max, 6),
        "minor_diameter_mm": round(2.0 * r_obs_min, 6),
        "pitch_mm": round(sum(spacings) / len(spacings), 6) if spacings else None,
        "crest_z_0deg_mm": [round(z, 6) for z in c0],
        "shift_0_to_90_mm": shift_0_90,
        "note": (
            "Measured directly on the triangulated display mesh; slight diameter differences "
            "vs the generator profile reflect spt helical chord faceting and the 64-gon core."
        ),
    }


def thread_axial_section(
    size: str,
    length: float,
    *,
    threaded_length: Optional[float] = None,
    profile_kind: str = "iso",
    left_hand: bool = False,
    starts: int = 1,
    clearance: float = 0.0,
    display: str = "helical",
    spt: int = 16,
    angles_deg: Sequence[float] = THREAD_SECTION_ANGLES_DEG,
    angle_deg: Optional[float] = None,
    max_pitches: float = 5.0,
    mesh: Optional[trimesh.Trimesh] = None,
    part_label: Optional[str] = None,
) -> Dict[str, Any]:
    """Derive a dimensioned axial section strictly from _thread_profile and _helix_phase_sign.

    Nominal inputs and measured slice values are kept separate. Represents simplified
    geometry only (no tolerance class, fit verification, root fillet, or load rating).
    """
    if starts != 1:
        raise HTTPException(422, "only single-start (starts=1) threads are supported")
    if profile_kind not in PROFILE_ANGLE_DEG:
        raise HTTPException(422, f"unknown thread profile '{profile_kind}'")
    if display not in ("helical", "simplified"):
        raise HTTPException(422, f"unknown thread display '{display}'")
    if not (math.isfinite(length) and length > 0):
        raise HTTPException(422, "thread length must be positive and finite")
    if not (math.isfinite(clearance) and clearance >= 0):
        raise HTTPException(422, "thread clearance must be non-negative and finite")
    t_len = float(length if threaded_length is None else threaded_length)
    if not (math.isfinite(t_len) and 0 < t_len <= length + 1e-9):
        raise HTTPException(422, "threaded_length must be within (0, length]")
    if not (math.isfinite(max_pitches) and max_pitches >= 1.0):
        raise HTTPException(422, "max_pitches must be >= 1")

    req_angles = [float(angle_deg)] if angle_deg is not None else [float(a) for a in angles_deg]
    if not req_angles or any(not math.isfinite(a) for a in req_angles):
        raise HTTPException(422, "section angles must be non-empty finite numbers (deg)")

    d, p = thread_diameter_pitch(size)
    d_use = d + 2.0 * clearance
    prof, r_maj, r_min = _thread_profile(profile_kind, d_use, p)

    margin = min(p, max(0.0, (t_len - 3.5 * p) * 0.5))
    usable = max(t_len - 2.0 * margin, min(t_len, p))
    span = min(usable, max_pitches * p)
    z_mid = 0.5 * t_len
    z_min = round(z_mid - 0.5 * span, 6)
    z_max = round(z_mid + 0.5 * span, 6)

    def _build_half_points(az_deg: float) -> List[Tuple[float, float]]:
        k_start = math.floor(z_min / p) - 2
        k_end = math.ceil(z_max / p) + 2
        pts: List[Tuple[float, float]] = []
        for k in range(k_start, k_end + 1):
            zc = _helix_turn_center_z(k, p, az_deg, left_hand)
            for pr, pz in prof:
                pts.append((zc + float(pz), float(pr)))
        return pts

    # Build 0-deg reference crests so every slice can report signed shift from 0 deg
    zero_crests: List[float] = []
    if display == "helical":
        u0 = _clip_axial_polyline(_build_half_points(0.0), z_min, z_max, 1.0)
        l0 = _clip_axial_polyline(_build_half_points(180.0), z_min, z_max, -1.0)
        zero_crests = _measure_axial_slice(u0, l0, z_min, z_max)["crest_z_mm"]

    r_env = r_min if clearance > 0 else r_maj
    sign = _helix_phase_sign(left_hand)
    slices: List[Dict[str, Any]] = []
    for ang in req_angles:
        norm_ang = ang % 360.0
        if display == "simplified":
            upper = [[z_min, round(r_env, 6)], [z_max, round(r_env, 6)]]
            lower = [[z_min, round(-r_env, 6)], [z_max, round(-r_env, 6)]]
        else:
            upper = _clip_axial_polyline(_build_half_points(norm_ang), z_min, z_max, 1.0)
            lower = _clip_axial_polyline(_build_half_points(norm_ang + 180.0), z_min, z_max, -1.0)
        meas = _measure_axial_slice(upper, lower, z_min, z_max)
        shift_from_0 = (
            _signed_crest_shift(zero_crests, meas["crest_z_mm"], sign)
            if display == "helical" else None
        )
        meas["crest_shift_from_0deg_mm"] = shift_from_0
        slices.append({
            "angle_deg": round(norm_ang, 6),
            "upper_azimuth_deg": round(norm_ang, 6),
            "lower_azimuth_deg": round((norm_ang + 180.0) % 360.0, 6),
            "upper_mm": upper,
            "lower_mm": lower,
            "measured": meas,
        })

    primary = next((s for s in slices if abs(s["angle_deg"]) < 1e-9), slices[0])
    primary_meas = dict(primary["measured"])
    if display == "helical":
        s90 = next((s for s in slices if abs(s["angle_deg"] - 90.0) < 1e-9), None)
        primary_meas["crest_shift_0_to_90_mm"] = (
            s90["measured"]["crest_shift_from_0deg_mm"] if s90 is not None else None
        )
    else:
        primary_meas["crest_shift_0_to_90_mm"] = None

    is_metric = thread_base_designation(size).startswith("M")
    designation = f"M{d:g} × {p:g}" if is_metric else thread_base_designation(size)
    iso_d2: Optional[float] = None
    iso_d1: Optional[float] = None
    ref_cmp: Optional[Dict[str, Any]] = None
    if profile_kind == "iso":
        h_tri = (p / 2.0) / math.tan(math.radians(30.0))
        iso_d2 = round(d - 0.75 * h_tri, 6)
        iso_d1 = round(d - 2.0 * (5.0 / 8.0) * h_tri, 6)
        iso_d3 = round(d - (17.0 / 12.0) * h_tri, 6)
        if clearance == 0.0:
            meas_d_min = primary_meas["minor_diameter_mm"]
            ref_cmp = {
                **_CQ_WAREHOUSE_ISO_REF,
                "cq_h_triangle_mm": round(h_tri, 6),
                "cq_minor_diameter_d1_mm": iso_d1,
                "cq_minor_diameter_with_occt_offset_mm": round(iso_d1 - 0.002, 6),
                "cq_apex_width_mm": round(p / 8.0, 6),
                "cq_root_width_mm": round(0.75 * p, 6),
                "iso_external_minor_d3_mm": iso_d3,
                "delta_measured_minus_cq_d1_mm": (
                    round(meas_d_min - iso_d1, 6) if meas_d_min is not None else None
                ),
                "delta_measured_minus_iso_d3_mm": (
                    round(meas_d_min - iso_d3, 6) if meas_d_min is not None else None
                ),
                "explanation": (
                    "Forge _thread_profile('iso') uses flat-root depth h = 0.6134*P "
                    "(approximating external minor d3 = d - 17/12*H without a rounded R = H/6 root), "
                    "whereas cq_warehouse IsoThread uses ISO 68-1 basic minor d1 = d - 5/4*H "
                    "(plus a -0.001 mm radial OCCT overlap offset inside Thread)."
                ),
            }

    mesh_check = (
        _measure_mesh_axial_check(mesh, p, r_maj, r_min, z_min, z_max, t_len, spt, left_hand)
        if (mesh is not None and display == "helical") else None
    )

    representation = "helical_simplified" if display == "helical" else "simplified_envelope"
    fp_payload = {
        "schema": THREAD_SECTION_SCHEMA,
        "designation": designation,
        "d": d,
        "p": p,
        "length": float(length),
        "threaded_length": t_len,
        "profile": profile_kind,
        "left_hand": bool(left_hand),
        "starts": starts,
        "clearance": float(clearance),
        "display": display,
        "angles_deg": [s["angle_deg"] for s in slices],
        "window_z_mm": [z_min, z_max],
        "profile_samples": [[round(float(pr), 9), round(float(pz), 9)] for pr, pz in prof],
    }
    fingerprint = hashlib.sha256(
        json.dumps(fp_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return {
        "schema": THREAD_SECTION_SCHEMA,
        "fingerprint": fingerprint,
        "representation": representation,
        "simplified": True,
        "source_generator": "_thread_profile + _helix_phase_sign",
        "part_label": part_label,
        "disclaimers": [
            "Simplified flat-trapezoid thread representation derived from _thread_profile; "
            "not a qualified B-Rep or ISO 68-1 rounded-root profile.",
            "No root fillet radius (R = H/6), pitch/major/minor tolerance class limits, "
            "fit verification, or load rating is claimed by this section.",
        ],
        "coordinates": {
            "axial_axis": "+Z from thread start (z=0) toward shank/head (z=+length)",
            "radial_axis": "+R along section azimuth phi in XY plane; -R along phi+180 deg",
            "hand_convention": (
                "right-hand advances +Z with +theta (CCW viewed from +Z); "
                "left-hand advances +Z with -theta (CW viewed from +Z)"
            ),
            "window_z_mm": [z_min, z_max],
            "threaded_z_mm": [0.0, round(t_len, 6)],
            "generator_spt": spt,
            "units": {"length": "mm", "angle": "deg"},
        },
        "nominal": {
            "designation": designation,
            "input_size": size,
            "major_diameter_mm": round(d, 6),
            "pitch_mm": round(p, 6),
            "lead_mm": round(p * starts, 6),
            "starts": starts,
            "profile": profile_kind,
            "profile_angle_deg": PROFILE_ANGLE_DEG[profile_kind],
            "hand": "left" if left_hand else "right",
            "hand_sign": int(sign),
            "length_mm": round(float(length), 6),
            "threaded_length_mm": round(t_len, 6),
            "clearance_mm": round(float(clearance), 6),
            "display": display,
            "iso_basic_pitch_diameter_mm": iso_d2,
            "iso_basic_minor_diameter_mm": iso_d1,
        },
        "measured": primary_meas,
        "default_angle_deg": primary["angle_deg"],
        "slices": slices,
        "mesh_check": mesh_check,
        "reference_comparison": ref_cmp,
    }


def thread_solid(size: str, length: float, profile_kind: str = "iso",
                 left_hand: bool = False, spt: int = 16,
                 clearance: float = 0.0, display: ThreadDisplay = "helical") -> Tuple[trimesh.Trimesh, Dict[str, Any]]:
    """Threaded rod solid (core + ridge fused, ends trimmed flat)."""
    d, p = thread_diameter_pitch(size)
    # Primitive-level bound only: internal callers (nut taps, bolt thread
    # sections) legitimately ask for threads shorter than a rod. The rod
    # catalogue window is enforced on the API surface from the catalogue itself.
    _check_length("thread", length, _THREAD_LENGTH_LIMIT_MM)
    solid = _thread_from_dp(d, p, length, profile_kind, left_hand, spt, clearance, display=display)
    _, r_maj_chk, r_min = _thread_profile(profile_kind, d + 2 * clearance, p)
    meta = {
        "size": size, "d_major_mm": d, "pitch_mm": p, "d_minor_mm": round(2 * r_min, 3),
        "turns": round(length / p, 2), "profile": profile_kind,
        "hand": "left" if left_hand else "right",
        "thread_section": thread_axial_section(
            size, length, profile_kind=profile_kind, left_hand=left_hand,
            clearance=clearance, display=display, spt=spt,
            mesh=solid if (clearance == 0.0 and display == "helical") else None,
            part_label="threaded_rod",
        ),
    }
    del r_maj_chk
    return solid, meta


def _check_length(what: str, length: float, window: Tuple[float, float]) -> None:
    lo, hi = window
    if not math.isfinite(length) or length < lo or length > hi:
        raise HTTPException(422, f"{what} length must be {lo:g}..{hi:g} mm (got {length:g})")


def _tensile_area(d: float, p: float) -> float:
    """ISO 74-1 nominal tensile stress area As (mm^2)."""
    return math.pi / 4.0 * (d - 0.9382 * p) ** 2


# ---------------------------------------------------------------------------
# Fastener builders
# ---------------------------------------------------------------------------

def _partial_thread_len(d: float, length: float) -> float:
    """DIN 931 partial-thread length b."""
    if length <= 125:
        b = 2 * d + 6
    elif length <= 200:
        b = 2 * d + 12
    else:
        b = 2 * d + 18
    return min(b, length - 2)


def _fastener_base_size(size: str, table: dict) -> str:
    """Resolve one designation using the shared head table + pitch contract."""
    base = thread_base_designation(size)
    if base not in table:
        raise HTTPException(422, f"'{size}' has no dimensions in this fastener's head/body table")
    diameter, pitch = thread_diameter_pitch(size)
    if base in METRIC_PITCH and pitch != METRIC_PITCH[base]:
        supported_fine = any(
            d == diameter and p == pitch and thread_base_designation(designation) == base
            for designation, (d, p) in FINE_PITCH.items()
        )
        if not supported_fine:
            raise HTTPException(422, f"'{size}' is not a supported coarse/fine designation")
    return base


def _hex_head_row(size: str) -> Tuple[float, float, str]:
    """Resolve a bolt designation to (s across flats, k head height, standard)."""
    key = thread_base_designation(size)
    if key in HEX_BOLT_HEAD:
        s, k = HEX_BOLT_HEAD[key]
        return s, k, "ISO 4017 / DIN 933"
    imp = size.strip().upper().replace(" ", "")
    if imp in HEX_BOLT_HEAD_IMPERIAL:
        s, k = HEX_BOLT_HEAD_IMPERIAL[imp]
        return s, k, "ASME B18.2.1"
    raise HTTPException(422, f"no hex head table entry for '{size}'")


def _coverage_length(part: str, diameter: float, length: float, coverage: str) -> float:
    if coverage == "full":
        return length
    if coverage == "partial":
        return _partial_thread_len(diameter, length) if part == "hex_bolt" else min(2 * diameter, length - 2)
    return 0.0


def _bolt_shank(diameter: float, pitch: float, length: float, threaded_length: float,
                left_hand: bool, display: ThreadDisplay) -> trimesh.Trimesh:
    if not threaded_length or display == "simplified":
        return _axial_cylinder(diameter / 2, length)
    threaded = _thread_from_dp(diameter, pitch, threaded_length, left_hand=left_hand, display=display)
    if threaded_length >= length - 0.5:
        return threaded
    return _union([threaded, _axial_cylinder(diameter / 2, length - threaded_length, z0=threaded_length)])


def build_hex_bolt(size: str, length: float, thread: str, prop_class: str,
                   left_hand: bool = False, display: ThreadDisplay = "helical") -> Tuple[trimesh.Trimesh, Dict]:
    d, p = thread_diameter_pitch(size)
    _check_length("bolt", length, HEX_BOLT_LENGTH_MM)
    s, k, head_standard = _hex_head_row(size)
    head = _hex_prism(s, k, z0=length)
    b = _coverage_length("hex_bolt", d, length, thread)
    parts = [head, _bolt_shank(d, p, length, b, left_hand, display)]
    uts, proof = BOLT_CLASS[prop_class]
    As = _tensile_area(d, p)
    mesh = _union(parts)
    meta = {
        "size": size, "length_mm": length, "pitch_mm": p,
        "head_s_mm": s, "head_k_mm": k, "thread": thread,
        "thread_len_mm": round(min(b, length), 1), "class": prop_class,
        "As_mm2": round(As, 2),
        "proof_load_kN": round(proof * As / 1000.0, 1),
        "min_uts_load_kN": round(uts * As / 1000.0, 1),
        "head_standard": head_standard,
        "source": f"{head_standard} head, DIN 931/ASME B18.2.1 thread length, ISO 898-1 / SAE J429 classes",
    }
    if b > 0:
        meta["thread_section"] = thread_axial_section(
            size, length, threaded_length=b, profile_kind="iso",
            left_hand=left_hand, display=display,
            mesh=mesh if display == "helical" else None, part_label="hex_bolt",
        )
    return mesh, meta


def build_hex_nut(size: str, left_hand: bool = False,
                  display: ThreadDisplay = "helical") -> Tuple[trimesh.Trimesh, Dict]:
    key = thread_base_designation(size)
    imp = size.strip().upper().replace(" ", "")
    if key in HEX_NUT:
        s, m = HEX_NUT[key]
        standard = "ISO 4032 / DIN 934 (typical values)"
    elif imp in HEX_NUT_IMPERIAL:
        s, m = HEX_NUT_IMPERIAL[imp]
        standard = "ASME B18.2.2 finished hex nut"
    else:
        raise HTTPException(422, f"nut table covers metric M3..M36 and inch 1/4..3/4; '{size}' unsupported")
    d, p = thread_diameter_pitch(size)
    body = _hex_prism(s, m)
    tap = _thread_from_dp(d, p, m + 2 * p, left_hand=left_hand,
                          clearance=NUT_DISPLAY_CLEARANCE_MM, display=display)
    tap.apply_translation([0, 0, -p])
    mesh = _cut(body, tap)
    meta = {"size": size, "s_mm": s, "m_mm": m, "pitch_mm": p,
            "standard": standard, "source": standard}
    return mesh, meta


def build_washer(size: str) -> Tuple[trimesh.Trimesh, Dict]:
    key = thread_base_designation(size)
    imp = size.strip().upper().replace(" ", "")
    if key in WASHER_125A:
        d1, d2, t = WASHER_125A[key]
        standard = "DIN 125A"
    elif imp in WASHER_B18_22_1:
        d1, d2, t = WASHER_B18_22_1[imp]
        standard = "ANSI/ASME B18.22.1 Type A"
    else:
        raise HTTPException(422, f"washer table covers metric M3..M36 and inch 1/4..3/4; '{size}' unsupported")
    mesh = trimesh.creation.annulus(r_min=d1 / 2.0, r_max=d2 / 2.0, height=t, sections=64)
    mesh.apply_translation([0, 0, t / 2.0])
    return mesh, {"size": size, "d1_mm": d1, "d2_mm": d2, "thickness_mm": t,
                  "standard": standard, "source": standard}


def build_shcs(size: str, length: float, thread: str, left_hand: bool = False,
               display: ThreadDisplay = "helical") -> Tuple[trimesh.Trimesh, Dict]:
    key = thread_base_designation(size)
    imp = size.strip().upper().replace(" ", "")
    if key in SHCS:
        dk, k, s_sock = SHCS[key]
        standard = "ISO 4762 / DIN 912"
    elif imp in SHCS_IMPERIAL:
        dk, k, s_sock = SHCS_IMPERIAL[imp]
        standard = "ASME B18.3"
    else:
        raise HTTPException(422, f"SHCS table covers metric M3..M24 and inch 1/4..1/2; '{size}' unsupported")
    d, p = thread_diameter_pitch(size)
    _check_length("SHCS", length, SHCS_LENGTH_MM)
    head = trimesh.creation.cylinder(radius=dk / 2.0, height=k, sections=64)
    head.apply_translation([0, 0, length + k / 2.0])
    socket = _hex_prism(s_sock, k * 0.55, z0=length + k * 0.5)
    head = _cut(head, socket)
    b = _coverage_length("shcs", d, length, thread)
    shank = _bolt_shank(d, p, length, b, left_hand, display)
    mesh = _union([head, shank])
    meta = {"size": size, "length_mm": length, "dk_mm": dk, "k_mm": k,
            "socket_s_mm": s_sock, "thread": thread, "thread_len_mm": round(min(b, length), 1),
            "standard": standard, "source": standard}
    if b > 0:
        meta["thread_section"] = thread_axial_section(
            size, length, threaded_length=b, profile_kind="iso",
            left_hand=left_hand, display=display,
            mesh=mesh if display == "helical" else None, part_label="shcs",
        )
    return mesh, meta


SET_SCREW_METRIC_SIZES = ("M3", "M4", "M5", "M6", "M8", "M10", "M12")
SET_SCREW_IMPERIAL_SIZES = ("#8-32", "#10-24", "1/4-20", "5/16-18", "3/8-16", "1/2-13")


def build_set_screw(size: str, length: float, point: str, left_hand: bool = False,
                    display: ThreadDisplay = "helical") -> Tuple[trimesh.Trimesh, Dict]:
    if thread_base_designation(size) not in SET_SCREW_METRIC_SIZES \
            and size.strip().upper().replace(" ", "") not in SET_SCREW_IMPERIAL_SIZES:
        raise HTTPException(422, "set screws supported metric M3..M12 and inch #8..1/2")
    _check_length("set screw", length, SET_SCREW_LENGTH_MM)
    d, p = thread_diameter_pitch(size)
    # fully threaded rod IS the body
    mesh = _thread_from_dp(d, p, length, left_hand=left_hand, display=display)
    if point == "cone":
        cone = trimesh.creation.cone(radius=d / 2.0 * 0.9, height=d * 0.65, sections=48)
        cone.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
        cone.apply_translation([0, 0, -d * 0.3])
        mesh = _union([mesh, cone])
    elif point == "cup":
        dish = trimesh.creation.icosphere(subdivisions=3, radius=d * 0.55)
        dish.apply_translation([0, 0, -d * 0.32])
        mesh = _cut(mesh, dish)
    elif point == "dog":
        dog = trimesh.creation.cylinder(radius=d * 0.25, height=d * 0.5, sections=24)
        dog.apply_translation([0, 0, -d * 0.25])
        mesh = _union([mesh, dog])
    meta = {
        "size": size, "length_mm": length, "point": point,
        "source": "DIN 913 (cup/cone point) / DIN 914 (dog)",
        "thread_section": thread_axial_section(
            size, length, profile_kind="iso", left_hand=left_hand, display=display,
            mesh=mesh if display == "helical" else None, part_label="set_screw",
        ),
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Gears (involute spur, AGMA/ISO conventions)
# ---------------------------------------------------------------------------

def _inv(a: float) -> float:
    return math.tan(a) - a


def gear_polygon(z: int, m: float, alpha_deg: float = 20.0, backlash: float = 0.0) -> Polygon:
    """External involute spur gear outline. Tooth 0 centred on +X."""
    if z < 10 or z > 300:
        raise HTTPException(422, f"teeth z={z} outside 10..300")
    if m <= 0:
        raise HTTPException(422, "module must be > 0")
    alpha = math.radians(alpha_deg)
    rp = m * z / 2.0
    rb = rp * math.cos(alpha)
    ra = rp + m                       # addendum ha* = 1
    rf = rp - 1.25 * m                # dedendum hf* = 1.25
    if rf <= 1:
        raise HTTPException(422, "root radius <= 0 — too few teeth / big dedendum")
    psi_p = math.pi / (2.0 * z) - (backlash / 2.0) / rp  # half tooth angle at pitch
    inv_a = _inv(alpha)
    r_start = max(rb, rf) * 1.0005
    n_flank = 12

    def flank(sign: float) -> List[Tuple[float, float]]:
        pts = []
        for t in np.linspace(0.0, 1.0, n_flank):
            r = r_start + (ra - r_start) * t
            a_r = math.acos(max(min(rb / r, 1.0), -1.0))
            psi = psi_p + inv_a - _inv(a_r)
            pts.append((r * math.cos(sign * psi), r * math.sin(sign * psi)))
        return pts

    a_tip = psi_p + inv_a - _inv(math.acos(max(min(rb / ra, 1.0), -1.0)))
    if a_tip <= 0.0015:
        raise HTTPException(422, "pointed teeth — increase z or reduce addendum")
    # angular half-width of the tooth AT r_start, and the root space available
    a_start = math.acos(max(min(rb / r_start, 1.0), -1.0))
    psi_start = psi_p + inv_a - _inv(a_start)
    half_pitch = math.pi / z
    avail = half_pitch - psi_start
    if avail <= 1e-4:
        raise HTTPException(422, "adjacent teeth overlap at the base circle — "
                                 "reduce module, increase z, or raise the pressure angle")
    root_gap = min(0.03, 0.5 * avail)  # padding between root arc and flank
    poly: List[Tuple[float, float]] = []
    for k in range(z):
        ang0 = 2.0 * math.pi * k / z
        ca, sa = math.cos(ang0), math.sin(ang0)

        def rot(p2):
            return (p2[0] * ca - p2[1] * sa, p2[0] * sa + p2[1] * ca)

        # root arc (tooth space) before this tooth
        for t in np.linspace(-half_pitch, -(psi_start + root_gap), 5):
            poly.append(rot((rf * math.cos(t), rf * math.sin(t))))
        poly.extend(rot(pt) for pt in flank(-1))
        # tip arc
        for t in np.linspace(-a_tip, a_tip, 5):
            poly.append(rot((ra * math.cos(t), ra * math.sin(t))))
        poly.extend(rot(pt) for pt in reversed(flank(1)))
        # root arc after this tooth
        for t in np.linspace(psi_start + root_gap, half_pitch, 5):
            poly.append(rot((rf * math.cos(t), rf * math.sin(t))))
    return _clean_poly(poly)


def _gear_mesh(z: int, m: float, alpha_deg: float, face: float, bore: float,
               keyway: bool, backlash: float) -> trimesh.Trimesh:
    poly = gear_polygon(z, m, alpha_deg, backlash)
    if bore > 0:
        hole = _bore_hole(bore, float(poly.bounds[2]), "gear")
        if keyway:
            b, h, t1 = key_for_shaft(bore)
            key_rect = Polygon([(-b / 2, 0), (b / 2, 0), (b / 2, bore / 2 + t1), (-b / 2, bore / 2 + t1)])
            hole = hole.union(key_rect)
        poly = poly.difference(hole)
        if poly.geom_type == "MultiPolygon":
            poly = max(poly.geoms, key=lambda g: g.area)
    mesh = _extrude(poly, face)
    mesh.apply_translation([0, 0, -face / 2.0])  # centre on z=0 plane
    return mesh


def gear_metadata(z: int, m: float, alpha_deg: float) -> Dict[str, Any]:
    rp = m * z / 2.0
    return {
        "teeth": z, "module_mm": m, "pressure_angle_deg": alpha_deg,
        "pitch_dia_mm": round(rp * 2, 3),
        "tip_dia_mm": round((rp + m) * 2, 3),
        "root_dia_mm": round((rp - 1.25 * m) * 2, 3),
        "base_dia_mm": round(rp * math.cos(math.radians(alpha_deg)) * 2, 3),
        "circular_pitch_mm": round(math.pi * m, 4),
    }


def build_gear(module: float, teeth: int, alpha_deg: float, face: float,
               bore: float, keyway: bool, backlash: float = 0.0):
    mesh = _gear_mesh(teeth, module, alpha_deg, face, bore, keyway, backlash)
    meta = gear_metadata(teeth, module, alpha_deg)
    meta.update({"face_width_mm": face, "bore_mm": bore,
                 "source": "involute 20 deg full-depth (AGMA 2001 conventions)"})
    return mesh, meta


def build_gear_pair(module: float, z1: int, z2: int, alpha_deg: float, face: float,
                    bore1: float, bore2: float, keyway: bool, backlash_mm: float):
    a = module * (z1 + z2) / 2.0
    backlash = backlash_mm  # circumferential backlash at pitch, mm
    g1 = _gear_mesh(z1, module, alpha_deg, face, bore1, keyway, backlash / 2.0)
    g2 = _gear_mesh(z2, module, alpha_deg, face, bore2, keyway, backlash / 2.0)
    # phase gear 2 so a tooth SPACE faces gear 1 (tooth 0 of both centred +X)
    theta2 = (math.pi / z2) if z2 % 2 == 0 else 0.0
    if backlash_mm > 0:
        theta2 += (backlash_mm / 2.0) / (module * z2 / 2.0)
    T = (trimesh.transformations.rotation_matrix(theta2, [0, 0, 1])
         @ trimesh.transformations.translation_matrix([a, 0, 0]))
    g2.apply_transform(T)
    mesh = trimesh.util.concatenate([g1, g2])
    ratio = z2 / z1
    meta = {
        "gear1": gear_metadata(z1, module, alpha_deg),
        "gear2": gear_metadata(z2, module, alpha_deg),
        "center_distance_mm": round(a, 4),
        "ratio": round(ratio, 5),
        "backlash_mm": backlash_mm,
        "theoretical_clearance_mm": round(0.25 * module, 3),
        "source": "involute pair, phased for zero-interference mesh",
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Sprockets & timing pulleys
# ---------------------------------------------------------------------------

def build_sprocket(chain: str, teeth: int, thickness: float, bore: float):
    if chain not in CHAIN:
        raise HTTPException(422, f"chain must be one of {sorted(CHAIN)}")
    if teeth < 9 or teeth > 120:
        raise HTTPException(422, "sprocket teeth 9..120")
    p, dr = CHAIN[chain]
    g = 2.0 * math.pi / teeth
    Rp = p / (2.0 * math.sin(g / 2.0))
    rs = 0.505 * dr + 0.1                      # roller seat radius + clearance
    Ra = p * (0.6 + 1.0 / math.tan(g / 2.0)) / 2.0  # tip radius (ISO 606 approx)
    if rs >= Rp * 0.9:
        raise HTTPException(422, "roller seat too large for tooth count")
    delta1 = 0.95 * math.asin(rs / Rp)         # seat arc angular half-width
    delta2 = 0.16 * g                          # tip arc half-width
    poly_pts: List[Tuple[float, float]] = []
    for i in range(teeth):
        th = i * g
        cx, cy = Rp * math.cos(th), Rp * math.sin(th)
        # seat arc (exact ray-circle intersection, inner branch)
        for t in np.linspace(th - delta1, th + delta1, 9):
            sx, sy = math.cos(t), math.sin(t)
            proj = cx * sx + cy * sy
            perp2 = rs * rs - (cx * cx + cy * cy - proj * proj)
            r_hit = proj - math.sqrt(max(perp2, 0.0))
            poly_pts.append((r_hit * sx, r_hit * sy))
        # flank up to tip arc (start of tip for this tooth gap)
        tip_mid = th + g / 2.0
        for t in np.linspace(tip_mid - delta2, tip_mid + delta2, 5):
            poly_pts.append((Ra * math.cos(t), Ra * math.sin(t)))
    poly = _clean_poly(poly_pts)
    if bore > 0:
        poly = poly.difference(_bore_hole(bore, float(poly.bounds[2]), "sprocket"))
        if poly.geom_type == "MultiPolygon":
            poly = max(poly.geoms, key=lambda g2: g2.area)
    mesh = _extrude(poly, thickness)
    mesh.apply_translation([0, 0, -thickness / 2.0])
    meta = {
        "chain": chain, "teeth": teeth, "pitch_mm": p, "roller_dia_mm": dr,
        "pitch_dia_mm": round(2 * Rp, 3), "tip_dia_mm": round(2 * Ra, 3),
        "seat_radius_mm": round(rs, 3), "thickness_mm": thickness, "bore_mm": bore,
        "source": "ISO 606 approximate tooth form",
    }
    return mesh, meta


def build_pulley(system: str, teeth: int, width: float, bore: float, flanges: bool):
    if system not in TIMING:
        raise HTTPException(422, f"system must be one of {sorted(TIMING)}")
    if teeth < 8 or teeth > 200:
        raise HTTPException(422, "pulley teeth 8..200")
    p, pld, depth, shape = TIMING[system]
    PD = teeth * p / math.pi
    OD = PD - 2 * pld
    if OD <= bore + 2:
        raise HTTPException(422, "pulley OD too small for bore")
    mesh = trimesh.creation.cylinder(radius=OD / 2.0, height=width, sections=max(64, teeth * 6))
    mesh.apply_translation([0, 0, width / 2.0])
    # one groove cutter at +Y, extruded along the pulley axis (Z), then polar-patterned
    if shape == "round":  # HTD curvilinear groove ~ circular segment
        rc = p * 0.42
        groove = trimesh.creation.cylinder(radius=rc, height=width + 2, sections=48)
        groove.apply_translation([0, OD / 2.0 + rc - depth, width / 2.0])
    else:  # trapezoidal groove: wide at the OD surface, narrow at the root
        w_top, w_bot = 0.55 * p, 0.35 * p
        gpoly = _clean_poly([(-w_top / 2, 0), (w_top / 2, 0),
                             (w_bot / 2, -depth), (-w_bot / 2, -depth)])
        groove = _extrude(gpoly, width + 2)
        groove.apply_translation([0, OD / 2.0 + 0.5, -1.0])
    cutters = [groove.copy().apply_transform(
        trimesh.transformations.rotation_matrix(2.0 * math.pi * i / teeth, [0, 0, 1]))
        for i in range(teeth)]
    try:
        mesh = trimesh.boolean.difference([mesh] + cutters, engine="manifold")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"groove cut error: {exc}") from exc
    fd = 1.5
    if flanges:
        for z0 in (-fd, width):
            fl = trimesh.creation.annulus(r_min=bore / 2.0 if bore > 0 else 0.5,
                                          r_max=OD / 2.0 + p * 0.45, height=fd, sections=96)
            fl.apply_translation([0, 0, z0 + fd / 2.0])
            mesh = _union([mesh, fl])
    if bore > 0:
        hole = trimesh.creation.cylinder(radius=bore / 2.0, height=width + 4 * fd + 4, sections=64)
        hole.apply_translation([0, 0, width / 2.0])
        mesh = _cut(mesh, hole)
    meta = {
        "system": system, "teeth": teeth, "pitch_mm": p,
        "pitch_dia_mm": round(PD, 3), "outer_dia_mm": round(OD, 3),
        "width_mm": width, "bore_mm": bore, "flanges": flanges,
        "note": "simplified tooth form — layout/clash use; production needs maker CAD",
        "source": "HTD/T/AT/XL/L/H belt courses (typical PLD & depth values)",
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Shafts (stepped, chamfers, DIN 6885 keyways, threaded ends)
# ---------------------------------------------------------------------------

def build_shaft(d1: float, l1: float, d2: float, l2: float, d3: float, l3: float,
                chamfer: float, key_seg: int, key_z: float, key_len: float,
                thread_len: float, thread_profile: str):
    segs = [(d, l) for d, l in ((d1, l1), (d2, l2), (d3, l3)) if d > 0 and l > 0]
    if not segs:
        raise HTTPException(422, "shaft needs at least one (diameter, length) segment")
    total_l = sum(l for _, l in segs)
    # revolve profile (r, z): chamfers at the two free ends, square shoulders
    n = len(segs)
    prof: List[List[float]] = [[0.0, 0.0]]
    z = 0.0
    for i, (d, l) in enumerate(segs):
        r = d / 2.0
        c = min(chamfer, l / 4.0) if chamfer > 0 else 0.0
        if i == 0:
            if c > 0:
                prof.append([max(r - c, 0.05), z])
                prof.append([r, z + c])
            else:
                prof.append([r, z])
        else:
            prof.append([r, z])  # vertical shoulder step
        z_end = z + l
        if i == n - 1 and c > 0:
            prof.append([r, z_end - c])
            prof.append([max(r - c, 0.05), z_end])
        else:
            prof.append([r, z_end])
        z = z_end
    prof.append([0.0, z])
    prof_arr = np.array(prof)
    # remove consecutive duplicates
    keep = [0]
    for i in range(1, len(prof_arr)):
        if np.linalg.norm(prof_arr[i] - prof_arr[keep[-1]]) > 1e-6:
            keep.append(i)
    prof_arr = prof_arr[keep]
    mesh = trimesh.creation.revolve(prof_arr, sections=96)
    if not mesh.is_watertight:
        mesh.fill_holes()
    meta_segs = []
    key_meta = None
    # keyway (end-milled slot with round ends, DIN 6885 dimensions)
    if key_seg and key_len and key_len > 0:
        if key_seg < 1 or key_seg > len(segs):
            raise HTTPException(422, f"key_seg must be 1..{len(segs)}")
        d_seg, l_seg = segs[key_seg - 1]
        z0 = sum(l for _, l in segs[:key_seg - 1])
        b, h, t1 = key_for_shaft(d_seg)
        kw = max(b + 0.5, min(key_len, l_seg - 4.0))
        if kw > l_seg - 2:
            raise HTTPException(422, "keyway too long for its segment")
        kz = max(z0 + 1.0, min(key_z, z0 + l_seg - kw - 1.0))
        r = d_seg / 2.0
        box = trimesh.creation.box(extents=(t1 + 2, b, max(kw - b, 0.1)))
        box.apply_translation([r - t1 + (t1 + 2) / 2.0, 0, kz + kw / 2.0])
        tool = [box]
        for zz in (kz + b / 2.0, kz + kw - b / 2.0):
            cyl = trimesh.creation.cylinder(radius=b / 2.0, height=t1 + 2, sections=32)
            cyl.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
            cyl.apply_translation([r - t1 + (t1 + 2) / 2.0, 0, zz])
            tool.append(cyl)
        mesh = _cut(mesh, _union(tool))
        key_meta = {"seg": key_seg, "shaft_d_mm": d_seg, "key_b_x_h": [b, h],
                    "shaft_depth_t1_mm": t1, "keyway_len_mm": round(kw, 2),
                    "z_start_mm": round(kz, 2), "source": "DIN 6885-1"}
    # threaded end
    thread_meta = None
    if thread_len and thread_len > 0:
        d_end, l_end = segs[-1]
        if d_end < 3 or d_end > 100:
            raise HTTPException(422, "end thread diameter 3..100 mm")
        try:
            d_chk, p_chk = thread_diameter_pitch(f"M{d_end:g}")
            size_lbl = f"M{d_end:g}"
        except HTTPException:
            # non-preferred diameter: estimate a coarse pitch, label as estimated
            d_chk, p_chk = d_end, max(0.5, round(d_end / 8.0 * 2.0) / 2.0)
            size_lbl = f"~M{d_end:g} (estimated pitch {p_chk})"
        r_min = d_chk / 2.0 - 0.6134 * p_chk
        # turn the end down to root diameter, then add the thread
        turn = trimesh.creation.annulus(r_min=max(r_min, 0.1), r_max=d_end / 2.0 + 1.0,
                                        height=thread_len + 1, sections=96)
        turn.apply_translation([0, 0, total_l - thread_len + (thread_len + 1) / 2.0])
        mesh = _cut(mesh, turn)
        th = _thread_from_dp(d_chk, p_chk, thread_len, profile_kind=thread_profile)
        th.apply_translation([0, 0, total_l - thread_len])
        mesh = _union([mesh, th])
        thread_meta = {"size": size_lbl, "d_mm": d_chk, "pitch_mm": p_chk,
                       "length_mm": thread_len, "profile": thread_profile}
    for (d, l) in segs:
        Wp = math.pi * d ** 3 / 16.0
        meta_segs.append({"d_mm": d, "length_mm": l, "Wp_torsion_mm3": round(Wp, 1)})
    meta = {
        "segments": meta_segs, "total_length_mm": total_l,
        "chamfer_mm": chamfer, "keyway": key_meta, "end_thread": thread_meta,
        "note": "chamfers 45 deg; keyway end-milled slot",
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Springs
# ---------------------------------------------------------------------------

def build_spring(d_wire: float, D_mean: float, free_len: float, coils_active: float,
                 end_type: str, hooks: bool, G_mpa: float):
    if d_wire <= 0 or D_mean <= d_wire or free_len <= 0:
        raise HTTPException(422, "need 0 < d_wire < D_mean, free_len > 0")
    if coils_active <= 0:
        raise HTTPException(422, "coils_active must be > 0")
    n_total = coils_active + (2.0 if end_type != "plain" else 0.0)
    helix_len = free_len - (d_wire if end_type != "plain" else 0.0)
    if helix_len <= n_total * d_wire * 0.6:
        raise HTTPException(422, "spring is coil-bound — increase free length")
    pitch = helix_len / n_total
    # circular wire profile swept along helix
    n_prof = 14
    r_w = d_wire / 2.0
    prof = np.array([[D_mean / 2.0 + r_w * math.cos(2 * math.pi * j / n_prof),
                      r_w * math.sin(2 * math.pi * j / n_prof)] for j in range(n_prof)])
    spt = 20
    mesh = _helical_sweep(prof, pitch, helix_len, spt=spt)
    mesh.apply_translation([0, 0, r_w + 0.05])
    if end_type != "plain":
        # flatten ends: intersect with a band, then (for ground) trim flat faces
        band = trimesh.creation.cylinder(radius=D_mean, height=free_len, sections=96)
        band.apply_translation([0, 0, free_len / 2.0])
        mesh = _intersect(mesh, band)
    if hooks:
        loop_r = D_mean / 2.0 * 0.55
        for z0, sgn in ((free_len, 1), (0.0, -1)):
            tor = trimesh.creation.torus(major_radius=loop_r, minor_radius=r_w,
                                         major_sections=48, minor_sections=16)
            tor.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
            tor.apply_translation([0, 0, z0 + sgn * loop_r * 0.9])
            leg_len = loop_r * 0.9
            leg = trimesh.creation.cylinder(radius=r_w, height=leg_len, sections=16)
            leg.apply_translation([0, 0, z0 + sgn * leg_len / 2.0])
            mesh = _union([mesh, tor, leg])
    C = D_mean / d_wire
    k = G_mpa * d_wire ** 4 / (8.0 * D_mean ** 3 * coils_active)  # N/mm
    L_solid = n_total * d_wire + (d_wire if end_type == "squared_ground" else 0.0)
    meta = {
        "wire_dia_mm": d_wire, "mean_dia_mm": D_mean, "free_length_mm": free_len,
        "active_coils": coils_active, "total_coils": n_total, "pitch_mm": round(pitch, 3),
        "end_type": end_type, "hooks": hooks,
        "spring_index_C": round(C, 2),
        "rate_N_per_mm": round(k, 3),
        "solid_length_mm": round(L_solid, 2),
        "max_deflection_mm": round(free_len - L_solid, 2),
        "shear_modulus_MPa": G_mpa,
        "source": "round-wire helical; k = G d^4 / (8 D^3 Na)",
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Bearings (deep-groove ball, ISO 15 boundary dims)
# ---------------------------------------------------------------------------

def build_bearing(designation: str):
    if designation not in BEARINGS:
        raise HTTPException(422, f"unknown bearing '{designation}' (68/69/60/62/63 series)")
    d, D, B = BEARINGS[designation]
    r_bore = d / 2.0
    r_out = D / 2.0
    rp = (d + D) / 4.0                      # pitch radius
    db = max(0.28 * (D - d), 2.0)           # estimated ball dia
    db = min(db, (D - d) * 0.42)
    n_balls = max(6, int(round(math.pi * (2 * rp) / (1.12 * db))))
    ring_w = (D - d) / 2.0
    # rings: annuli with torus raceway grooves
    inner = trimesh.creation.annulus(r_min=r_bore, r_max=rp - 0.08 * db, height=B, sections=96)
    outer = trimesh.creation.annulus(r_min=rp + 0.08 * db, r_max=r_out, height=B, sections=96)
    groove = trimesh.creation.torus(major_radius=rp, minor_radius=db / 2.0 * 1.04,
                                    major_sections=96, minor_sections=24)
    inner = _cut(inner, groove)
    outer = _cut(outer, groove)
    inner.apply_translation([0, 0, B / 2.0])
    outer.apply_translation([0, 0, B / 2.0])
    parts = [inner, outer]
    for i in range(n_balls):
        ang = 2.0 * math.pi * i / n_balls
        ball = trimesh.creation.icosphere(subdivisions=3, radius=db / 2.0 * 0.985)
        ball.apply_translation([rp * math.cos(ang), rp * math.sin(ang), B / 2.0])
        parts.append(ball)
    mesh = trimesh.util.concatenate(parts)
    meta = {
        "designation": designation, "bore_mm": d, "od_mm": D, "width_mm": B,
        "ball_dia_est_mm": round(db, 2), "ball_count": n_balls,
        "pitch_dia_mm": round(2 * rp, 2),
        "note": "simplified raceways; load ratings per ISO 15 / maker catalogue",
        "source": "ISO 15 boundary dimensions (68/69/60/62/63 series)",
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Bearing housing (plummer block) — assignment 19.001
#
# One editable housing around a bearing seat: a rectangular mounting base
# (sketch extrusion in XY, underside on the z=0 mounting plane), an upright
# boss (XZ profile sketch extruded along Y, semicircular crown over the bore)
# and manifold cutter tools for the bearing seat counterbore, the shoulder
# through-bore and the two mounting holes. The seat is generated from the
# selected bearing's ISO 15 envelope in the BEARINGS table above — the same
# parameter-table-to-factory separation cq_warehouse's ``Bearing`` uses
# (Apache-2.0, pinned a57bb7a2; behaviour reference only, no code copied and
# cq_warehouse is not a dependency here). Cutter positions come from the
# named datums below (mounting plane + bolt spacing), never from picking a
# regenerated face; ports carry the same ``<feature_id>/<port_id>`` stable
# reference vocabulary the plate mate resolver uses (17.001).
#
# Frame: bearing axis along Y at shaft_height_mm above the mounting plane,
# front face at y = +housing_depth_mm/2. The seat counterbore enters from the
# front face to shoulder_depth_mm; the shoulder face there is what the
# bearing's back face seats against; the smaller through bore continues to
# the back face for the shaft. Mounting holes are vertical (axis Z) at
# x = ±bolt_spacing_mm/2 on the base centreline.
# ---------------------------------------------------------------------------

BEARING_HOUSING_RECIPE_VERSION = 1
BEARING_HOUSING_FAMILY_ID = "family.bearing_housing.plummer_block"
# Frame sizes the catalogue advertises with the default base/shaft height.
# The builder itself accepts any BEARINGS designation and refuses, with a
# named margin, the combinations its walls cannot close (see the derived
# validation below) — enlarging shaft_height_mm/base_length_mm makes larger
# designations buildable without touching this list.
BEARING_HOUSING_DESIGNATIONS = ("6204", "6205", "6206", "6207", "6304", "6305", "6306")
# ISO 273 medium-clearance hole diameters (mm) for the mounting fasteners a
# housing pattern may be drilled for; the attached fastener is picked here.
BEARING_HOUSING_CLEARANCE_HOLE_MM = {"M6": 6.6, "M8": 9.0, "M10": 11.0}
BEARING_HOUSING_MIN_WALL_MM = 2.0
BEARING_HOUSING_MIN_EDGE_MM = 2.0
BEARING_HOUSING_MIN_SHOULDER_LAND_MM = 1.0

BEARING_HOUSING_DEFAULTS: Dict[str, Any] = {
    "bearing_designation": "6204",
    "seat_clearance_mm": 0.0,
    "wall_thickness_mm": 9.0,
    "shaft_clearance_mm": 2.0,
    "shoulder_depth_mm": 22.0,
    "housing_depth_mm": 36.0,
    "shaft_height_mm": 54.0,
    "base_length_mm": 160.0,
    "base_width_mm": 90.0,
    "base_thickness_mm": 10.0,
    "bolt_spacing_mm": 120.0,
    "mounting_fastener_size": "M8",
}


class BearingHousingInvalid(ValueError):
    """A housing recipe whose walls or margins do not close (19.001).

    Raised by the structural recipe check *before* any mesh is built, so a
    document edit that opens the bearing seat through a wall is refused with
    this specific diagnostic and the last valid revision stays on disk.
    """

    code = "invalid_bearing_housing"

    def __init__(self, message: str) -> None:
        self.diagnostic = message
        super().__init__(f"invalid_bearing_housing: {message}")


def _housing_number(parameters: Dict[str, Any], name: str) -> float:
    value = parameters[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(float(value)):
        raise BearingHousingInvalid(f"{name}={value!r} must be a finite number (mm)")
    return float(value)


def bearing_housing_derived(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Validate one housing recipe and derive its datums — builds no mesh.

    ``params`` is an authored spec dict (a spec ``kind`` key is ignored,
    missing keys fall back to :data:`BEARING_HOUSING_DEFAULTS`). Returns the
    normalised authored parameters, derived dimensions, wall/edge margins,
    the stable port list and the feature list. Raises
    :class:`BearingHousingInvalid` naming the computed margin that failed,
    so document reads can surface the diagnostic without building geometry.
    """
    supplied = dict(params or {})
    parameters: Dict[str, Any] = {
        **BEARING_HOUSING_DEFAULTS,
        **{key: value for key, value in supplied.items()
           if key in BEARING_HOUSING_DEFAULTS},
    }
    designation = str(parameters["bearing_designation"]).strip()
    if designation not in BEARINGS:
        raise BearingHousingInvalid(
            f"bearing_designation {designation!r} is not in the ISO 15 table "
            "(68/69/60/62/63 series, e.g. '6204'); the housing seat is "
            "generated from that envelope, so choose a tabulated designation"
        )
    fastener = str(parameters["mounting_fastener_size"]).strip().upper()
    if fastener not in BEARING_HOUSING_CLEARANCE_HOLE_MM:
        raise BearingHousingInvalid(
            f"mounting_fastener_size {fastener!r} has no clearance hole in "
            f"{sorted(BEARING_HOUSING_CLEARANCE_HOLE_MM)}; choose one of those "
            "so the mounting hole and the attached fastener stay consistent"
        )
    parameters["bearing_designation"] = designation
    parameters["mounting_fastener_size"] = fastener
    bore_d, bearing_od, bearing_width = (float(v) for v in BEARINGS[designation])
    numeric_keys = [key for key, value in BEARING_HOUSING_DEFAULTS.items()
                    if isinstance(value, float)]
    numbers = {name: _housing_number(parameters, name) for name in numeric_keys}
    parameters.update(numbers)
    # wall_thickness_mm is intentionally absent: the radial-wall check below
    # names the seat breakthrough (including a negative wall) specifically.
    for name in ("shoulder_depth_mm", "housing_depth_mm",
                 "shaft_height_mm", "base_length_mm", "base_width_mm",
                 "base_thickness_mm", "bolt_spacing_mm"):
        if numbers[name] <= 0:
            raise BearingHousingInvalid(
                f"{name}={numbers[name]:g} mm must be > 0 to describe a housing"
            )
    if numbers["shaft_clearance_mm"] < 0:
        raise BearingHousingInvalid(
            f"shaft_clearance_mm={numbers['shaft_clearance_mm']:g} mm must be "
            ">= 0 (it widens the through bore past the bearing bore)"
        )

    seat_d = bearing_od + numbers["seat_clearance_mm"]
    seat_r = seat_d / 2.0
    through_d = bore_d + 2.0 * numbers["shaft_clearance_mm"]
    boss_r = seat_r + numbers["wall_thickness_mm"]
    hole_d = BEARING_HOUSING_CLEARANCE_HOLE_MM[fastener]
    hole_r = hole_d / 2.0
    depth = numbers["housing_depth_mm"]
    shoulder_y = depth / 2.0 - numbers["shoulder_depth_mm"]
    margins = {
        "radial_wall_mm": numbers["wall_thickness_mm"],
        "bottom_wall_mm": numbers["shaft_height_mm"] - seat_r
        - numbers["base_thickness_mm"],
        "back_wall_mm": depth - numbers["shoulder_depth_mm"],
        "shoulder_land_mm": (seat_d - through_d) / 2.0,
        "boss_to_base_end_mm": numbers["base_length_mm"] / 2.0 - boss_r,
        "boss_to_base_side_mm": (numbers["base_width_mm"] - depth) / 2.0,
        "hole_edge_margin_mm": numbers["base_length_mm"] / 2.0
        - numbers["bolt_spacing_mm"] / 2.0 - hole_r,
        "hole_side_margin_mm": numbers["base_width_mm"] / 2.0 - hole_r,
        "hole_to_boss_mm": numbers["bolt_spacing_mm"] / 2.0 - hole_r - boss_r,
    }

    def fail(message: str) -> None:
        raise BearingHousingInvalid(message)

    if margins["radial_wall_mm"] < BEARING_HOUSING_MIN_WALL_MM:
        fail(
            f"wall_thickness_mm={numbers['wall_thickness_mm']:g} gives a radial "
            f"wall of {margins['radial_wall_mm']:g} mm around the bearing seat "
            f"(seat_diameter_mm={seat_d:g}), below the minimum "
            f"{BEARING_HOUSING_MIN_WALL_MM:g} mm — the seat would break through "
            "the boss wall; increase wall_thickness_mm"
        )
    if margins["bottom_wall_mm"] < BEARING_HOUSING_MIN_WALL_MM:
        fail(
            f"bearing seat ({designation}, seat_diameter_mm={seat_d:g}) breaks "
            f"through the bottom wall: bottom_wall_mm="
            f"{margins['bottom_wall_mm']:.4g} (shaft_height_mm="
            f"{numbers['shaft_height_mm']:g} - seat radius {seat_r:g} - "
            f"base_thickness_mm={numbers['base_thickness_mm']:g}) is below the "
            f"minimum {BEARING_HOUSING_MIN_WALL_MM:g} mm; increase "
            "shaft_height_mm, or choose a smaller bearing_designation / "
            "seat_clearance_mm"
        )
    if margins["shoulder_land_mm"] < BEARING_HOUSING_MIN_SHOULDER_LAND_MM:
        fail(
            f"bearing seat opens through the shoulder: shoulder_land_mm="
            f"{margins['shoulder_land_mm']:.4g} ((seat_diameter_mm={seat_d:g} - "
            f"through_bore_diameter_mm={through_d:g}) / 2) is below the minimum "
            f"{BEARING_HOUSING_MIN_SHOULDER_LAND_MM:g} mm; increase "
            "seat_clearance_mm or reduce shaft_clearance_mm"
        )
    if numbers["shoulder_depth_mm"] < bearing_width:
        fail(
            f"bearing {designation} (width {bearing_width:g} mm) does not fit "
            f"the seat: shoulder_depth_mm={numbers['shoulder_depth_mm']:g} "
            f"from the front face leaves it protruding "
            f"{bearing_width - numbers['shoulder_depth_mm']:.4g} mm; increase "
            "shoulder_depth_mm"
        )
    if margins["back_wall_mm"] < BEARING_HOUSING_MIN_WALL_MM:
        fail(
            f"shoulder_depth_mm={numbers['shoulder_depth_mm']:g} within "
            f"housing_depth_mm={depth:g} leaves a back_wall_mm of "
            f"{margins['back_wall_mm']:.4g} mm, below the minimum "
            f"{BEARING_HOUSING_MIN_WALL_MM:g} mm — the through bore would break "
            "through the back face; increase housing_depth_mm or reduce "
            "shoulder_depth_mm"
        )
    if margins["boss_to_base_end_mm"] < BEARING_HOUSING_MIN_EDGE_MM:
        fail(
            f"boss (outer radius {boss_r:g} mm from seat + wall_thickness_mm) "
            f"breaks through the base end: boss_to_base_end_mm="
            f"{margins['boss_to_base_end_mm']:.4g}; increase base_length_mm or "
            "reduce wall_thickness_mm / bearing_designation"
        )
    if margins["boss_to_base_side_mm"] < BEARING_HOUSING_MIN_EDGE_MM:
        fail(
            f"boss (housing_depth_mm={depth:g}) breaks through the base side: "
            f"boss_to_base_side_mm={margins['boss_to_base_side_mm']:.4g}; "
            "increase base_width_mm or reduce housing_depth_mm"
        )
    if margins["hole_edge_margin_mm"] < BEARING_HOUSING_MIN_EDGE_MM:
        fail(
            f"mounting hole breaks through the base end: hole_edge_margin_mm="
            f"{margins['hole_edge_margin_mm']:.4g} (base_length_mm/2 - "
            f"bolt_spacing_mm/2 - hole radius {hole_r:g}); increase "
            "base_length_mm or reduce bolt_spacing_mm"
        )
    if margins["hole_side_margin_mm"] < BEARING_HOUSING_MIN_EDGE_MM:
        fail(
            f"mounting hole breaks through the base side: hole_side_margin_mm="
            f"{margins['hole_side_margin_mm']:.4g}; increase base_width_mm"
        )
    if margins["hole_to_boss_mm"] < BEARING_HOUSING_MIN_EDGE_MM:
        fail(
            f"mounting hole breaks into the boss: hole_to_boss_mm="
            f"{margins['hole_to_boss_mm']:.4g} between the hole edge and the "
            f"boss wall (boss outer radius {boss_r:g} mm); increase "
            "bolt_spacing_mm or reduce wall_thickness_mm / bearing_designation"
        )

    def port(port_id: str, feature_id: str, kind: str, origin, axis,
             diameter=None) -> Dict[str, Any]:
        record: Dict[str, Any] = {
            "port_id": port_id,
            "feature_id": feature_id,
            "stable_ref": f"{feature_id}/{port_id}",
            "kind": kind,
            "origin_mm": [round(float(v), 4) for v in origin],
            "axis_local": [float(v) for v in axis],
        }
        if diameter is not None:
            record["diameter_mm"] = round(float(diameter), 4)
        return record

    half_spacing = numbers["bolt_spacing_mm"] / 2.0
    ports = [
        port("bearing_axis", "bearing_seat", "axis",
             (0.0, 0.0, numbers["shaft_height_mm"]), (0, 1, 0), seat_d),
        port("bearing_shoulder", "bearing_seat", "plane",
             (0.0, shoulder_y, numbers["shaft_height_mm"]), (0, 1, 0), seat_d),
        port("mounting_plane", "mounting_base", "plane",
             (0.0, 0.0, 0.0), (0, 0, 1)),
        port("mounting_hole_1", "mounting_holes", "axis",
             (-half_spacing, 0.0, 0.0), (0, 0, 1), hole_d),
        port("mounting_hole_2", "mounting_holes", "axis",
             (half_spacing, 0.0, 0.0), (0, 0, 1), hole_d),
    ]
    features = [
        {"feature_id": "mounting_base", "kind": "sketch_extrude",
         "parameters": {k: parameters[k] for k in
                        ("base_length_mm", "base_width_mm", "base_thickness_mm")}},
        {"feature_id": "boss_profile", "kind": "sketch_extrude",
         "parameters": {"wall_thickness_mm": numbers["wall_thickness_mm"],
                        "shaft_height_mm": numbers["shaft_height_mm"],
                        "housing_depth_mm": depth,
                        "boss_outer_diameter_mm": round(2.0 * boss_r, 4)}},
        {"feature_id": "bearing_seat", "kind": "counterbore_cut",
         "parameters": {"bearing_designation": designation,
                        "seat_diameter_mm": round(seat_d, 4),
                        "shoulder_depth_mm": numbers["shoulder_depth_mm"],
                        "bearing_width_mm": bearing_width}},
        {"feature_id": "through_bore", "kind": "hole_cut",
         "parameters": {"through_bore_diameter_mm": round(through_d, 4)}},
        {"feature_id": "mounting_holes", "kind": "hole_pattern_cut",
         "parameters": {"bolt_spacing_mm": numbers["bolt_spacing_mm"],
                        "mounting_hole_diameter_mm": hole_d,
                        "mounting_fastener_size": fastener}},
    ]
    derived_mm = {
        "seat_diameter_mm": round(seat_d, 4),
        "through_bore_diameter_mm": round(through_d, 4),
        "boss_outer_diameter_mm": round(2.0 * boss_r, 4),
        "boss_outer_radius_mm": round(boss_r, 4),
        "shoulder_y_mm": round(shoulder_y, 4),
        "mounting_hole_diameter_mm": hole_d,
        "bearing_bore_mm": bore_d,
        "bearing_od_mm": bearing_od,
        "bearing_width_mm": bearing_width,
    }
    bolt_length = round(numbers["base_thickness_mm"] + 20.0, 4)
    attached_fastener = {
        "part": "hex_bolt",
        "size": fastener,
        "port_id": "mounting_hole_1",
        "stable_ref": "mounting_holes/mounting_hole_1",
        "hole_diameter_mm": hole_d,
        "position_mm": [round(-half_spacing, 4), 0.0,
                        numbers["base_thickness_mm"]],
        "bolt_origin_mm": [round(-half_spacing, 4), 0.0,
                           round(numbers["base_thickness_mm"] - bolt_length, 4)],
        "bolt_length_mm": bolt_length,
        "axis_local": [0.0, 0.0, 1.0],
        "note": "hex-bolt shank coaxial with mounting_hole_1, head underside "
                "on the mounting-base top face",
    }
    recipe_hash = hashlib.sha256(
        json.dumps(parameters, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "parameters": parameters,
        "derived_mm": derived_mm,
        "margins_mm": {key: round(float(value), 4) for key, value in margins.items()},
        "ports": ports,
        "features": features,
        "attached_fastener": attached_fastener,
        "recipe_hash": recipe_hash,
        "family_id": BEARING_HOUSING_FAMILY_ID,
        "recipe_version": BEARING_HOUSING_RECIPE_VERSION,
    }


def _housing_cylinder_y(radius: float, y0: float, y1: float, z_centre: float,
                        sections: int = 72) -> trimesh.Trimesh:
    """Cutter cylinder along Y spanning y0..y1 at height z_centre."""
    mesh = trimesh.creation.cylinder(radius=radius, height=float(y1 - y0),
                                     sections=sections)
    mesh.apply_transform(
        trimesh.transformations.rotation_matrix(math.pi / 2.0, [1, 0, 0]))
    mesh.apply_translation([0.0, (y0 + y1) / 2.0, z_centre])
    return mesh


def build_bearing_housing(**params: Any):
    """Build the plummer-block housing mesh + datum metadata (19.001).

    Accepts the named recipe parameters of :data:`BEARING_HOUSING_DEFAULTS`
    (any subset; a spec ``kind`` key is ignored). The recipe is validated by
    :func:`bearing_housing_derived` first, so a negative wall or a seat that
    breaks through a wall raises HTTP 422 with the specific margin before
    any geometry is built or replaced.
    """
    try:
        derived = bearing_housing_derived(params)
    except BearingHousingInvalid as exc:
        raise HTTPException(422, str(exc)) from exc
    p = derived["parameters"]
    d = derived["derived_mm"]
    boss_r = d["boss_outer_radius_mm"]
    axis_z = p["shaft_height_mm"]
    depth = p["housing_depth_mm"]
    # The boss profile is embedded slightly into the base so the union is one
    # solid even when the bore bottom sits close to the base top.
    embed = min(2.0, p["base_thickness_mm"] / 2.0)
    z_bot = p["base_thickness_mm"] - embed

    half_l = p["base_length_mm"] / 2.0
    half_w = p["base_width_mm"] / 2.0
    base = _extrude(Polygon([(-half_l, -half_w), (half_l, -half_w),
                             (half_l, half_w), (-half_l, half_w)]),
                    p["base_thickness_mm"])

    profile_pts: List[Tuple[float, float]] = [(-boss_r, z_bot), (boss_r, z_bot),
                                              (boss_r, axis_z)]
    arc_steps = 24
    for i in range(1, arc_steps):
        ang = math.pi * i / arc_steps
        profile_pts.append((boss_r * math.cos(ang), axis_z + boss_r * math.sin(ang)))
    profile_pts.append((-boss_r, axis_z))
    boss = _extrude(_clean_poly(profile_pts), depth)
    # Sketch plane (X, profile-Z) extruded along local Z: rotate the profile
    # upright (local Y -> world Z, extrusion -> world -Y) and centre it.
    boss.apply_transform(
        trimesh.transformations.rotation_matrix(math.pi / 2.0, [1, 0, 0]))
    boss.apply_translation([0.0, depth / 2.0, 0.0])

    mesh = _union([base, boss])
    front_y = depth / 2.0
    mesh = _cut(mesh, _housing_cylinder_y(
        d["seat_diameter_mm"] / 2.0, front_y - p["shoulder_depth_mm"],
        front_y + 1.0, axis_z))
    mesh = _cut(mesh, _housing_cylinder_y(
        d["through_bore_diameter_mm"] / 2.0, -front_y - 1.0,
        d["shoulder_y_mm"] + 1.0, axis_z))
    hole_r = d["mounting_hole_diameter_mm"] / 2.0
    for hole_x in (-p["bolt_spacing_mm"] / 2.0, p["bolt_spacing_mm"] / 2.0):
        cutter = trimesh.creation.cylinder(
            radius=hole_r, height=p["base_thickness_mm"] + 2.0, sections=48)
        cutter.apply_translation([hole_x, 0.0, p["base_thickness_mm"] / 2.0])
        mesh = _cut(mesh, cutter)
    if not mesh.is_watertight or float(mesh.volume) <= 0:
        raise HTTPException(
            422,
            "invalid_bearing_housing: resulting solid is not a watertight "
            "positive-volume body; check the recipe margins",
        )

    attached_fastener = derived["attached_fastener"]
    meta = {
        "part": "bearing_housing",
        "family_id": derived["family_id"],
        "recipe_version": derived["recipe_version"],
        "recipe_hash": derived["recipe_hash"],
        **{key: p[key] for key in BEARING_HOUSING_DEFAULTS},
        **d,
        "margins_mm": derived["margins_mm"],
        "ports": derived["ports"],
        "features": derived["features"],
        "attached_fastener": attached_fastener,
        "source": "ISO 15 bearing envelope (BEARINGS table) · ISO 273 "
                  "medium-clearance mounting holes · SZM housing frame",
        "note": "plummer housing: seat counterbore from the +Y front face to "
                "shoulder_depth_mm, through bore to the back face, mounting "
                "plane is the z=0 base underside",
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Structural profiles & T-slot extrusions (exact polygon section properties)
# ---------------------------------------------------------------------------

def _poly_moments(pts: List[Tuple[float, float]]) -> Dict[str, float]:
    """Area + second moments about the polygon centroid (exact for polygons)."""
    n = len(pts)
    A = 0.0
    cx = cy = 0.0
    Ixx = Iyy = Ixy = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        cross = x1 * y2 - x2 * y1
        A += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
        Ixx += (y1 * y1 + y1 * y2 + y2 * y2) * cross
        Iyy += (x1 * x1 + x1 * x2 + x2 * x2) * cross
        Ixy += (x1 * y2 + 2 * x1 * y1 + 2 * x2 * y2 + x2 * y1) * cross
    A /= 2.0
    cx /= (6.0 * A)
    cy /= (6.0 * A)
    Ixx /= 12.0
    Iyy /= 12.0
    Ixy /= 24.0
    # shift to centroid
    Ixx -= A * cy * cy
    Iyy -= A * cx * cx
    Ixy -= A * cx * cy
    return {"A": A, "cx": cx, "cy": cy, "Ixx": Ixx, "Iyy": Iyy, "Ixy": Ixy}


def _ccw(pts):
    """Normalize ring winding to CCW (positive signed area)."""
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return pts if s >= 0 else list(pts)[::-1]


def _hollow_props(outer_pts, inner_pts) -> Dict[str, float]:
    """Composite (outer − inner) area moments about the combined centroid."""
    po = _poly_moments(_ccw(outer_pts))
    pi = _poly_moments(_ccw(inner_pts))
    A = po["A"] - pi["A"]
    cx = (po["A"] * po["cx"] - pi["A"] * pi["cx"]) / A
    cy = (po["A"] * po["cy"] - pi["A"] * pi["cy"]) / A

    def about_composite(p):
        return (p["Ixx"] + p["A"] * (p["cy"] - cy) ** 2,
                p["Iyy"] + p["A"] * (p["cx"] - cx) ** 2)

    Ixx_o, Iyy_o = about_composite(po)
    Ixx_i, Iyy_i = about_composite(pi)
    return {"A": A, "cx": cx, "cy": cy, "Ixx": Ixx_o - Ixx_i, "Iyy": Iyy_o - Iyy_i}


def _i_profile(h: float, b: float, tw: float, tf: float) -> List[Tuple[float, float]]:
    """I-section outline centred at origin (sharp corners; fillets omitted)."""
    return [
        (-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, -h / 2 + tf), (tw / 2, -h / 2 + tf),
        (tw / 2, h / 2 - tf), (b / 2, h / 2 - tf), (b / 2, h / 2), (-b / 2, h / 2),
        (-b / 2, h / 2 - tf), (-tw / 2, h / 2 - tf), (-tw / 2, -h / 2 + tf), (-b / 2, -h / 2 + tf),
    ]


def _circle_pts(r: float, n: int = 96, cx: float = 0.0, cy: float = 0.0):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
            for i in range(n)]


def profile_polygon(section: str) -> Tuple[Polygon, Dict[str, Any], str]:
    """section id -> (shapely polygon, table row, source)."""
    m = re.fullmatch(r"IPE(\d+)", section)
    if m and int(m.group(1)) in IPE:
        h, b, tw, tf, r = IPE[int(m.group(1))]
        return _clean_poly(_i_profile(h, b, tw, tf)), {"h": h, "b": b, "tw": tw, "tf": tf}, "EN 10034"
    m = re.fullmatch(r"HEA(\d+)", section)
    if m and int(m.group(1)) in HEA:
        h, b, tw, tf, r = HEA[int(m.group(1))]
        return _clean_poly(_i_profile(h, b, tw, tf)), {"h": h, "b": b, "tw": tw, "tf": tf}, "EN 10056-1"
    m = re.fullmatch(r"HEB(\d+)", section)
    if m and int(m.group(1)) in HEB:
        h, b, tw, tf, r = HEB[int(m.group(1))]
        return _clean_poly(_i_profile(h, b, tw, tf)), {"h": h, "b": b, "tw": tw, "tf": tf}, "EN 10056-1"
    m = re.fullmatch(r"UPN(\d+)", section)
    if m and int(m.group(1)) in UPN:
        h, b, tw, tf, r = UPN[int(m.group(1))]
        pts = [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, -h / 2 + tf), (tw / 2, -h / 2 + tf),
               (tw / 2, h / 2 - tf), (b / 2, h / 2 - tf), (b / 2, h / 2), (-b / 2, h / 2),
               (-b / 2, h / 2 - tf), (-tw / 2, h / 2 - tf), (-tw / 2, -h / 2 + tf), (-b / 2, -h / 2 + tf)]
        return _clean_poly(pts), {"h": h, "b": b, "tw": tw, "tf": tf}, "EN 10056-2"
    m = re.fullmatch(r"L(\d+)", section)
    if m and int(m.group(1)) in ANGLES:
        leg = float(m.group(1))
        t = ANGLES[int(m.group(1))]
        pts = [(0, 0), (leg, 0), (leg, t), (t, t), (t, leg), (0, leg)]
        # centre on centroid-ish for extrusion symmetry
        pts = [(x - leg / 2.0, y - leg / 2.0) for x, y in pts]
        return _clean_poly(pts), {"leg": leg, "t": t}, "EN 10056-1 equal angles"
    m = re.fullmatch(r"SHS(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", section, re.IGNORECASE)
    if m:
        a1, a2, t = float(m.group(1)), float(m.group(2)), float(m.group(3))
        if not math.isclose(a1, a2):
            raise HTTPException(422, "SHS must be square (e.g. SHS100x100x6)")
        a = a1
        if (a, t) not in SHS:
            raise HTTPException(422, f"SHS{a:g}x{a:g}x{t:g} not in table: "
                                     f"{[f'SHS{int(s)}x{int(s)}x{w:g}' for s, w in SHS]}")
        outer = _clean_poly([(-a / 2, -a / 2), (a / 2, -a / 2), (a / 2, a / 2), (-a / 2, a / 2)])
        ai = a - 2 * t
        inner = _clean_poly([(-ai / 2, -ai / 2), (ai / 2, -ai / 2), (ai / 2, ai / 2), (-ai / 2, ai / 2)])
        return outer.difference(inner), {"a": a, "t": t}, "EN 10219/10210"
    m = re.fullmatch(r"RHS(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", section, re.IGNORECASE)
    if m:
        h, b, t = float(m.group(1)), float(m.group(2)), float(m.group(3))
        if (h, b, t) not in RHS:
            raise HTTPException(422, f"RHS{h:g}x{b:g}x{t:g} not in table")
        outer = _clean_poly([(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)])
        hi, bi = h - 2 * t, b - 2 * t
        inner = _clean_poly([(-bi / 2, -hi / 2), (bi / 2, -hi / 2), (bi / 2, hi / 2), (-bi / 2, hi / 2)])
        return outer.difference(inner), {"h": h, "b": b, "t": t}, "EN 10219/10210"
    m = re.fullmatch(r"CHS(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", section, re.IGNORECASE)
    if m:
        od, t = float(m.group(1)), float(m.group(2))
        if (od, t) not in CHS:
            raise HTTPException(422, f"CHS{od:g}x{t:g} not in table")
        outer = _clean_poly(_circle_pts(od / 2.0))
        inner = _clean_poly(_circle_pts(od / 2.0 - t))
        return outer.difference(inner), {"od": od, "t": t}, "EN 10219/10220"
    raise HTTPException(422, f"unknown section '{section}'")


def build_profile(section: str, length: float):
    if length <= 0 or length > 3000:
        raise HTTPException(422, "profile length 1..3000 mm")
    poly, row, source = profile_polygon(section)
    coords = list(poly.exterior.coords)
    holes = [list(r.coords) for r in poly.interiors]
    props = _hollow_props(coords, holes[0]) if holes else _poly_moments(_ccw(coords))
    mesh = _extrude(poly, length)
    A = props["A"]
    ys = [p[1] for p in coords]
    xs = [p[0] for p in coords]
    Wxx = props["Ixx"] / max(abs(min(ys)), abs(max(ys)), 1e-9)
    Wyy = props["Iyy"] / max(abs(min(xs)), abs(max(xs)), 1e-9)
    meta = {
        "section": section, "length_mm": length, **row,
        "area_mm2": round(A, 2),
        "Ixx_cm4": round(props["Ixx"] / 1e4, 2),
        "Iyy_cm4": round(props["Iyy"] / 1e4, 2),
        "Wxx_cm3": round(Wxx / 1e3, 2),
        "Wyy_cm3": round(Wyy / 1e3, 2),
        "r_gyration_mm": round(math.sqrt(max(props["Ixx"], props["Iyy"]) / A), 2),
        "mass_kg_per_m_steel": round(A * 7.85e-3, 3),
        "note": "fillets/root radii approximated sharp; properties exact for the polygon",
        "source": source,
    }
    return mesh, meta


def build_tslot(size: int, length: float, center_bore: float):
    if size not in T_SLOT:
        raise HTTPException(422, f"size must be one of {sorted(T_SLOT)}")
    if length <= 0 or length > 3000:
        raise HTTPException(422, "length 1..3000 mm")
    # size codes are profile sides in hundredths of mm (4040 -> 40 mm), NOT mm
    a = float(size // 100)
    w = T_SLOT[size]
    poly = Polygon([(-a / 2, -a / 2), (a / 2, -a / 2), (a / 2, a / 2), (-a / 2, a / 2)])
    opening_d = 0.16 * a
    cavity_d = 0.12 * a
    # cavity must stay narrower than the central core it borders, or the
    # four-face cuts would slice the corner blocks free (MultiPolygon -> core only)
    cavity_w = min(1.5 * w, 2.0 * (a / 2 - opening_d - cavity_d - 0.5))
    for rot in (0, 90, 180, 270):
        rad = math.radians(rot)

        def place(x, y):
            return (x * math.cos(rad) - y * math.sin(rad), x * math.sin(rad) + y * math.cos(rad))

        # slot on +Y face, rotated
        opening = Polygon([place(-w / 2, a / 2 - opening_d), place(w / 2, a / 2 - opening_d),
                           place(w / 2, a / 2 + 0.5), place(-w / 2, a / 2 + 0.5)])
        cav_y0 = a / 2 - opening_d - cavity_d
        cavity = Polygon([place(-cavity_w / 2, cav_y0), place(cavity_w / 2, cav_y0),
                          place(cavity_w / 2, cav_y0 + cavity_d), place(-cavity_w / 2, cav_y0 + cavity_d)])
        poly = poly.difference(opening).difference(cavity)
    if poly.geom_type == "MultiPolygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    if center_bore > 0:
        # the web between the four cavities is the wall a centre bore must fit
        # inside; larger values cut the section into islands and used to fail
        # later with "'MultiPolygon' object has no attribute 'exterior'".
        web_clear = a / 2 - opening_d - cavity_d
        max_bore = 2.0 * max(web_clear - 0.5, 0.0)
        if center_bore > max_bore:
            raise HTTPException(
                422,
                f"centre bore {center_bore:g} mm is too large for a {a:g} mm T-slot "
                f"profile: keep it at or below {max_bore:g} mm",
            )
        poly = poly.difference(Point(0, 0).buffer(center_bore / 2.0, resolution=32))
        if poly.geom_type != "Polygon":
            raise HTTPException(
                422,
                f"centre bore {center_bore:g} mm splits the {a:g} mm profile section",
            )
    if poly.is_empty or poly.geom_type != "Polygon":
        raise HTTPException(422, "T-slot section is empty or multipart after boring")
    mesh = _extrude(poly, length)
    ext = list(poly.exterior.coords)
    if poly.interiors:
        props = _hollow_props(ext, list(poly.interiors[0].coords))
    else:
        props = _poly_moments(_ccw(ext))
    meta = {
        "size": f"{size}x{size}", "profile_mm": a, "slot_width_mm": w, "length_mm": length,
        "center_bore_mm": center_bore, "area_mm2": round(props["A"], 2),
        "mass_kg_per_m_alu": round(props["A"] * 2.7e-3, 3),
        "note": "generic solid-web T-slot approximation (aluminium 2.7 g/cm3) — "
                "real extrusions are hollow and ~2-3x lighter; check datasheet",
        "source": "generic T-slot extrusion practice",
    }
    return mesh, meta


# ---------------------------------------------------------------------------
# Spec models (added to the kernel's Spec union by main.py)
# ---------------------------------------------------------------------------

class ThreadSpec(BaseModel):
    kind: Literal["thread"] = "thread"
    size: str = Field(default="M8", max_length=64)
    starts: Literal[1] = 1
    length: float = Field(default=30.0, gt=0, le=400, allow_inf_nan=False)
    profile: Literal["iso", "trapezoidal", "acme"] = "iso"
    left_hand: bool = False
    display: ThreadDisplay = "helical"
    tolerance_class: str | None = Field(default=None, max_length=16)


class FastenerSpec(BaseModel):
    kind: Literal["fastener"] = "fastener"
    part: Literal["hex_bolt", "hex_nut", "washer", "shcs", "set_screw", "threaded_rod"]
    size: str = Field(default="M8", max_length=64)
    starts: Literal[1] = 1
    length: float = Field(default=40.0, gt=0, le=400, allow_inf_nan=False)
    left_hand: bool = False
    display: ThreadDisplay = "helical"
    tolerance_class: str | None = Field(default=None, max_length=16)
    thread: Literal["full", "partial", "none"] = "partial"
    prop_class: Literal["4.6", "5.8", "8.8", "10.9", "12.9"] = "8.8"
    point: Literal["cone", "cup", "dog", "flat"] = "cone"


class GearSpec(BaseModel):
    kind: Literal["gear"] = "gear"
    module: float = 2.0
    teeth: int = 24
    pressure_angle_deg: float = 20.0
    face_width: float = 12.0
    bore: float = 0.0
    keyway: bool = False
    backlash_mm: float = 0.0


class GearPairSpec(BaseModel):
    kind: Literal["gear_pair"] = "gear_pair"
    module: float = 2.0
    z1: int = 20
    z2: int = 40
    pressure_angle_deg: float = 20.0
    face_width: float = 12.0
    bore1: float = 10.0
    bore2: float = 12.0
    keyway: bool = False
    backlash_mm: float = 0.1


class SprocketSpec(BaseModel):
    kind: Literal["sprocket"] = "sprocket"
    chain: str = "#40"
    teeth: int = 19
    thickness: float = 6.0
    bore: float = 0.0


class PulleySpec(BaseModel):
    kind: Literal["pulley"] = "pulley"
    system: str = "HTD-5M"
    teeth: int = 30
    width: float = 11.0
    bore: float = 8.0
    flanges: bool = False


class ShaftSpec(BaseModel):
    kind: Literal["shaft"] = "shaft"
    d1: float = 20.0
    l1: float = 80.0
    d2: float = 0.0
    l2: float = 0.0
    d3: float = 0.0
    l3: float = 0.0
    chamfer: float = 1.0
    key_seg: int = 0          # 0 = none, 1..3 segment index
    key_z: float = 10.0       # absolute z of keyway start
    key_len: float = 0.0      # 0 = none
    thread_len: float = 0.0   # 0 = none
    thread_profile: Literal["iso", "trapezoidal"] = "iso"


class SpringSpec(BaseModel):
    kind: Literal["spring"] = "spring"
    d_wire: float = 2.0
    D_mean: float = 16.0
    free_length: float = 40.0
    coils_active: float = 6.0
    end_type: Literal["plain", "squared", "squared_ground"] = "squared_ground"
    hooks: bool = False
    G_mpa: float = 79300.0


class BearingSpec(BaseModel):
    kind: Literal["bearing"] = "bearing"
    designation: str = "6204"


class BearingHousingSpec(BaseModel):
    """Editable plummer-block housing around a bearing seat (19.001).

    Field defaults are the single BEARING_HOUSING_DEFAULTS recipe; coupled
    wall/edge limits are validated by bearing_housing_derived with a named
    margin, so those windows stay generous on purpose.
    """

    kind: Literal["bearing_housing"] = "bearing_housing"
    bearing_designation: str = Field(default=BEARING_HOUSING_DEFAULTS["bearing_designation"], max_length=16)
    seat_clearance_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["seat_clearance_mm"], ge=-5, le=80, allow_inf_nan=False)
    wall_thickness_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["wall_thickness_mm"], gt=0, le=80, allow_inf_nan=False)
    shaft_clearance_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["shaft_clearance_mm"], ge=0, le=20, allow_inf_nan=False)
    shoulder_depth_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["shoulder_depth_mm"], gt=0, le=200, allow_inf_nan=False)
    housing_depth_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["housing_depth_mm"], gt=0, le=300, allow_inf_nan=False)
    shaft_height_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["shaft_height_mm"], gt=0, le=400, allow_inf_nan=False)
    base_length_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["base_length_mm"], gt=0, le=1000, allow_inf_nan=False)
    base_width_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["base_width_mm"], gt=0, le=1000, allow_inf_nan=False)
    base_thickness_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["base_thickness_mm"], gt=0, le=200, allow_inf_nan=False)
    bolt_spacing_mm: float = Field(default=BEARING_HOUSING_DEFAULTS["bolt_spacing_mm"], gt=0, le=900, allow_inf_nan=False)
    mounting_fastener_size: Literal["M6", "M8", "M10"] = "M8"


class ProfileSpec(BaseModel):
    kind: Literal["profile"] = "profile"
    section: str = "IPE200"
    length: float = 300.0


class TSlotSpec(BaseModel):
    kind: Literal["tslot"] = "tslot"
    size: int = 4040
    length: float = 300.0
    center_bore: float = 0.0


STANDARD_SPEC_KINDS = (ThreadSpec, FastenerSpec, GearSpec, GearPairSpec, SprocketSpec,
                       PulleySpec, ShaftSpec, SpringSpec, BearingSpec, BearingHousingSpec,
                       ProfileSpec, TSlotSpec)


def build_standard(spec):
    """Dispatch a standard-part spec to its builder. Returns (mesh, meta)."""
    if isinstance(spec, ThreadSpec):
        return thread_solid(spec.size, spec.length, spec.profile, spec.left_hand, display=spec.display)
    if isinstance(spec, FastenerSpec):
        if spec.part == "hex_bolt":
            return build_hex_bolt(spec.size, spec.length, spec.thread, spec.prop_class, spec.left_hand, spec.display)
        if spec.part == "hex_nut":
            return build_hex_nut(spec.size, spec.left_hand, spec.display)
        if spec.part == "washer":
            return build_washer(spec.size)
        if spec.part == "shcs":
            return build_shcs(spec.size, spec.length, spec.thread, spec.left_hand, spec.display)
        if spec.part == "set_screw":
            return build_set_screw(spec.size, spec.length, spec.point, spec.left_hand, spec.display)
        # threaded_rod
        return thread_solid(spec.size, spec.length, left_hand=spec.left_hand, display=spec.display)
    if isinstance(spec, GearSpec):
        return build_gear(spec.module, spec.teeth, spec.pressure_angle_deg,
                          spec.face_width, spec.bore, spec.keyway, spec.backlash_mm)
    if isinstance(spec, GearPairSpec):
        return build_gear_pair(spec.module, spec.z1, spec.z2, spec.pressure_angle_deg,
                               spec.face_width, spec.bore1, spec.bore2, spec.keyway,
                               spec.backlash_mm)
    if isinstance(spec, SprocketSpec):
        return build_sprocket(spec.chain, spec.teeth, spec.thickness, spec.bore)
    if isinstance(spec, PulleySpec):
        return build_pulley(spec.system, spec.teeth, spec.width, spec.bore, spec.flanges)
    if isinstance(spec, ShaftSpec):
        return build_shaft(spec.d1, spec.l1, spec.d2, spec.l2, spec.d3, spec.l3,
                           spec.chamfer, spec.key_seg, spec.key_z, spec.key_len,
                           spec.thread_len, spec.thread_profile)
    if isinstance(spec, SpringSpec):
        return build_spring(spec.d_wire, spec.D_mean, spec.free_length,
                            spec.coils_active, spec.end_type, spec.hooks, spec.G_mpa)
    if isinstance(spec, BearingSpec):
        return build_bearing(spec.designation)
    if isinstance(spec, BearingHousingSpec):
        return build_bearing_housing(**{
            key: getattr(spec, key) for key in BEARING_HOUSING_DEFAULTS
        })
    if isinstance(spec, ProfileSpec):
        return build_profile(spec.section, spec.length)
    if isinstance(spec, TSlotSpec):
        return build_tslot(spec.size, spec.length, spec.center_bore)
    raise HTTPException(422, f"not a standard-part spec: {type(spec).__name__}")


# ---------------------------------------------------------------------------
# Catalog + presets for the frontend
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Catalogue option sets — generated from the same schema the builders read.
#
# Advertised designations are derived from the same dimension tables the
# builders consume, so a table row and a catalogue option cannot drift apart.
# ---------------------------------------------------------------------------

_METRIC_SIZES = [f"M{k}" for k in (3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 27, 30, 33, 36)]
_THREAD_SIZES = _METRIC_SIZES + ["M8x1", "M10x1.25", "M12x1.5", "M12x1.25", "M16x1.5",
                                 "M20x1.5", "M24x2", "M30x2", "M36x2",
                                 "1/4-20", "5/16-18", "3/8-16", "7/16-14", "1/2-13",
                                 "5/8-11", "3/4-10", "1-8", "1/4-28", "3/8-24",
                                 "1/2-20", "5/8-18", "3/4-16", "1-12"]


def _thread_sort_key(designation: str) -> Tuple[int, float, int, float]:
    """Order thread designations metric first, then by diameter, then pitch."""
    s = designation.strip().upper()
    m = re.fullmatch(r"M(\d+(?:\.\d+)?)(?:X(\d+(?:\.\d+)?))?", s)
    if m:
        return (0, float(m.group(1)), 0, -float(m.group(2) or 0.0))
    d, p = thread_diameter_pitch(designation)
    return (1, d, 1 if "-" in s and not s.startswith("#") else 0, p)


def _designation_sort_key(designation: str) -> Tuple:
    try:
        return _thread_sort_key(designation)
    except HTTPException:  # pragma: no cover - defensive for non-thread tables
        return (2, 0.0, 0, 0.0)


def _thread_sizes_for(table: Dict[str, Any]) -> List[str]:
    """Designations each head/body table and the thread pitch table can build.

    Coarse head/body tables also admit their supported fine-pitch thread forms;
    head dimensions are keyed by nominal diameter while pitch is resolved by
    ``thread_diameter_pitch``. Geometry builders remain the final authority.
    """
    candidates: List[str] = []
    for key in table:
        candidates.append(key)
        base = thread_base_designation(key)
        if base in METRIC_PITCH:
            candidates.extend(fine for fine in FINE_PITCH if thread_base_designation(fine) == base)
    options: List[str] = []
    seen = set()
    for candidate in candidates:
        try:
            diameter, pitch = thread_diameter_pitch(candidate)
        except HTTPException:
            continue
        identity = (round(diameter, 9), round(pitch, 9))
        if identity in seen:
            continue
        seen.add(identity)
        options.append(candidate)
    return sorted(options, key=_designation_sort_key)


def hex_bolt_size_options() -> List[str]:
    """Hex-bolt designations with a real head table (metric and inch)."""
    return _thread_sizes_for({**HEX_BOLT_HEAD, **HEX_BOLT_HEAD_IMPERIAL})


def hex_nut_size_options() -> List[str]:
    return _thread_sizes_for({**HEX_NUT, **HEX_NUT_IMPERIAL})


def washer_size_options() -> List[str]:
    return _thread_sizes_for({**WASHER_125A, **WASHER_B18_22_1})


def shcs_size_options() -> List[str]:
    return _thread_sizes_for({**SHCS, **SHCS_IMPERIAL})


def set_screw_size_options() -> List[str]:
    return _thread_sizes_for({k: True for k in SET_SCREW_METRIC_SIZES
                              + SET_SCREW_IMPERIAL_SIZES})


def threaded_rod_size_options() -> List[str]:
    """Every resolvable thread designation — threaded rod has no head table."""
    return _thread_sizes_for({**METRIC_PITCH, **FINE_PITCH, **IMPERIAL_THREAD})


# Length windows are part of the same contract: the UI slider and the builder
# validation both read these, so an advertised range cannot exceed the builder.
_THREADED_ROD_LENGTH_MM = (5.0, 400.0)
# Hard primitive bound for thread_solid; the rod window above is the narrower
# catalogue promise validated on the API surface.
_THREAD_LENGTH_LIMIT_MM = (0.1, 600.0)
HEX_BOLT_LENGTH_MM = (8.0, 400.0)
SHCS_LENGTH_MM = (8.0, 300.0)
SET_SCREW_LENGTH_MM = (5.0, 100.0)

def _n(key, label, default, mn, mx, step, unit="mm"):
    return {"key": key, "label": label, "type": "number", "default": default,
            "min": mn, "max": mx, "step": step, "unit": unit}

def _s(key, label, options, default):
    return {"key": key, "label": label, "type": "select",
            "options": [{"value": o, "label": o} for o in options], "default": default}

def _b(key, label, default):
    return {"key": key, "label": label, "type": "bool", "default": default}


def _thread_display_params(tolerance_class: str):
    options = ["", tolerance_class] if tolerance_class else [""]
    return [_b("left_hand", "Left-hand", False),
            _s("display", "Thread geometry", ["helical", "simplified"], "helical"),
            _s("tolerance_class", "Declared thread class (blank = unknown)", options, "")]


def _profile_options() -> List[str]:
    opts = [f"IPE{k}" for k in IPE] + [f"HEA{k}" for k in HEA] + [f"HEB{k}" for k in HEB] \
        + [f"UPN{k}" for k in UPN] + [f"L{k}" for k in ANGLES] \
        + [f"SHS{int(a)}x{int(a)}x{w:g}" for a, w in SHS] \
        + [f"RHS{int(h)}x{int(b)}x{t:g}" for h, b, t in RHS] \
        + [f"CHS{od:g}x{t:g}" for od, t in CHS]
    return opts


CATALOG: Dict[str, List[Dict[str, Any]]] = {
    "Fasteners": [
        {"part": "hex_bolt", "spec_kind": "fastener", "label": "Hex bolt (partial/full thread)",
         "source": "ISO 4017 / DIN 933 head · DIN 931 thread len · ISO 898-1 class",
         "params": [
             _s("size", "Thread size", hex_bolt_size_options(), "M8"),
             _n("length", "Under-head length", 40, *HEX_BOLT_LENGTH_MM, 5),
             _s("thread", "Thread coverage", ["full", "partial", "none"], "partial"),
             _s("prop_class", "Property class", list(BOLT_CLASS), "8.8"),
             *_thread_display_params("6g"),
         ]},
        {"part": "hex_nut", "spec_kind": "fastener", "label": "Hex nut (tapped)",
         "source": "ISO 4032 / DIN 934",
         "params": [_s("size", "Thread size", hex_nut_size_options(), "M8"), *_thread_display_params("6H")]},
        {"part": "washer", "spec_kind": "fastener", "label": "Flat washer",
         "source": "DIN 125A (metric) · ASME B18.22.1 (inch)",
         "params": [_s("size", "Thread size", washer_size_options(), "M8")]},
        {"part": "shcs", "spec_kind": "fastener", "label": "Socket head cap screw",
         "source": "ISO 4762 / DIN 912",
         "params": [
             _s("size", "Thread size", shcs_size_options(), "M8"),
             _n("length", "Under-head length", 30, *SHCS_LENGTH_MM, 5),
             _s("thread", "Thread coverage", ["full", "partial", "none"], "partial"),
             *_thread_display_params("6g"),
         ]},
        {"part": "set_screw", "spec_kind": "fastener", "label": "Set screw (grub)",
         "source": "DIN 913/914",
         "params": [
             _s("size", "Thread size", set_screw_size_options(), "M6"),
             _n("length", "Length", 10, *SET_SCREW_LENGTH_MM, 1),
             _s("point", "Point", ["cone", "cup", "dog", "flat"], "cone"),
             *_thread_display_params("6g"),
         ]},
        {"part": "threaded_rod", "spec_kind": "thread", "label": "Threaded rod / stud",
         "source": "Forge metric and unified size tables · helical or smooth mesh proxy",
         "params": [
             _s("size", "Thread size", threaded_rod_size_options(), "M8"),
             _n("length", "Length", 60, *_THREADED_ROD_LENGTH_MM, 5),
             _s("profile", "Thread form", ["iso", "trapezoidal", "acme"], "iso"),
             *_thread_display_params("6g"),
         ]},
    ],
    "Power transmission": [
        {"part": "gear", "spec_kind": "gear", "label": "Involute spur gear",
         "source": "20 deg full-depth involute (AGMA 2001 conventions)",
         "params": [
             _s("module", "Module (mm)", ["0.5", "0.75", "1", "1.25", "1.5", "2", "2.5",
                                          "3", "4", "5", "6", "8", "10"], "2"),
             _n("teeth", "Teeth z", 24, 10, 300, 1, ""),
             _s("pressure_angle_deg", "Pressure angle", ["14.5", "20", "25"], "20"),
             _n("face_width", "Face width", 12, 2, 120, 1),
             _n("bore", "Bore (0 = solid)", 10, 0, 200, 0.5),
             _b("keyway", "Bore keyway (DIN 6885)", False),
             _n("backlash_mm", "Backlash", 0.0, 0.0, 1.0, 0.05),
         ]},
        {"part": "gear_pair", "spec_kind": "gear_pair", "label": "Meshing gear pair",
         "source": "phased involute pair — zero-interference mesh at centre distance",
         "params": [
             _s("module", "Module (mm)", ["1", "1.5", "2", "2.5", "3", "4", "5"], "2"),
             _n("z1", "Teeth (pinion)", 20, 10, 200, 1, ""),
             _n("z2", "Teeth (wheel)", 40, 10, 200, 1, ""),
             _n("face_width", "Face width", 12, 2, 120, 1),
             _n("bore1", "Bore pinion", 10, 0, 100, 0.5),
             _n("bore2", "Bore wheel", 12, 0, 100, 0.5),
             _n("backlash_mm", "Backlash", 0.1, 0.0, 1.0, 0.05),
         ]},
        {"part": "sprocket", "spec_kind": "sprocket", "label": "Roller-chain sprocket",
         "source": "ISO 606 approximate tooth form",
         "params": [
             _s("chain", "Chain", list(CHAIN), "#40"),
             _n("teeth", "Teeth", 19, 9, 120, 1, ""),
             _n("thickness", "Thickness", 6, 2, 30, 0.5),
             _n("bore", "Bore (0 = solid)", 12, 0, 100, 0.5),
         ]},
        {"part": "pulley", "spec_kind": "pulley", "label": "Timing pulley",
         "source": "HTD/T/AT/XL/L/H courses (simplified teeth)",
         "params": [
             _s("system", "Belt system", list(TIMING), "HTD-5M"),
             _n("teeth", "Teeth", 30, 8, 200, 1, ""),
             _n("width", "Width", 11, 4, 60, 1),
             _n("bore", "Bore (0 = solid)", 8, 0, 60, 0.5),
             _b("flanges", "Retaining flanges", False),
         ]},
        {"part": "bearing", "spec_kind": "bearing", "label": "Deep-groove ball bearing",
         "source": "ISO 15 boundary dimensions",
         "params": [_s("designation", "Designation", sorted(BEARINGS), "6204")]},
        {"part": "bearing_housing", "spec_kind": "bearing_housing", "label": "Bearing housing (plummer block)",
         "source": "ISO 15 bearing seat · ISO 273 clearance holes · SZM housing frame",
         "params": [
             _s("bearing_designation", "Bearing designation", list(BEARING_HOUSING_DESIGNATIONS), "6204"),
             _n("seat_clearance_mm", "Seat clearance on bearing OD", 0.0, -1, 5, 0.1),
             _n("wall_thickness_mm", "Boss wall thickness", 9, 2, 25, 0.5),
             _n("shaft_clearance_mm", "Shaft clearance (per side)", 2, 0, 10, 0.5),
             _n("shoulder_depth_mm", "Shoulder depth from front face", 22, 5, 80, 1),
             _n("housing_depth_mm", "Housing depth", 36, 10, 120, 1),
             _n("shaft_height_mm", "Shaft height above mounting plane", 54, 20, 200, 1),
             _n("base_length_mm", "Base length", 160, 100, 400, 5),
             _n("base_width_mm", "Base width", 90, 50, 300, 5),
             _n("base_thickness_mm", "Base thickness", 10, 4, 50, 1),
             _n("bolt_spacing_mm", "Bolt spacing", 120, 60, 220, 5),
             _s("mounting_fastener_size", "Mounting fastener", list(BEARING_HOUSING_CLEARANCE_HOLE_MM), "M8"),
         ]},
        {"part": "spring", "spec_kind": "spring", "label": "Helical compression spring",
         "source": "k = G·d⁴/(8·D³·Na); squared & ground ends",
         "params": [
             _n("d_wire", "Wire diameter", 2.0, 0.3, 20, 0.1),
             _n("D_mean", "Mean coil diameter", 16.0, 2.0, 200, 0.5),
             _n("free_length", "Free length", 40.0, 5.0, 500, 1),
             _n("coils_active", "Active coils", 6.0, 1.0, 30, 0.5, ""),
             _s("end_type", "Ends", ["plain", "squared", "squared_ground"], "squared_ground"),
             _b("hooks", "Extension-spring hooks", False),
             _n("G_mpa", "Shear modulus", 79300.0, 1000.0, 300000.0, 100.0, "MPa"),
         ]},
    ],
    "Shafts & structural": [
        {"part": "shaft", "spec_kind": "shaft", "label": "Stepped shaft (keyway + thread)",
         "source": "DIN 6885-1 keyways · 45° chamfers",
         "params": [
             _n("d1", "Segment 1 dia", 20, 3, 300, 0.5),
             _n("l1", "Segment 1 length", 80, 5, 1000, 5),
             _n("d2", "Segment 2 dia (0=off)", 0, 0, 300, 0.5),
             _n("l2", "Segment 2 length", 0, 0, 1000, 5),
             _n("d3", "Segment 3 dia (0=off)", 0, 0, 300, 0.5),
             _n("l3", "Segment 3 length", 0, 0, 1000, 5),
             _n("chamfer", "Chamfer", 1.0, 0.0, 5.0, 0.5),
             _n("key_seg", "Keyway segment (0=off)", 0, 0, 3, 1, ""),
             _n("key_z", "Keyway start z", 10.0, 0.0, 1000, 1),
             _n("key_len", "Keyway length (0=off)", 0.0, 0.0, 200, 1),
             _n("thread_len", "End thread length (0=off)", 0.0, 0.0, 100, 1),
             _s("thread_profile", "End thread form", ["iso", "trapezoidal"], "iso"),
         ]},
        {"part": "profile", "spec_kind": "profile", "label": "Structural profile",
         "source": "EN 10034/10056/10219 — I, A, Ixx/Iyy computed from polygon",
         "params": [
             _s("section", "Section", _profile_options(), "IPE200"),
             _n("length", "Length", 300, 1, 3000, 10),
         ]},
        {"part": "tslot", "spec_kind": "tslot", "label": "T-slot extrusion",
         "source": "generic T-slot practice (check extruder datasheet)",
         "params": [
             _s("size", "Size", [str(k) for k in T_SLOT], "4040"),
             _n("length", "Length", 300, 1, 3000, 10),
             _n("center_bore", "Centre bore (0=none)", 0, 0, 30, 0.5),
         ]},
    ],
}


# Machine-oriented presets: complete specs the workbench can drop in.
def _presets() -> List[Dict[str, Any]]:
    return [
        {"label": "Spur gear pair m2 z20/z40",
         "note": "i = 2.0, centre distance 60 mm, phased mesh",
         "spec": {"kind": "gear_pair", "module": 2.0, "z1": 20, "z2": 40,
                  "pressure_angle_deg": 20.0, "face_width": 12.0,
                  "bore1": 10.0, "bore2": 12.0, "keyway": False, "backlash_mm": 0.1}},
        {"label": "M10 bolted joint (plate+washer+bolt+nut)",
         "note": "DIN 125A washer, ISO 4017 bolt 8.8, ISO 4032 nut",
         "spec": {"kind": "assembly", "items": [
             {"label": "plate 60x40x8 ⌀11",
              "spec": {"kind": "boolean", "op": "cut",
                       "a": {"kind": "box", "length": 60, "width": 40, "height": 8},
                       "b": {"kind": "cylinder", "radius": 5.5, "height": 20}},
              "x": 0, "y": 0, "z": -4},
             {"label": "washer DIN 125A M10",
              "spec": {"kind": "fastener", "part": "washer", "size": "M10"},
              "x": 0, "y": 0, "z": 0},
             {"label": "hex bolt M10x40 8.8",
              "spec": {"kind": "fastener", "part": "hex_bolt", "size": "M10",
                       "length": 40, "thread": "partial", "prop_class": "8.8"},
              "x": 0, "y": 0, "z": -38},
             {"label": "hex nut M10",
              "spec": {"kind": "fastener", "part": "hex_nut", "size": "M10"},
              "x": 0, "y": 0, "z": -16.4},
         ]}},
        {"label": "Bearing shaft (⌀20 shaft + 2×6204 + gear)",
         "note": "6204 bearings (20×47×14) + m1.5 z36 gear on ⌀20 shaft",
         "spec": {"kind": "assembly", "items": [
             {"label": "shaft ⌀20×90",
              "spec": {"kind": "shaft", "d1": 20, "l1": 90, "chamfer": 1.0},
              "x": 0, "y": 0, "z": 0},
             {"label": "bearing 6204 (near)",
              "spec": {"kind": "bearing", "designation": "6204"},
              "x": 0, "y": 0, "z": 8},
             {"label": "bearing 6204 (far)",
              "spec": {"kind": "bearing", "designation": "6204"},
              "x": 0, "y": 0, "z": 68},
             {"label": "gear m1.5 z36 bore20",
              "spec": {"kind": "gear", "module": 1.5, "teeth": 36,
                       "pressure_angle_deg": 20.0, "face_width": 15.0,
                       "bore": 20.0, "keyway": False},
              "x": 0, "y": 0, "z": 45},
         ]}},
        {"label": "Bearing housing 6204 + M8 bolt",
         "note": "plummer housing, ISO 15 6204 seat (axis z=54); M8 hex bolt coaxial with mounting_hole_1 at x=-60",
         "spec": {"kind": "assembly", "items": [
             {"label": "bearing housing 6204",
              "spec": {"kind": "bearing_housing", "bearing_designation": "6204"},
              "x": 0, "y": 0, "z": 0},
             {"label": "hex bolt M8x30 8.8",
              "spec": {"kind": "fastener", "part": "hex_bolt", "size": "M8",
                       "length": 30, "thread": "partial", "prop_class": "8.8"},
              "x": -60, "y": 0, "z": -20},
         ]}},
        {"label": "T-slot gantry post (2× 4040)",
         "note": "vertical post 300 + horizontal arm 400",
         "spec": {"kind": "assembly", "items": [
             {"label": "post 4040×300",
              "spec": {"kind": "tslot", "size": 4040, "length": 300, "center_bore": 0},
              "x": 0, "y": 0, "z": 0},
             {"label": "arm 4040×400",
              "spec": {"kind": "tslot", "size": 4040, "length": 400, "center_bore": 0},
              "x": 0, "y": 0, "z": 320, "ry": 90},
         ]}},
        {"label": "Tr10×2 lead screw",
         "note": "trapezoidal lead-screw thread (ISO 2904 form)",
         "spec": {"kind": "thread", "size": "M10", "length": 120,
                  "profile": "trapezoidal", "left_hand": False}},
        {"label": "Flange bolt circle (8× M10, ⌀120 PCD)",
         "note": "pattern-cut ⌀11 holes + patterned bolt array — clash-clean",
         "spec": {"kind": "assembly", "items": [
             {"label": "flange ⌀160×12 with 8×⌀11 holes",
              "spec": {"kind": "pattern",
                       "base": {"kind": "cylinder", "radius": 80, "height": 12},
                       "cutter": {"kind": "cylinder", "radius": 5.5, "height": 30},
                       "pattern": {"mode": "polar", "count": 8, "circle_radius": 60}},
              "x": 0, "y": 0, "z": 0},
             {"label": "hub ⌀40/⌀20×30",
              "spec": {"kind": "tube", "outer_radius": 20, "inner_radius": 10,
                       "height": 30},
              "x": 0, "y": 0, "z": 21},
             {"label": "hex bolt M10×30 8.8",
              "spec": {"kind": "fastener", "part": "hex_bolt", "size": "M10",
                       "length": 30, "thread": "partial", "prop_class": "8.8"},
              "x": 0, "y": 0, "z": -24,
              "pattern": {"mode": "polar", "count": 8, "radius": 60}},
         ]}},
    ]


SOURCES = [
    "ISO 261/262/68-1 (metric threads)", "ISO 898-1 (bolt classes)",
    "ISO 4014/4017, DIN 931/933 (hex bolts)", "ISO 4032/DIN 934 (nuts)",
    "DIN 125A (washers)", "ISO 4762/DIN 912 (SHCS)", "DIN 913/914 (set screws)",
    "DIN 6885-1 (keys & keyways)", "ISO 15 (ball bearing dims)",
    "AGMA 2001 / ISO 21771 (involute gears)", "ISO 606 (roller chain)",
    "HTD/T/AT/XL/L/H belt courses", "EN 10034 (IPE)", "EN 10056 (HEA/HEB/UPN/L)",
    "EN 10219/10210/10220 (RHS/SHS/CHS)", "ISO 2904 (trapezoidal lead screws)",
    "ASME B18.2.1 (inch hex cap screws)", "ASME B18.2.2 (inch hex nuts)",
    "ANSI/ASME B18.22.1 (inch type A washers)", "ASME B18.3 (inch socket head cap screws)",
]


# ---------------------------------------------------------------------------
# Part-source provenance and redistribution rights (12.002)
#
# Every catalogue part and every imported table/asset/dataset carries a
# provenance record: author, upstream URL, revision, file hash, SPDX
# expression or documented terms, attribution, allowed uses and review
# state. A citation to a standard/edition alone never grants rights —
# approval requires an explicit allowed use, license evidence and a
# matching content hash. Unreviewed content stays outside distributable
# packs while its citation remains available.
#
# Reuse notes
# -----------
# * SPDX validation is an independent implementation inspired by
#   ``tools-python`` ``validate_full_spdx_document``
#   (``src/spdx_tools/spdx/validation/document_validator.py`` at
#   ``cef432adee09dbff2eedf7e33e4aa8be7c11ccfd``, Apache-2.0, blob
#   ``71fe591205cbc166f50852d6ce851336a0a26bda``). We do **not** import
#   ``spdx_tools``; we validate the license *expression* syntax and the
#   manifest-level invariants (unique part ids, DESCRIBES-style coverage)
#   needed for part-source rights. Rejected behavior: full SPDX document
#   parsing (tag-value, RDF, JSON) and file-level SPDX parsing — out of
#   scope for this offline check.
#
# * Lookup-row tracing is inspired by FreeCAD_FastenersWB ``FindClosest``
#   (``ScrewMaker.py`` at ``101c030a2d86cd9481f981e7efb92a7313135356``,
#   LGPL-2.1, blob ``4da015aec08dca8325540e9e83681400287c45b7``). That
#   function searches ``FsData[type + "def"]`` CSV tables for the closest
#   diameter/length/width. We trace each SZM catalogue part to its
#   FastenersWB type and CSV data file (see ``FASTENERSWB_TRACE``) and
#   index the table license separately. We do **not** copy FastenersWB
#   code or CSV data; SZM tables are original work derived from the
#   cited ISO/DIN/ASME standards, so no LGPL obligations attach to them.
#   Rejected behavior: importing FastenersWB CSV rows or its ``FindClosest``
#   implementation — the trace is recorded for provenance only.
# ---------------------------------------------------------------------------

#: Uses a part source may be allowed for. Mirrors the combined product
#: check: local, export, redistribution and training uses.
ALLOWED_USES: Tuple[str, ...] = ("local", "export", "redistribute", "train")

#: Permission values per use. ``unknown`` cannot proceed (conservative).
PERMISSION_VALUES: Tuple[str, ...] = ("allowed", "denied", "unknown")

#: Review states for a provenance record.
REVIEW_STATES: Tuple[str, ...] = ("unreviewed", "reviewed", "approved", "rejected")

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# Small allow-list of SPDX identifiers seen in part-source manifests.
# Well-formed but unlisted identifiers are syntactically valid; the
# validator notes them as unrecognized so custom terms are preserved
# alongside SPDX (see the asset contract).
_KNOWN_SPDX_IDS = frozenset({
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "GPL-2.0-only",
    "GPL-3.0-only", "LGPL-2.1-only", "LGPL-3.0-only", "MPL-2.0",
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0", "ISC",
    "Unlicense", "0BSD", "Zlib", "EPL-2.0", "EUPL-1.2", "Artistic-2.0",
    "LicenseRef-Other", "NONE", "NOASSERTION",
})
_SPDX_ID_RE = re.compile(r"^[A-Za-z0-9\-\.\+]+$")
_SPDX_OPERATORS = frozenset({"AND", "OR", "WITH", "(", ")"})


def is_valid_sha256(value: Any) -> bool:
    """Return True iff *value* is a 64-char lowercase hex SHA-256."""
    return isinstance(value, str) and bool(_SHA256_RE.match(value))


def sha256_hex(data: bytes) -> str:
    """Return lowercase hex SHA-256 of *data*."""
    return hashlib.sha256(data).hexdigest()


def validate_spdx_expression(expr: Optional[str]) -> Tuple[bool, str]:
    """Validate an SPDX license expression string.

    Independent subset inspired by tools-python
    ``validate_full_spdx_document`` (Apache-2.0): checks expression
    syntax (identifiers + AND/OR/WITH/parens) and identifier format.
    Well-formed but unrecognized identifiers yield ``ok=True`` with a
    reason noting they are not in the known set — callers preserve
    custom terms alongside SPDX in that case.
    """
    if expr is None:
        return False, "missing SPDX expression"
    if not isinstance(expr, str):
        return False, f"SPDX expression must be a string, got {type(expr).__name__}"
    text = expr.strip()
    if not text:
        return False, "empty SPDX expression"
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    if not tokens:
        return False, "empty SPDX expression"
    depth = 0
    for tok in tokens:
        if tok == "(":
            depth += 1
        elif tok == ")":
            depth -= 1
            if depth < 0:
                return False, "unbalanced parentheses in SPDX expression"
    if depth != 0:
        return False, "unbalanced parentheses in SPDX expression"
    unrecognized: List[str] = []
    for tok in tokens:
        if tok in _SPDX_OPERATORS:
            continue
        if tok.startswith("LicenseRef-") or tok.startswith("DocumentRef-"):
            if not _SPDX_ID_RE.match(tok):
                return False, f"invalid SPDX identifier: {tok!r}"
            continue
        if not _SPDX_ID_RE.match(tok):
            return False, f"invalid SPDX identifier: {tok!r}"
        if tok not in _KNOWN_SPDX_IDS and tok not in ("AND", "OR", "WITH"):
            unrecognized.append(tok)
    if unrecognized:
        uniq = sorted(set(unrecognized))
        return True, f"valid SPDX syntax; unrecognized identifiers: {', '.join(uniq)}"
    return True, "valid SPDX expression"


def _normalize_allowed_uses(raw: Any) -> Dict[str, str]:
    """Normalize an allowed-uses dict to all four uses.

    Missing uses default to ``unknown`` (cannot proceed). Invalid
    values default to ``unknown``. Extra keys are ignored.
    """
    out: Dict[str, str] = {}
    if not isinstance(raw, dict):
        return {u: "unknown" for u in ALLOWED_USES}
    for use in ALLOWED_USES:
        val = raw.get(use, "unknown")
        out[use] = val if val in PERMISSION_VALUES else "unknown"
    return out


def validate_part_source(record: Dict[str, Any]) -> List[str]:
    """Validate one provenance record; return deterministic diagnostics.

    Checks identity (part id, standard citation), provenance fields
    (author, upstream URL, revision), license evidence (SPDX expression
    or documented terms + license evidence), file hash format, allowed
    uses, review state, and the approval invariants (approved records
    must carry evidence and a valid hash when content is imported).
    A citation alone never grants rights: a record with only a standard
    citation and no allowed use / evidence is reported, not approved.
    """
    if not isinstance(record, dict):
        return ["record must be an object"]
    diagnostics: List[str] = []
    part = str(record.get("part", ""))
    if not part:
        diagnostics.append("missing part id")
    standard = str(record.get("standard", ""))
    if not standard:
        diagnostics.append(f"{part or '<unknown>'}: missing standard citation")
    if not str(record.get("author", "")).strip():
        diagnostics.append(f"{part}: missing author")
    upstream = str(record.get("upstream_url", "")).strip()
    if not upstream:
        diagnostics.append(f"{part}: missing upstream_url")
    elif not upstream.startswith(("https://", "http://")):
        diagnostics.append(f"{part}: upstream_url must be http(s)")
    if not str(record.get("revision", "")).strip():
        diagnostics.append(f"{part}: missing revision")
    spdx = record.get("spdx_expression")
    terms = record.get("terms")
    if spdx is not None:
        ok, reason = validate_spdx_expression(spdx)
        if not ok:
            diagnostics.append(f"{part}: invalid SPDX expression: {reason}")
    elif not (isinstance(terms, str) and terms.strip()):
        diagnostics.append(f"{part}: missing SPDX expression and documented terms")
    if not str(record.get("attribution", "")).strip():
        diagnostics.append(f"{part}: missing attribution")
    allowed = _normalize_allowed_uses(record.get("allowed_uses"))
    if all(v == "unknown" for v in allowed.values()):
        diagnostics.append(f"{part}: no allowed use granted (citation alone never grants rights)")
    review_state = str(record.get("review_state", ""))
    if review_state not in REVIEW_STATES:
        diagnostics.append(f"{part}: invalid review_state {review_state!r}")
    content_imported = bool(record.get("content_imported", False))
    file_hash = record.get("file_hash")
    if content_imported and not is_valid_sha256(file_hash):
        diagnostics.append(f"{part}: content imported but file_hash is not a valid SHA-256")
    if file_hash is not None and not is_valid_sha256(file_hash):
        diagnostics.append(f"{part}: file_hash is not a valid SHA-256")
    approved_hash = record.get("approved_hash")
    if approved_hash is not None and not is_valid_sha256(approved_hash):
        diagnostics.append(f"{part}: approved_hash is not a valid SHA-256")
    if review_state == "approved":
        evidence = record.get("license_evidence")
        if not (isinstance(evidence, str) and evidence.strip()):
            diagnostics.append(f"{part}: approved but missing license_evidence")
        if content_imported and not is_valid_sha256(file_hash):
            diagnostics.append(f"{part}: approved but content hash missing/invalid")
        if is_valid_sha256(file_hash) and is_valid_sha256(approved_hash) and file_hash != approved_hash:
            diagnostics.append(f"{part}: approved_hash does not match file_hash (approval invalidated)")
    return sorted(diagnostics)


def is_approved_for_use(
    record: Dict[str, Any],
    use: str,
    actual_bytes: Optional[bytes] = None,
) -> Tuple[bool, str]:
    """Decide whether *record* is approved for *use*.

    Approval requires ALL of: review_state ``approved``, the use
    ``allowed``, a valid SPDX expression or documented terms, license
    evidence present, and (when content is imported) a valid file hash
    matching the approved hash and the actual bytes. A changed hash or
    absent license evidence invalidates approval. A citation alone
    never grants rights.

    Returns ``(approved, reason)``.
    """
    if use not in ALLOWED_USES:
        return False, f"unknown use {use!r}; expected one of {ALLOWED_USES}"
    if not isinstance(record, dict):
        return False, "record must be an object"
    part = str(record.get("part", "<unknown>"))
    if str(record.get("review_state", "")) != "approved":
        return False, f"{part}: review_state is {record.get('review_state')!r}, not approved"
    allowed = _normalize_allowed_uses(record.get("allowed_uses"))
    if allowed[use] != "allowed":
        return False, f"{part}: {use} is {allowed[use]}, not allowed"
    spdx = record.get("spdx_expression")
    terms = record.get("terms")
    if spdx is not None:
        ok, reason = validate_spdx_expression(spdx)
        if not ok:
            return False, f"{part}: invalid SPDX expression: {reason}"
    elif not (isinstance(terms, str) and terms.strip()):
        return False, f"{part}: missing SPDX expression and documented terms"
    evidence = record.get("license_evidence")
    if not (isinstance(evidence, str) and evidence.strip()):
        return False, f"{part}: absent license evidence invalidates approval"
    file_hash = record.get("file_hash")
    approved_hash = record.get("approved_hash")
    if bool(record.get("content_imported", False)):
        if not is_valid_sha256(file_hash):
            return False, f"{part}: content imported but file hash missing/invalid"
        if is_valid_sha256(approved_hash) and approved_hash != file_hash:
            return False, f"{part}: changed asset hash invalidates approval"
        if actual_bytes is not None and sha256_hex(bytes(actual_bytes)) != file_hash:
            return False, f"{part}: actual content hash does not match file_hash"
    return True, f"{part}: approved for {use}"


def _catalogue_provenance() -> List[Dict[str, Any]]:
    """Provenance records for every catalogue part.

    SZM dimension tables are original work authored in this repository
    from the cited ISO/DIN/ASME standard *facts*; no third-party table
    or drawing was imported. The standards themselves are cited, not
    redistributed. Each record therefore carries SZM's own MIT terms
    for the table data, with the standard citation as attribution.
    """
    szm_upstream = "https://github.com/Enigmaticzain/szm_forge"
    szm_revision = "d460619d3b59452c34334a6e7846a3cb313b80fb"
    # part -> (standard citation, attribution suffix)
    standards_by_part: Dict[str, Tuple[str, str]] = {
        "hex_bolt": ("ISO 4014/4017, DIN 931/933; ISO 898-1; ISO 261/262",
                     "ISO 4017 / DIN 933 head, DIN 931 thread length, ISO 898-1 classes"),
        "hex_nut": ("ISO 4032, DIN 934", "ISO 4032 / DIN 934"),
        "washer": ("DIN 125A; ANSI/ASME B18.22.1", "DIN 125A (metric), ASME B18.22.1 (inch)"),
        "shcs": ("ISO 4762, DIN 912; ASME B18.3", "ISO 4762 / DIN 912, ASME B18.3"),
        "set_screw": ("DIN 913/914", "DIN 913/914"),
        "threaded_rod": ("ISO 261/262/68-1; ASME B1.1", "ISO 68-1 basic profile"),
        "gear": ("AGMA 2001, ISO 21771", "AGMA 2001 involute conventions"),
        "gear_pair": ("AGMA 2001, ISO 21771", "AGMA 2001 involute conventions"),
        "sprocket": ("ISO 606", "ISO 606 roller chain"),
        "pulley": ("HTD/T/AT/XL/L/H belt courses", "Belt-maker course values"),
        "bearing": ("ISO 15", "ISO 15 boundary dimensions"),
        "bearing_housing": ("ISO 15; ISO 273",
                            "ISO 15 bearing seat, ISO 273 medium-clearance holes; SZM housing frame"),
        "spring": ("Helical spring formula k = G·d⁴/(8·D³·Na)", "Round-wire helical formula"),
        "shaft": ("DIN 6885-1", "DIN 6885-1 keyways"),
        "profile": ("EN 10034, EN 10056, EN 10219/10210/10220",
                    "EN 10034/10056/10219 section dimensions"),
        "tslot": ("Generic T-slot extrusion practice", "Generic T-slot practice"),
    }
    records: List[Dict[str, Any]] = []
    for entries in CATALOG.values():
        for entry in entries:
            part = entry["part"]
            standard, attribution = standards_by_part.get(
                part, ("SZM Forge original", "SZM Forge original work"))
            records.append({
                "part": part,
                "standard": standard,
                "edition": "unverified",
                "author": "SZM Forge",
                "supplier": "SZM Forge",
                "upstream_url": f"{szm_upstream}/blob/{szm_revision}/cad_service/standard_parts.py",
                "revision": szm_revision,
                "file_hash": None,
                "content_imported": False,
                "spdx_expression": "MIT",
                "terms": None,
                "attribution": f"SZM Forge original table data; standard facts per {attribution}",
                "allowed_uses": {u: "allowed" for u in ALLOWED_USES},
                "review_state": "approved",
                "license_evidence": f"{szm_upstream}/blob/{szm_revision}/LICENSE",
                "approved_hash": None,
                "dependencies": [],
                "per_file_terms": {},
                "edition_verified": False,
                "note": "Original table data; standard cited, not redistributed. "
                        "Edition verification pending; does not block redistribution of facts.",
            })
    return records


#: Trace from SZM catalogue parts to FreeCAD_FastenersWB lookup rows and
#: their actual CSV data files. FastenersWB ``FindClosest`` searches
#: ``FsData[type + "def"]`` tables loaded from per-standard CSV files.
#: SZM does not import these files; the trace records the upstream type,
#: data file and license so a reviewer can verify no LGPL data was copied.
#: License: LGPL-2.1 — "check each file and table" (see upstream LICENSE).
FASTENERSWB_TRACE: Dict[str, Dict[str, Any]] = {
    "hex_bolt": {"fastenerswb_type": "DIN933 / ISO4017",
                 "data_file": "DIN933.csv / ISO4017.csv",
                 "lookup": 'FsData["DIN933def"] / FsData["ISO4017def"]',
                 "license": "LGPL-2.1 (check each file and table)",
                 "imported": False},
    "hex_nut": {"fastenerswb_type": "ISO4032 / DIN934",
                "data_file": "ISO4032.csv / DIN934.csv",
                "lookup": 'FsData["ISO4032def"] / FsData["DIN934def"]',
                "license": "LGPL-2.1 (check each file and table)",
                "imported": False},
    "washer": {"fastenerswb_type": "DIN125A",
               "data_file": "DIN125A.csv",
               "lookup": 'FsData["DIN125Adef"]',
               "license": "LGPL-2.1 (check each file and table)",
               "imported": False},
    "shcs": {"fastenerswb_type": "ISO4762",
             "data_file": "ISO4762.csv",
             "lookup": 'FsData["ISO4762def"]',
             "license": "LGPL-2.1 (check each file and table)",
             "imported": False},
    "set_screw": {"fastenerswb_type": "ISO4026..ISO4029",
                  "data_file": "ISO4026.csv .. ISO4029.csv",
                  "lookup": 'FsData["ISO4026def"] .. FsData["ISO4029def"]',
                  "license": "LGPL-2.1 (check each file and table)",
                  "imported": False},
    "threaded_rod": {"fastenerswb_type": "ThreadedRod",
                     "data_file": "ThreadedRod.csv",
                     "lookup": 'FsData["ThreadedRoddef"]',
                     "license": "LGPL-2.1 (check each file and table)",
                     "imported": False},
}


def synthetic_family() -> List[Dict[str, Any]]:
    """Original synthetic family for contract tests (12.002).

    Three records with real content bytes and hashes:
    * ``synthetic_allowed`` — redistributable (MIT, all uses allowed).
    * ``synthetic_noncommercial`` — noncommercial only (CC-BY-NC-4.0).
    * ``synthetic_unknown`` — no grant (unknown, unreviewed).
    The bytes are original SZM test data; hashes are computed from them.
    """
    allowed_bytes = b"SZM synthetic allowed definition v1\nM8 hex bolt nominal table\n"
    noncommercial_bytes = b"SZM synthetic noncommercial definition v1\nM10 nut nominal table\n"
    unknown_bytes = b"SZM synthetic unknown definition v1\nM12 washer nominal table\n"
    return [
        {
            "part": "synthetic_allowed",
            "standard": "Synthetic family (original, no standard)",
            "edition": "v1",
            "author": "SZM Forge (synthetic test data)",
            "supplier": "SZM Forge",
            "upstream_url": "https://github.com/Enigmaticzain/szm_forge",
            "revision": "synthetic-v1",
            "file_hash": sha256_hex(allowed_bytes),
            "content_imported": True,
            "spdx_expression": "MIT",
            "terms": None,
            "attribution": "SZM Forge synthetic test data (MIT)",
            "allowed_uses": {u: "allowed" for u in ALLOWED_USES},
            "review_state": "approved",
            "license_evidence": "https://github.com/Enigmaticzain/szm_forge/blob/main/LICENSE",
            "approved_hash": sha256_hex(allowed_bytes),
            "dependencies": [],
            "per_file_terms": {},
            "content_bytes": allowed_bytes,
        },
        {
            "part": "synthetic_noncommercial",
            "standard": "Synthetic family (original, no standard)",
            "edition": "v1",
            "author": "SZM Forge (synthetic test data)",
            "supplier": "SZM Forge",
            "upstream_url": "https://github.com/Enigmaticzain/szm_forge",
            "revision": "synthetic-v1",
            "file_hash": sha256_hex(noncommercial_bytes),
            "content_imported": True,
            "spdx_expression": "CC-BY-NC-4.0",
            "terms": "Creative Commons Attribution-NonCommercial 4.0",
            "attribution": "SZM Forge synthetic test data (CC-BY-NC-4.0)",
            "allowed_uses": {"local": "allowed", "export": "allowed",
                             "redistribute": "denied", "train": "unknown"},
            "review_state": "approved",
            "license_evidence": "https://creativecommons.org/licenses/by-nc/4.0/",
            "approved_hash": sha256_hex(noncommercial_bytes),
            "dependencies": [],
            "per_file_terms": {},
            "content_bytes": noncommercial_bytes,
        },
        {
            "part": "synthetic_unknown",
            "standard": "Synthetic family (original, no standard)",
            "edition": "v1",
            "author": "unknown",
            "supplier": "unknown",
            "upstream_url": "https://github.com/Enigmaticzain/szm_forge",
            "revision": "synthetic-v1",
            "file_hash": sha256_hex(unknown_bytes),
            "content_imported": True,
            "spdx_expression": None,
            "terms": None,
            "attribution": "unknown; review required",
            "allowed_uses": {u: "unknown" for u in ALLOWED_USES},
            "review_state": "unreviewed",
            "license_evidence": "",
            "approved_hash": None,
            "dependencies": [],
            "per_file_terms": {},
            "content_bytes": unknown_bytes,
        },
    ]


def part_source_manifest(
    records: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Machine-readable part-source manifest.

    Returns ``{schema, records, fastenerswb_trace, synthetic_family}``
    where each record carries its provenance, validation diagnostics
    and per-use approval decisions. Deterministic ordering.
    """
    if records is None:
        records = _catalogue_provenance()
    manifest_records: List[Dict[str, Any]] = []
    for record in sorted(records, key=lambda r: str(r.get("part", ""))):
        diagnostics = validate_part_source(record)
        decisions = {
            use: {"approved": is_approved_for_use(record, use)[0],
                  "reason": is_approved_for_use(record, use)[1]}
            for use in ALLOWED_USES
        }
        public = {k: v for k, v in record.items() if k != "content_bytes"}
        manifest_records.append({
            **public,
            "diagnostics": diagnostics,
            "decisions": decisions,
        })
    return {
        "schema": "szm.part-source-manifest/1",
        "records": manifest_records,
        "fastenerswb_trace": FASTENERSWB_TRACE,
        "synthetic_family": [r["part"] for r in synthetic_family()],
    }


def filter_pack_records(
    records: List[Dict[str, Any]],
    use: str = "redistribute",
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Split *records* into (included, excluded) for *use*.

    Only records approved for *use* are included. Excluded records
    retain their citations (part, standard, attribution) so the
    citation remains available without the content.
    """
    if use not in ALLOWED_USES:
        raise ValueError(f"unknown use {use!r}; expected one of {ALLOWED_USES}")
    included: List[Dict[str, Any]] = []
    excluded: List[Dict[str, Any]] = []
    for record in sorted(records, key=lambda r: str(r.get("part", ""))):
        approved, reason = is_approved_for_use(record, use)
        if approved:
            included.append(record)
        else:
            excluded.append({
                "part": record.get("part", ""),
                "standard": record.get("standard", ""),
                "attribution": record.get("attribution", ""),
                "review_state": record.get("review_state", ""),
                "reason": reason,
            })
    return included, excluded


def build_notice(records: List[Dict[str, Any]]) -> str:
    """Generate the NOTICE text from included *records*.

    Deterministic: sorted by part id, one block per record with
    attribution, SPDX/terms, hashes and allowed uses. The notice
    survives packaging because it is generated from the same records
    that gate the pack.
    """
    lines = [
        "SZM Forge — Part Source Notice",
        "==============================",
        "",
        "This notice lists the part definitions, meshes and data included",
        "in this distributable pack, with their attribution and terms.",
        "Excluded (unreviewed/restricted) content is not included; its",
        "citation remains available in the manifest.",
        "",
    ]
    for record in sorted(records, key=lambda r: str(r.get("part", ""))):
        part = str(record.get("part", ""))
        lines.append(f"Part: {part}")
        lines.append(f"  Standard: {record.get('standard', '')}")
        lines.append(f"  Author: {record.get('author', '')}")
        lines.append(f"  Attribution: {record.get('attribution', '')}")
        spdx = record.get("spdx_expression")
        terms = record.get("terms")
        if spdx is not None:
            lines.append(f"  SPDX: {spdx}")
        if isinstance(terms, str) and terms.strip():
            lines.append(f"  Terms: {terms}")
        if record.get("file_hash"):
            lines.append(f"  SHA-256: {record['file_hash']}")
        if record.get("upstream_url"):
            lines.append(f"  Upstream: {record['upstream_url']} @ {record.get('revision', '')}")
        allowed = _normalize_allowed_uses(record.get("allowed_uses"))
        lines.append("  Allowed uses: " + ", ".join(
            f"{u}={allowed[u]}" for u in ALLOWED_USES))
        lines.append("")
    return "\n".join(lines)


def build_pack(
    records: List[Dict[str, Any]],
    use: str = "redistribute",
) -> Dict[str, Any]:
    """Build a distributable pack for *use* from *records*.

    Returns ``{schema, use, manifest, notice, included, excluded,
    included_bytes}``. ``included_bytes`` maps part id to the exact
    approved content bytes (or empty for catalogue originals with no
    imported content). Only approved records reach the pack; the
    notice is generated from the included records.
    """
    included, excluded = filter_pack_records(records, use=use)
    included_bytes: Dict[str, str] = {}
    for record in included:
        raw = record.get("content_bytes")
        if isinstance(raw, (bytes, bytearray)):
            included_bytes[str(record.get("part", ""))] = bytes(raw).decode("utf-8", errors="replace")
    manifest = part_source_manifest(included)
    notice = build_notice(included)
    return {
        "schema": "szm.part-pack/1",
        "use": use,
        "manifest": manifest,
        "notice": notice,
        "included": [str(r.get("part", "")) for r in included],
        "excluded": excluded,
        "included_bytes": included_bytes,
    }


# ---------------------------------------------------------------------------
# Machine-readable catalogue option sets
#
# Consumers that cannot render the full UI schema (contract tests, scripting,
# acceptance fixtures, the workbench's pre-flight check) read these directly.
# Every list here is produced by the same generator the CATALOG uses, so the
# endpoint and the human-facing select cannot disagree.
# ---------------------------------------------------------------------------

_CATALOG_OPTION_SETS: Dict[str, Any] = {
    "fastener.hex_bolt.size": hex_bolt_size_options,
    "fastener.hex_nut.size": hex_nut_size_options,
    "fastener.washer.size": washer_size_options,
    "fastener.shcs.size": shcs_size_options,
    "fastener.set_screw.size": set_screw_size_options,
    "fastener.threaded_rod.size": threaded_rod_size_options,
}

_CATALOG_RANGES: Dict[str, Tuple[float, float]] = {
    "fastener.hex_bolt.length": HEX_BOLT_LENGTH_MM,
    "fastener.shcs.length": SHCS_LENGTH_MM,
    "fastener.set_screw.length": SET_SCREW_LENGTH_MM,
    "fastener.threaded_rod.length": _THREADED_ROD_LENGTH_MM,
}


def catalog_option_sets() -> Dict[str, List[str]]:
    """Generated option lists, keyed '<category>.<part>.<param>'."""
    return {key: list(fn()) for key, fn in _CATALOG_OPTION_SETS.items()}


def catalog_parameter_ranges() -> Dict[str, Dict[str, float]]:
    """Builder-backed numeric windows, keyed '<category>.<part>.<param>'."""
    return {key: {"min": lo, "max": hi} for key, (lo, hi) in _CATALOG_RANGES.items()}

def m8_trace_records():
    """Trace existing nominal geometry values, not certified standard limits."""
    base = "https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/standard_parts.py"
    source = {"url": base, "revision": "01ec4673050d1b47bb5f8c9ba3a04b2523cbda41",
              "attribution": "SZM Forge existing standard_parts tables", "rights": "unknown; review required",
              "upstream_revision": None}
    def record(value):
        return {"nominal": value, "unit": "mm", "limits": None, "measured": None,
                "derived": None, "source": source}
    def part(standard, fields):
        return {"designation": "M8", "standard_reference": standard, "property_class": None,
                "grade": None, "temperature_range_C": None,
                "parameters": {name: record(value) for name, value in fields.items()}}
    fixture_source = {"url": "https://github.com/Enigmaticzain/szm_forge/blob/348d560d3f4a54a01407f6afa309eeafca1a8ba9/agent_plans/75-day-plan/assignments/002-build-a-metrology-fixture-other-agents-can-run.md",
                      "revision": "348d560d3f4a54a01407f6afa309eeafca1a8ba9",
                      "attribution": "Assignment 002 design input", "rights": "unknown; review required", "upstream_revision": None}
    def fixture_record(value):
        return {**record(value), "source": fixture_source}
    return {
        "fixture_plate": {"designation": "M8 fixture plate", "standard_reference": None,
                          "property_class": None, "grade": None, "temperature_range_C": None,
                          "parameters": {name: fixture_record(value) for name, value in
                                         {"length": 100, "width": 60, "thickness": 6, "hole_diameter": 9}.items()}},
        "hex_bolt": part("ISO 4017 / DIN 933 (edition unverified)",
                         {"diameter": 8.0, "pitch": METRIC_PITCH["M8"],
                          "head_across_flats": HEX_BOLT_HEAD["M8"][0], "head_height": HEX_BOLT_HEAD["M8"][1]}),
        "hex_nut": part("ISO 4032 / DIN 934 (typical, edition unverified)",
                        {"diameter": 8.0, "pitch": METRIC_PITCH["M8"],
                         "across_flats": HEX_NUT["M8"][0], "height": HEX_NUT["M8"][1]}),
        "washer": part("DIN 125A (edition unverified)",
                       dict(zip(("bore", "outside_diameter", "thickness"), WASHER_125A["M8"]))),
    }


# ---------------------------------------------------------------------------
# Offline searchable catalogue — assignment 21.001
#
# The offline picker must "select precise, buildable variants quickly even
# when the machine has no network". This section turns the same CATALOG
# dimension tables the builder reads into flat *variant records* — one row per
# selectable option of every select parameter — so a SQLite FTS5 index can be
# built once (cold) and queried offline. Nothing here keeps a second size
# table: the records are generated from the option lists the builder validates
# against, so an advertised variant is buildable by construction (verified by
# the catalogue-to-build contract sweep in ``main.catalog_contract``).
#
# A variant carries normalized *family / unit / designation / diameter / pitch
# / material* keys so a query for "M8 × 1.25" filters out the same-diameter
# fine-pitch "M8x1" record (exact pitch, never a silent substitution). The
# closest-size idea from FreeCAD_FastenersWB ``FindClosest`` is reused as an
# *explicit suggestion* only: when an exact pitch is missing we surface the
# same-diameter alternatives rather than substituting one.
# ---------------------------------------------------------------------------

_CATALOGUE_UNIT = "mm"  # the whole catalogue is expressed in millimetres


def _variant_family(spec_kind: str, param_key: str, value: str) -> str:
    """Normalized family key for a selectable option.

    Keeps the search/filter vocabulary stable regardless of the human label:
    thread sizes collapse to ``metric_thread``/``inch_thread``, fastener
    property classes to ``fastener_grade``, gear/chain/belt selects to their
    family, bearings to ``bearing``, profiles to ``profile``, and anything
    else to ``component``.
    """
    key = str(value).strip().upper()
    if param_key in {"size", "designation"} and key.startswith("M"):
        return "metric_thread"
    if param_key in {"size", "designation"} and ("-" in key or "/" in key):
        return "inch_thread"
    if param_key == "prop_class":
        return "fastener_grade"
    if param_key in {"module"}:
        return "gear_module"
    if param_key == "chain":
        return "chain"
    if param_key == "system":
        return "belt_system"
    if param_key == "section":
        return "profile"
    if spec_kind == "bearing":
        return "bearing"
    if spec_kind == "bearing_housing":
        return "bearing_housing"
    if spec_kind in {"gear", "gear_pair"}:
        return "gear"
    if spec_kind == "sprocket":
        return "sprocket"
    if spec_kind == "pulley":
        return "pulley"
    if spec_kind == "spring":
        return "spring"
    if spec_kind == "shaft":
        return "shaft"
    if spec_kind == "profile" or spec_kind == "tslot":
        return "profile"
    return "component"


def _designation_and_thread(spec_kind: str, param_key: str, value: str):
    """Return ``(designation, diameter_mm, pitch_mm)`` for a variant value.

    Thread-like designations are parsed with the same ``thread_diameter_pitch``
    the builder uses so the index and the builder agree on diameter/pitch.
    Non-thread values get ``designation == value`` and no numeric thread keys.
    """
    text = str(value).strip()
    dia = pitch = None
    # Thread designations appear as the ``size``/``designation`` param of a
    # fastener/thread/bearing family, or any value that looks like M… / inch.
    looks_thread = param_key in {"size", "designation"} or (
        "M" in text.upper()[:2] and re.match(r"M\d", text, re.IGNORECASE) is not None)
    if looks_thread:
        try:
            dia, pitch = thread_diameter_pitch(text)
        except Exception:  # noqa: BLE001 — non-thread values fall through
            dia = pitch = None
    return text, dia, pitch


def _variant_grade(param_key: str, value: str):
    """Material/grade key where the catalogue actually carries one.

    Fastener property classes are the closest thing the part catalogue has to
    a material/grade key; everything else records ``None`` honestly rather than
    inventing a material (materials live in the separate materials library).
    """
    if param_key == "prop_class" and str(value) in BOLT_CLASS:
        return str(value)
    return None


def _variant_search_text(part, label, source, param_key, value, family,
                          designation, dia, pitch, grade) -> str:
    """Tokenized searchable text for one variant.

    Lowercased concatenation of every indexable surface. The dotted pitch is
    kept intact as a token fragment; precise pitch filtering is done on the
    structured ``pitch_mm`` column, not on FTS tokens, so "1.25" never splits
    into "1"/"25" for the acceptance filter.
    """
    bits = [part, label, source, param_key, str(value), family, designation]
    if dia is not None:
        bits.append(f"diameter {dia:g}")
    if pitch is not None:
        bits.append(f"pitch {pitch:g}")
    if grade:
        bits.append(f"grade {grade}")
    return " ".join(b for b in bits if b)


def catalogue_variants() -> List[Dict[str, Any]]:
    """Flat, deterministically-ordered variant records for the offline index.

    One record per selectable option of every select parameter in CATALOG.
    Each record carries the exact ``params`` recipe (the part's defaults with
    this option applied) so the picker can insert the chosen variant straight
    through the existing ``POST /cad/standard-part`` editor without re-deriving
    anything. ``buildable`` is ``True`` by construction — the option comes from
    the builder's own table — and is independently re-verified by the
    catalogue-to-build contract sweep.
    """
    records: List[Dict[str, Any]] = []
    prov_by_part = {r["part"]: r for r in _catalogue_provenance()}
    for category in sorted(CATALOG):
        for entry in CATALOG[category]:
            part = entry["part"]
            spec_kind = entry["spec_kind"]
            label = entry.get("label", part)
            source = entry.get("source", "")
            prov = prov_by_part.get(part, {})
            base_params = {prm["key"]: prm.get("default") for prm in entry["params"]}
            for prm in entry["params"]:
                if prm.get("type") != "select":
                    continue
                for opt in prm.get("options", []):
                    value = opt["value"]
                    variant_params = dict(base_params)
                    variant_params[prm["key"]] = value
                    family = _variant_family(spec_kind, prm["key"], value)
                    designation, dia, pitch = _designation_and_thread(
                        spec_kind, prm["key"], value)
                    grade = _variant_grade(prm["key"], value)
                    vid = f"{category}.{part}.{prm['key']}={value}"
                    records.append({
                        "variant_id": vid,
                        "part": part,
                        "category": category,
                        "spec_kind": spec_kind,
                        "label": label,
                        "source": source,
                        "param": prm["key"],
                        "value": value,
                        "family": family,
                        "unit": _CATALOGUE_UNIT,
                        "designation": designation,
                        "diameter_mm": dia,
                        "pitch_mm": pitch,
                        "material": grade,
                        "params": variant_params,
                        "revision": prov.get("revision", ""),
                        "coverage": prov.get("review_state", ""),
                        "source_url": prov.get("upstream_url", ""),
                        "standard": prov.get("standard", ""),
                        "buildable": True,
                        "search_text": _variant_search_text(
                            part, label, source, prm["key"], value, family,
                            designation, dia, pitch, grade),
                    })
    return records


def synthetic_catalogue_variants(n: int = 10000, seed: int = 21001) -> List[Dict[str, Any]]:
    """Deterministic synthetic fixture of *n* variants for the latency test.

    Mimics the shape of :func:`catalogue_variants` without building meshes:
    a spread of fastener sizes (metric + inch, coarse + fine pitch), grades
    and families so queries exercise the FTS index and the structured filters.
    Deterministic (seeded) so the benchmark is reproducible. ``buildable`` is
    ``True`` and the recipe is a real ``hex_bolt``/``shcs``-shaped spec, but
    the fixture is *search only* — it is never built, which is the point of a
    cold-index / warm-query latency measurement at scale.
    """
    rng = __import__("random").Random(seed)
    metric_sizes = ["M3", "M4", "M5", "M6", "M8", "M8x1", "M10", "M10x1.25",
                    "M12", "M16", "M20", "M24"]
    inch_sizes = ["1/4-20", "1/4-28", "5/16-18", "3/8-16", "1/2-13", "5/8-11"]
    grades = list(BOLT_CLASS)
    families = [("Fasteners", "hex_bolt", "fastener"),
                ("Fasteners", "shcs", "fastener"),
                ("Fasteners", "hex_nut", "fastener")]
    out: List[Dict[str, Any]] = []
    for i in range(n):
        category, part, spec_kind = families[i % len(families)]
        if i % 3 == 0:
            size = inch_sizes[rng.randrange(len(inch_sizes))]
            family = "inch_thread"
        else:
            size = metric_sizes[rng.randrange(len(metric_sizes))]
            family = "metric_thread"
        grade = grades[rng.randrange(len(grades))]
        length = 20 + (i % 40) * 5
        vid = f"{category}.{part}.size={size}#{i}"
        designation, dia, pitch = _designation_and_thread(spec_kind, "size", size)
        search_text = _variant_search_text(
            part, f"{part} {size}", "synthetic fixture", "size", size, family,
            designation, dia, pitch, grade)
        out.append({
            "variant_id": vid,
            "part": part,
            "category": category,
            "spec_kind": spec_kind,
            "label": f"{part} {size}",
            "source": "synthetic fixture (search-only)",
            "param": "size",
            "value": size,
            "family": family,
            "unit": _CATALOGUE_UNIT,
            "designation": designation,
            "diameter_mm": dia,
            "pitch_mm": pitch,
            "material": grade,
            "params": {"size": size, "length": length, "thread": "partial",
                       "prop_class": grade},
            "revision": "synthetic-21.001",
            "coverage": "approved",
            "source_url": "https://github.com/Enigmaticzain/szm_forge",
            "standard": "synthetic",
            "buildable": True,
            "search_text": search_text,
        })
    return out
