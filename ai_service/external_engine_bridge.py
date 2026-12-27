from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import uvicorn
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ExternalEngineBridge")


@asynccontextmanager
async def _lifespan(app: FastAPI):
    yield
    global _PLAN04_SERVICE
    if globals().get("_PLAN04_SERVICE") is not None:
        _PLAN04_SERVICE.shutdown()
        _PLAN04_SERVICE = None


app = FastAPI(title="SZM Forge - External Engine Bridge", lifespan=_lifespan)

class CadImportRequest(BaseModel):
    file_path: str
    tolerance: float = Field(default=0.1, gt=0, le=100, allow_inf_nan=False)  # relative deflection

class CadBooleanRequest(BaseModel):
    a_path: str
    b_path: str
    operation: Literal["union", "difference"]
    tolerance: float = Field(default=0.1, gt=0, le=100, allow_inf_nan=False)

class CadExportRequest(BaseModel):
    model_data: str
    format: str # e.g. "STEP", "IGES"

class SimulationRequest(BaseModel):
    setup_json: str

class FEARequest(BaseModel):
    component_id: int
    force_n: float = 0.0
    area_m2: float = 0.0
    thickness_m: float = 0.0
    youngs_modulus_pa: float = 210e9
    yield_strength_pa: float = 250e6
    density_kg_m3: float = 7850.0
    # Plan 04: explicit validated 1D idealization (no silent 3D single-hex fallback).
    idealization: Optional[str] = None  # "cantilever_beam" | "axial_bar" | "cantilever_beam_fe" | "calculix_beam_proxy"
    length_m: Optional[float] = None
    width_m: Optional[float] = None
    height_m: Optional[float] = None
    poisson_ratio: float = 0.3
    poissons_ratio: Optional[float] = None
    element_count: int = 16
    source_revision: Optional[str] = None
    # Explicit Tet4 mesh contract for CalculiX FEA.
    mesh: Optional[dict] = None
    timeout_seconds: int = 120

class CadMeshRequest(BaseModel):
    """CAD B-Rep -> volumetric Tet4 mesh request (real Gmsh/OpenCASCADE)."""
    shape: str = "box"                  # "box" | "step"
    length_m: float = 0.10
    width_m: float = 0.05
    height_m: float = 0.02
    step_path: Optional[str] = None
    max_element_size_m: float = 0.01
    min_element_size_m: Optional[float] = None
    force_n: float = 1000.0
    force_direction: list[float] = [0.0, 0.0, -1.0]  # unit vectors are clipped to the total force
    youngs_modulus_pa: float = 210e9
    poissons_ratio: float = 0.3
    density_kg_m3: float = 7850.0
    yield_strength_pa: float = 250e6
    fixed_axis: str = "x"
    fixed_side: str = "min"
    loaded_axis: str = "x"
    loaded_side: str = "max"
    write_msh_path: Optional[str] = None

class UsdExportRequest(BaseModel):
    scene_json: str
    output_path: str = "/tmp/workspace_export.usda"

class FreeCADRequest(BaseModel):
    shape: str = "box"          # box | cylinder | sphere
    length: float = 0.1         # metres
    width: float = 0.05
    height: float = 0.02
    fillet_radius: float = 0.0  # 0 = no fillet
    output_path: str = "/tmp/szm_freecad_part.step"

class STEPAssemblyRequest(BaseModel):
    file_path: str

class AITrainRequest(BaseModel):
    data_dir: Optional[str] = None

class AIGenerateRequest(BaseModel):
    machine_type: str = "cnc_mill"
    # Plan 5 alias: clients may send {"type": ..., "parameters": {...}}
    type: Optional[str] = None
    count: int = 1
    parameters: Optional[Dict[str, Any]] = None
    capabilities: Optional[List[str]] = None

# ============================================================================
# THERMAL & MODAL ANALYSIS REQUEST MODELS (Plan 17)
# ============================================================================

class ThermalAnalysisRequest(BaseModel):
    component_id: int
    mode: str = "steady_state"  # steady_state validated (1D); transient -> 501
    ambient_temp_c: float = 20.0
    heat_input_w: float = 100.0
    boundary_conditions: dict = {}  # optional {"cold_side_temp_c": float}
    convection_coefficient: float = 10.0  # W/(m^2*K) on cold face when no Dirichlet temp given
    duration_seconds: float = 3600.0
    time_steps: int = 100
    material_properties: dict = {}  # MUST provide thermal_conductivity_w_mk explicitly
    geometry: Optional[dict] = None  # {"length_m": float, "area_m2": float, "element_count": int}
    source_revision: Optional[str] = None

class ModalAnalysisRequest(BaseModel):
    component_id: int
    num_modes: int = 10
    material_properties: dict = {}  # MUST provide youngs_modulus_pa and density_kg_m3 explicitly
    constraints: list = []  # must include "clamped_free" or "cantilever"
    min_frequency_hz: float = 0.0
    max_frequency_hz: float = 10000.0
    geometry: Optional[dict] = None  # {"length_m","width_m","height_m","element_count"}
    source_revision: Optional[str] = None

# ============================================================================
# CIRCUIT SIMULATION LAYER (Plan 19: Ngspice Electronics)
# ============================================================================

class CircuitSimulationRequest(BaseModel):
    component_id: int
    circuit_type: str = "dc"  # "dc" validated via Plan 04 MNA; "ac"/"transient" -> 501
    frequency_hz: float = 1000.0
    temperature_c: float = 27.0
    duration_seconds: float = 1.0
    time_steps: int = 100
    netlist: str = ""  # linear R/V/I SPICE netlist (parsed strictly; unsupported cards -> 501)
    components: list = []  # [{name, type, value, node1, node2}, ...]
    parameters: dict = {}
    source_revision: Optional[str] = None

def _default_ml_data_dir() -> str:
    """Repo machine_data/ directory, independent of the process cwd."""
    repo_data = Path(__file__).resolve().parent.parent / "machine_data"
    return str(repo_data) if repo_data.is_dir() else "./machine_data"


# Initialize ML Pipeline globally
try:
    from machine_learning_training import MachineLearningPipeline
    ml_pipeline = MachineLearningPipeline(_default_ml_data_dir())
except ImportError:
    logger.error("Could not import machine_learning_training")
    ml_pipeline = None

def _cad_call(function, *args):
    try:
        mesh = function(*args)
        return {"status": "success", "engine_used": "OpenCascade", "mesh": mesh}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        if isinstance(exc, _cad_kernel().KernelUnavailable):
            logger.exception("CAD kernel unavailable")
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        logger.exception("CAD operation failed")
        raise HTTPException(status_code=422, detail="OpenCascade could not process the CAD shape") from exc


def _cad_kernel():
    # When launched as external_engine_bridge:app from the repository root,
    # plain import cad_kernel resolves to the sketch package, not this bridge.
    if __package__:
        from . import cad_kernel
    else:
        try:
            from ai_service import cad_kernel
        except ModuleNotFoundError as exc:
            if exc.name != "ai_service":
                raise
            import cad_kernel  # Direct script from inside ai_service/
    return cad_kernel


@app.post("/cad/import")
def import_cad_model(request: CadImportRequest):
    return _cad_call(_cad_kernel().import_mesh, request.file_path, request.tolerance)


@app.post("/cad/boolean")
def boolean_cad_model(request: CadBooleanRequest):
    return _cad_call(_cad_kernel().boolean_mesh, request.a_path, request.b_path,
                     request.operation, request.tolerance)

@app.post("/cad/export")
async def export_cad_model(request: CadExportRequest):
    logger.info(f"Received request to export CAD model to {request.format}")
    # TODO: Integrate PythonOCC
    return {
        "status": "success",
        "file_path": f"/tmp/exported_model.{request.format.lower()}"
    }

# ============================================================================
# PLAN 04 VALIDATED SIMULATION ENDPOINTS (contained: zero fabricated outputs)
# ============================================================================
from typing import Optional
import asyncio
import json
import math
import os
import re
import tempfile
from starlette.concurrency import run_in_threadpool

from solvers import (
    FailureCode,
    PhysicsSimulationService,
    SolverError,
    ValidationTier,
    get_default_registry,
)

_PLAN04_SERVICE: Optional[PhysicsSimulationService] = None
_PLAN04_LOCK = __import__("threading").Lock()

_HTTP_STATUS_BY_CODE = {
    FailureCode.INVALID_INPUT: 422,
    FailureCode.UNITS_MISMATCH: 422,
    FailureCode.OUT_OF_RANGE: 422,
    FailureCode.SINGULAR_SYSTEM: 422,
    FailureCode.MESH_INVALID: 422,
    FailureCode.NOT_CONVERGED: 422,
    FailureCode.JOB_NOT_FOUND: 404,
    FailureCode.STALE_REVISION: 409,
    FailureCode.JOB_STATE_CONFLICT: 409,
    FailureCode.JOB_INTERRUPTED: 409,
    FailureCode.CANCELLED: 409,
    FailureCode.UNSUPPORTED_CAPABILITY: 501,
    FailureCode.SOLVER_UNAVAILABLE: 503,
    FailureCode.RESOURCE_LIMIT: 507,
    FailureCode.ADAPTER_PROTOCOL_ERROR: 502,
    FailureCode.OUTPUT_VALIDATION_FAILED: 500,
    FailureCode.SOLVER_INTERNAL_ERROR: 500,
}


def _raise_solver_http(exc: SolverError) -> None:
    raise HTTPException(status_code=_HTTP_STATUS_BY_CODE.get(exc.code, 422), detail=exc.to_dict())


def _get_plan04_service() -> PhysicsSimulationService:
    global _PLAN04_SERVICE
    if _PLAN04_SERVICE is None:
        with _PLAN04_LOCK:
            if _PLAN04_SERVICE is None:
                state_dir = os.environ.get(
                    "SZM_FORGE_SOLVER_STATE",
                    os.path.join(tempfile.gettempdir(), "szm_forge_plan04_state"),
                )
                _PLAN04_SERVICE = PhysicsSimulationService(state_dir)
    return _PLAN04_SERVICE


def _require_positive(mapping: dict, key: str, label: str) -> float:
    val = mapping.get(key)
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float)):
        raise SolverError(FailureCode.INVALID_INPUT, f"Explicit numeric {label} ({key}) is required", field=key)
    x = float(val)
    if not math.isfinite(x) or x <= 0.0:
        raise SolverError(FailureCode.OUT_OF_RANGE, f"{label} ({key}) must be finite and > 0 (got {x})", field=key)
    return x


def _solve_sync_offloaded(solver_id: str, inputs: dict, revision: str):
    return get_default_registry().solve_sync(solver_id, inputs, source_revision=revision)


@app.post("/simulation/run")
async def run_simulation(request: SimulationRequest):
    """Generic simulation entry point — requires explicit {solver_id, inputs, source_revision}."""
    try:
        setup = json.loads(request.setup_json)
    except json.JSONDecodeError as exc:
        _raise_solver_http(SolverError(FailureCode.INVALID_INPUT, f"setup_json is not valid JSON: {exc}"))
    if not isinstance(setup, dict):
        _raise_solver_http(SolverError(FailureCode.INVALID_INPUT, "setup_json must decode to a JSON object"))
    solver_id = setup.get("solver_id")
    inputs = setup.get("inputs")
    revision = setup.get("source_revision")
    if not isinstance(solver_id, str) or not isinstance(inputs, dict) or not isinstance(revision, str) or not revision.strip():
        _raise_solver_http(
            SolverError(
                FailureCode.INVALID_INPUT,
                "Legacy /simulation/run hardcoded CalculiX placeholder has been removed. "
                "setup_json must contain {'solver_id': str, 'inputs': {...}, 'source_revision': str}. "
                "See GET /api/plan04/capabilities for validated solver IDs.",
            )
        )
    try:
        result = await run_in_threadpool(_solve_sync_offloaded, solver_id, inputs, revision)
    except SolverError as exc:
        _raise_solver_http(exc)
    return {"status": "success", "engine_used": f"plan04.{solver_id}", "result_json": json.dumps(result.to_dict()), **result.to_dict()}


@app.post("/simulation/fea/run")
async def run_fea(request: FEARequest):
    """Run CalculiX on an explicit Tet4 mesh or Plan 04 validated 1D structural idealizations.

    Unmapped legacy component requests without a Tet4 mesh or explicit idealization
    return HTTP 422 rather than silently fabricating 3D results.
    """
    if request.mesh is not None or request.idealization in ("calculix_beam_proxy", "cantilever_beam_proxy"):
        try:
            from .calculix_fea import (
                CalculiXRunError,
                CalculiXUnavailable,
                FEAInputError,
                build_cantilever_beam_proxy,
                run_calculix,
                validate_static_model,
            )
        except ImportError:
            from calculix_fea import (
                CalculiXRunError,
                CalculiXUnavailable,
                FEAInputError,
                build_cantilever_beam_proxy,
                run_calculix,
                validate_static_model,
            )

        mesh_source = "client_mesh"
        poissons = request.poissons_ratio if request.poissons_ratio is not None else request.poisson_ratio
        revision = request.source_revision or f"component-{request.component_id}:unversioned"
        try:
            mesh_payload = request.mesh
            if mesh_payload is None:
                mesh_payload = build_cantilever_beam_proxy(
                    request.force_n, request.area_m2, request.thickness_m
                )
                mesh_source = "rectangular_beam_proxy"
            model = validate_static_model({
                **mesh_payload,
                "youngs_modulus_pa": request.youngs_modulus_pa,
                "poissons_ratio": poissons,
                "yield_strength_pa": request.yield_strength_pa,
                "density_kg_m3": request.density_kg_m3,
            })
            results = await run_in_threadpool(run_calculix, model, request.timeout_seconds)
        except FEAInputError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except CalculiXUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except CalculiXRunError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        logger.info(
            "[FEA] component=%s source=%s nodes=%d elements=%d max_stress=%.2f Pa displacement=%.6g m",
            request.component_id, mesh_source, len(model.nodes), len(model.elements),
            results["max_stress_pa"], results["max_displacement_m"],
        )
        return {
            "status": "success",
            "engine_used": "CalculiX",
            "component_id": request.component_id,
            "mesh_source": mesh_source,
            "source_revision": revision,
            "node_positions_m": model.nodes,
            "elements": model.elements,
            "solver_executable": "ccx",
            "exceeds_yield": results["stress_ratio"] > 1.0,
            "units": {"max_stress_pa": "Pa", "max_displacement_m": "m", "stress_ratio": "-"},
            **results,
        }

    try:
        if not math.isfinite(request.force_n):
            raise SolverError(FailureCode.INVALID_INPUT, "force_n must be finite", field="force_n")
        E = _require_positive({"E": request.youngs_modulus_pa}, "E", "Young's modulus [Pa]")
        yield_pa = _require_positive({"Sy": request.yield_strength_pa}, "Sy", "Yield strength [Pa]")
        revision = request.source_revision or f"component-{request.component_id}:unversioned"
        assumptions = [
            "yield_strength_pa defaults to 250 MPa on this endpoint unless explicitly supplied; verify against material certificate",
            "stress_ratio is NEVER clamped: values > 1.0 exceed nominal yield",
            "is_dangerous flags utilization > 0.8 (legacy field); exceeds_yield flags stress_ratio > 1.0",
        ]
        ideal = request.idealization
        if ideal is None:
            raise SolverError(
                FailureCode.INVALID_INPUT,
                "3D FEA of component_id requires a verified Tet4 'mesh' payload produced by /cad/mesh, "
                "or an explicit idealization ('cantilever_beam', 'cantilever_beam_fe', 'axial_bar', "
                "or 'cantilever_beam_proxy'). Unmapped scalar requests are rejected.",
            )
        if ideal in ("cantilever_beam", "cantilever_beam_fe"):
            dims = {
                "length_m": request.length_m,
                "width_m": request.width_m,
                "height_m": request.height_m,
            }
            missing = [k for k, v in dims.items() if v is None]
            if missing:
                raise SolverError(FailureCode.INVALID_INPUT, f"cantilever_beam requires {missing}", field=missing[0])
            length = _require_positive(dims, "length_m", "cantilever span [m]")
            width = _require_positive(dims, "width_m", "section width [m]")
            height = _require_positive(dims, "height_m", "section height [m]")
            tip_force = -abs(request.force_n)
            assumptions.append("force_n magnitude applied as downward tip point load (-Y) at x=L; clamped at x=0")
            solver_id = "beam.cantilever.fe_static" if ideal == "cantilever_beam_fe" else "beam.cantilever.analytic"
            poissons = request.poissons_ratio if request.poissons_ratio is not None else request.poisson_ratio
            inp = {
                "length": length, "width": width, "height": height,
                "youngs_modulus": E, "poisson_ratio": poissons, "tip_force": tip_force,
            }
            if ideal == "cantilever_beam_fe":
                inp["element_count"] = request.element_count
            res = await run_in_threadpool(_solve_sync_offloaded, solver_id, inp, revision)
            if ideal == "cantilever_beam_fe":
                sigma_pa = float(res.outputs["analytic_root_stress"])
                recovered_sigma_pa = float(res.outputs["recovered_root_stress"])
            else:
                sigma_pa = float(res.outputs["max_bending_stress"])
                recovered_sigma_pa = sigma_pa
            max_disp = abs(float(res.outputs["tip_deflection"]))
            ratio = sigma_pa / yield_pa
            return {
                "status": "success",
                "engine_used": f"plan04.{solver_id}",
                "component_id": request.component_id,
                "model_scope": "1d_euler_bernoulli_cantilever",
                "max_stress_pa": sigma_pa,
                "recovered_root_stress_pa": recovered_sigma_pa,
                "max_displacement_m": max_disp,
                "stress_ratio": ratio,
                "is_dangerous": ratio > 0.8,
                "exceeds_yield": ratio > 1.0,
                "units": {"max_stress_pa": "Pa", "max_displacement_m": "m", "stress_ratio": "-"},
                "validation_tier": res.validation_tier,
                "provenance": res.provenance.to_dict(),
                "assumptions": list(res.assumptions) + assumptions,
                "warnings": list(res.quality.warnings),
                "disclaimer": res.disclaimer,
            }
        if ideal == "axial_bar":
            length = _require_positive({"length_m": request.length_m}, "length_m", "bar length [m]")
            area = _require_positive({"area_m2": request.area_m2}, "area_m2", "cross-sectional area [m^2]")
            sigma_pa = abs(request.force_n) / area
            delta_m = abs(request.force_n) * length / (E * area)
            ratio = sigma_pa / yield_pa
            warnings = ["1D prismatic bar away from stress concentrations."]
            if request.force_n < 0.0:
                warnings.append("Compressive load: buckling is NOT checked and may govern below yield.")
            return {
                "status": "success",
                "engine_used": "plan04.mechanics.axial_bar.closed_form",
                "component_id": request.component_id,
                "model_scope": "1d_prismatic_axial_bar",
                "max_stress_pa": sigma_pa,
                "max_displacement_m": delta_m,
                "stress_ratio": ratio,
                "is_dangerous": ratio > 0.8,
                "exceeds_yield": ratio > 1.0,
                "units": {"max_stress_pa": "Pa", "max_displacement_m": "m", "stress_ratio": "-"},
                "validation_tier": int(ValidationTier.ANALYTICAL_BENCHMARK),
                "provenance": {"solver_id": "mechanics.axial_bar.closed_form", "solver_version": "1.0.0", "source_revision": revision},
                "assumptions": ["Uniform axial stress F/A", "Linear elastic Hookean bar F*L/(E*A)"] + assumptions,
                "warnings": warnings,
            }
        raise SolverError(FailureCode.UNSUPPORTED_CAPABILITY, f"Unknown idealization {ideal!r} (use cantilever_beam | cantilever_beam_fe | axial_bar | cantilever_beam_proxy)")
    except SolverError as exc:
        _raise_solver_http(exc)


@app.post("/cad/mesh")
def mesh_cad(request: CadMeshRequest):
    """Mesh a CAD B-Rep with real Gmsh and return the solver-ready Tet4 contract."""
    try:
        import cad_mesher
    except Exception as exc:  # pragma: no cover - environment dependent
        raise HTTPException(
            status_code=503,
            detail=f"Gmsh meshing backend unavailable: {exc}",
        ) from exc

    direction = list(request.force_direction or [0.0, 0.0, -1.0])
    norm = math.sqrt(sum(component * component for component in direction))
    if norm == 0.0 or not math.isfinite(norm):
        raise HTTPException(status_code=422, detail="force_direction must be a non-zero vector")
    total_force = tuple(request.force_n * component / norm for component in direction)

    try:
        material = cad_mesher.MaterialAssignment(
            youngs_modulus_pa=request.youngs_modulus_pa,
            poissons_ratio=request.poissons_ratio,
            density_kg_m3=request.density_kg_m3,
            yield_strength_pa=request.yield_strength_pa,
        )
        settings = cad_mesher.MeshSettings(
            max_element_size_m=request.max_element_size_m,
            min_element_size_m=request.min_element_size_m,
        )
        fixed = cad_mesher.FaceSelector(request.fixed_axis, request.fixed_side)
        loaded = cad_mesher.FaceSelector(request.loaded_axis, request.loaded_side)
        if request.shape == "step":
            if not request.step_path:
                raise cad_mesher.MeshingError("shape='step' requires step_path")
            mesh = cad_mesher.mesh_step(
                request.step_path, settings, material,
                fixed_face=fixed, loaded_face=loaded, total_force_n=total_force,
                write_msh_path=request.write_msh_path,
            )
        elif request.shape == "box":
            mesh = cad_mesher.mesh_box(
                request.length_m, request.width_m, request.height_m, settings, material,
                fixed_face=fixed, loaded_face=loaded, total_force_n=total_force,
                write_msh_path=request.write_msh_path,
            )
        else:
            raise cad_mesher.MeshingError("shape must be 'box' or 'step'")
    except cad_mesher.MeshingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    metadata = mesh["metadata"]
    logger.info(
        "[CAD] mesh shape=%s source=%s nodes=%d elements=%d volume_err=%.3e",
        request.shape, metadata.get("kind"), metadata["node_count"],
        metadata["element_count"], metadata["relative_volume_error"],
    )
    return {
        "status": "success",
        "engine_used": f"Gmsh {metadata['mesher_version']}",
        "kernel": metadata["kernel"],
        "mesh": {
            "nodes": mesh["nodes"],
            "elements": mesh["elements"],
            "boundary_conditions": mesh["boundary_conditions"],
            "loads": mesh["loads"],
        },
        "metadata": metadata,
    }
@app.post("/simulation/thermal/run")
async def run_thermal_analysis(request: ThermalAnalysisRequest):
    """Validated steady 1D slab conduction with explicit geometry/conductivity/sink BC."""
    try:
        if request.mode != "steady_state":
            raise SolverError(
                FailureCode.UNSUPPORTED_CAPABILITY,
                f"Thermal mode {request.mode!r} is not yet validated (Plan 04 provides steady 1D FV only). "
                "Former single-DC3D8 transient deck and invalid regex parser have been removed.",
            )
        if not isinstance(request.geometry, dict):
            raise SolverError(
                FailureCode.INVALID_INPUT,
                "3D thermal analysis of component_id requires verified geometry/BC mapping. "
                "Former hardcoded 0.1 m cube / dT = Q*0.1/(k*0.01) fallback and arbitrary 100 C danger "
                "threshold have been removed. Supply geometry={'length_m', 'area_m2'} and explicit "
                "material_properties={'thermal_conductivity_w_mk'} for validated 1D slab conduction.",
            )
        length = _require_positive(request.geometry, "length_m", "slab length [m]")
        area = _require_positive(request.geometry, "area_m2", "slab area [m^2]")
        k = _require_positive(request.material_properties, "thermal_conductivity_w_mk", "thermal conductivity [W/(m*K)]")
        q_w = request.heat_input_w
        if not math.isfinite(q_w):
            raise SolverError(FailureCode.INVALID_INPUT, "heat_input_w must be finite", field="heat_input_w")
        n_elem = int(request.geometry.get("element_count", 100))
        revision = request.source_revision or f"component-{request.component_id}:unversioned"

        # Left (x=0) heat sink: explicit Dirichlet cold_side_temp_c OR convection to ambient.
        cold_temp_c = request.boundary_conditions.get("cold_side_temp_c")
        if cold_temp_c is not None:
            if not math.isfinite(float(cold_temp_c)) or float(cold_temp_c) <= -273.15:
                raise SolverError(FailureCode.OUT_OF_RANGE, "cold_side_temp_c must be > -273.15 C")
            left_bc = {"type": "dirichlet", "temperature": {"value": float(cold_temp_c), "unit": "degC"}}
            sink_desc = f"Dirichlet cold face at {float(cold_temp_c)} C"
        elif request.convection_coefficient > 0.0:
            left_bc = {
                "type": "convection",
                "h": float(request.convection_coefficient),
                "fluid_temperature": {"value": request.ambient_temp_c, "unit": "degC"},
            }
            sink_desc = f"Cold-face convection h={request.convection_coefficient} W/(m^2*K) to {request.ambient_temp_c} C"
        else:
            raise SolverError(
                FailureCode.SINGULAR_SYSTEM,
                "No cold-side heat sink: supply boundary_conditions.cold_side_temp_c or convection_coefficient > 0",
            )
        right_bc = {"type": "heat_flux", "heat_flux_in": q_w / area}
        res = await run_in_threadpool(
            _solve_sync_offloaded,
            "thermal.conduction_1d.steady_fv",
            {
                "length": length, "area": area, "conductivity": k,
                "ambient_temperature": {"value": request.ambient_temp_c, "unit": "degC"},
                "left_bc": left_bc, "right_bc": right_bc, "element_count": n_elem,
            },
            revision,
        )
        max_t_c = float(res.outputs["max_temperature"]) - 273.15
        service_limit_c = request.material_properties.get("max_service_temp_c")
        is_dangerous = (max_t_c > float(service_limit_c)) if service_limit_c is not None else None
        return {
            "status": "success",
            "engine_used": "plan04.thermal.conduction_1d.steady_fv",
            "component_id": request.component_id,
            "analysis_type": "steady_state_1d_slab",
            "max_temperature_c": max_t_c,
            "max_temperature_k": float(res.outputs["max_temperature"]),
            "ambient_temperature_c": request.ambient_temp_c,
            "temperature_rise_c": max_t_c - request.ambient_temp_c,
            "is_dangerous": is_dangerous,
            "energy_imbalance_w": float(res.outputs["energy_imbalance"]),
            "units": {"max_temperature_k": "K", "max_temperature_c": "degC", "energy_imbalance_w": "W"},
            "validation_tier": res.validation_tier,
            "conservation": [c.to_dict() for c in res.quality.conservation],
            "provenance": res.provenance.to_dict(),
            "assumptions": list(res.assumptions) + [
                f"1D slab: uniform heat input {q_w} W applied at x=L ({q_w / area:.6g} W/m^2); {sink_desc} at x=0",
                "is_dangerous is null unless material_properties.max_service_temp_c is explicitly provided",
            ],
            "warnings": list(res.quality.warnings),
            "disclaimer": res.disclaimer,
        }
    except SolverError as exc:
        _raise_solver_http(exc)


@app.post("/simulation/modal/run")
async def run_modal_analysis(request: ModalAnalysisRequest):
    """Validated undamped clamped-free 1D EB beam modal FE only; 3D component modal -> 422."""
    try:
        if not isinstance(request.geometry, dict):
            raise SolverError(
                FailureCode.INVALID_INPUT,
                "3D modal analysis of component_id requires actual mesh, constraints and verified material "
                "mapping (Plan 04 WP7). Former hardcoded L=0.1 m cube, missing lambda^2 factor "
                "(mode_coeffs[i] instead of mode_coeffs[i]^2) and invented damping have been removed. "
                "Supply geometry={'length_m','width_m','height_m'}, constraints=['clamped_free'], and "
                "material_properties={'youngs_modulus_pa','density_kg_m3'} for validated 1D cantilever modal FE.",
            )
        cset = {str(c).lower() for c in request.constraints}
        if not ({"clamped_free", "cantilever"} & cset):
            raise SolverError(
                FailureCode.UNSUPPORTED_CAPABILITY,
                f"Only clamped-free (cantilever) constraints are validated in 1D modal FE; got {request.constraints}",
            )
        length = _require_positive(request.geometry, "length_m", "beam length [m]")
        width = _require_positive(request.geometry, "width_m", "beam width [m]")
        height = _require_positive(request.geometry, "height_m", "beam height [m]")
        E = _require_positive(request.material_properties, "youngs_modulus_pa", "Young's modulus [Pa]")
        rho = _require_positive(request.material_properties, "density_kg_m3", "density [kg/m^3]")
        n_elem = int(request.geometry.get("element_count", 16))
        nmodes = min(max(1, int(request.num_modes)), 10)
        revision = request.source_revision or f"component-{request.component_id}:unversioned"
        res = await run_in_threadpool(
            _solve_sync_offloaded,
            "beam.cantilever.fe_modal",
            {
                "length": length, "width": width, "height": height,
                "youngs_modulus": E, "density": rho,
                "element_count": n_elem, "num_modes": nmodes,
            },
            revision,
        )
        freqs = [float(f) for f in res.outputs["frequencies"]]
        exact = [float(f) for f in res.outputs["exact_frequencies"]]
        warnings = list(res.quality.warnings)
        below = [f for f in freqs if f < request.min_frequency_hz or f > request.max_frequency_hz]
        if below:
            warnings.append(f"{len(below)} computed mode(s) fall outside requested [{request.min_frequency_hz}, {request.max_frequency_hz}] Hz window (all modes reported unfiltered).")
        return {
            "status": "success",
            "engine_used": "plan04.beam.cantilever.fe_modal",
            "component_id": request.component_id,
            "model_scope": "1d_undamped_euler_bernoulli_cantilever_consistent_mass",
            "num_modes_computed": len(freqs),
            "natural_frequencies_hz": freqs,
            "exact_euler_bernoulli_hz": exact,
            "relative_discretization_errors": [abs(f - e) / e for f, e in zip(freqs, exact)],
            "first_natural_frequency_hz": freqs[0],
            "frequency_range": {"min_hz": min(freqs), "max_hz": max(freqs)},
            "lowest_frequency_hz": request.min_frequency_hz,
            "highest_frequency_hz": request.max_frequency_hz,
            "damping_predicted": False,
            "units": {"natural_frequencies_hz": "Hz"},
            "validation_tier": res.validation_tier,
            "provenance": res.provenance.to_dict(),
            "assumptions": list(res.assumptions),
            "warnings": warnings,
            "disclaimer": res.disclaimer,
        }
    except SolverError as exc:
        _raise_solver_http(exc)


_SPICE_SUFFIX = {
    "t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3,
    "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15,
}
_COMPONENT_TYPE_MAP = {
    "resistor": "resistor", "r": "resistor",
    "voltagesource": "voltage_source", "voltage_source": "voltage_source", "v": "voltage_source",
    "currentsource": "current_source", "current_source": "current_source", "i": "current_source",
}


def _parse_spice_number(token: str) -> float:
    tok = token.strip()
    m = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([a-zA-Z]*)", tok)
    if not m:
        raise SolverError(FailureCode.INVALID_INPUT, f"Invalid SPICE numeric literal {token!r}")
    mant = float(m.group(1))
    suffix = m.group(2).lower()
    if not suffix:
        return mant
    if suffix.startswith("meg"):
        return mant * 1e6
    first = suffix[0]
    if first not in _SPICE_SUFFIX:
        raise SolverError(FailureCode.INVALID_INPUT, f"Unsupported SPICE suffix in {token!r}")
    return mant * _SPICE_SUFFIX[first]


def _parse_node_token(token: str) -> int:
    tok = token.strip().lower()
    if tok in ("0", "gnd", "ground"):
        return 0
    if tok.isdigit():
        return int(tok)
    m = re.fullmatch(r"n(?:ode_?)?(\d+)", tok)
    if m:
        return int(m.group(1))
    raise SolverError(
        FailureCode.INVALID_INPUT,
        f"Named node {token!r} requires ngspice adapter; Plan 04 MNA accepts integer node IDs or 'node_<int>'/'gnd'",
    )


def _normalize_dc_components(request: CircuitSimulationRequest) -> list:
    comps: list = []
    if request.netlist and request.netlist.strip():
        lines = request.netlist.strip().splitlines()
        for raw_line in lines[1:] if lines and not re.match(r"^[RVIrvicldmq]", lines[0].strip()) else lines:
            line = raw_line.split(";")[0].strip()
            if not line or line.startswith("*"):
                continue
            if line.startswith("."):
                if line.lower().startswith((".end", ".op", ".title")):
                    continue
                raise SolverError(
                    FailureCode.UNSUPPORTED_CAPABILITY,
                    f"Netlist directive {line.split()[0]!r} is unsupported by validated DC MNA (ngspice adapter unverified)",
                )
            parts = line.split()
            if len(parts) < 4:
                raise SolverError(FailureCode.INVALID_INPUT, f"Malformed SPICE element line: {raw_line!r}")
            prefix = parts[0][0].upper()
            if prefix not in ("R", "V", "I"):
                raise SolverError(
                    FailureCode.UNSUPPORTED_CAPABILITY,
                    f"Element {parts[0]!r} (type {prefix}) is outside validated linear DC R/V/I scope; "
                    "reactive/nonlinear devices require a validated ngspice adapter",
                )
            n1 = _parse_node_token(parts[1])
            n2 = _parse_node_token(parts[2])
            rest = parts[3:]
            if rest and rest[0].upper() in ("DC", "AC"):
                rest = rest[1:]
            if not rest:
                raise SolverError(FailureCode.INVALID_INPUT, f"Missing value in SPICE line {raw_line!r}")
            if prefix in ("V", "I") and len(rest) > 1 and rest[0].upper() == "DC":
                rest = rest[1:]
            value = _parse_spice_number(rest[0])
            kind = {"R": "resistor", "V": "voltage_source", "I": "current_source"}[prefix]
            comps.append({"name": parts[0], "type": kind, "node1": n1, "node2": n2, "value": value})
    else:
        for item in request.components or []:
            if not isinstance(item, dict):
                raise SolverError(FailureCode.INVALID_INPUT, "Each component must be an object")
            raw_type = str(item.get("type", "")).strip().lower()
            if raw_type not in _COMPONENT_TYPE_MAP:
                raise SolverError(
                    FailureCode.UNSUPPORTED_CAPABILITY,
                    f"Component type {item.get('type')!r} is outside validated linear DC R/V/I MNA scope",
                )
            kind = _COMPONENT_TYPE_MAP[raw_type]
            val = item.get("value")
            if isinstance(val, str):
                val = _parse_spice_number(val)
            n1 = item.get("node1")
            n2 = item.get("node2")
            if isinstance(n1, str):
                n1 = _parse_node_token(n1)
            if isinstance(n2, str):
                n2 = _parse_node_token(n2)
            comps.append({"name": item.get("name"), "type": kind, "node1": n1, "node2": n2, "value": val})
    if not comps:
        raise SolverError(
            FailureCode.INVALID_INPUT,
            "Empty circuit: supply explicit components or netlist. "
            "Former silent default 10V/1k/1uF RC injection has been removed.",
        )
    return comps


@app.post("/simulation/circuit/run")
async def run_circuit_simulation(request: CircuitSimulationRequest):
    """Validated linear DC MNA (R/V/I). AC/transient & nonlinear devices return explicit 501."""
    try:
        ctype = request.circuit_type.lower()
        if ctype != "dc":
            raise SolverError(
                FailureCode.UNSUPPORTED_CAPABILITY,
                f"Circuit type {request.circuit_type!r} requires a validated ngspice adapter with output "
                "fixtures. Former hardcoded R=1k/L=1mH/C=1uF analytical fallback (which ignored your "
                "components) and empty parse_ngspice_ac/tran results have been removed.",
            )
        comps = _normalize_dc_components(request)
        revision = request.source_revision or f"circuit-{request.component_id}:unversioned"
        res = await run_in_threadpool(_solve_sync_offloaded, "electrical.mna.dc", {"components": comps}, revision)
        out = res.outputs
        return {
            "status": "success",
            "engine_used": "plan04.electrical.mna.dc",
            "component_id": request.component_id,
            "circuit_type": "dc",
            "temperature_c": request.temperature_c,
            "analysis_successful": True,
            "node_voltages": out["node_voltages"],
            "currents": out["voltage_source_currents"],
            "power_dissipation": {
                "resistors_w": out["resistor_dissipation"],
                "sources_delivered_w": out["source_delivered_power"],
                "total_w": out["resistor_dissipation"],
            },
            "max_kcl_residual_a": out["max_kcl_residual"],
            "conservation": [c.to_dict() for c in res.quality.conservation],
            "units": {"node_voltages": "V", "currents": "A", "power_dissipation": "W", "max_kcl_residual_a": "A"},
            "validation_tier": res.validation_tier,
            "provenance": res.provenance.to_dict(),
            "assumptions": list(res.assumptions) + ["Resistor values are treated as temperature-independent (temperature_c is metadata only)"],
            "warnings": list(res.quality.warnings),
            "disclaimer": res.disclaimer,
        }
    except SolverError as exc:
        _raise_solver_http(exc)


def parse_ngspice_dc_results(output: str) -> dict:
    """Legacy parser retained for import compatibility; marks unverified parsing explicitly."""
    return {
        "node_voltages": {},
        "power_dissipation": {},
        "analysis_successful": False,
        "error_code": "ADAPTER_PROTOCOL_ERROR",
        "error": "ngspice text-table parser is unverified against fixtures; use Plan 04 electrical.mna.dc for linear DC R/V/I circuits.",
    }


def parse_ngspice_ac_results(output: str) -> dict:
    return {
        "ac_impedance": {},
        "frequency_response": [],
        "phase_response": [],
        "analysis_successful": False,
        "error_code": "UNSUPPORTED_CAPABILITY",
        "error": "AC ngspice output parsing is unimplemented; former empty success=True placeholder removed.",
    }


def parse_ngspice_tran_results(output: str) -> dict:
    return {
        "time_points": [],
        "voltage_waveforms": {},
        "current_waveforms": {},
        "analysis_successful": False,
        "error_code": "UNSUPPORTED_CAPABILITY",
        "error": "Transient ngspice output parsing is unimplemented; former empty success=True placeholder removed.",
    }


def compute_circuit_analytical(request: CircuitSimulationRequest) -> dict:
    """Removed hardcoded 10V/1k/1mH/1uF fabrication; raises explicit non-success error."""
    raise SolverError(
        FailureCode.UNSUPPORTED_CAPABILITY,
        "compute_circuit_analytical previously returned hardcoded 10 V / 1 kOhm / 1 mH / 1 uF values "
        "regardless of request.components and has been disabled. Use run_circuit_simulation with "
        "circuit_type='dc' and explicit linear R/V/I components (validated via electrical.mna.dc).",
    )


# ============================================================================
# PLAN 04 ASYNC JOB / CASE / BENCHMARK API (never blocks FastAPI event loop)
# ============================================================================

class Plan04ValidateRequest(BaseModel):
    solver_id: str
    inputs: dict

class Plan04JobSubmitRequest(BaseModel):
    solver_id: str
    inputs: dict
    source_revision: str
    job_id: Optional[str] = None
    allow_untracked: bool = False
    metadata: dict = {}

class Plan04BenchmarkRequest(BaseModel):
    tier: Optional[int] = None
    benchmark_id: Optional[str] = None

class Plan04CaseSaveRequest(BaseModel):
    case_id: str
    solver_id: str
    inputs: dict
    source_revision: str
    name: Optional[str] = None
    description: str = ""
    overwrite: bool = False


@app.get("/api/plan04/capabilities")
async def plan04_capabilities(include_unavailable: bool = True):
    return {"ok": True, "capabilities": _get_plan04_service().list_capabilities(include_unavailable=include_unavailable)}


@app.get("/api/plan04/external-engines")
async def plan04_external_engines():
    """Optional real-binary engines (12.003): gmsh/ccx/ngspice availability.

    Missing binaries are reported as unavailable; the base editor and the
    built-in Plan 04 solvers do not depend on this optional profile.
    """
    from solvers.registry import external_engine_capabilities

    return {"ok": True, "optional": True, "external_engines": external_engine_capabilities()}


@app.post("/api/plan04/validate")
async def plan04_validate(req: Plan04ValidateRequest):
    try:
        return _get_plan04_service().validate(req.solver_id, req.inputs)
    except SolverError as exc:
        _raise_solver_http(exc)


@app.post("/api/plan04/jobs", status_code=202)
async def plan04_submit_job(req: Plan04JobSubmitRequest):
    try:
        # submit() only validates + atomically persists + enqueues; solver runs on <=2 worker threads.
        status = _get_plan04_service().submit(
            req.solver_id, req.inputs, source_revision=req.source_revision,
            job_id=req.job_id, allow_untracked=req.allow_untracked, metadata=req.metadata,
        )
        return {"ok": True, "job": status}
    except SolverError as exc:
        _raise_solver_http(exc)


@app.get("/api/plan04/jobs")
async def plan04_list_jobs(current_revision: Optional[str] = None):
    return {"ok": True, "jobs": _get_plan04_service().jobs.list_jobs(current_revision=current_revision)}


@app.get("/api/plan04/jobs/{job_id}")
async def plan04_job_status(job_id: str, current_revision: Optional[str] = None):
    try:
        return {"ok": True, "job": _get_plan04_service().get_job(job_id, current_revision=current_revision)}
    except SolverError as exc:
        _raise_solver_http(exc)


@app.post("/api/plan04/jobs/{job_id}/cancel")
async def plan04_cancel_job(job_id: str, reason: str = "Cancelled via API"):
    try:
        return {"ok": True, "job": _get_plan04_service().cancel_job(job_id, reason=reason, if_terminal="noop")}
    except SolverError as exc:
        _raise_solver_http(exc)


@app.get("/api/plan04/jobs/{job_id}/result")
async def plan04_job_result(job_id: str, require_revision: Optional[str] = None):
    try:
        return _get_plan04_service().get_result(job_id, require_revision=require_revision).to_dict()
    except SolverError as exc:
        _raise_solver_http(exc)


@app.post("/api/plan04/benchmarks")
async def plan04_run_benchmarks(req: Plan04BenchmarkRequest):
    try:
        tier = ValidationTier(req.tier) if req.tier is not None else None
    except ValueError:
        _raise_solver_http(SolverError(FailureCode.INVALID_INPUT, f"Invalid validation tier {req.tier!r}"))
    # Offloaded to AnyIO worker thread so the async event loop stays responsive.
    return await run_in_threadpool(
        _get_plan04_service().run_benchmarks, tier=tier, benchmark_id=req.benchmark_id
    )


@app.get("/api/plan04/cases")
async def plan04_list_cases():
    return {"ok": True, "cases": _get_plan04_service().cases.list_cases()}


@app.post("/api/plan04/cases")
async def plan04_save_case(req: Plan04CaseSaveRequest):
    try:
        case = _get_plan04_service().save_case(
            req.case_id, req.solver_id, req.inputs, source_revision=req.source_revision,
            name=req.name, description=req.description, overwrite=req.overwrite,
        )
        return {"ok": True, "case": case.to_dict()}
    except SolverError as exc:
        _raise_solver_http(exc)


@app.post("/api/plan04/cases/{case_id}/run")
async def plan04_run_case(case_id: str, source_revision: Optional[str] = None, record_baseline: bool = False):
    svc = _get_plan04_service()
    try:
        return await run_in_threadpool(
            svc.run_case, case_id, source_revision=source_revision, record_baseline=record_baseline
        )
    except SolverError as exc:
        _raise_solver_http(exc)


@app.post("/step/assembly/parse")
async def parse_step_assembly(request: STEPAssemblyRequest):
    """Pure-Python AP214 STEP parser — extracts PRODUCT hierarchy and NAUO relations."""
    import re, os

    if not os.path.exists(request.file_path):
        raise HTTPException(status_code=404, detail=f"File not found: {request.file_path}")

    # Try pythonocc first (best quality)
    try:
        from OCC.Core.STEPControl import STEPControl_Reader
        from OCC.Core.IFSelect import IFSelect_RetDone
        from OCC.Core.XCAFDoc import XCAFDoc_DocumentTool
        from OCC.Core.TDocStd import TDocStd_Document
        from OCC.Core.TCollection import TCollection_ExtendedString
        from OCC.Core.STEPCAFControl import STEPCAFControl_Reader

        doc = TDocStd_Document(TCollection_ExtendedString("MDTV-CAF"))
        reader = STEPCAFControl_Reader()
        reader.SetNameMode(True)
        status = reader.ReadFile(request.file_path)
        if status == IFSelect_RetDone:
            reader.Transfer(doc)
            shape_tool = XCAFDoc_DocumentTool.ShapeTool(doc.Main())
            labels = []
            shape_tool.GetFreeShapes(labels)

            def label_to_node(label):
                name = label.EntryDumpToString()
                children = []
                it = label.NewChildIterator(label, False)
                while it.More():
                    children.append(label_to_node(it.Value()))
                    it.Next()
                return {"id": name, "name": name, "children": children}

            tree = {"name": "Assembly", "children": [label_to_node(l) for l in labels]}
            return {"status": "success", "engine": "pythonocc", "file": request.file_path, "tree": tree}
    except Exception:
        pass

    # Pure-Python fallback: parse STEP DATA section directly
    with open(request.file_path, "r", errors="replace") as f:
        content = f.read()

    # Extract PRODUCT entities: #id = PRODUCT('name','desc',...)
    products = {}
    for m in re.finditer(r"#(\d+)\s*=\s*PRODUCT\s*\(\s*'([^']*)'\s*,\s*'([^']*)'\s*,", content, re.IGNORECASE):
        pid, name, desc = m.group(1), m.group(2), m.group(3)
        products[pid] = {"id": pid, "name": name or desc or f"Part_{pid}", "children": []}

    # Extract NEXT_ASSEMBLY_USAGE_OCCURENCE: #id = NAUO('','',#relating,#related,...)
    # AP214: NEXT_ASSEMBLY_USAGE_OCCURENCE(id,name,description,#relating_product_def,#related_product_def,...)
    # We need PRODUCT_DEFINITION to map back to PRODUCT
    prod_defs = {}  # product_def_id -> product_id
    for m in re.finditer(r"#(\d+)\s*=\s*PRODUCT_DEFINITION\s*\([^,]*,[^,]*,\s*#(\d+)\s*,", content, re.IGNORECASE):
        prod_defs[m.group(1)] = m.group(2)  # product_def -> product

    # PRODUCT_DEFINITION_SHAPE / PRODUCT_DEFINITION_FORMATION also map to PRODUCT
    for m in re.finditer(r"#(\d+)\s*=\s*PRODUCT_DEFINITION_FORMATION\s*\([^,]*,[^,]*,\s*#(\d+)\s*\)", content, re.IGNORECASE):
        prod_defs[m.group(1)] = m.group(2)

    children_map = {}  # parent_product_id -> [child_product_id]
    for m in re.finditer(
        r"#\d+\s*=\s*NEXT_ASSEMBLY_USAGE_OCCURENCE\s*\([^,]*,[^,]*,[^,]*,\s*#(\d+)\s*,\s*#(\d+)\s*,",
        content, re.IGNORECASE
    ):
        relating, related = m.group(1), m.group(2)
        parent_prod = prod_defs.get(relating, relating)
        child_prod  = prod_defs.get(related,  related)
        children_map.setdefault(parent_prod, []).append(child_prod)

    # Build tree recursively
    def build_node(pid, visited=None):
        if visited is None:
            visited = set()
        if pid in visited:
            return {"id": pid, "name": products.get(pid, {}).get("name", f"Part_{pid}"), "children": [], "cyclic": True}
        visited.add(pid)
        node = {"id": pid, "name": products.get(pid, {}).get("name", f"Part_{pid}"), "children": []}
        for child_id in children_map.get(pid, []):
            node["children"].append(build_node(child_id, visited.copy()))
        return node

    # Roots = products that are never a child
    all_children = {c for kids in children_map.values() for c in kids}
    roots = [pid for pid in products if pid not in all_children]
    if not roots:
        roots = list(products.keys())[:1]  # fallback: first product

    tree = {
        "name": "Assembly",
        "part_count": len(products),
        "children": [build_node(r) for r in roots]
    }

    logger.info(f"[STEP] Parsed {len(products)} products, {len(children_map)} parent relations from {request.file_path}")
    return {
        "status": "success",
        "engine": "pure-python-ap214",
        "file": request.file_path,
        "part_count": len(products),
        "tree": tree
    }

@app.post("/step/assembly/parse")
async def parse_step_assembly(request: STEPAssemblyRequest):
    """Pure-Python AP214 STEP parser — extracts PRODUCT hierarchy and NAUO relations."""
    import re, os

    if not os.path.exists(request.file_path):
        raise HTTPException(status_code=404, detail=f"File not found: {request.file_path}")

    # Try pythonocc first
    try:
        from OCC.Core.STEPCAFControl import STEPCAFControl_Reader
        from OCC.Core.IFSelect import IFSelect_RetDone
        from OCC.Core.TDocStd import TDocStd_Document
        from OCC.Core.TCollection import TCollection_ExtendedString
        from OCC.Core.XCAFDoc import XCAFDoc_DocumentTool

        doc = TDocStd_Document(TCollection_ExtendedString("MDTV-CAF"))
        reader = STEPCAFControl_Reader()
        reader.SetNameMode(True)
        if reader.ReadFile(request.file_path) == IFSelect_RetDone:
            reader.Transfer(doc)
            shape_tool = XCAFDoc_DocumentTool.ShapeTool(doc.Main())
            free_shapes = []
            shape_tool.GetFreeShapes(free_shapes)

            def occ_label_to_node(label):
                from OCC.Core.TDataStd import TDataStd_Name
                from OCC.Core.TCollection import TCollection_AsciiString
                name_attr = TDataStd_Name()
                name = label.EntryDumpToString()
                if label.FindAttribute(TDataStd_Name.GetID(), name_attr):
                    name = TCollection_AsciiString(name_attr.Get()).ToCString()
                children = []
                it = label.NewChildIterator(label, False)
                while it.More():
                    children.append(occ_label_to_node(it.Value()))
                    it.Next()
                return {"id": label.EntryDumpToString(), "name": name, "children": children}

            tree = {"name": "Assembly", "children": [occ_label_to_node(l) for l in free_shapes]}
            return {"status": "success", "engine": "pythonocc",
                    "file": request.file_path, "part_count": len(free_shapes), "tree": tree}
    except Exception:
        pass

    # Pure-Python AP214 fallback
    with open(request.file_path, "r", errors="replace") as f:
        content = f.read()

    products = {}
    for m in re.finditer(r"#(\d+)\s*=\s*PRODUCT\s*\(\s*'([^']*)'\s*,\s*'([^']*)'\s*,",
                         content, re.IGNORECASE):
        pid, name, desc = m.group(1), m.group(2), m.group(3)
        products[pid] = {"id": pid, "name": name or desc or f"Part_{pid}", "children": []}

    # PRODUCT_DEFINITION -> PRODUCT_DEFINITION_FORMATION -> PRODUCT
    pdf_to_prod = {}
    for m in re.finditer(r"#(\d+)\s*=\s*PRODUCT_DEFINITION_FORMATION\s*\([^,]*,[^,]*,\s*#(\d+)\s*\)",
                         content, re.IGNORECASE):
        pdf_to_prod[m.group(1)] = m.group(2)
    prod_def_to_prod = {}
    for m in re.finditer(r"#(\d+)\s*=\s*PRODUCT_DEFINITION\s*\([^,]*,[^,]*,\s*#(\d+)\s*,",
                         content, re.IGNORECASE):
        formation = m.group(2)
        prod_def_to_prod[m.group(1)] = pdf_to_prod.get(formation, formation)

    children_map = {}
    for m in re.finditer(
        r"#\d+\s*=\s*NEXT_ASSEMBLY_USAGE_OCCURENCE\s*\([^,]*,[^,]*,[^,]*,\s*#(\d+)\s*,\s*#(\d+)\s*,",
        content, re.IGNORECASE
    ):
        parent = prod_def_to_prod.get(m.group(1), m.group(1))
        child  = prod_def_to_prod.get(m.group(2), m.group(2))
        children_map.setdefault(parent, []).append(child)

    def build_node(pid, visited=None):
        visited = visited or set()
        if pid in visited:
            return {"id": pid, "name": products.get(pid, {}).get("name", f"Part_{pid}"),
                    "children": [], "cyclic": True}
        visited.add(pid)
        return {
            "id": pid,
            "name": products.get(pid, {}).get("name", f"Part_{pid}"),
            "children": [build_node(c, visited.copy()) for c in children_map.get(pid, [])]
        }

    all_children = {c for kids in children_map.values() for c in kids}
    roots = [pid for pid in products if pid not in all_children] or list(products.keys())[:1]

    tree = {"name": "Assembly", "part_count": len(products),
            "children": [build_node(r) for r in roots]}

    logger.info(f"[STEP] {len(products)} products, {len(children_map)} relations from {request.file_path}")
    return {"status": "success", "engine": "pure-python-ap214",
            "file": request.file_path, "part_count": len(products), "tree": tree}


@app.post("/freecad/parametric")
async def freecad_parametric(request: FreeCADRequest):
    import subprocess, tempfile, os, json as _json

    # Build the FreeCAD headless Python script
    script = f"""
import FreeCAD, Part, os

doc = FreeCAD.newDocument("SZM")

if "{request.shape}" == "cylinder":
    shape = Part.makeCylinder({request.width / 2}, {request.height})
elif "{request.shape}" == "sphere":
    shape = Part.makeSphere({min(request.length, request.width, request.height) / 2})
else:
    shape = Part.makeBox({request.length}, {request.width}, {request.height})

if {request.fillet_radius} > 0:
    edges = shape.Edges
    shape = shape.makeFillet({request.fillet_radius}, edges)

feature = doc.addObject("Part::Feature", "SZM_Part")
feature.Shape = shape
doc.recompute()

Part.export([feature], "{request.output_path}")

# Write feature tree JSON
tree = {{
    "name": "SZM_Part",
    "shape": "{request.shape}",
    "params": {{
        "length": {request.length},
        "width": {request.width},
        "height": {request.height},
        "fillet_radius": {request.fillet_radius}
    }},
    "volume_m3": shape.Volume * 1e-9,
    "area_m2": shape.Area * 1e-6,
    "bbox": {{
        "x": shape.BoundBox.XLength,
        "y": shape.BoundBox.YLength,
        "z": shape.BoundBox.ZLength
    }},
    "edge_count": len(shape.Edges),
    "face_count": len(shape.Faces)
}}
import json
with open("{request.output_path}.tree.json", "w") as f:
    json.dump(tree, f)
print("SZM_FREECAD_OK")
"""

    with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
        script_path = f.name
        f.write(script)

    feature_tree = {}
    engine_used = "FreeCAD headless"
    success = False
    error_msg = ""

    try:
        for cmd in ["FreeCADCmd", "freecadcmd", "FreeCAD"]:
            try:
                result = subprocess.run(
                    [cmd, script_path],
                    capture_output=True, text=True, timeout=60
                )
                if "SZM_FREECAD_OK" in result.stdout:
                    success = True
                    engine_used = cmd
                    break
                error_msg = result.stderr[:500]
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue

        if success:
            tree_path = request.output_path + ".tree.json"
            if os.path.exists(tree_path):
                with open(tree_path) as f:
                    feature_tree = _json.load(f)
            logger.info(f"[FreeCAD] Parametric part built: {request.output_path}")
        else:
            # Analytical fallback — compute geometry without FreeCAD
            import math
            if request.shape == "cylinder":
                r = request.width / 2
                vol = math.pi * r * r * request.height
                area = 2 * math.pi * r * (r + request.height)
            elif request.shape == "sphere":
                r = min(request.length, request.width, request.height) / 2
                vol = (4/3) * math.pi * r**3
                area = 4 * math.pi * r**2
            else:
                vol = request.length * request.width * request.height
                area = 2 * (request.length * request.width +
                            request.width * request.height +
                            request.length * request.height)
            feature_tree = {
                "name": "SZM_Part",
                "shape": request.shape,
                "params": {
                    "length": request.length, "width": request.width,
                    "height": request.height, "fillet_radius": request.fillet_radius
                },
                "volume_m3": vol,
                "area_m2": area,
                "bbox": {"x": request.length, "y": request.width, "z": request.height},
                "edge_count": 12 if request.shape == "box" else 0,
                "face_count": 6 if request.shape == "box" else 1
            }
            engine_used = "Analytical fallback (FreeCAD not found)"
    finally:
        os.unlink(script_path)

    return {
        "status": "success" if (success or not error_msg) else "partial",
        "engine_used": engine_used,
        "step_path": request.output_path if success else None,
        "feature_tree": feature_tree,
        "error": error_msg or None
    }

@app.post("/usd/export")
async def export_usd(request: UsdExportRequest):
    logger.info(f"Received request to export USD to {request.output_path}")
    import json
    try:
        from pxr import Usd, UsdGeom, Gf
    except ImportError:
        logger.error("usd-core is not installed. Please install it with pip install usd-core")
        return {"status": "error", "error": "usd-core not installed"}
        
    try:
        scene_data = json.loads(request.scene_json)
        
        # Create a new stage
        stage = Usd.Stage.CreateNew(request.output_path)
        
        for entity in scene_data.get("entities", []):
            name = entity.get("name", f"Entity_{entity.get('id')}")
            # Ensure name is a valid USD path identifier
            name = name.replace(" ", "_").replace("-", "_")
            path = f"/{name}"
            
            xform = UsdGeom.Xform.Define(stage, path)
            transform = entity.get("transform", {})
            pos = transform.get("position", [0, 0, 0])
            
            # Add translation op
            UsdGeom.XformCommonAPI(xform).SetTranslate(Gf.Vec3d(pos[0], pos[1], pos[2]))
            
            # We can expand to handle Mesh components here
            # cube = UsdGeom.Cube.Define(stage, f"{path}/Geometry")
            # cube.GetSizeAttr().Set(1.0)
            
        stage.GetRootLayer().Save()
        
        return {
            "status": "success",
            "file_path": request.output_path
        }
    except Exception as e:
        logger.error(f"Error exporting USD: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.post("/ai/train")
async def ai_train(request: Optional[AITrainRequest] = None):
    data_dir = (request.data_dir if request else None) or _default_ml_data_dir()
    logger.info(f"Received request to train AI on {data_dir}")
    if not ml_pipeline:
        return {"status": "error", "error": "ML pipeline not initialized"}
    try:
        ml_pipeline.data_dir = Path(data_dir)
        count = ml_pipeline.ingest_data()
        if count == 0:
            return {"status": "error", "error": "No data found"}
        pattern_count = ml_pipeline.learn_patterns()
        return {
            "status": "success",
            "machines_ingested": count,
            "patterns_learned": pattern_count
        }
    except Exception as e:
        logger.error(f"Error training AI: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.post("/ai/generate")
async def ai_generate(request: AIGenerateRequest):
    request.machine_type = request.type or request.machine_type
    logger.info(f"Received request to generate {request.count} {request.machine_type}")
    if not ml_pipeline:
        return {"status": "error", "error": "ML pipeline not initialized"}
    try:
        if not ml_pipeline.patterns:
            ml_pipeline.ingest_data()
            ml_pipeline.learn_patterns()
            
        machines = ml_pipeline.generate_machines(
            request.machine_type,
            request.count,
            request.parameters
        )

        if not machines:
            return {"status": "error", "error": "Failed to generate machine"}

        generated = [{
            "id": m.id,
            "name": m.name,
            "machine_type": m.machine_type,
            "confidence": m.confidence_score,
            "specification": m.specification,
        } for m in machines]
        return {
            "status": "success",
            "machine_type": request.machine_type,
            "specification": machines[0].specification,
            "confidence": machines[0].confidence_score,
            "generated": generated,
        }
    except Exception as e:
        logger.error(f"Error generating machine: {str(e)}")
        return {"status": "error", "error": str(e)}


# ============================================================================
# TELEMETRY INGESTION LAYER (Plan 10: Digital Twin Telemetry)
# ============================================================================

class _TelemetryRequest(BaseModel, strict=True, allow_inf_nan=False):
    stream_id: str = Field(min_length=1, pattern=r"\S")


class TelemetryDataRequest(_TelemetryRequest):
    asset_uuid: Optional[str] = None
    sensor_type: str = Field(min_length=1, pattern=r"\S")
    value: float
    timestamp: Optional[float] = None
    unit: Optional[str] = Field(default=None, min_length=1, pattern=r"\S")
    uncertainty: Optional[float] = Field(default=None, ge=0)


class TelemetryStreamRequest(_TelemetryRequest):
    asset_uuid: str = Field(min_length=1, pattern=r"\S")


class TelemetryQueryRequest(_TelemetryRequest):
    sensor_type: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    time_window_seconds: Optional[float] = Field(default=None, gt=0)


class AlertThresholdRequest(_TelemetryRequest):
    sensor_type: str = Field(min_length=1, pattern=r"\S")
    warning_low: Optional[float] = None
    warning_high: Optional[float] = None
    critical_low: Optional[float] = None
    critical_high: Optional[float] = None


# In-memory telemetry store (in production, use a database)
telemetry_streams = {}
telemetry_history = {}

@app.post("/telemetry/stream/create")
async def create_telemetry_stream(request: TelemetryStreamRequest):
    """Create a new telemetry stream for digital twin data ingestion."""
    try:
        if request.stream_id in telemetry_streams:
            return {"status": "error", "error": f"Stream '{request.stream_id}' already exists"}
        
        telemetry_streams[request.stream_id] = {
            "stream_id": request.stream_id,
            "asset_uuid": request.asset_uuid,
            "created_at": __import__('time').time(),
            "data_points": 0,
            "sensor_units": {},
            "time_unit": "s",
            "latest_update": None
        }
        telemetry_history[request.stream_id] = []
        
        logger.info(f"[Telemetry] Created stream '{request.stream_id}' for asset '{request.asset_uuid}'")
        return {
            "status": "success",
            "stream_id": request.stream_id,
            "message": "Telemetry stream created"
        }
    except Exception as e:
        logger.error(f"Error creating telemetry stream: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.post("/telemetry/ingest")
async def ingest_telemetry_data(request: TelemetryDataRequest):
    """Ingest telemetry data from sensors into a digital twin stream."""
    try:
        if request.stream_id not in telemetry_streams:
            return {"status": "error", "error": f"Stream '{request.stream_id}' not found"}
        
        import time
        stream = telemetry_streams[request.stream_id]
        if request.asset_uuid is not None and request.asset_uuid != stream["asset_uuid"]:
            raise HTTPException(409, "stream belongs to a different asset")
        units = stream["sensor_units"]
        if request.sensor_type in units and units[request.sensor_type] != request.unit:
            raise HTTPException(409, "sensor unit changed, start a separate stream")
        if request.unit == "K" and request.value < 0:
            raise HTTPException(422, "temperature below absolute zero")
        timestamp = request.timestamp if request.timestamp is not None else time.time()
        units[request.sensor_type] = request.unit
        history = telemetry_history[request.stream_id]
        history.append({"timestamp": timestamp, "sensor_type": request.sensor_type,
                        "value": request.value, "unit": request.unit,
                        "uncertainty": request.uncertainty})
        latest = stream["latest_update"]
        stream["latest_update"] = timestamp if latest is None else max(latest, timestamp)
        stream["data_points"] += 1
        if len(history) > 10000:
            # Retain the latest events without rewriting the remaining arrival order.
            del history[min(range(len(history)), key=lambda i: history[i]["timestamp"])]

        logger.debug(f"[Telemetry] Ingested: {request.stream_id}/{request.sensor_type} = {request.value}")
        return {
            "status": "success",
            "stream_id": request.stream_id,
            "data_point_count": len(telemetry_history[request.stream_id])
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ingesting telemetry data: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.post("/telemetry/query")
async def query_telemetry_data(request: TelemetryQueryRequest):
    """Query historical telemetry data from a digital twin stream."""
    try:
        if request.stream_id not in telemetry_history:
            return {"status": "error", "error": f"Stream '{request.stream_id}' not found"}
        
        history = telemetry_history[request.stream_id]
        
        start, end = request.start_time, request.end_time
        if start is not None and end is not None and start > end:
            raise HTTPException(422, "inverted time range")
        history = sorted((p for p in history
                          if (not request.sensor_type or p["sensor_type"] == request.sensor_type)
                          and (start is None or start <= p["timestamp"])
                          and (end is None or p["timestamp"] <= end)), key=lambda p: p["timestamp"])
        stats = None
        if request.time_window_seconds is not None and request.sensor_type and history:
            import statistics
            import math
            anchor = history[-1]["timestamp"] if end is None else end
            cutoff = anchor - request.time_window_seconds
            values = [p["value"] for p in history if p["timestamp"] >= cutoff]
            if values:
                deviation = statistics.stdev(values) if len(values) > 1 else None
                if deviation is not None and not math.isfinite(deviation):
                    raise HTTPException(422, "statistics overflow")
                stats = {"count": len(values), "min": min(values), "max": max(values),
                         "avg": statistics.mean(values), "stdev": deviation,
                         "unit": history[-1]["unit"], "window_end": anchor}

        return {
            "status": "success",
            "stream_id": request.stream_id,
            "data_point_count": len(history),
            "asset_uuid": telemetry_streams[request.stream_id]["asset_uuid"],
            "time_unit": "s",
            "data_points": history[-100:],  # Return last 100 points
            "statistics": stats
        }
    except HTTPException:
        raise
    except OverflowError as exc:
        raise HTTPException(422, "statistics overflow") from exc
    except Exception as e:
        logger.error(f"Error querying telemetry data: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.get("/telemetry/stream/{stream_id}")
async def get_stream_status(stream_id: str):
    """Get status and metadata of a telemetry stream."""
    try:
        if stream_id not in telemetry_streams:
            return {"status": "error", "error": f"Stream '{stream_id}' not found"}
        
        stream = telemetry_streams[stream_id]
        return {
            "status": "success",
            "stream": stream,
            "data_points_in_history": len(telemetry_history.get(stream_id, []))
        }
    except Exception as e:
        logger.error(f"Error getting stream status: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.get("/telemetry/streams")
async def list_telemetry_streams():
    """List all active telemetry streams."""
    try:
        streams_info = []
        for stream_id, stream_meta in telemetry_streams.items():
            streams_info.append({
                "stream_id": stream_id,
                "asset_uuid": stream_meta["asset_uuid"],
                "data_points": stream_meta["data_points"],
                "latest_update": stream_meta["latest_update"]
            })
        
        return {
            "status": "success",
            "stream_count": len(streams_info),
            "streams": streams_info
        }
    except Exception as e:
        logger.error(f"Error listing telemetry streams: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.post("/telemetry/export/json/{stream_id}")
async def export_telemetry_json(stream_id: str):
    """Export telemetry data as JSON."""
    try:
        if stream_id not in telemetry_history:
            return {"status": "error", "error": f"Stream '{stream_id}' not found"}
        
        import json
        export_data = {
            "stream_id": stream_id,
            "metadata": telemetry_streams.get(stream_id, {}),
            "data": telemetry_history[stream_id]
        }
        
        return {
            "status": "success",
            "json_data": json.dumps(export_data, indent=2)
        }
    except Exception as e:
        logger.error(f"Error exporting telemetry to JSON: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.post("/telemetry/export/csv/{stream_id}")
async def export_telemetry_csv(stream_id: str):
    """Export telemetry data as CSV."""
    try:
        if stream_id not in telemetry_history:
            return {"status": "error", "error": f"Stream '{stream_id}' not found"}
        
        import io
        csv_buffer = io.StringIO()
        csv_buffer.write("timestamp,sensor_type,value\n")
        
        for point in telemetry_history[stream_id]:
            csv_buffer.write(f"{point['timestamp']},{point['sensor_type']},{point['value']}\n")
        
        return {
            "status": "success",
            "csv_data": csv_buffer.getvalue()
        }
    except Exception as e:
        logger.error(f"Error exporting telemetry to CSV: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.post("/telemetry/alert/set")
async def set_alert_threshold(request: AlertThresholdRequest):
    """Set alert thresholds for a sensor type in a stream."""
    try:
        if request.stream_id not in telemetry_streams:
            return {"status": "error", "error": f"Stream '{request.stream_id}' not found"}
        
        levels = [v for v in (request.critical_low, request.warning_low, request.warning_high,
                              request.critical_high) if v is not None]
        if not levels or levels != sorted(levels):
            raise HTTPException(422, "missing or inverted threshold levels")
        # Store alert config
        if "alerts" not in telemetry_streams[request.stream_id]:
            telemetry_streams[request.stream_id]["alerts"] = {}
        
        telemetry_streams[request.stream_id]["alerts"][request.sensor_type] = {
            "sensor_type": request.sensor_type,
            "warning_low": request.warning_low,
            "warning_high": request.warning_high,
            "critical_low": request.critical_low,
            "critical_high": request.critical_high
        }
        
        logger.info(f"[Telemetry] Alert threshold set for {request.stream_id}/{request.sensor_type}")
        return {
            "status": "success",
            "stream_id": request.stream_id,
            "sensor_type": request.sensor_type,
            "message": "Alert threshold configured"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting alert threshold: {str(e)}")
        return {"status": "error", "error": str(e)}

@app.get("/telemetry/health")
async def telemetry_health():
    """Get overall telemetry system health."""
    try:
        total_streams = len(telemetry_streams)
        total_data_points = sum(len(history) for history in telemetry_history.values())
        
        active_alerts = 0
        for stream_id, stream_meta in telemetry_streams.items():
            if "alerts" in stream_meta and stream_meta["alerts"]:
                active_alerts += len(stream_meta["alerts"])
        
        return {
            "status": "healthy",
            "total_streams": total_streams,
            "total_data_points": total_data_points,
            "active_alert_configs": active_alerts,
            "system_uptime": __import__('time').time()
        }
    except Exception as e:
        logger.error(f"Error getting telemetry health: {str(e)}")
        return {"status": "error", "error": str(e)}

if __name__ == "__main__":
    import os as _os
    # Loopback by default: the bridge can spawn external solvers and read/write
    # files, so it must not be reachable from the local network unless a
    # container deployment opts in explicitly with SZM_BRIDGE_HOST=0.0.0.0.
    _host = _os.environ.get("SZM_BRIDGE_HOST", "127.0.0.1")
    _port = int(_os.environ.get("SZM_BRIDGE_PORT", "8003"))
    logger.info("Starting External Engine Bridge on %s:%d...", _host, _port)
    uvicorn.run(app, host=_host, port=_port)
