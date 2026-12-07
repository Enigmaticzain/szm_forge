"""SZM Forge authoritative CAD kernel (OpenCascade Technology via OCP).

Public entry points::

    from cad_kernel import KernelDocument, Sketch, occt, properties, exchange

The kernel is the single source of B-Rep truth for the repository. CadQuery and
build123d remain optional convenience adapters in ``ai_service/cad_backends.py``
for legacy endpoints, but new CAD work must go through this package so there is
no second geometry authority.

Capability reporting is explicit: call :func:`capability_report` (or
``GET /cad/kernel/info``) before promising exact B-Rep work to a user.
"""

from __future__ import annotations

from .document import Feature, KernelDocument
from .errors import (
    ConstraintFailure,
    ExchangeFailure,
    GeometryFailure,
    InvalidProfile,
    KernelError,
    KernelUnavailable,
    TopologyFailure,
    UnknownFeature,
)
from .sketch import Sketch
from . import constraints, exchange, occt, operations, properties, tessellate

__all__ = [
    "Feature",
    "KernelDocument",
    "Sketch",
    "KernelError",
    "KernelUnavailable",
    "GeometryFailure",
    "TopologyFailure",
    "InvalidProfile",
    "ConstraintFailure",
    "ExchangeFailure",
    "UnknownFeature",
    "constraints",
    "exchange",
    "occt",
    "operations",
    "properties",
    "tessellate",
]

__version__ = "0.1.0"


def capability_report() -> dict:
    """Return the kernel capability/provenance report."""

    return occt.kernel_capability_report()
