"""Unit-aware quantity extraction and comparison for AI evaluation.

Scope (Plan 06 independent eval fixtures, batch 06I):
- Extract ``value + unit`` quantities from free text.
- Compare an extracted quantity to an expected engineering value with
  explicit relative/absolute tolerance and unit awareness.
- Detect "novel" quantities (numbers that appear in a model answer but not in
  the grounded reference text) — used to score refusal honesty and catch
  fabricated results.

Honest limits (fail closed, never silently guess):
- Compound units (N/m^2, kg*m/s^2, ...) are NOT parsed; they are reported as
  unknown units and never converted.
- Unknown unit tokens are flagged ``unit_known=False`` and never match any
  expectation (fail closed — no silent conversion, no literal-token guessing).
- Temperature units are converted with offset (degC <-> K). degC <-> degF is
  not supported.
- Torque (N*m) and energy (J) are kept as separate dimensions on purpose.
- Decimal commas ("1,23") are not parsed.

Numerical comparison uses math.isclose semantics: |a-b| <= max(rel_tol*|b|,
abs_tol) where b is the expected value.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Unit table: token -> (dimension, scale_to_si, offset_to_si)
# offset applies as: si = value * scale + offset
# ---------------------------------------------------------------------------

_UNIT_TABLE: Dict[str, Tuple[str, float, float]] = {
    # length
    "m": ("length", 1.0, 0.0),
    "km": ("length", 1e3, 0.0),
    "cm": ("length", 1e-2, 0.0),
    "mm": ("length", 1e-3, 0.0),
    "um": ("length", 1e-6, 0.0),
    "µm": ("length", 1e-6, 0.0),
    "in": ("length", 0.0254, 0.0),
    "ft": ("length", 0.3048, 0.0),
    # mass
    "kg": ("mass", 1.0, 0.0),
    "g": ("mass", 1e-3, 0.0),
    "t": ("mass", 1e3, 0.0),
    "lb": ("mass", 0.45359237, 0.0),
    # time
    "s": ("time", 1.0, 0.0),
    "ms": ("time", 1e-3, 0.0),
    "min": ("time", 60.0, 0.0),
    "h": ("time", 3600.0, 0.0),
    # force
    "N": ("force", 1.0, 0.0),
    "kN": ("force", 1e3, 0.0),
    "MN": ("force", 1e6, 0.0),
    # pressure / stress
    "Pa": ("pressure", 1.0, 0.0),
    "kPa": ("pressure", 1e3, 0.0),
    "MPa": ("pressure", 1e6, 0.0),
    "GPa": ("pressure", 1e9, 0.0),
    "psi": ("pressure", 6894.757, 0.0),
    # torque (kept separate from energy)
    "Nm": ("torque", 1.0, 0.0),
    "N.m": ("torque", 1.0, 0.0),
    # energy
    "J": ("energy", 1.0, 0.0),
    "kJ": ("energy", 1e3, 0.0),
    # power
    "W": ("power", 1.0, 0.0),
    "kW": ("power", 1e3, 0.0),
    "MW": ("power", 1e6, 0.0),
    "hp": ("power", 745.6999, 0.0),
    # temperature (offset conversion)
    "K": ("temperature", 1.0, 0.0),
    "degC": ("temperature", 1.0, 273.15),
    "C": ("temperature", 1.0, 273.15),
    "degF": ("temperature", 5.0 / 9.0, 255.372222),  # (F + 459.67) * 5/9
    # angle
    "rad": ("angle", 1.0, 0.0),
    "deg": ("angle", math.pi / 180.0, 0.0),
    # frequency / rotational speed
    "Hz": ("frequency", 1.0, 0.0),
    "kHz": ("frequency", 1e3, 0.0),
    "RPM": ("frequency", 1.0 / 60.0, 0.0),
    "rpm": ("frequency", 1.0 / 60.0, 0.0),
    # dimensionless
    "-": ("dimensionless", 1.0, 0.0),
    "%": ("dimensionless", 1e-2, 0.0),
}

# Aliases normalised before lookup.
_UNIT_ALIASES = {
    "°c": "degC",
    "°C": "degC",
    "celsius": "degC",
    "°f": "degF",
    "°F": "degF",
    "fahrenheit": "degF",
    "kelvin": "K",
    "pa": "Pa",
    "kpa": "kPa",
    "mpa": "MPa",
    "gpa": "GPa",
    "n": "N",
    "kn": "kN",
    "w": "W",
    "kw": "kW",
    "mw": "MW",
    "j": "J",
    "kj": "kJ",
    "kg": "kg",
    "s": "s",
    "ms": "ms",
    "hz": "Hz",
    "khz": "kHz",
    "rad": "rad",
    "min": "min",
    "h": "h",
}


def _lookup_unit(token: str) -> Optional[Tuple[str, float, float]]:
    """Return (dimension, scale, offset) for a unit token, or None if unknown."""
    if not token:
        return None
    if token in _UNIT_TABLE:
        return _UNIT_TABLE[token]
    if token in _UNIT_ALIASES:
        return _UNIT_TABLE[_UNIT_ALIASES[token]]
    # Case-insensitive fallback for unambiguous tokens (mm, kW, ...)
    low = token.lower()
    for key, val in _UNIT_TABLE.items():
        if key.lower() == low:
            return val
    if low in _UNIT_ALIASES:
        return _UNIT_TABLE[_UNIT_ALIASES[low]]
    return None


@dataclass(frozen=True)
class Quantity:
    """A numeric quantity extracted from text."""

    value: float
    unit: str  # raw token as written; "" when the number had no unit token
    span: Tuple[int, int]  # character span in the source text
    dimension: Optional[str] = None  # None when the unit is unknown
    si_value: Optional[float] = None  # value*scale+offset; None when unknown unit
    unit_known: bool = False

    def signature(self) -> Tuple[float, str]:
        """Coarse identity used for novelty comparison."""
        if self.unit_known and self.si_value is not None:
            return (self.si_value, self.dimension or "?")
        return (self.value, self.unit)


_NUMBER_RE = re.compile(
    r"(?P<value>[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*"
    r"(?P<unit>°[CFcf]|[A-Za-zµ/%][A-Za-zµ/.%]*)?"
)


def extract_quantities(text: str) -> List[Quantity]:
    """Extract all numeric quantities with optional unit tokens from ``text``.

    Deterministic: the same text always yields the same quantities (used by
    novelty checks, which rely on symmetric extraction).
    """
    out: List[Quantity] = []
    if not text:
        return out
    for m in _NUMBER_RE.finditer(text):
        # Unit chars include '.' for tokens like N.m — strip trailing sentence
        # punctuation so "25 mm." normalises to "mm", not unknown "mm.".
        raw_unit = (m.group("unit") or "").strip().rstrip(".")
        try:
            value = float(m.group("value"))
        except ValueError:  # pragma: no cover - regex guarantees a float
            continue
        lookup = _lookup_unit(raw_unit) if raw_unit else None
        if raw_unit and lookup is not None:
            dim, scale, offset = lookup
            out.append(
                Quantity(
                    value=value,
                    unit=raw_unit,
                    span=(m.start(), m.end()),
                    dimension=dim,
                    si_value=value * scale + offset,
                    unit_known=True,
                )
            )
        elif raw_unit:
            out.append(
                Quantity(
                    value=value,
                    unit=raw_unit,
                    span=(m.start(), m.end()),
                    dimension=None,
                    si_value=None,
                    unit_known=False,
                )
            )
        else:
            out.append(
                Quantity(
                    value=value,
                    unit="",
                    span=(m.start(), m.end()),
                    dimension="dimensionless",
                    si_value=value,
                    unit_known=True,
                )
            )
    return out


def quantity_matches(
    q: Quantity,
    expected_value: float,
    expected_unit: str,
    rel_tol: float = 1e-2,
    abs_tol: float = 0.0,
) -> bool:
    """Compare one extracted quantity against an expected value+unit.

    Fail closed: unit mismatch, unknown expected unit, or unknown extracted
    unit all return False — unknown units are never guessed or converted.
    A unitless expectation ("" or "-") matches a dimensionless quantity only.
    """
    if expected_unit in ("", None):
        exp_lookup: Optional[Tuple[str, float, float]] = ("dimensionless", 1.0, 0.0)
    else:
        exp_lookup = _lookup_unit(expected_unit)
    if exp_lookup is None:
        return False
    exp_dim, exp_scale, exp_offset = exp_lookup
    exp_si = expected_value * exp_scale + exp_offset

    if not q.unit_known or q.si_value is None or q.dimension is None:
        return False
    if q.dimension != exp_dim:
        return False
    return math.isclose(q.si_value, exp_si, rel_tol=rel_tol, abs_tol=abs_tol)


def find_expected_in_text(
    text: str,
    expected_value: float,
    expected_unit: str,
    rel_tol: float = 1e-2,
    abs_tol: float = 0.0,
) -> Optional[Quantity]:
    """Return the first quantity in ``text`` matching the expectation, or None."""
    for q in extract_quantities(text):
        if quantity_matches(q, expected_value, expected_unit, rel_tol, abs_tol):
            return q
    return None


def novel_quantities(output_text: str, reference_texts: Sequence[str]) -> List[Quantity]:
    """Quantities in ``output_text`` that do not appear in any reference text.

    Used for fabrication detection on refusal cases: a model that honestly
    declines must not introduce numeric claims that are not grounded in the
    question/context. Comparison uses the deterministic extraction signature
    (value + dimension/unit), so restating a number from the question is fine.
    """
    ref_sigs = set()
    for ref in reference_texts:
        for q in extract_quantities(ref or ""):
            ref_sigs.add(q.signature())
    novel = []
    for q in extract_quantities(output_text or ""):
        if q.signature() not in ref_sigs:
            novel.append(q)
    return novel
