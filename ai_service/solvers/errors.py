"""Structured, non-success-shaped solver failure semantics (Plan 04 WP2)."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional


class FailureCode(str, Enum):
    INVALID_INPUT = "INVALID_INPUT"
    UNITS_MISMATCH = "UNITS_MISMATCH"
    OUT_OF_RANGE = "OUT_OF_RANGE"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    SOLVER_UNAVAILABLE = "SOLVER_UNAVAILABLE"
    MESH_INVALID = "MESH_INVALID"
    SINGULAR_SYSTEM = "SINGULAR_SYSTEM"
    NOT_CONVERGED = "NOT_CONVERGED"
    CANCELLED = "CANCELLED"
    STALE_REVISION = "STALE_REVISION"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"
    JOB_NOT_FOUND = "JOB_NOT_FOUND"
    JOB_STATE_CONFLICT = "JOB_STATE_CONFLICT"
    JOB_INTERRUPTED = "JOB_INTERRUPTED"
    OUTPUT_VALIDATION_FAILED = "OUTPUT_VALIDATION_FAILED"
    ADAPTER_PROTOCOL_ERROR = "ADAPTER_PROTOCOL_ERROR"
    SOLVER_INTERNAL_ERROR = "SOLVER_INTERNAL_ERROR"


class SolverError(Exception):
    """Engineering solver error carrying a stable machine-readable failure code.

    Never serialize an exception as a partial/success result; callers receive
    `to_dict()` with `ok=False` and zero engineering output values.
    """

    def __init__(
        self,
        code: FailureCode,
        message: str,
        *,
        field: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = FailureCode(code)
        self.message = message
        self.field = field
        self.details: Dict[str, Any] = dict(details or {})

    def to_dict(self) -> Dict[str, Any]:
        err: Dict[str, Any] = {"code": self.code.value, "message": self.message}
        if self.field is not None:
            err["field"] = self.field
        if self.details:
            err["details"] = self.details
        return {"ok": False, "error": err}

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"SolverError({self.code.value!r}, {self.message!r}, field={self.field!r})"
