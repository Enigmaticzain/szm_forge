"""Group 04 FEA containment tests (Plan 04 WP1/WP7): zero fabricated 3D FEA outputs."""
import pytest

from simulation_integration import DesignValidator, SimulationEngine, SimulationInputs, SolverType


def test_simulation_engine_init():
    engine = SimulationEngine()
    assert engine.available_solvers == [SolverType.PLAN04_REFERENCE.value]


def test_structural_fallback_rejects_underdetermined_legacy_request():
    """Force + area without span/BCs cannot determine beam deflection; must fail closed."""
    engine = SimulationEngine()
    inputs = SimulationInputs(
        component_name="beam",
        geometry_file="",
        material="steel",
        material_properties={"youngs_modulus": 210e9, "yield_strength": 300e6},
        loads={"force": 1000, "area": 0.01},
        boundary_conditions={},
    )
    out = engine.run_structural_with_fallback(inputs)
    assert out.success is False
    assert out.converged is False
    assert out.error_code == "INVALID_INPUT"
    assert out.max_stress == 0.0 and out.max_deflection == 0.0
    assert out.min_safety_factor == 0.0
    validator = DesignValidator()
    report = validator.validate_design(out, {"max_stress": 500.0})
    assert report["valid"] is False


def test_structural_explicit_cantilever_idealization_matches_analytical():
    engine = SimulationEngine()
    inputs = SimulationInputs(
        component_name="cantilever",
        geometry_file="",
        material="steel",
        material_properties={"youngs_modulus_gpa": 210.0, "yield_strength_mpa": 250.0},
        loads={"tip_force_n": -1000.0},
        boundary_conditions={"fixed_end": "left"},
        parameters={
            "idealization": "cantilever_beam",
            "length_m": 1.0,
            "width_m": 0.05,
            "height_m": 0.02,
            "source_revision": "test-group04-rev1",
        },
    )
    out = engine.run_structural_with_fallback(inputs)
    assert out.success is True and out.converged is True
    assert abs(out.max_stress - 300.0) < 1e-9  # MPa
    assert abs(out.max_deflection - (1000.0 / 21.0)) < 1e-9  # mm (1/21 m = 1000/21 mm)
    assert out.si_outputs["max_stress"] == pytest.approx(300e6, rel=1e-12)
    assert abs(out.si_outputs["max_deflection"] - (1.0 / 21.0)) < 1e-12
    assert out.provenance["source_revision"] == "test-group04-rev1"
    assert out.validation_tier == 2


def test_external_3d_fea_never_forces_success():
    engine = SimulationEngine()
    inputs = SimulationInputs("part", "", "steel", {"youngs_modulus_pa": 210e9}, {"force": 1000}, {})
    for solver in (SolverType.CODE_ASTER, SolverType.CALCULIX, SolverType.ANSYS, SolverType.COMSOL):
        out = engine.run_structural_analysis(inputs, solver=solver)
        assert out.success is False and out.converged is False
        assert out.error_code == "SOLVER_UNAVAILABLE"
        assert out.first_natural_frequency == 0.0
        assert out.mesh_elements == 0
