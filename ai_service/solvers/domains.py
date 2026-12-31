"""Built-in Plan 04 solver registrations: narrow capabilities, explicit ranges & unavailable gates."""
from __future__ import annotations

from typing import Any, Mapping

from . import dynamics, electrical, fluids, mechanics
from .beam import (
    MAX_BEAM_MODAL_ELEMENTS,
    MAX_BEAM_STATIC_ELEMENTS,
    solve_cantilever_analytic,
    solve_cantilever_fe_modal,
    solve_cantilever_fe_static,
)
from .contracts import (
    CapabilityStatus,
    FieldSpec,
    ResourceEstimate,
    SolverDescriptor,
    SolverDomain,
    ValidationTier,
)
from .dynamics import STANDARD_GRAVITY_M_S2, solve_free_fall, solve_pendulum_rk4
from .electrical import solve_mna_dc
from .errors import FailureCode
from .fluids import solve_pipe_pressure_loss
from .mechanics import solve_gear_train, solve_linear_spring, solve_spring_mass_rk4
from .registry import SolverRegistry
from .thermal import MAX_THERMAL_NODES, solve_conduction_1d_steady

VERSION = "1.0.0"


def _time_estimate(inp: Mapping[str, Any], per_step_bytes: int = 512) -> ResourceEstimate:
    dur = float(inp.get("duration", 1.0))
    dt = float(inp.get("time_step", 1e-3))
    steps = max(1, int(dur / dt) + 2)
    if steps > dynamics.MAX_TIME_STEPS + 2:
        from .errors import SolverError

        raise SolverError(
            FailureCode.RESOURCE_LIMIT,
            f"Requested {steps} time steps exceeds limit {dynamics.MAX_TIME_STEPS}",
        )
    return ResourceEstimate(
        peak_ram_bytes=8 * 1024 * 1024 + min(steps, 1000) * per_step_bytes,
        scratch_bytes=0,
        cpu_threads=1,
    )


def _dense_estimate(inp: Mapping[str, Any], dof_key: str, factor: int, bytes_per_dof2: float = 64.0) -> ResourceEstimate:
    n = int(inp.get(dof_key, 1)) * factor
    return ResourceEstimate(
        peak_ram_bytes=16 * 1024 * 1024 + int(3.0 * n * n * bytes_per_dof2),
        scratch_bytes=0,
        cpu_threads=1,
    )


def register_builtin_solvers(reg: SolverRegistry) -> None:
    # ── MEC-04a: Free fall (semi-implicit Euler & RK4 registered separately) ──
    ff_inputs = (
        FieldSpec("initial_position", "m", default=0.0, required=False),
        FieldSpec("initial_velocity", "m/s", default=0.0, required=False),
        FieldSpec("acceleration", "m/s^2", default=-STANDARD_GRAVITY_M_S2, required=False),
        FieldSpec("duration", "s", min_value=0.0, exclusive_min=True, max_value=1e6),
        FieldSpec("time_step", "s", min_value=0.0, exclusive_min=True, max_value=1e4),
    )
    ff_outputs = (
        FieldSpec("final_position", "m"),
        FieldSpec("final_velocity", "m/s"),
        FieldSpec("analytic_position", "m"),
        FieldSpec("analytic_velocity", "m/s"),
        FieldSpec("position_error", "m"),
        FieldSpec("velocity_error", "m/s"),
        FieldSpec("steps", "-", kind="int"),
    )
    for integrator, label, method_note in (
        ("semi_implicit_euler", "1st-order global position error O(dt); symplectic-like bounded energy oscillation", "semi_implicit_euler"),
        ("rk4", "Classical 4th-order Runge-Kutta (exact to roundoff for constant acceleration)", "rk4"),
    ):
        reg.register(
            SolverDescriptor(
                solver_id=f"dynamics.free_fall.{integrator}",
                version=VERSION,
                domain=SolverDomain.RIGID_BODY,
                capability=f"point_mass_constant_acceleration_{integrator}",
                method=method_note,
                status=CapabilityStatus.AVAILABLE,
                input_fields=ff_inputs,
                output_fields=ff_outputs,
                discretization_controls=("time_step [s]",),
                assumptions=(
                    "Point mass / center-of-mass translation only (no orientation or drag)",
                    f"Uniform constant acceleration (default -g_n = {-STANDARD_GRAVITY_M_S2} m/s^2, ISO 80000-3)",
                    label,
                ),
                applicability_range="duration/time_step <= 500000 steps; constant acceleration",
                limitations=("No contact/bounce, aerodynamic drag, or rotational dynamics",),
                validation_tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
                benchmark_ids=("MEC-04",),
                resource_estimator=_time_estimate,
            ),
            lambda inp, ctx, integ=integrator: solve_free_fall(inp, ctx, integrator=integ),
        )

    # ── MEC-04b: Nonlinear simple pendulum (RK4) ──
    reg.register(
        SolverDescriptor(
            solver_id="dynamics.pendulum.rk4",
            version="1.0.1",
            domain=SolverDomain.RIGID_BODY,
            capability="simple_pendulum_nonlinear_oscillation",
            method="rk4",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("length", "m", min_value=0.0, exclusive_min=True, max_value=1e4),
                FieldSpec("initial_angle", "rad", min_value=-3.14159, max_value=3.14159),
                FieldSpec("initial_angular_velocity", "rad/s", required=False, default=0.0),
                FieldSpec("gravity", "m/s^2", required=False, default=STANDARD_GRAVITY_M_S2, min_value=0.0, exclusive_min=True),
                FieldSpec("duration", "s", min_value=0.0, exclusive_min=True, max_value=1e5),
                FieldSpec("time_step", "s", min_value=0.0, exclusive_min=True),
            ),
            output_fields=(
                FieldSpec("final_angle", "rad"),
                FieldSpec("final_angular_velocity", "rad/s"),
                FieldSpec("small_angle_period", "s"),
                FieldSpec("nonlinear_period_series", "s"),
                FieldSpec("initial_energy_specific", "J/kg"),
                FieldSpec("max_energy_drift_specific", "J/kg"),
                FieldSpec("steps", "-", kind="int"),
            ),
            discretization_controls=("time_step [s]",),
            assumptions=(
                "Point mass on massless inextensible rod in uniform gravity, frictionless pivot",
                "Governing ODE theta'' = -(g/L) sin(theta) integrated with classical RK4",
                "Period series T0*(1 + a^2/16 + 11a^4/3072 + 173a^6/737280) valid for omega0=0, |theta0| <= 1 rad",
            ),
            applicability_range="Sub-separatrix oscillation E < 2gL; sqrt(g/L)*dt <= 0.5",
            limitations=("No pivot damping, air drag, rod mass/elasticity, or 3D spherical motion",),
            validation_tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            benchmark_ids=("MEC-04",),
            resource_estimator=_time_estimate,
        ),
        solve_pendulum_rk4,
    )

    # ── MEC-01: Gear relation & power (ideal vs explicitly assumed efficiency) ──
    reg.register(
        SolverDescriptor(
            solver_id="mechanism.gear_train.analytic",
            version=VERSION,
            domain=SolverDomain.MECHANISM,
            capability="gear_ratio_direction_and_power_arithmetic",
            method="closed_form_rigid_mesh",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("input_speed", "rad/s"),
                FieldSpec("input_torque", "N*m"),
                FieldSpec("reduction_ratio", "-", required=False, min_value=0.0, exclusive_min=True),
                FieldSpec("external_meshes", "-", kind="int", required=False, min_value=0),
                FieldSpec("stages", "-", kind="object", required=False),
                FieldSpec("efficiency", "-", required=False, default=1.0, min_value=0.0, exclusive_min=True, max_value=1.0),
                FieldSpec("efficiency_basis", "-", kind="str", required=False, default="ideal", choices=("ideal", "assumed")),
            ),
            output_fields=(
                FieldSpec("reduction_ratio", "-"),
                FieldSpec("output_speed", "rad/s"),
                FieldSpec("output_speed_magnitude", "rad/s"),
                FieldSpec("direction_reversed", "-", kind="bool"),
                FieldSpec("input_power", "W"),
                FieldSpec("output_power", "W"),
                FieldSpec("power_loss", "W"),
                FieldSpec("ideal_output_torque", "N*m"),
                FieldSpec("output_torque", "N*m"),
            ),
            assumptions=(
                "Rigid conjugate tooth ratio (no backlash, compliance, or tooth deflection)",
                "External meshes reverse rotation; internal meshes preserve rotation",
                "Efficiency < 1 is a user-ASSUMED lumped loss factor, never a simulated tribological prediction",
            ),
            applicability_range="Forward driving (input_torque * input_speed >= 0); 0 < efficiency <= 1",
            limitations=(
                "Arithmetic/kinematic propagation only: does NOT establish tooth bending/contact stress (AGMA/ISO 6336), "
                "fatigue life, thermal rating, lubrication regime, or measured efficiency",
            ),
            validation_tier=ValidationTier.ANALYTICAL_BENCHMARK,
            benchmark_ids=("MEC-01",),
        ),
        solve_gear_train,
    )

    # ── MEC-03a: Linear spring statics ──
    reg.register(
        SolverDescriptor(
            solver_id="mechanism.spring.linear",
            version=VERSION,
            domain=SolverDomain.LINEAR_STATICS,
            capability="hookean_spring_single_series_parallel",
            method="hooke_closed_form",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("arrangement", "-", kind="str", required=False, default="single", choices=("single", "series", "parallel")),
                FieldSpec("stiffness", "N/m", required=False, min_value=0.0, exclusive_min=True),
                FieldSpec("stiffnesses", "-", kind="object", required=False),
                FieldSpec("displacement", "m"),
                FieldSpec("preload_force", "N", required=False, default=0.0),
            ),
            output_fields=(
                FieldSpec("equivalent_stiffness", "N/m"),
                FieldSpec("elastic_force", "N"),
                FieldSpec("force", "N"),
                FieldSpec("strain_energy", "J"),
            ),
            assumptions=(
                "Linear Hookean rate F_elastic = k*x about free length (preload excluded from strain energy)",
                "Massless spring, quasi-static loading within elastic limit",
            ),
            applicability_range="k > 0; small/moderate deflection before coil bind or yielding",
            limitations=("No spring surge, coil-bind check, buckling, or fatigue; helical spring rate k = G d^4/(8 D^3 N_a) must be supplied separately",),
            validation_tier=ValidationTier.ANALYTICAL_BENCHMARK,
            benchmark_ids=("MEC-03",),
        ),
        _spring_guarded,
    )

    # ── MEC-03b: Spring-mass-damper transient (RK4 vs exact LTI solution) ──
    reg.register(
        SolverDescriptor(
            solver_id="dynamics.spring_mass.rk4",
            version=VERSION,
            domain=SolverDomain.RIGID_BODY,
            capability="linear_spring_mass_damper_free_vibration",
            method="rk4",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("mass", "kg", min_value=0.0, exclusive_min=True),
                FieldSpec("stiffness", "N/m", min_value=0.0, exclusive_min=True),
                FieldSpec("damping", "N*s/m", required=False, default=0.0, min_value=0.0),
                FieldSpec("initial_displacement", "m", required=False, default=0.0),
                FieldSpec("initial_velocity", "m/s", required=False, default=0.0),
                FieldSpec("duration", "s", min_value=0.0, exclusive_min=True),
                FieldSpec("time_step", "s", min_value=0.0, exclusive_min=True),
            ),
            output_fields=(
                FieldSpec("final_displacement", "m"),
                FieldSpec("final_velocity", "m/s"),
                FieldSpec("analytic_displacement", "m"),
                FieldSpec("analytic_velocity", "m/s"),
                FieldSpec("displacement_error", "m"),
                FieldSpec("natural_frequency", "Hz"),
                FieldSpec("damping_ratio", "-"),
                FieldSpec("dissipated_energy", "J"),
                FieldSpec("steps", "-", kind="int"),
            ),
            discretization_controls=("time_step [s]",),
            assumptions=(
                "1-DOF linear time-invariant m x'' + c x' + k x = 0 with viscous damping c >= 0",
                "Classical RK4 state integration; trapezoidal quadrature for Rayleigh viscous dissipation",
            ),
            applicability_range="lambda_max * dt <= 0.5; all damping ratios zeta >= 0 (under/critical/overdamped)",
            limitations=("No Coulomb dry friction, nonlinear stiffness, or base excitation",),
            validation_tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            benchmark_ids=("MEC-03",),
            resource_estimator=_time_estimate,
        ),
        solve_spring_mass_rk4,
    )

    # ── MEC-02a: Analytical cantilever (Euler-Bernoulli / Timoshenko) ──
    beam_geom_mat = (
        FieldSpec("length", "m", min_value=0.0, exclusive_min=True, max_value=1e4),
        FieldSpec("width", "m", min_value=0.0, exclusive_min=True, max_value=1e3),
        FieldSpec("height", "m", min_value=0.0, exclusive_min=True, max_value=1e3),
        FieldSpec("youngs_modulus", "Pa", min_value=0.0, exclusive_min=True, max_value=1e13),
        FieldSpec("poisson_ratio", "-", min_value=-0.999999, max_value=0.499999),
    )
    beam_loads = (
        FieldSpec("tip_force", "N", required=False, default=0.0),
        FieldSpec("distributed_load", "N/m", required=False, default=0.0),
    )
    display_spec = FieldSpec("display_scale", "-", required=False, default=1.0, min_value=0.0, exclusive_min=True, max_value=1e12)
    reg.register(
        SolverDescriptor(
            solver_id="beam.cantilever.analytic",
            version="1.0.1",
            domain=SolverDomain.LINEAR_STATICS,
            capability="cantilever_rectangular_euler_bernoulli_timoshenko",
            method="closed_form_beam_superposition",
            status=CapabilityStatus.AVAILABLE,
            input_fields=beam_geom_mat + beam_loads + (
                FieldSpec("theory", "-", kind="str", required=False, default="euler_bernoulli", choices=("euler_bernoulli", "timoshenko")),
                display_spec,
            ),
            output_fields=(
                FieldSpec("tip_deflection", "m"),
                FieldSpec("max_abs_deflection", "m", min_value=0.0),
                FieldSpec("bending_deflection", "m"),
                FieldSpec("shear_deflection", "m"),
                FieldSpec("root_bending_moment", "N*m"),
                FieldSpec("max_bending_stress", "Pa", min_value=0.0),
            ),
            boundary_conditions=("clamped at x=0", "free at x=L"),
            material_fields=("youngs_modulus [Pa]", "poisson_ratio [-]"),
            assumptions=(
                "Prismatic homogeneous isotropic linear-elastic rectangular beam",
                "Small deflections and rotations (linear 1D beam kinematics)",
                "Plane sections remain plane; Timoshenko uses constant shear correction kappa = 5/6",
                "Tip load applied through shear center (no torsion); UDL uniform over full span",
            ),
            applicability_range="L/h >= 3 (L/h >= 10 recommended for Euler-Bernoulli < ~1% shear error); |delta_max| << L",
            limitations=(
                "Ignores stress concentration at clamped root (Saint-Venant boundary layer ~ h from root), "
                "cross-section warping, self-weight unless included in distributed_load, and plasticity",
            ),
            validation_tier=ValidationTier.ANALYTICAL_BENCHMARK,
            benchmark_ids=("MEC-02",),
        ),
        solve_cantilever_analytic,
    )

    # ── MEC-02b: Discretized Hermite cubic FE statics ──
    reg.register(
        SolverDescriptor(
            solver_id="beam.cantilever.fe_static",
            version="1.0.1",
            domain=SolverDomain.LINEAR_STATICS,
            capability="cantilever_hermite_cubic_fe_static",
            method="hermite_cubic_fe_banded_b3_jacobi_cholesky",
            status=CapabilityStatus.AVAILABLE,
            input_fields=beam_geom_mat + beam_loads + (
                FieldSpec("element_count", "-", kind="int", required=False, default=8, min_value=1, max_value=MAX_BEAM_STATIC_ELEMENTS),
                display_spec,
            ),
            output_fields=(
                FieldSpec("tip_deflection", "m"),
                FieldSpec("analytic_tip_deflection", "m"),
                FieldSpec("reaction_force", "N"),
                FieldSpec("reaction_moment", "N*m"),
                FieldSpec("recovered_root_stress", "Pa"),
                FieldSpec("analytic_root_stress", "Pa"),
                FieldSpec("root_stress_error", "Pa"),
                FieldSpec("free_dofs", "-", kind="int"),
            ),
            boundary_conditions=("clamped at x=0 (w=0, theta=0)", "free at x=L"),
            material_fields=("youngs_modulus [Pa]", "poisson_ratio [-]"),
            discretization_controls=("element_count [-]",),
            assumptions=(
                "2-node C1 Hermite cubic Euler-Bernoulli beam elements with consistent UDL load vector",
                "Rotationally scaled DOFs [w, h_e*theta]; clamped DOFs eliminated exactly; O(N) banded (b=3) Jacobi-equilibrated Cholesky",
                "Nodal displacements & support reactions are superconvergent (exact for EB); "
                "element-curvature root stress has mesh-dependent discretization error under UDL",
            ),
            applicability_range="Euler-Bernoulli slender beam (L/h >= 10 recommended); 1 <= element_count <= 512",
            limitations=("No transverse shear deformation, torsion, axial coupling, large deflection or contact",),
            validation_tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            benchmark_ids=("MEC-02",),
            resource_estimator=lambda inp: ResourceEstimate(
                peak_ram_bytes=8 * 1024 * 1024 + 1024 * int(inp.get("element_count", 8))
            ),
        ),
        solve_cantilever_fe_static,
    )

    # ── MEC-02c / Vibration: Consistent-mass Hermite FE modal (separate MODAL entry) ──
    reg.register(
        SolverDescriptor(
            solver_id="beam.cantilever.fe_modal",
            version="1.0.1",
            domain=SolverDomain.MODAL,
            capability="undamped_cantilever_euler_bernoulli_eigenfrequencies",
            method="hermite_cubic_consistent_mass+cholesky_reduce_jacobi_eigh",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("length", "m", min_value=0.0, exclusive_min=True, max_value=1e4),
                FieldSpec("width", "m", min_value=0.0, exclusive_min=True, max_value=1e3),
                FieldSpec("height", "m", min_value=0.0, exclusive_min=True, max_value=1e3),
                FieldSpec("youngs_modulus", "Pa", min_value=0.0, exclusive_min=True, max_value=1e13),
                FieldSpec("density", "kg/m^3", min_value=0.0, exclusive_min=True, max_value=5e4),
                FieldSpec("element_count", "-", kind="int", required=False, default=16, min_value=1, max_value=MAX_BEAM_MODAL_ELEMENTS),
                FieldSpec("num_modes", "-", kind="int", required=False, default=3, min_value=1, max_value=10),
            ),
            output_fields=(
                FieldSpec("first_frequency", "Hz"),
                FieldSpec("exact_first_frequency", "Hz"),
                FieldSpec("first_frequency_rel_error", "-"),
                FieldSpec("frequencies", "Hz", kind="object"),
                FieldSpec("exact_frequencies", "Hz", kind="object"),
                FieldSpec("free_dofs", "-", kind="int"),
            ),
            boundary_conditions=("clamped at x=0", "free at x=L"),
            material_fields=("youngs_modulus [Pa]", "density [kg/m^3]"),
            discretization_controls=("element_count [-]",),
            assumptions=(
                "Undamped free vibration (no structural/aerodynamic damping; damping_ratio is NOT predicted)",
                "Consistent mass matrix (frequencies converge from above at O(h^4) toward exact Euler-Bernoulli roots)",
                "Reference roots solve cos(beta*L) + sech(beta*L) = 0 to < 1e-13 (Blevins Table 8.1)",
            ),
            applicability_range="1 <= element_count <= 64; num_modes <= min(10, 2*element_count); L/h >= 10 for EB validity",
            limitations=(
                "Excludes rotary inertia & shear deformation (Timoshenko correction lowers higher modes of stocky beams); "
                "no prestress, attached tip mass, or damping",
            ),
            validation_tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            benchmark_ids=("MEC-02", "MOD-01"),
            resource_estimator=lambda inp: _dense_estimate(inp, "element_count", 2, bytes_per_dof2=96.0),
        ),
        solve_cantilever_fe_modal,
    )

    # ── ELEC-01: DC Modified Nodal Analysis ──
    reg.register(
        SolverDescriptor(
            solver_id="electrical.mna.dc",
            version="1.0.1",
            domain=SolverDomain.ELECTRICAL,
            capability="linear_dc_resistive_network_mna",
            method="modified_nodal_analysis+partial_pivot_lu",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("components", "-", kind="object"),
                FieldSpec("allow_negative_resistance", "-", kind="bool", required=False, default=False),
            ),
            output_fields=(
                FieldSpec("node_voltages", "V", kind="object"),
                FieldSpec("voltage_source_currents", "A", kind="object"),
                FieldSpec("max_kcl_residual", "A"),
                FieldSpec("resistor_dissipation", "W"),
                FieldSpec("source_delivered_power", "W"),
            ),
            boundary_conditions=("ground node 0 = 0 V",),
            assumptions=(
                "Lumped linear DC steady state (quasi-static; no capacitive/inductive storage)",
                "Ideal independent voltage/current sources; node 0 is 0 V reference",
                "Current source I n1 n2 drives current from n1 to n2 (SPICE sign convention)",
            ),
            applicability_range="<= 2000 components, dense MNA dimension <= 512; every subnetwork needs DC path to ground",
            limitations=(
                "No semiconductor devices (diodes/BJT/MOSFET), AC phasors, transient RC/RLC, or temperature coefficients; "
                "parallel ideal voltage sources without series resistance are singular by definition",
            ),
            validation_tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            benchmark_ids=("ELEC-01",),
            resource_estimator=lambda inp: ResourceEstimate(
                peak_ram_bytes=16 * 1024 * 1024 + 512 * len(inp.get("components", [])) ** 2 * 8
            ),
        ),
        solve_mna_dc,
    )

    # ── THM-01: Steady 1D conduction / fin FV ──
    reg.register(
        SolverDescriptor(
            solver_id="thermal.conduction_1d.steady_fv",
            version="1.0.1",
            domain=SolverDomain.THERMAL,
            capability="steady_1d_conduction_with_generation_and_fin_convection",
            method="node_centered_conservative_fv+thomas_tridiagonal",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("length", "m", min_value=0.0, exclusive_min=True, max_value=1e4),
                FieldSpec("area", "m^2", min_value=0.0, exclusive_min=True, max_value=1e4),
                FieldSpec("conductivity", "W/(m*K)", min_value=0.0, exclusive_min=True, max_value=1e6),
                FieldSpec("perimeter", "m", required=False, default=0.0, min_value=0.0),
                FieldSpec("volumetric_heat", "W/(m^3)", required=False, default=0.0),
                FieldSpec("side_convection_coeff", "W/(m^2*K)", required=False, default=0.0, min_value=0.0),
                FieldSpec("ambient_temperature", "K", required=False, default=293.15, min_value=0.0),
                FieldSpec("left_bc", "-", kind="object"),
                FieldSpec("right_bc", "-", kind="object"),
                FieldSpec("element_count", "-", kind="int", required=False, default=100, min_value=1, max_value=MAX_THERMAL_NODES - 1),
            ),
            output_fields=(
                FieldSpec("max_temperature", "K"),
                FieldSpec("min_temperature", "K"),
                FieldSpec("left_heat_in", "W", description="Signed heat rate INTO domain at x=0 (negative = heat rejected out)"),
                FieldSpec("right_heat_in", "W", description="Signed heat rate INTO domain at x=L (negative = heat rejected out)"),
                FieldSpec("generated_power", "W"),
                FieldSpec("side_convection_loss", "W"),
                FieldSpec("energy_imbalance", "W"),
                FieldSpec("temperatures", "K", kind="object"),
            ),
            boundary_conditions=("dirichlet [K]", "heat_flux (inward W/m^2)", "convection (h [W/m^2K], fluid T [K])", "adiabatic"),
            material_fields=("conductivity [W/(m*K)]",),
            discretization_controls=("element_count [-]",),
            assumptions=(
                "Steady state, constant isotropic thermal conductivity, uniform cross-section A",
                "1D temperature field (Biot number h*(A/P)/k << 1 when side convection active)",
                "Linear convection Newton's law q = h*A_surf*(T - T_amb); no radiation or contact resistance",
            ),
            applicability_range="element_count <= 20000; requires at least one temperature anchor (Dirichlet, end/side convection)",
            limitations=("No transient heat capacity, temperature-dependent k(T), radiation T^4, or 2D/3D spreading resistance",),
            validation_tier=ValidationTier.CONVERGENCE_ROBUSTNESS,
            benchmark_ids=("THM-01",),
            resource_estimator=lambda inp: ResourceEstimate(
                peak_ram_bytes=8 * 1024 * 1024 + 64 * (int(inp.get("element_count", 100)) + 1)
            ),
        ),
        solve_conduction_1d_steady,
    )

    # ── FLU-01: Circular pipe Darcy-Weisbach pressure loss ──
    reg.register(
        SolverDescriptor(
            solver_id="fluids.pipe.darcy_weisbach",
            version=VERSION,
            domain=SolverDomain.FLUIDS,
            capability="incompressible_circular_pipe_friction_pressure_drop",
            method="darcy_weisbach+poiseuille/blasius/colebrook_newton",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(
                FieldSpec("length", "m", min_value=0.0, exclusive_min=True, max_value=1e6),
                FieldSpec("diameter", "m", min_value=0.0, exclusive_min=True, max_value=100.0),
                FieldSpec("volumetric_flow", "m^3/s", min_value=0.0, exclusive_min=True),
                FieldSpec("density", "kg/m^3", min_value=0.0, exclusive_min=True, max_value=3e4),
                FieldSpec("dynamic_viscosity", "Pa*s", min_value=0.0, exclusive_min=True, max_value=1e4),
                FieldSpec("roughness", "m", required=False, default=0.0, min_value=0.0),
                FieldSpec("gravity", "m/s^2", required=False, default=STANDARD_GRAVITY_M_S2, min_value=0.0, exclusive_min=True),
                FieldSpec("turbulent_correlation", "-", kind="str", required=False, default="auto", choices=("auto", "blasius", "colebrook")),
                FieldSpec("transition_policy", "-", kind="str", required=False, default="reject", choices=("reject", "linear_interpolate")),
            ),
            output_fields=(
                FieldSpec("velocity", "m/s"),
                FieldSpec("reynolds_number", "-"),
                FieldSpec("flow_regime", "-", kind="str"),
                FieldSpec("correlation_used", "-", kind="str"),
                FieldSpec("darcy_friction_factor", "-"),
                FieldSpec("pressure_drop", "Pa"),
                FieldSpec("head_loss", "m"),
                FieldSpec("friction_power_loss", "W"),
            ),
            material_fields=("density [kg/m^3]", "dynamic_viscosity [Pa*s]"),
            assumptions=(
                "Steady, incompressible, Newtonian, fully developed flow in a straight circular pipe of constant diameter",
                "Isothermal properties supplied at bulk fluid state; excludes minor losses (fittings, entrance/exit) and elevation change",
                "Laminar exact (Re<2300); Blasius empirical smooth 4000<Re<=1e5; Colebrook-White turbulent otherwise",
            ),
            applicability_range="eps/D < 0.05; transition 2300<=Re<=4000 rejected unless explicitly interpolated (high uncertainty)",
            limitations=(
                "1D friction correlation only — NOT 3D CFD; empirical turbulent f_D carries ~5-10% physical uncertainty "
                "independent of 1e-13 algebraic solver residual; non-circular ducts require hydraulic-diameter correction",
            ),
            validation_tier=ValidationTier.REFERENCE_BENCHMARK,
            benchmark_ids=("FLU-01",),
        ),
        solve_pipe_pressure_loss,
    )

    # ── Explicit UNAVAILABLE entries: separate registry entries per WP6 acceptance ──
    unavailable_specs = (
        (
            "structural.fatigue.sn",
            SolverDomain.FATIGUE,
            "fatigue_life_sn_mean_stress",
            "Requires traceable material S-N curves (standard, R-ratio, surface/reliability factors) and "
            "validated rainflow + mean-stress correction fixture (e.g. published Goodman diagram benchmark).",
            FailureCode.UNSUPPORTED_CAPABILITY,
        ),
        (
            "structural.nonlinear.material_plasticity",
            SolverDomain.NONLINEAR,
            "nonlinear_elastoplastic_constitutive",
            "Requires validated J2 plasticity return-mapping patch tests and published necking/hinge benchmarks.",
            FailureCode.UNSUPPORTED_CAPABILITY,
        ),
        (
            "mechanics.contact.friction",
            SolverDomain.NONLINEAR,
            "contact_normal_penalty_and_coulomb_friction",
            "Contact and friction require separate Hertzian/analytic punch fixtures, penetration convergence, "
            "and stick-slip conservation checks before enabling.",
            FailureCode.UNSUPPORTED_CAPABILITY,
        ),
        (
            "structural.geometric.large_deflection",
            SolverDomain.NONLINEAR,
            "geometrically_nonlinear_finite_strain",
            "Requires co-rotational/total-Lagrangian benchmark (e.g. cantilever under follower/end moment) before enabling.",
            FailureCode.UNSUPPORTED_CAPABILITY,
        ),
        (
            "fluids.cfd.navier_stokes_3d",
            SolverDomain.FLUIDS,
            "three_dimensional_external_internal_cfd",
            "No validated 3D CFD mesh/BC/turbulence adapter in this build; OpenFOAM/SU2 are optional external "
            "candidates requiring separate lid-driven cavity / pipe / drag verification gates.",
            FailureCode.SOLVER_UNAVAILABLE,
        ),
        (
            "thermal.transient_3d.radiation",
            SolverDomain.THERMAL,
            "three_dimensional_transient_conduction_radiation",
            "Only validated 1D steady conduction is registered; 3D transient/radiation requires view-factor and "
            "lumped/1D transient analytical fixtures before release.",
            FailureCode.UNSUPPORTED_CAPABILITY,
        ),
        (
            "coupled.thermo_mechanical.loss_to_heat",
            SolverDomain.COUPLED,
            "coupled_mechanical_loss_thermal_structural",
            "Coupled motor/gearbox loss -> thermal -> thermal-stress requires validated power-port units, "
            "sample timing, and steady/transient energy conservation fixtures (Plan 05E gate).",
            FailureCode.UNSUPPORTED_CAPABILITY,
        ),
    )
    for sid, dom, cap, reason, code in unavailable_specs:
        reg.register(
            SolverDescriptor(
                solver_id=sid,
                version="0.0.0",
                domain=dom,
                capability=cap,
                method="none",
                status=CapabilityStatus.UNAVAILABLE,
                input_fields=(),
                output_fields=(),
                limitations=("Deliberately unavailable until its dedicated validation fixture passes",),
                unavailable_reason=reason,
                unavailable_code=code,
            )
        )


def _spring_guarded(inp: Mapping[str, Any], ctx):
    if inp["arrangement"] == "single":
        if inp.get("stiffness") is None:
            from .errors import SolverError

            raise SolverError(FailureCode.INVALID_INPUT, "stiffness is required when arrangement='single'", field="stiffness")
        if inp.get("stiffnesses") is not None:
            from .errors import SolverError

            raise SolverError(FailureCode.INVALID_INPUT, "stiffnesses is only valid for series/parallel", field="stiffnesses")
    return solve_linear_spring(inp, ctx)
