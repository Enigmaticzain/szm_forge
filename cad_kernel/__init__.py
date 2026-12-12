"""SZM Forge CAD kernel — sketch/constraint solver.

Ported from the tested CAD branch b823e123b423079952a4eb6fae13742354306248
(Enigmaticzain/szm_forge) for assignment 013 (constrain the plate sketch in
real units). The constraint solver and sketch model are pure Python + numpy
and work without OpenCascade. OCCT-dependent face/wire building is available
only when OCP is installed (lazy import).

Upstream source: https://github.com/Enigmaticzain/szm_forge/tree/b823e123b423079952a4eb6fae13742354306248/cad_kernel
License: follows the repository license (see repo root LICENSE/README).
"""
from __future__ import annotations

from .errors import (
    CapabilityUnavailable,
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
from . import constraints

__all__ = [
    "Sketch",
    "KernelError",
    "KernelUnavailable",
    "GeometryFailure",
    "TopologyFailure",
    "InvalidProfile",
    "ConstraintFailure",
    "ExchangeFailure",
    "CapabilityUnavailable",
    "UnknownFeature",
    "constraints",
]
