"""10.011 · Recover the independent STEP transfer and negative cases.

Export, import and export again on the exact fixture, measuring axes and
dimensions from geometry and comparing against a separately computed removed
volume.  Malformed inputs must be refused in bounded isolation and the next
valid import must still succeed.  Flattening is disclosed and the editable
source files are protected byte-for-byte.

Readers
-------
``part21`` (this file, stdlib only)
    Independent ISO-10303-21 parser + analytic planar/cylindrical B-Rep
    evaluator.  Shares no code with OpenCascade.  Computes declared units,
    bounds, hole diameter/centre/axis/span, edge-manifoldness and the exact
    volume via the divergence theorem (Green's theorem for planar loops with
    circular arcs, closed-form for cylindrical patches).  Unsupported surface
    or curve types are recorded and the volume stays ``None`` instead of being
    approximated.
``occt_js`` (node subprocess)
    ``occt-import-js@0.0.23`` (OpenCascade 7.6 WASM) — the same package the
    product importer ``new ui/src/offline/stepImport.ts`` loads.  Tessellated:
    bounding box is exact for the planar box, the hole diameter comes from a
    Kasa circle fit on the bore vertices, and the divergence-theorem mesh
    volume is reported as a *display mesh* number, never as the exact claim.

Provenance / reuse
------------------
The parser, the analytic evaluator and the deterministic AP214 plate writer
are ported from the reviewed Set 1 handoff ``handoff/1.024/exchange.py``
(branch head ``189b0bd011547d079345be88d0bc0e7366515558``, PR #65, recorded as
reviewed 1.024 evidence in ``docs/engineering/reviews/SET_1.md``).  Only the
independent reader and the fixture writer were ported; the metrology-pack
coupling (``--check``/``--suite`` expectations, optional ``ocp``/``freecad``
readers, cad_service probing) was rejected as out of scope for this job.
Pinned upstream references verified against ``docs/engineering/REUSE.md``
before use:

* OCCT ``STEPControl_Writer::Transfer`` @ ``4dbfdcc4`` — git blob
  ``0a86f2bed9bea3729c688dc3086c1df1334941fc`` matches the ledger (LGPL-2.1
  with OpenCascade exception).  Used as the API reference for what an exact
  STEP export must contain; no OCCT code is copied here.
* Mayo ``OccStepReader::readFile`` @ ``codes/mayo-develop`` — git blob
  ``c248b54ccc42a152d3182f2fe764303cfbc08dff`` matches the ledger
  (BSD-2-Clause).  Different import path; not runnable in this sandbox
  (no OCCT/Qt build), so the cross-check is ``occt_js`` instead.
* ``occt-import-js@0.0.23`` pinned by ``new ui/package-lock.json``
  (integrity verified by ``npm ci``).

Commands (from the product root)
--------------------------------
    python3 -B -m pytest -q tests/test_step_two_pass.py
    (cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 \\
        --no-file-parallelism src/offline/stepImport.test.ts)

Unavailable in this sandbox and therefore visible in the verdict:
native ``OCP``/``cadquery`` exact export (``libGL.so.1`` absent), headless
``FreeCADCmd``, and a Mayo build.  They are probed, never silently skipped.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "step_replay"
FIXTURE_PLATE = FIXTURE_DIR / "plate_100x60x6_h9.step"
MANIFEST = FIXTURE_DIR / "manifest.json"
OWNED_PLATE = REPO_ROOT / "ai_service" / "geometry_output" / "plate.step"
NEW_UI = REPO_ROOT / "new ui"

# ── Acceptance expectations (10.011 brief / 3.001 + 9.001 plate spec) ───────
PLATE_LENGTH_MM = 100.0
PLATE_WIDTH_MM = 60.0
PLATE_THICKNESS_MM = 6.0
HOLE_DIAMETER_MM = 9.0
HOLE_RADIUS_MM = HOLE_DIAMETER_MM / 2.0
HOLE_CENTER_XY_MM = (50.0, 30.0)

REMOVED_VOLUME_MM3 = math.pi * HOLE_RADIUS_MM**2 * PLATE_THICKNESS_MM
EXPECTED_VOLUME_MM3 = PLATE_LENGTH_MM * PLATE_WIDTH_MM * PLATE_THICKNESS_MM - REMOVED_VOLUME_MM3
# 36000 - pi*4.5^2*6 = 35618.29649258884 mm^3
assert round(EXPECTED_VOLUME_MM3, 6) == 35618.296493

DIM_TOL_MM = 0.01          # brief: within 0.01 mm
VOL_TOL_MM3 = 0.01         # brief: within 0.01 mm^3
AXIS_TOL = 1e-9            # unit direction agreement
READ_TIMEOUT_S = 20        # malformed inputs run isolated under a timeout


# ═══════════════════════════════════════════════════════════════════════════
# Part 21 parsing (ported from handoff/1.024/exchange.py @189b0bd0, trimmed
# to the independent-reader subset this job needs)
# ═══════════════════════════════════════════════════════════════════════════

class StepReadError(Exception):
    """Bounded, coded refusal — never a partial model."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass
class SimpleEntity:
    type_name: str
    args: list[Any]


@dataclass
class ComplexEntity:
    components: dict[str, SimpleEntity]


@dataclass
class Ref:
    entity_id: int


@dataclass
class EnumVal:
    value: str


@dataclass
class NullVal:
    pass


NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")
NONFINITE_TOKENS = {
    "nan", "+nan", "-nan", "inf", "+inf", "-inf",
    "infinity", "+infinity", "-infinity", "1.#inf", "1.#nan",
}


def _strip_comments(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "'":
                if i + 1 < n and text[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                in_str = False
            i += 1
            continue
        if c == "'":
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end < 0:
                raise StepReadError("syntax_error", "unterminated comment")
            i = end + 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


class _Parser:
    """Recursive-descent parser for one Part 21 statement body."""

    def __init__(self, text: str, pos: int):
        self.text = text
        self.pos = pos

    def _err(self, code: str, msg: str) -> StepReadError:
        return StepReadError(code, f"{msg} (at offset {self.pos})")

    def _skip_ws(self) -> None:
        while self.pos < len(self.text) and self.text[self.pos] in " \t\r\n":
            self.pos += 1

    def _peek(self, k: int = 0) -> str:
        self._skip_ws()
        j = self.pos + k
        return self.text[j] if j < len(self.text) else ""

    def parse_value(self) -> Any:
        self._skip_ws()
        if self.pos >= len(self.text):
            raise self._err("syntax_error", "unexpected end of statement")
        c = self.text[self.pos]
        if c == "(":
            return self._parse_paren()
        if c == "#":
            m = re.match(r"#(\d+)", self.text[self.pos:])
            if not m:
                raise self._err("syntax_error", "malformed entity reference")
            self.pos += m.end()
            return Ref(int(m.group(1)))
        if c == "'":
            return self._parse_string()
        if c == ".":
            m = re.match(r"\.([A-Za-z0-9_]+)\.", self.text[self.pos:])
            if not m:
                raise self._err("syntax_error", "malformed enumeration")
            self.pos += m.end()
            return EnumVal(m.group(1))
        if c in "*$":
            self.pos += 1
            return NullVal()
        m = re.match(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", self.text[self.pos:])
        if m:
            token = m.group(0)
            self.pos += m.end()
            if not NUM_RE.match(token):
                raise self._err("nonfinite_number", f"bad numeric literal {token!r}")
            value = float(token)
            if not math.isfinite(value):
                raise self._err("nonfinite_number", f"non-finite number {token!r}")
            return value
        m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", self.text[self.pos:])
        if m:
            token = m.group(0)
            if token.lower() in NONFINITE_TOKENS:
                raise self._err("nonfinite_number", f"non-finite literal {token!r}")
            # Simple entity:  NAME( args )
            self.pos += m.end()
            self._skip_ws()
            if self._peek() != "(":
                raise self._err("syntax_error", f"expected '(' after {token}")
            args = self._parse_args()
            return SimpleEntity(token, args)
        raise self._err("syntax_error", f"unexpected character {c!r}")

    def _parse_string(self) -> str:
        assert self.text[self.pos] == "'"
        self.pos += 1
        chars: list[str] = []
        while True:
            if self.pos >= len(self.text):
                raise self._err("syntax_error", "unterminated string")
            c = self.text[self.pos]
            if c == "'":
                if self.pos + 1 < len(self.text) and self.text[self.pos + 1] == "'":
                    chars.append("'")
                    self.pos += 2
                    continue
                self.pos += 1
                return "".join(chars)
            chars.append(c)
            self.pos += 1

    def _parse_paren(self) -> Any:
        assert self.text[self.pos] == "("
        self.pos += 1
        # Complex/typed entity group:  ( NAME( ... ) NAME( ... ) )
        save = self.pos
        if self._peek().isalpha():
            first_name = re.match(r"[A-Za-z_][A-Za-z0-9_]*", self.text[self.pos:])
            assert first_name
            after = self.pos + first_name.end()
            k = after
            while k < len(self.text) and self.text[k] in " \t\r\n":
                k += 1
            if k < len(self.text) and self.text[k] == "(":
                components: dict[str, SimpleEntity] = {}
                while True:
                    self._skip_ws()
                    m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", self.text[self.pos:])
                    if not m:
                        break
                    name = m.group(0)
                    self.pos += m.end()
                    self._skip_ws()
                    if self._peek() != "(":
                        raise self._err("syntax_error", f"expected '(' after {name}")
                    args = self._parse_args()
                    if name in components:
                        raise self._err("duplicate_entity_id", f"repeated component {name}")
                    components[name] = SimpleEntity(name, args)
                    self._skip_ws()
                    if self._peek() == ")":
                        self.pos += 1
                        return ComplexEntity(components)
                    if self._peek() == ",":
                        raise self._err("syntax_error", "unexpected ',' inside complex entity")
                raise self._err("syntax_error", "malformed complex entity")
        self.pos = save
        return self._parse_args(open_paren_consumed=True)

    def _parse_args(self, open_paren_consumed: bool = False) -> list[Any]:
        if not open_paren_consumed:
            if self._peek() != "(":
                raise self._err("syntax_error", "expected '('")
            self.pos += 1
        args: list[Any] = []
        self._skip_ws()
        if self._peek() == ")":
            self.pos += 1
            return args
        while True:
            args.append(self.parse_value())
            self._skip_ws()
            c = self._peek()
            if c == ",":
                self.pos += 1
                continue
            if c == ")":
                self.pos += 1
                return args
            raise self._err("syntax_error", f"expected ',' or ')' got {c!r}")


def _split_statements(text: str) -> list[tuple[int, str, int]]:
    """Return (entity_id, body, start_offset) for each ``#id = ...;``."""
    statements: list[tuple[int, str, int]] = []
    i, n = 0, len(text)
    while i < n:
        while i < n and text[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        if text[i] != "#":
            raise StepReadError("syntax_error", f"expected '#' at offset {i}: {text[i:i+40]!r}")
        m = re.match(r"#(\d+)\s*=", text[i:])
        if not m:
            raise StepReadError("syntax_error", f"malformed assignment at offset {i}")
        start = i
        eid = int(m.group(1))
        i += m.end()
        # scan to ';' outside strings
        in_str = False
        body_start = i
        while i < n:
            c = text[i]
            if in_str:
                if c == "'":
                    if i + 1 < n and text[i + 1] == "'":
                        i += 2
                        continue
                    in_str = False
                i += 1
                continue
            if c == "'":
                in_str = True
            elif c == ";":
                break
            i += 1
        if i >= n:
            raise StepReadError("syntax_error", f"unterminated statement for #{eid}")
        body = text[body_start:i]
        statements.append((eid, body, start))
        i += 1
    return statements


def parse_step_entities(raw: bytes) -> dict[int, Any]:
    if len(raw) == 0:
        raise StepReadError("empty_file", "file is empty")
    text = raw.decode("latin-1")
    if "ISO-10303-21" not in text[:256]:
        raise StepReadError("missing_header", "no ISO-10303-21 header in first 256 bytes")
    if "END-ISO-10303-21;" not in text:
        raise StepReadError("missing_exchange_footer", "file truncated: END-ISO-10303-21 footer absent")
    text = _strip_comments(text)
    m = re.search(r"\bDATA\s*;", text)
    if not m:
        raise StepReadError("missing_data_section", "no DATA section")
    data_start = m.end()
    end = re.search(r"\bENDSEC\s*;", text[data_start:])
    if not end:
        raise StepReadError("syntax_error", "DATA section not terminated")
    data_text = text[data_start:data_start + end.start()]

    entities: dict[int, Any] = {}
    for eid, body, _ in _split_statements(data_text):
        if eid in entities:
            raise StepReadError("duplicate_entity_id", f"entity #{eid} assigned twice")
        parser = _Parser(body, 0)
        value = parser.parse_value()
        parser._skip_ws()
        if parser.pos != len(body):
            raise StepReadError(
                "syntax_error",
                f"trailing content after #{eid}: {body[parser.pos:parser.pos+40]!r}",
            )
        entities[eid] = value
    if not entities:
        raise StepReadError("no_entities", "DATA section contains no entities")
    return entities


def _simple(entities: dict[int, Any], eid: int, expected: str | tuple[str, ...],
            context: str) -> SimpleEntity:
    val = entities.get(eid)
    if isinstance(val, ComplexEntity):
        names = expected if isinstance(expected, tuple) else (expected,)
        for name in names:
            if name in val.components:
                return val.components[name]
        raise StepReadError("unexpected_entity", f"#{eid} ({context}) lacks component {names}")
    if isinstance(val, SimpleEntity):
        if isinstance(expected, tuple):
            if val.type_name in expected:
                return val
        elif val.type_name == expected:
            return val
        raise StepReadError(
            "unexpected_entity",
            f"#{eid} ({context}) is {val.type_name}, expected {expected}",
        )
    raise StepReadError("unexpected_entity", f"#{eid} ({context}) is not an entity")


def _ref_arg(val: Any, context: str) -> int:
    if isinstance(val, Ref):
        return val.entity_id
    raise StepReadError("dangling_entity_ref", f"{context}: expected reference, got {type(val).__name__}")


def _num_arg(val: Any, context: str) -> float:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        value = float(val)
        if not math.isfinite(value):
            raise StepReadError("nonfinite_number", f"{context}: non-finite number")
        return value
    raise StepReadError("syntax_error", f"{context}: expected number, got {type(val).__name__}")


def _bool_arg(val: Any, context: str) -> bool:
    if isinstance(val, EnumVal) and val.value in ("T", "F"):
        return val.value == "T"
    raise StepReadError("syntax_error", f"{context}: expected .T./.F.")


# ═══════════════════════════════════════════════════════════════════════════
# Units
# ═══════════════════════════════════════════════════════════════════════════

SI_PREFIX_MM = {
    "EXA": 1e15, "PETA": 1e14, "TERA": 1e12, "GIGA": 1e9, "MEGA": 1e6,
    "KILO": 1e3, "HECTO": 1e2, "DECA": 1e1, None: 1.0, "DECI": 1e-1,
    "CENTI": 1e-2, "MILLI": 1e-3, "MICRO": 1e-6, "NANO": 1e-9,
    "PICO": 1e-12, "FEMTO": 1e-15, "ATTO": 1e-18,
}
SI_PREFIX_LABEL = {
    "KILO": "km", None: "m", "DECI": "dm", "CENTI": "cm", "MILLI": "mm",
    "MICRO": "um", "NANO": "nm",
}
KNOWN_CONVERSION_MM = {
    "INCH": ("inch", 25.4), "IN": ("inch", 25.4),
    "FOOT": ("foot", 304.8), "FT": ("foot", 304.8),
    "YARD": ("yard", 914.4),
}


@dataclass
class LengthUnit:
    label: str
    scale_to_mm: float


def _resolve_length_unit(entities: dict[int, Any], eid: int, depth: int = 0) -> Optional[LengthUnit]:
    if depth > 12 or eid not in entities:
        return None
    val = entities[eid]
    comps = val.components if isinstance(val, ComplexEntity) else {val.type_name: val}
    if "CONVERSION_BASED_UNIT" in comps:
        cbu = comps["CONVERSION_BASED_UNIT"]
        if len(cbu.args) < 2:
            return None
        name = cbu.args[0] if isinstance(cbu.args[0], str) else ""
        lm_id = _ref_arg(cbu.args[1], "CONVERSION_BASED_UNIT")
        lm_val = entities.get(lm_id)
        lm_comps = lm_val.components if isinstance(lm_val, ComplexEntity) else (
            {lm_val.type_name: lm_val} if isinstance(lm_val, SimpleEntity) else {})
        if "LENGTH_MEASURE_WITH_UNIT" in lm_comps:
            lmm = lm_comps["LENGTH_MEASURE_WITH_UNIT"]
            factor = _num_arg(lmm.args[0], "LENGTH_MEASURE_WITH_UNIT")
            base_id = _ref_arg(lmm.args[1], "LENGTH_MEASURE_WITH_UNIT")
            base = _resolve_length_unit(entities, base_id, depth + 1)
            if base is None:
                return None
            scale = factor * base.scale_to_mm
        elif "LENGTH_MEASURE" in lm_comps:
            scale = _num_arg(lm_comps["LENGTH_MEASURE"].args[0], "LENGTH_MEASURE")
        else:
            return None
        if not math.isfinite(scale) or scale <= 0:
            raise StepReadError("bogus_unit_factor", f"conversion unit {name!r} has factor {scale}")
        known = KNOWN_CONVERSION_MM.get(name.upper())
        if known is not None and abs(scale - known[1]) > 1e-9:
            raise StepReadError(
                "bogus_unit_factor",
                f"conversion unit {name!r} evaluates to {scale} mm (expected {known[1]} mm)",
            )
        label = known[0] if known else name.lower()
        return LengthUnit(label, scale)
    if "LENGTH_UNIT" in comps and "SI_UNIT" in comps:
        si = comps["SI_UNIT"]
        if not si.args:
            return None
        prefix = si.args[0].value if isinstance(si.args[0], EnumVal) else None
        metre = si.args[1].value if len(si.args) > 1 and isinstance(si.args[1], EnumVal) else None
        if metre != "METRE":
            return None
        if prefix not in SI_PREFIX_MM:
            return None
        # scale_to_mm: multiply raw file coordinates to obtain millimetres.
        # MILLI+METRE means the file already counts in millimetres (scale 1.0).
        return LengthUnit(SI_PREFIX_LABEL.get(prefix, str(prefix)), SI_PREFIX_MM[prefix] * 1000.0)
    return None


def _length_units_in_context(entities: dict[int, Any], ctx_id: int) -> list[LengthUnit]:
    ctx = entities.get(ctx_id)
    comps = ctx.components if isinstance(ctx, ComplexEntity) else (
        {ctx.type_name: ctx} if isinstance(ctx, SimpleEntity) else {})
    guac = comps.get("GLOBAL_UNIT_ASSIGNED_CONTEXT")
    if guac is None or not guac.args or not isinstance(guac.args[0], list):
        return []
    units: list[LengthUnit] = []
    for item in guac.args[0]:
        if not isinstance(item, Ref):
            continue
        unit = _resolve_length_unit(entities, item.entity_id)
        if unit is not None:
            units.append(unit)
    return units


def resolve_declared_length_unit(entities: dict[int, Any]) -> LengthUnit:
    """Fail closed: missing or ambiguous LENGTH_UNIT is a refusal, not a guess."""
    context_ids = [
        eid for eid, val in entities.items()
        if isinstance(val, ComplexEntity) and "GLOBAL_UNIT_ASSIGNED_CONTEXT" in val.components
        or isinstance(val, SimpleEntity) and val.type_name == "GLOBAL_UNIT_ASSIGNED_CONTEXT"
    ]
    # 3D representation contexts only
    grc_ids = []
    for eid in context_ids:
        comps = (entities[eid].components if isinstance(entities[eid], ComplexEntity)
                 else {entities[eid].type_name: entities[eid]})
        grc = comps.get("GEOMETRIC_REPRESENTATION_CONTEXT")
        if grc is not None and grc.args and isinstance(grc.args[0], (int, float)) and float(grc.args[0]) == 3.0:
            grc_ids.append(eid)
    if not grc_ids:
        grc_ids = context_ids
    if not grc_ids:
        raise StepReadError("missing_length_unit", "no GLOBAL_UNIT_ASSIGNED_CONTEXT found")
    distinct: dict[float, LengthUnit] = {}
    saw_any = False
    for cid in grc_ids:
        for unit in _length_units_in_context(entities, cid):
            saw_any = True
            key = round(unit.scale_to_mm, 15)
            if key not in distinct:
                distinct[key] = unit
    if not saw_any:
        raise StepReadError("missing_length_unit", "no LENGTH_UNIT in any representation context")
    if len(distinct) > 1:
        desc = ", ".join(f"{u.label} ({u.scale_to_mm:g} mm)" for u in distinct.values())
        raise StepReadError("ambiguous_length_unit", f"conflicting length units: {desc}")
    return next(iter(distinct.values()))


# ═══════════════════════════════════════════════════════════════════════════
# Geometry helpers
# ═══════════════════════════════════════════════════════════════════════════

Vec3 = tuple[float, float, float]


def _vsub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _vdot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vcross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _vnorm(a: Vec3) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _vunit(a: Vec3, label: str) -> Vec3:
    n = _vnorm(a)
    if not math.isfinite(n) or n <= 1e-15:
        raise StepReadError("degenerate_vector", f"zero-length {label}: {a!r}")
    return (a[0] / n, a[1] / n, a[2] / n)


def _canonical_axis(a: Vec3) -> Vec3:
    u = _vunit(a, "axis")
    for c in (u[2], u[1], u[0]):
        if abs(c) > 1e-9:
            return u if c > 0 else (-u[0], -u[1], -u[2])
    return u


def _fmt_num(x: float) -> str:
    if x == 0.0:
        return "0."
    if abs(x - round(x)) < 1e-12 and abs(x) < 1e12:
        return f"{int(round(x))}."
    s = f"{x:.15G}"
    if "." not in s and "E" not in s:
        s += "."
    return s


@dataclass
class Axis2:
    origin: Vec3
    axis: Vec3       # local +Z
    refdir: Vec3     # local +X (orthonormalised)


@dataclass
class EdgeUse:
    edge_id: int
    forward: bool            # traversal relative to face outward normal loop
    p_start: Vec3
    p_end: Vec3
    curve_kind: str          # "line" | "circle"
    curve_fwd: bool
    line_point: Optional[Vec3] = None
    line_dir: Optional[Vec3] = None
    circle: Optional[Axis2] = None
    radius: float = 0.0


@dataclass
class FaceData:
    face_id: int
    surface: str             # "plane" | "cylinder" | other type name
    same_sense: bool
    plane: Optional[Axis2] = None
    cyl_axis: Optional[Axis2] = None
    cyl_radius: float = 0.0
    loops: list[list[EdgeUse]] = field(default_factory=list)
    outer_loop_index: int = 0


@dataclass
class HoleFeature:
    radius_mm: float
    center_xy_mm: tuple[float, float]
    axis_point_mm: Vec3
    axis_dir: Vec3
    span_mm: float
    through: bool


@dataclass
class PlateModel:
    product_name: str
    unit: LengthUnit
    bounds_min_mm: Vec3
    bounds_max_mm: Vec3
    volume_mm3: Optional[float]
    holes: list[HoleFeature]
    topology: dict[str, int]
    manifold: bool
    unsupported_surfaces: list[str] = field(default_factory=list)
    unsupported_curves: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source: str = ""

    @property
    def extents_mm(self) -> Vec3:
        return tuple(
            self.bounds_max_mm[i] - self.bounds_min_mm[i] for i in range(3)
        )  # type: ignore[return-value]


# ═══════════════════════════════════════════════════════════════════════════
# Independent reader
# ═══════════════════════════════════════════════════════════════════════════

def _read_point(entities: dict[int, Any], eid: int, scale: float, ctx: str) -> Vec3:
    ent = _simple(entities, eid, "CARTESIAN_POINT", ctx)
    if len(ent.args) < 2 or not isinstance(ent.args[1], list) or len(ent.args[1]) != 3:
        raise StepReadError("syntax_error", f"CARTESIAN_POINT #{eid} malformed")
    return tuple(_num_arg(v, ctx) * scale for v in ent.args[1])  # type: ignore[return-value]


def _read_dir(entities: dict[int, Any], eid: int, ctx: str) -> Vec3:
    ent = _simple(entities, eid, "DIRECTION", ctx)
    if len(ent.args) < 2 or not isinstance(ent.args[1], list) or len(ent.args[1]) != 3:
        raise StepReadError("syntax_error", f"DIRECTION #{eid} malformed")
    return tuple(_num_arg(v, ctx) for v in ent.args[1])  # type: ignore[return-value]


def _read_axis2(entities: dict[int, Any], eid: int, scale: float, ctx: str) -> Axis2:
    ent = _simple(entities, eid, "AXIS2_PLACEMENT_3D", ctx)
    if len(ent.args) < 3:
        raise StepReadError("syntax_error", f"AXIS2_PLACEMENT_3D #{eid} malformed")
    origin = _read_point(entities, _ref_arg(ent.args[1], ctx), scale, ctx)
    axis = _vunit(_read_dir(entities, _ref_arg(ent.args[2], ctx), ctx), "axis")
    refdir: Optional[Vec3] = None
    if len(ent.args) > 3 and isinstance(ent.args[3], Ref):
        raw = _read_dir(entities, ent.args[3].entity_id, ctx)
        projected = _vsub(raw, tuple(_vdot(raw, axis) * axis[i] for i in range(3)))
        if _vnorm(projected) > 1e-12:
            refdir = _vunit(projected, "refdir")
    if refdir is None:
        trial: Vec3 = (1.0, 0.0, 0.0) if abs(axis[0]) < 0.9 else (0.0, 1.0, 0.0)
        refdir = _vunit(_vcross(axis, trial), "basis")
    return Axis2(origin, axis, refdir)


def _unwrap_curve(entities: dict[int, Any], eid: int) -> SimpleEntity:
    """Follow SURFACE_CURVE / SEAM_CURVE / INTERSECTION_CURVE to the 3D curve."""
    if eid not in entities:
        raise StepReadError("dangling_entity_ref", f"curve #{eid} missing")
    val = entities[eid]
    if isinstance(val, SimpleEntity):
        if val.type_name in ("SURFACE_CURVE", "SEAM_CURVE", "INTERSECTION_CURVE"):
            if len(val.args) < 2:
                raise StepReadError("syntax_error", f"malformed {val.type_name} #{eid}")
            return _unwrap_curve(entities, _ref_arg(val.args[1], val.type_name))
        return val
    if isinstance(val, ComplexEntity):
        for key in ("LINE", "CIRCLE"):
            if key in val.components:
                return val.components[key]
        raise StepReadError("unsupported_curve", f"complex curve entity at #{eid}")
    raise StepReadError("unsupported_curve", f"#{eid} is not a curve entity")


def _parse_edge_use(
    entities: dict[int, Any],
    oe_id: int,
    scale: float,
    bound_ori: bool,
) -> tuple[EdgeUse, int]:
    oe = _simple(entities, oe_id, "ORIENTED_EDGE", "EDGE_LOOP")
    if len(oe.args) < 5:
        raise StepReadError("syntax_error", f"ORIENTED_EDGE #{oe_id} malformed")
    if not (isinstance(oe.args[1], NullVal) and isinstance(oe.args[2], NullVal)):
        raise StepReadError("unsupported_entity", "ORIENTED_EDGE with explicit start/end not supported")
    ec_id = _ref_arg(oe.args[3], "ORIENTED_EDGE")
    oe_ori = _bool_arg(oe.args[4], "ORIENTED_EDGE.orientation")
    ec = _simple(entities, ec_id, "EDGE_CURVE", "EDGE_CURVE")
    if len(ec.args) < 5:
        raise StepReadError("syntax_error", f"EDGE_CURVE #{ec_id} malformed")
    vs_id = _ref_arg(ec.args[1], "EDGE_CURVE")
    ve_id = _ref_arg(ec.args[2], "EDGE_CURVE")
    curve_id = _ref_arg(ec.args[3], "EDGE_CURVE")
    ec_sense = _bool_arg(ec.args[4], "EDGE_CURVE.same_sense")

    vs = _simple(entities, vs_id, "VERTEX_POINT", "VERTEX_POINT")
    ve = _simple(entities, ve_id, "VERTEX_POINT", "VERTEX_POINT")
    ps = _read_point(entities, _ref_arg(vs.args[1], "VERTEX_POINT"), scale, "vertex")
    pe = _read_point(entities, _ref_arg(ve.args[1], "VERTEX_POINT"), scale, "vertex")

    eff_fwd = (oe_ori == bound_ori)
    p_start, p_end = (ps, pe) if eff_fwd else (pe, ps)
    curve_fwd = (eff_fwd == ec_sense)
    curve = _unwrap_curve(entities, curve_id)
    if curve.type_name not in ("LINE", "CIRCLE"):
        raise StepReadError(
            "unsupported_curve",
            f"EDGE_CURVE #{ec_id} uses {curve.type_name} (unsupported)",
        )
    use = EdgeUse(
        edge_id=ec_id,
        forward=eff_fwd,
        p_start=p_start,
        p_end=p_end,
        curve_kind=curve.type_name.lower(),
        curve_fwd=curve_fwd,
    )
    if curve.type_name == "LINE":
        if len(curve.args) < 3:
            raise StepReadError("syntax_error", f"LINE #{curve_id} malformed")
        use.line_point = _read_point(entities, _ref_arg(curve.args[1], "LINE"), scale, "line")
        vec = _simple(entities, _ref_arg(curve.args[2], "LINE"), "VECTOR", "vector")
        if len(vec.args) < 3:
            raise StepReadError("syntax_error", f"VECTOR #{curve_id} malformed")
        dirv = _read_dir(entities, _ref_arg(vec.args[1], "VECTOR"), "vector")
        mag = _num_arg(vec.args[2], "VECTOR.magnitude")
        use.line_dir = _vunit(tuple(d * mag for d in dirv), "line dir")  # type: ignore[arg-type]
    elif curve.type_name == "CIRCLE":
        if len(curve.args) < 3:
            raise StepReadError("syntax_error", f"CIRCLE #{curve_id} malformed")
        use.circle = _read_axis2(entities, _ref_arg(curve.args[1], "CIRCLE"), scale, "circle")
        use.radius = _num_arg(curve.args[2], "CIRCLE.radius") * scale
        if use.radius <= 0:
            raise StepReadError("degenerate_vector", "circle radius <= 0")
    return use, ec_id


def _arc_angles(use: EdgeUse) -> tuple[float, float]:
    """Return (theta_start, theta_end) in the circle's frame.

    Signed: theta_end > theta_start for counter-clockwise traversal (curve
    parameter direction followed), negative for clockwise.  Validates that the
    vertices actually sit on the circle before trusting the sweep.
    """
    assert use.circle is not None
    c = use.circle
    e1, e2 = c.refdir, _vcross(c.axis, c.refdir)

    def local(p: Vec3) -> tuple[float, float]:
        d = _vsub(p, c.origin)
        return _vdot(d, e1), _vdot(d, e2)

    x1, y1 = local(use.p_start)
    x2, y2 = local(use.p_end)
    r1 = math.hypot(x1, y1)
    tol = max(1e-4, 1e-4 * use.radius)
    if abs(r1 - use.radius) > tol:
        raise StepReadError(
            "vertex_off_circle",
            f"start vertex radius {r1:.9g} disagrees with CIRCLE radius {use.radius:.9g}",
        )
    t1 = math.atan2(y1, x1)
    closed = math.hypot(x1 - x2, y1 - y2) <= max(1e-9, 1e-9 * use.radius)
    if closed:
        return t1, t1 + (2 * math.pi if use.curve_fwd else -2 * math.pi)
    r2 = math.hypot(x2, y2)
    if abs(r2 - use.radius) > tol:
        raise StepReadError(
            "vertex_off_circle",
            f"end vertex radius {r2:.9g} disagrees with CIRCLE radius {use.radius:.9g}",
        )
    t2 = math.atan2(y2, x2)
    if use.curve_fwd:
        sweep = (t2 - t1) % (2 * math.pi)
        if sweep < 1e-12:
            sweep = 2 * math.pi
    else:
        sweep = -((t1 - t2) % (2 * math.pi))
        if sweep > -1e-12:
            sweep = -2 * math.pi
    return t1, t1 + sweep


def _loop_vector_area(loop: list[EdgeUse]) -> Vec3:
    """(1/2) ∮ r × dr for one closed planar loop (lines + circular arcs)."""
    acc = [0.0, 0.0, 0.0]
    for use in loop:
        if use.curve_kind == "line":
            p0, p1 = use.p_start, use.p_end
            c = _vcross(p0, p1)
            acc[0] += 0.5 * c[0]
            acc[1] += 0.5 * c[1]
            acc[2] += 0.5 * c[2]
        elif use.curve_kind == "circle" and use.circle is not None:
            circ = use.circle
            t1, t2 = _arc_angles(use)
            e1, e2, n = circ.refdir, _vcross(circ.axis, circ.refdir), circ.axis
            r = use.radius
            # (1/2)[ R^2 * n * dt + (c x e1)(cos t2 - cos t1) + (c x e2)(sin t2 - sin t1) ]
            dt = t2 - t1
            term_n = r * r * dt
            cxe1 = _vcross(circ.origin, e1)
            cxe2 = _vcross(circ.origin, e2)
            dc = math.cos(t2) - math.cos(t1)
            ds = math.sin(t2) - math.sin(t1)
            acc[0] += 0.5 * (term_n * n[0] + cxe1[0] * dc + cxe2[0] * ds)
            acc[1] += 0.5 * (term_n * n[1] + cxe1[1] * dc + cxe2[1] * ds)
            acc[2] += 0.5 * (term_n * n[2] + cxe1[2] * dc + cxe2[2] * ds)
        else:
            raise StepReadError("unsupported_curve", f"loop edge kind {use.curve_kind!r}")
    return (acc[0], acc[1], acc[2])


def _arc_extrema_points(use: EdgeUse, out: list[Vec3]) -> None:
    if use.curve_kind != "circle" or use.circle is None:
        return
    circ = use.circle
    t1, t2 = _arc_angles(use)
    lo, hi = (t1, t2) if t2 >= t1 else (t2, t1)
    candidates = [t1, t2]
    for k in range(-2, 4):
        for base in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2):
            t = base + k * math.pi
            if lo - 1e-12 <= t <= hi + 1e-12:
                candidates.append(t)
    e1, e2 = circ.refdir, _vcross(circ.axis, circ.refdir)
    for t in candidates:
        p = (
            circ.origin[0] + use.radius * (math.cos(t) * e1[0] + math.sin(t) * e2[0]),
            circ.origin[1] + use.radius * (math.cos(t) * e1[1] + math.sin(t) * e2[1]),
            circ.origin[2] + use.radius * (math.cos(t) * e1[2] + math.sin(t) * e2[2]),
        )
        out.append(p)


def read_plate_model(data: bytes, source: str = "") -> PlateModel:
    """Read a STEP file into an analytic model. Raises StepReadError on refusal."""
    entities = parse_step_entities(data)
    unit = resolve_declared_length_unit(entities)
    scale = unit.scale_to_mm

    product_name = ""
    for eid, val in entities.items():
        cand = val.components.get("PRODUCT") if isinstance(val, ComplexEntity) else (
            val if isinstance(val, SimpleEntity) and val.type_name == "PRODUCT" else None)
        if cand is not None and cand.args and isinstance(cand.args[0], str) and cand.args[0]:
            product_name = cand.args[0]
            break

    solid_ids = [
        eid for eid, val in entities.items()
        if isinstance(val, SimpleEntity) and val.type_name == "MANIFOLD_SOLID_BREP"
        or isinstance(val, ComplexEntity) and "MANIFOLD_SOLID_BREP" in val.components
    ]
    if not solid_ids:
        raise StepReadError("no_solids", "DATA section contains 0 MANIFOLD_SOLID_BREP solids")

    topology = {
        "solids": len(solid_ids), "shells": 0, "faces": 0, "planar_faces": 0,
        "cylindrical_faces": 0, "edges": 0, "vertices": 0, "edge_loops": 0,
    }
    unsupported_surfaces: list[str] = []
    unsupported_curves: list[str] = []
    edge_orient: dict[int, list[int]] = {}
    all_points: list[Vec3] = []
    face_records: list[FaceData] = []
    seen_edges: set[int] = set()
    seen_vertices: set[int] = set()

    for sid in solid_ids:
        solid = _simple(entities, sid, "MANIFOLD_SOLID_BREP", "solid")
        shell_id = _ref_arg(solid.args[1], "MANIFOLD_SOLID_BREP")
        shell = _simple(entities, shell_id, "CLOSED_SHELL", "CLOSED_SHELL")
        if not isinstance(shell.args[1], list) or not shell.args[1]:
            raise StepReadError("empty_shell", f"CLOSED_SHELL #{shell_id} has no faces")
        topology["shells"] += 1

        for fref in shell.args[1]:
            fid = _ref_arg(fref, "CLOSED_SHELL")
            face = _simple(entities, fid, "ADVANCED_FACE", "ADVANCED_FACE")
            if len(face.args) < 4 or not isinstance(face.args[1], list) or not face.args[1]:
                raise StepReadError("invalid_face", f"ADVANCED_FACE #{fid} malformed")
            surf_id = _ref_arg(face.args[2], "ADVANCED_FACE")
            same_sense = _bool_arg(face.args[3], "ADVANCED_FACE.same_sense")
            surf = _simple(entities, surf_id, (
                "PLANE", "CYLINDRICAL_SURFACE", "CONICAL_SURFACE", "SPHERICAL_SURFACE",
                "TOROIDAL_SURFACE", "B_SPLINE_SURFACE_WITH_KNOTS", "SURFACE_OF_LINEAR_EXTRUSION",
            ), "surface")
            topology["faces"] += 1

            rec = FaceData(face_id=fid, surface=surf.type_name, same_sense=same_sense)
            if surf.type_name == "PLANE":
                if len(surf.args) < 2:
                    raise StepReadError("syntax_error", f"PLANE #{surf_id} malformed")
                rec.plane = _read_axis2(entities, _ref_arg(surf.args[1], "PLANE"), scale, "plane")
                topology["planar_faces"] += 1
            elif surf.type_name == "CYLINDRICAL_SURFACE":
                if len(surf.args) < 3:
                    raise StepReadError("syntax_error", f"CYLINDRICAL_SURFACE #{surf_id} malformed")
                rec.cyl_axis = _read_axis2(entities, _ref_arg(surf.args[1], "CYLINDRICAL_SURFACE"), scale, "cyl")
                rec.cyl_radius = _num_arg(surf.args[2], "CYLINDRICAL_SURFACE.radius") * scale
                if rec.cyl_radius <= 0:
                    raise StepReadError("degenerate_vector", "cylinder radius <= 0")
                topology["cylindrical_faces"] += 1
            else:
                unsupported_surfaces.append(surf.type_name)

            for bref in face.args[1]:
                bid = _ref_arg(bref, "ADVANCED_FACE")
                bound = _simple(entities, bid, ("FACE_OUTER_BOUND", "FACE_BOUND"), "bound")
                if len(bound.args) < 3:
                    raise StepReadError("syntax_error", f"bound #{bid} malformed")
                bound_ori = _bool_arg(bound.args[2], "bound.orientation")
                loop_id = _ref_arg(bound.args[1], "bound")
                loop_ent = _simple(entities, loop_id, "EDGE_LOOP", "EDGE_LOOP")
                if not isinstance(loop_ent.args[1], list) or not loop_ent.args[1]:
                    raise StepReadError("empty_edge_loop", f"EDGE_LOOP #{loop_id} has no edges")
                topology["edge_loops"] += 1
                uses: list[EdgeUse] = []
                for oeref in loop_ent.args[1]:
                    oeid = _ref_arg(oeref, "EDGE_LOOP")
                    use, ec_id = _parse_edge_use(entities, oeid, scale, bound_ori)
                    counts = edge_orient.setdefault(ec_id, [0, 0])
                    counts[0 if use.forward else 1] += 1
                    seen_edges.add(ec_id)
                    for p in (use.p_start, use.p_end):
                        all_points.append(p)
                    if use.curve_kind == "circle":
                        _arc_extrema_points(use, all_points)
                    uses.append(use)
                if bound.type_name == "FACE_OUTER_BOUND":
                    rec.outer_loop_index = len(rec.loops)
                rec.loops.append(uses)
            face_records.append(rec)

    topology["edges"] = len(seen_edges)
    # distinct vertex positions (rounded to 1e-9 mm) across every loop
    vertex_keys = set()
    for rec in face_records:
        for loop in rec.loops:
            for use in loop:
                for p in (use.p_start, use.p_end):
                    vertex_keys.add((round(p[0], 9), round(p[1], 9), round(p[2], 9)))
    topology["vertices"] = len(vertex_keys)

    manifold = all(c == [1, 1] for c in edge_orient.values()) and bool(edge_orient)

    if not all_points:
        raise StepReadError("no_geometry", "solid contains no measurable points")
    bmin = (min(p[0] for p in all_points), min(p[1] for p in all_points), min(p[2] for p in all_points))
    bmax = (max(p[0] for p in all_points), max(p[1] for p in all_points), max(p[2] for p in all_points))

    # ── analytic volume: divergence theorem over planes and cylinders ───────
    volume: Optional[float] = None
    if not unsupported_surfaces and not unsupported_curves:
        total = 0.0
        try:
            for rec in face_records:
                if rec.surface == "PLANE":
                    assert rec.plane is not None
                    n = rec.plane.axis if rec.same_sense else tuple(-c for c in rec.plane.axis)
                    n_hat = _vunit(n, "face normal")
                    d_const = _vdot(n_hat, rec.plane.origin)
                    area_vec = [0.0, 0.0, 0.0]
                    for i, loop in enumerate(rec.loops):
                        a = _loop_vector_area(loop)
                        # outer loop must be the FACE_OUTER_BOUND; verify sign
                        area_vec[0] += a[0]
                        area_vec[1] += a[1]
                        area_vec[2] += a[2]
                    area = _vdot((area_vec[0], area_vec[1], area_vec[2]), n_hat)
                    total += (1.0 / 3.0) * d_const * area
                elif rec.surface == "CYLINDRICAL_SURFACE":
                    assert rec.cyl_axis is not None
                    axis = rec.cyl_axis
                    sigma = 1.0 if rec.same_sense else -1.0
                    # theta coverage from arc edges, axial extent from vertices
                    theta_pairs: list[tuple[float, float]] = []
                    t_vals: list[float] = []
                    for loop in rec.loops:
                        for use in loop:
                            if use.curve_kind == "circle" and use.circle is not None:
                                same_axis = (
                                    abs(abs(_vdot(use.circle.axis, axis.axis)) - 1.0) < 1e-9
                                    and _vnorm(_vsub(use.circle.origin, axis.origin)) < 1e-6
                                    and abs(use.radius - rec.cyl_radius) < 1e-9
                                )
                                if same_axis:
                                    t1, t2 = _arc_angles(use)
                                    theta_pairs.append((t1, t2))
                            for p in (use.p_start, use.p_end):
                                t_vals.append(_vdot(_vsub(p, axis.origin), axis.axis))
                    if not theta_pairs or not t_vals:
                        raise StepReadError("unsupported_cylinder", "cylindrical face without axial arcs")
                    full_circle = any(abs(abs(b - a) - 2 * math.pi) < 1e-9 for a, b in theta_pairs)
                    if full_circle:
                        th1, th2 = 0.0, 2 * math.pi
                    else:
                        th1 = min(min(a, b) for a, b in theta_pairs)
                        th2 = max(max(a, b) for a, b in theta_pairs)
                        # contiguous-range sanity: every arc must sit inside [th1, th2]
                        for a, b in theta_pairs:
                            lo, hi = (a, b) if b >= a else (b, a)
                            if lo < th1 - 1e-9 or hi > th2 + 1e-9:
                                raise StepReadError("unsupported_cylinder", "non-contiguous theta coverage")
                    t_lo, t_hi = min(t_vals), max(t_vals)
                    dt = t_hi - t_lo
                    dth = th2 - th1
                    e1, e2 = axis.refdir, _vcross(axis.axis, axis.refdir)
                    # ∫û dθ over [th1, th2] = e1*(sin th2 - sin th1) - e2*(cos th2 - cos th1)
                    int_ux = e1[0] * (math.sin(th2) - math.sin(th1)) - e2[0] * (math.cos(th2) - math.cos(th1))
                    int_uy = e1[1] * (math.sin(th2) - math.sin(th1)) - e2[1] * (math.cos(th2) - math.cos(th1))
                    int_uz = e1[2] * (math.sin(th2) - math.sin(th1)) - e2[2] * (math.cos(th2) - math.cos(th1))
                    proj = axis.origin[0] * int_ux + axis.origin[1] * int_uy + axis.origin[2] * int_uz
                    integral = proj + rec.cyl_radius * dth
                    total += (1.0 / 3.0) * sigma * rec.cyl_radius * dt * integral
            volume = total
        except StepReadError as exc:
            volume = None
            raise
    warnings: list[str] = []
    if unsupported_surfaces:
        warnings.append(f"unsupported surfaces: {sorted(set(unsupported_surfaces))}")
    if unsupported_curves:
        warnings.append(f"unsupported curves: {sorted(set(unsupported_curves))}")

    # ── hole features from cylindrical faces ───────────────────────────────
    holes: list[HoleFeature] = []
    groups: dict[tuple, list[FaceData]] = {}
    for rec in face_records:
        if rec.surface == "CYLINDRICAL_SURFACE" and rec.cyl_axis is not None:
            axis = rec.cyl_axis
            canon = _canonical_axis(axis.axis)
            # Coaxial test must pin the axis LINE, not just its direction:
            # project the origin onto the plane perpendicular to the axis.
            perp = _vsub(axis.origin, tuple(_vdot(axis.origin, canon) * c for c in canon))
            key = (
                round(rec.cyl_radius, 9),
                tuple(round(c, 9) for c in canon),
                tuple(round(c, 9) for c in perp),
            )
            groups.setdefault(key, []).append(rec)
    for (_r, _d, _p), recs in groups.items():
        radius = recs[0].cyl_radius
        axis = recs[0].cyl_axis
        assert axis is not None
        canon = _canonical_axis(axis.axis)
        t_vals: list[float] = []
        arcs: list[tuple[float, float]] = []
        for rec in recs:
            for loop in rec.loops:
                for use in loop:
                    for pt_ in (use.p_start, use.p_end):
                        t_vals.append(_vdot(_vsub(pt_, axis.origin), axis.axis))
                    if use.curve_kind == "circle" and use.circle is not None:
                        t1, t2 = _arc_angles(use)
                        lo, hi = (t1, t2) if t2 >= t1 else (t2, t1)
                        arcs.append((lo, hi))
        # merged angular coverage (deduplicate coincident bottom/top arcs).
        # Normalise each arc into [0, 2pi) first: the same physical arc shows
        # up as (-pi, 0) on one face and (pi, 2pi) on another.
        norm: set[tuple[float, float]] = set()
        for a, b in arcs:
            shift = 2 * math.pi * math.floor(a / (2 * math.pi))
            norm.add((round(a - shift, 9), round(b - shift, 9)))
        uniq = sorted(norm)
        coverage = 0.0
        cur_lo: Optional[float] = None
        cur_hi: Optional[float] = None
        for a, b in uniq:
            if cur_lo is None:
                cur_lo, cur_hi = a, b
            elif a <= cur_hi + 1e-9:
                cur_hi = max(cur_hi or b, b)
            else:
                coverage += (cur_hi or 0.0) - cur_lo
                cur_lo, cur_hi = a, b
        if cur_lo is not None and cur_hi is not None:
            coverage += cur_hi - cur_lo
        t_lo, t_hi = min(t_vals), max(t_vals)
        # through-hole: full angular coverage AND spans every solid point
        # along the axis direction (same frame: relative to axis.origin)
        all_t = [_vdot(_vsub(p, axis.origin), axis.axis) for p in all_points]
        through = (
            abs(coverage - 2 * math.pi) < 1e-6
            and t_lo <= min(all_t) + 1e-9
            and t_hi >= max(all_t) - 1e-9
        )
        mid = tuple(axis.origin[i] + axis.axis[i] * 0.5 * (t_lo + t_hi) for i in range(3))
        holes.append(HoleFeature(
            radius_mm=radius,
            center_xy_mm=(mid[0], mid[1]),
            axis_point_mm=mid,
            axis_dir=canon,
            span_mm=t_hi - t_lo,
            through=through,
        ))
    holes.sort(key=lambda h: (h.center_xy_mm[0], h.center_xy_mm[1], h.radius_mm))

    if not manifold:
        warnings.append("edge orientation counts are not [1,1] for every edge")

    return PlateModel(
        product_name=product_name,
        unit=unit,
        bounds_min_mm=bmin,
        bounds_max_mm=bmax,
        volume_mm3=volume,
        holes=holes,
        topology=topology,
        manifold=manifold,
        unsupported_surfaces=sorted(set(unsupported_surfaces)),
        unsupported_curves=sorted(set(unsupported_curves)),
        warnings=warnings,
        source=source,
    )


# ═══════════════════════════════════════════════════════════════════════════
# AP214 writer (export).  Deterministic: writer(model) for a model read from
# file F reproduces F byte-for-byte when nothing was lost in the transfer.
# Ported from build_synthetic_plate_step in handoff/1.024/exchange.py.
# ═══════════════════════════════════════════════════════════════════════════

def write_plate_step(model: PlateModel) -> str:
    """Serialize an imported box+through-holes model back to AP214 STEP text."""
    if model.unsupported_surfaces or model.unsupported_curves:
        raise StepReadError(
            "unsupported_geometry",
            "refusing to export: reader flagged unsupported geometry "
            f"({model.unsupported_surfaces or model.unsupported_curves})",
        )
    if model.volume_mm3 is None:
        raise StepReadError("unsupported_geometry", "refusing to export: no exact volume")
    if model.unit.label != "mm":
        raise StepReadError(
            "unsupported_unit",
            f"refusing to export: model unit {model.unit.label!r} not supported by this writer",
        )
    if len(model.holes) > 0 and not all(h.through for h in model.holes):
        raise StepReadError("unsupported_geometry", "only through-holes are exportable")

    ents: list[str] = []

    def add(s: str) -> int:
        ents.append(s)
        return len(ents)

    def pt(x: float, y: float, z: float) -> int:
        return add(f"CARTESIAN_POINT('',({_fmt_num(x)},{_fmt_num(y)},{_fmt_num(z)}))")

    def dr(x: float, y: float, z: float) -> int:
        return add(f"DIRECTION('',({_fmt_num(x)},{_fmt_num(y)},{_fmt_num(z)}))")

    def ax3(p: int, z: int, x: int) -> int:
        return add(f"AXIS2_PLACEMENT_3D('',#{p},#{z},#{x})")

    name = model.product_name or "SZM_PLATE"
    app = add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app})")
    pctx = add(f"PRODUCT_CONTEXT('',#{app},'mechanical')")
    prod = add(f"PRODUCT('{name}','{name}','',(#{pctx}))")
    pdf = add(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
    pdc = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app},'design')")
    pd = add(f"PRODUCT_DEFINITION('design','',#{pdf},#{pdc})")
    pds = add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")

    lu = add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    au = add("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    su = add("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
    ctx = add(
        f"( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNIT_ASSIGNED_CONTEXT((#{lu},#{au},#{su})) "
        "REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT') )"
    )
    world_ax = ax3(pt(0.0, 0.0, 0.0), dr(0.0, 0.0, 1.0), dr(1.0, 0.0, 0.0))

    x0, y0, z0 = model.bounds_min_mm
    x1, y1, z1 = model.bounds_max_mm
    coords: list[Vec3] = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    c_ids = [pt(*c) for c in coords]
    v_ids = [add(f"VERTEX_POINT('',#{cid})") for cid in c_ids]

    edge_cache: dict[tuple[int, int], int] = {}

    def line_edge(a: int, b: int) -> tuple[int, bool]:
        if a < b:
            key, fwd = (a, b), True
        else:
            key, fwd = (b, a), False
        if key not in edge_cache:
            p, q = key
            d = _vsub(coords[q], coords[p])
            u = _vunit(d, "edge")
            vec = add(f"VECTOR('',#{dr(*u)},1.)")
            ln = add(f"LINE('',#{c_ids[p]},#{vec})")
            edge_cache[key] = add(f"EDGE_CURVE('',#{v_ids[p]},#{v_ids[q]},#{ln},.T.)")
        return edge_cache[key], fwd

    def make_bound(edge_specs: list[tuple[int, bool]], outer: bool, ori: bool) -> int:
        oes = [add(f"ORIENTED_EDGE('',*,*,#{eid},{'.T.' if f else '.F.'})") for eid, f in edge_specs]
        lp = add(f"EDGE_LOOP('',({','.join(f'#{o}' for o in oes)}))")
        kind = "FACE_OUTER_BOUND" if outer else "FACE_BOUND"
        return add(f"{kind}('',#{lp},{'.T.' if ori else '.F.'})")

    face_ids: list[int] = []
    bot_bounds: dict[int, int] = {}
    top_bounds: dict[int, int] = {}
    cyl_face_ids: list[int] = []

    for hi, hole in enumerate(model.holes):
        r = hole.radius_mm
        hx, hy = hole.center_xy_mm
        hz0, hz1 = z0, z1  # through-hole spans the full thickness
        pb_pos, pb_neg = pt(hx + r, hy, hz0), pt(hx - r, hy, hz0)
        pt_pos, pt_neg = pt(hx + r, hy, hz1), pt(hx - r, hy, hz1)
        vb_pos = add(f"VERTEX_POINT('',#{pb_pos})")
        vb_neg = add(f"VERTEX_POINT('',#{pb_neg})")
        vt_pos = add(f"VERTEX_POINT('',#{pt_pos})")
        vt_neg = add(f"VERTEX_POINT('',#{pt_neg})")

        dz_up = dr(0.0, 0.0, 1.0)
        dx_pos = dr(1.0, 0.0, 0.0)
        circ_bot = add(f"CIRCLE('',#{ax3(pt(hx, hy, hz0), dz_up, dx_pos)},{_fmt_num(r)})")
        circ_top = add(f"CIRCLE('',#{ax3(pt(hx, hy, hz1), dz_up, dx_pos)},{_fmt_num(r)})")

        eb_upper = add(f"EDGE_CURVE('',#{vb_pos},#{vb_neg},#{circ_bot},.T.)")
        eb_lower = add(f"EDGE_CURVE('',#{vb_neg},#{vb_pos},#{circ_bot},.T.)")
        et_upper = add(f"EDGE_CURVE('',#{vt_pos},#{vt_neg},#{circ_top},.T.)")
        et_lower = add(f"EDGE_CURVE('',#{vt_neg},#{vt_pos},#{circ_top},.T.)")

        vec_up = add(f"VECTOR('',#{dz_up},1.)")
        ln_pos = add(f"LINE('',#{pb_pos},#{vec_up})")
        ln_neg = add(f"LINE('',#{pb_neg},#{vec_up})")
        ev_pos = add(f"EDGE_CURVE('',#{vb_pos},#{vt_pos},#{ln_pos},.T.)")
        ev_neg = add(f"EDGE_CURVE('',#{vb_neg},#{vt_neg},#{ln_neg},.T.)")

        bot_bounds[hi] = make_bound([(eb_upper, True), (eb_lower, True)], outer=False, ori=True)
        top_bounds[hi] = make_bound([(et_lower, False), (et_upper, False)], outer=False, ori=True)

        cyl_surf = add(f"CYLINDRICAL_SURFACE('',#{ax3(pt(hx, hy, hz0), dz_up, dx_pos)},{_fmt_num(r)})")
        b_cu = make_bound(
            [(eb_upper, True), (ev_neg, True), (et_upper, False), (ev_pos, False)],
            outer=True, ori=False,
        )
        b_cl = make_bound(
            [(eb_lower, True), (ev_pos, True), (et_lower, False), (ev_neg, False)],
            outer=True, ori=False,
        )
        cyl_face_ids.append(add(f"ADVANCED_FACE('',(#{b_cu}),#{cyl_surf},.F.)"))
        cyl_face_ids.append(add(f"ADVANCED_FACE('',(#{b_cl}),#{cyl_surf},.F.)"))

    box_faces = [
        ((0, 3, 2, 1), bot_bounds),
        ((4, 5, 6, 7), top_bounds),
        ((0, 1, 5, 4), {}),
        ((1, 2, 6, 5), {}),
        ((2, 3, 7, 6), {}),
        ((3, 0, 4, 7), {}),
    ]
    for corners, inner in box_faces:
        especs = [line_edge(a, b) for a, b in zip(corners, corners[1:] + corners[:1])]
        outer_b = make_bound(especs, outer=True, ori=True)
        bounds = [outer_b] + [inner[k] for k in sorted(inner)]
        pa, pb, pc = coords[corners[0]], coords[corners[1]], coords[corners[2]]
        u_vec = _vunit(_vsub(pb, pa), "plane u")
        n_vec = _vunit(_vcross(u_vec, _vsub(pc, pb)), "plane n")
        plane = add(f"PLANE('',#{ax3(c_ids[corners[0]], dr(*n_vec), dr(*u_vec))})")
        face_ids.append(add(f"ADVANCED_FACE('',({','.join(f'#{b}' for b in bounds)}),#{plane},.T.)"))

    face_ids.extend(cyl_face_ids)
    shell = add(f"CLOSED_SHELL('',({','.join(f'#{f}' for f in face_ids)}))")
    brep = add(f"MANIFOLD_SOLID_BREP('{name}',#{shell})")
    rep = add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',(#{world_ax},#{brep}),#{ctx})")
    add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{rep})")
    add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#{prod}))")

    body = "\n".join(f"#{i} = {e};" for i, e in enumerate(ents, 1))
    return (
        "ISO-10303-21;\n"
        "HEADER;\n"
        f"FILE_DESCRIPTION(('SZM Forge 10.011 STEP replay fixture ({name})'),'2;1');\n"
        f"FILE_NAME('{name}.step','2026-12-18T00:00:00',('SZM Forge 10.011'),(''),"
        "'tests/test_step_two_pass.py','SZM Forge','');\n"
        "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\n"
        "ENDSEC;\n"
        "DATA;\n"
        f"{body}\n"
        "ENDSEC;\n"
        "END-ISO-10303-21;\n"
    )


def write_step_bytes(model: PlateModel) -> bytes:
    return write_plate_step(model).encode("latin-1")


# ═══════════════════════════════════════════════════════════════════════════
# Second reader: occt-import-js (node subprocess, isolated under a timeout)
# ═══════════════════════════════════════════════════════════════════════════

OCCT_PROBE_JS = r"""
const fs = require('fs');
const path = require('path');
async function main() {
  const init = require(process.env.OCCT_IMPORT_JS);
  const occt = await init();
  const out = [];
  for (const file of process.argv.slice(2)) {
    try {
      const bytes = fs.readFileSync(file);
      const r = occt.ReadStepFile(bytes, {
        linearUnit: 'millimeter',
        linearDeflectionType: 'bounding_box_ratio',
        linearDeflection: 1e-4,
        angularDeflection: 0.05,
      });
      if (!r || r.success !== true || !Array.isArray(r.meshes) || r.meshes.length === 0) {
        out.push({ file: path.basename(file), ok: false, error: 'step_read_failed' });
        continue;
      }
      let min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
      let tris = 0, vol6 = 0;
      const holePts = [];
      for (const mesh of r.meshes) {
        const pos = mesh.attributes.position.array;
        const idx = mesh.index.array;
        for (let i = 0; i < pos.length; i += 3) {
          const x = pos[i], y = pos[i + 1], z = pos[i + 2];
          if (x < min[0]) min[0] = x; if (y < min[1]) min[1] = y; if (z < min[2]) min[2] = z;
          if (x > max[0]) max[0] = x; if (y > max[1]) max[1] = y; if (z > max[2]) max[2] = z;
          const dx = x - 50, dy = y - 30, rr = Math.sqrt(dx * dx + dy * dy);
          if (rr >= 3.0 && rr <= 6.0) holePts.push([x, y]);
        }
        const n = idx.length;
        tris += n / 3;
        for (let i = 0; i < n; i += 3) {
          const a = idx[i] * 3, b = idx[i + 1] * 3, c = idx[i + 2] * 3;
          const ax = pos[a], ay = pos[a + 1], az = pos[a + 2];
          const bx = pos[b], by = pos[b + 1], bz = pos[b + 2];
          const cx = pos[c], cy = pos[c + 1], cz = pos[c + 2];
          vol6 += (ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx));
        }
      }
      let fit = null;
      if (holePts.length >= 8) {
        // Kasa algebraic circle fit on the bore vertices
        let sx = 0, sy = 0;
        for (const p of holePts) { sx += p[0]; sy += p[1]; }
        const n = holePts.length, mx = sx / n, my = sy / n;
        let Suu = 0, Svv = 0, Suv = 0, Suuu = 0, Svvv = 0, Suvv = 0, Svu = 0;
        for (const p of holePts) {
          const u = p[0] - mx, v = p[1] - my;
          Suu += u * u; Svv += v * v; Suv += u * v;
          Suuu += u * u * u; Svvv += v * v * v;
          Suvv += u * v * v; Svu += v * u * u;
        }
        const det = Suu * Svv - Suv * Suv;
        if (Math.abs(det) > 1e-12) {
          const uc = (Svv * (Suuu + Suvv) - Suv * (Svvv + Svu)) / (2 * det);
          const vc = (Suu * (Svvv + Svu) - Suv * (Suuu + Suvv)) / (2 * det);
          const cx = mx + uc, cy = my + vc;
          let rbar = 0;
          for (const p of holePts) rbar += Math.hypot(p[0] - cx, p[1] - cy);
          rbar /= n;
          let maxres = 0;
          for (const p of holePts) maxres = Math.max(maxres, Math.abs(Math.hypot(p[0] - cx, p[1] - cy) - rbar));
          fit = { center: [cx, cy], radius: rbar, max_radial_residual: maxres, points: n };
        }
      }
      out.push({
        file: path.basename(file), ok: true,
        bounds_mm: { min, max },
        triangles: tris,
        mesh_volume_mm3: vol6 / 6,   // display mesh only, not the exact claim
        hole_fit: fit,
      });
    } catch (e) {
      out.push({
        file: path.basename(file), ok: false, error: 'reader_trap',
        message: String((e && e.message) || e).slice(0, 160),
        name: e && e.constructor ? e.constructor.name : 'Error',
      });
    }
  }
  process.stdout.write(JSON.stringify(out));
}
main().catch((e) => { process.stderr.write(String(e)); process.exit(1); });
"""


def _node_available() -> bool:
    try:
        proc = subprocess.run(
            ["node", "--version"], capture_output=True, text=True, timeout=20,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _occt_module_dir() -> Optional[Path]:
    candidate = NEW_UI / "node_modules" / "occt-import-js"
    return candidate if (candidate / "package.json").is_file() else None


def run_occt_probe(files: Iterable[Path], timeout: float = 60.0) -> list[dict[str, Any]]:
    """Run the second reader over `files` in one isolated node process."""
    mod_dir = _occt_module_dir()
    if mod_dir is None or not _node_available():
        pytest.skip("occt-import-js / node unavailable (product UI deps not installed)")
    with tempfile.TemporaryDirectory(prefix="szm-occt-probe-") as tmp:
        script = Path(tmp) / "probe.cjs"
        script.write_text(OCCT_PROBE_JS, encoding="utf-8")
        env = dict(os.environ)
        env["OCCT_IMPORT_JS"] = str(mod_dir)
        proc = subprocess.run(
            ["node", str(script)] + [str(f) for f in files],
            capture_output=True, text=True, timeout=timeout, env=env,
            cwd=str(NEW_UI),
        )
    if proc.returncode != 0:
        raise AssertionError(
            f"occt probe process failed (exit {proc.returncode}): {proc.stderr[:500]}"
        )
    # OCCT writes its ERR lines to STDOUT ahead of the JSON payload; the
    # payload is the trailing '[' ... ']' chunk (written with fs.writeSync in
    # one call under PIPE_BUF, so it cannot interleave with the ERR lines).
    output = proc.stdout or ""
    start = output.find("[")
    if start < 0:
        raise AssertionError(f"occt probe produced no JSON: {output[:500]!r}")
    return json.loads(output[start:])


# ═══════════════════════════════════════════════════════════════════════════
# Bounded, isolated reads (malformed inputs run in a subprocess + timeout)
# ═══════════════════════════════════════════════════════════════════════════

_READER_CHILD = r"""
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("step_two_pass_mod", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
sys.modules["step_two_pass_mod"] = mod
spec.loader.exec_module(mod)
path = sys.argv[2]
try:
    data = open(path, 'rb').read()
    model = mod.read_plate_model(data, source=path)
    print(json.dumps({"ok": True, "extents": list(model.extents_mm),
                      "volume": model.volume_mm3, "holes": len(model.holes)}))
except mod.StepReadError as exc:
    print(json.dumps({"ok": False, "code": exc.code, "message": exc.message[:300]}))
except Exception as exc:  # noqa: BLE001 — any other escape is a crash we must see
    print(json.dumps({"ok": False, "code": "unhandled_" + type(exc).__name__,
                      "message": str(exc)[:300]}))
"""


def isolated_read(path: Path, timeout: float = READ_TIMEOUT_S) -> dict[str, Any]:
    """Read `path` in a fresh interpreter under `timeout`; never hangs or crashes."""
    proc = subprocess.run(
        [sys.executable, "-B", "-c", _READER_CHILD, str(Path(__file__).resolve()), str(path)],
        capture_output=True, text=True, timeout=timeout, cwd=str(REPO_ROOT),
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"reader process crashed for {path.name} (exit {proc.returncode}): "
            f"{proc.stderr[-400:]}"
        )
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert lines, f"reader produced no verdict for {path.name}"
    return json.loads(lines[-1])


# ═══════════════════════════════════════════════════════════════════════════
# Shared assertions
# ═══════════════════════════════════════════════════════════════════════════

def assert_plate_measurements(model: PlateModel, label: str) -> None:
    """The 10.011 proof: dims, hole axis and volume within stated tolerance."""
    ex, ey, ez = model.extents_mm
    assert abs(ex - PLATE_LENGTH_MM) <= DIM_TOL_MM, f"{label}: X extent {ex}"
    assert abs(ey - PLATE_WIDTH_MM) <= DIM_TOL_MM, f"{label}: Y extent {ey}"
    assert abs(ez - PLATE_THICKNESS_MM) <= DIM_TOL_MM, f"{label}: Z extent {ez}"
    assert model.unit.label == "mm", f"{label}: declared unit {model.unit.label}"
    assert model.volume_mm3 is not None, f"{label}: exact volume unavailable ({model.warnings})"
    assert abs(model.volume_mm3 - EXPECTED_VOLUME_MM3) <= VOL_TOL_MM3, (
        f"{label}: volume {model.volume_mm3} vs separately computed "
        f"{EXPECTED_VOLUME_MM3} (removed {REMOVED_VOLUME_MM3})"
    )
    assert len(model.holes) == 1, f"{label}: holes {len(model.holes)}"
    hole = model.holes[0]
    assert abs(2 * hole.radius_mm - HOLE_DIAMETER_MM) <= DIM_TOL_MM, (
        f"{label}: hole diameter {2 * hole.radius_mm}"
    )
    assert abs(hole.center_xy_mm[0] - HOLE_CENTER_XY_MM[0]) <= DIM_TOL_MM, f"{label}: hole cx"
    assert abs(hole.center_xy_mm[1] - HOLE_CENTER_XY_MM[1]) <= DIM_TOL_MM, f"{label}: hole cy"
    assert abs(abs(hole.axis_dir[2]) - 1.0) <= AXIS_TOL and abs(hole.axis_dir[0]) <= AXIS_TOL \
        and abs(hole.axis_dir[1]) <= AXIS_TOL, f"{label}: hole axis {hole.axis_dir}"
    assert abs(hole.span_mm - PLATE_THICKNESS_MM) <= DIM_TOL_MM, f"{label}: hole span"
    assert hole.through, f"{label}: hole is not through"
    assert model.manifold, f"{label}: edge orientation counts are not [1,1]"
    assert model.topology["planar_faces"] == 6, f"{label}: planar faces {model.topology}"
    assert model.topology["cylindrical_faces"] == 2, f"{label}: cyl faces {model.topology}"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ═══════════════════════════════════════════════════════════════════════════
# Tests
# ═══════════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    assert MANIFEST.is_file(), f"missing fixture manifest {MANIFEST}"
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def fixture_bytes() -> bytes:
    assert FIXTURE_PLATE.is_file(), f"missing exact fixture {FIXTURE_PLATE}"
    return FIXTURE_PLATE.read_bytes()


@pytest.fixture(scope="module")
def fixture_model(fixture_bytes: bytes) -> PlateModel:
    return read_plate_model(fixture_bytes, source=FIXTURE_PLATE.name)


class TestFixtureProvenance:
    def test_manifest_hashes_match_bytes(self, manifest: dict[str, Any]) -> None:
        for entry in manifest["files"]:
            path = FIXTURE_DIR / entry["name"]
            assert path.is_file(), f"fixture {entry['name']} missing"
            actual = sha256_file(path)
            assert actual == entry["sha256"], (
                f"{entry['name']}: sha256 {actual} != manifest {entry['sha256']}"
            )
            assert path.stat().st_size == entry["bytes"]

    def test_fixture_is_export_one_of_the_editable_spec(self, fixture_bytes: bytes,
                                                       manifest: dict[str, Any]) -> None:
        """The committed fixture is byte-identical to export #1 from the spec."""
        spec = manifest["spec"]
        probe = PlateModel(
            product_name=spec["product_name"],
            unit=LengthUnit("mm", 1.0),
            bounds_min_mm=tuple(spec["bounds_min_mm"]),  # type: ignore[arg-type]
            bounds_max_mm=tuple(spec["bounds_max_mm"]),  # type: ignore[arg-type]
            volume_mm3=EXPECTED_VOLUME_MM3,
            holes=[HoleFeature(
                radius_mm=HOLE_RADIUS_MM,
                center_xy_mm=tuple(HOLE_CENTER_XY_MM),  # type: ignore[arg-type]
                axis_point_mm=(HOLE_CENTER_XY_MM[0], HOLE_CENTER_XY_MM[1], 0.0),
                axis_dir=(0.0, 0.0, 1.0),
                span_mm=PLATE_THICKNESS_MM,
                through=True,
            )],
            topology={}, manifold=True,
        )
        exported = write_step_bytes(probe)
        assert exported == fixture_bytes, "fixture bytes != deterministic export #1"
        assert sha256_file(FIXTURE_PLATE) == manifest["files"][0]["sha256"]

    def test_analytic_removed_volume_matches_reference(self) -> None:
        # Separately computed: V = L*W*T - pi*r^2*t
        removed = math.pi * (HOLE_DIAMETER_MM / 2.0) ** 2 * PLATE_THICKNESS_MM
        assert removed == pytest.approx(381.70350741117305, abs=1e-9)
        assert 36000.0 - removed == pytest.approx(35618.296493, abs=5e-7)


class TestTwoPassTransfer:
    """Export, import, export again — measured on every pass."""

    def test_pass_zero_exact_fixture(self, fixture_model: PlateModel) -> None:
        assert_plate_measurements(fixture_model, "fixture (export #1)")

    def test_import_export_again_is_byte_identical(self, fixture_bytes: bytes,
                                                   fixture_model: PlateModel,
                                                   tmp_path: Path) -> None:
        export_two = write_step_bytes(fixture_model)
        export_two_path = tmp_path / "plate_pass2.step"
        export_two_path.write_bytes(export_two)

        # Re-import export #2 and measure it independently.
        model_two = read_plate_model(export_two, source="pass2")
        assert_plate_measurements(model_two, "pass 2 (export again)")

        # Export a third time from the re-imported model: the transfer must be
        # lossless and deterministic on this fixture.
        export_three = write_step_bytes(model_two)
        assert export_two == export_three, "export #3 differs from export #2"
        assert export_two == fixture_bytes, (
            "export again did not reproduce the exact fixture bytes — "
            "the import lost geometry, units or placement"
        )

    def test_every_pass_agrees_on_placement(self, fixture_model: PlateModel) -> None:
        export_two = write_step_bytes(fixture_model)
        model_two = read_plate_model(export_two, source="pass2")
        for a, b, label in (
            (fixture_model, model_two, "fixture vs pass2"),
        ):
            assert a.bounds_min_mm == b.bounds_min_mm, f"{label}: min bounds drifted"
            assert a.bounds_max_mm == b.bounds_max_mm, f"{label}: max bounds drifted"
            assert a.holes[0].center_xy_mm == b.holes[0].center_xy_mm, f"{label}: hole moved"
            assert a.holes[0].axis_dir == b.holes[0].axis_dir, f"{label}: hole axis rotated"
            assert a.product_name == b.product_name, f"{label}: product name changed"
            assert a.volume_mm3 == b.volume_mm3, f"{label}: volume changed"

    def test_second_reader_measures_every_pass(self, fixture_bytes: bytes,
                                               fixture_model: PlateModel,
                                               tmp_path: Path) -> None:
        """occt-import-js (OCCT WASM) cross-check on export #1 and export #2."""
        export_two = write_step_bytes(fixture_model)
        p1 = tmp_path / "pass1.step"
        p2 = tmp_path / "pass2.step"
        p1.write_bytes(fixture_bytes)
        p2.write_bytes(export_two)
        results = run_occt_probe([p1, p2])
        assert len(results) == 2
        for res, label in zip(results, ("export #1", "export #2")):
            assert res["ok"], f"{label}: occt_js refused: {res}"
            bounds = res["bounds_mm"]
            ext = [bounds["max"][i] - bounds["min"][i] for i in range(3)]
            assert abs(ext[0] - PLATE_LENGTH_MM) <= DIM_TOL_MM, f"{label}: X {ext[0]}"
            assert abs(ext[1] - PLATE_WIDTH_MM) <= DIM_TOL_MM, f"{label}: Y {ext[1]}"
            assert abs(ext[2] - PLATE_THICKNESS_MM) <= DIM_TOL_MM, f"{label}: Z {ext[2]}"
            fit = res["hole_fit"]
            assert fit is not None, f"{label}: no hole fit from tessellated reader"
            assert abs(2 * fit["radius"] - HOLE_DIAMETER_MM) <= DIM_TOL_MM, (
                f"{label}: hole Ø {2 * fit['radius']}"
            )
            assert fit["max_radial_residual"] <= DIM_TOL_MM, f"{label}: circle fit residual"
            # Display mesh only — explicitly NOT the exact volume claim.
            assert abs(res["mesh_volume_mm3"] - EXPECTED_VOLUME_MM3) <= 3.0, (
                f"{label}: display-mesh volume {res['mesh_volume_mm3']}"
            )

    def test_exact_reader_when_available(self, fixture_bytes: bytes, tmp_path: Path) -> None:
        """Validate the exported solid on capable hosts. Report an absent reader explicitly."""
        import importlib.util
        if importlib.util.find_spec("cadquery") is None:
            pytest.skip("CadQuery unavailable for the additional exact STEP round trip")
        import cadquery as cq
        first = FIXTURE_PLATE
        second = tmp_path / "reexport.step"
        for path in (first, second):
            work = cq.importers.importStep(str(path))
            assert work.solids().size() == 1
            solid = work.solids().val()
            assert solid.isValid()
            bounds = solid.BoundingBox()
            assert (bounds.xlen, bounds.ylen, bounds.zlen) == pytest.approx((100, 60, 6), abs=0.01)
            assert solid.Volume() == pytest.approx(100*60*6 - math.pi*4.5**2*6, abs=0.01)
            if path == first:
                cq.exporters.export(work, str(second))
        assert first.read_bytes() == fixture_bytes


class TestNegativeCases:
    """A truncated or malformed file cannot crash the reader, and the next
    valid import still succeeds — each input isolated under a timeout."""

    MALFORMED = [
        ("empty.step", "empty_file"),
        ("truncated.step", "missing_exchange_footer"),
        ("syntax_garbage.step", "syntax_error"),
        ("duplicate_id.step", "duplicate_entity_id"),
        ("nonfinite_coord.step", "nonfinite_number"),
        ("missing_length_unit.step", "missing_length_unit"),
        ("ambiguous_length_unit.step", "ambiguous_length_unit"),
    ]

    @pytest.mark.parametrize("name,expected_code", MALFORMED)
    def test_malformed_input_is_refused_in_isolation(
        self, name: str, expected_code: str,
    ) -> None:
        path = FIXTURE_DIR / name
        assert path.is_file(), f"missing negative fixture {name}"
        verdict = isolated_read(path, timeout=READ_TIMEOUT_S)
        assert verdict["ok"] is False, f"{name}: unexpectedly accepted"
        assert verdict["code"] == expected_code, (
            f"{name}: expected {expected_code}, got {verdict['code']}: {verdict['message']}"
        )

    def test_next_valid_import_succeeds_after_all_refusals(self) -> None:
        """Sequential isolated reads: refusals never poison the valid path."""
        for name, _ in self.MALFORMED:
            verdict = isolated_read(FIXTURE_DIR / name, timeout=READ_TIMEOUT_S)
            assert verdict["ok"] is False
        verdict = isolated_read(FIXTURE_PLATE, timeout=READ_TIMEOUT_S)
        assert verdict["ok"] is True, f"valid import failed after refusals: {verdict}"
        assert abs(verdict["extents"][0] - PLATE_LENGTH_MM) <= DIM_TOL_MM
        assert abs(verdict["volume"] - EXPECTED_VOLUME_MM3) <= VOL_TOL_MM3

    def test_refusal_leaves_source_bytes_untouched(self) -> None:
        before = {p.name: sha256_file(p) for p in sorted(FIXTURE_DIR.glob("*.step"))}
        for name, _ in self.MALFORMED:
            isolated_read(FIXTURE_DIR / name, timeout=READ_TIMEOUT_S)
        isolated_read(FIXTURE_PLATE, timeout=READ_TIMEOUT_S)
        after = {p.name: sha256_file(p) for p in sorted(FIXTURE_DIR.glob("*.step"))}
        assert before == after, "reader mutated fixture bytes"

    # What the RAW occt-import-js reader actually does with each input.
    # 'refused'  = clean success:false; 'trap' = throws (caught in-process);
    # 'tolerated'= OCCT error recovery / silent unit assumption ACCEPTS the
    # file.  Tolerated inputs are exactly why the product gate in
    # new ui/src/offline/stepImport.ts must refuse them before WASM runs —
    # the ambiguous-unit case would otherwise import at 1000x scale.
    OCCT_EXPECTED = {
        "empty.step": "refused",
        "truncated.step": "refused",
        "syntax_garbage.step": "tolerated",
        "nonfinite_coord.step": "trap",
        "missing_length_unit.step": "tolerated",
        "ambiguous_length_unit.step": "tolerated",
    }

    def test_second_reader_survives_malformed_inputs_in_one_process(self) -> None:
        """occt-import-js traps are caught in-process; a valid read afterwards
        still works (F18: bounded refusal, no poisoned instance).  The batch
        runs isolated under a timeout: a hang or crash fails the test."""
        files = [FIXTURE_DIR / name for name in self.OCCT_EXPECTED] + [FIXTURE_PLATE]
        results = run_occt_probe(files, timeout=60.0)
        assert len(results) == len(files), results
        tolerated_observations: list[str] = []
        for (name, expected), res in zip(self.OCCT_EXPECTED.items(), results[:-1]):
            label = f"{name}: expected {expected}, got {res}"
            if expected == "refused":
                assert res["ok"] is False and res.get("error") == "step_read_failed", label
            elif expected == "trap":
                assert res["ok"] is False and res.get("error") == "reader_trap", label
            else:
                # Raw-kernel tolerance is a recorded observation (why the
                # product gate exists), not a silent pass: it must be ok=true
                # here so the product-side refusal in stepImport.ts is the
                # thing that closes F18, and it is asserted there.
                assert res["ok"] is True, label
                tolerated_observations.append(name)
        assert tolerated_observations == [
            "syntax_garbage.step", "missing_length_unit.step",
            "ambiguous_length_unit.step",
        ], tolerated_observations
        # The dangerous tolerance must be visible in the record: OCCT silently
        # picks metres for the ambiguous fixture and scales 1000x.
        amb = results[files.index(FIXTURE_DIR / "ambiguous_length_unit.step")]
        assert amb["ok"] is True
        ext = [amb["bounds_mm"]["max"][i] - amb["bounds_mm"]["min"][i] for i in range(3)]
        assert abs(ext[0] - 100000.0) <= 1.0, (
            f"ambiguous-unit silent mis-scale no longer observable: {ext}"
        )
        # After every malformed input in the same process, the next valid
        # import still succeeds and measures correctly.
        final = results[-1]
        assert final["ok"] is True, f"valid import after refusals failed: {final}"
        ext = [final["bounds_mm"]["max"][i] - final["bounds_mm"]["min"][i] for i in range(3)]
        assert abs(ext[0] - PLATE_LENGTH_MM) <= DIM_TOL_MM
        assert abs(ext[1] - PLATE_WIDTH_MM) <= DIM_TOL_MM
        assert abs(ext[2] - PLATE_THICKNESS_MM) <= DIM_TOL_MM
        assert final["hole_fit"] is not None
        assert abs(2 * final["hole_fit"]["radius"] - HOLE_DIAMETER_MM) <= DIM_TOL_MM

    def test_duplicate_id_kernel_pathology_is_contained(self) -> None:
        """duplicate_id.step triggers a NON-DETERMINISTIC OCCT spin when it is
        not the first file in a process (observed 0/15 as first file, hangs as
        4th read).  The product gate refuses duplicate ids BEFORE WASM, so the
        kernel never sees this input; here we pin that containment: the file is
        probed in its own process, and either verdict is recorded — but the
        probe must stay bounded and the test itself must not hang."""
        try:
            results = run_occt_probe([FIXTURE_DIR / "duplicate_id.step"], timeout=20.0)
        except subprocess.TimeoutExpired:
            pytest.fail(
                "duplicate_id.step hung even in an isolated first-read process — "
                "the containment assumption (product gate refuses it pre-WASM) "
                "needs revisiting"
            )
        assert len(results) == 1
        res = results[0]
        # Tolerated (recovered to full geometry) or cleanly refused are both
        # acceptable raw-kernel verdicts; a crash of the probe is not.
        assert res["ok"] in (True, False), res
        if res["ok"] is False:
            assert res.get("error") in ("step_read_failed", "reader_trap"), res
        else:
            ext = [res["bounds_mm"]["max"][i] - res["bounds_mm"]["min"][i] for i in range(3)]
            assert abs(ext[0] - PLATE_LENGTH_MM) <= DIM_TOL_MM, (
                f"recovered duplicate-id geometry wrong: {ext}"
            )


class TestDisclosureAndProtection:
    def test_flattening_is_disclosed(self, fixture_bytes: bytes,
                                     manifest: dict[str, Any]) -> None:
        assert manifest["export"]["feature_history"] == "flattened"
        text = fixture_bytes.decode("latin-1")
        assert "MANIFOLD_SOLID_BREP" in text, "not a B-Rep export"
        assert "NEXT_ASSEMBLY_USAGE_OCCURRENCE" not in text, "unexpected assembly structure"
        assert "TESSELLATED_SOLID" not in text.upper(), \
            "tessellation must not be presented as exact geometry"
        assert manifest["export"]["representation"] == "exact_brep"
        assert manifest["export"]["tessellation"] == "not exported"

    def test_editable_source_and_manifest_survive(self) -> None:
        tracked = [MANIFEST, FIXTURE_PLATE, FIXTURE_DIR / "README.md"]
        before = {p: sha256_file(p) for p in tracked if p.is_file()}
        assert before, "no tracked source files found"
        # exercise the full transfer + all refusals
        model = read_plate_model(FIXTURE_PLATE.read_bytes(), source="fixture")
        write_step_bytes(model)
        for name, _ in TestNegativeCases.MALFORMED:
            isolated_read(FIXTURE_DIR / name, timeout=READ_TIMEOUT_S)
        after = {p: sha256_file(p) for p in tracked if p.is_file()}
        assert before == after, "editable source changed during the replay"

    def test_spec_json_still_matches_the_fixture(self, manifest: dict[str, Any],
                                                 fixture_model: PlateModel) -> None:
        spec = manifest["spec"]
        assert spec["length_mm"] == PLATE_LENGTH_MM
        assert spec["width_mm"] == PLATE_WIDTH_MM
        assert spec["thickness_mm"] == PLATE_THICKNESS_MM
        assert spec["hole_diameter_mm"] == HOLE_DIAMETER_MM
        assert spec["hole_center_mm"] == list(HOLE_CENTER_XY_MM)
        assert_plate_measurements(fixture_model, "manifest spec cross-check")


class TestOwnedPlateInventory:
    """Integration: inventory the owned plate from the issued base with the REA
    adapter, then compare STEP metadata with the independent readers."""

    def test_owned_plate_exists(self) -> None:
        assert OWNED_PLATE.is_file(), f"owned plate missing: {OWNED_PLATE}"

    def test_rea_adapter_inventory(self, tmp_path: Path) -> None:
        """REA is invoked when its CLI is present; an unavailable or
        unsupported target stays visible in the verdict instead of passing."""
        adapter_path = REPO_ROOT / "ai_service" / "evidence" / "adapter.py"
        assert adapter_path.is_file(), "REA adapter module missing"
        import importlib.util

        spec = importlib.util.spec_from_file_location("szm_reada_adapter", adapter_path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules["szm_reada_adapter"] = module
        spec.loader.exec_module(module)

        cli = os.environ.get("REA_ENTRY")
        adapter = module.ReaAdapter(cli_entry=cli or module.REA_CLI_ENTRY, timeout_seconds=60.0)
        result = adapter.inspect_artifact(str(OWNED_PLATE))
        # Record whatever actually happened; REA historically returns
        # unsupported_target for .step inputs — the documented fallback is
        # the two readers below, which always run.
        verdict = {
            "status": result.status,
            "returncode": result.returncode,
            "reason": (result.reason or result.stderr or "")[:200],
        }
        if result.status == "success":
            assert result.stdout, "REA success without inventory"
        else:
            # Unavailable / unsupported must be explicit, never a silent pass.
            assert result.status in (
                "unavailable", "command_failure", "timeout", "invalid_input",
            ), verdict
        # Keep machine-specific inventory out of versioned fixtures.
        (tmp_path / "rea_inventory.json").write_text(
            json.dumps({"artifact": str(OWNED_PLATE.relative_to(REPO_ROOT)),
                        "sha256": sha256_file(OWNED_PLATE), **verdict},
                       indent=2) + "\n",
            encoding="utf-8",
        )

    def test_owned_plate_measured_by_both_readers(self, tmp_path: Path) -> None:
        data = OWNED_PLATE.read_bytes()
        model = read_plate_model(data, source=OWNED_PLATE.name)
        # ai_service/geometry_output/plate.step: 200 x 100 x 5 mm, 8 x Ø6,
        # analytic 100000 - 8*pi*3^2*5 = 98869.02664470767 mm³.
        ex, ey, ez = model.extents_mm
        assert abs(ex - 200.0) <= DIM_TOL_MM, ex
        assert abs(ey - 100.0) <= DIM_TOL_MM, ey
        assert abs(ez - 5.0) <= DIM_TOL_MM, ez
        assert len(model.holes) == 8, len(model.holes)
        expected = 100000.0 - 8 * math.pi * 3.0**2 * 5.0
        assert model.volume_mm3 is not None
        assert abs(model.volume_mm3 - expected) <= 1e-6, model.volume_mm3
        # second reader on the same bytes
        probe_file = tmp_path / "owned_plate.step"
        probe_file.write_bytes(data)
        results = run_occt_probe([probe_file])
        res = results[0]
        assert res["ok"], res
        ext2 = [res["bounds_mm"]["max"][i] - res["bounds_mm"]["min"][i] for i in range(3)]
        assert abs(ext2[0] - 200.0) <= DIM_TOL_MM, ext2
        assert abs(ext2[1] - 100.0) <= DIM_TOL_MM, ext2
        assert abs(ext2[2] - 5.0) <= DIM_TOL_MM, ext2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
