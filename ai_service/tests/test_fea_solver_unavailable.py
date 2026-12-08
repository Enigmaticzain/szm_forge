import asyncio
import shutil
import subprocess

import pytest
from fastapi import HTTPException

from external_engine_bridge import FEARequest, run_fea
from simulation_integration import SimulationEngine, SimulationInputs, SolverType


_MESH = {
    "nodes": [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
    "elements": [[0, 1, 2, 3]],
    "boundary_conditions": [{"node_id": 0}, {"node_id": 2}, {"node_id": 3}],
    "loads": [{"node_id": 1, "force_n": [1000.0, 0.0, 0.0]}],
}


def _request():
    return FEARequest(
        component_id=1,
        force_n=1000.0,
        area_m2=0.05,
        thickness_m=0.01,
    )


def test_unmapped_legacy_fea_does_not_fallback_to_analytical():
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(run_fea(_request()))

    assert exc_info.value.status_code == 422


def test_fea_mesh_returns_503_when_calculix_is_missing(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(run_fea(FEARequest(component_id=1, mesh=_MESH)))

    assert exc_info.value.status_code == 503
    assert "CalculiX" in exc_info.value.detail


def test_fea_mesh_does_not_report_success_when_calculix_fails(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/ccx")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args=args[0], returncode=1, stdout="", stderr="solver failure"
        ),
    )
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(run_fea(FEARequest(component_id=1, mesh=_MESH)))

    assert exc_info.value.status_code == 502


def test_calculix_solver_reports_unavailable_without_fabricating_success():
    engine = SimulationEngine()
    inputs = SimulationInputs(
        component_name="part",
        geometry_file="",
        material="steel",
        material_properties={"youngs_modulus_pa": 210e9},
        loads={"force": 1000.0},
        boundary_conditions={},
    )
    out = engine.run_structural_analysis(inputs, solver=SolverType.CALCULIX)
    assert out.success is False
    assert out.converged is False
    assert out.error_code == "SOLVER_UNAVAILABLE"
