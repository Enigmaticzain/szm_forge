"""Plan 04 WP10 repeatable saved simulation cases & solver-version regression comparison."""
from __future__ import annotations

import copy
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from .benchmarks import sha256_json
from .contracts import (
    SOLVER_CONTRACT_VERSION,
    SolverResult,
    ToleranceCheck,
    ToleranceSpec,
)
from .errors import FailureCode, SolverError
from .jobs import atomic_write_json, read_json_object, utc_now, validate_identifier, validate_revision
from .registry import SolverRegistry

CASE_FORMAT_VERSION = "1.0.0"


@dataclass
class CaseComparison:
    case_id: str
    passed: bool
    baseline_present: bool
    solver_version_changed: bool
    source_revision_changed: bool
    digest_changed: Optional[bool]
    baseline_solver_version: Optional[str] = None
    current_solver_version: Optional[str] = None
    baseline_revision: Optional[str] = None
    current_revision: Optional[str] = None
    checks: List[Dict[str, Any]] = field(default_factory=list)
    missing_baseline_keys: List[str] = field(default_factory=list)
    regressions: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "passed": self.passed,
            "baseline_present": self.baseline_present,
            "solver_version_changed": self.solver_version_changed,
            "source_revision_changed": self.source_revision_changed,
            "digest_changed": self.digest_changed,
            "baseline_solver_version": self.baseline_solver_version,
            "current_solver_version": self.current_solver_version,
            "baseline_revision": self.baseline_revision,
            "current_revision": self.current_revision,
            "checks": self.checks,
            "missing_baseline_keys": self.missing_baseline_keys,
            "regressions": self.regressions,
            "notes": self.notes,
        }


@dataclass
class SavedCase:
    case_id: str
    name: str
    solver_id: str
    solver_version: str
    inputs: Dict[str, Any]
    normalized_inputs: Dict[str, Any]
    source_revision: str
    description: str = ""
    tags: List[str] = field(default_factory=list)
    created_utc: str = ""
    updated_utc: str = ""
    baseline: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "format_version": CASE_FORMAT_VERSION,
            "contract_version": SOLVER_CONTRACT_VERSION,
            "case_id": self.case_id,
            "name": self.name,
            "description": self.description,
            "solver_id": self.solver_id,
            "solver_version": self.solver_version,
            "inputs": copy.deepcopy(self.inputs),
            "normalized_inputs": copy.deepcopy(self.normalized_inputs),
            "input_sha256": sha256_json(self.normalized_inputs),
            "source_revision": self.source_revision,
            "tags": list(self.tags),
            "created_utc": self.created_utc,
            "updated_utc": self.updated_utc,
            "baseline": copy.deepcopy(self.baseline),
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "SavedCase":
        if d.get("format_version") != CASE_FORMAT_VERSION:
            raise SolverError(
                FailureCode.INVALID_INPUT,
                f"Unsupported case format_version {d.get('format_version')!r} (expected {CASE_FORMAT_VERSION})",
            )
        cid = validate_identifier(str(d.get("case_id", "")), "case_id")
        normalized = d.get("normalized_inputs")
        if not isinstance(normalized, dict):
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"Case {cid} missing normalized_inputs object")
        recorded_sha = d.get("input_sha256")
        actual_sha = sha256_json(normalized)
        if recorded_sha and recorded_sha != actual_sha:
            raise SolverError(
                FailureCode.OUTPUT_VALIDATION_FAILED,
                f"Case {cid} normalized_inputs SHA-256 mismatch (file modified or corrupted)",
                details={"recorded": recorded_sha, "computed": actual_sha},
            )
        return cls(
            case_id=cid,
            name=str(d.get("name") or cid),
            description=str(d.get("description", "")),
            solver_id=str(d["solver_id"]),
            solver_version=str(d["solver_version"]),
            inputs=copy.deepcopy(d.get("inputs") or normalized),
            normalized_inputs=copy.deepcopy(normalized),
            source_revision=str(d.get("source_revision", "untracked")),
            tags=[str(t) for t in d.get("tags", [])],
            created_utc=str(d.get("created_utc", "")),
            updated_utc=str(d.get("updated_utc", "")),
            baseline=copy.deepcopy(d.get("baseline")) if d.get("baseline") else None,
        )


class CaseStore:
    """Atomic JSON persistence of named simulation cases under `<root>/cases/`."""

    def __init__(self, registry: SolverRegistry, root_dir: os.PathLike[str] | str) -> None:
        self.registry = registry
        self.root = Path(root_dir)
        self.cases_dir = self.root / "cases"
        self.cases_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, case_id: str) -> Path:
        validate_identifier(case_id, "case_id")
        return self.cases_dir / f"{case_id}.json"

    def save(
        self,
        case_id: str,
        solver_id: str,
        inputs: Mapping[str, Any],
        *,
        source_revision: str,
        name: Optional[str] = None,
        description: str = "",
        tags: Optional[List[str]] = None,
        overwrite: bool = False,
        allow_untracked: bool = False,
    ) -> SavedCase:
        validate_identifier(case_id, "case_id")
        revision = validate_revision(source_revision, allow_untracked=allow_untracked)
        desc = self.registry.get_descriptor(solver_id)
        normalized = desc.validate_inputs(inputs)
        path = self._path(case_id)
        existing: Optional[SavedCase] = None
        if path.exists():
            if not overwrite:
                raise SolverError(FailureCode.JOB_STATE_CONFLICT, f"Case {case_id!r} already exists (pass overwrite=True)")
            existing = self.load(case_id)
        now = utc_now()
        case = SavedCase(
            case_id=case_id,
            name=name or (existing.name if existing else case_id),
            description=description or (existing.description if existing else ""),
            solver_id=solver_id,
            solver_version=desc.version,
            inputs=copy.deepcopy(dict(inputs)),
            normalized_inputs=normalized,
            source_revision=revision,
            tags=list(tags) if tags is not None else (existing.tags if existing else []),
            created_utc=existing.created_utc if existing else now,
            updated_utc=now,
            baseline=existing.baseline if existing else None,
        )
        atomic_write_json(path, case.to_dict())
        return case

    def load(self, case_id: str) -> SavedCase:
        data = read_json_object(self._path(case_id), not_found_code=FailureCode.JOB_NOT_FOUND)
        case = SavedCase.from_dict(data)
        if case.case_id != case_id:
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"Case file ID {case.case_id!r} != requested {case_id!r}")
        # Re-validate normalized inputs against current descriptor (raises if fields were removed/changed).
        desc = self.registry.get_descriptor(case.solver_id)
        revalidated = desc.validate_inputs(case.normalized_inputs)
        if sha256_json(revalidated) != sha256_json(case.normalized_inputs):
            raise SolverError(
                FailureCode.INVALID_INPUT,
                f"Case {case_id} inputs are incompatible with solver {case.solver_id} v{desc.version} schema",
            )
        return case

    def list_cases(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in sorted(self.cases_dir.glob("*.json")):
            if not p.name.startswith("."):
                c = self.load(p.stem)
                out.append(
                    {
                        "case_id": c.case_id,
                        "name": c.name,
                        "solver_id": c.solver_id,
                        "solver_version": c.solver_version,
                        "source_revision": c.source_revision,
                        "has_baseline": c.baseline is not None,
                        "updated_utc": c.updated_utc,
                        "tags": c.tags,
                    }
                )
        return out

    def delete(self, case_id: str) -> None:
        path = self._path(case_id)
        if not path.exists():
            raise SolverError(FailureCode.JOB_NOT_FOUND, f"Case {case_id!r} not found")
        path.unlink()

    def set_baseline(
        self,
        case_id: str,
        result: SolverResult,
        *,
        tolerances: Optional[Mapping[str, ToleranceSpec]] = None,
    ) -> SavedCase:
        case = self.load(case_id)
        if result.solver_id != case.solver_id:
            raise SolverError(FailureCode.INVALID_INPUT, f"Result solver {result.solver_id} != case solver {case.solver_id}")
        if result.provenance.input_sha256 != sha256_json(case.normalized_inputs):
            raise SolverError(
                FailureCode.INVALID_INPUT,
                f"Result inputs do not match saved case {case_id} inputs; re-run the case before setting baseline",
            )
        if not result.quality.converged:
            raise SolverError(FailureCode.NOT_CONVERGED, "Cannot set baseline from a non-converged result")

        if tolerances is None:
            # Default regression gate: tight relative tolerance for float reproducibility across
            # solver builds (1e-9 rel or 1e-12 abs) unless case-specific tolerances are supplied.
            specs = {
                k: ToleranceSpec(
                    abs_tol=1e-12,
                    rel_tol=1e-9,
                    rationale="Default cross-build float64 regression gate (1e-9 rel); override with physics/discretization-justified tolerances when comparing across mesh/model changes.",
                )
                for k, v in result.outputs.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            }
        else:
            specs = dict(tolerances)
            unknown = set(specs) - set(result.outputs)
            if unknown:
                raise SolverError(FailureCode.INVALID_INPUT, f"Baseline tolerance keys not in outputs: {sorted(unknown)}")

        case.baseline = {
            "recorded_utc": utc_now(),
            "solver_version": result.provenance.solver_version,
            "source_revision": result.provenance.source_revision,
            "result_sha256": sha256_json({"outputs": result.outputs, "units": result.units}),
            "outputs": copy.deepcopy(result.outputs),
            "units": copy.deepcopy(result.units),
            "converged": result.quality.converged,
            "tolerances": {k: s.to_dict() for k, s in specs.items()},
        }
        case.updated_utc = utc_now()
        atomic_write_json(self._path(case.case_id), case.to_dict())
        return case

    def compare(
        self,
        case_id: str,
        result: SolverResult,
        *,
        current_revision: Optional[str] = None,
    ) -> CaseComparison:
        case = self.load(case_id)
        if result.solver_id != case.solver_id:
            raise SolverError(FailureCode.INVALID_INPUT, f"Result solver {result.solver_id} != case solver {case.solver_id}")
        notes: List[str] = []
        regressions: List[str] = []
        if result.provenance.input_sha256 != sha256_json(case.normalized_inputs):
            regressions.append("Result input_sha256 does not match saved case normalized inputs")
        if current_revision is not None and current_revision != result.provenance.source_revision:
            try:
                result.require_current(current_revision)
            except SolverError as exc:
                regressions.append(exc.message)

        if case.baseline is None:
            return CaseComparison(
                case_id=case_id,
                passed=not regressions,
                baseline_present=False,
                solver_version_changed=case.solver_version != result.provenance.solver_version,
                source_revision_changed=case.source_revision != result.provenance.source_revision,
                digest_changed=None,
                baseline_solver_version=None,
                current_solver_version=result.provenance.solver_version,
                baseline_revision=case.source_revision,
                current_revision=result.provenance.source_revision,
                regressions=regressions,
                notes=["No baseline recorded for this case; call set_baseline() to enable regression checks."],
            )

        base = case.baseline
        ver_changed = base["solver_version"] != result.provenance.solver_version
        rev_changed = base["source_revision"] != result.provenance.source_revision
        digest = sha256_json({"outputs": result.outputs, "units": result.units})
        digest_changed = digest != base.get("result_sha256")
        if ver_changed:
            notes.append(
                f"Solver version changed: baseline {base['solver_version']} -> current {result.provenance.solver_version}"
            )
        if rev_changed:
            notes.append(
                f"Source revision changed: baseline {base['source_revision']} -> result {result.provenance.source_revision}"
            )
        if not result.quality.converged:
            regressions.append("Current result did not converge")

        checks: List[Dict[str, Any]] = []
        base_outputs = base["outputs"]
        for key, spec_d in base.get("tolerances", {}).items():
            spec = ToleranceSpec.from_dict(spec_d)
            expected = float(base_outputs[key])
            actual_raw = result.outputs.get(key)
            if not isinstance(actual_raw, (int, float)) or isinstance(actual_raw, bool):
                checks.append({"quantity": key, "passed": False, "expected": expected, "actual": actual_raw})
                regressions.append(f"Output {key!r} missing or non-numeric in current result")
                continue
            chk: ToleranceCheck = spec.check(float(actual_raw), expected)
            checks.append({"quantity": key, "unit": result.units.get(key, "-"), "expected": expected, "actual": float(actual_raw), **chk.to_dict()})
            if not chk.passed:
                regressions.append(
                    f"{key}: {actual_raw!r} vs baseline {expected!r} (abs_error={chk.abs_error:.4e} > bound={chk.bound:.4e})"
                )

        missing = sorted(set(base_outputs) - set(result.outputs))
        if missing:
            regressions.append(f"Baseline outputs missing from current result: {missing}")

        return CaseComparison(
            case_id=case_id,
            passed=not regressions,
            baseline_present=True,
            solver_version_changed=ver_changed,
            source_revision_changed=rev_changed,
            digest_changed=digest_changed,
            baseline_solver_version=base["solver_version"],
            current_solver_version=result.provenance.solver_version,
            baseline_revision=base["source_revision"],
            current_revision=result.provenance.source_revision,
            checks=checks,
            missing_baseline_keys=missing,
            regressions=regressions,
            notes=notes,
        )
