import asyncio
import subprocess

import pytest
from fastapi import HTTPException

from external_engine_bridge import FEARequest, run_fea


@pytest.mark.parametrize("calculix_path", [None, "/usr/bin/ccx"])
def test_unmapped_fea_never_launches_calculix_or_reports_success(monkeypatch, calculix_path):
    import shutil

    monkeypatch.setattr(shutil, "which", lambda _name: calculix_path)

    def unexpected_process(*args, **kwargs):
        pytest.fail("Unmapped FEA must not invoke an external solver")

    monkeypatch.setattr(subprocess, "run", unexpected_process)
    request = FEARequest(
        component_id=1,
        force_n=1000.0,
        area_m2=0.05,
        thickness_m=0.01,
    )
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(run_fea(request))

    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["ok"] is False
    assert exc_info.value.detail["error"]["code"] == "INVALID_INPUT"
    assert "mesh/BC/material mapping" in exc_info.value.detail["error"]["message"]
