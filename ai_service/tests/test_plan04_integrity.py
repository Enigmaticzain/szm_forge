"""Controlled faulty producers for each executable Plan 04 solver."""
import json
import math
from dataclasses import replace

import pytest

from solvers import FailureCode, PhysicsSimulationService, SolverError, SolverRegistry, create_default_registry
from solvers.contracts import sha256_snapshot
from solvers.jobs import atomic_write_json

STATIC = "beam.cantilever.fe_static"
BEAM = dict(length=1.0, width=0.02, height=0.04, youngs_modulus=2e11, poisson_ratio=0.3)
UDL = dict(BEAM, distributed_load=120.0, element_count=1)
PENDULUM = dict(length=1.0, initial_angle=0.1, duration=1.0, time_step=0.01)
ROD = dict(length=1., area=1., conductivity=1., element_count=4,
           left_bc=dict(type="dirichlet", temperature=300.),
           right_bc=dict(type="dirichlet", temperature=400.))
CIRCUIT = dict(components=[
    dict(name="V1", type="voltage_source", node1=1, node2=0, value=12.),
    dict(name="R1", type="resistor", node1=1, node2=0, value=1000.),
])
PIPE = dict(length=15., diameter=.05, roughness=.0001, volumetric_flow=2 * math.pi * .05**2 / 4,
            density=1000., dynamic_viscosity=.001, gravity=9.81)
GEAR = dict(stages=[dict(driver_teeth=20, driven_teeth=60)], input_speed=6., input_torque=1.)
SPRING = dict(stiffness=1000., displacement=.02)
MODAL = dict(length=1., width=.02, height=.04, youngs_modulus=2e11, density=7800.,
             element_count=8, num_modes=2)
FAULTS = [
    ("mechanism.spring.linear", SPRING, "force", 8000.),
    ("mechanism.gear_train.analytic", GEAR, "output_speed", 2.),
    ("beam.cantilever.analytic", dict(BEAM, distributed_load=120.), "max_bending_stress", 0.),
    (STATIC, UDL, "reaction_force", 0.),
    (STATIC, UDL, "reaction_moment", 0.),
    (STATIC, UDL, "root_stress_error", 0.),
    (STATIC, UDL, "recovered_root_stress", 0.),
    (STATIC, UDL, "free_dofs", 3),
    ("beam.cantilever.fe_modal", MODAL, "frequencies", [False, 12.]),
    ("beam.cantilever.fe_modal", MODAL, "frequencies", [float("nan"), 12.]),
    ("dynamics.free_fall.rk4", dict(duration=1., time_step=.1), "final_velocity", 0.),
    ("dynamics.free_fall.semi_implicit_euler", dict(duration=1., time_step=.3), "position_error", 0.),
    ("dynamics.pendulum.rk4", PENDULUM, "final_angular_velocity", 25.),
    ("dynamics.spring_mass.rk4", dict(mass=1., stiffness=100., initial_displacement=.01,
                                      duration=.1, time_step=.01), "final_velocity", 1.),
    ("electrical.mna.dc", CIRCUIT, "node_voltages", {"1": 1000.}),
    ("electrical.mna.dc", CIRCUIT, "voltage_source_currents", {"V1": "0.012"}),
    ("electrical.mna.dc", CIRCUIT, "source_delivered_power", -1.),
    ("thermal.conduction_1d.steady_fv", ROD, "temperatures", [300, 325, 355, 375, 400]),
    ("thermal.conduction_1d.steady_fv", ROD, "min_temperature", 20.),
    ("thermal.conduction_1d.steady_fv", ROD, "left_heat_in", 20.),
    ("fluids.pipe.darcy_weisbach", PIPE, "pressure_drop", 1.),
    ("fluids.pipe.darcy_weisbach", PIPE, "flow_regime", "laminar"),
]


def inject(solver, inputs, mutate):
    source = create_default_registry()
    valid = source.solve_sync(solver, inputs)
    bad = SolverRegistry()

    def handler(inp, ctx):
        mutate(valid)
        return valid.outputs, valid.quality, valid.fields

    bad.register(source.get_descriptor(solver), handler)
    with pytest.raises(SolverError) as error:
        bad.solve_sync(solver, inputs)
    assert error.value.code == FailureCode.OUTPUT_VALIDATION_FAILED
    assert "outputs" not in error.value.to_dict()


@pytest.mark.parametrize("solver,inputs,key,value", FAULTS)
def test_converged_but_inconsistent(solver, inputs, key, value):
    inject(solver, inputs, lambda r: r.outputs.update({key: value}))


@pytest.mark.parametrize("fault", [
    lambda r: r.quality.conservation.clear(),
    lambda r: r.quality.conservation.append(r.quality.conservation[0]),
    lambda r: r.quality.conservation.__setitem__(0, replace(r.quality.conservation[0], unit="m")),
    lambda r: r.quality.conservation.__setitem__(0, replace(r.quality.conservation[0], value=10.)),
    lambda r: setattr(r.quality, "element_count", 4),
    lambda r: setattr(r.quality, "residual_norm", -1.),
    lambda r: setattr(r.quality, "residual_unit", "Pa"),
    lambda r: setattr(r.quality, "converged", "false"),
    lambda r: r.fields["deflection_profile"].coordinates.pop(),
    lambda r: r.fields["deflection_profile"].values.__setitem__(-1, 100.),
    lambda r: r.fields["deflection_profile"].deformed[0].__setitem__(0, float("nan")),
    lambda r: setattr(r.fields["slope_profile"], "unit", "m"),
    lambda r: r.fields.clear(),
])
def test_missing_or_inconsistent_evidence(fault):
    inject(STATIC, UDL, fault)


def test_gear_count_conflict_and_negative_absolute_temperature():
    reg = create_default_registry()
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("mechanism.gear_train.analytic", dict(GEAR, external_meshes=2))
    assert exc.value.code == FailureCode.INVALID_INPUT
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("thermal.conduction_1d.steady_fv",
                       dict(ROD, right_bc=dict(type="heat_flux", heat_flux_in=-400.)))
    assert exc.value.code == FailureCode.OUTPUT_VALIDATION_FAILED


def test_physical_quantity_units_including_vector_components():
    reg = create_default_registry()
    assert reg.solve_sync("dynamics.pendulum.rk4", PENDULUM).units["initial_energy_specific"] == "J/kg"
    assert reg.solve_sync("beam.cantilever.fe_modal", MODAL).units["frequencies"] == "Hz"
    assert reg.solve_sync("thermal.conduction_1d.steady_fv", ROD).units["temperatures"] == "K"
    dc = reg.solve_sync("electrical.mna.dc", CIRCUIT)
    assert dc.units["node_voltages"] == "V" and dc.units["voltage_source_currents"] == "A"


def test_timoshenko_displacement_includes_shear():
    r = create_default_registry().solve_sync(
        "beam.cantilever.analytic", dict(BEAM, distributed_load=120., theory="timoshenko"))
    assert r.fields["deflection_profile"].values[-1] == pytest.approx(.000704295, abs=1e-15)
    assert r.outputs["tip_deflection"] == pytest.approx(.000704295, abs=1e-15)


def test_exp_0241_stress_budget_is_distinct_from_equilibrium():
    reg = create_default_registry()
    errors = []
    for n in [1, 2, 4, 8, 16]:
        r = reg.solve_sync(STATIC, dict(UDL, element_count=n))
        assert r.quality.converged and all(check.passed for check in r.quality.conservation)
        assert r.outputs["tip_deflection"] == pytest.approx(.000703125, abs=1e-12)
        assert r.outputs["reaction_force"] == pytest.approx(-120., abs=1e-7)
        assert r.outputs["reaction_moment"] == pytest.approx(-60., abs=1e-7)
        error = abs(r.outputs["recovered_root_stress"] / 11_250_000 - 1)
        errors.append(error)
        assert error == pytest.approx(1 / (6 * n**2), rel=1e-7)
        evidence = r.to_dict()["quality"]["field_accuracy"]["recovered_root_stress"]
        assert evidence["relative_error"] == pytest.approx(error, abs=1e-12)
        assert evidence["relative_limit"] == .001
        assert evidence["accepted"] is (n == 16)
        if n < 16:
            assert evidence["next_element_count"] == 2 * n
            assert any("STRESS" in warning for warning in r.quality.warnings)
    assert errors[0] > .15 and errors[-1] < .001
    assert all(math.isclose(a / b, 4, rel_tol=1e-7) for a, b in zip(errors, errors[1:]))


def test_stress_cancellation_needs_absolute_error_policy():
    r = create_default_registry().solve_sync(STATIC, dict(UDL, tip_force=-60.))
    evidence = r.to_dict()["quality"]["field_accuracy"]["recovered_root_stress"]
    assert evidence["relative_error"] is None and evidence["accepted"] is False
    assert r.outputs["root_stress_error"] > 0


def test_valid_digest_cannot_restore_inconsistent_physics(tmp_path):
    with PhysicsSimulationService(tmp_path) as svc:
        solved = svc.solve_and_wait("mechanism.spring.linear", SPRING, source_revision="r2")
        folder = svc.jobs.jobs_dir / solved.job_id
    payload = json.loads((folder / "result.json").read_text())
    status = json.loads((folder / "status.json").read_text())
    payload["outputs"]["force"] = 8000.
    status["result_sha256"] = sha256_snapshot(payload)
    atomic_write_json(folder / "result.json", payload)
    atomic_write_json(folder / "status.json", status)
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    with PhysicsSimulationService(tmp_path) as svc:
        with pytest.raises(SolverError) as error:
            svc.get_result(solved.job_id, require_revision="r2")
        assert error.value.code == FailureCode.OUTPUT_VALIDATION_FAILED
        assert before == {p.name: p.read_bytes() for p in folder.iterdir()}


def test_refinement_keeps_individual_jobs_and_honors_limits(tmp_path):
    with PhysicsSimulationService(tmp_path) as svc:
        results = svc.refine_beam_root_stress(UDL, source_revision="beam-A")
        assert [r.quality.element_count for r in results] == [1, 2, 4, 8, 16]
        assert len({r.provenance.input_sha256 for r in results}) == 5
        assert all(r.provenance.source_revision == "beam-A" for r in results)
        with pytest.raises(SolverError) as error:
            svc.refine_beam_root_stress(UDL, source_revision="beam-A", max_elements=8)
        assert error.value.code == FailureCode.NOT_CONVERGED
        assert len(error.value.details["job_ids"]) == 4
    with PhysicsSimulationService(tmp_path, revision_provider=lambda: "beam-B") as svc:
        with pytest.raises(SolverError) as error:
            svc.refine_beam_root_stress(UDL, source_revision="beam-A")
        assert error.value.code == FailureCode.STALE_REVISION
        for index, previous in enumerate(results):
            reopened = svc.get_result(previous.job_id, require_revision="beam-A")
            assert reopened.quality.field_accuracy["recovered_root_stress"]["accepted"] is (index == 4)


def test_each_default_solver_has_a_pinned_physics_check():
    from solvers import CapabilityStatus
    from solvers.integrity import _BUILTINS

    versions = {d.solver_id: d.version for d in create_default_registry().list_descriptors()
                if d.status != CapabilityStatus.UNAVAILABLE}
    assert versions == {sid: rule[0] for sid, rule in _BUILTINS.items()}


@pytest.mark.parametrize("fault", ["mesh", "stress", "evidence", "profile", "residual", "units", "provenance"])
def test_fault_in_worker_after_registry_is_checked_before_commit(tmp_path, monkeypatch, fault):
    reg = create_default_registry()
    solve = reg.solve_sync

    def corrupt(*args, **kwargs):
        result = solve(*args, **kwargs)
        if fault == "stress":
            result.outputs["recovered_root_stress"] = 11_250_000.
        elif fault == "mesh":
            result.quality.element_count += 2
        elif fault == "evidence":
            result.quality.field_accuracy["recovered_root_stress"]["accepted"] = True
        elif fault == "profile":
            result.fields["deflection_profile"].values[0] = 1.0
        elif fault == "residual":
            result.quality.residual_norm = 1e10
        elif fault == "units":
            result.units["reaction_force"] = "kN"
        elif fault == "provenance":
            result.provenance = replace(result.provenance, runtime="")
        return result

    monkeypatch.setattr(reg, "solve_sync", corrupt)
    with PhysicsSimulationService(tmp_path, registry=reg) as svc:
        job = svc.submit(STATIC, UDL, source_revision="beam-A")
        status = svc.jobs.wait(job["job_id"])
        assert status["state"] == "FAILED" and status["error"]["code"] == "OUTPUT_VALIDATION_FAILED"
        assert not (svc.jobs.jobs_dir / job["job_id"] / "result.json").exists()


def test_root_cancelled_load_still_bends_interior():
    # For P = -qL/2, M(0)=0 but the midspan moment has magnitude qL^2/8 = 15 N m.
    reg = create_default_registry()
    loads = dict(BEAM, distributed_load=120., tip_force=-60.)
    static = reg.solve_sync(STATIC, loads)
    assert static.outputs["analytic_root_stress"] == 0.
    analytic = reg.solve_sync("beam.cantilever.analytic", loads)
    assert analytic.outputs["root_bending_moment"] == 0.
    assert analytic.outputs["max_bending_stress"] == pytest.approx(2_812_500, abs=1e-7)


@pytest.mark.parametrize("theory", ["euler_bernoulli", "timoshenko"])
@pytest.mark.parametrize("sign", [-1, 1])
def test_span_peak_with_signed_tip_and_shear(theory, sign):
    # Independent stationarity condition on the 1 m fixture with P=-45 and q=120.
    # The EB tip vanishes. The shear correction leaves 15/(kappa*G*A) at x=1.
    inputs = dict(BEAM, distributed_load=sign*120., tip_force=-sign*45., theory=theory)
    result = create_default_registry().solve_sync("beam.cantilever.analytic", inputs)
    compliance = 0. if theory == "euler_bernoulli" else 1.95e-8
    ei = 200e9 * .02 * .04**3 / 12
    x = .58
    for _ in range(6):
        slope = (15*x - 37.5*x**2 + 20*x**3)/ei + (75 - 120*x)*compliance
        x -= slope / ((15 - 75*x + 60*x**2)/ei - 120*compliance)
    expected = (7.5*x**2 - 12.5*x**3 + 5*x**4)/ei + (75*x - 60*x**2)*compliance
    assert result.outputs["tip_deflection"] == pytest.approx(sign*15*compliance, abs=1e-15)
    assert result.outputs["max_abs_deflection"] == pytest.approx(expected, abs=1e-15)
    assert result.units["max_abs_deflection"] == "m"
    assert max(map(abs, result.fields["deflection_profile"].values)) < expected
    inject("beam.cantilever.analytic", inputs, lambda r: r.outputs.update(max_abs_deflection=abs(15*compliance)))


@pytest.mark.parametrize("solver,inputs,key", [
    ("dynamics.free_fall.rk4", dict(duration=1., time_step=.1), "position_history"),
    ("dynamics.free_fall.semi_implicit_euler", dict(duration=1., time_step=.1), "position_history"),
    ("dynamics.pendulum.rk4", PENDULUM, "angle_history"),
    ("dynamics.spring_mass.rk4", dict(mass=1., stiffness=100., initial_displacement=.01,
                                     duration=.1, time_step=.01), "displacement_history"),
    ("beam.cantilever.fe_modal", MODAL, "mode_1_shape"),
    ("thermal.conduction_1d.steady_fv", ROD, "temperature_profile"),
])
def test_corrupt_interior_sample_with_rebuilt_extrema(solver, inputs, key):
    def fault(r):
        profile = r.fields[key]
        values = list(profile.values)
        values[len(values)//2] = 1e5
        r.fields[key] = replace(profile, values=values)
        if key == "temperature_profile":
            r.outputs.update(temperatures=values, max_temperature=1e5)
    inject(solver, inputs, fault)


def test_dc_quality_reports_current_balance_in_amperes():
    r = create_default_registry().solve_sync("electrical.mna.dc", CIRCUIT)
    assert r.quality.residual_unit == "A"
    assert r.quality.residual_norm == r.outputs["max_kcl_residual"]
    inject("electrical.mna.dc", CIRCUIT, lambda bad: setattr(bad.quality, "residual_norm", 1e9))


def test_reopen_rechecks_declared_input_units(tmp_path):
    with PhysicsSimulationService(tmp_path) as svc:
        job = svc.solve_and_wait("mechanism.spring.linear", SPRING, source_revision="spring")
        folder = svc.jobs.jobs_dir / job.job_id
    request = json.loads((folder / "request.json").read_text())
    status = json.loads((folder / "status.json").read_text())
    request["inputs"]["displacement"] = {"value": .02, "unit": "mm"}
    status["request_sha256"] = sha256_snapshot(request)
    atomic_write_json(folder / "request.json", request)
    atomic_write_json(folder / "status.json", status)
    with PhysicsSimulationService(tmp_path) as svc:
        with pytest.raises(SolverError) as exc:
            svc.get_result(job.job_id)
        assert exc.value.code == FailureCode.OUTPUT_VALIDATION_FAILED


def test_exp_0242_pipe_loss_against_darcy_factor_bisection():
    # Independent Darcy f bisection for Re=100000, roughness / diameter=0.002.
    reg = create_default_registry()
    r = reg.solve_sync("fluids.pipe.darcy_weisbach", PIPE)
    lower, upper = .001, .2
    for _ in range(60):
        mid = (lower + upper) / 2
        if 1/math.sqrt(mid) + 2*math.log10(.002/3.7 + 2.51/(1e5*math.sqrt(mid))) > 0:
            lower = mid
        else:
            upper = mid
    expected = (lower + upper) / 2
    pressure = expected * (15/.05) * 1000 * 2**2 / 2
    assert r.outputs["darcy_friction_factor"] == pytest.approx(expected, rel=1e-12)
    assert r.outputs["pressure_drop"] == pytest.approx(pressure, rel=1e-9)
    assert r.outputs["head_loss"]*9810 == pytest.approx(pressure, rel=1e-9)
    assert r.outputs["friction_power_loss"] == pytest.approx(pressure * PIPE["volumetric_flow"], rel=1e-9)
    with pytest.raises(SolverError) as exc:
        reg.solve_sync("fluids.pipe.darcy_weisbach", dict(PIPE, turbulent_correlation="blasius"))
    assert exc.value.code == FailureCode.OUT_OF_RANGE
