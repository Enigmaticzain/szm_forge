"""Group 05 CFD/thermal containment tests (Plan 04 WP8): honest properties & unavailable 3D stubs."""
import math

import pytest

from thermal_engine import (
    estimate_bluff_body_drag,
    fluid_properties,
    get_available_libraries,
    run_1d_conduction,
    run_elmer_thermal,
    run_openfoam_cfd,
)


def test_fluid_properties_water_300k_matches_iapws_within_declared_bounds():
    props = fluid_properties("Water", 300.0)
    # IAPWS / NIST at 300 K, 1 atm: rho ~ 996.56 kg/m^3, mu ~ 8.537e-4 Pa*s, k ~ 0.6130 W/(m*K)
    assert props["density_kg_m3"] == pytest.approx(996.56, rel=5e-4)
    if not get_available_libraries()["CoolProp"]:
        assert props["viscosity_pa_s"] == pytest.approx(8.537e-4, rel=0.005)
        assert props["thermal_conductivity_w_mk"] == pytest.approx(0.6130, rel=0.005)
        assert props["cp_j_kgk"] == pytest.approx(4179.2, rel=0.002)


def test_fluid_properties_never_substitutes_water_for_other_fluids():
    if not get_available_libraries()["CoolProp"]:
        with pytest.raises(ValueError, match="Refusing to substitute"):
            fluid_properties("Air", 300.0)
        with pytest.raises(ValueError, match="273.15..373.15"):
            fluid_properties("Water", 400.0)
        with pytest.raises(ValueError, match="1 atm"):
            fluid_properties("Water", 300.0, P_pa=5e6)


def test_cfd_returns_explicit_unavailable_and_drag_estimate_is_labeled():
    r = run_openfoam_cfd(10.0, 1.2, {"width": 0.5, "height": 0.5})
    assert r["ok"] is False
    assert r["engine_used"] is None
    assert r["error"]["code"] == "SOLVER_UNAVAILABLE"
    assert "drag_force_n" not in r  # no CFD-shaped drag on a non-CFD envelope

    est = estimate_bluff_body_drag(10.0, 1.2, {"width": 0.5, "height": 0.5})
    assert est["ok"] is True and est["is_cfd"] is False
    assert est["drag_force_n"] == pytest.approx(0.5 * 1.2 * 100.0 * 1.05 * 0.25)
    assert est["stagnation_pressure_pa"] == pytest.approx(60.0)
    assert est["max_velocity_m_s"] is None  # fabricated 1.5*v removed


def test_elmer_stub_removed_and_validated_1d_conduction_available():
    r = run_elmer_thermal(100.0, 50.0, 25.0)
    assert r["ok"] is False and r["engine_used"] is None
    assert r["error"]["code"] == "SOLVER_UNAVAILABLE"
    assert "max_temperature_c" not in r

    slab = run_1d_conduction(
        length_m=0.1,
        area_m2=0.01,
        conductivity_w_mk=50.0,
        left_bc={"type": "dirichlet", "temperature": 373.15},
        right_bc={"type": "convection", "h": 20.0, "fluid_temperature": 293.15},
        element_count=40,
    )
    assert slab["ok"] is True
    assert slab["outputs"]["left_heat_in"] == pytest.approx(80.0 / 5.2, rel=1e-10)
    assert slab["outputs"]["energy_imbalance"] < 1e-9
