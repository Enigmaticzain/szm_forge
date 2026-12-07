import asyncio
import subprocess

import pytest
from fastapi import HTTPException

from external_engine_bridge import FEARequest, run_fea


def _request():
    return FEARequest(
        component_id=1,
        force_n=1000.0,
        area_m2=0.05,
        thickness_m=0.01,
    )


def test_fea_returns_unavailable_when_calculix_is_missing(monkeypatch):
    import shutil

    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(run_fea(_request()))

    assert exc_info.value.status_code == 503
    assert "CalculiX is unavailable" in exc_info.value.detail


def test_fea_does_not_report_success_when_calculix_fails(monkeypatch):
    import shutil

    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/ccx")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args=args[0], returncode=1, stdout="", stderr="solver failure"
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(run_fea(_request()))

    assert exc_info.value.status_code == 502
    assert "CalculiX FEA failed" in exc_info.value.detail
