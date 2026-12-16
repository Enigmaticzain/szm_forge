#!/usr/bin/env python3
"""SZM Forge 1.024 — Independent STEP exchange checker.

Technical evidence harness for set 1 job 1.024 (preparing for 6.001).
Checks STEP (ISO-10303-21) files against the accepted metrology pack
``SZM-MET-002-v1`` (``tests/fixtures/metrology/manifest.json``) without
importing ``scripts/generate_metrology_fixtures.py`` or
``scripts/check_metrology.py``.

Design rules
------------
1. Standard-library Python only for the core CLI and Reader A (Part 21),
   so it executes on bare Python 3.11+ without third-party wheels.
2. Multi-reader cross-check (every available reader runs independently):
   - ``part21``  : Pure-Python ISO-10303-21 Part 21 parser + analytic
                   planar/cylindrical/circular B-Rep geometry evaluator
                   (does NOT share OpenCascade code). Computes declared
                   units, bounds, length/width/thickness, hole diameters,
                   topology counts, edge-manifoldness and analytic volume.
                   Explicitly flags unsupported surface types (e.g.
                   B-spline, conical, toroidal, spherical) rather than
                   inventing volume.
   - ``occt_js`` : Node.js ``occt-import-js`` (OpenCascade WASM, same
                   package pinned in ``new ui/package-lock.json``).
                   Requests millimetre output, measures AABB, signed
                   divergence-theorem volume, and fits cylinder axis +
                   Kasa 2D circle directly to triangulated interior B-Rep
                   faces to recover hole diameter, center, axis, axial
                   span, radial residual and inward/outward orientation.
                   Explicitly records that it shares the OCCT family and
                   does not expose the file's declared unit header.
   - ``ocp``     : Optional native Python ``OCP`` (OpenCascade via
                   ``cadquery-ocp``) using ``STEPControl_Reader``,
                   ``FileUnits``, ``BRepCheck_Analyzer``,
                   ``BRepBndLib.AddOptimal_s``, ``BRepGProp``, and
                   ``BRepAdaptor_Surface``. Marked ``unavailable`` (never
                   silently passed) when ``OCP`` or ``libGL.so.1`` is absent.
   - ``freecad`` : Optional headless FreeCAD (``freecadcmd`` / ``FreeCADCmd``)
                   via ``Part.read``. Marked ``unavailable`` when absent.
3. Optional ``--cad-service`` probe drives the real ``cad_service`` FastAPI
   app on ``tests/fixtures/metrology/cad_service_cases.json`` (control and
   drilled plate): inspects capability probe, ``/cad/mass-properties``,
   ``/cad/export`` (STEP 501 refusal in mesh mode, or exact STEP bytes fed
   into all available readers in exact mode), mesh-native standard-part
   STEP refusal, and on-disk editable ``DocumentStore`` byte survival.
4. Because ``tests/fixtures/metrology/`` at ``86967f4b9`` commits
   ``cube_10mm.step`` (and not ``plate_*.step``), the suite also builds
   deterministic, synthetic AP214 control/drilled plate fixtures strictly
   from the dimensions in ``manifest.json`` ``SZM-MET-002-v1``, labeled
   explicitly as ``synthetic_from_manifest`` (never presented as output
   of ``cad_service``).
5. Exit codes:
   - 0 : all executed checks matched expected outcome (and every
         ``--require-reader`` ran). Note: ``complete_coverage`` is false
         whenever optional readers (e.g. ``ocp``, ``freecad``) are
         unavailable; a passing suite never certifies the feature.
   - 1 : at least one executed check failed or produced a discrepancy.
   - 2 : usage/input error, missing fixture pack, missing required reader,
         or unreadable/malformed STEP in ``--inspect`` / ``--check``.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

# Avoid writing __pycache__ inside handoff/1.024 when invoked.
sys.dont_write_bytecode = True

EXPECTED_PRODUCT_SHA = "86967f4b900bfefca1635a841a4810d6dd13e23f"
EXPECTED_MANIFEST_ID = "SZM-MET-002-v1"
EXPECTED_SCHEMA_VERSION = 1

ALL_READERS = ("part21", "occt_js", "ocp", "freecad")

SI_PREFIX_TO_METRE: dict[str | None, float] = {
    "EXA": 1e18,
    "PETA": 1e15,
    "TERA": 1e12,
    "GIGA": 1e9,
    "MEGA": 1e6,
    "KILO": 1e3,
    "HECTO": 1e2,
    "DECA": 1e1,
    None: 1.0,
    "DECI": 1e-1,
    "CENTI": 1e-2,
    "MILLI": 1e-3,
    "MICRO": 1e-6,
    "NANO": 1e-9,
    "PICO": 1e-12,
    "FEMTO": 1e-15,
    "ATTO": 1e-18,
}

SI_PREFIX_LABEL: dict[str | None, str] = {
    "KILO": "km",
    None: "m",
    "DECI": "dm",
    "CENTI": "cm",
    "MILLI": "mm",
    "MICRO": "um",
    "NANO": "nm",
}

KNOWN_CONVERSION_MM: dict[str, tuple[str, float]] = {
    "INCH": ("inch", 25.4),
    "IN": ("inch", 25.4),
    "FOOT": ("foot", 304.8),
    "FT": ("foot", 304.8),
    "YARD": ("yard", 914.4),
    "MIL": ("mil", 0.0254),
    "MICROINCH": ("microinch", 2.54e-5),
}

# Built-in fallback copy of SZM-MET-002-v1 values for standalone --check use
# when a checkout of main (without tests/fixtures/metrology) inspects a STEP.
BUILTIN_SZM_MET_002: dict[str, Any] = {
    "schema_version": 1,
    "id": EXPECTED_MANIFEST_ID,
    "length_unit": "mm",
    "inputs": {
        "cube_10mm.step": {
            "sha256": "469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a",
            "native_unit": "mm",
            "bounds_mm": [[0.0, 0.0, 0.0], [10.0, 10.0, 10.0]],
            "volume_mm3": 1000.0,
        }
    },
    "plate": {
        "length_mm": 100.0,
        "width_mm": 60.0,
        "thickness_mm": 6.0,
        "hole_diameter_mm": 9.0,
        "hole_center_mm": [0.0, 0.0],
        "control_bounds_mm": [[-50.0, -30.0, 0.0], [50.0, 30.0, 6.0]],
        "control_volume_mm3": 36000.0,
        "drilled_bounds_mm": [[-50.0, -30.0, 0.0], [50.0, 30.0, 6.0]],
        "drilled_volume_mm3": 36000.0 - math.pi * 4.5**2 * 6.0,
    },
    "tolerances": {
        "exact_length_mm": 1e-6,
        "exact_area_mm2": 1e-5,
        "exact_volume_mm3": 1e-5,
        "ui_length_mm": 0.05,
        "tessellation_length_mm": 0.25,
        "tessellation_volume_mm3": 3.0,
    },
}

# Exact literal STEP text emitted by src/CAD/CADImporter.cpp:CADExporter::ExportToSTEP
# on 86967f4b900bfefca1635a841a4810d6dd13e23f (lines 281-297). MANIFOLD_SOLID_BREP
# points to AXIS2_PLACEMENT_3D #13 with no CLOSED_SHELL, faces, or unit context.
CAD_EXPORTER_STUB_STEP = (
    "ISO-10303-21;\n"
    "HEADER;\n"
    "FILE_DESCRIPTION(('SZM Forge CADExporter STEP'),'2;1');\n"
    "FILE_NAME('stub.step','2026-10-23T18:00:00',('SZM'),('SZM Forge'),"
    "'SZM CADExporter','SZM Forge','');\n"
    "FILE_SCHEMA(('CONFIG_CONTROL_DESIGN'));\n"
    "ENDSEC;\n"
    "DATA;\n"
    "#1 = APPLICATION_CONTEXT('mechanical design');\n"
    "#10 = CARTESIAN_POINT('Origin',(0.,0.,0.));\n"
    "#11 = DIRECTION('ZAxis',(0.,0.,1.));\n"
    "#12 = DIRECTION('XAxis',(1.,0.,0.));\n"
    "#13 = AXIS2_PLACEMENT_3D('Placement',#10,#11,#12);\n"
    "#20 = MANIFOLD_SOLID_BREP('SZM_Solid',#13);\n"
    "ENDSEC;\n"
    "END-ISO-10303-21;\n"
)


# ---------------------------------------------------------------------------
# Basic 3D vector & JSON helpers
# ---------------------------------------------------------------------------

Vec3 = tuple[float, float, float]


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a: Vec3) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _unit(a: Vec3, label: str = "vector") -> Vec3:
    n = _norm(a)
    if not math.isfinite(n) or n <= 1e-15:
        raise StepParseError("degenerate_vector", f"Degenerate zero-length {label}: {a!r}")
    return (a[0] / n, a[1] / n, a[2] / n)


def _orthonormal_basis(axis: Vec3, ref: Vec3 | None = None) -> tuple[Vec3, Vec3, Vec3]:
    z = _unit(axis, "axis")
    if ref is not None:
        r = _sub(ref, _scale(z, _dot(ref, z)))
        if _norm(r) > 1e-12:
            x = _unit(r, "ref_direction")
            return x, _cross(z, x), z
    trial: Vec3 = (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 1.0, 0.0)
    x = _unit(_cross(z, trial), "basis_x")
    return x, _cross(z, x), z


def _canonical_axis(axis: Vec3) -> Vec3:
    u = _unit(axis, "axis")
    for c in (u[2], u[1], u[0]):
        if abs(c) > 1e-9:
            return u if c > 0 else (-u[0], -u[1], -u[2])
    return u


def _safe_json(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, (list, tuple)):
        return [_safe_json(x) for x in value]
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in value.items()}
    return value


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _near(actual: float, expected: float, abs_tol: float, rel_tol: float = 0.0) -> tuple[bool, float, float]:
    """Tolerance rule from docs/engineering/VALIDATION_FRAMEWORK.md."""
    limit = max(abs_tol, rel_tol * abs(expected))
    err = abs(actual - expected)
    return math.isfinite(actual) and err <= limit, err, limit


def _fmt_num(x: float) -> str:
    if x == 0.0:
        return "0."
    if abs(x - round(x)) < 1e-12 and abs(x) < 1e12:
        return f"{int(round(x))}."
    s = f"{x:.15G}"
    if "." not in s and "E" not in s:
        s += "."
    return s


# ---------------------------------------------------------------------------
# Reader A: Independent pure-Python ISO-10303-21 (Part 21) parser & evaluator
# ---------------------------------------------------------------------------

class StepParseError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Ref:
    entity_id: int


@dataclass(frozen=True)
class EnumVal:
    name: str


@dataclass(frozen=True)
class TypedVal:
    type_name: str
    value: Any


class _NullType:
    def __repr__(self) -> str:
        return "$"


class _DerivedType:
    def __repr__(self) -> str:
        return "*"


NULL = _NullType()
DERIVED = _DerivedType()


@dataclass(frozen=True)
class SimpleEntity:
    type_name: str
    args: list[Any]


@dataclass(frozen=True)
class ComplexEntity:
    components: list[SimpleEntity]


EntityValue = SimpleEntity | ComplexEntity

_TOKEN_RE = re.compile(
    r"""
    \s*
    (?:
        (?P<LPAREN>\()
      | (?P<RPAREN>\))
      | (?P<COMMA>,)
      | (?P<NULL>\$)
      | (?P<DERIVED>\*)
      | (?P<REF>\#\d+)
      | (?P<ENUM>\.[A-Za-z_][A-Za-z0-9_]*\.)
      | (?P<STR>'(?:''|[^'])*')
      | (?P<NUM>[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[Ee][+-]?\d+)?)
      | (?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)
      | (?P<BAD>.)
    )
    """,
    re.VERBOSE | re.DOTALL,
)


def _strip_comments_and_split(text: str) -> list[str]:
    """Strip /* ... */ comments outside strings and split on ';' outside strings."""
    if "\x00" in text:
        raise StepParseError("nul_byte", "STEP payload contains NUL bytes")
    statements: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            buf.append(ch)
            if ch == "'":
                if i + 1 < n and text[i + 1] == "'":
                    buf.append("'")
                    i += 2
                    continue
                in_str = False
            i += 1
            continue
        if ch == "'":
            in_str = True
            buf.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                raise StepParseError("unterminated_comment", "Unterminated /* comment in STEP file")
            buf.append(" ")
            i = end + 2
            continue
        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += 1
            continue
        if ord(ch) < 32 and ch not in ("\n", "\r", "\t"):
            raise StepParseError("control_character", f"Unexpected control byte 0x{ord(ch):02x} in STEP file")
        buf.append(ch)
        i += 1
    if in_str:
        raise StepParseError("unterminated_string", "Unterminated string literal in STEP file")
    trailing = "".join(buf).strip()
    if trailing:
        raise StepParseError(
            "missing_semicolon",
            f"Trailing unterminated statement (missing ';'): {trailing[:80]!r}",
        )
    return statements


def _tokenize(expr: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    n = len(expr)
    while pos < n:
        m = _TOKEN_RE.match(expr, pos)
        if not m:
            break
        pos = m.end()
        kind = m.lastgroup
        if kind is None:
            continue
        val = m.group(kind)
        if kind == "BAD":
            if val.isspace():
                continue
            raise StepParseError("syntax_error", f"Unexpected character {val!r} in {expr[:80]!r}")
        tokens.append((kind, val))
    return tokens


class _ExprParser:
    def __init__(self, tokens: list[tuple[str, str]], context: str) -> None:
        self.tokens = tokens
        self.pos = 0
        self.context = context

    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self, expected: str | None = None) -> tuple[str, str]:
        tok = self.peek()
        if tok is None:
            raise StepParseError("unexpected_eof", f"Unexpected end of expression in {self.context}")
        if expected is not None and tok[0] != expected:
            raise StepParseError(
                "syntax_error",
                f"Expected {expected}, got {tok[0]} ({tok[1]!r}) in {self.context}",
            )
        self.pos += 1
        return tok

    def parse_instance(self) -> EntityValue:
        tok = self.peek()
        if tok is None:
            raise StepParseError("empty_entity", f"Empty entity expression in {self.context}")
        if tok[0] == "LPAREN":
            self.take("LPAREN")
            comps: list[SimpleEntity] = []
            while self.peek() is not None and self.peek()[0] != "RPAREN":  # type: ignore[index]
                comps.append(self.parse_simple())
            if not comps:
                raise StepParseError("empty_complex_entity", f"Empty complex entity in {self.context}")
            self.take("RPAREN")
            val: EntityValue = ComplexEntity(comps)
        elif tok[0] == "IDENT":
            val = self.parse_simple()
        else:
            raise StepParseError("syntax_error", f"Invalid entity start {tok[1]!r} in {self.context}")
        if self.peek() is not None:
            raise StepParseError(
                "trailing_tokens",
                f"Unexpected trailing token {self.peek()[1]!r} in {self.context}",  # type: ignore[index]
            )
        return val

    def parse_simple(self) -> SimpleEntity:
        _, ident = self.take("IDENT")
        args = self.parse_list()
        return SimpleEntity(ident.upper(), args)

    def parse_list(self) -> list[Any]:
        self.take("LPAREN")
        items: list[Any] = []
        if self.peek() is not None and self.peek()[0] == "RPAREN":  # type: ignore[index]
            self.take("RPAREN")
            return items
        while True:
            items.append(self.parse_param())
            nxt = self.peek()
            if nxt is None:
                raise StepParseError("unclosed_paren", f"Unclosed '(' in {self.context}")
            if nxt[0] == "COMMA":
                self.take("COMMA")
                continue
            if nxt[0] == "RPAREN":
                self.take("RPAREN")
                return items
            raise StepParseError(
                "syntax_error",
                f"Expected ',' or ')', got {nxt[1]!r} in {self.context}",
            )

    def parse_param(self) -> Any:
        tok = self.peek()
        if tok is None:
            raise StepParseError("unexpected_eof", f"Missing parameter in {self.context}")
        kind, val = tok
        if kind == "NULL":
            self.pos += 1
            return NULL
        if kind == "DERIVED":
            self.pos += 1
            return DERIVED
        if kind == "REF":
            self.pos += 1
            eid = int(val[1:])
            if eid <= 0:
                raise StepParseError("invalid_entity_id", f"Non-positive reference {val} in {self.context}")
            return Ref(eid)
        if kind == "ENUM":
            self.pos += 1
            return EnumVal(val[1:-1].upper())
        if kind == "STR":
            self.pos += 1
            return val[1:-1].replace("''", "'")
        if kind == "NUM":
            self.pos += 1
            if "." in val or "e" in val or "E" in val:
                f = float(val)
                if not math.isfinite(f):
                    raise StepParseError("nonfinite_number", f"Non-finite number {val!r} in {self.context}")
                return f
            return int(val)
        if kind == "LPAREN":
            return self.parse_list()
        if kind == "IDENT":
            # Typed parameter e.g. LENGTH_MEASURE(25.4). Bare NaN/Inf fails here.
            self.pos += 1
            if self.peek() is not None and self.peek()[0] == "LPAREN":  # type: ignore[index]
                inner = self.parse_list()
                if len(inner) != 1:
                    raise StepParseError(
                        "syntax_error",
                        f"Typed parameter {val} expects 1 value, got {len(inner)} in {self.context}",
                    )
                return TypedVal(val.upper(), inner[0])
            upper = val.upper()
            if upper in ("NAN", "INF", "INFINITY"):
                raise StepParseError("nonfinite_number", f"Non-finite token {val!r} in {self.context}")
            raise StepParseError("syntax_error", f"Unexpected bare identifier {val!r} in {self.context}")
        raise StepParseError("syntax_error", f"Unexpected token {val!r} in {self.context}")


_ENTITY_STMT_RE = re.compile(r"^#(\d+)\s*=\s*(.+)$", re.DOTALL)


@dataclass
class StepDocument:
    header: list[SimpleEntity]
    entities: dict[int, EntityValue]
    schemas: list[str]
    file_name: str | None
    originating_system: str | None


def _parse_step_document(data: bytes) -> StepDocument:
    if not data:
        raise StepParseError("empty_file", "STEP file is empty (0 bytes)")
    if b"\x00" in data:
        raise StepParseError("nul_byte", "STEP file contains NUL bytes (binary/corrupt)")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise StepParseError("invalid_encoding", f"STEP file is not valid UTF-8/ASCII: {exc}") from exc
    if text.startswith("\ufeff"):
        text = text[1:]
    stmts = _strip_comments_and_split(text)
    if len(stmts) < 5:
        raise StepParseError("incomplete_structure", f"Too few Part 21 statements ({len(stmts)})")
    if stmts[0].strip().upper() != "ISO-10303-21":
        raise StepParseError(
            "missing_exchange_header",
            f"Missing ISO-10303-21 opening token; found {stmts[0][:40]!r}",
        )
    if stmts[-1].strip().upper() != "END-ISO-10303-21":
        raise StepParseError(
            "missing_exchange_footer",
            f"Missing END-ISO-10303-21 closing token; found {stmts[-1][:40]!r}",
        )

    idx = 1
    end = len(stmts) - 1
    if stmts[idx].strip().upper() != "HEADER":
        raise StepParseError("missing_header_section", "Expected HEADER section immediately after ISO-10303-21")
    idx += 1
    header: list[SimpleEntity] = []
    while idx < end and stmts[idx].strip().upper() != "ENDSEC":
        toks = _tokenize(stmts[idx])
        ent = _ExprParser(toks, "HEADER").parse_instance()
        if not isinstance(ent, SimpleEntity):
            raise StepParseError("invalid_header_entity", "HEADER cannot contain complex entities")
        header.append(ent)
        idx += 1
    if idx >= end or stmts[idx].strip().upper() != "ENDSEC":
        raise StepParseError("unclosed_header_section", "HEADER section missing ENDSEC;")
    idx += 1

    header_names = {h.type_name for h in header}
    for required in ("FILE_DESCRIPTION", "FILE_NAME", "FILE_SCHEMA"):
        if required not in header_names:
            raise StepParseError("missing_header_entity", f"HEADER missing mandatory {required} entity")

    schemas: list[str] = []
    file_name: str | None = None
    originating_system: str | None = None
    for h in header:
        if h.type_name == "FILE_SCHEMA" and h.args and isinstance(h.args[0], list):
            schemas.extend(str(s) for s in h.args[0] if isinstance(s, str))
        elif h.type_name == "FILE_NAME":
            if len(h.args) >= 1 and isinstance(h.args[0], str):
                file_name = h.args[0]
            if len(h.args) >= 6 and isinstance(h.args[5], str):
                originating_system = h.args[5]

    entities: dict[int, EntityValue] = {}
    data_sections = 0
    while idx < end:
        tag = stmts[idx].strip().upper()
        if tag == "DATA" or tag.startswith("DATA("):
            data_sections += 1
            idx += 1
            while idx < end and stmts[idx].strip().upper() != "ENDSEC":
                raw = stmts[idx]
                m = _ENTITY_STMT_RE.match(raw)
                if not m:
                    raise StepParseError("invalid_entity_statement", f"Malformed DATA statement: {raw[:80]!r}")
                eid = int(m.group(1))
                if eid <= 0:
                    raise StepParseError("invalid_entity_id", f"Entity ID must be positive: #{eid}")
                if eid in entities:
                    raise StepParseError("duplicate_entity_id", f"Duplicate entity instance #{eid}")
                toks = _tokenize(m.group(2))
                entities[eid] = _ExprParser(toks, f"#{eid}").parse_instance()
                idx += 1
            if idx >= end or stmts[idx].strip().upper() != "ENDSEC":
                raise StepParseError("unclosed_data_section", "DATA section missing ENDSEC;")
            idx += 1
        elif tag in ("ANCHOR", "REFERENCE", "SIGNATURE"):
            # Skip optional Part 21 Ed.2/Ed.3 auxiliary sections up to ENDSEC.
            idx += 1
            while idx < end and stmts[idx].strip().upper() != "ENDSEC":
                idx += 1
            if idx >= end:
                raise StepParseError("unclosed_section", f"{tag} section missing ENDSEC;")
            idx += 1
        else:
            raise StepParseError("unexpected_section", f"Unexpected statement outside section: {stmts[idx][:60]!r}")

    if data_sections == 0:
        raise StepParseError("missing_data_section", "STEP file has no DATA section")

    # Verify all #id references resolve.
    dangling: list[str] = []

    def _walk_refs(src: int, obj: Any) -> None:
        if isinstance(obj, Ref):
            if obj.entity_id not in entities and len(dangling) < 10:
                dangling.append(f"#{src}->#{obj.entity_id}")
        elif isinstance(obj, list):
            for item in obj:
                _walk_refs(src, item)
        elif isinstance(obj, TypedVal):
            _walk_refs(src, obj.value)
        elif isinstance(obj, SimpleEntity):
            for item in obj.args:
                _walk_refs(src, item)
        elif isinstance(obj, ComplexEntity):
            for comp in obj.components:
                _walk_refs(src, comp)

    for eid, val in entities.items():
        _walk_refs(eid, val)
    if dangling:
        raise StepParseError("dangling_entity_ref", f"Dangling entity reference(s): {', '.join(dangling)}")

    return StepDocument(header=header, entities=entities, schemas=schemas,
                        file_name=file_name, originating_system=originating_system)


def _as_components(val: EntityValue) -> dict[str, SimpleEntity]:
    if isinstance(val, SimpleEntity):
        return {val.type_name: val}
    return {c.type_name: c for c in val.components}


def _expect_ref(val: Any, context: str) -> int:
    if not isinstance(val, Ref):
        raise StepParseError("invalid_reference", f"Expected entity reference in {context}, got {val!r}")
    return val.entity_id


def _expect_num(val: Any, context: str) -> float:
    if isinstance(val, TypedVal):
        val = val.value
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise StepParseError("invalid_number", f"Expected finite number in {context}, got {val!r}")
    return float(val)


def _expect_bool(val: Any, context: str) -> bool:
    if isinstance(val, EnumVal) and val.name in ("T", "F"):
        return val.name == "T"
    raise StepParseError("invalid_boolean", f"Expected .T. or .F. in {context}, got {val!r}")


def _expect_simple(entities: Mapping[int, EntityValue], eid: int, expected: str | tuple[str, ...],
                   context: str, code: str = "unexpected_entity_type") -> SimpleEntity:
    val = entities[eid]
    allowed = (expected,) if isinstance(expected, str) else expected
    if isinstance(val, SimpleEntity) and val.type_name in allowed:
        return val
    actual = val.type_name if isinstance(val, SimpleEntity) else "+".join(c.type_name for c in val.components)
    raise StepParseError(code, f"Expected {' or '.join(allowed)} at #{eid} ({context}), got {actual}")


@dataclass(frozen=True)
class ResolvedUnit:
    entity_id: int
    label: str
    scale_to_mm: float
    raw_kind: str
    detail: str
    warnings: tuple[str, ...] = ()


def _resolve_length_unit_entity(entities: Mapping[int, EntityValue], eid: int, depth: int = 0) -> ResolvedUnit | None:
    if depth > 8:
        raise StepParseError("cyclic_unit_reference", f"Cyclic unit definition at #{eid}")
    comps = _as_components(entities[eid])
    if "LENGTH_UNIT" not in comps and "SI_UNIT" not in comps and "CONVERSION_BASED_UNIT" not in comps:
        return None
    # Distinguish length units from angle/solid-angle units.
    if "PLANE_ANGLE_UNIT" in comps or "SOLID_ANGLE_UNIT" in comps or "MASS_UNIT" in comps:
        return None
    if "CONVERSION_BASED_UNIT" in comps:
        cbu = comps["CONVERSION_BASED_UNIT"]
        if len(cbu.args) < 2 or not isinstance(cbu.args[0], str):
            raise StepParseError("invalid_length_unit", f"Malformed CONVERSION_BASED_UNIT at #{eid}")
        name = cbu.args[0].strip()
        measure_id = _expect_ref(cbu.args[1], f"CONVERSION_BASED_UNIT #{eid}")
        measure = _expect_simple(
            entities, measure_id, ("LENGTH_MEASURE_WITH_UNIT", "MEASURE_WITH_UNIT"),
            f"CONVERSION_BASED_UNIT #{eid}", code="invalid_length_unit",
        )
        if len(measure.args) < 2:
            raise StepParseError("invalid_length_unit", f"Malformed {measure.type_name} at #{measure_id}")
        factor = _expect_num(measure.args[0], f"{measure.type_name} #{measure_id}")
        if factor <= 0.0:
            raise StepParseError("invalid_length_unit", f"Non-positive unit conversion factor {factor} at #{measure_id}")
        base_id = _expect_ref(measure.args[1], f"{measure.type_name} #{measure_id}")
        base = _resolve_length_unit_entity(entities, base_id, depth + 1)
        if base is None:
            raise StepParseError("invalid_length_unit", f"Unit #{base_id} referenced by #{measure_id} is not a length unit")
        scale_mm = factor * base.scale_to_mm
        warnings: list[str] = list(base.warnings)
        upper = name.upper()
        label = name.lower()
        if upper in KNOWN_CONVERSION_MM:
            canon_label, expected_mm = KNOWN_CONVERSION_MM[upper]
            label = canon_label
            if abs(scale_mm - expected_mm) > max(1e-9, 1e-9 * expected_mm):
                warnings.append(
                    f"CONVERSION_BASED_UNIT '{name}' at #{eid} evaluates to {scale_mm:.12g} mm "
                    f"(expected {expected_mm:.12g} mm for {canon_label})"
                )
        return ResolvedUnit(
            entity_id=eid,
            label=label,
            scale_to_mm=scale_mm,
            raw_kind="CONVERSION_BASED_UNIT",
            detail=f"CONVERSION_BASED_UNIT('{name}', {factor:g} * {base.detail})",
            warnings=tuple(warnings),
        )
    if "SI_UNIT" in comps:
        si = comps["SI_UNIT"]
        if len(si.args) < 2:
            raise StepParseError("invalid_length_unit", f"Malformed SI_UNIT at #{eid}")
        prefix_arg, name_arg = si.args[0], si.args[1]
        if not isinstance(name_arg, EnumVal):
            raise StepParseError("invalid_length_unit", f"SI_UNIT name must be enum at #{eid}")
        if name_arg.name != "METRE":
            if "LENGTH_UNIT" in comps:
                raise StepParseError(
                    "invalid_length_unit",
                    f"LENGTH_UNIT at #{eid} uses non-length SI_UNIT(.{name_arg.name}.)",
                )
            return None
        if prefix_arg is NULL:
            prefix: str | None = None
        elif isinstance(prefix_arg, EnumVal):
            prefix = prefix_arg.name
        else:
            raise StepParseError("invalid_length_unit", f"Invalid SI_UNIT prefix {prefix_arg!r} at #{eid}")
        if prefix not in SI_PREFIX_TO_METRE:
            raise StepParseError("invalid_length_unit", f"Unknown SI_UNIT prefix .{prefix}. at #{eid}")
        scale_mm = SI_PREFIX_TO_METRE[prefix] * 1000.0
        label = SI_PREFIX_LABEL.get(prefix, f"{(prefix or '').lower()}metre")
        prefix_str = f".{prefix}." if prefix else "$"
        return ResolvedUnit(
            entity_id=eid,
            label=label,
            scale_to_mm=scale_mm,
            raw_kind="SI_UNIT",
            detail=f"SI_UNIT({prefix_str},.METRE.)",
        )
    if "LENGTH_UNIT" in comps:
        raise StepParseError("invalid_length_unit", f"LENGTH_UNIT at #{eid} has neither SI_UNIT nor CONVERSION_BASED_UNIT")
    return None


@dataclass(frozen=True)
class ContextUnits:
    context_id: int
    length_unit: ResolvedUnit
    angle_unit: str | None
    uncertainty_mm: float | None


def _resolve_context_units(entities: Mapping[int, EntityValue], ctx_id: int) -> ContextUnits:
    comps = _as_components(entities[ctx_id])
    guac = comps.get("GLOBAL_UNIT_ASSIGNED_CONTEXT")
    if guac is None or not guac.args or not isinstance(guac.args[0], list):
        raise StepParseError(
            "missing_length_unit",
            f"Representation context #{ctx_id} has no GLOBAL_UNIT_ASSIGNED_CONTEXT",
        )
    length_units: list[ResolvedUnit] = []
    angle_unit: str | None = None
    for item in guac.args[0]:
        uid = _expect_ref(item, f"GLOBAL_UNIT_ASSIGNED_CONTEXT #{ctx_id}")
        lu = _resolve_length_unit_entity(entities, uid)
        if lu is not None:
            length_units.append(lu)
            continue
        ucomps = _as_components(entities[uid])
        if "PLANE_ANGLE_UNIT" in ucomps:
            if "SI_UNIT" in ucomps and len(ucomps["SI_UNIT"].args) >= 2:
                an = ucomps["SI_UNIT"].args[1]
                if isinstance(an, EnumVal):
                    angle_unit = an.name.lower()
            elif "CONVERSION_BASED_UNIT" in ucomps and ucomps["CONVERSION_BASED_UNIT"].args:
                angle_unit = str(ucomps["CONVERSION_BASED_UNIT"].args[0]).lower()
    if len(length_units) == 0:
        raise StepParseError(
            "missing_length_unit",
            f"GLOBAL_UNIT_ASSIGNED_CONTEXT at #{ctx_id} declares no LENGTH_UNIT",
        )
    if len(length_units) > 1:
        desc = ", ".join(f"#{u.entity_id}={u.detail}" for u in length_units)
        raise StepParseError(
            "ambiguous_length_unit",
            f"GLOBAL_UNIT_ASSIGNED_CONTEXT at #{ctx_id} declares multiple LENGTH_UNITs: {desc}",
        )
    lu = length_units[0]
    uncertainty_mm: float | None = None
    gunc = comps.get("GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT")
    if gunc is not None and gunc.args and isinstance(gunc.args[0], list) and gunc.args[0]:
        try:
            u_id = _expect_ref(gunc.args[0][0], f"GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT #{ctx_id}")
            um = _expect_simple(entities, u_id, "UNCERTAINTY_MEASURE_WITH_UNIT", "uncertainty")
            if len(um.args) >= 2:
                val = _expect_num(um.args[0], "uncertainty_value")
                ref_u = _resolve_length_unit_entity(entities, _expect_ref(um.args[1], "uncertainty_unit"))
                uncertainty_mm = val * (ref_u.scale_to_mm if ref_u else lu.scale_to_mm)
        except StepParseError:
            uncertainty_mm = None
    return ContextUnits(context_id=ctx_id, length_unit=lu, angle_unit=angle_unit, uncertainty_mm=uncertainty_mm)


@dataclass(frozen=True)
class Axis2:
    origin: Vec3
    z: Vec3
    x: Vec3
    y: Vec3


def _read_point3(entities: Mapping[int, EntityValue], eid: int, context: str) -> Vec3:
    ent = _expect_simple(entities, eid, "CARTESIAN_POINT", context)
    if len(ent.args) < 2 or not isinstance(ent.args[1], list) or len(ent.args[1]) != 3:
        raise StepParseError("invalid_point", f"CARTESIAN_POINT #{eid} must have 3 coordinates")
    return (
        _expect_num(ent.args[1][0], f"#{eid}.x"),
        _expect_num(ent.args[1][1], f"#{eid}.y"),
        _expect_num(ent.args[1][2], f"#{eid}.z"),
    )


def _read_dir3(entities: Mapping[int, EntityValue], eid: int, context: str) -> Vec3:
    ent = _expect_simple(entities, eid, "DIRECTION", context)
    if len(ent.args) < 2 or not isinstance(ent.args[1], list) or len(ent.args[1]) != 3:
        raise StepParseError("invalid_direction", f"DIRECTION #{eid} must have 3 components")
    return _unit((
        _expect_num(ent.args[1][0], f"#{eid}.dx"),
        _expect_num(ent.args[1][1], f"#{eid}.dy"),
        _expect_num(ent.args[1][2], f"#{eid}.dz"),
    ), f"DIRECTION #{eid}")


def _read_axis2(entities: Mapping[int, EntityValue], eid: int, context: str) -> Axis2:
    ent = _expect_simple(entities, eid, "AXIS2_PLACEMENT_3D", context)
    if len(ent.args) < 2:
        raise StepParseError("invalid_placement", f"Malformed AXIS2_PLACEMENT_3D #{eid}")
    origin = _read_point3(entities, _expect_ref(ent.args[1], f"#{eid}.location"), f"#{eid}")
    z: Vec3 = (0.0, 0.0, 1.0)
    ref: Vec3 | None = None
    if len(ent.args) >= 3 and ent.args[2] is not NULL:
        z = _read_dir3(entities, _expect_ref(ent.args[2], f"#{eid}.axis"), f"#{eid}")
    if len(ent.args) >= 4 and ent.args[3] is not NULL:
        ref = _read_dir3(entities, _expect_ref(ent.args[3], f"#{eid}.ref_direction"), f"#{eid}")
    x, y, z = _orthonormal_basis(z, ref)
    return Axis2(origin=origin, z=z, x=x, y=y)


@dataclass(frozen=True)
class RigidTransform:
    # Columns of 3x3 rotation matrix R (r0, r1, r2) and translation t in raw units.
    rx: Vec3 = (1.0, 0.0, 0.0)
    ry: Vec3 = (0.0, 1.0, 0.0)
    rz: Vec3 = (0.0, 0.0, 1.0)
    t: Vec3 = (0.0, 0.0, 0.0)

    def apply_point(self, p: Vec3) -> Vec3:
        return (
            self.rx[0] * p[0] + self.ry[0] * p[1] + self.rz[0] * p[2] + self.t[0],
            self.rx[1] * p[0] + self.ry[1] * p[1] + self.rz[1] * p[2] + self.t[1],
            self.rx[2] * p[0] + self.ry[2] * p[1] + self.rz[2] * p[2] + self.t[2],
        )

    def apply_vec(self, v: Vec3) -> Vec3:
        return (
            self.rx[0] * v[0] + self.ry[0] * v[1] + self.rz[0] * v[2],
            self.rx[1] * v[0] + self.ry[1] * v[1] + self.rz[1] * v[2],
            self.rx[2] * v[0] + self.ry[2] * v[1] + self.rz[2] * v[2],
        )

    def is_identity(self) -> bool:
        return (
            _norm(_sub(self.rx, (1.0, 0.0, 0.0))) < 1e-12
            and _norm(_sub(self.ry, (0.0, 1.0, 0.0))) < 1e-12
            and _norm(_sub(self.rz, (0.0, 0.0, 1.0))) < 1e-12
            and _norm(self.t) < 1e-12
        )


def _transform_from_axes(src: Axis2, dst: Axis2) -> RigidTransform:
    """Rigid transform mapping local frame src onto local frame dst (dst * src^-1)."""
    # R = [dst.x dst.y dst.z] @ [src.x src.y src.z]^T
    def col(k: int) -> Vec3:
        return (
            dst.x[0] * src.x[k] + dst.y[0] * src.y[k] + dst.z[0] * src.z[k],
            dst.x[1] * src.x[k] + dst.y[1] * src.y[k] + dst.z[1] * src.z[k],
            dst.x[2] * src.x[k] + dst.y[2] * src.y[k] + dst.z[2] * src.z[k],
        )
    rx, ry, rz = col(0), col(1), col(2)
    rot_only = RigidTransform(rx, ry, rz, (0.0, 0.0, 0.0))
    t = _sub(dst.origin, rot_only.apply_vec(src.origin))
    return RigidTransform(rx, ry, rz, t)


def _unwrap_curve(entities: Mapping[int, EntityValue], eid: int) -> SimpleEntity:
    val = entities[eid]
    if isinstance(val, SimpleEntity):
        if val.type_name in ("SURFACE_CURVE", "SEAM_CURVE", "INTERSECTION_CURVE"):
            if len(val.args) < 2:
                raise StepParseError("invalid_curve", f"Malformed {val.type_name} #{eid}")
            return _unwrap_curve(entities, _expect_ref(val.args[1], f"{val.type_name} #{eid}"))
        return val
    comps = _as_components(val)
    for k in ("LINE", "CIRCLE"):
        if k in comps:
            return comps[k]
    raise StepParseError("unsupported_curve", f"Complex curve entity at #{eid}")


def _angle_in_sweep(theta: float, start: float, sweep: float) -> bool:
    if sweep >= 0:
        d = (theta - start) % (2.0 * math.pi)
        return 1e-12 < d < sweep - 1e-12
    d = (start - theta) % (2.0 * math.pi)
    return 1e-12 < d < (-sweep) - 1e-12


def _arc_bbox_points(center: Vec3, ex: Vec3, ey: Vec3, radius: float,
                     start_angle: float, sweep: float) -> list[Vec3]:
    pts = [
        _add(center, _add(_scale(ex, radius * math.cos(start_angle)),
                          _scale(ey, radius * math.sin(start_angle)))),
        _add(center, _add(_scale(ex, radius * math.cos(start_angle + sweep)),
                          _scale(ey, radius * math.sin(start_angle + sweep)))),
    ]
    for axis_idx in range(3):
        a = ex[axis_idx]
        b = ey[axis_idx]
        if a * a + b * b < 1e-24:
            continue
        t0 = math.atan2(b, a)
        for cand in (t0, t0 + math.pi):
            if abs(abs(sweep) - 2.0 * math.pi) < 1e-12 or _angle_in_sweep(cand, start_angle, sweep):
                pts.append(_add(center, _add(_scale(ex, radius * math.cos(cand)),
                                             _scale(ey, radius * math.sin(cand)))))
    return pts


def _circle_arc_sweep(p_start: Vec3, p_end: Vec3, center: Vec3, ex: Vec3, ey: Vec3,
                      radius: float, ccw: bool, closed_vertex: bool) -> tuple[float, float]:
    """Return (start_angle, signed_sweep) in radians in the circle's (ex, ey) frame."""
    ds = _sub(p_start, center)
    rs = math.hypot(_dot(ds, ex), _dot(ds, ey))
    if abs(rs - radius) > max(1e-4, 1e-4 * radius):
        raise StepParseError(
            "vertex_off_circle",
            f"Circle start vertex radius {rs:.9g} disagrees with CIRCLE radius {radius:.9g}",
        )
    a1 = math.atan2(_dot(ds, ey), _dot(ds, ex))
    if closed_vertex or _norm(_sub(p_start, p_end)) <= max(1e-9, 1e-9 * radius):
        return a1, (2.0 * math.pi if ccw else -2.0 * math.pi)
    de = _sub(p_end, center)
    re_ = math.hypot(_dot(de, ex), _dot(de, ey))
    if abs(re_ - radius) > max(1e-4, 1e-4 * radius):
        raise StepParseError(
            "vertex_off_circle",
            f"Circle end vertex radius {re_:.9g} disagrees with CIRCLE radius {radius:.9g}",
        )
    a2 = math.atan2(_dot(de, ey), _dot(de, ex))
    if ccw:
        sweep = (a2 - a1) % (2.0 * math.pi)
        if sweep < 1e-12:
            sweep = 2.0 * math.pi
        return a1, sweep
    sweep = -((a1 - a2) % (2.0 * math.pi))
    if sweep > -1e-12:
        sweep = -2.0 * math.pi
    return a1, sweep


def _signed_arc_2d_area(cu: float, cv: float, r: float, t1: float, sweep: float) -> float:
    """Green's theorem integral (1/2) int (x dy - y dx) along a 2D circular arc."""
    t2 = t1 + sweep
    return 0.5 * r * r * sweep + 0.5 * r * (
        cu * (math.sin(t2) - math.sin(t1)) - cv * (math.cos(t2) - math.cos(t1))
    )


@dataclass
class _CylFacePiece:
    face_id: int
    axis: Vec3          # unit, canonical sign
    origin_perp: Vec3   # point on axis perpendicular to axis (raw units)
    radius: float       # raw units
    z_min: float        # projection along canonical axis (raw units)
    z_max: float
    inward: bool        # True = internal bore / hole
    angle_rad: float    # swept angle magnitude in [0, 2*pi]


def _merge_cylinder_features(
    pieces: list[_CylFacePiece],
    scale_mm: float,
    solid_points_raw: list[Vec3],
    length_tol_mm: float = 1e-4,
) -> list[dict[str, Any]]:
    groups: list[list[_CylFacePiece]] = []
    tol_raw = max(1e-6, length_tol_mm / max(scale_mm, 1e-12))
    for piece in pieces:
        placed = False
        for grp in groups:
            ref = grp[0]
            if (
                piece.inward == ref.inward
                and abs(piece.radius - ref.radius) <= max(tol_raw, 1e-6 * ref.radius)
                and _norm(_sub(piece.axis, ref.axis)) <= 1e-6
                and _norm(_sub(piece.origin_perp, ref.origin_perp)) <= max(tol_raw, 1e-6 * ref.radius)
                and not (piece.z_max < min(p.z_min for p in grp) - tol_raw
                         or piece.z_min > max(p.z_max for p in grp) + tol_raw)
            ):
                grp.append(piece)
                placed = True
                break
        if not placed:
            groups.append([piece])

    features: list[dict[str, Any]] = []
    for grp in groups:
        ref = grp[0]
        r_mm = sum(p.radius for p in grp) / len(grp) * scale_mm
        d_mm = 2.0 * r_mm
        z_min = min(p.z_min for p in grp)
        z_max = max(p.z_max for p in grp)
        z_mid = 0.5 * (z_min + z_max)
        center_raw = _add(ref.origin_perp, _scale(ref.axis, z_mid))
        center_mm = [c * scale_mm for c in center_raw]
        base_mm = [c * scale_mm for c in _add(ref.origin_perp, _scale(ref.axis, z_min))]
        span_mm = (z_max - z_min) * scale_mm
        total_angle_deg = min(360.0, math.degrees(sum(p.angle_rad for p in grp)))
        full_circle = total_angle_deg >= 359.5
        through = False
        if solid_points_raw:
            projs = [_dot(p, ref.axis) for p in solid_points_raw]
            s_min, s_max = min(projs), max(projs)
            through = (
                ref.inward
                and abs(z_min - s_min) <= tol_raw * 2.0
                and abs(z_max - s_max) <= tol_raw * 2.0
            )
        features.append({
            "kind": "internal_hole" if (ref.inward and full_circle)
                    else ("internal_arc" if ref.inward else ("external_cylinder" if full_circle else "external_arc")),
            "inward": ref.inward,
            "full_circle": full_circle,
            "through_hole": through,
            "radius_mm": r_mm,
            "diameter_mm": d_mm,
            "axis": [ref.axis[0], ref.axis[1], ref.axis[2]],
            "center_mm": center_mm,
            "base_center_mm": base_mm,
            "axial_span_mm": span_mm,
            "angle_coverage_deg": round(total_angle_deg, 6),
            "face_ids": [p.face_id for p in grp],
        })
    features.sort(key=lambda f: (not f["inward"], -f["angle_coverage_deg"], f["diameter_mm"], f["center_mm"]))
    return features


def _extract_products_and_transforms(
    entities: Mapping[int, EntityValue],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[int, RigidTransform]]:
    products: list[dict[str, Any]] = []
    prod_by_id: dict[int, str] = {}
    pdf_to_prod: dict[int, int] = {}
    pd_to_prod: dict[int, int] = {}

    for eid, val in entities.items():
        if isinstance(val, SimpleEntity):
            if val.type_name == "PRODUCT" and len(val.args) >= 2:
                pid_str = str(val.args[0]) if isinstance(val.args[0], str) else ""
                name = str(val.args[1]) if isinstance(val.args[1], str) else ""
                products.append({"entity_id": eid, "id": pid_str, "name": name})
                prod_by_id[eid] = name or pid_str or f"PRODUCT_{eid}"
            elif val.type_name in ("PRODUCT_DEFINITION_FORMATION", "PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE"):
                if len(val.args) >= 3 and isinstance(val.args[2], Ref):
                    pdf_to_prod[eid] = val.args[2].entity_id
            elif val.type_name == "PRODUCT_DEFINITION" and len(val.args) >= 3 and isinstance(val.args[2], Ref):
                pd_to_prod[eid] = val.args[2].entity_id

    nauos: list[dict[str, Any]] = []
    for eid, val in entities.items():
        if isinstance(val, SimpleEntity) and val.type_name == "NEXT_ASSEMBLY_USAGE_OCCURRENCE" and len(val.args) >= 5:
            occ_id = str(val.args[0]) if isinstance(val.args[0], str) else ""
            occ_name = str(val.args[1]) if isinstance(val.args[1], str) else ""
            parent_pd = val.args[3].entity_id if isinstance(val.args[3], Ref) else None
            child_pd = val.args[4].entity_id if isinstance(val.args[4], Ref) else None
            parent_prod = prod_by_id.get(pdf_to_prod.get(pd_to_prod.get(parent_pd or -1, -1), -1), "")
            child_prod = prod_by_id.get(pdf_to_prod.get(pd_to_prod.get(child_pd or -1, -1), -1), "")
            nauos.append({
                "entity_id": eid,
                "id": occ_id,
                "name": occ_name,
                "parent_product": parent_prod,
                "child_product": child_prod,
            })

    # Map rep_id -> RigidTransform from CONTEXT_DEPENDENT_SHAPE_REPRESENTATION (single-level).
    rep_transforms: dict[int, RigidTransform] = {}
    for eid, val in entities.items():
        comps = _as_components(val)
        if "CONTEXT_DEPENDENT_SHAPE_REPRESENTATION" in comps:
            cdsr = comps["CONTEXT_DEPENDENT_SHAPE_REPRESENTATION"]
            if len(cdsr.args) >= 1 and isinstance(cdsr.args[0], Ref):
                rcomps = _as_components(entities[cdsr.args[0].entity_id])
                rr = rcomps.get("REPRESENTATION_RELATIONSHIP")
                rrt = rcomps.get("REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION")
                if rr and rrt and len(rr.args) >= 4 and len(rrt.args) >= 1:
                    if isinstance(rr.args[2], Ref) and isinstance(rrt.args[0], Ref):
                        child_rep_id = rr.args[2].entity_id
                        idt_val = entities[rrt.args[0].entity_id]
                        if isinstance(idt_val, SimpleEntity) and idt_val.type_name == "ITEM_DEFINED_TRANSFORMATION" and len(idt_val.args) >= 4:
                            if isinstance(idt_val.args[2], Ref) and isinstance(idt_val.args[3], Ref):
                                try:
                                    ax1 = _read_axis2(entities, idt_val.args[2].entity_id, "IDT.from")
                                    ax2 = _read_axis2(entities, idt_val.args[3].entity_id, "IDT.to")
                                    rep_transforms[child_rep_id] = _transform_from_axes(ax1, ax2)
                                except StepParseError:
                                    pass
    return products, nauos, rep_transforms


def read_step_part21(path: Path) -> dict[str, Any]:
    """Independent pure-Python ISO-10303-21 STEP reader and analytic evaluator."""
    meta = {
        "reader": "part21",
        "method": "exact",
        "kernel": "independent_stdlib_iso_10303_21",
        "shares_occt_kernel": False,
        "declared_unit_exposed_by_reader": True,
        "scope_note": (
            "Analytic planar/cylindrical/circular B-Rep evaluator (no OCCT code). "
            "Unsupported surfaces (B-spline, conical, spherical, toroidal) are flagged, "
            "not approximated."
        ),
    }
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return {**meta, "ok": False, "error_code": "io_error", "error": str(exc)}

    try:
        doc = _parse_step_document(raw)
        entities = doc.entities
        products, nauos, rep_transforms = _extract_products_and_transforms(entities)

        # Link MANIFOLD_SOLID_BREP -> (rep_id, context_id).
        solid_to_ctx: dict[int, int] = {}
        solid_to_rep: dict[int, int] = {}
        brep_rep_ctxs: set[int] = set()
        for eid, val in entities.items():
            if isinstance(val, SimpleEntity) and val.type_name in (
                "ADVANCED_BREP_SHAPE_REPRESENTATION",
                "FACETED_BREP_SHAPE_REPRESENTATION",
            ):
                if len(val.args) >= 3 and isinstance(val.args[1], list) and isinstance(val.args[2], Ref):
                    ctx_id = val.args[2].entity_id
                    brep_rep_ctxs.add(ctx_id)
                    for item in val.args[1]:
                        if isinstance(item, Ref):
                            solid_to_ctx[item.entity_id] = ctx_id
                            solid_to_rep[item.entity_id] = eid

        solids_ids = [
            eid for eid, val in entities.items()
            if isinstance(val, SimpleEntity) and val.type_name == "MANIFOLD_SOLID_BREP"
        ]
        if not solids_ids:
            # Check for non-solid surface shells to give an honest diagnostic.
            shell_models = sum(
                1 for v in entities.values()
                if isinstance(v, SimpleEntity) and v.type_name == "SHELL_BASED_SURFACE_MODEL"
            )
            if shell_models:
                raise StepParseError(
                    "no_manifold_solid",
                    f"STEP contains {shell_models} SHELL_BASED_SURFACE_MODEL(s) but 0 MANIFOLD_SOLID_BREP solids",
                )
            raise StepParseError("no_solids", "STEP DATA section contains 0 MANIFOLD_SOLID_BREP solids")

        # Validate every solid's representation context and length units.
        resolved_ctxs: dict[int, ContextUnits] = {}
        target_ctx_ids = set(brep_rep_ctxs)
        if not target_ctx_ids:
            # Fall back to all 3D geometric contexts only to diagnose missing/ambiguous units.
            for eid, val in entities.items():
                comps = _as_components(val)
                if "GEOMETRIC_REPRESENTATION_CONTEXT" in comps and "GLOBAL_UNIT_ASSIGNED_CONTEXT" in comps:
                    grc = comps["GEOMETRIC_REPRESENTATION_CONTEXT"]
                    if grc.args and _expect_num(grc.args[0], f"#{eid}") == 3.0:
                        target_ctx_ids.add(eid)
        if not target_ctx_ids:
            raise StepParseError("missing_length_unit", "No 3D GLOBAL_UNIT_ASSIGNED_CONTEXT found in STEP file")
        for cid in sorted(target_ctx_ids):
            resolved_ctxs[cid] = _resolve_context_units(entities, cid)

        # Ensure every solid has an associated context (or unambiguous single context).
        unique_scales: list[tuple[int, ResolvedUnit]] = []
        for cid, cu in resolved_ctxs.items():
            if not any(abs(cu.length_unit.scale_to_mm - u.scale_to_mm) <= 1e-12 * u.scale_to_mm
                       for _, u in unique_scales):
                unique_scales.append((cid, cu.length_unit))
        if len(unique_scales) > 1:
            desc = ", ".join(f"ctx #{cid}:{u.detail} ({u.scale_to_mm:g} mm)" for cid, u in unique_scales)
            raise StepParseError(
                "ambiguous_length_unit",
                f"Conflicting 3D length units across representation contexts: {desc}",
            )
        default_ctx = next(iter(resolved_ctxs.values()))
        primary_unit = default_ctx.length_unit
        scale_mm = primary_unit.scale_to_mm
        warnings: list[str] = list(primary_unit.warnings)

        # Evaluate each MANIFOLD_SOLID_BREP.
        all_pts_mm: list[Vec3] = []
        total_volume_mm3 = 0.0
        total_area_mm2 = 0.0
        unsupported_surfaces: set[str] = set()
        unsupported_curves: set[str] = set()
        topology = {
            "solids": len(solids_ids),
            "shells": 0,
            "faces": 0,
            "planar_faces": 0,
            "cylindrical_faces": 0,
            "other_faces": 0,
            "edges": 0,
            "vertices": 0,
            "edge_loops": 0,
            "inner_bounds_hint": 0,
        }
        seen_edges: set[int] = set()
        seen_vertices: set[int] = set()
        all_features: list[dict[str, Any]] = []
        manifold_ok = True
        unpaired_edge_count = 0
        non_manifold_edge_count = 0

        for sid in solids_ids:
            solid = _expect_simple(entities, sid, "MANIFOLD_SOLID_BREP", "solid")
            if len(solid.args) < 2:
                raise StepParseError("invalid_solid", f"MANIFOLD_SOLID_BREP #{sid} missing shell reference")
            shell_id = _expect_ref(solid.args[1], f"MANIFOLD_SOLID_BREP #{sid}")
            shell = _expect_simple(
                entities, shell_id, "CLOSED_SHELL", f"MANIFOLD_SOLID_BREP #{sid}.outer",
                code="invalid_shell_reference",
            )
            if len(shell.args) < 2 or not isinstance(shell.args[1], list) or not shell.args[1]:
                raise StepParseError("empty_shell", f"CLOSED_SHELL #{shell_id} has no faces")
            topology["shells"] += 1

            rep_id = solid_to_rep.get(sid)
            xform = rep_transforms.get(rep_id, RigidTransform()) if rep_id is not None else RigidTransform()
            ctx = resolved_ctxs.get(solid_to_ctx.get(sid, default_ctx.context_id), default_ctx)
            s_mm = ctx.length_unit.scale_to_mm

            solid_pts_raw: list[Vec3] = []
            edge_orient_counts: dict[int, list[int]] = {}  # edge_id -> [T_count, F_count]
            cyl_pieces: list[_CylFacePiece] = []
            solid_vol_raw = 0.0
            solid_area_raw = 0.0

            for fref in shell.args[1]:
                fid = _expect_ref(fref, f"CLOSED_SHELL #{shell_id}")
                face = _expect_simple(entities, fid, "ADVANCED_FACE", f"CLOSED_SHELL #{shell_id}")
                if len(face.args) < 4 or not isinstance(face.args[1], list) or not face.args[1]:
                    raise StepParseError("invalid_face", f"ADVANCED_FACE #{fid} malformed or has no bounds")
                surf_id = _expect_ref(face.args[2], f"ADVANCED_FACE #{fid}")
                same_sense = _expect_bool(face.args[3], f"ADVANCED_FACE #{fid}.same_sense")
                surf_val = entities[surf_id]
                surf = surf_val if isinstance(surf_val, SimpleEntity) else None
                topology["faces"] += 1

                # Parse all face bounds (loops).
                parsed_loops: list[tuple[str, bool, list[dict[str, Any]]]] = []
                for bref in face.args[1]:
                    bid = _expect_ref(bref, f"ADVANCED_FACE #{fid}")
                    bound = _expect_simple(entities, bid, ("FACE_OUTER_BOUND", "FACE_BOUND"), f"ADVANCED_FACE #{fid}")
                    if len(bound.args) < 3:
                        raise StepParseError("invalid_bound", f"{bound.type_name} #{bid} malformed")
                    loop_id = _expect_ref(bound.args[1], f"{bound.type_name} #{bid}")
                    bound_ori = _expect_bool(bound.args[2], f"{bound.type_name} #{bid}.orientation")
                    loop = _expect_simple(entities, loop_id, "EDGE_LOOP", f"{bound.type_name} #{bid}")
                    if len(loop.args) < 2 or not isinstance(loop.args[1], list) or not loop.args[1]:
                        raise StepParseError("empty_edge_loop", f"EDGE_LOOP #{loop_id} has no edges")
                    topology["edge_loops"] += 1
                    edges_in_loop: list[dict[str, Any]] = []
                    for oeref in loop.args[1]:
                        oeid = _expect_ref(oeref, f"EDGE_LOOP #{loop_id}")
                        oe = _expect_simple(entities, oeid, "ORIENTED_EDGE", f"EDGE_LOOP #{loop_id}")
                        if len(oe.args) < 5:
                            raise StepParseError("invalid_oriented_edge", f"ORIENTED_EDGE #{oeid} malformed")
                        ecid = _expect_ref(oe.args[3], f"ORIENTED_EDGE #{oeid}")
                        oe_ori = _expect_bool(oe.args[4], f"ORIENTED_EDGE #{oeid}.orientation")
                        ec = _expect_simple(entities, ecid, "EDGE_CURVE", f"ORIENTED_EDGE #{oeid}")
                        if len(ec.args) < 5:
                            raise StepParseError("invalid_edge_curve", f"EDGE_CURVE #{ecid} malformed")
                        vs_id = _expect_ref(ec.args[1], f"EDGE_CURVE #{ecid}")
                        ve_id = _expect_ref(ec.args[2], f"EDGE_CURVE #{ecid}")
                        curve_id = _expect_ref(ec.args[3], f"EDGE_CURVE #{ecid}")
                        ec_sense = _expect_bool(ec.args[4], f"EDGE_CURVE #{ecid}.same_sense")

                        vs = _expect_simple(entities, vs_id, "VERTEX_POINT", f"EDGE_CURVE #{ecid}")
                        ve = _expect_simple(entities, ve_id, "VERTEX_POINT", f"EDGE_CURVE #{ecid}")
                        ps = xform.apply_point(_read_point3(entities, _expect_ref(vs.args[1], f"#{vs_id}"), f"#{vs_id}"))
                        pe = xform.apply_point(_read_point3(entities, _expect_ref(ve.args[1], f"#{ve_id}"), f"#{ve_id}"))
                        seen_edges.add(ecid)
                        seen_vertices.add(vs_id)
                        seen_vertices.add(ve_id)
                        solid_pts_raw.append(ps)
                        solid_pts_raw.append(pe)

                        # Effective traversal relative to ADVANCED_FACE outward normal.
                        eff_fwd = (oe_ori == bound_ori)
                        counts = edge_orient_counts.setdefault(ecid, [0, 0])
                        counts[0 if eff_fwd else 1] += 1

                        p0, p1 = (ps, pe) if eff_fwd else (pe, ps)
                        curve_fwd = (eff_fwd == ec_sense)
                        curve = _unwrap_curve(entities, curve_id)
                        edges_in_loop.append({
                            "ecid": ecid,
                            "vs_id": vs_id if eff_fwd else ve_id,
                            "ve_id": ve_id if eff_fwd else vs_id,
                            "p0": p0,
                            "p1": p1,
                            "closed_vertex": (vs_id == ve_id),
                            "curve_fwd": curve_fwd,
                            "curve": curve,
                        })
                    if not bound_ori:
                        edges_in_loop.reverse()
                    # Check loop vertex continuity (in 3D).
                    for i, e in enumerate(edges_in_loop):
                        nxt = edges_in_loop[(i + 1) % len(edges_in_loop)]
                        if e["ve_id"] != nxt["vs_id"] and _norm(_sub(e["p1"], nxt["p0"])) > max(1e-4, 1e-4 / max(s_mm, 1e-12)):
                            warnings.append(f"EDGE_LOOP #{loop_id} gap between #{e['ecid']} and #{nxt['ecid']}")
                    parsed_loops.append((bound.type_name, bound_ori, edges_in_loop))

                # Evaluate face geometry.
                if surf is not None and surf.type_name == "PLANE":
                    topology["planar_faces"] += 1
                    ax = _read_axis2(entities, _expect_ref(surf.args[1], f"PLANE #{surf_id}"), f"PLANE #{surf_id}")
                    origin = xform.apply_point(ax.origin)
                    z_surf = _unit(xform.apply_vec(ax.z))
                    n_face = z_surf if same_sense else _scale(z_surf, -1.0)
                    u_dir, v_dir, _ = _orthonormal_basis(n_face, xform.apply_vec(ax.x))
                    face_area = 0.0
                    loop_areas: list[float] = []
                    for _, _, edges in parsed_loops:
                        la = 0.0
                        for e in edges:
                            curve: SimpleEntity = e["curve"]
                            if curve.type_name == "LINE":
                                d0 = _sub(e["p0"], origin)
                                d1 = _sub(e["p1"], origin)
                                x0, y0 = _dot(d0, u_dir), _dot(d0, v_dir)
                                x1, y1 = _dot(d1, u_dir), _dot(d1, v_dir)
                                la += 0.5 * (x0 * y1 - x1 * y0)
                            elif curve.type_name == "CIRCLE":
                                cax = _read_axis2(entities, _expect_ref(curve.args[1], "CIRCLE"), "CIRCLE")
                                cr = _expect_num(curve.args[2], "CIRCLE.radius")
                                if cr <= 0:
                                    raise StepParseError("invalid_radius", f"Non-positive CIRCLE radius {cr}")
                                cc = xform.apply_point(cax.origin)
                                cz = _unit(xform.apply_vec(cax.z))
                                cx = _unit(xform.apply_vec(cax.x))
                                cy = _cross(cz, cx)
                                t1, sweep = _circle_arc_sweep(
                                    e["p0"], e["p1"], cc, cx, cy, cr, e["curve_fwd"], e["closed_vertex"],
                                )
                                solid_pts_raw.extend(_arc_bbox_points(cc, cx, cy, cr, t1, sweep))
                                # Project circle frame to plane (u, v).
                                dc = _sub(cc, origin)
                                cu, cv = _dot(dc, u_dir), _dot(dc, v_dir)
                                p0d = _sub(e["p0"], cc)
                                phi1 = math.atan2(_dot(p0d, v_dir), _dot(p0d, u_dir))
                                align = 1.0 if _dot(cz, n_face) >= 0 else -1.0
                                la += _signed_arc_2d_area(cu, cv, cr, phi1, sweep * align)
                            else:
                                unsupported_curves.add(curve.type_name)
                        loop_areas.append(la)
                        face_area += la
                    if len(loop_areas) > 1:
                        topology["inner_bounds_hint"] += sum(1 for a in loop_areas if a < 0)
                    solid_area_raw += abs(face_area)
                    solid_vol_raw += (1.0 / 3.0) * _dot(origin, n_face) * face_area

                elif surf is not None and surf.type_name == "CYLINDRICAL_SURFACE":
                    topology["cylindrical_faces"] += 1
                    cax = _read_axis2(entities, _expect_ref(surf.args[1], f"CYL #{surf_id}"), f"CYL #{surf_id}")
                    cr = _expect_num(surf.args[2], f"CYL #{surf_id}.radius")
                    if cr <= 0:
                        raise StepParseError("invalid_radius", f"Non-positive CYLINDRICAL_SURFACE radius {cr}")
                    cc = xform.apply_point(cax.origin)
                    cz = _unit(xform.apply_vec(cax.z))
                    cx = _unit(xform.apply_vec(cax.x))
                    cy = _cross(cz, cx)
                    radial_sign = 1.0 if same_sense else -1.0  # -1 = inward hole
                    z_vals: list[float] = []
                    arc_intervals: list[tuple[float, float, float]] = []  # (z, t1, t2) with t2 > t1
                    for _, _, edges in parsed_loops:
                        for e in edges:
                            z_vals.append(_dot(_sub(e["p0"], cc), cz))
                            z_vals.append(_dot(_sub(e["p1"], cc), cz))
                            curve = e["curve"]
                            if curve.type_name == "CIRCLE":
                                ecax = _read_axis2(entities, _expect_ref(curve.args[1], "CIRCLE"), "CIRCLE")
                                ecr = _expect_num(curve.args[2], "CIRCLE.radius")
                                ecc = xform.apply_point(ecax.origin)
                                ecz = _unit(xform.apply_vec(ecax.z))
                                ecx = _unit(xform.apply_vec(ecax.x))
                                ecy = _cross(ecz, ecx)
                                et1, esweep = _circle_arc_sweep(
                                    e["p0"], e["p1"], ecc, ecx, ecy, ecr, e["curve_fwd"], e["closed_vertex"],
                                )
                                solid_pts_raw.extend(_arc_bbox_points(ecc, ecx, ecy, ecr, et1, esweep))
                                # Only collect coaxial boundary arcs in cylinder's (cx, cy) frame.
                                if abs(abs(_dot(ecz, cz)) - 1.0) < 1e-6 and abs(ecr - cr) <= max(1e-4, 1e-4 * cr):
                                    z_c = _dot(_sub(ecc, cc), cz)
                                    z_vals.append(z_c)
                                    align = 1.0 if _dot(ecz, cz) >= 0 else -1.0
                                    p0d = _sub(e["p0"], ecc)
                                    phi1 = math.atan2(_dot(p0d, cy), _dot(p0d, cx))
                                    sw = esweep * align
                                    if abs(abs(sw) - 2.0 * math.pi) < 1e-9:
                                        arc_intervals.append((z_c, 0.0, 2.0 * math.pi))
                                    elif sw > 0:
                                        arc_intervals.append((z_c, phi1, phi1 + sw))
                                    else:
                                        arc_intervals.append((z_c, phi1 + sw, phi1))
                            elif curve.type_name != "LINE":
                                unsupported_curves.add(curve.type_name)
                    if not z_vals:
                        raise StepParseError("degenerate_cylinder", f"CYLINDRICAL_SURFACE face #{fid} has no vertices")
                    za, zb = min(z_vals), max(z_vals)
                    height = zb - za
                    # Deduplicate top & bottom matching arcs: take arcs lying on za (or distinct angle intervals).
                    unique_arcs: list[tuple[float, float]] = []
                    for _, a1, a2 in arc_intervals:
                        span = a2 - a1
                        n1 = a1 % (2.0 * math.pi)
                        n2 = n1 + span
                        if not any(abs(n1 - u1) < 1e-5 and abs((n2 - n1) - (u2 - u1)) < 1e-5
                                   for u1, u2 in unique_arcs):
                            unique_arcs.append((n1, n2))
                    if not unique_arcs:
                        unique_arcs = [(0.0, 2.0 * math.pi)]
                    face_sweep = min(2.0 * math.pi, sum(u2 - u1 for u1, u2 in unique_arcs))
                    if any(abs((u2 - u1) - 2.0 * math.pi) < 1e-5 for u1, u2 in unique_arcs):
                        unique_arcs = [(0.0, 2.0 * math.pi)]
                        face_sweep = 2.0 * math.pi
                    solid_area_raw += cr * height * face_sweep
                    ce1 = _dot(cc, cx)
                    ce2 = _dot(cc, cy)
                    for t1, t2 in unique_arcs:
                        solid_vol_raw += (1.0 / 3.0) * radial_sign * cr * height * (
                            ce1 * (math.sin(t2) - math.sin(t1))
                            - ce2 * (math.cos(t2) - math.cos(t1))
                            + cr * (t2 - t1)
                        )
                    canon_ax = _canonical_axis(cz)
                    orig_perp = _sub(cc, _scale(canon_ax, _dot(cc, canon_ax)))
                    p_za = _dot(_add(cc, _scale(cz, za)), canon_ax)
                    p_zb = _dot(_add(cc, _scale(cz, zb)), canon_ax)
                    cyl_pieces.append(_CylFacePiece(
                        face_id=fid,
                        axis=canon_ax,
                        origin_perp=orig_perp,
                        radius=cr,
                        z_min=min(p_za, p_zb),
                        z_max=max(p_za, p_zb),
                        inward=(not same_sense),
                        angle_rad=face_sweep,
                    ))
                else:
                    topology["other_faces"] += 1
                    stype = surf.type_name if surf is not None else "+".join(
                        c.type_name for c in surf_val.components  # type: ignore[union-attr]
                    )
                    unsupported_surfaces.add(stype)

            for ecid, (ct, cf) in edge_orient_counts.items():
                if ct == 1 and cf == 1:
                    continue
                manifold_ok = False
                if ct + cf == 1:
                    unpaired_edge_count += 1
                else:
                    non_manifold_edge_count += 1

            all_pts_mm.extend((p[0] * s_mm, p[1] * s_mm, p[2] * s_mm) for p in solid_pts_raw)
            total_volume_mm3 += solid_vol_raw * (s_mm ** 3)
            total_area_mm2 += solid_area_raw * (s_mm ** 2)
            all_features.extend(_merge_cylinder_features(cyl_pieces, s_mm, solid_pts_raw))

        topology["edges"] = len(seen_edges)
        topology["vertices"] = len(seen_vertices)
        if not all_pts_mm:
            raise StepParseError("no_geometry_points", "No 3D vertices extracted from STEP solids")

        low = [min(p[i] for p in all_pts_mm) for i in range(3)]
        high = [max(p[i] for p in all_pts_mm) for i in range(3)]
        extents = [high[i] - low[i] for i in range(3)]
        exact_integrable = (not unsupported_surfaces) and (not unsupported_curves) and manifold_ok
        holes = [f for f in all_features if f["kind"] == "internal_hole"]

        return {
            **meta,
            "ok": True,
            "file_schemas": doc.schemas,
            "file_name": doc.file_name,
            "originating_system": doc.originating_system,
            "entity_count": len(entities),
            "declared_unit": {
                "label": primary_unit.label,
                "scale_to_mm": scale_mm,
                "raw_kind": primary_unit.raw_kind,
                "detail": primary_unit.detail,
                "angle_unit": default_ctx.angle_unit,
                "uncertainty_mm": default_ctx.uncertainty_mm,
                "context_ids": sorted(resolved_ctxs),
            },
            "bounds_mm": [low, high],
            "extents_mm": extents,
            "length_mm": extents[0],
            "width_mm": extents[1],
            "thickness_mm": extents[2],
            "sorted_extents_mm": sorted(extents),
            "volume_mm3": total_volume_mm3 if exact_integrable else None,
            "signed_volume_raw_mm3": total_volume_mm3 if (not unsupported_surfaces and not unsupported_curves) else None,
            "surface_area_mm2": total_area_mm2 if exact_integrable else None,
            "volume_exact_integrable": exact_integrable,
            "manifold_closed": manifold_ok,
            "unpaired_edges": unpaired_edge_count,
            "non_manifold_edges": non_manifold_edge_count,
            "unsupported_surfaces": sorted(unsupported_surfaces),
            "unsupported_curves": sorted(unsupported_curves),
            "topology": topology,
            "holes": holes,
            "cylindrical_features": all_features,
            "products": products,
            "occurrences": nauos,
            "warnings": warnings,
        }
    except StepParseError as exc:
        return {**meta, "ok": False, "error_code": exc.code, "error": exc.message}
    except Exception as exc:  # noqa: BLE001
        return {**meta, "ok": False, "error_code": "unexpected_parse_error", "error": f"{type(exc).__name__}: {exc}"}


# ---------------------------------------------------------------------------
# Reader B: occt-import-js (Node, OpenCascade WASM) + geometric hole fitting
# ---------------------------------------------------------------------------

_NODE_OCCT_SCRIPT = r"""
const fs = require('node:fs');
const modulePath = process.argv[1];
const stepPath = process.argv[2];
const linUnit = process.argv[3] || 'millimeter';
const linDefl = Number(process.argv[4]);
const angDefl = Number(process.argv[5]);
const occtInit = require(modulePath);

function walkTree(node) {
  if (!node) return null;
  return {
    name: node.name || '',
    meshes: Array.isArray(node.meshes) ? node.meshes : [],
    children: Array.isArray(node.children) ? node.children.map(walkTree) : [],
  };
}

async function main() {
  const bytes = new Uint8Array(fs.readFileSync(stepPath));
  const occt = await occtInit();
  const params = {
    linearUnit: linUnit,
    linearDeflectionType: 'bounding_box_ratio',
    linearDeflection: linDefl,
    angularDeflection: angDefl,
  };
  let res;
  try {
    res = occt.ReadStepFile(bytes, params);
  } catch (err) {
    const name = (err && err.name) ? err.name : 'Error';
    const msg = (err && err.message) ? err.message : String(err);
    console.log(JSON.stringify({
      success: false,
      error_code: 'reader_wasm_trap',
      mesh_count: 0,
      error: `${name}: ${msg}`,
    }));
    return;
  }
  if (!res || !res.success || !Array.isArray(res.meshes) || res.meshes.length === 0) {
    console.log(JSON.stringify({ success: false, error_code: 'step_read_failed', mesh_count: 0, error: 'STEP read failed or returned no meshes' }));
    return;
  }
  const low = [Infinity, Infinity, Infinity];
  const high = [-Infinity, -Infinity, -Infinity];
  for (const mesh of res.meshes) {
    const pos = mesh.attributes && mesh.attributes.position && mesh.attributes.position.array;
    if (!pos || pos.length === 0 || pos.length % 3 !== 0) {
      console.log(JSON.stringify({ success: false, error: 'Invalid mesh position buffer' }));
      return;
    }
    for (let i = 0; i < pos.length; i += 3) {
      for (let k = 0; k < 3; k++) {
        const v = pos[i + k];
        if (!Number.isFinite(v)) {
          console.log(JSON.stringify({ success: false, error: 'Non-finite vertex coordinate' }));
          return;
        }
        if (v < low[k]) low[k] = v;
        if (v > high[k]) high[k] = v;
      }
    }
  }
  const maxExt = Math.max(high[0] - low[0], high[1] - low[1], high[2] - low[2], 1e-9);
  const planeEps = maxExt * 1e-4;
  const weldStep = maxExt * 1e-6;
  const edgeCounts = new Map();
  let totalVerts = 0;
  let totalTris = 0;
  let totalSignedVol = 0;
  let totalBrepFaces = 0;
  const interiorFaces = [];
  const meshSummaries = [];

  function vkey(x, y, z) {
    return `${Math.round(x / weldStep)},${Math.round(y / weldStep)},${Math.round(z / weldStep)}`;
  }

  for (let mi = 0; mi < res.meshes.length; mi++) {
    const mesh = res.meshes[mi];
    const pos = mesh.attributes.position.array;
    const idx = mesh.index && mesh.index.array;
    if (!idx || idx.length === 0 || idx.length % 3 !== 0) {
      console.log(JSON.stringify({ success: false, error: 'Invalid mesh index buffer' }));
      return;
    }
    const nTri = idx.length / 3;
    totalVerts += pos.length / 3;
    totalTris += nTri;
    let mVol = 0;
    for (let t = 0; t < nTri; t++) {
      const ia = idx[t * 3], ib = idx[t * 3 + 1], ic = idx[t * 3 + 2];
      const a = ia * 3, b = ib * 3, c = ic * 3;
      const ax = pos[a], ay = pos[a + 1], az = pos[a + 2];
      const bx = pos[b], by = pos[b + 1], bz = pos[b + 2];
      const cx = pos[c], cy = pos[c + 1], cz = pos[c + 2];
      mVol += (ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)) / 6.0;
      const ka = vkey(ax, ay, az), kb = vkey(bx, by, bz), kc = vkey(cx, cy, cz);
      for (const [u, v] of [[ka, kb], [kb, kc], [kc, ka]]) {
        if (u === v) continue;
        const dir = u < v ? 1 : -1;
        const key = u < v ? `${u}|${v}` : `${v}|${u}`;
        const prev = edgeCounts.get(key) || [0, 0];
        if (dir === 1) prev[0] += 1; else prev[1] += 1;
        edgeCounts.set(key, prev);
      }
    }
    totalSignedVol += mVol;
    const faces = Array.isArray(mesh.brep_faces) && mesh.brep_faces.length > 0
      ? mesh.brep_faces
      : [{ first: 0, last: nTri - 1 }];
    totalBrepFaces += faces.length;
    for (let fi = 0; fi < faces.length; fi++) {
      const f = faces[fi];
      const fLow = [Infinity, Infinity, Infinity];
      const fHigh = [-Infinity, -Infinity, -Infinity];
      const seen = new Set();
      const verts = [];
      const norms = [];
      const cents = [];
      for (let t = f.first; t <= f.last; t++) {
        const ia = idx[t * 3], ib = idx[t * 3 + 1], ic = idx[t * 3 + 2];
        for (const iv of [ia, ib, ic]) {
          const x = pos[iv * 3], y = pos[iv * 3 + 1], z = pos[iv * 3 + 2];
          if (x < fLow[0]) fLow[0] = x; if (x > fHigh[0]) fHigh[0] = x;
          if (y < fLow[1]) fLow[1] = y; if (y > fHigh[1]) fHigh[1] = y;
          if (z < fLow[2]) fLow[2] = z; if (z > fHigh[2]) fHigh[2] = z;
          if (!seen.has(iv)) {
            seen.add(iv);
            verts.push(x, y, z);
          }
        }
        const a = ia * 3, b = ib * 3, c = ic * 3;
        const ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
        const vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
        const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        const nl = Math.hypot(nx, ny, nz);
        if (nl > 1e-18) {
          norms.push(nx / nl, ny / nl, nz / nl, nl * 0.5);
          cents.push((pos[a] + pos[b] + pos[c]) / 3, (pos[a + 1] + pos[b + 1] + pos[c + 1]) / 3, (pos[a + 2] + pos[b + 2] + pos[c + 2]) / 3);
        }
      }
      const onOuter = (
        (fHigh[0] - fLow[0] <= planeEps && (Math.abs(fLow[0] - low[0]) <= planeEps || Math.abs(fHigh[0] - high[0]) <= planeEps)) ||
        (fHigh[1] - fLow[1] <= planeEps && (Math.abs(fLow[1] - low[1]) <= planeEps || Math.abs(fHigh[1] - high[1]) <= planeEps)) ||
        (fHigh[2] - fLow[2] <= planeEps && (Math.abs(fLow[2] - low[2]) <= planeEps || Math.abs(fHigh[2] - high[2]) <= planeEps))
      );
      if (!onOuter && interiorFaces.length < 256 && verts.length <= 12000) {
        interiorFaces.push({
          mesh_index: mi,
          face_index: fi,
          triangle_count: f.last - f.first + 1,
          bounds: [fLow, fHigh],
          verts,
          tri_normals_weighted: norms,
          tri_centroids: cents,
        });
      }
    }
    meshSummaries.push({
      name: mesh.name || '',
      vertices: pos.length / 3,
      triangles: nTri,
      signed_volume: mVol,
      brep_faces: faces.length,
    });
  }
  let unpaired = 0;
  let nonManifold = 0;
  for (const [p, m] of edgeCounts.values()) {
    if (p === 1 && m === 1) continue;
    if (p + m === 1) unpaired += 1;
    else nonManifold += 1;
  }
  console.log(JSON.stringify({
    success: true,
    linear_unit_requested: linUnit,
    mesh_count: res.meshes.length,
    total_vertices: totalVerts,
    total_triangles: totalTris,
    total_brep_faces: totalBrepFaces,
    bounds: [low, high],
    signed_volume: totalSignedVol,
    welded_manifold_closed: unpaired === 0 && nonManifold === 0,
    welded_unpaired_edges: unpaired,
    welded_non_manifold_edges: nonManifold,
    root: walkTree(res.root),
    meshes: meshSummaries,
    interior_faces: interiorFaces,
  }));
}

main().catch(err => {
  console.error(err && err.stack ? err.stack : String(err));
  process.exitCode = 2;
});
"""


def _solve_3x3(a: list[list[float]], b: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting for a 3x3 linear system."""
    m = [a[i][:] + [b[i]] for i in range(3)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-18:
            return None
        m[col], m[piv] = m[piv], m[col]
        inv = 1.0 / m[col][col]
        for j in range(col, 4):
            m[col][j] *= inv
        for r in range(3):
            if r != col:
                f = m[r][col]
                for j in range(col, 4):
                    m[r][j] -= f * m[col][j]
    return [m[0][3], m[1][3], m[2][3]]


def _smallest_eigenvector_sym3(mat: list[list[float]]) -> tuple[float, Vec3]:
    """Jacobi eigensolver for a 3x3 real symmetric matrix; returns (min_eig, unit_vec)."""
    a = [row[:] for row in mat]
    v = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(50):
        pairs = ((0, 1), (0, 2), (1, 2))
        p, q = max(pairs, key=lambda pq: abs(a[pq[0]][pq[1]]))
        if abs(a[p][q]) < 1e-15:
            break
        diff = a[q][q] - a[p][p]
        if abs(diff) < 1e-18:
            t = 1.0 if a[p][q] >= 0 else -1.0
        else:
            tau = diff / (2.0 * a[p][q])
            t = math.copysign(1.0 / (abs(tau) + math.sqrt(1.0 + tau * tau)), tau)
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        app, aqq, apq = a[p][p], a[q][q], a[p][q]
        a[p][p] = app - t * apq
        a[q][q] = aqq + t * apq
        a[p][q] = a[q][p] = 0.0
        for r in range(3):
            if r != p and r != q:
                arp, arq = a[r][p], a[r][q]
                a[r][p] = a[p][r] = c * arp - s * arq
                a[r][q] = a[q][r] = s * arp + c * arq
        for r in range(3):
            vrp, vrq = v[r][p], v[r][q]
            v[r][p] = c * vrp - s * vrq
            v[r][q] = s * vrp + c * vrq
    eigs = [(a[i][i], (v[0][i], v[1][i], v[2][i])) for i in range(3)]
    eigs.sort(key=lambda pair: pair[0])
    return eigs[0][0], _canonical_axis(eigs[0][1])


def _kasa_circle_fit(pts: list[tuple[float, float]]) -> tuple[float, float, float, float] | None:
    """Fit x^2 + y^2 = 2*cx*x + 2*cy*y + c; returns (cx, cy, r, max_residual)."""
    if len(pts) < 3:
        return None
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    sxx = sxy = syy = sx = sy = sz = sxz = syz = 0.0
    n = float(len(pts))
    for px, py in pts:
        x = px - mx
        y = py - my
        z = x * x + y * y
        sxx += x * x
        sxy += x * y
        syy += y * y
        sx += x
        sy += y
        sz += z
        sxz += x * z
        syz += y * z
    sol = _solve_3x3([[2 * sxx, 2 * sxy, sx], [2 * sxy, 2 * syy, sy], [2 * sx, 2 * sy, n]], [sxz, syz, sz])
    if sol is None:
        return None
    cx, cy, c = sol
    r2 = cx * cx + cy * cy + c
    if not math.isfinite(r2) or r2 <= 0:
        return None
    r = math.sqrt(r2)
    max_res = max(abs(math.hypot((px - mx) - cx, (py - my) - cy) - r) for px, py in pts)
    return cx + mx, cy + my, r, max_res


def _fit_cylinders_from_occt_faces(
    interior_faces: list[dict[str, Any]],
    global_bounds: list[list[float]],
) -> list[dict[str, Any]]:
    """Recover cylindrical features directly from triangulated B-Rep faces."""
    low, high = global_bounds
    corners = [
        (x, y, z)
        for x in (low[0], high[0])
        for y in (low[1], high[1])
        for z in (low[2], high[2])
    ]
    pieces: list[dict[str, Any]] = []
    for f in interior_faces:
        nw = f.get("tri_normals_weighted", [])
        cents = f.get("tri_centroids", [])
        vflat = f.get("verts", [])
        if len(nw) < 12 or len(vflat) < 12:
            continue
        # Area-weighted normal covariance: cylinder axis = eigenvector of min eigenvalue (~0).
        cov = [[0.0] * 3 for _ in range(3)]
        wsum = 0.0
        for i in range(0, len(nw), 4):
            nx, ny, nz, w = nw[i], nw[i + 1], nw[i + 2], nw[i + 3]
            wsum += w
            ns = (nx, ny, nz)
            for r in range(3):
                for c in range(3):
                    cov[r][c] += w * ns[r] * ns[c]
        if wsum <= 1e-18:
            continue
        cov = [[val / wsum for val in row] for row in cov]
        min_eig, axis = _smallest_eigenvector_sym3(cov)
        if min_eig > 1e-3:
            continue  # not a single-axis cylinder/extrusion
        u, v, _ = _orthonormal_basis(axis)
        pts3 = [(vflat[i], vflat[i + 1], vflat[i + 2]) for i in range(0, len(vflat), 3)]
        pts2 = [(_dot(p, u), _dot(p, v)) for p in pts3]
        # Require at least 4 distinct 2D angular samples (reject flat planar strips).
        fit = _kasa_circle_fit(pts2)
        if fit is None:
            continue
        cu, cv, r, max_res = fit
        if r <= 1e-9 or max_res > max(1e-3, 1e-3 * r):
            continue
        angles = sorted(math.atan2(py - cv, px - cu) for px, py in pts2)
        if len(angles) < 4:
            continue
        # Compute angular coverage as 2*pi minus largest cyclic gap.
        gaps = [angles[i + 1] - angles[i] for i in range(len(angles) - 1)]
        gaps.append(angles[0] + 2.0 * math.pi - angles[-1])
        coverage = 2.0 * math.pi - max(gaps)
        if coverage < math.radians(15.0):
            continue
        # Classify inward vs outward using triangle normals vs radial vector from center.
        orig_perp = _add(_scale(u, cu), _scale(v, cv))
        inward_vote = 0.0
        ntri = len(nw) // 4
        for i in range(ntri):
            n = (nw[i * 4], nw[i * 4 + 1], nw[i * 4 + 2])
            w = nw[i * 4 + 3]
            ct = (cents[i * 3], cents[i * 3 + 1], cents[i * 3 + 2])
            radial = _sub(ct, orig_perp)
            radial = _sub(radial, _scale(axis, _dot(radial, axis)))
            inward_vote += w * _dot(n, radial)
        inward = inward_vote < 0.0
        zs = [_dot(p, axis) for p in pts3]
        pieces.append({
            "axis": axis,
            "orig_perp": orig_perp,
            "radius": r,
            "max_res": max_res,
            "z_min": min(zs),
            "z_max": max(zs),
            "inward": inward,
            "pts3": pts3,
            "face_index": f["face_index"],
            "coverage": coverage,
        })

    # Merge coaxial pieces (e.g., two half-cylinder B-Rep faces of a single hole).
    groups: list[list[dict[str, Any]]] = []
    for p in pieces:
        tol = max(1e-2, 5e-3 * p["radius"])
        matched = False
        for g in groups:
            ref = g[0]
            if (
                p["inward"] == ref["inward"]
                and _norm(_sub(p["axis"], ref["axis"])) < 1e-3
                and abs(p["radius"] - ref["radius"]) < tol
                and _norm(_sub(p["orig_perp"], ref["orig_perp"])) < tol
                and not (p["z_max"] < min(x["z_min"] for x in g) - tol
                         or p["z_min"] > max(x["z_max"] for x in g) + tol)
            ):
                g.append(p)
                matched = True
                break
        if not matched:
            groups.append([p])

    features: list[dict[str, Any]] = []
    for g in groups:
        axis = g[0]["axis"]
        u, v, _ = _orthonormal_basis(axis)
        all_pts3 = [pt for item in g for pt in item["pts3"]]
        all_pts2 = [(_dot(pt, u), _dot(pt, v)) for pt in all_pts3]
        fit = _kasa_circle_fit(all_pts2)
        if fit is None:
            continue
        cu, cv, r, max_res = fit
        orig_perp = _add(_scale(u, cu), _scale(v, cv))
        zs = [_dot(pt, axis) for pt in all_pts3]
        z_min, z_max = min(zs), max(zs)
        center = _add(orig_perp, _scale(axis, 0.5 * (z_min + z_max)))
        angles = sorted(math.atan2(py - cv, px - cu) for px, py in all_pts2)
        gaps = [angles[i + 1] - angles[i] for i in range(len(angles) - 1)]
        gaps.append(angles[0] + 2.0 * math.pi - angles[-1])
        max_gap = max(gaps)
        full_circle = max_gap < math.radians(20.0)
        coverage_deg = math.degrees(2.0 * math.pi - max_gap) if not full_circle else 360.0
        cprojs = [_dot(c, axis) for c in corners]
        span_tol = max(1e-2, 1e-4 * (max(cprojs) - min(cprojs)))
        through = g[0]["inward"] and abs(z_min - min(cprojs)) <= span_tol and abs(z_max - max(cprojs)) <= span_tol
        features.append({
            "kind": "internal_hole" if (g[0]["inward"] and full_circle)
                    else ("internal_arc" if g[0]["inward"] else ("external_cylinder" if full_circle else "external_arc")),
            "inward": g[0]["inward"],
            "full_circle": full_circle,
            "through_hole": through,
            "radius_mm": r,
            "diameter_mm": 2.0 * r,
            "max_radial_residual_mm": max_res,
            "axis": list(axis),
            "center_mm": list(center),
            "axial_span_mm": z_max - z_min,
            "angle_coverage_deg": round(coverage_deg, 3),
            "brep_face_indices": [x["face_index"] for x in g],
            "sample_vertices": len(all_pts3),
        })
    features.sort(key=lambda f: (not f["inward"], -f["angle_coverage_deg"], f["diameter_mm"], f["center_mm"]))
    return features


def locate_occt_js(explicit_dir: Path | None, repo: Path | None) -> tuple[Path | None, str | None, str | None]:
    candidates: list[Path] = []
    if explicit_dir is not None:
        candidates.append(explicit_dir / "node_modules" / "occt-import-js")
        candidates.append(explicit_dir)
    env_path = os.environ.get("SZM_OCCT_IMPORT_JS")
    if env_path:
        p = Path(env_path)
        candidates.extend([p / "node_modules" / "occt-import-js", p])
    if repo is not None:
        candidates.append(repo / "new ui" / "node_modules" / "occt-import-js")
    candidates.append(Path(__file__).resolve().parents[2] / "new ui" / "node_modules" / "occt-import-js")
    candidates.append(Path("/tmp/szm_occt/node_modules/occt-import-js"))
    for cand in candidates:
        pkg = cand / "package.json"
        if not pkg.is_file():
            continue
        try:
            info = json.loads(pkg.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if info.get("name") == "occt-import-js":
            return cand.resolve(), info.get("version"), info.get("license")
    return None, None, None


def probe_occt_js(explicit_dir: Path | None, repo: Path | None) -> dict[str, Any]:
    node = shutil.which("node")
    if not node:
        return {"status": "unavailable", "reason": "node binary not found in PATH"}
    mod_path, version, lic = locate_occt_js(explicit_dir, repo)
    if mod_path is None:
        return {
            "status": "unavailable",
            "reason": "occt-import-js not found (pass --occt-js-dir, set SZM_OCCT_IMPORT_JS, or install into 'new ui/node_modules')",
        }
    node_ver = subprocess.run([node, "-v"], capture_output=True, text=True, timeout=10).stdout.strip()
    return {
        "status": "available",
        "node": node,
        "node_version": node_ver,
        "module_path": str(mod_path),
        "version": version,
        "license": lic,
        "occt_family_note": "occt-import-js 0.0.23 bundles Open CASCADE 7.6 compiled to WASM; triangulated output only (not exact B-Rep), shares OCCT lineage with OCP 7.9.3 and is the same package used by new ui/src/offline/stepImport.ts.",
    }


def read_step_occt_js(
    path: Path,
    module_path: Path,
    version: str | None = None,
    linear_unit: str = "millimeter",
    linear_deflection: float = 1e-4,
    angular_deflection: float = 0.05,
) -> dict[str, Any]:
    meta = {
        "reader": "occt_js",
        "method": "tessellated",
        "kernel": f"occt-import-js@{version or 'unknown'} (OCCT WASM)",
        "shares_occt_kernel": True,
        "declared_unit_exposed_by_reader": False,
        "linear_unit_requested": linear_unit,
        "tessellation_params": {
            "linearDeflectionType": "bounding_box_ratio",
            "linearDeflection": linear_deflection,
            "angularDeflection": angular_deflection,
        },
    }
    try:
        proc = subprocess.run(
            [
                "node", "-e", _NODE_OCCT_SCRIPT,
                str(module_path), str(path), linear_unit,
                str(linear_deflection), str(angular_deflection),
            ],
            capture_output=True, text=True, timeout=60,
        )
    except subprocess.TimeoutExpired:
        return {**meta, "ok": False, "error_code": "timeout", "error": "occt-import-js timed out after 60s"}
    if proc.returncode != 0:
        return {**meta, "ok": False, "error_code": "node_error", "error": (proc.stderr or proc.stdout).strip()}
    try:
        # Take the last JSON line in case OCCT/Emscripten logs messages to stdout.
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
        payload = json.loads(lines[-1])
    except (IndexError, ValueError) as exc:
        return {**meta, "ok": False, "error_code": "invalid_reader_output", "error": f"{exc}: {proc.stdout[:200]}"}
    if not payload.get("success"):
        return {
            **meta,
            "ok": False,
            "error_code": payload.get("error_code", "step_read_failed"),
            "error": payload.get("error", "unreadable"),
        }

    bounds = payload["bounds"]
    unit_to_mm = {"millimeter": 1.0, "centimeter": 10.0, "meter": 1000.0, "inch": 25.4, "foot": 304.8}[linear_unit]
    bounds_mm = [[c * unit_to_mm for c in bounds[0]], [c * unit_to_mm for c in bounds[1]]]
    extents_mm = [bounds_mm[1][i] - bounds_mm[0][i] for i in range(3)]
    vol_mm3 = payload["signed_volume"] * (unit_to_mm ** 3)
    if linear_unit == "millimeter":
        features = _fit_cylinders_from_occt_faces(payload.get("interior_faces", []), bounds_mm)
    else:
        features = []
    holes = [f for f in features if f["kind"] == "internal_hole"]
    return {
        **meta,
        "ok": True,
        "declared_unit": {
            "label": None,
            "scale_to_mm": None,
            "note": "occt-import-js does not expose input STEP units; coordinates are returned converted to linearUnit.",
        },
        "bounds_mm": bounds_mm,
        "raw_bounds_in_requested_unit": bounds,
        "extents_mm": extents_mm,
        "length_mm": extents_mm[0],
        "width_mm": extents_mm[1],
        "thickness_mm": extents_mm[2],
        "sorted_extents_mm": sorted(extents_mm),
        "volume_mm3": vol_mm3,
        "solid_count": payload["mesh_count"],
        "total_vertices": payload["total_vertices"],
        "total_triangles": payload["total_triangles"],
        "total_brep_faces": payload["total_brep_faces"],
        "welded_manifold_closed": payload["welded_manifold_closed"],
        "welded_unpaired_edges": payload["welded_unpaired_edges"],
        "welded_non_manifold_edges": payload["welded_non_manifold_edges"],
        "holes": holes,
        "cylindrical_features": features,
        "root": payload.get("root"),
        "meshes": payload.get("meshes"),
    }


# ---------------------------------------------------------------------------
# Reader C: Optional native OCP (cadquery-ocp)
# ---------------------------------------------------------------------------

def _probe_libgl() -> tuple[bool, str | None]:
    for cand in (
        "libGL.so.1",
        "/usr/lib/x86_64-linux-gnu/libGL.so.1",
        "/usr/lib/libGL.so.1",
        ctypes.util.find_library("GL"),
    ):
        if not cand:
            continue
        try:
            ctypes.CDLL(cand)
            return True, cand
        except OSError:
            continue
    return False, None


def probe_ocp() -> dict[str, Any]:
    libgl_ok, libgl_path = _probe_libgl()
    try:
        import importlib.metadata
        pkg_ver = importlib.metadata.version("cadquery-ocp")
    except Exception:
        pkg_ver = None
    try:
        import OCP.STEPControl  # noqa: F401
        import OCP
        return {
            "status": "available",
            "version": pkg_ver or getattr(OCP, "__version__", None),
            "libgl_loadable": libgl_ok,
            "libgl_resolved": libgl_path,
            "occt_family_note": "Same OpenCascade kernel family used by cad_service (cadquery-ocp); raw OCP reader is independent of CadQuery wrapper, not an independent B-Rep kernel vendor.",
        }
    except Exception as exc:
        reasons = []
        if not libgl_ok:
            reasons.append("libGL.so.1 not loadable (install Debian/Ubuntu package libgl1)")
        reasons.append(f"{type(exc).__name__}: {exc}")
        return {
            "status": "unavailable",
            "package_installed": pkg_ver is not None,
            "version": pkg_ver,
            "libgl_loadable": libgl_ok,
            "reason": "; ".join(reasons),
        }


def read_step_ocp(path: Path) -> dict[str, Any]:
    meta = {
        "reader": "ocp",
        "method": "exact",
        "kernel": "OCP.STEPControl (OpenCascade)",
        "shares_occt_kernel": True,
        "declared_unit_exposed_by_reader": True,
    }
    try:
        from OCP.Bnd import Bnd_Box
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.BRepBndLib import BRepBndLib
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.BRepGProp import BRepGProp
        from OCP.GeomAbs import GeomAbs_Cylinder
        from OCP.GProp import GProp_GProps
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.Interface import Interface_Static
        from OCP.STEPControl import STEPControl_Reader
        from OCP.TColStd import TColStd_SequenceOfAsciiString
        from OCP.TopAbs import (
            TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_SHELL, TopAbs_SOLID, TopAbs_VERTEX,
        )
        from OCP.TopExp import TopExp
        from OCP.TopoDS import TopoDS
        from OCP.TopTools import TopTools_IndexedMapOfShape
    except Exception as exc:
        return {**meta, "ok": False, "error_code": "unavailable", "error": f"{type(exc).__name__}: {exc}"}

    try:
        Interface_Static.SetCVal_s("xstep.cascade.unit", "MM")
        reader = STEPControl_Reader()
        status = reader.ReadFile(str(path))
        if status != IFSelect_RetDone:
            return {**meta, "ok": False, "error_code": "read_failed", "error": f"STEPControl_Reader.ReadFile status={status}"}
        lengths = TColStd_SequenceOfAsciiString()
        angles = TColStd_SequenceOfAsciiString()
        solids_u = TColStd_SequenceOfAsciiString()
        reader.FileUnits(lengths, angles, solids_u)
        file_length_units = [lengths.Value(i).ToCString() for i in range(1, lengths.Length() + 1)]
        roots = int(reader.TransferRoots())
        if roots <= 0:
            return {**meta, "ok": False, "error_code": "no_transferred_roots", "error": "TransferRoots returned 0"}
        shape = reader.OneShape()
        if shape.IsNull():
            return {**meta, "ok": False, "error_code": "null_shape", "error": "OneShape returned null shape"}
        brep_valid = bool(BRepCheck_Analyzer(shape).IsValid())

        def _count(t: Any) -> int:
            imap = TopTools_IndexedMapOfShape()
            TopExp.MapShapes_s(shape, t, imap)
            return int(imap.Extent())

        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, box, True, False)
        xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
        extents = [xmax - xmin, ymax - ymin, zmax - zmin]

        vp = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, vp)
        sp = GProp_GProps()
        BRepGProp.SurfaceProperties_s(shape, sp)

        fmap = TopTools_IndexedMapOfShape()
        TopExp.MapShapes_s(shape, TopAbs_FACE, fmap)
        pieces: list[_CylFacePiece] = []
        for i in range(1, fmap.Extent() + 1):
            face = TopoDS.Face_s(fmap.FindKey(i))
            adapt = BRepAdaptor_Surface(face, True)
            if adapt.GetType() == GeomAbs_Cylinder:
                cyl = adapt.Cylinder()
                ax = cyl.Axis()
                loc = ax.Location()
                d = ax.Direction()
                canon = _canonical_axis((d.X(), d.Y(), d.Z()))
                orig = (loc.X(), loc.Y(), loc.Z())
                orig_perp = _sub(orig, _scale(canon, _dot(orig, canon)))
                fbox = Bnd_Box()
                BRepBndLib.AddOptimal_s(face, fbox, True, False)
                fx0, fy0, fz0, fx1, fy1, fz1 = fbox.Get()
                fcorners = [(x, y, z) for x in (fx0, fx1) for y in (fy0, fy1) for z in (fz0, fz1)]
                zs = [_dot(c, canon) for c in fcorners]
                u_span = abs(adapt.LastUParameter() - adapt.FirstUParameter())
                pieces.append(_CylFacePiece(
                    face_id=i, axis=canon, origin_perp=orig_perp, radius=float(cyl.Radius()),
                    z_min=min(zs), z_max=max(zs),
                    inward=(face.Orientation() == TopAbs_REVERSED),
                    angle_rad=min(2.0 * math.pi, float(u_span)),
                ))
        corners = [(x, y, z) for x in (xmin, xmax) for y in (ymin, ymax) for z in (zmin, zmax)]
        features = _merge_cylinder_features(pieces, 1.0, corners)
        holes = [f for f in features if f["kind"] == "internal_hole"]
        label = file_length_units[0].lower() if len(set(file_length_units)) == 1 else None
        label_map = {"millimetre": "mm", "mm": "mm", "metre": "m", "m": "m", "in": "inch", "inch": "inch", "cm": "cm"}
        return {
            **meta,
            "ok": True,
            "brep_valid": brep_valid,
            "transferred_roots": roots,
            "declared_unit": {
                "label": label_map.get(label or "", label),
                "file_length_units": file_length_units,
            },
            "bounds_mm": [[xmin, ymin, zmin], [xmax, ymax, zmax]],
            "extents_mm": extents,
            "length_mm": extents[0],
            "width_mm": extents[1],
            "thickness_mm": extents[2],
            "sorted_extents_mm": sorted(extents),
            "volume_mm3": float(vp.Mass()),
            "surface_area_mm2": float(sp.Mass()),
            "topology": {
                "solids": _count(TopAbs_SOLID),
                "shells": _count(TopAbs_SHELL),
                "faces": _count(TopAbs_FACE),
                "edges": _count(TopAbs_EDGE),
                "vertices": _count(TopAbs_VERTEX),
            },
            "holes": holes,
            "cylindrical_features": features,
        }
    except Exception as exc:  # noqa: BLE001
        return {**meta, "ok": False, "error_code": "ocp_error", "error": f"{type(exc).__name__}: {exc}"}


# ---------------------------------------------------------------------------
# Reader D: Optional headless FreeCAD
# ---------------------------------------------------------------------------

def probe_freecad() -> dict[str, Any]:
    exe = shutil.which("FreeCADCmd") or shutil.which("freecadcmd")
    if not exe:
        return {"status": "unavailable", "reason": "FreeCADCmd/freecadcmd not found in PATH"}
    return {
        "status": "available",
        "executable": exe,
        "occt_family_note": "FreeCAD wraps OpenCascade (OCCT) via its own STEP import layer; check FreeCAD.Version() for exact OCCT release.",
    }


def read_step_freecad(path: Path, exe: str) -> dict[str, Any]:
    meta = {
        "reader": "freecad",
        "method": "exact",
        "kernel": "FreeCAD Part (OCCT)",
        "shares_occt_kernel": True,
        "declared_unit_exposed_by_reader": False,
    }
    script = (
        "import json, sys, FreeCAD, Part\n"
        f"s = Part.read({str(path)!r})\n"
        "bb = s.BoundBox\n"
        "cyls = []\n"
        "for i, f in enumerate(s.Faces):\n"
        "    if f.Surface.__class__.__name__ == 'Cylinder':\n"
        "        cyls.append({'radius': f.Surface.Radius, 'orientation': f.Orientation, "
        "'axis': list(f.Surface.Axis), 'center': list(f.Surface.Center)})\n"
        "print('SZM_FC_JSON:' + json.dumps({'version': '.'.join(FreeCAD.Version()[:3]), "
        "'is_valid': s.isValid(), 'solids': len(s.Solids), 'faces': len(s.Faces), "
        "'edges': len(s.Edges), 'vertices': len(s.Vertexes), 'volume_mm3': s.Volume, "
        "'bounds_mm': [[bb.XMin, bb.YMin, bb.ZMin], [bb.XMax, bb.YMax, bb.ZMax]], 'cyls': cyls}))\n"
    )
    try:
        proc = subprocess.run([exe, "-c", script], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {**meta, "ok": False, "error_code": "timeout", "error": "FreeCADCmd timed out"}
    marker = [ln[len("SZM_FC_JSON:"):] for ln in proc.stdout.splitlines() if ln.startswith("SZM_FC_JSON:")]
    if proc.returncode != 0 or not marker:
        return {**meta, "ok": False, "error_code": "freecad_error", "error": (proc.stderr or proc.stdout)[-400:]}
    data = json.loads(marker[-1])
    bb = data["bounds_mm"]
    ext = [bb[1][i] - bb[0][i] for i in range(3)]
    holes = []
    for c in data["cyls"]:
        if c["orientation"] == "Reversed":
            holes.append({"kind": "internal_hole", "diameter_mm": 2.0 * c["radius"], "radius_mm": c["radius"],
                          "axis": c["axis"], "center_mm": c["center"], "inward": True})
    return {
        **meta,
        "ok": True,
        "freecad_version": data["version"],
        "brep_valid": data["is_valid"],
        "bounds_mm": bb,
        "extents_mm": ext,
        "length_mm": ext[0],
        "width_mm": ext[1],
        "thickness_mm": ext[2],
        "sorted_extents_mm": sorted(ext),
        "volume_mm3": data["volume_mm3"],
        "topology": {k: data[k] for k in ("solids", "faces", "edges", "vertices")},
        "holes": holes,
    }


# ---------------------------------------------------------------------------
# Deterministic synthetic AP214 fixtures (for missing plate STEP + controls)
# ---------------------------------------------------------------------------

def build_synthetic_plate_step(
    *,
    name: str,
    length: float,
    width: float,
    thickness: float,
    origin_xy: tuple[float, float] = (0.0, 0.0),
    z_min: float = 0.0,
    hole_diameter: float | None = None,
    hole_center_xy: tuple[float, float] = (0.0, 0.0),
    unit_kind: str = "mm",
) -> str:
    """Author a deterministic ISO-10303-21 AP214 solid plate (with optional through-hole).

    Strictly a test fixture helper driven by ``manifest.json`` ``SZM-MET-002-v1``
    dimensions because ``tests/fixtures/metrology/`` commits only ``cube_10mm.step``.
    Uses two semicircular cylindrical half-faces when ``hole_diameter`` is set so
    every edge is traversed exactly once .T. and once .F. without seam edges.
    Coordinates are emitted in ``unit_kind`` (caller divides if converting units).
    """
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

    app = add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app})")
    pctx = add(f"PRODUCT_CONTEXT('',#{app},'mechanical')")
    prod = add(f"PRODUCT('{name}','{name}','',(#{pctx}))")
    pdf = add(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
    pdc = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app},'design')")
    pd = add(f"PRODUCT_DEFINITION('design','',#{pdf},#{pdc})")
    pds = add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")

    if unit_kind == "mm":
        lu = add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    elif unit_kind == "cm":
        lu = add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.CENTI.,.METRE.) )")
    elif unit_kind == "m":
        lu = add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT($,.METRE.) )")
    elif unit_kind == "inch":
        de = add("DIMENSIONAL_EXPONENTS(1.,0.,0.,0.,0.,0.,0.)")
        mm = add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
        lm = add(f"LENGTH_MEASURE_WITH_UNIT(25.4,#{mm})")
        lu = add(f"( CONVERSION_BASED_UNIT('INCH',#{lm}) LENGTH_UNIT() NAMED_UNIT(#{de}) )")
    else:
        raise ValueError(f"Unsupported unit_kind: {unit_kind}")

    au = add("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    su = add("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
    ctx = add(
        f"( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNIT_ASSIGNED_CONTEXT((#{lu},#{au},#{su})) "
        "REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT') )"
    )
    world_ax = ax3(pt(0.0, 0.0, 0.0), dr(0.0, 0.0, 1.0), dr(1.0, 0.0, 0.0))

    ox, oy = origin_xy
    x0, x1 = ox - length / 2.0, ox + length / 2.0
    y0, y1 = oy - width / 2.0, oy + width / 2.0
    z0, z1 = z_min, z_min + thickness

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
            u = _unit(_sub(coords[q], coords[p]))
            vec = add(f"VECTOR('',#{dr(*u)},1.)")
            ln = add(f"LINE('',#{c_ids[p]},#{vec})")
            edge_cache[key] = add(f"EDGE_CURVE('',#{v_ids[p]},#{v_ids[q]},#{ln},.T.)")
        return edge_cache[key], fwd

    def make_bound(edge_specs: list[tuple[int, bool]], outer: bool = True, ori: bool = True) -> int:
        oes = [add(f"ORIENTED_EDGE('',*,*,#{eid},{'.T.' if f else '.F.'})") for eid, f in edge_specs]
        lp = add(f"EDGE_LOOP('',({','.join(f'#{o}' for o in oes)}))")
        kind = "FACE_OUTER_BOUND" if outer else "FACE_BOUND"
        return add(f"{kind}('',#{lp},{'.T.' if ori else '.F.'})")

    face_ids: list[int] = []
    # Optional through-hole geometry (2 semicircular arcs top & bottom, 2 vertical lines).
    bot_hole_bound: int | None = None
    top_hole_bound: int | None = None
    cyl_faces: list[int] = []
    if hole_diameter is not None:
        r = hole_diameter / 2.0
        hx, hy = hole_center_xy
        # Four vertices: (+r,0) and (-r,0) at z0 and z1.
        pb_pos, pb_neg = pt(hx + r, hy, z0), pt(hx - r, hy, z0)
        pt_pos, pt_neg = pt(hx + r, hy, z1), pt(hx - r, hy, z1)
        vb_pos = add(f"VERTEX_POINT('',#{pb_pos})")
        vb_neg = add(f"VERTEX_POINT('',#{pb_neg})")
        vt_pos = add(f"VERTEX_POINT('',#{pt_pos})")
        vt_neg = add(f"VERTEX_POINT('',#{pt_neg})")

        dz_up = dr(0.0, 0.0, 1.0)
        dx_pos = dr(1.0, 0.0, 0.0)
        circ_bot = add(f"CIRCLE('',#{ax3(pt(hx, hy, z0), dz_up, dx_pos)},{_fmt_num(r)})")
        circ_top = add(f"CIRCLE('',#{ax3(pt(hx, hy, z1), dz_up, dx_pos)},{_fmt_num(r)})")

        # All 4 arcs have same_sense=.T. (CCW around +Z).
        eb_upper = add(f"EDGE_CURVE('',#{vb_pos},#{vb_neg},#{circ_bot},.T.)")  # 0 -> pi
        eb_lower = add(f"EDGE_CURVE('',#{vb_neg},#{vb_pos},#{circ_bot},.T.)")  # pi -> 2pi
        et_upper = add(f"EDGE_CURVE('',#{vt_pos},#{vt_neg},#{circ_top},.T.)")  # 0 -> pi
        et_lower = add(f"EDGE_CURVE('',#{vt_neg},#{vt_pos},#{circ_top},.T.)")  # pi -> 2pi

        vec_up = add(f"VECTOR('',#{dz_up},1.)")
        ln_pos = add(f"LINE('',#{pb_pos},#{vec_up})")
        ln_neg = add(f"LINE('',#{pb_neg},#{vec_up})")
        ev_pos = add(f"EDGE_CURVE('',#{vb_pos},#{vt_pos},#{ln_pos},.T.)")
        ev_neg = add(f"EDGE_CURVE('',#{vb_neg},#{vt_neg},#{ln_neg},.T.)")

        # Bottom face outward normal is -Z; hole loop CW around -Z = CCW around +Z (.T.).
        bot_hole_bound = make_bound([(eb_upper, True), (eb_lower, True)], outer=False, ori=True)
        # Top face outward normal is +Z; hole loop CW around +Z (.F., lower then upper).
        top_hole_bound = make_bound([(et_lower, False), (et_upper, False)], outer=False, ori=True)

        # Two cylindrical half-faces with same_sense=.F. (inward normal).
        # Following OCCT/AP214 convention: bound orientation = .F. with EDGE_LOOP written
        # relative to surface normal (+radial), so effective loop = reversed = CCW around inward normal.
        cyl_surf = add(f"CYLINDRICAL_SURFACE('',#{ax3(pt(hx, hy, z0), dz_up, dx_pos)},{_fmt_num(r)})")
        # Upper half (0..pi): around +radial (+y), CCW is (+r,z0)->(-r,z0)->(-r,z1)->(+r,z1)->(+r,z0).
        b_cu = make_bound(
            [(eb_upper, True), (ev_neg, True), (et_upper, False), (ev_pos, False)],
            outer=True, ori=False,
        )
        # Lower half (pi..2pi): around +radial (-y), CCW is (-r,z0)->(+r,z0)->(+r,z1)->(-r,z1)->(-r,z0).
        b_cl = make_bound(
            [(eb_lower, True), (ev_pos, True), (et_lower, False), (ev_neg, False)],
            outer=True, ori=False,
        )
        cyl_faces.append(add(f"ADVANCED_FACE('',(#{b_cu}),#{cyl_surf},.F.)"))
        cyl_faces.append(add(f"ADVANCED_FACE('',(#{b_cl}),#{cyl_surf},.F.)"))

    # Six planar faces of the outer box (each tuple is CCW around its outward normal).
    box_faces = [
        ("bottom", (0, 3, 2, 1), bot_hole_bound),
        ("top", (4, 5, 6, 7), top_hole_bound),
        ("front", (0, 1, 5, 4), None),
        ("right", (1, 2, 6, 5), None),
        ("back", (2, 3, 7, 6), None),
        ("left", (3, 0, 4, 7), None),
    ]
    for _, corners, inner_b in box_faces:
        especs = [line_edge(a, b) for a, b in zip(corners, corners[1:] + corners[:1])]
        outer_b = make_bound(especs, outer=True, ori=True)
        bounds = [outer_b] + ([inner_b] if inner_b is not None else [])
        pa, pb, pc = coords[corners[0]], coords[corners[1]], coords[corners[2]]
        u_vec = _unit(_sub(pb, pa))
        n_vec = _unit(_cross(u_vec, _sub(pc, pb)))
        plane = add(f"PLANE('',#{ax3(c_ids[corners[0]], dr(*n_vec), dr(*u_vec))})")
        face_ids.append(add(f"ADVANCED_FACE('',({','.join(f'#{b}' for b in bounds)}),#{plane},.T.)"))

    face_ids.extend(cyl_faces)
    shell = add(f"CLOSED_SHELL('',({','.join(f'#{f}' for f in face_ids)}))")
    brep = add(f"MANIFOLD_SOLID_BREP('{name}',#{shell})")
    rep = add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',(#{world_ax},#{brep}),#{ctx})")
    add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{rep})")
    add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#{prod}))")

    body = "\n".join(f"#{i} = {e};" for i, e in enumerate(ents, 1))
    return (
        "ISO-10303-21;\n"
        "HEADER;\n"
        f"FILE_DESCRIPTION(('SZM Forge 1.024 synthetic fixture ({name})'),'2;1');\n"
        f"FILE_NAME('{name}.step','2026-12-16T00:00:00',('SZM Forge 1.024'),(''),"
        "'handoff/1.024/exchange.py','SZM Forge','');\n"
        "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\n"
        "ENDSEC;\n"
        "DATA;\n"
        f"{body}\n"
        "ENDSEC;\n"
        "END-ISO-10303-21;\n"
    )


# ---------------------------------------------------------------------------
# Expectation comparison
# ---------------------------------------------------------------------------

def _reference_specs(manifest: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    cube = manifest["inputs"]["cube_10mm.step"]
    plate = manifest["plate"]
    return {
        "cube": {
            "label": "SZM-MET-002-v1 cube_10mm",
            "expected_unit": cube["native_unit"],
            "bounds_mm": cube["bounds_mm"],
            "length_mm": cube["bounds_mm"][1][0] - cube["bounds_mm"][0][0],
            "width_mm": cube["bounds_mm"][1][1] - cube["bounds_mm"][0][1],
            "thickness_mm": cube["bounds_mm"][1][2] - cube["bounds_mm"][0][2],
            "volume_mm3": float(cube["volume_mm3"]),
            "solid_count": 1,
            "expected_holes": [],
            "planar_only": True,
        },
        "plate_control": {
            "label": "SZM-MET-002-v1 control plate (no hole)",
            "expected_unit": manifest["length_unit"],
            "bounds_mm": plate["control_bounds_mm"],
            "length_mm": float(plate["length_mm"]),
            "width_mm": float(plate["width_mm"]),
            "thickness_mm": float(plate["thickness_mm"]),
            "volume_mm3": float(plate["control_volume_mm3"]),
            "solid_count": 1,
            "expected_holes": [],
            "planar_only": True,
        },
        "plate_drilled": {
            "label": "SZM-MET-002-v1 drilled plate (9 mm through-hole)",
            "expected_unit": manifest["length_unit"],
            "bounds_mm": plate["drilled_bounds_mm"],
            "length_mm": float(plate["length_mm"]),
            "width_mm": float(plate["width_mm"]),
            "thickness_mm": float(plate["thickness_mm"]),
            "volume_mm3": float(plate["drilled_volume_mm3"]),
            "solid_count": 1,
            "expected_holes": [
                {
                    "diameter_mm": float(plate["hole_diameter_mm"]),
                    "center_mm": [
                        float(plate["hole_center_mm"][0]),
                        float(plate["hole_center_mm"][1]),
                        0.5 * (float(plate["drilled_bounds_mm"][0][2]) + float(plate["drilled_bounds_mm"][1][2])),
                    ],
                    "axial_span_mm": float(plate["thickness_mm"]),
                    "through_hole": True,
                }
            ],
            "planar_only": False,
        },
    }


def evaluate_reader_result(
    reading: Mapping[str, Any],
    spec: Mapping[str, Any],
    tolerances: Mapping[str, float],
    *,
    expected_unit_override: str | None = None,
    check_position: bool = True,
) -> dict[str, Any]:
    discrepancies: list[dict[str, Any]] = []
    comparisons: list[dict[str, Any]] = []

    def add_disc(field_path: str, code: str, expected: Any, actual: Any,
                 unit: str, tolerance: float | None = None) -> None:
        discrepancies.append({
            "field": field_path,
            "code": code,
            "expected": _safe_json(expected),
            "actual": _safe_json(actual),
            "unit": unit,
            "tolerance": tolerance,
        })

    if not reading.get("ok"):
        add_disc("parse", reading.get("error_code", "read_failed"), "readable STEP", reading.get("error"), "status")
        return {"ok": False, "comparisons": comparisons, "discrepancies": discrepancies}

    is_exact = reading.get("method") == "exact"
    len_tol = float(tolerances["exact_length_mm"] if is_exact else tolerances["tessellation_length_mm"])
    if is_exact:
        vol_tol = float(tolerances["exact_volume_mm3"])
    else:
        # Matches scripts/check_metrology.py: 1e-4 mm^3 for planar faces, 3.0 mm^3 for circular holes.
        vol_tol = 1e-4 if spec.get("planar_only") else float(tolerances["tessellation_volume_mm3"])
    rel_tol = 1e-9 if is_exact else 0.0

    # Unit check (only for readers that expose declared input STEP units).
    exp_unit = expected_unit_override if expected_unit_override is not None else spec["expected_unit"]
    if reading.get("declared_unit_exposed_by_reader"):
        act_unit = (reading.get("declared_unit") or {}).get("label")
        comparisons.append({
            "field": "declared_unit", "expected": exp_unit, "actual": act_unit,
            "unit": "unit_label", "pass": act_unit == exp_unit,
        })
        if act_unit != exp_unit:
            add_disc("declared_unit", "unit_mismatch", exp_unit, act_unit, "unit_label")

    # Validity / closure check.
    if "manifold_closed" in reading and not reading["manifold_closed"]:
        add_disc("manifold_closed", "non_manifold", True, False, "bool")
    if "brep_valid" in reading and not reading["brep_valid"]:
        add_disc("brep_valid", "invalid_brep", True, False, "bool")
    if "welded_manifold_closed" in reading and not reading["welded_manifold_closed"]:
        add_disc("welded_manifold_closed", "non_manifold_mesh", True, False, "bool")

    # Solid count.
    act_solids = reading.get("solid_count")
    if act_solids is None and isinstance(reading.get("topology"), dict):
        act_solids = reading["topology"].get("solids")
    if act_solids is not None:
        comparisons.append({
            "field": "solid_count", "expected": spec["solid_count"], "actual": act_solids,
            "unit": "count", "pass": act_solids == spec["solid_count"],
        })
        if act_solids != spec["solid_count"]:
            add_disc("solid_count", "mismatch", spec["solid_count"], act_solids, "count")

    # Scalar dimensions: length (X), width (Y), thickness (Z).
    for key in ("length_mm", "width_mm", "thickness_mm"):
        actual = reading.get(key)
        expected = float(spec[key])
        if actual is None:
            add_disc(key, "missing", expected, None, "mm", len_tol)
            continue
        ok, err, lim = _near(float(actual), expected, len_tol, rel_tol)
        comparisons.append({
            "field": key, "expected": expected, "actual": float(actual),
            "error": err, "tolerance": lim, "unit": "mm", "pass": ok,
        })
        if not ok:
            add_disc(key, "out_of_tolerance", expected, float(actual), "mm", lim)

    # Full bounds check.
    if check_position and spec.get("bounds_mm") is not None and reading.get("bounds_mm") is not None:
        eb = spec["bounds_mm"]
        ab = reading["bounds_mm"]
        for corner_idx, cname in ((0, "min"), (1, "max")):
            for ax_idx, aname in ((0, "x"), (1, "y"), (2, "z")):
                ok, err, lim = _near(float(ab[corner_idx][ax_idx]), float(eb[corner_idx][ax_idx]), len_tol, rel_tol)
                if not ok:
                    add_disc(f"bounds_mm.{cname}.{aname}", "out_of_tolerance",
                             float(eb[corner_idx][ax_idx]), float(ab[corner_idx][ax_idx]), "mm", lim)

    # Volume check.
    act_vol = reading.get("volume_mm3")
    exp_vol = float(spec["volume_mm3"])
    if act_vol is None:
        add_disc("volume_mm3", "missing_or_unsupported", exp_vol, None, "mm^3", vol_tol)
    else:
        ok, err, lim = _near(float(act_vol), exp_vol, vol_tol, rel_tol)
        comparisons.append({
            "field": "volume_mm3", "expected": exp_vol, "actual": float(act_vol),
            "error": err, "tolerance": lim, "unit": "mm^3", "pass": ok,
        })
        if not ok:
            add_disc("volume_mm3", "out_of_tolerance", exp_vol, float(act_vol), "mm^3", lim)

    # Hole checks.
    exp_holes = spec.get("expected_holes", [])
    act_holes = reading.get("holes", [])
    comparisons.append({
        "field": "hole_count", "expected": len(exp_holes), "actual": len(act_holes),
        "unit": "count", "pass": len(act_holes) == len(exp_holes),
    })
    if len(act_holes) != len(exp_holes):
        add_disc("hole_count", "mismatch", len(exp_holes), len(act_holes), "count")
    else:
        for i, (eh, ah) in enumerate(zip(exp_holes, act_holes)):
            ok_d, err_d, lim_d = _near(float(ah["diameter_mm"]), float(eh["diameter_mm"]), len_tol, rel_tol)
            comparisons.append({
                "field": f"holes[{i}].diameter_mm", "expected": float(eh["diameter_mm"]),
                "actual": float(ah["diameter_mm"]), "error": err_d, "tolerance": lim_d,
                "unit": "mm", "pass": ok_d,
            })
            if not ok_d:
                add_disc(f"holes[{i}].diameter_mm", "out_of_tolerance",
                         float(eh["diameter_mm"]), float(ah["diameter_mm"]), "mm", lim_d)
            if "axial_span_mm" in ah:
                ok_s, err_s, lim_s = _near(float(ah["axial_span_mm"]), float(eh["axial_span_mm"]), len_tol, rel_tol)
                comparisons.append({
                    "field": f"holes[{i}].axial_span_mm", "expected": float(eh["axial_span_mm"]),
                    "actual": float(ah["axial_span_mm"]), "error": err_s, "tolerance": lim_s,
                    "unit": "mm", "pass": ok_s,
                })
                if not ok_s:
                    add_disc(f"holes[{i}].axial_span_mm", "out_of_tolerance",
                             float(eh["axial_span_mm"]), float(ah["axial_span_mm"]), "mm", lim_s)
            if "through_hole" in ah and ah["through_hole"] != eh["through_hole"]:
                add_disc(f"holes[{i}].through_hole", "mismatch", eh["through_hole"], ah["through_hole"], "bool")
            if check_position and "center_mm" in ah:
                for ax_idx, aname in ((0, "x"), (1, "y"), (2, "z")):
                    ok_c, _, lim_c = _near(float(ah["center_mm"][ax_idx]), float(eh["center_mm"][ax_idx]), len_tol, rel_tol)
                    if not ok_c:
                        add_disc(f"holes[{i}].center_mm.{aname}", "out_of_tolerance",
                                 float(eh["center_mm"][ax_idx]), float(ah["center_mm"][ax_idx]), "mm", lim_c)

    return {"ok": len(discrepancies) == 0, "comparisons": comparisons, "discrepancies": discrepancies}


# ---------------------------------------------------------------------------
# Reader dispatch & manifest verification
# ---------------------------------------------------------------------------

def probe_all_readers(occt_js_dir: Path | None, repo: Path | None) -> dict[str, Any]:
    return {
        "part21": {
            "status": "available",
            "python_version": sys.version.split()[0],
            "note": "Pure-Python stdlib ISO-10303-21 Part 21 reader (no OCCT dependency).",
        },
        "occt_js": probe_occt_js(occt_js_dir, repo),
        "ocp": probe_ocp(),
        "freecad": probe_freecad(),
    }


def run_readers(
    path: Path,
    selected: Sequence[str],
    probes: Mapping[str, Any],
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in selected:
        if probes[name]["status"] != "available":
            continue
        if name == "part21":
            out[name] = read_step_part21(path)
        elif name == "occt_js":
            out[name] = read_step_occt_js(path, Path(probes[name]["module_path"]), probes[name].get("version"))
        elif name == "ocp":
            out[name] = read_step_ocp(path)
        elif name == "freecad":
            out[name] = read_step_freecad(path, probes[name]["executable"])
    return out


def load_and_verify_manifest(pack_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Missing {manifest_path}. Pass --pack-dir or --repo pointing to a checkout of "
            f"PR #48 ({EXPECTED_PRODUCT_SHA}); default main does not contain tests/fixtures/metrology."
        )
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    errors: list[str] = []
    if manifest.get("schema_version") != EXPECTED_SCHEMA_VERSION:
        errors.append(f"schema_version={manifest.get('schema_version')!r} != {EXPECTED_SCHEMA_VERSION}")
    if manifest.get("id") != EXPECTED_MANIFEST_ID:
        errors.append(f"id={manifest.get('id')!r} != {EXPECTED_MANIFEST_ID!r}")
    if manifest.get("length_unit") != "mm":
        errors.append(f"length_unit={manifest.get('length_unit')!r} != 'mm'")
    plate = manifest.get("plate", {})
    exp_ctrl = float(plate["length_mm"]) * float(plate["width_mm"]) * float(plate["thickness_mm"])
    exp_drill = exp_ctrl - math.pi * (float(plate["hole_diameter_mm"]) / 2.0) ** 2 * float(plate["thickness_mm"])
    if abs(float(plate["control_volume_mm3"]) - exp_ctrl) > 1e-6:
        errors.append(f"plate.control_volume_mm3={plate['control_volume_mm3']} != {exp_ctrl}")
    if abs(float(plate["drilled_volume_mm3"]) - exp_drill) > 1e-6:
        errors.append(f"plate.drilled_volume_mm3={plate['drilled_volume_mm3']} != {exp_drill}")

    cube_path = pack_dir / "cube_10mm.step"
    cube_sha_expected = manifest["inputs"]["cube_10mm.step"]["sha256"]
    cube_sha_actual = _sha256_bytes(cube_path.read_bytes()) if cube_path.is_file() else None
    if cube_sha_actual != cube_sha_expected:
        errors.append(f"cube_10mm.step sha256={cube_sha_actual} != {cube_sha_expected}")

    info = {
        "ok": not errors,
        "manifest_path": str(manifest_path),
        "manifest_sha256": _sha256_bytes(raw),
        "manifest_id": manifest.get("id"),
        "schema_version": manifest.get("schema_version"),
        "cube_step_path": str(cube_path),
        "cube_step_sha256": cube_sha_actual,
        "cube_step_sha256_expected": cube_sha_expected,
        "analytic_control_volume_mm3": exp_ctrl,
        "analytic_drilled_volume_mm3": exp_drill,
        "manifest_drilled_volume_mm3": float(plate["drilled_volume_mm3"]),
        "manifest_drilled_volume_delta_mm3": abs(float(plate["drilled_volume_mm3"]) - exp_drill),
        "errors": errors,
    }
    return manifest, info


def _git_info(repo: Path) -> dict[str, Any] | None:
    if not (repo / ".git").exists():
        return None
    def _run(*args: str) -> str | None:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    head = _run("rev-parse", "HEAD")
    return {
        "repo": str(repo.resolve()),
        "head": head,
        "tree": _run("rev-parse", "HEAD^{tree}"),
        "branch": _run("rev-parse", "--abbrev-ref", "HEAD"),
        "matches_pinned_product_sha": head == EXPECTED_PRODUCT_SHA,
    }


# ---------------------------------------------------------------------------
# Optional cad_service probe (export + mass-properties + document survival)
# ---------------------------------------------------------------------------

def probe_cad_service(
    repo: Path,
    pack_dir: Path,
    manifest: Mapping[str, Any],
    selected_readers: Sequence[str],
    probes: Mapping[str, Any],
) -> dict[str, Any]:
    cases_path = pack_dir / "cad_service_cases.json"
    if not cases_path.is_file():
        return {"status": "unavailable", "reason": f"Missing {cases_path}"}
    cases_raw = cases_path.read_bytes()
    cases = json.loads(cases_raw.decode("utf-8"))["cases"]

    inserted = str(repo.resolve()) not in sys.path
    if inserted:
        sys.path.insert(0, str(repo.resolve()))
    try:
        from fastapi.testclient import TestClient
        from cad_service import main as cad_main
        from cad_service.capability import get_capabilities
        from cad_service.documents import DocumentStore
    except Exception as exc:
        if inserted and str(repo.resolve()) in sys.path:
            sys.path.remove(str(repo.resolve()))
        return {
            "status": "unavailable",
            "reason": f"Cannot import cad_service / TestClient: {type(exc).__name__}: {exc}",
        }

    refs = _reference_specs(manifest)
    tols = manifest["tolerances"]
    caps = get_capabilities(refresh=True)
    results: dict[str, Any] = {
        "status": "executed",
        "cad_service_cases_sha256": _sha256_bytes(cases_raw),
        "kernel": getattr(cad_main, "KERNEL", None),
        "step_capable": bool(getattr(cad_main, "STEP_CAPABLE", False)),
        "capabilities": caps.get("capabilities", {}),
        "native_libraries": caps.get("native_libraries", {}),
        "cases": {},
        "mesh_native_step_refusal": {},
        "editable_document_survival": {},
        "ok": True,
    }

    with tempfile.TemporaryDirectory(prefix="szm-1024-docs-") as td:
        td_path = Path(td)
        prev_store = cad_main.DOCUMENT_STORE
        cad_main.DOCUMENT_STORE = DocumentStore(td_path)
        try:
            client = TestClient(cad_main.app)
            for name, ref_key in (("control", "plate_control"), ("drilled", "plate_drilled")):
                payload = cases[name]
                cap_r = client.post("/cad/export/capabilities", json={"spec": payload["spec"]})
                mp_r = client.post("/cad/mass-properties", json=payload)
                step_r = client.post("/cad/export", json={"spec": payload["spec"], "format": "step"})
                case_out: dict[str, Any] = {
                    "export_capabilities_status": cap_r.status_code,
                    "step_export_capability": cap_r.json().get("exports", {}).get("step") if cap_r.status_code == 200 else cap_r.text,
                    "mass_properties_status": mp_r.status_code,
                    "step_export_status": step_r.status_code,
                }
                if mp_r.status_code == 200:
                    mp = mp_r.json()
                    ref = refs[ref_key]
                    vtol = tols["exact_volume_mm3"] if mp.get("exact") else tols["tessellation_volume_mm3"]
                    v_ok, v_err, _ = _near(float(mp["volume_mm3"]), ref["volume_mm3"], vtol)
                    case_out["mass_properties"] = {
                        "exact": mp.get("exact"),
                        "geometry_representation": mp.get("geometry_representation"),
                        "measurement_method": mp.get("measurement_method"),
                        "volume_mm3": mp.get("volume_mm3"),
                        "expected_volume_mm3": ref["volume_mm3"],
                        "volume_error_mm3": v_err,
                        "volume_tolerance_mm3": vtol,
                        "volume_ok": v_ok,
                        "bounding_box_mm": mp.get("bounding_box_mm"),
                    }
                    if not v_ok:
                        results["ok"] = False
                else:
                    results["ok"] = False

                if not results["step_capable"]:
                    detail = step_r.json().get("detail", {}) if "application/json" in step_r.headers.get("content-type", "") else {}
                    refusal_ok = (
                        step_r.status_code == 501
                        and isinstance(detail, dict)
                        and detail.get("code") == "exact_kernel_unavailable"
                        and detail.get("capability") == "exact_step_export"
                    )
                    case_out["step_export"] = {
                        "outcome": "refused_as_expected_in_mesh_mode" if refusal_ok else "unexpected_response",
                        "ok": refusal_ok,
                        "detail_code": detail.get("code") if isinstance(detail, dict) else None,
                        "reason_code": detail.get("reason_code") if isinstance(detail, dict) else None,
                    }
                    if not refusal_ok:
                        results["ok"] = False
                else:
                    if step_r.status_code == 200 and step_r.content:
                        step_file = td_path / f"cad_service_{name}.step"
                        step_file.write_bytes(step_r.content)
                        readings = run_readers(step_file, selected_readers, probes)
                        evals = {
                            rn: evaluate_reader_result(rd, refs[ref_key], tols)
                            for rn, rd in readings.items()
                        }
                        all_ok = all(ev["ok"] for ev in evals.values())
                        case_out["step_export"] = {
                            "outcome": "exported_and_checked",
                            "ok": all_ok,
                            "bytes": len(step_r.content),
                            "sha256": _sha256_bytes(step_r.content),
                            "representation_header": step_r.headers.get("x-szm-geometry-representation"),
                            "kernel_header": step_r.headers.get("x-szm-kernel"),
                            "evaluations": evals,
                        }
                        if not all_ok:
                            results["ok"] = False
                    else:
                        case_out["step_export"] = {"outcome": "unexpected_failure", "ok": False, "body": step_r.text[:300]}
                        results["ok"] = False
                results["cases"][name] = case_out

            # Mesh-native standard part STEP export must return 501 regardless of OCP availability.
            rod_r = client.post("/cad/export", json={
                "spec": {"kind": "thread", "size": "M8", "length": 20},
                "format": "step",
            })
            rod_detail = rod_r.json().get("detail", {}) if rod_r.status_code == 501 else {}
            rod_ok = rod_r.status_code == 501 and rod_detail.get("reason_code") == "mesh_native_definition"
            results["mesh_native_step_refusal"] = {
                "status_code": rod_r.status_code,
                "reason_code": rod_detail.get("reason_code"),
                "ok": rod_ok,
            }
            if not rod_ok:
                results["ok"] = False

            # Editable document survival across STEP export (or 501 refusal) + route availability probe.
            create_r = client.post("/cad/documents", json={
                "name": "SZM-MET-002 drilled plate",
                "spec": cases["drilled"]["spec"],
            })
            if create_r.status_code == 201:
                doc = create_r.json()
                doc_file = td_path / f"{doc['id']}.json"
                before_bytes = doc_file.read_bytes()
                exp_r = client.post("/cad/export", json={
                    "spec": doc["spec"],
                    "format": "step",
                    "source_revision": str(doc["revision"]),
                })
                doc_exp_r = client.post(f"/cad/documents/{doc['id']}/export", json={"format": "step"})
                after_bytes = doc_file.read_bytes()
                reopened = client.get(f"/cad/documents/{doc['id']}").json()
                unchanged = (before_bytes == after_bytes) and (reopened == doc)
                results["editable_document_survival"] = {
                    "ok": unchanged,
                    "document_id": doc["id"],
                    "revision": doc["revision"],
                    "unit": doc.get("unit"),
                    "coordinate_frame": doc.get("coordinate_frame"),
                    "export_status": exp_r.status_code,
                    "document_export_route_status": doc_exp_r.status_code,
                    "document_export_route_note": (
                        "POST /cad/documents/{id}/export is not implemented on 86967f4b9 (6.001 gap)."
                        if doc_exp_r.status_code in (404, 405) else "route present"
                    ),
                    "before_sha256": _sha256_bytes(before_bytes),
                    "after_sha256": _sha256_bytes(after_bytes),
                    "bytes_identical": before_bytes == after_bytes,
                }
                if not unchanged:
                    results["ok"] = False
            else:
                results["editable_document_survival"] = {
                    "ok": False,
                    "create_status": create_r.status_code,
                    "body": create_r.text[:300],
                }
                results["ok"] = False
        finally:
            cad_main.DOCUMENT_STORE = prev_store
            if inserted and str(repo.resolve()) in sys.path:
                sys.path.remove(str(repo.resolve()))
    return results


# ---------------------------------------------------------------------------
# Full verification suite
# ---------------------------------------------------------------------------

def _compact_reading(rd: Mapping[str, Any]) -> dict[str, Any]:
    if not rd.get("ok"):
        return {
            "ok": False,
            "method": rd.get("method"),
            "error_code": rd.get("error_code"),
            "error": rd.get("error"),
        }
    return {
        "ok": True,
        "method": rd.get("method"),
        "declared_unit": rd.get("declared_unit"),
        "length_mm": rd.get("length_mm"),
        "width_mm": rd.get("width_mm"),
        "thickness_mm": rd.get("thickness_mm"),
        "bounds_mm": rd.get("bounds_mm"),
        "volume_mm3": rd.get("volume_mm3"),
        "holes": [
            {k: h.get(k) for k in ("diameter_mm", "radius_mm", "axial_span_mm", "through_hole", "center_mm", "max_radial_residual_mm") if k in h}
            for h in rd.get("holes", [])
        ],
        "topology": rd.get("topology"),
        "solid_count": rd.get("solid_count"),
        "total_triangles": rd.get("total_triangles"),
        "manifold_closed": rd.get("manifold_closed", rd.get("welded_manifold_closed")),
        "brep_valid": rd.get("brep_valid"),
        "warnings": rd.get("warnings", []),
    }


def run_suite(
    pack_dir: Path,
    selected_readers: Sequence[str],
    probes: Mapping[str, Any],
    *,
    repo: Path | None = None,
    write_fixtures_dir: Path | None = None,
    include_cad_service: bool = False,
    strict_reader_crashes: bool = False,
) -> dict[str, Any]:
    manifest, manifest_info = load_and_verify_manifest(pack_dir)
    refs = _reference_specs(manifest)
    tols = manifest["tolerances"]
    plate = manifest["plate"]
    L = float(plate["length_mm"])
    W = float(plate["width_mm"])
    T = float(plate["thickness_mm"])
    D = float(plate["hole_diameter_mm"])
    hx, hy = float(plate["hole_center_mm"][0]), float(plate["hole_center_mm"][1])
    z0 = float(plate["drilled_bounds_mm"][0][2])

    cube_text = (pack_dir / "cube_10mm.step").read_text(encoding="ascii")
    plate_ctrl_text = build_synthetic_plate_step(
        name="Plate_Control_100x60x6", length=L, width=W, thickness=T, z_min=z0, unit_kind="mm",
    )
    plate_drilled_text = build_synthetic_plate_step(
        name="Plate_Drilled_100x60x6_D9", length=L, width=W, thickness=T, z_min=z0,
        hole_diameter=D, hole_center_xy=(hx, hy), unit_kind="mm",
    )
    plate_drilled_inch_text = build_synthetic_plate_step(
        name="Plate_Drilled_Inch_Equiv", length=L / 25.4, width=W / 25.4, thickness=T / 25.4,
        z_min=z0 / 25.4, hole_diameter=D / 25.4, hole_center_xy=(hx / 25.4, hy / 25.4),
        unit_kind="inch",
    )
    cube_inch_corrupt_text = cube_text.replace(
        "#9 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );",
        "#9 = ( CONVERSION_BASED_UNIT('INCH',#202) LENGTH_UNIT() NAMED_UNIT(#201) );\n"
        "#201 = DIMENSIONAL_EXPONENTS(1.,0.,0.,0.,0.,0.,0.);\n"
        "#202 = LENGTH_MEASURE_WITH_UNIT(25.4,#203);\n"
        "#203 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );",
    )
    cube_unit_missing_text = cube_text.replace(
        "GLOBAL_UNIT_ASSIGNED_CONTEXT((#9,#10,#11))",
        "GLOBAL_UNIT_ASSIGNED_CONTEXT((#10,#11))",
    )
    cube_unit_ambiguous_text = cube_text.replace(
        "#9 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );",
        "#9 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );\n"
        "#201 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT($,.METRE.) );",
    ).replace(
        "GLOBAL_UNIT_ASSIGNED_CONTEXT((#9,#10,#11))",
        "GLOBAL_UNIT_ASSIGNED_CONTEXT((#9,#201,#10,#11))",
    )
    cube_unit_bad_factor_text = cube_text.replace(
        "#9 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );",
        "#9 = ( CONVERSION_BASED_UNIT('INCH',#202) LENGTH_UNIT() NAMED_UNIT(#201) );\n"
        "#201 = DIMENSIONAL_EXPONENTS(1.,0.,0.,0.,0.,0.,0.);\n"
        "#202 = LENGTH_MEASURE_WITH_UNIT(10.0,#203);\n"
        "#203 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );",
    )
    plate_wrong_hole_text = build_synthetic_plate_step(
        name="Plate_Drilled_WrongHole_D8", length=L, width=W, thickness=T, z_min=z0,
        hole_diameter=8.0, hole_center_xy=(hx, hy), unit_kind="mm",
    )
    plate_wrong_thick_text = build_synthetic_plate_step(
        name="Plate_Drilled_WrongThick_8", length=L, width=W, thickness=8.0, z_min=z0,
        hole_diameter=D, hole_center_xy=(hx, hy), unit_kind="mm",
    )
    # Minimal valid-header empty-DATA STEP (same pattern as stepImport.test.ts line 112).
    empty_data_text = (
        "ISO-10303-21;\nHEADER;\n"
        "FILE_DESCRIPTION(('empty'),'2;1');\n"
        "FILE_NAME('empty.step','2026-12-16T00:00:00',(''),(''),'','','');\n"
        "FILE_SCHEMA(('AUTOMOTIVE_DESIGN'));\n"
        "ENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"
    )

    @dataclass
    class CaseDef:
        case_id: str
        category: str
        provenance: str
        ref_key: str
        expected_pass: bool
        content: bytes
        expected_unit_override: str | None = None
        # For unit-missing / ambiguous / strict Part 21 defects where tolerant kernels (OCCT) may
        # silently substitute mm, note whether non-unit-exposing readers are informational only.
        strict_readers_only: bool = False
        description: str = ""

    cases: list[CaseDef] = [
        # --- Passing controls ---
        CaseDef(
            "cube_10mm_control", "control", "committed_metrology_fixture", "cube", True,
            (pack_dir / "cube_10mm.step").read_bytes(),
            description="Accepted SZM-MET-002-v1 cube_10mm.step (10x10x10 mm, 1000 mm^3, mm).",
        ),
        CaseDef(
            "plate_control_synthetic", "control", "synthetic_from_manifest", "plate_control", True,
            plate_ctrl_text.encode("ascii"),
            description="Synthetic AP214 control plate from manifest.json (100x60x6 mm, 36000 mm^3, no hole).",
        ),
        CaseDef(
            "plate_drilled_synthetic", "control", "synthetic_from_manifest", "plate_drilled", True,
            plate_drilled_text.encode("ascii"),
            description="Synthetic AP214 drilled plate from manifest.json (100x60x6 mm, D=9 mm through-hole, 35618.29649258884 mm^3).",
        ),
        CaseDef(
            "plate_drilled_inch_valid", "control_unit_conversion", "synthetic_from_manifest", "plate_drilled", True,
            plate_drilled_inch_text.encode("ascii"), expected_unit_override="inch",
            description="Synthetic AP214 drilled plate authored in INCH (coords / 25.4); physical size matches 100x60x6 mm, D=9 mm.",
        ),
        # --- Length-unit corruptions (expected FAIL) ---
        CaseDef(
            "cube_unit_corrupt_metre", "unit_corruption", "mutated_committed_fixture", "cube", False,
            cube_text.replace("SI_UNIT(.MILLI.,.METRE.)", "SI_UNIT($,.METRE.)").encode("ascii"),
            description="Relabel cube_10mm.step SI_UNIT(.MILLI.,.METRE.) -> SI_UNIT($,.METRE.) without scaling coords (1000x).",
        ),
        CaseDef(
            "cube_unit_corrupt_inch", "unit_corruption", "mutated_committed_fixture", "cube", False,
            cube_inch_corrupt_text.encode("ascii"),
            description="Relabel cube_10mm.step to INCH (25.4 mm) without scaling coords (25.4x).",
        ),
        CaseDef(
            "plate_unit_corrupt_metre", "unit_corruption", "mutated_synthetic_fixture", "plate_drilled", False,
            plate_drilled_text.replace("SI_UNIT(.MILLI.,.METRE.)", "SI_UNIT($,.METRE.)").encode("ascii"),
            description="Relabel drilled plate mm -> m without scaling coords (100000x60000x6000 mm, D=9000 mm).",
        ),
        CaseDef(
            "plate_unit_corrupt_cm", "unit_corruption", "mutated_synthetic_fixture", "plate_drilled", False,
            plate_drilled_text.replace("SI_UNIT(.MILLI.,.METRE.)", "SI_UNIT(.CENTI.,.METRE.)").encode("ascii"),
            description="Relabel drilled plate mm -> cm without scaling coords (1000x600x60 mm, D=90 mm).",
        ),
        CaseDef(
            "cube_unit_corrupt_bad_inch_factor", "unit_corruption", "mutated_committed_fixture", "cube", False,
            cube_unit_bad_factor_text.encode("ascii"),
            description="CONVERSION_BASED_UNIT('INCH') with bogus 10.0 mm factor (measures 100 mm + emits factor mismatch warning).",
        ),
        CaseDef(
            "cube_unit_missing", "unit_corruption", "mutated_committed_fixture", "cube", False,
            cube_unit_missing_text.encode("ascii"), strict_readers_only=True,
            description="Remove LENGTH_UNIT #9 from GLOBAL_UNIT_ASSIGNED_CONTEXT. Strict Part 21 must fail closed; tolerant OCCT behavior is recorded.",
        ),
        CaseDef(
            "cube_unit_ambiguous", "unit_corruption", "mutated_committed_fixture", "cube", False,
            cube_unit_ambiguous_text.encode("ascii"), strict_readers_only=True,
            description="Attach both mm (#9) and m (#201) LENGTH_UNIT to one GLOBAL_UNIT_ASSIGNED_CONTEXT.",
        ),
        # --- Malformed STEP cases (expected FAIL) ---
        CaseDef(
            "malformed_empty_file", "malformed", "synthetic_malformed", "cube", False,
            b"", description="0-byte file.",
        ),
        CaseDef(
            "malformed_not_step_stl", "malformed", "synthetic_malformed", "cube", False,
            b"solid ascii\nendsolid ascii\n", description="ASCII STL text instead of ISO-10303-21.",
        ),
        CaseDef(
            "malformed_empty_data", "malformed", "synthetic_malformed", "cube", False,
            empty_data_text.encode("ascii"), description="Valid HEADER + empty DATA section (0 solids).",
        ),
        CaseDef(
            "malformed_truncated", "malformed", "mutated_committed_fixture", "cube", False,
            cube_text[: len(cube_text) // 2].encode("ascii"),
            description="cube_10mm.step truncated at byte midpoint (missing ENDSEC / END-ISO-10303-21).",
        ),
        CaseDef(
            "malformed_dangling_ref", "malformed", "mutated_committed_fixture", "cube", False,
            cube_text.replace("MANIFOLD_SOLID_BREP('',#147)", "MANIFOLD_SOLID_BREP('',#99999)").encode("ascii"),
            description="MANIFOLD_SOLID_BREP references nonexistent #99999.",
        ),
        CaseDef(
            "malformed_syntax_garbage", "malformed", "mutated_committed_fixture", "cube", False,
            cube_text.replace("#18 = CARTESIAN_POINT('',(10.,0.,0.));", "#18 = CARTESIAN_POINT('',(10.,@BROKEN);").encode("ascii"),
            description="Corrupted token and unclosed parenthesis inside #18 CARTESIAN_POINT.",
        ),
        CaseDef(
            "malformed_duplicate_id", "malformed", "mutated_committed_fixture", "cube", False,
            cube_text.replace("#18 = CARTESIAN_POINT('',(10.,0.,0.));", "#17 = CARTESIAN_POINT('',(10.,0.,0.));").encode("ascii"),
            description="Duplicate entity instance #17.",
        ),
        CaseDef(
            "malformed_nonfinite_coord", "malformed", "mutated_committed_fixture", "cube", False,
            cube_text.replace("#18 = CARTESIAN_POINT('',(10.,0.,0.));", "#18 = CARTESIAN_POINT('',(NaN,0.,0.));").encode("ascii"),
            description="Non-finite NaN coordinate in #18 CARTESIAN_POINT.",
        ),
        CaseDef(
            "malformed_cadexporter_stub", "malformed", "repo_stub_literal", "cube", False,
            CAD_EXPORTER_STUB_STEP.encode("ascii"),
            description="Literal output of src/CAD/CADImporter.cpp CADExporter::ExportToSTEP() (#20 MANIFOLD_SOLID_BREP -> AXIS2_PLACEMENT_3D #13, no shell/units).",
        ),
        # --- Wrong-geometry controls (expected FAIL) ---
        CaseDef(
            "plate_wrong_hole_8mm", "geometry_mismatch", "synthetic_mismatch", "plate_drilled", False,
            plate_wrong_hole_text.encode("ascii"),
            description="100x60x6 mm plate with D=8 mm hole checked against D=9 mm reference.",
        ),
        CaseDef(
            "plate_missing_hole", "geometry_mismatch", "synthetic_from_manifest", "plate_drilled", False,
            plate_ctrl_text.encode("ascii"),
            description="Undrilled 100x60x6 mm plate checked against drilled D=9 mm reference.",
        ),
        CaseDef(
            "plate_wrong_thickness_8mm", "geometry_mismatch", "synthetic_mismatch", "plate_drilled", False,
            plate_wrong_thick_text.encode("ascii"),
            description="100x60x8 mm drilled plate checked against 6 mm thickness reference.",
        ),
    ]

    active_readers = [r for r in selected_readers if probes[r]["status"] == "available"]
    case_reports: list[dict[str, Any]] = []
    all_crash_observations: list[dict[str, Any]] = []
    suite_ok = manifest_info["ok"]
    passed_cases = 0
    failed_cases = 0

    with tempfile.TemporaryDirectory(prefix="szm-1024-fixtures-") as td:
        work_dir = Path(td)
        if write_fixtures_dir is not None:
            write_fixtures_dir.mkdir(parents=True, exist_ok=True)
            for fname, text in (
                ("plate_control_100x60x6.step", plate_ctrl_text),
                ("plate_drilled_100x60x6_D9.step", plate_drilled_text),
                ("plate_drilled_inch_equiv.step", plate_drilled_inch_text),
            ):
                (write_fixtures_dir / fname).write_text(text, encoding="ascii")

        for c in cases:
            fpath = work_dir / f"{c.case_id}.step"
            fpath.write_bytes(c.content)
            readings = run_readers(fpath, active_readers, probes)
            evals: dict[str, Any] = {}
            reader_verdicts: dict[str, bool] = {}
            tolerant_observations: list[str] = []
            crash_observations: list[dict[str, Any]] = []
            infra_errors = {
                "node_error", "timeout", "invalid_reader_output",
                "unavailable", "io_error", "freecad_error", "ocp_error",
                "unexpected_parse_error",
            }
            for rn, rd in readings.items():
                ev = evaluate_reader_result(
                    rd, refs[c.ref_key], tols,
                    expected_unit_override=c.expected_unit_override,
                )
                evals[rn] = ev
                if not rd.get("ok") and rd.get("error_code") in infra_errors:
                    # Infrastructure errors must never count as a valid negative-test rejection.
                    reader_verdicts[rn] = False
                    continue
                if not rd.get("ok") and rd.get("error_code") == "reader_wasm_trap":
                    crash_observations.append({
                        "case_id": c.case_id,
                        "reader": rn,
                        "error_code": "reader_wasm_trap",
                        "error": rd.get("error"),
                    })
                    if strict_reader_crashes or c.expected_pass:
                        reader_verdicts[rn] = False
                    else:
                        # Reader rejected the malformed input (no bogus geometry returned),
                        # but threw an uncaught WASM exception instead of returning {success: false}.
                        reader_verdicts[rn] = True
                    continue
                if c.strict_readers_only and rn != "part21" and rd.get("ok"):
                    tolerant_observations.append(
                        f"{rn} silently returned ok=True (extents_mm={rd.get('extents_mm')}, "
                        f"volume_mm3={rd.get('volume_mm3')}) despite {c.case_id}"
                    )
                matched = (ev["ok"] is True) if c.expected_pass else (ev["ok"] is False)
                if c.strict_readers_only and rn != "part21" and not matched:
                    reader_verdicts[rn] = True
                else:
                    reader_verdicts[rn] = matched

            # Require every active reader to match (except tolerant-reader informational note above).
            case_ok = bool(reader_verdicts) and all(reader_verdicts.values())
            if case_ok:
                passed_cases += 1
            else:
                failed_cases += 1
                suite_ok = False

            all_crash_observations.extend(crash_observations)
            case_reports.append({
                "id": c.case_id,
                "category": c.category,
                "provenance": c.provenance,
                "description": c.description,
                "reference": c.ref_key,
                "bytes": len(c.content),
                "sha256": _sha256_bytes(c.content),
                "expected_valid": c.expected_pass,
                "case_ok": case_ok,
                "readings": {rn: _compact_reading(rd) for rn, rd in readings.items()},
                "evaluations": {
                    rn: {"ok": ev["ok"], "discrepancies": ev["discrepancies"]}
                    for rn, ev in evals.items()
                },
                "tolerant_reader_observations": tolerant_observations,
                "reader_crash_observations": crash_observations,
            })

    # Optional linearUnit='meter' cross-check on occt_js to prove unit parameter works.
    occt_meter_check: dict[str, Any] | None = None
    if "occt_js" in active_readers:
        rd_m = read_step_occt_js(
            pack_dir / "cube_10mm.step",
            Path(probes["occt_js"]["module_path"]),
            probes["occt_js"].get("version"),
            linear_unit="meter",
        )
        rb = rd_m.get("raw_bounds_in_requested_unit")
        m_ext = [rb[1][i] - rb[0][i] for i in range(3)] if rb else None
        m_ok = bool(rd_m.get("ok") and m_ext and all(abs(e - 0.01) <= 1e-6 for e in m_ext))
        occt_meter_check = {
            "ok": m_ok,
            "input": "cube_10mm.step",
            "linear_unit_requested": "meter",
            "expected_extents_m": [0.01, 0.01, 0.01],
            "measured_extents_m": m_ext,
        }
        if not m_ok:
            suite_ok = False

    cad_service_report: dict[str, Any] | None = None
    if include_cad_service:
        if repo is None:
            cad_service_report = {"status": "unavailable", "reason": "--cad-service requires --repo"}
        else:
            cad_service_report = probe_cad_service(repo, pack_dir, manifest, active_readers, probes)
            if cad_service_report["status"] == "executed" and not cad_service_report["ok"]:
                suite_ok = False

    unavailable = [
        {"check": f"reader:{r}", "reason": probes[r].get("reason")}
        for r in ALL_READERS if probes[r]["status"] != "available"
    ]
    if include_cad_service and cad_service_report is not None:
        if cad_service_report["status"] != "executed":
            unavailable.append({"check": "cad_service", "reason": cad_service_report.get("reason")})
        elif not cad_service_report.get("step_capable"):
            unavailable.append({
                "check": "cad_service:exact_step_export",
                "reason": "STEP_CAPABLE=false (exact OpenCascade/OCP runtime unavailable; libGL.so.1 missing or cadquery not installed)",
            })
    else:
        unavailable.append({"check": "cad_service", "reason": "not requested (pass --cad-service --repo <path>)"})

    return {
        "job": "1.024",
        "mode": "suite",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pinned_product_sha": EXPECTED_PRODUCT_SHA,
        "git": _git_info(repo) if repo is not None else None,
        "manifest": manifest_info,
        "tolerances": tols,
        "reader_probes": probes,
        "active_readers": active_readers,
        "unavailable_checks": unavailable,
        "complete_coverage": len(unavailable) == 0,
        "certification": "not_certified (isolated verification harness only)",
        "reader_crash_observations": all_crash_observations,
        "summary": {
            "total_cases": len(cases),
            "passed_cases": passed_cases,
            "failed_cases": failed_cases,
            "reader_crash_count": len(all_crash_observations),
            "tolerant_reader_observation_count": sum(len(c["tolerant_reader_observations"]) for c in case_reports),
            "strict_reader_crashes": strict_reader_crashes,
            "ok": suite_ok,
        },
        "occt_js_meter_crosscheck": occt_meter_check,
        "cad_service": cad_service_report,
        "cases": case_reports,
        "ok": suite_ok,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _resolve_pack_dir(args: argparse.Namespace) -> Path:
    if args.pack_dir is not None:
        return args.pack_dir
    if args.repo is not None:
        return args.repo / "tests" / "fixtures" / "metrology"
    return Path.cwd() / "tests" / "fixtures" / "metrology"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="SZM Forge 1.024 independent STEP exchange checker.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--suite", action="store_true", help="Run full metrology + corruption + malformed suite (default).")
    mode.add_argument("--inspect", type=Path, metavar="FILE.step", help="Inspect one STEP file with all available readers.")
    mode.add_argument("--check", type=Path, metavar="FILE.step", help="Check one STEP file against a reference spec.")
    parser.add_argument("--expect", choices=("cube", "plate_control", "plate_drilled"),
                        help="Reference spec for --check.")
    parser.add_argument("--expect-unit", help="Override expected declared length unit for --check (e.g. inch).")
    parser.add_argument("--ignore-position", action="store_true",
                        help="In --check, compare extents/volume/hole diameter without requiring exact origin alignment.")
    parser.add_argument("--repo", type=Path, help="Product worktree root (e.g. checkout of 86967f4b9).")
    parser.add_argument("--pack-dir", type=Path, help="Path to tests/fixtures/metrology directory.")
    parser.add_argument("--occt-js-dir", type=Path, help="Path to occt-import-js package (or prefix containing node_modules).")
    parser.add_argument("--readers", default=",".join(ALL_READERS),
                        help=f"Comma-separated readers from {ALL_READERS} (default: all).")
    parser.add_argument("--require-reader", action="append", choices=ALL_READERS, default=[],
                        help="Fail with exit 2 if this reader is unavailable (repeatable).")
    parser.add_argument("--cad-service", action="store_true",
                        help="In --suite, also exercise cad_service HTTP routes in-process (requires --repo and cad_service deps).")
    parser.add_argument("--strict-reader-crashes", action="store_true",
                        help="In --suite, fail a negative case if a reader throws a WASM/runtime trap instead of returning {success: false}.")
    parser.add_argument("--write-fixtures", type=Path, metavar="DIR",
                        help="Optionally write the deterministic synthetic AP214 plate fixtures into DIR.")
    parser.add_argument("--json", type=Path, metavar="OUT.json", help="Also write report JSON to OUT.json.")
    parser.add_argument("--quiet", action="store_true", help="Print only compact summary to stdout (use with --json).")
    args = parser.parse_args(argv)

    selected = [r.strip() for r in args.readers.split(",") if r.strip()]
    unknown = [r for r in selected if r not in ALL_READERS]
    if unknown:
        print(f"Unknown reader(s): {unknown}; choose from {ALL_READERS}", file=sys.stderr)
        return 2

    if args.check is not None and not args.expect:
        print("--check requires --expect {cube,plate_control,plate_drilled}", file=sys.stderr)
        return 2

    probes = probe_all_readers(args.occt_js_dir, args.repo)
    missing_required = [r for r in args.require_reader if probes[r]["status"] != "available"]
    if missing_required:
        err_report = {
            "ok": False,
            "error_code": "required_reader_unavailable",
            "missing_required_readers": {r: probes[r] for r in missing_required},
        }
        print(json.dumps(_safe_json(err_report), indent=2, allow_nan=False))
        return 2

    active = [r for r in selected if probes[r]["status"] == "available"]
    if not active:
        print("No requested STEP readers are available.", file=sys.stderr)
        return 2

    try:
        if args.inspect is not None:
            target = args.inspect
            if not target.is_file():
                print(f"File not found: {target}", file=sys.stderr)
                return 2
            readings = run_readers(target, active, probes)
            ok = all(rd.get("ok") for rd in readings.values())
            report: dict[str, Any] = {
                "job": "1.024",
                "mode": "inspect",
                "file": str(target),
                "bytes": target.stat().st_size,
                "sha256": _sha256_bytes(target.read_bytes()),
                "active_readers": active,
                "unavailable_readers": {r: probes[r] for r in selected if probes[r]["status"] != "available"},
                "readings": readings,
                "ok": ok,
            }
            exit_code = 0 if ok else 2
        elif args.check is not None:
            target = args.check
            if not target.is_file():
                print(f"File not found: {target}", file=sys.stderr)
                return 2
            pack_dir = _resolve_pack_dir(args)
            if (pack_dir / "manifest.json").is_file():
                manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
                ref_source = str(pack_dir / "manifest.json")
            else:
                manifest = BUILTIN_SZM_MET_002
                ref_source = "builtin_SZM-MET-002-v1_reference"
            spec = _reference_specs(manifest)[args.expect]
            readings = run_readers(target, active, probes)
            evals = {
                rn: evaluate_reader_result(
                    rd, spec, manifest["tolerances"],
                    expected_unit_override=args.expect_unit,
                    check_position=not args.ignore_position,
                )
                for rn, rd in readings.items()
            }
            any_parse_fail = any(not rd.get("ok") for rd in readings.values())
            ok = all(ev["ok"] for ev in evals.values())
            report = {
                "job": "1.024",
                "mode": "check",
                "file": str(target),
                "bytes": target.stat().st_size,
                "sha256": _sha256_bytes(target.read_bytes()),
                "expected": args.expect,
                "reference_source": ref_source,
                "active_readers": active,
                "unavailable_readers": {r: probes[r] for r in selected if probes[r]["status"] != "available"},
                "readings": {rn: _compact_reading(rd) for rn, rd in readings.items()},
                "evaluations": evals,
                "ok": ok,
            }
            exit_code = 0 if ok else (2 if any_parse_fail else 1)
        else:
            pack_dir = _resolve_pack_dir(args)
            report = run_suite(
                pack_dir, selected, probes,
                repo=args.repo,
                write_fixtures_dir=args.write_fixtures,
                include_cad_service=args.cad_service,
                strict_reader_crashes=args.strict_reader_crashes,
            )
            exit_code = 0 if report["ok"] else 1
    except FileNotFoundError as exc:
        print(json.dumps({"ok": False, "error_code": "missing_input", "error": str(exc)}, indent=2))
        return 2

    text = json.dumps(_safe_json(report), indent=2, allow_nan=False) + "\n"
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding="utf-8")
    if args.quiet and report.get("mode") == "suite":
        print(json.dumps(_safe_json({
            "ok": report["ok"],
            "summary": report["summary"],
            "active_readers": report["active_readers"],
            "unavailable_checks": report["unavailable_checks"],
            "complete_coverage": report["complete_coverage"],
        }), indent=2, allow_nan=False))
    else:
        print(text, end="")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
