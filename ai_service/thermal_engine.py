"""CFD and thermal simulation helpers (Group 5 / Plan 04 WP8 containment).

Honesty contract:
- `fluid_properties` uses CoolProp when installed; otherwise ONLY liquid water at
  ~1 atm in [273.15, 373.15] K via published correlations with declared accuracy.
  It NEVER substitutes water constants for air/oil/refrigerants or out-of-range T,P.
- `run_openfoam_cfd` and `run_elmer_thermal` return explicit non-success envelopes
  (`ok=False`) until geometry/BC/residual adapters pass Plan 04 WP8 fixtures.
  Bluff-body drag algebra is exposed separately as `estimate_bluff_body_drag`.
- `run_1d_conduction` delegates to the validated Plan 04 `thermal.conduction_1d.steady_fv`.
"""
from __future__ import annotations

import bisect
import logging
import math
import shutil
import subprocess
from typing import Any, Dict, Optional

try:
    from loguru import logger as _loguru
    logger = _loguru
except ImportError:
    logger = logging.getLogger("ThermalEngine")

_HAS_COOLPROP = False
try:
    import CoolProp.CoolProp as CP
    _HAS_COOLPROP = True
except ImportError:
    CP = None

# IAPWS IF97 / NIST Chemistry WebBook saturated-liquid ~1 atm isobaric heat capacity [J/(kg*K)].
_WATER_CP_TABLE = (
    (273.15, 4217.6),
    (283.15, 4192.1),
    (293.15, 4181.8),
    (298.15, 4179.6),
    (303.15, 4178.4),
    (313.15, 4178.5),
    (323.15, 4180.6),
    (333.15, 4184.3),
    (343.15, 4189.5),
    (353.15, 4196.3),
    (363.15, 4205.0),
    (373.15, 4215.7),
)


def get_available_libraries() -> dict[str, bool]:
    return {
        "CoolProp": _HAS_COOLPROP,
        "openfoam": shutil.which("blockMesh") is not None and shutil.which("simpleFoam") is not None,
        "elmer": shutil.which("ElmerSolver") is not None,
        "SU2": shutil.which("SU2_CFD") is not None,
    }


def _interp_water_cp(t_k: float) -> float:
    ts = [p[0] for p in _WATER_CP_TABLE]
    if t_k <= ts[0]:
        return _WATER_CP_TABLE[0][1]
    if t_k >= ts[-1]:
        return _WATER_CP_TABLE[-1][1]
    idx = bisect.bisect_right(ts, t_k) - 1
    t0, c0 = _WATER_CP_TABLE[idx]
    t1, c1 = _WATER_CP_TABLE[idx + 1]
    return c0 + (c1 - c0) * ((t_k - t0) / (t1 - t0))


def fluid_properties(fluid: str = "Water", T_k: float = 300.0, P_pa: float = 101325.0) -> Dict[str, float]:
    """Return fluid properties in SI, never silently substituting another fluid or state.

    Without CoolProp, supports liquid water only at 0.95..1.05 atm and 273.15..373.15 K:
      - density: Kell (1975) air-free water at 1 atm, 0..100 C (< 0.05% vs IAPWS)
      - viscosity: mu = 2.414e-5 * 10^(247.8 / (T_K - 140)) Pa*s (<= ~2.5% over 0..100 C)
      - conductivity: k(T_C) = 0.5706 + 1.756e-3 T_C - 6.46e-6 T_C^2 W/(m*K) (<= ~2%)
      - cp: IAPWS 1-atm table linear interpolation (<= ~0.3% between 10 K nodes)
    """
    if not math.isfinite(T_k) or not math.isfinite(P_pa) or T_k <= 0.0 or P_pa <= 0.0:
        raise ValueError(f"T_k and P_pa must be positive finite numbers (got T={T_k}, P={P_pa})")
    if not isinstance(fluid, str) or not fluid.strip():
        raise ValueError("fluid name must be a non-empty string")

    if _HAS_COOLPROP:
        assert CP is not None
        return {
            "density_kg_m3": float(CP.PropsSI("D", "T", T_k, "P", P_pa, fluid)),
            "viscosity_pa_s": float(CP.PropsSI("V", "T", T_k, "P", P_pa, fluid)),
            "cp_j_kgk": float(CP.PropsSI("C", "T", T_k, "P", P_pa, fluid)),
            "thermal_conductivity_w_mk": float(CP.PropsSI("L", "T", T_k, "P", P_pa, fluid)),
            "property_source_coolprop": 1.0,
            "max_rel_uncertainty_density": 0.0,
            "max_rel_uncertainty_viscosity": 0.0,
        }

    name = fluid.strip().lower()
    if name not in ("water", "h2o"):
        raise ValueError(
            f"CoolProp is not installed: properties for {fluid!r} are unavailable. "
            "Refusing to substitute liquid-water values for a non-water fluid."
        )
    if not (273.15 <= T_k <= 373.15):
        raise ValueError(
            f"CoolProp is not installed: 1-atm liquid-water correlation range is 273.15..373.15 K "
            f"(got T={T_k} K); ice/supercritical/steam states require CoolProp."
        )
    if not (0.95 * 101325.0 <= P_pa <= 1.05 * 101325.0):
        raise ValueError(
            f"CoolProp is not installed: liquid-water correlation is validated near 1 atm "
            f"(96159..106391 Pa, got P={P_pa} Pa)."
        )

    t_c = T_k - 273.15
    # Kell (1975), J. Chem. Eng. Data 20(1):97-105 (air-free water density at 1 atm, kg/m^3).
    rho = (
        999.83952
        + 16.945176 * t_c
        - 7.9870401e-3 * t_c ** 2
        - 46.170461e-6 * t_c ** 3
        + 105.56302e-9 * t_c ** 4
        - 280.54253e-12 * t_c ** 5
    ) / (1.0 + 16.879850e-3 * t_c)
    mu = 2.414e-5 * (10.0 ** (247.8 / (T_k - 140.0)))
    k_th = 0.5706 + 1.756e-3 * t_c - 6.46e-6 * t_c ** 2
    cp = _interp_water_cp(T_k)
    return {
        "density_kg_m3": rho,
        "viscosity_pa_s": mu,
        "cp_j_kgk": cp,
        "thermal_conductivity_w_mk": k_th,
        "property_source_coolprop": 0.0,
        "reference_pressure_pa": 101325.0,
        "max_rel_uncertainty_density": 5e-4,
        "max_rel_uncertainty_viscosity": 0.025,
        "max_rel_uncertainty_conductivity": 0.02,
        "max_rel_uncertainty_cp": 0.003,
    }


def estimate_bluff_body_drag(
    inlet_velocity_m_s: float,
    fluid_density_kg_m3: float,
    bounding_box: Dict[str, float],
    *,
    cd_assumed: float = 1.05,
) -> Dict[str, Any]:
    """Algebraic momentum-flux drag estimate F = q * Cd_assumed * A_ref (NOT CFD).

    Peak local velocity around the body is intentionally `None`: a scalar drag
    correlation cannot predict wake/separation velocity maxima.
    """
    v = float(inlet_velocity_m_s)
    rho = float(fluid_density_kg_m3)
    width = float(bounding_box.get("width", 0.0))
    height = float(bounding_box.get("height", 0.0))
    cd = float(cd_assumed)
    if not all(math.isfinite(x) for x in (v, rho, width, height, cd)):
        raise ValueError("velocity, density, bounding box and cd_assumed must be finite")
    if v < 0.0 or rho <= 0.0 or width <= 0.0 or height <= 0.0:
        raise ValueError("Require velocity >= 0, density > 0, width > 0, height > 0")
    if not (0.1 <= cd <= 3.0):
        raise ValueError(f"cd_assumed={cd} outside plausible bluff-body range [0.1, 3.0]")
    area = width * height
    q_pa = 0.5 * rho * v * v
    return {
        "ok": True,
        "is_cfd": False,
        "model_scope": "algebraic_assumed_cd_drag_estimate",
        "engine_used": "assumed_cd_momentum_flux",
        "reference_area_m2": area,
        "cd_assumed": cd,
        "stagnation_pressure_pa": q_pa,
        "drag_force_n": q_pa * cd * area,
        "max_pressure_pa": q_pa,
        "max_velocity_m_s": None,
        "units": {
            "drag_force_n": "N",
            "stagnation_pressure_pa": "Pa",
            "max_pressure_pa": "Pa",
            "reference_area_m2": "m^2",
        },
        "assumptions": [
            "Cd is an ASSUMED lumped bluff-body coefficient (default 1.05 for square prism/cube in crossflow)",
            "max_pressure_pa is freestream stagnation pressure q = 0.5*rho*v^2, not a CFD pressure-field peak",
            "max_velocity_m_s is null because local flow acceleration/separation is not predicted algebraically",
        ],
        "limitations": [
            "Real drag varies strongly with Reynolds number, aspect ratio, corner radius, blockage and turbulence",
            "Not a substitute for validated wind-tunnel data or converged 3D CFD",
        ],
    }


def run_openfoam_cfd(
    inlet_velocity_m_s: float,
    fluid_density_kg_m3: float,
    bounding_box: Dict[str, float],
    timeout: int = 120,
) -> Dict[str, Any]:
    """3D OpenFOAM CFD adapter — explicitly UNAVAILABLE until WP8 gates pass.

    The former empty unit-cube blockMesh/simpleFoam stub (no 0/ fields, no obstacle,
    no residual/force parsing, fabricated max_velocity=1.5*v labeled as OpenFOAM)
    has been removed. Call `estimate_bluff_body_drag` explicitly if an assumed-Cd
    algebraic estimate is desired.
    """
    openfoam_present = shutil.which("blockMesh") is not None and shutil.which("simpleFoam") is not None
    return {
        "ok": False,
        "status": "unavailable",
        "engine_used": None,
        "openfoam_available": openfoam_present,
        "error": {
            "code": "SOLVER_UNAVAILABLE",
            "message": (
                "3D OpenFOAM CFD adapter is disabled pending validated project-geometry meshing, "
                "turbulence/wall BCs, fvSchemes/fvSolution, residual convergence and force parsing "
                "fixtures (Plan 04 WP8). Use estimate_bluff_body_drag() for an explicitly assumed-Cd estimate."
            ),
            "details": {"timeout_requested_s": timeout},
        },
    }


def run_elmer_thermal(heat_load_w: float, conductivity_w_mk: float, ambient_c: float = 25.0) -> Dict[str, Any]:
    """3D Elmer thermal dispatch — explicitly UNAVAILABLE.

    Removed fabricated `ambient + Q/k * 0.1` fallback (dimensionally invalid:
    W / (W/(m*K)) = m*K, not K) and `Elmer (stub dispatch)` false provenance.
    """
    return {
        "ok": False,
        "status": "unavailable",
        "engine_used": None,
        "elmer_available": shutil.which("ElmerSolver") is not None,
        "error": {
            "code": "SOLVER_UNAVAILABLE",
            "message": (
                "3D Elmer thermal adapter has no validated geometry/BC/SIF mapping. "
                "Heat load / conductivity alone has units m*K, not K. "
                "Use run_1d_conduction() with explicit length, area and boundary conditions for 1D analysis."
            ),
            "details": {
                "heat_load_w": heat_load_w,
                "conductivity_w_mk": conductivity_w_mk,
                "ambient_c": ambient_c,
            },
        },
    }


def run_1d_conduction(
    *,
    length_m: float,
    area_m2: float,
    conductivity_w_mk: float,
    left_bc: Dict[str, Any],
    right_bc: Dict[str, Any],
    element_count: int = 100,
    perimeter_m: float = 0.0,
    side_convection_w_m2k: float = 0.0,
    ambient_k: float = 293.15,
    volumetric_heat_w_m3: float = 0.0,
    source_revision: str = "standalone-1d-thermal",
) -> Dict[str, Any]:
    """Validated 1D steady conduction via Plan 04 `thermal.conduction_1d.steady_fv`."""
    from solvers import SolverError, get_default_registry

    try:
        result = get_default_registry().solve_sync(
            "thermal.conduction_1d.steady_fv",
            {
                "length": length_m,
                "area": area_m2,
                "conductivity": conductivity_w_mk,
                "perimeter": perimeter_m,
                "volumetric_heat": volumetric_heat_w_m3,
                "side_convection_coeff": side_convection_w_m2k,
                "ambient_temperature": ambient_k,
                "left_bc": left_bc,
                "right_bc": right_bc,
                "element_count": element_count,
            },
            source_revision=source_revision,
        )
    except SolverError as exc:
        return exc.to_dict()
    return {
        **result.to_dict(),
        "engine_used": "plan04.thermal.conduction_1d.steady_fv",
        "elmer_available": shutil.which("ElmerSolver") is not None,
    }


def detect_su2() -> Dict[str, Any]:
    """Optional SU2 binary detection (manual install from su2code.org)."""
    path = shutil.which("SU2_CFD")
    if not path:
        return {"available": False, "message": "SU2_CFD not in PATH — install from https://su2code.github.io"}
    try:
        r = subprocess.run(["SU2_CFD", "--version"], capture_output=True, text=True, timeout=10)
        version = (r.stdout or r.stderr or "").strip().split("\n")[0]
        return {"available": True, "path": path, "version": version}
    except Exception as exc:
        return {"available": False, "message": str(exc)}
