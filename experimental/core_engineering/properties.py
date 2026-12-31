"""Optional scalar properties for the project envelope. Values stay in authored units."""
from ai_service.solvers.errors import SolverError
from ai_service.solvers.units import dimension_of
from .geometry import convert, finite


# Canonical conversion targets preserve distinctions beyond dimension vectors.
UNITS = {
    "length": "m", "area": "m^2", "volume": "m^3", "angle": "rad", "mass": "kg",
    "density": "kg/m^3", "force": "N", "torque": "N*m", "energy": "J", "power": "W",
    "temperature": "K", "temperatureDelta": "degC_delta", "pressure": "Pa",
    "velocity": "m/s", "acceleration": "m/s^2", "angularVelocity": "rad/s",
    "frequency": "Hz", "duration": "s", "current": "A", "voltage": "V",
    "resistance": "ohm", "conductance": "S", "thermalConductivity": "W/(m*K)",
    "specificHeat": "J/(kg*K)", "youngModulus": "Pa", "poissonRatio": "-",
    "yieldStrength": "Pa", "fatigueStrength": "Pa", "roughness": "m",
}
_POSITIVE = {"density", "youngModulus", "yieldStrength", "fatigueStrength",
             "thermalConductivity", "specificHeat"}
_REQUIRED = {"id", "kind", "unit", "value", "status", "source", "sourceRevision",
             "revision", "verification"}
_TEXT = {"frame", "environment", "method", "reason", "evidence"}
_OPTIONAL = _TEXT | {"precision", "uncertainty", "tolerance", "temperatureRangeK",
                     "validRange", "material", "confidence", "sampleTimeMs"}
_MATERIAL_REFS = {"grade", "composition", "process", "heatTreatment", "surfaceTreatment",
                  "degradation", "surface"}


def _text(value):
    if type(value) is not str or not value.strip():
        raise ValueError("missing reference")


def _integer(value, minimum=1):
    if type(value) is not int or not minimum <= value < 2**53:
        raise ValueError("invalid integer")


def _range(bounds):
    if type(bounds) is not list or len(bounds) != 2 or finite(bounds[0]) > finite(bounds[1]):
        raise ValueError("expected inclusive [min, max] range")
    return bounds


def _validate(item):
    if type(item) is not dict or not _REQUIRED <= item.keys() or item.keys() - _REQUIRED - _OPTIONAL:
        raise ValueError("invalid property fields")
    for key in ("id", "kind", "unit", "source", "sourceRevision"):
        _text(item[key])
    for key in _TEXT & item.keys():
        _text(item[key])
    _integer(item["revision"])
    if "sampleTimeMs" in item:
        _integer(item["sampleTimeMs"], 0)
    if "confidence" in item and item["confidence"] not in ("low", "medium", "high"):
        raise ValueError("invalid confidence")
    for key in ("precision", "uncertainty", "tolerance"):
        if key in item and finite(item[key]) < 0:
            raise ValueError("negative precision, uncertainty or tolerance")
    if "temperatureRangeK" in item and _range(item["temperatureRangeK"])[0] < 0:
        raise ValueError("invalid absolute temperature range")

    kind, unit = item["kind"], item["unit"]
    if kind not in UNITS or dimension_of(unit) != dimension_of(UNITS[kind]):
        raise ValueError("unknown quantity or incompatible dimension")
    convert(0, unit, UNITS[kind])  # also reject equal dimensions with different meanings
    if kind in _POSITIVE | {"poissonRatio"} or "material" in item:
        mat = item.get("material")
        if type(mat) is not dict or mat.keys() - {"id", "revision"} - _MATERIAL_REFS:
            raise ValueError("invalid material reference")
        _text(mat.get("id"))
        _integer(mat.get("revision"))
        for key in _MATERIAL_REFS & mat.keys():
            _text(mat[key])

    status, verification = item["status"], item["verification"]
    if verification not in ("unverified", "verified", "rejected"):
        raise ValueError("unknown verification state")
    if verification == "verified" and "evidence" not in item:
        raise ValueError("missing verification evidence")
    if "validRange" in item:
        low, high = _range(item["validRange"])
        for bound in (low, high):
            convert(bound, unit, UNITS[kind])
    if status in ("unavailable", "invalid"):
        if item["value"] is not None or "reason" not in item or verification == "verified":
            raise ValueError("expected unavailable value and reason")
        return
    if status not in ("authored", "derived", "measured", "estimated", "historical"):
        raise ValueError("unknown property status")
    if status in ("derived", "measured", "estimated") and "method" not in item:
        raise ValueError("method required")
    value = convert(item["value"], unit, UNITS[kind])
    if "validRange" in item and not low <= item["value"] <= high:
        raise ValueError("outside declared valid range")
    if kind in _POSITIVE and value <= 0:
        raise ValueError("material property must be positive")
    if kind == "poissonRatio" and not -1 < value < 0.5:
        raise ValueError("unstable isotropic elastic model")
    if kind in ("mass", "area", "volume", "duration", "roughness") and value < 0:
        raise ValueError("negative magnitude")


def validate_property(item: dict) -> None:
    """Validate without changing or endorsing the record."""
    try:
        _validate(item)
    except (SolverError, OverflowError) as error:
        raise ValueError("unsupported unit or numerical overflow") from error


def property_si(item: dict, *, temperature_k=None, frame=None, environment=None) -> float:
    """Convert a current value. Verification policy and reference resolution belong to callers."""
    validate_property(item)
    if item["status"] in ("unavailable", "invalid", "historical") or item["verification"] == "rejected":
        raise ValueError("no usable current value")
    if ("frame" in item and item["frame"] != frame
            or "environment" in item and item["environment"] != environment):
        raise ValueError("frame or environment mismatch")
    if "temperatureRangeK" in item:
        low, high = item["temperatureRangeK"]
        if not low <= finite(temperature_k) <= high:
            raise ValueError("temperature outside valid range")
    return convert(item["value"], item["unit"], UNITS[item["kind"]])
