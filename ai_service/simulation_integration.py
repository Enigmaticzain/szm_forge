#!/usr/bin/env python3
"""
Simulation Integration Layer for SZM Forge (Plan 04 WP1/WP7/WP8 contained).

Connects validated 1D reference solvers (`solvers` package) and reports external
3D solver availability honestly:
- Validated 1D paths (`cantilever_beam`, `axial_bar`, `conduction_1d_slab`,
  `circular_pipe`) execute through `solvers.get_default_registry()` with SI
  normalization, conservation checks, provenance and justified warnings.
- 3D FEA / 3D thermal / 3D CFD without a verified mesh-BC-material adapter return
  `success=False, converged=False` with an explicit `error_code`. Zero fabricated
  deflections, frequencies, mesh counts, default table legs, or pressure drops.
- Legacy display fields (`max_stress` [MPa], `max_deflection` [mm]) are paired
  with an explicit `units` map AND canonical `si_outputs` [Pa, m, K, Pa, m^3/s, Hz].
"""

import json
import logging
import math
import os
import shutil
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from solvers import FailureCode, SolverError, get_default_registry

logger = logging.getLogger(__name__)


class SimulationType(Enum):
    """Types of simulations"""
    STRUCTURAL = "structural"
    THERMAL = "thermal"
    FLUID = "fluid"
    ELECTROMAGNETIC = "electromagnetic"
    VIBRATION = "vibration"
    COUPLED = "coupled"


class SolverType(Enum):
    """Simulation solver types"""
    FREECAD = "freecad"
    OPENFOAM = "openfoam"
    CODE_ASTER = "code_aster"
    CALCULIX = "calculix"
    ELMER = "elmer"
    SU2 = "su2"
    ANSYS = "ansys"
    COMSOL = "comsol"
    SZM_CPP_ENGINE = "szm_cpp_engine"
    PLAN04_REFERENCE = "plan04_reference"


@dataclass
class SimulationInputs:
    """Inputs for a simulation (legacy adapter boundary; SI preferred via explicit *_pa/*_m keys)."""
    component_name: str
    geometry_file: str  # CAD file path
    material: str
    material_properties: Dict[str, float]
    loads: Dict[str, float]  # force, pressure, temperature, etc.
    boundary_conditions: Dict[str, Any]
    mesh_settings: Dict[str, Any] = field(default_factory=dict)
    simulation_type: SimulationType = SimulationType.STRUCTURAL
    solver: SolverType = SolverType.CODE_ASTER
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SimulationOutputs:
    """Results from simulation.

    Legacy scalar units (declared in `units`): max_stress [MPa], max_deflection [mm],
    max_temperature [K], pressure_drop [Pa], flow_rate [m^3/s], first_natural_frequency [Hz].
    `si_outputs` always holds canonical SI values [Pa, m, K, Pa, m^3/s, Hz].
    On any failure (`success=False`), numeric outputs remain 0.0 and are NOT valid data.
    """
    component_name: str
    simulation_type: SimulationType
    solver: SolverType

    # Results (legacy display units: MPa / mm; see `si_outputs` for Pa / m)
    max_stress: float = 0.0
    max_strain: float = 0.0
    max_deflection: float = 0.0
    min_safety_factor: float = 0.0  # 0.0 when unknown or failed (fail-closed; never default 1.0)
    first_natural_frequency: float = 0.0
    max_temperature: float = 0.0
    pressure_drop: float = 0.0
    flow_rate: float = 0.0

    # Overall status
    converged: bool = False
    success: bool = False
    error_message: str = ""
    error_code: str = ""
    model_scope: str = "unexecuted"

    # Raw data
    nodal_stresses: Optional[List[float]] = None
    nodal_displacements: Optional[List[float]] = None
    nodal_temperatures: Optional[List[float]] = None

    # Timing & provenance
    mesh_elements: int = 0
    computation_time_seconds: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    validation_tier: int = 0
    units: Dict[str, str] = field(
        default_factory=lambda: {
            "max_stress": "MPa",
            "max_deflection": "mm",
            "max_temperature": "K",
            "pressure_drop": "Pa",
            "flow_rate": "m^3/s",
            "first_natural_frequency": "Hz",
            "min_safety_factor": "-",
        }
    )
    si_outputs: Dict[str, float] = field(default_factory=dict)
    provenance: Optional[Dict[str, Any]] = None
    assumptions: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    disclaimer: str = (
        "Engineering estimate/reference solution only; does NOT certify structural safety, "
        "code compliance, or fitness for service."
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.success,
            "component": self.component_name,
            "simulation_type": self.simulation_type.value,
            "solver": self.solver.value,
            "model_scope": self.model_scope,
            "max_stress": self.max_stress,
            "max_deflection": self.max_deflection,
            "min_safety_factor": self.min_safety_factor,
            "max_temperature": self.max_temperature,
            "pressure_drop": self.pressure_drop,
            "flow_rate": self.flow_rate,
            "first_natural_frequency": self.first_natural_frequency,
            "units": dict(self.units),
            "si_outputs": dict(self.si_outputs),
            "converged": self.converged,
            "success": self.success,
            "error_code": self.error_code or None,
            "error_message": self.error_message or None,
            "validation_tier": self.validation_tier,
            "mesh_elements": self.mesh_elements,
            "computation_time": self.computation_time_seconds,
            "provenance": self.provenance,
            "assumptions": list(self.assumptions),
            "warnings": list(self.warnings),
            "disclaimer": self.disclaimer,
        }


def _positive(props: Dict[str, Any], keys: tuple[str, ...], label: str, *, scale: float = 1.0) -> float:
    for k in keys:
        if k in props and props[k] is not None:
            val = float(props[k]) * scale
            if not math.isfinite(val) or val <= 0.0:
                raise SolverError(FailureCode.OUT_OF_RANGE, f"{label} ({k}) must be finite and > 0 (got {val})", field=k)
            return val
    raise SolverError(FailureCode.INVALID_INPUT, f"Missing required {label}; provide one of {list(keys)}", field=keys[0])


def _modulus_pa(props: Dict[str, Any], base: str, *, required: bool = True) -> Optional[float]:
    if f"{base}_pa" in props:
        return _positive(props, (f"{base}_pa",), base)
    if f"{base}_mpa" in props:
        return _positive(props, (f"{base}_mpa",), base, scale=1e6)
    if f"{base}_gpa" in props:
        return _positive(props, (f"{base}_gpa",), base, scale=1e9)
    if base in props and props[base] is not None:
        raw = float(props[base])
        if not math.isfinite(raw) or raw <= 0.0:
            raise SolverError(FailureCode.OUT_OF_RANGE, f"{base} must be finite and > 0", field=base)
        if raw < 1e7:
            raise SolverError(
                FailureCode.UNITS_MISMATCH,
                f"Ambiguous {base}={raw!r}: looks like MPa rather than Pa. "
                f"Pass {base}_pa or {base}_mpa explicitly to prevent unit errors.",
                field=base,
            )
        return raw
    if required:
        raise SolverError(FailureCode.INVALID_INPUT, f"Missing {base}_pa (or {base}_mpa / {base}_gpa)", field=f"{base}_pa")
    return None


class SimulationEngine:
    """
    Orchestrates validated 1D reference simulations and reports external 3D solver status.
    """

    def __init__(self, solver_paths: Optional[Dict[SolverType, str]] = None):
        self.solver_paths = solver_paths or self._detect_solvers()
        self.simulation_cache: Dict[str, SimulationOutputs] = {}
        self.available_solvers = self._detect_available_solvers()
        self.cpp_base_url = os.environ.get("SZM_CPP_API_URL", "http://127.0.0.1:8000").rstrip("/")
        logger.info(f"Simulation engine initialized; detected binaries: {self.available_solvers}")

    def _detect_solvers(self) -> Dict[SolverType, str]:
        solvers: Dict[SolverType, str] = {}
        binary_map = {
            SolverType.CALCULIX: ["ccx", "ccx_2.20", "ccx_2.17", "calculix"],
            SolverType.CODE_ASTER: ["as_run"],
            SolverType.OPENFOAM: ["simpleFoam"],
            SolverType.ELMER: ["ElmerSolver"],
            SolverType.SU2: ["SU2_CFD"],
        }
        for solver, candidates in binary_map.items():
            for binary in candidates:
                path = shutil.which(binary)
                if path:
                    solvers[solver] = path
                    break
        return solvers

    def _detect_available_solvers(self) -> List[str]:
        # Only validated in-process reference solvers are guaranteed runnable today.
        # External binaries detected on PATH are reported separately via `external_binaries_detected`.
        return [SolverType.PLAN04_REFERENCE.value]

    @property
    def external_binaries_detected(self) -> Dict[str, str]:
        return {s.value: p for s, p in self.solver_paths.items()}

    @staticmethod
    def _failure(
        inputs: SimulationInputs,
        sim_type: SimulationType,
        solver: SolverType,
        exc: SolverError,
        *,
        scope: str = "unexecuted",
    ) -> SimulationOutputs:
        return SimulationOutputs(
            component_name=inputs.component_name,
            simulation_type=sim_type,
            solver=solver,
            success=False,
            converged=False,
            error_code=exc.code.value,
            error_message=exc.message,
            model_scope=scope,
        )

    def run_structural_with_fallback(self, inputs: SimulationInputs) -> SimulationOutputs:
        """Run validated 1D idealization if explicitly specified; never fabricate 3D FEA."""
        return self._run_validated_structural_1d(inputs)

    def run_structural_analysis(
        self,
        inputs: SimulationInputs,
        solver: SolverType = SolverType.CODE_ASTER,
    ) -> SimulationOutputs:
        """Run structural analysis with explicit success/failure semantics (no forced success)."""
        logger.info(f"Running structural analysis for {inputs.component_name} via {solver.value}")
        if solver in (SolverType.PLAN04_REFERENCE, SolverType.FREECAD):
            # FREECAD enum was historically (mis)used for SfePy; SfePy has no validated
            # adapter here. Route explicit 1D idealizations only; otherwise fail clearly.
            return self._run_validated_structural_1d(inputs)
        if solver == SolverType.SZM_CPP_ENGINE:
            return self._run_cpp_backend_analysis(inputs)
        detected = self.solver_paths.get(solver)
        detail = (
            f"External binary detected at {detected}, but no validated mesh/BC/material adapter is bound to "
            "project geometry yet (Plan 04 WP7)."
            if detected
            else f"External solver {solver.value} is not installed and no validated adapter is bound."
        )
        return self._failure(
            inputs,
            SimulationType.STRUCTURAL,
            solver,
            SolverError(
                FailureCode.SOLVER_UNAVAILABLE,
                f"3D structural FEA via {solver.value} is unavailable: {detail} "
                "Former single-hex / hardcoded deflection & frequency placeholders have been removed. "
                "Use run_structural_with_fallback() with parameters={'idealization': 'cantilever_beam' | 'axial_bar', ...} "
                "for validated 1D analysis.",
            ),
            scope="3d_fea_unavailable",
        )

    def _run_validated_structural_1d(self, inputs: SimulationInputs) -> SimulationOutputs:
        params = inputs.parameters or {}
        idealization = params.get("idealization")
        try:
            if idealization == "cantilever_beam":
                E = _modulus_pa(inputs.material_properties, "youngs_modulus")
                nu = float(inputs.material_properties.get("poisson_ratio", 0.3))
                yield_pa = _modulus_pa(inputs.material_properties, "yield_strength", required=False)
                tip_force = float(inputs.loads.get("tip_force_n", -abs(float(inputs.loads.get("force", 0.0)))))
                udl = float(inputs.loads.get("distributed_load_n_m", 0.0))
                res = get_default_registry().solve_sync(
                    "beam.cantilever.analytic",
                    {
                        "length": _positive(params, ("length_m", "length"), "beam length [m]"),
                        "width": _positive(params, ("width_m", "width"), "beam width [m]"),
                        "height": _positive(params, ("height_m", "height"), "beam height [m]"),
                        "youngs_modulus": E,
                        "poisson_ratio": nu,
                        "tip_force": tip_force,
                        "distributed_load": udl,
                        "theory": params.get("theory", "euler_bernoulli"),
                    },
                    source_revision=str(params.get("source_revision", "standalone-simulation-integration")),
                )
                sigma_pa = float(res.outputs["max_bending_stress"])
                delta_m = float(res.outputs["max_abs_deflection"])
                sf = (yield_pa / sigma_pa) if (yield_pa and sigma_pa > 0.0) else 0.0
                warnings = list(res.quality.warnings)
                if not yield_pa:
                    warnings.append("Yield strength not supplied: min_safety_factor=0.0 (unknown, fail-closed).")
                else:
                    warnings.append("Safety factor uses peak nominal bending stress across the span (no Kt, fatigue, buckling or code factors).")
                return SimulationOutputs(
                    component_name=inputs.component_name,
                    simulation_type=SimulationType.STRUCTURAL,
                    solver=SolverType.PLAN04_REFERENCE,
                    max_stress=sigma_pa / 1e6,
                    max_strain=sigma_pa / E,
                    max_deflection=delta_m * 1e3,
                    min_safety_factor=sf,
                    converged=res.quality.converged,
                    success=True,
                    model_scope="1d_euler_bernoulli_or_timoshenko_cantilever",
                    nodal_displacements=list(res.fields["deflection_profile"].values),
                    computation_time_seconds=res.wall_time_s or 0.0,
                    validation_tier=res.validation_tier,
                    si_outputs={"max_stress": sigma_pa, "max_deflection": delta_m, "max_strain": sigma_pa / E},
                    provenance=res.provenance.to_dict(),
                    assumptions=list(res.assumptions),
                    warnings=warnings,
                )

            if idealization == "axial_bar":
                E = _modulus_pa(inputs.material_properties, "youngs_modulus")
                yield_pa = _modulus_pa(inputs.material_properties, "yield_strength", required=False)
                length = _positive(params, ("length_m", "length"), "bar length [m]")
                area = _positive(
                    {**params, **({"area_m2": inputs.loads["area"]} if "area" in inputs.loads else {})},
                    ("area_m2",),
                    "cross-sectional area [m^2]",
                )
                force = float(inputs.loads.get("force_n", inputs.loads.get("force", 0.0)))
                if not math.isfinite(force):
                    raise SolverError(FailureCode.INVALID_INPUT, "Axial force must be finite", field="force_n")
                sigma_pa = force / area
                strain = sigma_pa / E
                delta_m = strain * length
                sf = (yield_pa / abs(sigma_pa)) if (yield_pa and sigma_pa != 0.0) else 0.0
                warnings = ["1D prismatic axial bar away from grips/holes; buckling NOT checked for compressive loads."]
                if force < 0.0:
                    warnings.append("Compressive axial load: Euler/flexural buckling may govern well below yield.")
                if not yield_pa:
                    warnings.append("Yield strength not supplied: min_safety_factor=0.0 (unknown, fail-closed).")
                prov = {
                    "solver_id": "mechanics.axial_bar.closed_form",
                    "solver_version": "1.0.0",
                    "contract_version": "1.0.0",
                    "source_revision": str(params.get("source_revision", "standalone-simulation-integration")),
                }
                return SimulationOutputs(
                    component_name=inputs.component_name,
                    simulation_type=SimulationType.STRUCTURAL,
                    solver=SolverType.PLAN04_REFERENCE,
                    max_stress=abs(sigma_pa) / 1e6,
                    max_strain=abs(strain),
                    max_deflection=abs(delta_m) * 1e3,
                    min_safety_factor=sf,
                    converged=True,
                    success=True,
                    model_scope="1d_prismatic_axial_bar",
                    validation_tier=2,
                    si_outputs={"max_stress": abs(sigma_pa), "max_deflection": abs(delta_m), "max_strain": abs(strain)},
                    provenance=prov,
                    assumptions=["Uniform axial stress sigma = F/A", "Linear elastic Hookean strain = sigma/E", "Small strain"],
                    warnings=warnings,
                )

            raise SolverError(
                FailureCode.INVALID_INPUT,
                "No validated structural idealization specified and 3D FEA adapter is unavailable. "
                "Provide parameters={'idealization': 'cantilever_beam', 'length_m', 'width_m', 'height_m', ...} "
                "or {'idealization': 'axial_bar', 'length_m', 'area_m2', ...} with explicit SI material keys "
                "(youngs_modulus_pa / youngs_modulus_mpa). Refusing to fabricate stress/deflection from force & area alone.",
            )
        except SolverError as exc:
            return self._failure(inputs, SimulationType.STRUCTURAL, SolverType.PLAN04_REFERENCE, exc)

    def run_thermal_analysis(
        self,
        inputs: SimulationInputs,
        solver: SolverType = SolverType.ELMER,
    ) -> SimulationOutputs:
        """Run validated steady 1D conduction when idealization='conduction_1d_slab'; else explicit failure."""
        logger.info(f"Running thermal analysis for {inputs.component_name}")
        params = inputs.parameters or {}
        try:
            if params.get("idealization") != "conduction_1d_slab":
                raise SolverError(
                    FailureCode.UNSUPPORTED_CAPABILITY,
                    "3D thermal analysis requires a validated geometry/BC adapter (Elmer/CalculiX). "
                    "Former T = 25 + (Q/k)*100 formula was dimensionally invalid and has been removed. "
                    "Provide parameters={'idealization': 'conduction_1d_slab', 'length_m', 'area_m2', "
                    "'left_bc': {...}, 'right_bc': {...}} and material_properties={'conductivity_w_mk': ...}.",
                )
            k = _positive(
                inputs.material_properties,
                ("conductivity_w_mk", "thermal_conductivity_w_mk", "thermal_conductivity"),
                "thermal conductivity [W/(m*K)]",
            )
            res = get_default_registry().solve_sync(
                "thermal.conduction_1d.steady_fv",
                {
                    "length": _positive(params, ("length_m",), "slab length [m]"),
                    "area": _positive(params, ("area_m2",), "slab area [m^2]"),
                    "conductivity": k,
                    "perimeter": float(params.get("perimeter_m", 0.0)),
                    "volumetric_heat": float(params.get("volumetric_heat_w_m3", 0.0)),
                    "side_convection_coeff": float(params.get("side_convection_w_m2k", 0.0)),
                    "ambient_temperature": float(params.get("ambient_k", 293.15)),
                    "left_bc": params.get("left_bc") or inputs.boundary_conditions.get("left_bc"),
                    "right_bc": params.get("right_bc") or inputs.boundary_conditions.get("right_bc"),
                    "element_count": int(params.get("element_count", inputs.mesh_settings.get("element_count", 100))),
                },
                source_revision=str(params.get("source_revision", "standalone-simulation-integration")),
            )
            tmax = float(res.outputs["max_temperature"])
            out = SimulationOutputs(
                component_name=inputs.component_name,
                simulation_type=SimulationType.THERMAL,
                solver=SolverType.PLAN04_REFERENCE,
                max_temperature=tmax,
                converged=res.quality.converged,
                success=True,
                model_scope="1d_steady_conduction_conservative_fv",
                nodal_temperatures=list(res.fields["temperature_profile"].values),
                mesh_elements=res.quality.element_count or 0,
                computation_time_seconds=res.wall_time_s or 0.0,
                validation_tier=res.validation_tier,
                si_outputs={"max_temperature": tmax},
                provenance=res.provenance.to_dict(),
                assumptions=list(res.assumptions),
                warnings=list(res.quality.warnings),
            )
            return out
        except SolverError as exc:
            return self._failure(inputs, SimulationType.THERMAL, SolverType.PLAN04_REFERENCE, exc)

    def run_fluid_analysis(
        self,
        inputs: SimulationInputs,
        solver: SolverType = SolverType.OPENFOAM,
    ) -> SimulationOutputs:
        """Run validated 1D Darcy-Weisbach pipe loss when idealization='circular_pipe'; else explicit failure."""
        logger.info(f"Running fluid analysis for {inputs.component_name}")
        params = inputs.parameters or {}
        try:
            if params.get("idealization") != "circular_pipe":
                raise SolverError(
                    FailureCode.UNSUPPORTED_CAPABILITY,
                    "3D CFD requires a validated OpenFOAM/SU2 mesh+BC+residual adapter (Plan 04 WP8). "
                    "Former hardcoded 2.5 kPa / 150 L/min placeholder has been removed. "
                    "Provide parameters={'idealization': 'circular_pipe', 'length_m', 'diameter_m', "
                    "'volumetric_flow_m3_s', 'density_kg_m3', 'dynamic_viscosity_pa_s'}.",
                )
            flow = float(params.get("volumetric_flow_m3_s", inputs.loads.get("flow_rate_m3_s", 0.0)))
            res = get_default_registry().solve_sync(
                "fluids.pipe.darcy_weisbach",
                {
                    "length": _positive(params, ("length_m",), "pipe length [m]"),
                    "diameter": _positive(params, ("diameter_m",), "pipe diameter [m]"),
                    "volumetric_flow": flow,
                    "density": _positive(params, ("density_kg_m3",), "fluid density [kg/m^3]"),
                    "dynamic_viscosity": _positive(params, ("dynamic_viscosity_pa_s",), "dynamic viscosity [Pa*s]"),
                    "roughness": float(params.get("roughness_m", 0.0)),
                    "turbulent_correlation": params.get("turbulent_correlation", "auto"),
                    "transition_policy": params.get("transition_policy", "reject"),
                },
                source_revision=str(params.get("source_revision", "standalone-simulation-integration")),
            )
            dp = float(res.outputs["pressure_drop"])
            return SimulationOutputs(
                component_name=inputs.component_name,
                simulation_type=SimulationType.FLUID,
                solver=SolverType.PLAN04_REFERENCE,
                pressure_drop=dp,
                flow_rate=flow,
                converged=res.quality.converged,
                success=True,
                model_scope="1d_incompressible_circular_pipe_darcy_weisbach",
                computation_time_seconds=res.wall_time_s or 0.0,
                validation_tier=res.validation_tier,
                si_outputs={"pressure_drop": dp, "flow_rate": flow},
                provenance=res.provenance.to_dict(),
                assumptions=list(res.assumptions),
                warnings=list(res.quality.warnings),
            )
        except SolverError as exc:
            return self._failure(inputs, SimulationType.FLUID, SolverType.PLAN04_REFERENCE, exc)

    def _run_cpp_backend_analysis(self, inputs: SimulationInputs) -> SimulationOutputs:
        """Query C++ /api/structural/solve — NEVER invent members, NEVER label heuristic as validated FEA."""
        members = (inputs.parameters or {}).get("members") or []
        if not members:
            return self._failure(
                inputs,
                SimulationType.STRUCTURAL,
                SolverType.SZM_CPP_ENGINE,
                SolverError(
                    FailureCode.INVALID_INPUT,
                    "No structural members supplied in inputs.parameters['members']; "
                    "refusing to inject a fabricated default table leg (mock_leg_1 removed).",
                ),
                scope="cpp_demo_screening",
            )
        material_id = inputs.material_properties.get("materialId") or inputs.material_properties.get("material_id")
        if not material_id:
            return self._failure(
                inputs,
                SimulationType.STRUCTURAL,
                SolverType.SZM_CPP_ENGINE,
                SolverError(FailureCode.INVALID_INPUT, "Explicit materialId is required (no silent MAT-STEEL-STRUCT default)"),
                scope="cpp_demo_screening",
            )
        load_kg = inputs.loads.get("loadKg")
        if load_kg is None or not math.isfinite(float(load_kg)) or float(load_kg) < 0.0:
            return self._failure(
                inputs,
                SimulationType.STRUCTURAL,
                SolverType.SZM_CPP_ENGINE,
                SolverError(FailureCode.INVALID_INPUT, "Explicit non-negative finite loads['loadKg'] is required"),
                scope="cpp_demo_screening",
            )

        payload = json.dumps({"members": members, "materialId": material_id, "loadKg": float(load_kg)}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.cpp_base_url}/api/structural/solve",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            return self._failure(
                inputs,
                SimulationType.STRUCTURAL,
                SolverType.SZM_CPP_ENGINE,
                SolverError(FailureCode.SOLVER_UNAVAILABLE, f"C++ engine request failed: {exc}"),
                scope="cpp_demo_screening",
            )

        if not data.get("ok"):
            return self._failure(
                inputs,
                SimulationType.STRUCTURAL,
                SolverType.SZM_CPP_ENGINE,
                SolverError(FailureCode.NOT_CONVERGED, f"C++ engine reported non-success: {data.get('error', data)}"),
                scope="cpp_demo_screening",
            )
        # Even when the C++ endpoint responds ok=True, StructuralSolveService uses an unvalidated
        # heuristic (loadShare + M=F*L/4). Report non-success for engineering validation so
        # batch learners / DesignValidator never record it as a proven safe envelope.
        out = self._failure(
            inputs,
            SimulationType.STRUCTURAL,
            SolverType.SZM_CPP_ENGINE,
            SolverError(
                FailureCode.UNSUPPORTED_CAPABILITY,
                "C++ /api/structural/solve uses an unvalidated heuristic screening model "
                "(proportional loadShare + M=F*L/4), not FEA. Withholding success/safety-factor "
                "until validated against beam/truss fixtures (Plan 04 WP1/WP7).",
            ),
            scope="cpp_demo_screening",
        )
        out.provenance = {"cpp_response_audit": data, "validated": False}
        out.warnings = ["Raw C++ screening response retained in provenance.cpp_response_audit for debugging only."]
        return out

    def run_coupled_analysis(
        self,
        inputs: SimulationInputs,
        analysis_types: Optional[List[SimulationType]] = None,
    ) -> List[SimulationOutputs]:
        """Coupled multiphysics is explicitly UNAVAILABLE until coupled conservation fixtures pass.

        Use `run_structural_analysis` / `run_thermal_analysis` individually for
        explicitly uncoupled single-physics 1D estimates.
        """
        requested = analysis_types or [SimulationType.STRUCTURAL, SimulationType.THERMAL]
        return [
            self._failure(
                inputs,
                SimulationType.COUPLED,
                SolverType.PLAN04_REFERENCE,
                SolverError(
                    FailureCode.UNSUPPORTED_CAPABILITY,
                    f"Coupled multiphysics {[t.value for t in requested]} is unavailable: "
                    "running independent single-physics formulas sequentially is NOT validated coupling "
                    "(no shared power/flux ports or coupled conservation fixture). See Plan 04 WP6 / Plan 05E.",
                ),
                scope="coupled_unavailable",
            )
        ]

    def check_constraints(self, outputs: SimulationOutputs, constraints: Dict[str, float]) -> Dict[str, bool]:
        """Check constraints against declared display units (MPa, mm, K, Pa). Fails closed on non-success."""
        checks: Dict[str, bool] = {"simulation_succeeded": outputs.success and outputs.converged}
        if not outputs.success:
            return checks
        if "max_stress" in constraints:
            checks["max_stress"] = outputs.max_stress <= constraints["max_stress"]
        if "max_deflection" in constraints:
            checks["max_deflection"] = outputs.max_deflection <= constraints["max_deflection"]
        if "min_safety_factor" in constraints:
            checks["min_safety_factor"] = outputs.min_safety_factor >= constraints["min_safety_factor"]
        if "max_temperature" in constraints:
            checks["max_temperature"] = outputs.max_temperature <= constraints["max_temperature"]
        return checks

    def get_summary_report(self, outputs: SimulationOutputs) -> str:
        """Generate human-readable simulation report (never prints zeroed outputs as valid results)."""
        lines = [
            f"=== Simulation Report: {outputs.component_name} ===",
            f"Type: {outputs.simulation_type.value}",
            f"Solver: {outputs.solver.value}",
            f"Model scope: {outputs.model_scope}",
            f"Status: {'SUCCESS (reference estimate)' if outputs.success else 'FAILED / UNAVAILABLE'}",
            f"Converged: {outputs.converged}",
            f"Validation tier: {outputs.validation_tier}",
        ]
        if outputs.success:
            if outputs.simulation_type == SimulationType.STRUCTURAL:
                lines += [
                    f"  Max Stress: {outputs.max_stress:.4f} MPa ({outputs.si_outputs.get('max_stress', 0.0):.6g} Pa)",
                    f"  Max Deflection: {outputs.max_deflection:.4f} mm ({outputs.si_outputs.get('max_deflection', 0.0):.6g} m)",
                    f"  Nominal Safety Factor: {outputs.min_safety_factor:.3f} ({'computed' if outputs.min_safety_factor > 0 else 'UNKNOWN — no yield strength'})",
                ]
            elif outputs.simulation_type == SimulationType.THERMAL:
                lines.append(f"  Max Temperature: {outputs.max_temperature:.3f} K")
            elif outputs.simulation_type == SimulationType.FLUID:
                lines.append(f"  Pressure Drop: {outputs.pressure_drop:.3f} Pa at Q={outputs.flow_rate:.6g} m^3/s")
            lines.append(f"  Computation Time: {outputs.computation_time_seconds:.4f}s")
        else:
            lines.append("  Results: NONE (no validated engineering outputs)")
        if outputs.error_message:
            lines.append(f"Error [{outputs.error_code}]: {outputs.error_message}")
        for w in outputs.warnings:
            lines.append(f"Warning: {w}")
        lines.append(f"Disclaimer: {outputs.disclaimer}")
        lines.append(f"Timestamp: {outputs.timestamp}")
        return "\n".join(lines) + "\n"

    def export_results(self, outputs: SimulationOutputs, filepath: str):
        """Export simulation results to strict JSON."""
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(outputs.to_dict(), f, indent=2, allow_nan=False)
        logger.info(f"Exported results to {filepath}")


class DesignValidator:
    """
    Validates designs against explicit user constraints and screening heuristics.
    Never certifies safety; fails closed when `outputs.success` is False.
    """

    def __init__(self, standards: Optional[Dict[str, Dict]] = None):
        self.standards = standards or self._load_default_standards()
        logger.info("Design validator initialized (screening checks only, not code certification)")

    def _load_default_standards(self) -> Dict[str, Dict]:
        return {
            "structural": {
                "min_safety_factor": 1.5,
                "max_deflection_ratio": 1 / 250,
                "fatigue_cycles": 1e6,
            },
            "thermal": {
                "max_temp_aluminum": 150,  # °C (legacy screening table)
                "max_temp_steel": 300,
                "max_temp_titanium": 400,
                "thermal_stress_limit": 100,  # MPa
            },
            "fluid": {
                "max_pressure_drop": 10,  # kPa (legacy screening table)
                "max_velocity": 5.0,  # m/s
            },
        }

    def validate_design(self, outputs: SimulationOutputs, constraints: Dict[str, float]) -> Dict[str, Any]:
        validation_report: Dict[str, Any] = {
            "component": outputs.component_name,
            "valid": False,
            "checks": {"simulation_succeeded": outputs.success and outputs.converged},
            "violations": [],
            "margin_of_safety": 0.0,
            "model_scope": outputs.model_scope,
            "disclaimer": outputs.disclaimer,
        }
        if not (outputs.success and outputs.converged):
            validation_report["violations"] = [
                f"simulation_not_successful:{outputs.error_code or 'UNKNOWN'}"
            ]
            return validation_report

        checks = self._check_structural(outputs, constraints) if outputs.simulation_type == SimulationType.STRUCTURAL else {}
        validation_report["checks"].update(checks)
        validation_report["checks"].update(self._check_thermal(outputs, constraints))
        validation_report["checks"].update(self._check_fluid(outputs, constraints))
        validation_report["valid"] = all(validation_report["checks"].values())
        validation_report["margin_of_safety"] = outputs.min_safety_factor if outputs.min_safety_factor > 0 else 0.0
        validation_report["violations"] = [k for k, passed in validation_report["checks"].items() if not passed]
        return validation_report

    def _check_structural(self, outputs: SimulationOutputs, constraints: Dict[str, float]) -> Dict[str, bool]:
        checks: Dict[str, bool] = {}
        if "max_stress" in constraints:
            checks["stress_limit"] = outputs.max_stress <= constraints["max_stress"]
        target_sf = constraints.get("min_safety_factor", self.standards["structural"]["min_safety_factor"])
        checks["safety_factor"] = outputs.min_safety_factor > 0.0 and outputs.min_safety_factor >= target_sf
        if "max_deflection" in constraints:
            checks["deflection_limit"] = outputs.max_deflection <= constraints["max_deflection"]
        return checks

    def _check_thermal(self, outputs: SimulationOutputs, constraints: Dict[str, float]) -> Dict[str, bool]:
        if outputs.simulation_type == SimulationType.THERMAL and "max_temperature" in constraints:
            return {"temp_limit": outputs.max_temperature <= constraints["max_temperature"]}
        return {}

    def _check_fluid(self, outputs: SimulationOutputs, constraints: Dict[str, float]) -> Dict[str, bool]:
        if outputs.simulation_type == SimulationType.FLUID and "max_pressure_drop" in constraints:
            return {"pressure_drop": outputs.pressure_drop <= constraints["max_pressure_drop"]}
        return {}
