import asyncio

import pytest
from fastapi import HTTPException

from external_engine_bridge import FEARequest, run_fea
from simulation_integration import SimulationEngine, SimulationInputs, SolverType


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
