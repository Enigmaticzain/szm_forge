"""Typed solver descriptors, provenance, quality, field & tolerance contracts (Plan 04 WP2/WP4/WP9)."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import platform
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, IntEnum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from .errors import FailureCode, SolverError
from .units import canonical_si_unit, check_bounds, get_unit, require_finite, require_int, to_si

SOLVER_CONTRACT_VERSION = "1.0.0"
NON_CERTIFICATION_DISCLAIMER = (
    "Engineering calculation valid only for the stated assumptions and applicability range; "
    "passing validation tiers does not constitute safety or regulatory certification."
)


class ValidationTier(IntEnum):
    NONE = 0
    CONTRACT_UNIT = 1
    ANALYTICAL_BENCHMARK = 2
    REFERENCE_BENCHMARK = 3
    CONVERGENCE_ROBUSTNESS = 4
    INTEGRATION = 5
    UI_ACCEPTANCE = 6
    OPERATIONAL_PROFILE = 7


class SolverDomain(str, Enum):
    RIGID_BODY = "rigid_body"
    KINEMATICS = "kinematics"
    MECHANISM = "mechanism"
    LINEAR_STATICS = "linear_statics"
    MODAL = "modal"
    FATIGUE = "fatigue"
    NONLINEAR = "nonlinear"
    THERMAL = "thermal"
    FLUIDS = "fluids"
    ELECTRICAL = "electrical"
    COUPLED = "coupled"


class CapabilityStatus(str, Enum):
    AVAILABLE = "available"
    EXPERIMENTAL = "experimental"
    UNAVAILABLE = "unavailable"


class ResultValidity(str, Enum):
    CURRENT = "current"
    STALE = "stale"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256_snapshot(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


class CancellationToken:
    """Cooperative, thread-safe cancellation token checked inside solver loops."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._reason: str = "Cancelled by user"

    def cancel(self, reason: str = "Cancelled by user") -> None:
        with self._lock:
            if not self._event.is_set():
                self._reason = reason
            self._event.set()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    @property
    def reason(self) -> str:
        with self._lock:
            return self._reason

    def raise_if_cancelled(self) -> None:
        if self._event.is_set():
            raise SolverError(FailureCode.CANCELLED, self.reason)


class SolveContext:
    """Per-run cooperative cancellation + monotonic progress reporter."""

    def __init__(
        self,
        cancel_token: Optional[CancellationToken] = None,
        progress: Optional[Callable[[float, str], None]] = None,
    ) -> None:
        self.token = cancel_token
        self._progress = progress
        self._last_fraction = 0.0

    def update(self, fraction: float, stage: str = "") -> None:
        if self.token is not None:
            self.token.raise_if_cancelled()
        if math.isfinite(fraction):
            self._last_fraction = max(self._last_fraction, min(1.0, max(0.0, float(fraction))))
        if self._progress is not None:
            self._progress(self._last_fraction, stage)


@dataclass(frozen=True)
class FieldSpec:
    name: str
    unit: str = "-"  # registered unit symbol; normalized to canonical SI
    required: bool = True
    default: Any = None
    kind: str = "scalar"  # scalar | int | bool | str | object
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    exclusive_min: bool = False
    exclusive_max: bool = False
    choices: Optional[Tuple[str, ...]] = None
    description: str = ""

    def __post_init__(self) -> None:
        if self.kind in ("scalar", "object"):
            canonical_si_unit(self.unit)
        if self.kind not in {"scalar", "int", "bool", "str", "object"}:
            raise ValueError(f"Unsupported FieldSpec kind {self.kind!r}")

    @property
    def si_unit(self) -> str:
        return canonical_si_unit(self.unit) if self.kind in ("scalar", "object") else "-"

    def normalize(self, value: Any) -> Any:
        if self.kind == "scalar":
            x = to_si(value, self.unit, field=self.name)
            return check_bounds(
                x,
                self.name,
                min_value=self.min_value,
                max_value=self.max_value,
                exclusive_min=self.exclusive_min,
                exclusive_max=self.exclusive_max,
            )
        if self.kind == "int":
            return require_int(
                value,
                self.name,
                min_value=int(self.min_value) if self.min_value is not None else None,
                max_value=int(self.max_value) if self.max_value is not None else None,
            )
        if self.kind == "bool":
            if not isinstance(value, bool):
                raise SolverError(FailureCode.INVALID_INPUT, f"{self.name} must be boolean", field=self.name)
            return value
        if self.kind == "str":
            if not isinstance(value, str) or not value.strip():
                raise SolverError(FailureCode.INVALID_INPUT, f"{self.name} must be a non-empty string", field=self.name)
            if self.choices is not None and value not in self.choices:
                raise SolverError(
                    FailureCode.OUT_OF_RANGE,
                    f"{self.name} must be one of {list(self.choices)} (got {value!r})",
                    field=self.name,
                )
            return value
        if not isinstance(value, (dict, list)):
            raise SolverError(FailureCode.INVALID_INPUT, f"{self.name} must be an object/array", field=self.name)
        return copy.deepcopy(value)

    def validate_output(self, value: Any) -> None:
        try:
            if self.kind in ("scalar", "int"):
                if self.kind == "int" and type(value) is not int:
                    raise ValueError("expected an integer")
                check_bounds(value, self.name, min_value=self.min_value, max_value=self.max_value,
                             exclusive_min=self.exclusive_min, exclusive_max=self.exclusive_max)
            elif self.kind == "bool" and type(value) is not bool:
                raise ValueError("expected a boolean")
            elif self.kind == "str" and (not isinstance(value, str) or not value.strip()
                                         or self.choices is not None and value not in self.choices):
                raise ValueError("invalid string")
            elif self.kind == "object":
                if not isinstance(value, (dict, list)):
                    raise ValueError("expected an object or array")
                if self.si_unit != "-":
                    # A dimensioned collection contains scalar SI samples.
                    for sample in value.values() if isinstance(value, dict) else value:
                        require_finite(sample, self.name)
        except (SolverError, ValueError, OverflowError) as exc:
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED,
                              f"Invalid output {self.name}: {exc}", field=self.name) from exc

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "unit": self.si_unit,
            "required": self.required,
            "kind": self.kind,
            "default": self.default,
            "min_value": self.min_value,
            "max_value": self.max_value,
            "exclusive_min": self.exclusive_min,
            "exclusive_max": self.exclusive_max,
            "choices": list(self.choices) if self.choices else None,
            "description": self.description,
        }


@dataclass(frozen=True)
class ResourceEstimate:
    peak_ram_bytes: int
    scratch_bytes: int = 0
    cpu_threads: int = 1

    def __post_init__(self) -> None:
        if self.peak_ram_bytes < 0 or self.scratch_bytes < 0 or self.cpu_threads < 1:
            raise ValueError("Invalid negative resource estimate")

    def to_dict(self) -> Dict[str, int]:
        return {
            "peak_ram_bytes": self.peak_ram_bytes,
            "scratch_bytes": self.scratch_bytes,
            "cpu_threads": self.cpu_threads,
        }


@dataclass(frozen=True)
class ToleranceCheck:
    passed: bool
    abs_error: float
    rel_error: Optional[float]
    bound: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "abs_error": self.abs_error,
            "rel_error": self.rel_error,
            "bound": self.bound,
        }


@dataclass(frozen=True)
class ToleranceSpec:
    """`abs(actual - expected) <= max(abs_tol, rel_tol * abs(expected))` with justification."""

    abs_tol: float
    rel_tol: float
    rationale: str

    def __post_init__(self) -> None:
        if self.abs_tol < 0 or self.rel_tol < 0 or not self.rationale.strip():
            raise ValueError("Tolerances must be non-negative and include a non-empty rationale")

    def check(self, actual: float, expected: float) -> ToleranceCheck:
        a = require_finite(actual, "actual")
        e = require_finite(expected, "expected")
        err = abs(a - e)
        bound = max(self.abs_tol, self.rel_tol * abs(e))
        rel = (err / abs(e)) if e != 0.0 else None
        return ToleranceCheck(err <= bound, err, rel, bound)

    def to_dict(self) -> Dict[str, Any]:
        return {"abs_tol": self.abs_tol, "rel_tol": self.rel_tol, "rationale": self.rationale}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "ToleranceSpec":
        return cls(float(d["abs_tol"]), float(d["rel_tol"]), str(d["rationale"]))


@dataclass(frozen=True)
class ConservationCheck:
    name: str
    value: float
    unit: str
    tolerance: float
    passed: bool
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "tolerance": self.tolerance,
            "passed": self.passed,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "ConservationCheck":
        return cls(
            name=str(d["name"]),
            value=float(d["value"]),
            unit=str(d["unit"]),
            tolerance=float(d["tolerance"]),
            passed=bool(d["passed"]),
            description=str(d.get("description", "")),
        )


@dataclass
class QualityMetrics:
    converged: bool
    iterations: int = 0
    residual_norm: Optional[float] = None
    residual_unit: Optional[str] = None
    condition_estimate: Optional[float] = None
    element_count: Optional[int] = None
    time_step_s: Optional[float] = None
    conservation: List[ConservationCheck] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    # Field-specific accuracy and solver convergence are independent decisions.
    field_accuracy: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for opt in (self.residual_norm, self.condition_estimate, self.time_step_s):
            if opt is not None and not math.isfinite(opt):
                raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, "Quality metric must be finite")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "converged": self.converged,
            "iterations": self.iterations,
            "residual_norm": self.residual_norm,
            "residual_unit": self.residual_unit,
            "condition_estimate": self.condition_estimate,
            "element_count": self.element_count,
            "time_step_s": self.time_step_s,
            "conservation": [c.to_dict() for c in self.conservation],
            "warnings": list(self.warnings),
            **({"field_accuracy": copy.deepcopy(self.field_accuracy)} if self.field_accuracy else {}),
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "QualityMetrics":
        return cls(
            converged=bool(d["converged"]),
            iterations=int(d.get("iterations", 0)),
            residual_norm=d.get("residual_norm"),
            residual_unit=d.get("residual_unit"),
            condition_estimate=d.get("condition_estimate"),
            element_count=d.get("element_count"),
            time_step_s=d.get("time_step_s"),
            conservation=[ConservationCheck.from_dict(c) for c in d.get("conservation", [])],
            warnings=[str(w) for w in d.get("warnings", [])],
            field_accuracy=copy.deepcopy(d.get("field_accuracy", {})),
        )


@dataclass
class FieldSummary:
    """Spatial/time field with units, extrema, locations & optional deformed view (WP9)."""

    name: str
    unit: str
    values: List[float]
    coordinates: Optional[List[List[float]]] = None  # [[x,y,z], ...] in m or [[t], ...] in s
    coordinate_unit: Optional[str] = None
    min_value: float = 0.0
    max_value: float = 0.0
    argmin_index: int = 0
    argmax_index: int = 0
    undeformed: Optional[List[List[float]]] = None
    displacements: Optional[List[List[float]]] = None
    deformed: Optional[List[List[float]]] = None
    display_scale: Optional[float] = None
    warnings: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.unit = canonical_si_unit(self.unit)
        if not self.values:
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"Field {self.name} has no samples")
        clean = [require_finite(v, f"{self.name}[{i}]") for i, v in enumerate(self.values)]
        self.values = clean
        self.argmin_index = min(range(len(clean)), key=clean.__getitem__)
        self.argmax_index = max(range(len(clean)), key=clean.__getitem__)
        self.min_value = clean[self.argmin_index]
        self.max_value = clean[self.argmax_index]
        if self.coordinates is not None:
            if len(self.coordinates) != len(clean):
                raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"{self.name}: coordinates length mismatch")
            self.coordinate_unit = canonical_si_unit(self.coordinate_unit or "m")
        if self.undeformed is not None or self.displacements is not None:
            if self.undeformed is None or self.displacements is None:
                raise SolverError(
                    FailureCode.OUTPUT_VALIDATION_FAILED,
                    f"{self.name}: both undeformed and displacements are required for deformed comparison",
                )
            if len(self.undeformed) != len(self.displacements):
                raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"{self.name}: undeformed/displacement length mismatch")
            scale = 1.0 if self.display_scale is None else require_finite(self.display_scale, "display_scale")
            if scale <= 0.0:
                raise SolverError(FailureCode.INVALID_INPUT, "display_scale must be > 0")
            self.display_scale = scale
            expected_deformed = [
                [u + scale * d for u, d in zip(up, dp)]
                for up, dp in zip(self.undeformed, self.displacements)
            ]
            if self.deformed is not None:
                for got, exp in zip(self.deformed, expected_deformed):
                    if len(got) != len(exp) or any(abs(g - e) > 1e-9 * max(1.0, abs(e)) for g, e in zip(got, exp)):
                        raise SolverError(
                            FailureCode.OUTPUT_VALIDATION_FAILED,
                            f"{self.name}: deformed coordinates must equal undeformed + display_scale * displacement",
                        )
            else:
                self.deformed = expected_deformed
            if scale != 1.0 and not any("magnification" in w.lower() for w in self.warnings):
                self.warnings.append(
                    f"Deformed view uses {scale:g}x visualization magnification; not true-scale displacement."
                )

    @property
    def min_location(self) -> Optional[List[float]]:
        return self.coordinates[self.argmin_index] if self.coordinates else None

    @property
    def max_location(self) -> Optional[List[float]]:
        return self.coordinates[self.argmax_index] if self.coordinates else None

    def to_dict(self, *, include_samples: bool = True) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "name": self.name,
            "unit": self.unit,
            "count": len(self.values),
            "min_value": self.min_value,
            "max_value": self.max_value,
            "argmin_index": self.argmin_index,
            "argmax_index": self.argmax_index,
            "min_location": self.min_location,
            "max_location": self.max_location,
            "coordinate_unit": self.coordinate_unit,
            "display_scale": self.display_scale,
            "warnings": list(self.warnings),
        }
        if include_samples:
            d["values"] = list(self.values)
            d["coordinates"] = copy.deepcopy(self.coordinates)
            d["undeformed"] = copy.deepcopy(self.undeformed)
            d["displacements"] = copy.deepcopy(self.displacements)
            d["deformed"] = copy.deepcopy(self.deformed)
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "FieldSummary":
        return cls(
            name=str(d["name"]),
            unit=str(d["unit"]),
            values=list(d["values"]),
            coordinates=d.get("coordinates"),
            coordinate_unit=d.get("coordinate_unit"),
            undeformed=d.get("undeformed"),
            displacements=d.get("displacements"),
            deformed=d.get("deformed"),
            display_scale=d.get("display_scale"),
            warnings=list(d.get("warnings", [])),
        )


@dataclass(frozen=True)
class SolverProvenance:
    solver_id: str
    solver_version: str
    contract_version: str
    method: str
    runtime: str
    created_utc: str
    input_sha256: str
    source_revision: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "solver_id": self.solver_id,
            "solver_version": self.solver_version,
            "contract_version": self.contract_version,
            "method": self.method,
            "runtime": self.runtime,
            "created_utc": self.created_utc,
            "input_sha256": self.input_sha256,
            "source_revision": self.source_revision,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "SolverProvenance":
        return cls(**{k: str(d[k]) for k in (
            "solver_id", "solver_version", "contract_version", "method",
            "runtime", "created_utc", "input_sha256", "source_revision",
        )})


@dataclass
class SolverResult:
    solver_id: str
    outputs: Dict[str, Any]
    units: Dict[str, str]
    provenance: SolverProvenance
    input_snapshot: Dict[str, Any]
    assumptions: List[str]
    quality: QualityMetrics
    validation_tier: int
    benchmark_ids: List[str] = field(default_factory=list)
    fields: Dict[str, FieldSummary] = field(default_factory=dict)
    validity: str = ResultValidity.CURRENT.value
    limitations: List[str] = field(default_factory=list)
    job_id: Optional[str] = None
    wall_time_s: Optional[float] = None
    disclaimer: str = NON_CERTIFICATION_DISCLAIMER

    def evaluate_freshness(self, current_revision: Optional[str]) -> str:
        if current_revision is not None and current_revision != self.provenance.source_revision:
            self.validity = ResultValidity.STALE.value
            msg = (
                f"Result computed for source revision {self.provenance.source_revision!r} "
                f"but current revision is {current_revision!r}; rerun required."
            )
            if msg not in self.quality.warnings:
                self.quality.warnings.append(msg)
        elif current_revision is not None:
            # Non-sticky freshness: evaluating against the matching revision restores CURRENT
            # (historical stale warnings remain in quality.warnings as an audit trail).
            self.validity = ResultValidity.CURRENT.value
        return self.validity

    def require_current(self, current_revision: str) -> None:
        if self.evaluate_freshness(current_revision) == ResultValidity.STALE.value:
            raise SolverError(
                FailureCode.STALE_REVISION,
                "Simulation result does not match current project/geometry revision",
                details={
                    "result_revision": self.provenance.source_revision,
                    "current_revision": current_revision,
                },
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "solver_id": self.solver_id,
            "job_id": self.job_id,
            "outputs": copy.deepcopy(self.outputs),
            "units": dict(self.units),
            "provenance": self.provenance.to_dict(),
            "input_snapshot": copy.deepcopy(self.input_snapshot),
            "assumptions": list(self.assumptions),
            "quality": self.quality.to_dict(),
            "validation_tier": int(self.validation_tier),
            "benchmark_ids": list(self.benchmark_ids),
            "fields": {k: v.to_dict() for k, v in self.fields.items()},
            "validity": self.validity,
            "limitations": list(self.limitations),
            "wall_time_s": self.wall_time_s,
            "disclaimer": self.disclaimer,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "SolverResult":
        if not d.get("ok"):
            raise SolverError(FailureCode.INVALID_INPUT, "Cannot deserialize a failure envelope as SolverResult")
        return cls(
            solver_id=str(d["solver_id"]),
            job_id=d.get("job_id"),
            outputs=copy.deepcopy(d["outputs"]),
            units=dict(d["units"]),
            provenance=SolverProvenance.from_dict(d["provenance"]),
            input_snapshot=copy.deepcopy(d["input_snapshot"]),
            assumptions=list(d.get("assumptions", [])),
            quality=QualityMetrics.from_dict(d["quality"]),
            validation_tier=int(d.get("validation_tier", 0)),
            benchmark_ids=list(d.get("benchmark_ids", [])),
            fields={k: FieldSummary.from_dict(v) for k, v in d.get("fields", {}).items()},
            validity=str(d.get("validity", ResultValidity.CURRENT.value)),
            limitations=list(d.get("limitations", [])),
            wall_time_s=d.get("wall_time_s"),
            disclaimer=str(d.get("disclaimer", NON_CERTIFICATION_DISCLAIMER)),
        )


@dataclass(frozen=True)
class SolverDescriptor:
    solver_id: str
    version: str
    domain: SolverDomain
    capability: str
    method: str
    status: CapabilityStatus
    input_fields: Tuple[FieldSpec, ...]
    output_fields: Tuple[FieldSpec, ...]
    boundary_conditions: Tuple[str, ...] = ()
    material_fields: Tuple[str, ...] = ()
    discretization_controls: Tuple[str, ...] = ()
    assumptions: Tuple[str, ...] = ()
    applicability_range: str = ""
    limitations: Tuple[str, ...] = ()
    validation_tier: ValidationTier = ValidationTier.NONE
    benchmark_ids: Tuple[str, ...] = ()
    unavailable_reason: Optional[str] = None
    unavailable_code: FailureCode = FailureCode.UNSUPPORTED_CAPABILITY
    resource_estimator: Optional[Callable[[Mapping[str, Any]], ResourceEstimate]] = None

    def __post_init__(self) -> None:
        in_names = [f.name for f in self.input_fields]
        out_names = [f.name for f in self.output_fields]
        if len(in_names) != len(set(in_names)) or len(out_names) != len(set(out_names)):
            raise ValueError(f"Duplicate field names in descriptor {self.solver_id}")
        if self.status == CapabilityStatus.UNAVAILABLE:
            if not self.unavailable_reason:
                raise ValueError(f"Unavailable solver {self.solver_id} must declare unavailable_reason")
            if self.output_fields:
                raise ValueError(f"Unavailable solver {self.solver_id} must not declare success output fields")
        elif self.version == "0.0.0":
            raise ValueError("Available solver must declare a real version")

    def validate_inputs(self, raw_inputs: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(raw_inputs, Mapping):
            raise SolverError(FailureCode.INVALID_INPUT, "Solver inputs must be a JSON object")
        known = {f.name for f in self.input_fields}
        unknown = sorted(set(raw_inputs.keys()) - known)
        if unknown:
            raise SolverError(
                FailureCode.INVALID_INPUT,
                f"Unknown input fields for {self.solver_id}: {unknown}",
                details={"unknown_fields": unknown, "allowed_fields": sorted(known)},
            )
        normalized: Dict[str, Any] = {}
        for spec in self.input_fields:
            if spec.name not in raw_inputs or raw_inputs[spec.name] is None:
                if spec.required and spec.default is None:
                    raise SolverError(
                        FailureCode.INVALID_INPUT,
                        f"Missing required input {spec.name!r} [{spec.si_unit}]",
                        field=spec.name,
                    )
                normalized[spec.name] = copy.deepcopy(spec.default)
            else:
                normalized[spec.name] = spec.normalize(raw_inputs[spec.name])
        return normalized

    def validate_outputs(self, outputs: Mapping[str, Any]) -> Dict[str, str]:
        if not isinstance(outputs, Mapping):
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, "Solver outputs must be a mapping")
        specs = {f.name: f for f in self.output_fields}
        missing = [name for name, s in specs.items() if s.required and name not in outputs]
        if missing:
            raise SolverError(
                FailureCode.OUTPUT_VALIDATION_FAILED,
                f"Solver {self.solver_id} omitted required outputs: {missing}",
            )
        extra = sorted(set(outputs.keys()) - set(specs.keys()))
        if extra:
            raise SolverError(
                FailureCode.OUTPUT_VALIDATION_FAILED,
                f"Solver {self.solver_id} returned undeclared outputs: {extra}",
            )
        units: Dict[str, str] = {}
        for name, value in outputs.items():
            specs[name].validate_output(value)
            units[name] = specs[name].si_unit
        return units

    def estimate_resources(self, normalized_inputs: Mapping[str, Any]) -> ResourceEstimate:
        if self.resource_estimator is not None:
            return self.resource_estimator(normalized_inputs)
        return ResourceEstimate(peak_ram_bytes=32 * 1024 * 1024, scratch_bytes=0, cpu_threads=1)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "solver_id": self.solver_id,
            "version": self.version,
            "contract_version": SOLVER_CONTRACT_VERSION,
            "domain": self.domain.value,
            "capability": self.capability,
            "method": self.method,
            "status": self.status.value,
            "input_fields": [f.to_dict() for f in self.input_fields],
            "output_fields": [f.to_dict() for f in self.output_fields],
            "boundary_conditions": list(self.boundary_conditions),
            "material_fields": list(self.material_fields),
            "discretization_controls": list(self.discretization_controls),
            "assumptions": list(self.assumptions),
            "applicability_range": self.applicability_range,
            "limitations": list(self.limitations),
            "validation_tier": int(self.validation_tier),
            "benchmark_ids": list(self.benchmark_ids),
            "unavailable_reason": self.unavailable_reason,
            "unavailable_code": self.unavailable_code.value if self.status == CapabilityStatus.UNAVAILABLE else None,
        }


def default_runtime() -> str:
    return f"python-{platform.python_version()}"
