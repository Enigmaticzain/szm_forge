"""Shared helpers for the CAD kernel test suite.

The tests exercise the real OpenCascade kernel. When OCP is not importable the
modules skip with the recorded reason instead of pretending to pass — the
``scripts/cad/verify_kernel.py --require`` gate turns those skips into a failure
for release verification.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "cad"


def require_kernel() -> None:
    """Skip the calling module when the OpenCascade kernel is unavailable."""

    from cad_kernel import occt

    info = occt.occt_info()
    if not info["available"]:
        reason = info.get("error") or "OCP import failed"
        try:
            pytest.skip(f"OpenCascade (OCP) unavailable: {reason}", allow_module_level=True)
        except TypeError:  # pragma: no cover - older pytest
            pytest.skip(f"OpenCascade (OCP) unavailable: {reason}")


def assert_close(actual: float, expected: float, rel: float = 1e-8, abs_tol: float = 1e-9,
                 label: str = "") -> None:
    """``abs(a-b) <= max(abs_tol, rel*|b|)`` per the validation framework."""

    delta = abs(float(actual) - float(expected))
    limit = max(abs_tol, rel * abs(float(expected)))
    assert delta <= limit, f"{label or 'value'}: {actual} != {expected} (delta {delta:.3e} > {limit:.3e})"


def load_expected() -> dict:
    with open(FIXTURE_DIR / "expected_properties.json", encoding="utf-8") as handle:
        return json.load(handle)


def kernel_deflection() -> float:
    return float(os.environ.get("SZM_CAD_DEFLECTION", "0.1"))
