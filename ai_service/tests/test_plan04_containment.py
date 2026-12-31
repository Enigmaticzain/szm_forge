"""Plan 04 containment tests: legacy fabricated fallbacks return explicit errors or honest 1D models."""
from __future__ import annotations

import inspect
import time

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

import external_engine_bridge as bridge  # noqa: E402
from simulation_integration import (  # noqa: E402
    DesignValidator,
    SimulationEngine,
    SimulationInputs,
    SimulationType,
    SolverType,
)
from solvers import FailureCode, SolverError  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SZM_FORGE_SOLVER_STATE", str(tmp_path / "bridge-state"))
    # Reset module singleton between tests so tmp_path state is isolated.
    bridge._PLAN04_SERVICE = None
    with TestClient(bridge.app) as c:
        yield c
    bridge._PLAN04_SERVICE = None


def test_bridge_source_has_zero_legacy_fabricated_literals():
    src = inspect.getsource(bridge)
    for forbidden in ("150.5", "min(stress_ratio, 1.0)", "mode_coeffs[i] * base_freq", "shell=True"):
        assert forbidden not in src, f"Fabricated/unsafe pattern still present: {forbidden}"


def test_generic_simulation_run_rejects_legacy_placeholder_and_runs_validated(client):
    bad = client.post("/simulation/run", json={"setup_json": "{}"})
    assert bad.status_code == 422
    body = bad.json()["detail"]
    assert body["ok"] is False and body["error"]["code"] == "INVALID_INPUT"

    good = client.post(
        "/simulation/run",
        json={
            "setup_json": '{"solver_id": "mechanism.spring.linear", "inputs": {"stiffness": 500, "displacement": 0.01}, "source_revision": "rev-generic-1"}'
        },
    )
    assert good.status_code == 200
    payload = good.json()
    assert payload["outputs"]["force"] == pytest.approx(5.0)
    assert payload["provenance"]["source_revision"] == "rev-generic-1"


def test_fea_endpoint_unclamped_stress_ratio_and_legacy_rejection(client):
    legacy = client.post("/simulation/fea/run", json={"component_id": 7, "force_n": 1000.0, "area_m2": 0.01, "thickness_m": 0.1})
    assert legacy.status_code == 422

    overloaded = client.post(
        "/simulation/fea/run",
        json={
            "component_id": 7,
            "force_n": 2000.0,
            "idealization": "cantilever_beam",
            "length_m": 1.0,
            "width_m": 0.05,
            "height_m": 0.02,
            "youngs_modulus_pa": 210e9,
            "yield_strength_pa": 250e6,
            "source_revision": "geo-1",
        },
    )
    assert overloaded.status_code == 200
    data = overloaded.json()
    assert data["max_stress_pa"] == pytest.approx(600e6, rel=1e-12)
    assert data["stress_ratio"] == pytest.approx(2.4, rel=1e-12)  # NOT clamped to 1.0!
    assert data["exceeds_yield"] is True
    assert data["max_displacement_m"] == pytest.approx(2.0 / 21.0, rel=1e-12)


def test_thermal_endpoint_requires_geometry_sink_and_explicit_service_limit(client):
    no_geom = client.post("/simulation/thermal/run", json={"component_id": 1, "temp_c": 80.0})
    assert no_geom.status_code == 422

    transient = client.post("/simulation/thermal/run", json={"component_id": 1, "mode": "transient", "geometry": {"length_m": 0.1, "area_m2": 0.01}})
    assert transient.status_code == 501

    # Pure heat input with no cold sink (convection_coefficient=0, no Dirichlet) -> singular -> 422.
    no_sink = client.post(
        "/simulation/thermal/run",
        json={
            "component_id": 1,
            "geometry": {"length_m": 0.1, "area_m2": 0.01},
            "material_properties": {"thermal_conductivity_w_mk": 50.0},
            "convection_coefficient": 0.0,
        },
    )
    assert no_sink.status_code == 422
    assert no_sink.json()["detail"]["error"]["code"] == "SINGULAR_SYSTEM"

    # Q = 100 W through L=0.1, A=0.01, k=50 into T_cold=20 C: dT_cond = Q*L/(k*A) = 100*0.1/(50*0.01) = 20 K -> T_max = 40 C.
    ok = client.post(
        "/simulation/thermal/run",
        json={
            "component_id": 1,
            "heat_input_w": 100.0,
            "geometry": {"length_m": 0.1, "area_m2": 0.01},
            "material_properties": {"thermal_conductivity_w_mk": 50.0},
            "boundary_conditions": {"cold_side_temp_c": 20.0},
            "source_revision": "thm-rev-1",
        },
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["max_temperature_c"] == pytest.approx(40.0, abs=1e-9)
    assert data["energy_imbalance_w"] < 1e-9
    assert data["is_dangerous"] is None  # no arbitrary 100 C threshold


def test_modal_endpoint_validates_lambda_squared_and_rejects_unmapped_3d(client):
    unmapped = client.post("/simulation/modal/run", json={"component_id": 3, "num_modes": 4})
    assert unmapped.status_code == 422

    res = client.post(
        "/simulation/modal/run",
        json={
            "component_id": 3,
            "num_modes": 3,
            "constraints": ["clamped_free"],
            "geometry": {"length_m": 1.0, "width_m": 0.05, "height_m": 0.02, "element_count": 16},
            "material_properties": {"youngs_modulus_pa": 210e9, "density_kg_m3": 7850.0},
            "source_revision": "modal-rev-1",
        },
    )
    assert res.status_code == 200
    data = res.json()
    f = data["natural_frequencies_hz"]
    # lambda1^2 = 3.516015, lambda2^2 = 22.03449 -> ratio f2/f1 ~ 6.2669 (NOT 4.694/1.875 = 2.503!)
    assert f[0] == pytest.approx(16.710331888881612, rel=2e-7)
    assert f[1] / f[0] == pytest.approx(22.034492 / 3.5160153, rel=1e-4)
    assert data["damping_predicted"] is False


def test_circuit_endpoint_dc_components_netlist_and_rejections(client):
    empty = client.post("/simulation/circuit/run", json={"component_id": 1, "circuit_type": "dc"})
    assert empty.status_code == 422  # no default RC injection

    ac = client.post("/simulation/circuit/run", json={"component_id": 1, "circuit_type": "ac"})
    assert ac.status_code == 501

    # Requested components must actually be solved (former fallback ignored them!).
    comps = client.post(
        "/simulation/circuit/run",
        json={
            "component_id": 1,
            "circuit_type": "dc",
            "components": [
                {"name": "V1", "type": "VoltageSource", "node1": 1, "node2": 0, "value": 5.0},
                {"name": "R1", "type": "Resistor", "node1": 1, "node2": 0, "value": 250.0},
            ],
        },
    )
    assert comps.status_code == 200
    d = comps.json()
    assert d["node_voltages"]["1"] == pytest.approx(5.0)
    assert d["currents"]["V1"] == pytest.approx(-0.02)
    assert d["power_dissipation"]["resistors_w"] == pytest.approx(0.1)
    assert d["max_kcl_residual_a"] < 1e-15

    with_cap = client.post(
        "/simulation/circuit/run",
        json={
            "component_id": 1,
            "circuit_type": "dc",
            "components": [{"name": "C1", "type": "Capacitor", "node1": 1, "node2": 0, "value": 1e-6}],
        },
    )
    assert with_cap.status_code == 501

    with pytest.raises(SolverError) as exc:
        bridge.compute_circuit_analytical(bridge.CircuitSimulationRequest(component_id=1))
    assert exc.value.code == FailureCode.UNSUPPORTED_CAPABILITY
    assert bridge.parse_ngspice_ac_results("")["analysis_successful"] is False
    assert bridge.parse_ngspice_tran_results("")["analysis_successful"] is False


def test_plan04_http_async_jobs_stale_and_benchmarks(client):
    sub = client.post(
        "/api/plan04/jobs",
        json={"solver_id": "mechanism.spring.linear", "inputs": {"stiffness": 100, "displacement": 0.02}, "source_revision": "http-rev-1"},
    )
    assert sub.status_code == 202
    jid = sub.json()["job"]["job_id"]
    for _ in range(100):
        st = client.get(f"/api/plan04/jobs/{jid}").json()["job"]
        if st["state"] in ("SUCCEEDED", "FAILED", "CANCELLED", "INTERRUPTED"):
            break
        time.sleep(0.01)
    assert st["state"] == "SUCCEEDED"
    stale = client.get(f"/api/plan04/jobs/{jid}/result?require_revision=http-rev-2")
    assert stale.status_code == 409
    assert stale.json()["detail"]["error"]["code"] == "STALE_REVISION"
    fresh = client.get(f"/api/plan04/jobs/{jid}/result?require_revision=http-rev-1")
    assert fresh.status_code == 200 and fresh.json()["outputs"]["force"] == pytest.approx(2.0)

    unavail = client.post("/api/plan04/jobs", json={"solver_id": "mechanics.contact.friction", "inputs": {}, "source_revision": "r1"})
    assert unavail.status_code == 501

    bm = client.post("/api/plan04/benchmarks", json={})
    assert bm.status_code == 200
    assert bm.json()["summary"]["passed"] == 21


def test_simulation_engine_ambiguous_units_cpp_guard_and_coupled_guard():
    engine = SimulationEngine()
    # demo.py-style youngs_modulus=210000 (MPa passed under Pa-ish name) must be rejected, not guessed.
    ambiguous = SimulationInputs(
        "demo-beam", "", "steel",
        {"youngs_modulus": 210000, "yield_strength": 250},
        {"tip_force_n": -5000}, {},
        parameters={"idealization": "cantilever_beam", "length_m": 1.0, "width_m": 0.05, "height_m": 0.02},
    )
    out = engine.run_structural_with_fallback(ambiguous)
    assert out.success is False and out.error_code == "UNITS_MISMATCH"

    # C++ backend with empty members must never inject mock_leg_1.
    cpp_empty = engine._run_cpp_backend_analysis(
        SimulationInputs("ai-part", "", "steel", {"materialId": "MAT-STEEL-STRUCT"}, {"loadKg": 500}, {})
    )
    assert cpp_empty.success is False and cpp_empty.error_code == "INVALID_INPUT"

    # Coupled analysis must not fake sequential independent formulas as multiphysics coupling.
    coupled = engine.run_coupled_analysis(
        SimulationInputs("motor", "", "steel", {}, {}, {}),
        [SimulationType.THERMAL, SimulationType.STRUCTURAL],
    )
    assert len(coupled) == 1 and coupled[0].success is False
    assert coupled[0].error_code == "UNSUPPORTED_CAPABILITY"


def test_opposing_loads_require_span_extrema_in_design_report():
    def run(load):
        result = SimulationEngine().run_structural_with_fallback(SimulationInputs(
            "opposing", "", "fixture",
            {"youngs_modulus_pa": 200e9, "yield_strength_pa": 225e6, "poisson_ratio": .3},
            {"tip_force_n": load, "distributed_load_n_m": 120.}, {},
            parameters={"idealization": "cantilever_beam", "length_m": 1., "width_m": .02, "height_m": .04},
        ))
        assert result.success
        return result
    zero_root = run(-60.)
    assert zero_root.max_stress == pytest.approx(2.8125, abs=1e-12)  # MPa
    assert zero_root.min_safety_factor == pytest.approx(80., abs=1e-10)
    zero_tip = run(-45.)
    assert zero_tip.nodal_displacements[-1] == pytest.approx(0., abs=1e-15)
    # The nonzero interior solution of 20*x^2 - 37.5*x + 15 = 0 sets the maximum.
    x = (37.5 - (37.5**2 - 4*20*15)**.5) / 40
    expected = (7.5*x**2 - 12.5*x**3 + 5*x**4) / (2e11 * .02 * .04**3 / 12)
    assert zero_tip.si_outputs["max_deflection"] == pytest.approx(expected, abs=1e-15)
    assert zero_tip.max_deflection == pytest.approx(1000*expected, abs=1e-12)


def test_uniform_load_stress_rejection_visible_in_api(client):
    import json
    responses = []
    for n in (1, 16):
        setup = {
            "solver_id": "beam.cantilever.fe_static", "source_revision": "exp-241",
            "inputs": {"length": 1., "width": .02, "height": .04, "youngs_modulus": 2e11,
                       "poisson_ratio": .3, "distributed_load": 120., "element_count": n},
        }
        response = client.post("/simulation/run", json={"setup_json": json.dumps(setup)})
        assert response.status_code == 200
        result = response.json()
        assert result["provenance"]["source_revision"] == "exp-241"
        assert result["quality"]["converged"] is True
        responses.append(result["quality"]["field_accuracy"]["recovered_root_stress"])
    assert [row["accepted"] for row in responses] == [False, True]
