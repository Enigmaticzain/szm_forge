"""Explicit SI unit dimensions, conversions, and numeric validation (Plan 04 WP2).

Dimension vector order: (length m, mass kg, time s, temperature K, current A, angle rad).
Keeping `rad` explicit prevents silent mixing of cyclic frequency [Hz] and angular
velocity [rad/s]; `rpm` converts to `rad/s` via 2*pi/60 while `Hz` remains cycles/s.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Tuple, Union

from .errors import FailureCode, SolverError

Dimension = Tuple[int, int, int, int, int, int]

DIM_LESS: Dimension = (0, 0, 0, 0, 0, 0)


def _dim(m: int = 0, kg: int = 0, s: int = 0, K: int = 0, A: int = 0, rad: int = 0) -> Dimension:
    return (m, kg, s, K, A, rad)


DIMENSIONS: Dict[str, Dimension] = {
    "-": DIM_LESS,
    "1": DIM_LESS,
    "m": _dim(m=1),
    "m^2": _dim(m=2),
    "m^3": _dim(m=3),
    "m^4": _dim(m=4),
    "1/m": _dim(m=-1),
    "kg": _dim(kg=1),
    "s": _dim(s=1),
    "K": _dim(K=1),
    "A": _dim(A=1),
    "rad": _dim(rad=1),
    "m/s": _dim(m=1, s=-1),
    "m/s^2": _dim(m=1, s=-2),
    "rad/s": _dim(s=-1, rad=1),
    "rad/s^2": _dim(s=-2, rad=1),
    "Hz": _dim(s=-1),
    "N": _dim(m=1, kg=1, s=-2),
    "Pa": _dim(m=-1, kg=1, s=-2),
    "J": _dim(m=2, kg=1, s=-2),
    "J/kg": _dim(m=2, s=-2),
    "N*m": _dim(m=2, kg=1, s=-2),
    "W": _dim(m=2, kg=1, s=-3),
    "V": _dim(m=2, kg=1, s=-3, A=-1),
    "ohm": _dim(m=2, kg=1, s=-3, A=-2),
    "S": _dim(m=-2, kg=-1, s=3, A=2),
    "C": _dim(s=1, A=1),
    "F": _dim(m=-2, kg=-1, s=4, A=2),
    "H": _dim(m=2, kg=1, s=-2, A=-2),
    "kg/m^3": _dim(m=-3, kg=1),
    "Pa*s": _dim(m=-1, kg=1, s=-1),
    "m^2/s": _dim(m=2, s=-1),
    "m^3/s": _dim(m=3, s=-1),
    "W/(m*K)": _dim(m=1, kg=1, s=-3, K=-1),
    "W/(m^2*K)": _dim(kg=1, s=-3, K=-1),
    "W/(m^2)": _dim(kg=1, s=-3),
    "W/(m^2*K^4)": _dim(kg=1, s=-3, K=-4),
    "J/(kg*K)": _dim(m=2, s=-2, K=-1),
    "W/(m^3)": _dim(m=-1, kg=1, s=-3),
    "kg/(m*s^2)": _dim(m=-1, kg=1, s=-2),
    "N/m": _dim(kg=1, s=-2),
    "N*s/m": _dim(kg=1, s=-1),
    "kg*m^2": _dim(m=2, kg=1),
    "V/m": _dim(m=1, kg=1, s=-3, A=-1),
}


@dataclass(frozen=True)
class UnitDef:
    symbol: str
    si_unit: str
    scale: float
    offset: float = 0.0  # SI = value * scale + offset (only for absolute temperature)
    delta_only: bool = False


# Canonical SI units map to themselves with scale 1.
UNITS: Dict[str, UnitDef] = {}
for _sym in DIMENSIONS:
    if _sym != "1":
        UNITS[_sym] = UnitDef(_sym, "-" if _sym == "-" else _sym, 1.0)
UNITS["1"] = UNITS["-"]


def _register(symbol: str, si_unit: str, scale: float, *, offset: float = 0.0, delta_only: bool = False) -> None:
    if si_unit not in DIMENSIONS:
        raise KeyError(f"Unknown SI target unit {si_unit}")
    UNITS[symbol] = UnitDef(symbol, "-" if si_unit == "1" else si_unit, float(scale), float(offset), delta_only)


# Length
_register("mm", "m", 1e-3)
_register("cm", "m", 1e-2)
_register("um", "m", 1e-6)
_register("in", "m", 0.0254)
_register("ft", "m", 0.3048)
# Area / volume / inertia
_register("mm^2", "m^2", 1e-6)
_register("cm^2", "m^2", 1e-4)
_register("mm^4", "m^4", 1e-12)
_register("cm^4", "m^4", 1e-8)
_register("L", "m^3", 1e-3)
_register("mL", "m^3", 1e-6)
# Mass / density
_register("g", "kg", 1e-3)
_register("t", "kg", 1e3)
_register("g/cm^3", "kg/m^3", 1e3)
# Time / frequency / rotational speed
_register("ms", "s", 1e-3)
_register("min", "s", 60.0)
_register("h", "s", 3600.0)
_register("kHz", "Hz", 1e3)
_register("MHz", "Hz", 1e6)
_register("rpm", "rad/s", 2.0 * math.pi / 60.0)
# Angle
_register("deg", "rad", math.pi / 180.0)
# Force / stiffness / damping / torque / energy
_register("kN", "N", 1e3)
_register("MN", "N", 1e6)
_register("N/mm", "N/m", 1e3)
_register("kN/m", "N/m", 1e3)
_register("mN*m", "N*m", 1e-3)
_register("kN*m", "N*m", 1e3)
_register("kJ", "J", 1e3)
_register("MJ", "J", 1e6)
_register("Wh", "J", 3600.0)
# Power
_register("mW", "W", 1e-3)
_register("kW", "W", 1e3)
_register("MW", "W", 1e6)
_register("W/mm^2", "W/(m^2)", 1e6)
_register("W/cm^3", "W/(m^3)", 1e6)
# Pressure / stress / modulus
_register("kPa", "Pa", 1e3)
_register("MPa", "Pa", 1e6)
_register("GPa", "Pa", 1e9)
_register("bar", "Pa", 1e5)
_register("mbar", "Pa", 1e2)
_register("atm", "Pa", 101325.0)
_register("psi", "Pa", 6894.757293168)
# Electrical
_register("mV", "V", 1e-3)
_register("kV", "V", 1e3)
_register("mA", "A", 1e-3)
_register("uA", "A", 1e-6)
_register("kohm", "ohm", 1e3)
_register("Mohm", "ohm", 1e6)
_register("mS", "S", 1e-3)
_register("uF", "F", 1e-6)
_register("nF", "F", 1e-9)
_register("pF", "F", 1e-12)
_register("mF", "F", 1e-3)
_register("mH", "H", 1e-3)
_register("uH", "H", 1e-6)
# Temperature (affine absolute vs linear difference)
_register("degC", "K", 1.0, offset=273.15)
_register("degC_delta", "K", 1.0, delta_only=True)
# Flow & viscosity
_register("L/min", "m^3/s", 1e-3 / 60.0)
_register("L/s", "m^3/s", 1e-3)
_register("m^3/h", "m^3/s", 1.0 / 3600.0)
_register("cP", "Pa*s", 1e-3)
_register("mPa*s", "Pa*s", 1e-3)
_register("cSt", "m^2/s", 1e-6)


def get_unit(symbol: str) -> UnitDef:
    if not isinstance(symbol, str) or symbol not in UNITS:
        raise SolverError(
            FailureCode.UNITS_MISMATCH,
            f"Unknown unit {symbol!r}; explicit registered unit required",
            details={"unit": symbol},
        )
    return UNITS[symbol]


def dimension_of(symbol: str) -> Dimension:
    return DIMENSIONS[get_unit(symbol).si_unit]


def canonical_si_unit(symbol: str) -> str:
    return get_unit(symbol).si_unit


def convert_value(value: float, from_unit: str, to_unit: str, *, field: Optional[str] = None) -> float:
    """Convert a finite scalar between dimensionally compatible units."""
    x = require_finite(value, field or "value")
    src = get_unit(from_unit)
    dst = get_unit(to_unit)
    if DIMENSIONS[src.si_unit] != DIMENSIONS[dst.si_unit]:
        raise SolverError(
            FailureCode.UNITS_MISMATCH,
            f"Cannot convert {from_unit!r} to {to_unit!r}: incompatible dimensions",
            field=field,
            details={"from_unit": from_unit, "to_unit": to_unit},
        )
    if (src.delta_only and dst.offset != 0.0) or (dst.delta_only and src.offset != 0.0):
        raise SolverError(
            FailureCode.UNITS_MISMATCH,
            f"Cannot implicitly convert between affine absolute temperature and temperature difference ({from_unit!r} -> {to_unit!r})",
            field=field,
        )
    si_value = x * src.scale + src.offset
    if dst.offset != 0.0:
        return (si_value - dst.offset) / dst.scale
    return si_value / dst.scale


def to_si(value: Union[float, int, "Quantity", Mapping[str, Any]], target_unit: str, *, field: Optional[str] = None) -> float:
    """Normalize a raw SI number, Quantity, or {value, unit} mapping to SI `target_unit`.

    Raw numbers are accepted strictly as already-SI values at the solver boundary.
    """
    dst = get_unit(target_unit)
    if isinstance(value, Quantity):
        return convert_value(value.value, value.unit, target_unit, field=field)
    if isinstance(value, Mapping):
        if "value" not in value or "unit" not in value:
            raise SolverError(
                FailureCode.INVALID_INPUT,
                "Unit-bearing mapping must contain 'value' and 'unit'",
                field=field,
            )
        extra = set(value.keys()) - {"value", "unit"}
        if extra:
            raise SolverError(
                FailureCode.INVALID_INPUT,
                f"Unexpected keys in quantity mapping: {sorted(extra)}",
                field=field,
            )
        return convert_value(value["value"], value["unit"], target_unit, field=field)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SolverError(
            FailureCode.INVALID_INPUT,
            f"Expected finite number in SI unit {target_unit!r}, got {type(value).__name__}",
            field=field,
        )
    # Plain numbers at a FieldSpec boundary are interpreted in the declared target unit.
    return convert_value(float(value), target_unit, dst.si_unit, field=field)


@dataclass(frozen=True)
class Quantity:
    """Explicit unit-bearing scalar for typed API/UI boundaries."""

    value: float
    unit: str

    def __post_init__(self) -> None:
        require_finite(self.value, "quantity.value")
        get_unit(self.unit)
        if get_unit(self.unit).offset != 0.0 and self.unit == "K" and self.value < 0.0:
            raise SolverError(FailureCode.OUT_OF_RANGE, "Absolute temperature cannot be below 0 K", field="quantity.value")

    def to(self, target_unit: str) -> "Quantity":
        return Quantity(convert_value(self.value, self.unit, target_unit), target_unit)

    def to_si(self) -> "Quantity":
        u = get_unit(self.unit)
        return Quantity(self.value * u.scale + u.offset, u.si_unit)

    def to_dict(self) -> Dict[str, Any]:
        return {"value": self.value, "unit": self.unit}

    def __mul__(self, scalar: Union[int, float]) -> "Quantity":
        if isinstance(scalar, bool) or not isinstance(scalar, (int, float)):
            return NotImplemented
        return Quantity(self.value * scalar, self.unit)

    __rmul__ = __mul__


def require_finite(value: Any, field: str = "value") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SolverError(FailureCode.INVALID_INPUT, f"{field} must be a real number", field=field)
    x = float(value)
    if not math.isfinite(x):
        raise SolverError(FailureCode.INVALID_INPUT, f"{field} must be finite (got {x!r})", field=field)
    return x


def require_int(value: Any, field: str, *, min_value: Optional[int] = None, max_value: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        else:
            raise SolverError(FailureCode.INVALID_INPUT, f"{field} must be an integer", field=field)
    if min_value is not None and value < min_value:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"{field} must be >= {min_value} (got {value})",
            field=field,
            details={"min": min_value, "actual": value},
        )
    if max_value is not None and value > max_value:
        raise SolverError(
            FailureCode.OUT_OF_RANGE,
            f"{field} must be <= {max_value} (got {value})",
            field=field,
            details={"max": max_value, "actual": value},
        )
    return value


def check_bounds(
    value: float,
    field: str,
    *,
    min_value: Optional[float] = None,
    max_value: Optional[float] = None,
    exclusive_min: bool = False,
    exclusive_max: bool = False,
) -> float:
    x = require_finite(value, field)
    if min_value is not None:
        if (exclusive_min and x <= min_value) or (not exclusive_min and x < min_value):
            op = ">" if exclusive_min else ">="
            raise SolverError(
                FailureCode.OUT_OF_RANGE,
                f"{field} must be {op} {min_value} (got {x})",
                field=field,
                details={"bound": min_value, "exclusive": exclusive_min, "actual": x},
            )
    if max_value is not None:
        if (exclusive_max and x >= max_value) or (not exclusive_max and x > max_value):
            op = "<" if exclusive_max else "<="
            raise SolverError(
                FailureCode.OUT_OF_RANGE,
                f"{field} must be {op} {max_value} (got {x})",
                field=field,
                details={"bound": max_value, "exclusive": exclusive_max, "actual": x},
            )
    return x
