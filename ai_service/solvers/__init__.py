"""SZM Forge Plan 04 — Validated Physics & Simulation solver core.

Pure-stdlib, SI-unit-checked reference solvers, provenance envelopes, async job
orchestration, and versioned analytical/convergence benchmark fixtures.

This package does NOT define project/CAD schemas or application entry points;
it consumes opaque `source_revision` tokens from the project layer (Plan 01).
"""
from .contracts import (
    CancellationToken,
    CapabilityStatus,
    ConservationCheck,
    FieldSpec,
    FieldSummary,
    NON_CERTIFICATION_DISCLAIMER,
    QualityMetrics,
    ResourceEstimate,
    ResultValidity,
    SolveContext,
    SolverDescriptor,
    SolverDomain,
    SolverProvenance,
    SolverResult,
    SOLVER_CONTRACT_VERSION,
    ToleranceCheck,
    ToleranceSpec,
    ValidationTier,
)
from .cases import CaseComparison, CaseStore, SavedCase
from .errors import FailureCode, SolverError
from .jobs import HostResources, JobManager, JobState, ResourcePolicy
from .registry import SolverRegistry, external_engine_capabilities
from .service import PhysicsSimulationService
from .units import Quantity, convert_value, to_si

__all__ = [
    "CancellationToken",
    "CapabilityStatus",
    "CaseComparison",
    "CaseStore",
    "ConservationCheck",
    "FailureCode",
    "FieldSpec",
    "FieldSummary",
    "HostResources",
    "JobManager",
    "JobState",
    "NON_CERTIFICATION_DISCLAIMER",
    "PhysicsSimulationService",
    "QualityMetrics",
    "ResourcePolicy",
    "SavedCase",
    "Quantity",
    "ResourceEstimate",
    "ResultValidity",
    "SolveContext",
    "SolverDescriptor",
    "SolverDomain",
    "SolverError",
    "SolverProvenance",
    "SolverRegistry",
    "SolverResult",
    "SOLVER_CONTRACT_VERSION",
    "ToleranceCheck",
    "ToleranceSpec",
    "ValidationTier",
    "convert_value",
    "external_engine_capabilities",
    "to_si",
    "create_default_registry",
    "get_default_registry",
]

_DEFAULT_REGISTRY: SolverRegistry | None = None


def create_default_registry() -> SolverRegistry:
    """Build a fresh registry populated with all Plan 04 built-in capabilities."""
    from .domains import register_builtin_solvers

    reg = SolverRegistry()
    register_builtin_solvers(reg)
    return reg


def get_default_registry() -> SolverRegistry:
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = create_default_registry()
    return _DEFAULT_REGISTRY
