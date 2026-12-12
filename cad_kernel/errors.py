"""Error model for the SZM Forge CAD kernel.

Every failure mode is explicit and carries a stable machine-readable ``code`` so
callers (HTTP services, CLI, tests) can distinguish "capability missing" from
"user geometry is invalid" instead of receiving a success-shaped payload.

Roadmap contract (Plan 02 / Plan 00): a missing kernel must surface as an
unavailable capability (HTTP 503), never as fabricated geometry.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class KernelError(RuntimeError):
    """Base class for all CAD kernel failures."""

    code = "kernel_error"
    http_status = 422

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        diagnostics: Optional[List[str]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        if code:
            self.code = code
        self.message = message
        self.diagnostics: List[str] = list(diagnostics or [])
        self.context: Dict[str, Any] = dict(context or {})

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": "error",
            "code": self.code,
            "message": self.message,
            "diagnostics": self.diagnostics,
            "context": self.context,
        }


class KernelUnavailable(KernelError):
    """OpenCascade (OCP) bindings are not importable in this environment."""

    code = "kernel_unavailable"
    http_status = 503


class GeometryFailure(KernelError):
    """The kernel refused or failed a modelling operation (boolean, fillet...)."""

    code = "geometry_failure"


class TopologyFailure(KernelError):
    """A produced shape is not a valid, closed solid."""

    code = "topology_failure"


class InvalidProfile(KernelError):
    """A sketch profile cannot be turned into a face (open/self-intersecting)."""

    code = "invalid_profile"


class ConstraintFailure(KernelError):
    """The 2D constraint system is inconsistent or fails to converge."""

    code = "constraint_failure"


class ExchangeFailure(KernelError):
    """Import/export failed (unsupported entity, unreadable file, no writer)."""

    code = "exchange_failure"


class CapabilityUnavailable(KernelError):
    """A requested capability is not implemented at all (an honest 501, not a 422).

    Use this for formats/operations the kernel will never fake: unsupported
    export writers, unsupported import formats, modelling classes that are
    registered as open roadmap items.
    """

    code = "capability_unavailable"
    http_status = 501


class UnknownFeature(KernelError):
    """Feature id is not part of this document."""

    code = "unknown_feature"
