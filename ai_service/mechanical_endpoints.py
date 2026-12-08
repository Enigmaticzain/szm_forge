"""
Mechanical engineering module — calculator registry backed by free libraries.

Sources (best-of-breed, all free):
  - sectionproperties 3.x (MIT, Robbie van Leeuwen) — real FEM-based beam
    cross-section analysis: area, second moments, torsion constant, radii
    of gyration, perimeter for rectangles, circles, hollow rectangles and
    structural I-sections
  - fluids / ChEDL 1.3.1 (MIT, Caleb Bell) — Colebrook/Churchill/Blasius
    friction factors, Cv<->Kv control-valve conversion, NEMA motor
    efficiency curves
  - Standard machine-design formulae (Shigley / Machinery's Handbook /
    ISO 281) — the same equations already seeded in the SZM knowledge
    graph, so every result can cite its KB entity.

Endpoints (proxied under /api/mechanical/):
  GET  /api/mechanical/calculators — registry metadata (schema-driven UI)
  POST /api/mechanical/solve       — {id, params} → outputs + notes
"""

from __future__ import annotations

import logging
import math
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

# Engine modules live next to this file; support both top-level (uvicorn cwd)
# and package (ai_service.x) import styles.
try:
    import robotics_engine  # type: ignore
    import thermal_engine  # type: ignore
except ImportError:  # pragma: no cover
    from . import robotics_engine, thermal_engine  # type: ignore

MM = 1e-3  # mm → m
CM4 = 1e-8  # cm⁴ → m⁴
GPA = 1e9


def _f(params: Dict[str, Any], key: str) -> float:
    try:
        return float(params[key])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=400, detail=f"Missing or invalid parameter '{key}'")


def _out(label: str, value: Any, unit: str = "", note: str = "") -> Dict[str, Any]:
    return {"label": label, "value": value, "unit": unit, "note": note}


def _num(value: Optional[float], digits: int = 4) -> Any:
    if value is None:
        return None
    try:
        value = float(value)  # numpy scalars → python float (JSON-safe)
    except (TypeError, ValueError):
        return value
    if math.isnan(value) or math.isinf(value):
        return None
    return round(value, digits)


# ---------------------------------------------------------------------------
# sectionproperties helpers (MIT)
# ---------------------------------------------------------------------------

def _build_section_geometry(shape: str, p: Dict[str, Any]):
    import sectionproperties.pre.library.primitive_sections as primitive
    import sectionproperties.pre.library.steel_sections as steel

    d = _f(p, "d") * MM
    b = _f(p, "b") * MM if "b" in p else d

    if shape == "rect":
        return primitive.rectangular_section(d=d, b=b)
    if shape == "circle":
        return primitive.circular_section(d=d, n=64)
    if shape == "hollow_rect":
        return steel.rectangular_hollow_section(d=d, b=b, t=_f(p, "t") * MM, r_out=0.0, n_r=6)
    if shape == "i_section":
        return steel.i_section(
            d=d, b=b, t_f=_f(p, "t_f") * MM, t_w=_f(p, "t_w") * MM,
            r=_f(p, "r") * MM if "r" in p else 8 * MM, n_r=int(p.get("n_r", 8)),
        )
    raise HTTPException(status_code=400, detail=f"Unknown section shape '{shape}'")


def _analytic_j(shape: str, p: Dict[str, Any]) -> Optional[float]:
    """St Venant torsion constant [m⁴] for standard shapes (closed forms)."""
    d = _f(p, "d") * MM
    b = _f(p, "b") * MM if "b" in p else d
    try:
        if shape == "circle":
            return math.pi * d ** 4 / 32
        if shape == "rect":
            a, bb = max(d, b), min(d, b)
            return a * bb ** 3 / 3 * (1 - 0.63 * bb / a)
        if shape == "hollow_rect":
            t = _f(p, "t") * MM
            bm, dm = b - t, d - t           # midline dims
            am = bm * dm                     # enclosed area (Bredt)
            perim = 2 * (bm + dm)
            return 4 * am ** 2 * t / perim   # thin-walled tube
    except Exception:
        return None
    return None


def _solve_beam_section(p: Dict[str, Any]) -> Dict[str, Any]:
    import sectionproperties.analysis.section as sec

    shape = str(p.get("shape", "rect"))
    geom = _build_section_geometry(shape, p)
    dims = [_f(p, k) * MM for k in ("d", "b") if k in p]
    mesh_size = max(min(dims) / 20.0, 1e-4)
    geom = geom.create_mesh(mesh_sizes=[mesh_size])
    section = sec.Section(geom)
    section.calculate_geometric_properties()

    area_m2 = section.get_area()
    ic = section.get_ic()  # (Ixc, Iyc, Ixyc) in m⁴
    ixc, iyc = ic[0], ic[1]
    torsion = _analytic_j(shape, p)
    torsion_note = "closed form"
    try:
        perimeter = section.get_perimeter()
    except Exception:
        perimeter = None

    z_outputs: List[Dict[str, Any]] = []
    try:
        zvals = section.get_z()
        if isinstance(zvals, (tuple, list)) and len(zvals) >= 2:
            z_outputs.append(_out("Section modulus Z (top)", _num(zvals[0] * 1e6, 2), "cm³"))
            z_outputs.append(_out("Section modulus Z (bottom)", _num(zvals[1] * 1e6, 2), "cm³"))
    except Exception:
        pass

    rx = math.sqrt(ixc / area_m2) * 1e3 if area_m2 else float("nan")  # mm
    ry = math.sqrt(iyc / area_m2) * 1e3 if area_m2 else float("nan")  # mm

    outputs = [
        _out("Area", _num(area_m2 * 1e6, 1), "mm²"),
        _out("I (strong axis, x)", _num(ixc * 1e8, 2), "cm⁴"),
        _out("I (weak axis, y)", _num(iyc * 1e8, 2), "cm⁴"),
        _out("Torsion constant J", _num(torsion * 1e8, 2) if torsion is not None else None, "cm⁴",
             torsion_note if torsion is not None else "needs warping analysis — not computed"),
        _out("Radius of gyration r-x", _num(rx, 2), "mm"),
        _out("Radius of gyration r-y", _num(ry, 2), "mm"),
        _out("Perimeter", _num(perimeter * 1e3, 1) if perimeter is not None else None, "mm"),
        *z_outputs,
    ]
    notes = [
        "Computed by sectionproperties (MIT) FEM mesh analysis — dimensions in mm.",
        "I-values about the centroid; feed 'I (strong axis)' into beam-bending / buckling calculators.",
    ]
    return {"outputs": outputs, "notes": notes, "visualization": _section_visualization(geom)}


def _section_visualization(geom) -> Optional[Dict[str, Any]]:
    """Extract outline rings (mm) + mesh stats from a sectionproperties Geometry."""
    try:
        shape_geom = geom.geom  # compiled shapely geometry
        polys = list(shape_geom.geoms) if shape_geom.geom_type == "MultiPolygon" else [shape_geom]
        rings: List[Dict[str, Any]] = []
        for poly in polys:
            rings.append({"hole": False,
                          "points": [[round(x * 1e3, 2), round(y * 1e3, 2)] for x, y in poly.exterior.coords]})
            for hole in poly.interiors:
                rings.append({"hole": True,
                              "points": [[round(x * 1e3, 2), round(y * 1e3, 2)] for x, y in hole.coords]})
        xs = [pt[0] for r in rings for pt in r["points"]]
        ys = [pt[1] for r in rings for pt in r["points"]]
        mesh_dict = geom.mesh if isinstance(geom.mesh, dict) else {}
        tris = mesh_dict.get("triangles")
        return {
            "type": "section",
            "rings": rings[:64],
            "bbox_mm": {"min_x": min(xs), "max_x": max(xs), "min_y": min(ys), "max_y": max(ys)},
            "triangles": int(len(tris)) if tris is not None else None,
        }
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Formula calculators (standard refs + SZM KB cross-links)
# ---------------------------------------------------------------------------

_BENDING_CASES = {
    "ss_center": ("Simply supported, centre point load", lambda F, L: (F * L / 4, F / 2, F * L ** 3 / (48))),
    "ss_udl": ("Simply supported, UDL w (N/m)", lambda w, L: (w * L ** 2 / 8, w * L / 2, 5 * w * L ** 4 / 384)),
    "cant_tip": ("Cantilever, tip point load", lambda F, L: (F * L, F, F * L ** 3 / 3)),
    "cant_udl": ("Cantilever, UDL w (N/m)", lambda w, L: (w * L ** 2 / 2, w * L, w * L ** 4 / 8)),
}


def _solve_beam_bending(p: Dict[str, Any]) -> Dict[str, Any]:
    case = str(p.get("case", "ss_center"))
    if case not in _BENDING_CASES:
        raise HTTPException(status_code=400, detail=f"Unknown case '{case}'")
    load = _f(p, "load")            # N (point) or N/m (UDL)
    L = _f(p, "length")             # m
    E = _f(p, "youngs") * GPA       # Pa
    I = _f(p, "inertia") * CM4      # m⁴
    c = _f(p, "neutral_offset") * MM if "neutral_offset" in p else None  # m

    if case == "ss_center":
        M = load * L / 4; V = load / 2
        delta = (load * L ** 3 / 48) / (E * I)
    elif case == "ss_udl":
        M = load * L ** 2 / 8; V = load * L / 2
        delta = (5 * load * L ** 4 / 384) / (E * I)
    elif case == "cant_tip":
        M = load * L; V = load
        delta = (load * L ** 3 / 3) / (E * I)
    else:  # cant_udl
        M = load * L ** 2 / 2; V = load * L
        delta = (load * L ** 4 / 8) / (E * I)

    sigma = (M * c / I) if c else None
    outputs = [
        _out("Max bending moment", _num(M, 2), "N·m"),
        _out("Max shear force", _num(V, 2), "N"),
        _out("Max deflection", _num(delta * 1e3, 4), "mm"),
        _out("Max bending stress", _num(sigma / 1e6, 2) if sigma is not None else None, "MPa",
             "" if c else "supply neutral-fibre offset c (mm) for stress"),
    ]
    notes = ["Standard beam formulae — matches SZM KB entity EQ-BEAM-CANTILEVER family."]
    return {"outputs": outputs, "notes": notes}


def _solve_buckling(p: Dict[str, Any]) -> Dict[str, Any]:
    E = _f(p, "youngs") * GPA
    I = _f(p, "inertia") * CM4
    L = _f(p, "length")
    K = _f(p, "end_factor") if "end_factor" in p else 1.0
    A = _f(p, "area") * 1e-4 if "area" in p else None  # cm² → m²
    sy = _f(p, "yield") * 1e6 if "yield" in p else None  # MPa → Pa

    Leff = K * L
    pcr = math.pi ** 2 * E * I / Leff ** 2
    outputs = [
        _out("Effective length KL", _num(Leff, 3), "m"),
        _out("Critical (Euler) load", _num(pcr / 1e3, 3), "kN"),
    ]
    if A:
        scr = pcr / A
        outputs.append(_out("Critical stress", _num(scr / 1e6, 2), "MPa"))
        r = math.sqrt(I / A)
        outputs.append(_out("Slenderness λ = KL/r", _num(Leff / r, 1), ""))
        if sy:
            ok = scr < sy
            outputs.append(_out("Euler valid (σcr < σy)", "YES" if ok else "NO", "",
                                "" if ok else "Column yields before buckling — use Johnson/inelastic formula"))
    notes = ["Pcr = π²EI/(KL)² — SZM KB entity EQ-EULER-BUCKLING."]
    return {"outputs": outputs, "notes": notes}


def _solve_von_mises(p: Dict[str, Any]) -> Dict[str, Any]:
    sx = _f(p, "sx") * 1e6
    sy_ = _f(p, "sy") * 1e6
    sz = _f(p, "sz") * 1e6 if "sz" in p else 0.0
    txy = _f(p, "txy") * 1e6 if "txy" in p else 0.0
    tyz = _f(p, "tyz") * 1e6 if "tyz" in p else 0.0
    tzx = _f(p, "tzx") * 1e6 if "tzx" in p else 0.0

    vm = math.sqrt(
        0.5 * ((sx - sy_) ** 2 + (sy_ - sz) ** 2 + (sz - sx) ** 2)
        + 3 * (txy ** 2 + tyz ** 2 + tzx ** 2)
    )
    tmax = math.sqrt(
        ((sx - sy_) / 2) ** 2 + txy ** 2
    ) if not any([tyz, tzx]) else vm / 2
    outputs = [
        _out("Von Mises equivalent stress", _num(vm / 1e6, 3), "MPa"),
        _out("Max in-plane shear (est.)", _num(tmax / 1e6, 3), "MPa"),
    ]
    yield_strength = _f(p, "yield") * 1e6 if "yield" in p else None
    if yield_strength:
        sf = yield_strength / vm if vm else float("inf")
        outputs.append(_out("Yield safety factor", _num(sf, 3), "",
                            "SAFE" if sf >= 1.5 else ("MARGINAL" if sf >= 1 else "YIELDS")))
    notes = ["σv from the six stress components — SZM KB entity EQ-VON-MISES."]
    return {"outputs": outputs, "notes": notes}


def _solve_shaft(p: Dict[str, Any]) -> Dict[str, Any]:
    P_kw = _f(p, "power")
    n = _f(p, "rpm")
    d = _f(p, "diameter") * MM  # m
    T = 60 * P_kw * 1e3 / (2 * math.pi * n)  # N·m
    J = math.pi * d ** 4 / 32
    tau = T * (d / 2) / J
    outputs = [
        _out("Torque T = 9549·P/n", _num(T, 3), "N·m"),
        _out("Polar second moment J", _num(J * 1e8, 3), "cm⁴"),
        _out("Max shear stress τ = 16T/πd³", _num(tau / 1e6, 3), "MPa"),
    ]
    if "length" in p and "shear_modulus" in p:
        L = _f(p, "length")
        G = _f(p, "shear_modulus") * GPA
        theta = T * L / (G * J)  # rad
        outputs.append(_out("Angle of twist", _num(math.degrees(theta), 5), "°"))
    if "allowable" in p:
        tau_allow = _f(p, "allowable") * 1e6
        d_req = (16 * T / (math.pi * tau_allow)) ** (1 / 3)
        outputs.append(_out("Required diameter @ τ_allow", _num(d_req * 1e3, 2), "mm"))
    notes = ["Solid circular shaft; τ = 16T/πd³, θ = TL/GJ — SZM KB entity EQ-TORSION."]
    return {"outputs": outputs, "notes": notes}


def _solve_gear(p: Dict[str, Any]) -> Dict[str, Any]:
    z1 = int(_f(p, "teeth_driver"))
    z2 = int(_f(p, "teeth_driven"))
    m = _f(p, "module")  # mm
    n1 = _f(p, "rpm_driver")
    T1 = _f(p, "torque") if "torque" in p else None
    eta = _f(p, "efficiency") / 100 if "efficiency" in p else 0.98

    i = z2 / z1
    d1, d2 = m * z1, m * z2
    a = m * (z1 + z2) / 2
    n2 = n1 / i
    outputs = [
        _out("Gear ratio i", _num(i, 4), ""),
        _out("Pitch diameter d1 / d2", f"{_num(d1, 2)} / {_num(d2, 2)}", "mm"),
        _out("Centre distance", _num(a, 3), "mm"),
        _out("Output speed", _num(n2, 2), "rpm"),
    ]
    if T1 is not None:
        T2 = T1 * i * eta
        Ft = 2 * T1 / (d1 * MM) / 1000  # kN tangential (d1 in mm→m)
        outputs += [
            _out("Input torque", _num(T1, 3), "N·m"),
            _out("Output torque (×i×η)", _num(T2, 3), "N·m"),
            _out("Tangential tooth load", _num(Ft, 4), "kN"),
        ]
    notes = [" Spur gear geometry — SZM KB entity EQ-GEAR-RATIO; AGMA rating not included."]
    return {"outputs": outputs, "notes": notes}


def _solve_spring(p: Dict[str, Any]) -> Dict[str, Any]:
    G = _f(p, "shear_modulus") * 1e6      # GPa → MPa(=N/mm²)
    d = _f(p, "wire_diameter")            # mm
    D = _f(p, "coil_diameter")            # mm (mean)
    N = _f(p, "active_coils")
    F = _f(p, "load")                     # N

    C = D / d
    Kw = (4 * C - 1) / (4 * C - 4) + 0.615 / C
    k = G * d ** 4 / (8 * D ** 3 * N)     # N/mm
    delta = F / k
    tau = 8 * F * D * Kw / (math.pi * d ** 3)  # MPa
    solid_len = (N + 2) * d
    outputs = [
        _out("Spring rate k = Gd⁴/8D³N", _num(k, 4), "N/mm"),
        _out("Deflection at load", _num(delta, 3), "mm"),
        _out("Shear stress (Wahl)", _num(tau, 2), "MPa"),
        _out("Wahl factor Kw", _num(Kw, 4), ""),
        _out("Spring index C = D/d", _num(C, 3), "",
             "healthy 4–12" if 4 <= C <= 12 else "outside recommended 4–12 range"),
        _out("Solid length (sq & ground)", _num(solid_len, 2), "mm"),
    ]
    notes = ["Helical compression spring — SZM KB entity EQ-SPRING-RATE."]
    return {"outputs": outputs, "notes": notes}


def _solve_bearing(p: Dict[str, Any]) -> Dict[str, Any]:
    C = _f(p, "dynamic_capacity") * 1e3   # kN → N
    P = _f(p, "load") * 1e3
    n = _f(p, "rpm")
    btype = str(p.get("type", "ball"))
    p_exp = 3.0 if btype == "ball" else 10 / 3

    L10 = (C / P) ** p_exp                # 10⁶ revolutions
    L10h = L10 * 1e6 / (60 * n) if n else None
    outputs = [
        _out("Rating life L10", _num(L10, 3), "10⁶ rev"),
        _out("Life at speed L10h", _num(L10h, 1), "hours") if L10h is not None else _out("Life at speed L10h", None, "hours"),
        _out("Exponent p", p_exp, "", "ball" if btype == "ball" else "roller"),
    ]
    notes = [
        "L10 = (C/P)^p × 10⁶ rev — ISO 281 basic rating life, SZM KB entities EQ-BEARING-L10 / STD-ISO281.",
        "For adjusted life (a1·a2·a3·η) apply service factors separately.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_bolt(p: Dict[str, Any]) -> Dict[str, Any]:
    d = _f(p, "diameter") * MM            # m
    Fp = _f(p, "preload") * 1e3           # kN → N
    K = _f(p, "nut_factor") if "nut_factor" in p else 0.2

    T = K * d * Fp
    A_nom = math.pi * d ** 2 / 4
    sigma = Fp / A_nom
    outputs = [
        _out("Tightening torque T = K·d·F", _num(T, 2), "N·m"),
        _out("Preload (clamp force)", _num(Fp / 1e3, 3), "kN"),
        _out("Nominal tensile stress", _num(sigma / 1e6, 1), "MPa",
             "nominal area — use proof area for precision"),
    ]
    if "proof" in p:
        proof = _f(p, "proof")            # MPa
        util = sigma / (proof * 1e6)
        outputs.append(_out("Proof-load utilisation", _num(util * 100, 1), "%",
                            "typical target 60–90%" ))
    notes = [
        "Short-form torque–tension; K≈0.20 dry zinc, 0.16 lubricated, 0.30 hot-dip galvanized.",
    ]
    return {"outputs": outputs, "notes": notes}


# ---------------------------------------------------------------------------
# fluids / ChEDL calculators (MIT)
# ---------------------------------------------------------------------------

def _solve_pipe_flow(p: Dict[str, Any]) -> Dict[str, Any]:
    from fluids.friction import Blasius, Colebrook, Churchill_1973

    Q = _f(p, "flow") / 3600              # m³/h → m³/s
    D = _f(p, "diameter") * MM
    L = _f(p, "length")
    eps = _f(p, "roughness") * MM if "roughness" in p else 4.5e-5  # commercial steel default
    rho = _f(p, "density") if "density" in p else 998.0
    mu = _f(p, "viscosity") if "viscosity" in p else 1.0e-3

    A = math.pi * D ** 2 / 4
    v = Q / A
    Re = rho * v * D / mu
    laminar = Re < 2300
    if laminar:
        f = 64 / Re if Re > 0 else 0.0
        f_cb = f_ch = None
        regime = "laminar (64/Re)"
    else:
        f = Colebrook(Re=Re, eD=eps / D)
        f_cb = Colebrook(Re=Re, eD=eps / D)
        f_ch = Churchill_1973(Re=Re, eD=eps / D)
        if Re < 1e5:
            f_bl = Blasius(Re)
        else:
            f_bl = None
        regime = "turbulent (Colebrook)"
    dP = f * (L / D) * rho * v ** 2 / 2
    P_hyd = Q * dP
    outputs = [
        _out("Flow velocity", _num(v, 3), "m/s",
             "" if v <= 3 else "above the 3 m/s erosion guideline"),
        _out("Reynolds number", _num(Re, 0), "", regime),
        _out("Friction factor (Colebrook)", _num(f_cb, 5) if f_cb is not None else _num(f, 5), ""),
        _out("Friction factor (Churchill)", _num(f_ch, 5) if f_ch is not None else None, ""),
        _out("Pressure drop ΔP", _num(dP / 1e3, 3), "kPa"),
        _out("Hydraulic power", _num(P_hyd, 2), "W"),
    ]
    if not laminar and Re < 1e5:
        try:
            outputs.insert(3, _out("Friction factor (Blasius)", _num(f_bl, 5), "", "smooth-pipe check"))
        except Exception:
            pass
    notes = [
        "Darcy–Weisbach with Colebrook–White & Churchill correlations — fluids/ChEDL (MIT).",
        "Roughness default 0.045 mm (commercial steel); minor losses (fittings) not included.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_valve(p: Dict[str, Any]) -> Dict[str, Any]:
    from fluids.control_valve import Cv_to_Kv, Kv_to_Cv

    mode = str(p.get("mode", "size_liquid"))
    outputs: List[Dict[str, Any]] = []
    if mode in ("kv_to_cv", "cv_to_kv"):
        if mode == "kv_to_cv":
            val = _f(p, "value")
            cv = Kv_to_Cv(val)
            outputs = [
                _out("Kv", _num(val, 4), "m³/h·bar⁻⁰·⁵"),
                _out("Cv", _num(cv, 4), "US gpm·psi⁻⁰·⁵"),
            ]
        else:
            val = _f(p, "value")
            kv = Cv_to_Kv(val)
            outputs = [
                _out("Cv", _num(val, 4), "US gpm·psi⁻⁰·⁵"),
                _out("Kv", _num(kv, 4), "m³/h·bar⁻⁰·⁵"),
            ]
    else:
        Q = _f(p, "flow")       # m³/h
        dP = _f(p, "delta_p")   # bar
        sg = _f(p, "specific_gravity") if "specific_gravity" in p else 1.0
        if dP <= 0:
            raise HTTPException(status_code=400, detail="delta_p must be > 0")
        kv = Q * math.sqrt(sg / dP)
        cv = Kv_to_Cv(kv)
        outputs = [
            _out("Required Kv", _num(kv, 4), "m³/h·bar⁻⁰·⁵"),
            _out("Required Cv", _num(cv, 4), "US gpm·psi⁻⁰·⁵"),
            _out("Kv = Cv/0.865 check", _num(cv * 0.865, 4), "", "should match Kv"),
        ]
    notes = ["Turbulent incompressible liquid sizing Kv = Q·√(SG/ΔP) — fluids/ChEDL (MIT)."]
    return {"outputs": outputs, "notes": notes}


def _solve_motor(p: Dict[str, Any]) -> Dict[str, Any]:
    from fluids.pump import CSA_motor_efficiency, Corripio_pump_efficiency

    Q = _f(p, "flow") / 3600              # m³/s
    H = _f(p, "head")                     # m
    sg = _f(p, "specific_gravity") if "specific_gravity" in p else 1.0
    pump_eff = _f(p, "pump_efficiency") / 100 if "pump_efficiency" in p else 0.70

    rho = sg * 999.0
    P_hyd = rho * 9.81 * Q * H            # W
    P_shaft = P_hyd / pump_eff
    motor_kw = P_shaft / 1e3
    try:
        motor_eff = CSA_motor_efficiency(P=P_shaft)
    except Exception:
        motor_eff = None
    P_elec = P_shaft / motor_eff if motor_eff else P_shaft

    outputs = [
        _out("Hydraulic power", _num(P_hyd / 1e3, 3), "kW"),
        _out("Pump shaft power", _num(P_shaft / 1e3, 3), "kW", f"at {pump_eff*100:.0f}% pump efficiency"),
    ]
    if motor_eff:
        outputs += [
            _out("NEMA Premium motor efficiency", _num(motor_eff * 100, 2), "%",
                 "fluids CSA_motor_efficiency curve"),
            _out("Electrical input power", _num(P_elec / 1e3, 3), "kW"),
        ]
    notes = ["P = ρ·g·Q·H; motor curve from fluids/ChEDL (MIT). VFD losses not included."]
    return {"outputs": outputs, "notes": notes}


# ---------------------------------------------------------------------------
# Engineering data tables (curated typical handbook values)
# ---------------------------------------------------------------------------

MATERIALS: List[Dict[str, Any]] = [
    # name, class, E GPa, G GPa, rho kg/m3, yield MPa, ultimate MPa, Se' MPa, CTE 1e-6/K, k W/mK, cp J/kgK, nu
    {"name": "S235JR structural steel", "class": "steel", "youngs": 210, "shear": 81, "density": 7850, "yield": 235, "ultimate": 360, "endurance": 180, "cte": 12.2, "conductivity": 50, "cp": 470, "poissons": 0.30},
    {"name": "C45 / 1.0503 (normalised)", "class": "steel", "youngs": 210, "shear": 81, "density": 7850, "yield": 340, "ultimate": 620, "endurance": 280, "cte": 11.7, "conductivity": 45, "cp": 470, "poissons": 0.30},
    {"name": "4140 / 42CrMo4 QT", "class": "steel", "youngs": 205, "shear": 79, "density": 7850, "yield": 655, "ultimate": 850, "endurance": 380, "cte": 12.0, "conductivity": 42, "cp": 490, "poissons": 0.30},
    {"name": "4340 QT", "class": "steel", "youngs": 205, "shear": 79, "density": 7850, "yield": 1100, "ultimate": 1250, "endurance": 500, "cte": 11.5, "conductivity": 44, "cp": 480, "poissons": 0.30},
    {"name": "17-4 PH H900", "class": "steel", "youngs": 197, "shear": 76, "density": 7750, "yield": 1170, "ultimate": 1310, "endurance": 500, "cte": 10.8, "conductivity": 18, "cp": 435, "poissons": 0.30},
    {"name": "Stainless 304 annealed", "class": "stainless", "youngs": 193, "shear": 75, "density": 8000, "yield": 240, "ultimate": 550, "endurance": 240, "cte": 17.3, "conductivity": 16, "cp": 500, "poissons": 0.30},
    {"name": "Stainless 316L annealed", "class": "stainless", "youngs": 193, "shear": 75, "density": 8000, "yield": 170, "ultimate": 485, "endurance": 220, "cte": 16.0, "conductivity": 16, "cp": 500, "poissons": 0.30},
    {"name": "Tool steel D2 hardened", "class": "tool steel", "youngs": 210, "shear": 82, "density": 7700, "yield": 1100, "ultimate": 1600, "endurance": 600, "cte": 7.5, "conductivity": 20, "cp": 460, "poissons": 0.28},
    {"name": "Tool steel H13 hardened", "class": "tool steel", "youngs": 210, "shear": 82, "density": 7750, "yield": 1000, "ultimate": 1500, "endurance": 550, "cte": 12.5, "conductivity": 24, "cp": 490, "poissons": 0.28},
    {"name": "EN-GJL-250 grey cast iron", "class": "cast iron", "youngs": 110, "shear": 45, "density": 7200, "yield": None, "ultimate": 250, "endurance": 110, "cte": 10.5, "conductivity": 48, "cp": 500, "poissons": 0.28},
    {"name": "EN-GJS-500-7 ductile iron", "class": "cast iron", "youngs": 169, "shear": 68, "density": 7100, "yield": 320, "ultimate": 500, "endurance": 190, "cte": 11.5, "conductivity": 32, "cp": 520, "poissons": 0.28},
    {"name": "Aluminium 6061-T6", "class": "aluminium", "youngs": 69, "shear": 26, "density": 2700, "yield": 276, "ultimate": 310, "endurance": 95, "cte": 23.4, "conductivity": 167, "cp": 896, "poissons": 0.33},
    {"name": "Aluminium 6082-T6", "class": "aluminium", "youngs": 70, "shear": 26, "density": 2700, "yield": 260, "ultimate": 300, "endurance": 90, "cte": 23.0, "conductivity": 170, "cp": 900, "poissons": 0.33},
    {"name": "Aluminium 7075-T6", "class": "aluminium", "youngs": 71.7, "shear": 27, "density": 2810, "yield": 503, "ultimate": 572, "endurance": 160, "cte": 23.6, "conductivity": 130, "cp": 880, "poissons": 0.33},
    {"name": "Aluminium 2024-T3", "class": "aluminium", "youngs": 73.1, "shear": 28, "density": 2780, "yield": 345, "ultimate": 483, "endurance": 140, "cte": 23.2, "conductivity": 121, "cp": 875, "poissons": 0.33},
    {"name": "Titanium Gr2 (commercial)", "class": "titanium", "youngs": 105, "shear": 39, "density": 4510, "yield": 275, "ultimate": 345, "endurance": 170, "cte": 8.6, "conductivity": 17, "cp": 520, "poissons": 0.34},
    {"name": "Ti-6Al-4V annealed", "class": "titanium", "youngs": 114, "shear": 42, "density": 4430, "yield": 880, "ultimate": 950, "endurance": 450, "cte": 8.6, "conductivity": 6.7, "cp": 560, "poissons": 0.34},
    {"name": "Inconel 718", "class": "superalloy", "youngs": 200, "shear": 77, "density": 8190, "yield": 1030, "ultimate": 1275, "endurance": 500, "cte": 13.0, "conductivity": 11.4, "cp": 435, "poissons": 0.30},
    {"name": "Brass CuZn37", "class": "copper", "youngs": 113, "shear": 42, "density": 8500, "yield": 260, "ultimate": 430, "endurance": 130, "cte": 20.0, "conductivity": 110, "cp": 380, "poissons": 0.34},
    {"name": "Phosphor bronze CuSn8", "class": "copper", "youngs": 108, "shear": 40, "density": 8800, "yield": 420, "ultimate": 630, "endurance": 200, "cte": 18.0, "conductivity": 50, "cp": 380, "poissons": 0.34},
    {"name": "PEEK", "class": "plastic", "youngs": 3.6, "shear": 1.3, "density": 1300, "yield": 97, "ultimate": 100, "endurance": 30, "cte": 47.0, "conductivity": 0.25, "cp": 1400, "poissons": 0.40},
    {"name": "PA66 (nylon, dry)", "class": "plastic", "youngs": 2800 / 1000, "shear": 1.0, "density": 1140, "yield": 80, "ultimate": 90, "endurance": 25, "cte": 80.0, "conductivity": 0.25, "cp": 1700, "poissons": 0.39},
    {"name": "POM acetal", "class": "plastic", "youngs": 2.8, "shear": 1.1, "density": 1410, "yield": 68, "ultimate": 72, "endurance": 20, "cte": 110.0, "conductivity": 0.31, "cp": 1500, "poissons": 0.35},
    {"name": "PTFE", "class": "plastic", "youngs": 0.4, "shear": 0.15, "density": 2200, "yield": None, "ultimate": 25, "endurance": None, "cte": 135.0, "conductivity": 0.25, "cp": 1050, "poissons": 0.46},
]

# ISO 262 preferred coarse + common fine threads: label → (d mm, pitch mm)
ISO_THREADS: Dict[str, tuple] = {
    "M3": (3, 0.5), "M4": (4, 0.7), "M5": (5, 0.8), "M6": (6, 1.0),
    "M8": (8, 1.25), "M10": (10, 1.5), "M12": (12, 1.75), "M14": (14, 2.0),
    "M16": (16, 2.0), "M18": (18, 2.5), "M20": (20, 2.5), "M22": (22, 2.5),
    "M24": (24, 3.0), "M27": (27, 3.0), "M30": (30, 3.5), "M33": (33, 3.5),
    "M36": (36, 4.0), "M39": (39, 4.0),
    "M8x1 (fine)": (8, 1.0), "M10x1.25 (fine)": (10, 1.25),
    "M12x1.25 (fine)": (12, 1.25), "M16x1.5 (fine)": (16, 1.5),
    "M20x1.5 (fine)": (20, 1.5), "M24x2 (fine)": (24, 2.0),
}
# proof stress per property class (ISO 898-1 / ISO 3506), MPa
THREAD_CLASSES: Dict[str, float] = {"8.8": 600, "10.9": 830, "12.9": 970, "A2-70": 310, "A4-80": 600}

# DIN 6885 parallel keys: shaft d upper bound (mm) → (b, h) mm
DIN_KEYS: List[tuple] = [
    (6, 2, 2), (8, 3, 3), (10, 4, 4), (12, 4, 4), (17, 5, 5), (22, 6, 6),
    (30, 8, 7), (38, 10, 8), (44, 12, 8), (50, 14, 9), (58, 16, 10),
    (65, 18, 11), (75, 20, 12), (85, 22, 14), (95, 25, 14), (110, 28, 16),
]

# Marin surface factors (Shigley): Ka = a * Su^b  (Su in MPa)
_MARIN_SURFACE = {"machined": (4.51, -0.265), "hot_rolled": (57.7, -0.718), "forged": (272, -0.155)}
_MARIN_LOAD = {"bending": 1.0, "axial": 0.85, "torsion": 0.59}
_MARIN_REL = {"50": 1.0, "90": 0.897, "99": 0.814, "99.9": 0.753}


def _thread_stress_area(d: float, p: float) -> float:
    """ISO tensile stress area As = π/4 · (d − 0.9382·p)² [mm²]."""
    return math.pi / 4 * (d - 0.9382 * p) ** 2


# ---------------------------------------------------------------------------
# New solvers — Strength / Fabrication / Thermal / Tools
# ---------------------------------------------------------------------------

def _solve_pressure_vessel(p: Dict[str, Any]) -> Dict[str, Any]:
    shape = str(p.get("shape", "cylinder"))
    P = _f(p, "pressure")            # MPa
    D = _f(p, "diameter")            # mm (inner)
    S = _f(p, "allowable")           # MPa
    E = _f(p, "joint_eff") if "joint_eff" in p else 0.85
    c = _f(p, "corrosion") if "corrosion" in p else 1.0
    R = D / 2

    if shape == "sphere":
        t_req = P * R / (2 * S * E - 0.6 * P)
    else:
        t_req = P * R / (S * E - 0.6 * P)
    t_design = math.ceil((t_req + c) / 0.5) * 0.5   # round up to 0.5 mm
    if shape == "sphere":
        p_mawp = 2 * S * E * t_design / (R + 0.6 * t_design)
    else:
        p_mawp = S * E * t_design / (R + 0.6 * t_design)

    t_eff = max(t_design - c, 0.1)
    if shape == "sphere":
        hoop = P * (R + 0.5 * t_eff) / (t_eff * E)
    else:
        hoop = P * (R + 0.5 * t_eff) / (t_eff * E)

    outputs = [
        _out("Required pressure thickness", _num(t_req, 2), "mm", "ASME UG-27 thin-wall form"),
        _out("Design thickness (+ corrosion)", _num(t_design, 2), "mm"),
        _out("MAWP at design thickness", _num(p_mawp, 2), "MPa"),
        _out("Hoop membrane stress", _num(hoop, 1), "MPa"),
    ]
    if shape == "cylinder":
        outputs.append(_out("Longitudinal stress", _num(hoop / 2, 1), "MPa"))
    thick = t_design > 0.1 * D
    ri, ro = R / 1000, (R + t_design) / 1000
    if thick:
        sig_t = P * (ri ** 2 + ro ** 2) / (ro ** 2 - ri ** 2)
        sig_z = P * ri ** 2 / (ro ** 2 - ri ** 2) if shape == "cylinder" else sig_t
        vm = math.sqrt(sig_t ** 2 + sig_z ** 2 - sig_t * sig_z)
        outputs.append(_out("Lamé hoop stress (ID)", _num(sig_t, 1), "MPa",
                            "thick-wall — t > D/10, use Lame not thin-wall"))
        outputs.append(_out("Lamé von Mises (ID)", _num(vm, 1), "MPa"))
    notes = [
        "ASME VIII-1 UG-27 thin-wall: t = PR/(SE − 0.6P); sphere denominator 2SE.",
        "S = allowable design stress, E = radiographic joint efficiency. Verify against code tables.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_fatigue(p: Dict[str, Any]) -> Dict[str, Any]:
    sa = _f(p, "sigma_a")            # MPa alternating
    sm = _f(p, "sigma_m")            # MPa mean
    su = _f(p, "ultimate")           # MPa
    sy = _f(p, "yield") if "yield" in p else 0.6 * su
    surface = str(p.get("surface", "machined"))
    d_mm = _f(p, "diameter") if "diameter" in p else 30.0
    load = str(p.get("load", "bending"))
    rel = str(p.get("reliability", "50"))
    Kt = _f(p, "kt") if "kt" in p else 1.0
    q = _f(p, "q") if "q" in p else 0.8

    a, b = _MARIN_SURFACE.get(surface, _MARIN_SURFACE["machined"])
    Ka = a * su ** b
    Kb = 1.24 * (min(max(d_mm, 2.79), 51.2)) ** -0.076
    Kc = _MARIN_LOAD.get(load, 1.0)
    Ke = _MARIN_REL.get(rel, 1.0)
    Se_prime = 0.5 * su if su <= 1400 else 700.0
    Se = Ka * Kb * Kc * Ke * Se_prime
    Kf = 1 + q * (Kt - 1)
    sa_eff = Kf * sa

    n_goodman = 1 / (sa_eff / Se + sm / su) if sm > 0 else float("inf")
    n_soderberg = 1 / (sa_eff / Se + sm / sy) if sm > 0 else float("inf")
    # Gerber: (sm·n/su)² + sa_eff·n/Se = 1 → quadratic in n
    A = (sm / su) ** 2
    B = sa_eff / Se
    n_gerber = (-B + math.sqrt(B * B + 4 * A)) / (2 * A) if A > 0 else Se / sa_eff
    if sm <= 0:
        n_yield = sy / (sa_eff + abs(sm))
    else:
        n_yield = sy / (sa_eff + sm) if (sa_eff + sm) > 0 else float("inf")

    n_min = min(n_goodman, n_soderberg, n_gerber, n_yield)
    verdict = "SAFE" if n_min >= 1.5 else ("MARGINAL" if n_min >= 1.2 else ("LOW MARGIN" if n_min >= 1.0 else "FAILURE"))
    outputs = [
        _out("Endurance limit Se' (unmodified)", _num(Se_prime, 1), "MPa"),
        _out("Corrected Se (Marin)", _num(Se, 1), "MPa",
             f"Ka={Ka:.3f} Kb={Kb:.3f} Kc={Kc:.2f} Ke={Ke:.3f}"),
        _out("Fatigue stress conc. Kf", _num(Kf, 3), ""),
        _out("Goodman safety factor", _num(n_goodman if math.isfinite(n_goodman) else None, 3), ""),
        _out("Gerber safety factor", _num(n_gerber, 3), ""),
        _out("Soderberg safety factor", _num(n_soderberg if math.isfinite(n_soderberg) else None, 3), ""),
        _out("Yield check n", _num(n_yield, 3), ""),
        _out("Verdict", verdict, "", "target n ≥ 1.5"),
    ]
    notes = [
        "Marin factors + Goodman/Gerber/Soderberg (Shigley) — KB entity EQ-FATIGUE- Goodman family.",
        "Mean stress treated as tensile; compressive mean uses yield check only.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_thread(p: Dict[str, Any]) -> Dict[str, Any]:
    size = str(p.get("size", "M12"))
    prop_class = str(p.get("property_class", "8.8"))
    preload_pct = _f(p, "preload_pct") / 100 if "preload_pct" in p else 0.75
    K = _f(p, "nut_factor") if "nut_factor" in p else 0.2

    if size not in ISO_THREADS:
        raise HTTPException(status_code=400, detail=f"Unknown thread size '{size}'")
    d, pitch = ISO_THREADS[size]
    As = _thread_stress_area(d, pitch)
    Sp = THREAD_CLASSES.get(prop_class, 600)
    proof_load = As * Sp                      # N
    target = preload_pct * proof_load         # N
    T = K * (d / 1000) * target               # N·m
    util = target / proof_load * 100

    outputs = [
        _out("Tensile stress area As", _num(As, 2), "mm²", f"pitch {pitch} mm"),
        _out("Proof load (class {0})".format(prop_class), _num(proof_load / 1e3, 2), "kN", f"Sp = {Sp} MPa"),
        _out("Target preload", _num(target / 1e3, 2), "kN", f"{preload_pct*100:.0f}% of proof"),
        _out("Tightening torque T = K·d·F", _num(T, 1), "N·m", f"K = {K}"),
        _out("Preload utilisation", _num(util, 1), "%"),
    ]
    notes = [
        "ISO 898-1/3506: As = π/4·(d − 0.9382p)²; torque–tension ±25–30% scatter with K.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_weld(p: Dict[str, Any]) -> Dict[str, Any]:
    z = _f(p, "leg")                # mm
    L = _f(p, "length")             # mm
    n = int(_f(p, "count")) if "count" in p else 1
    F = _f(p, "load") * 1e3         # kN → N
    tau_allow = _f(p, "tau_allow") if "tau_allow" in p else 115.0  # MPa

    a = 0.707 * z
    A = a * L * n
    tau = F / A
    util = tau / tau_allow * 100
    z_req = F / (0.707 * L * n * tau_allow)

    outputs = [
        _out("Throat a = 0.707·z", _num(a, 2), "mm"),
        _out("Effective area", _num(A, 1), "mm²", f"{n} × {L} mm"),
        _out("Shear stress τ", _num(tau, 1), "MPa"),
        _out("Utilisation", _num(util, 1), "%", f"τ_allow = {tau_allow} MPa"),
        _out("Required leg for τ_allow", _num(z_req, 2), "mm"),
    ]
    notes = [
        "Equal-leg fillet in shear; τ_allow ≈ 0.3·SU with static load (Shigley/AISC).",
        "Min leg ≈ max(3 mm, 0.7·thinner part); dynamic loads need derating.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_bend(p: Dict[str, Any]) -> Dict[str, Any]:
    t = _f(p, "thickness")
    r = _f(p, "inner_radius")
    angle = _f(p, "angle")
    K = _f(p, "k_factor") if "k_factor" in p else 0.44
    L1 = _f(p, "flange1") if "flange1" in p else 0.0
    L2 = _f(p, "flange2") if "flange2" in p else 0.0

    theta = math.radians(angle)
    ba = theta * (r + K * t)                     # bend allowance
    ossb = (r + t) * math.tan(theta / 2)         # outside setback
    bd = 2 * ossb - ba                           # bend deduction
    outputs = [
        _out("Bend allowance BA", _num(ba, 2), "mm"),
        _out("Outside setback OSSB", _num(ossb, 2), "mm"),
        _out("Bend deduction BD", _num(bd, 2), "mm"),
    ]
    if L1 or L2:
        flat = L1 + L2 - bd
        outputs.append(_out("Flat pattern length", _num(flat, 2), "mm", "L1 + L2 − BD"))
    outputs.append(_out("Min flange (rule of thumb)", _num(r + 2 * t, 2), "mm", "flange ≥ r + 2t"))
    notes = [
        "Air-bend neutral factor K ≈ 0.33–0.5 (default 0.44); tune from test bends per material.",
        "Springback grows with σy/E — compensate angle or overbend.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_key(p: Dict[str, Any]) -> Dict[str, Any]:
    d = _f(p, "shaft_diameter")     # mm
    T = _f(p, "torque")             # N·m
    L = _f(p, "key_length")         # mm
    tau_allow = _f(p, "tau_allow") if "tau_allow" in p else 80.0    # MPa
    p_allow = _f(p, "bearing_allow") if "bearing_allow" in p else 180.0  # MPa

    key = next(((b, h) for dmax, b, h in DIN_KEYS if d <= dmax), (28, 16))
    b, h = key
    tau = 2 * T * 1e3 / (d * b * L)               # MPa
    bearing = 4 * T * 1e3 / (d * (h / 2) * L)     # MPa (k = h/2)
    L_req_t = 2 * T * 1e3 / (d * b * tau_allow)
    L_req_b = 4 * T * 1e3 / (d * (h / 2) * p_allow)

    outputs = [
        _out("Key b × h (DIN 6885)", f"{b} × {h}", "mm"),
        _out("Shear stress τ", _num(tau, 1), "MPa", f"allow {tau_allow}"),
        _out("Bearing stress p", _num(bearing, 1), "MPa", f"allow {p_allow}"),
        _out("Required length (shear)", _num(L_req_t, 1), "mm"),
        _out("Required length (bearing)", _num(L_req_b, 1), "mm"),
        _out("Governing length", _num(max(L_req_t, L_req_b), 1), "mm"),
    ]
    notes = [
        "τ = 2T/(d·b·L); p = 4T/(d·k·L) with k = h/2. Hub governs in most designs.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_flywheel(p: Dict[str, Any]) -> Dict[str, Any]:
    shape = str(p.get("shape", "rim"))
    m = _f(p, "mass")               # kg
    r = _f(p, "radius") / 1000      # mm → m
    rpm = _f(p, "rpm")
    sigma_allow = _f(p, "allowable") if "allowable" in p else 160.0  # MPa
    rho = _f(p, "density") if "density" in p else 7850.0

    I = m * r ** 2 if shape == "rim" else 0.5 * m * r ** 2
    omega = 2 * math.pi * rpm / 60
    E = 0.5 * I * omega ** 2        # J
    v = omega * r
    k_stress = 1.0 if shape == "rim" else 0.41   # σ = k·ρ·v²
    sigma = k_stress * rho * v ** 2 / 1e6        # MPa
    v_burst = math.sqrt(sigma_allow * 1e6 / (k_stress * rho))
    n_burst = v_burst * 60 / (2 * math.pi * r)

    outputs = [
        _out("Mass moment of inertia I", _num(I, 5), "kg·m²", "thin rim mr²" if shape == "rim" else "solid disc ½mr²"),
        _out("Stored energy", _num(E / 1e3, 3), "kJ"),
        _out("Specific energy", _num(E / m / 1e3, 3), "kJ/kg"),
        _out("Rim/outer velocity", _num(v, 1), "m/s"),
        _out("Hoop stress", _num(sigma, 1), "MPa", f"allow {sigma_allow}"),
        _out("Burst speed", _num(n_burst, 0), "rpm", f"margin ×{_num(n_burst / rpm, 2) if rpm else '—'}"),
    ]
    notes = [
        "Rim: σ = ρv²; solid disc: σmax ≈ 0.41·ρv². Containment casing mandatory near burst.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_critical_speed(p: Dict[str, Any]) -> Dict[str, Any]:
    d = _f(p, "diameter") / 1000    # mm → m
    L = _f(p, "length")             # m
    m = _f(p, "disc_mass")          # kg
    E = _f(p, "youngs") * GPA
    rpm_op = _f(p, "operating_rpm") if "operating_rpm" in p else 1450.0

    I = math.pi * d ** 4 / 64
    delta = m * 9.81 * L ** 3 / (48 * E * I)     # m, centre deflection (Rayleigh)
    fn = math.sqrt(9.81 / delta) / (2 * math.pi)  # Hz
    n_crit = 60 * fn
    margin = (n_crit - rpm_op) / rpm_op * 100 if rpm_op else None

    outputs = [
        _out("Static deflection δ", _num(delta * 1e3, 4), "mm", "disc weight only"),
        _out("Natural frequency fn", _num(fn, 2), "Hz"),
        _out("Critical speed", _num(n_crit, 0), "rpm"),
        _out("Margin vs operating", _num(margin, 1), "%"),
        _out("Verdict",
             "DANGER — inside ±20% band" if margin is not None and abs(margin) < 20
             else ("SOFT rotor OK" if margin is not None and margin > 0 else "stiff design — above critical"),
             "", "stiff/shaft first mode adds ~0.5× disc mass"),
    ]
    notes = [
        "Rayleigh single-disc estimate, simply supported; keep operating speed outside 0.8–1.25 × Nc.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_hydraulic_cylinder(p: Dict[str, Any]) -> Dict[str, Any]:
    D = _f(p, "bore")               # mm
    d = _f(p, "rod") if "rod" in p else 0.0
    P = _f(p, "pressure")           # bar
    Q = _f(p, "flow") if "flow" in p else 25.0  # L/min

    A_b = math.pi * D ** 2 / 4
    A_r = A_b - math.pi * d ** 2 / 4
    thrust = P * 0.1 * A_b / 1e3    # kN (1 bar = 0.1 N/mm²)
    retract = P * 0.1 * A_r / 1e3
    v_ext = Q * 1e6 / 60 / A_b      # mm/s
    v_ret = Q * 1e6 / 60 / A_r if A_r > 0 else None
    q_100 = 100 * A_b * 60 / 1e6    # L/min for 100 mm/s

    outputs = [
        _out("Bore area", _num(A_b, 1), "mm²"),
        _out("Extend thrust", _num(thrust, 2), "kN", f"≈ {thrust / 9.81:.1f} tf"),
        _out("Retract thrust", _num(retract, 2), "kN") if d else _out("Retract thrust", None, "kN", "no rod input"),
        _out("Extend speed @ Q", _num(v_ext, 1), "mm/s"),
        _out("Retract speed @ Q", _num(v_ret, 1), "mm/s") if v_ret else _out("Retract speed @ Q", None, "mm/s"),
        _out("Flow for 100 mm/s", _num(q_100, 2), "L/min"),
    ]
    notes = ["F = p·A; v = Q/A. Add 10–20% for seal friction; rod buckling check for long strokes."]
    return {"outputs": outputs, "notes": notes}


def _coolprop():
    try:
        import CoolProp.CoolProp as CP
        return CP
    except ImportError:
        return None


def _solve_npsh(p: Dict[str, Any]) -> Dict[str, Any]:
    CP = _coolprop()
    if CP is None:
        raise HTTPException(status_code=503, detail="CoolProp not installed")
    fluid = str(p.get("fluid", "Water"))
    T_C = _f(p, "temperature")
    alt = _f(p, "altitude") if "altitude" in p else 0.0
    h_static = _f(p, "static_head") if "static_head" in p else 2.0
    h_fric = _f(p, "friction_loss") if "friction_loss" in p else 0.5
    sump = _f(p, "sump_gauge") if "sump_gauge" in p else 0.0   # bar g
    npshr = _f(p, "npshr") if "npshr" in p else 3.0

    T_K = T_C + 273.15
    p_atm = 101.325 * (1 - 2.25577e-5 * alt) ** 5.25588        # kPa
    try:
        p_vap = CP.PropsSI("P", "T", T_K, "Q", 0, fluid)       # Pa
        rho = CP.PropsSI("D", "T", T_K, "P", p_atm * 1e3, fluid)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"CoolProp: {exc}")
    npsh_a = (p_atm * 1e3 - p_vap) / (rho * 9.81) + h_static - h_fric + sump * 1e5 / (rho * 9.81)
    ratio = npsh_a / npshr if npshr else None
    verdict = ("CAVITATION RISK" if npsh_a < npshr else
               "marginal" if ratio and ratio < 1.3 else "good")
    outputs = [
        _out("Vapour pressure", _num(p_vap / 1e3, 3), "kPa", f"{fluid} @ {T_C} °C"),
        _out("Density", _num(rho, 1), "kg/m³"),
        _out("Atmospheric pressure", _num(p_atm, 2), "kPa", f"{alt} m altitude"),
        _out("NPSH available", _num(npsh_a, 3), "m"),
        _out("NPSH required", _num(npshr, 3), "m"),
        _out("Margin ratio", _num(ratio, 3), "", "HI suggests ≥ 1.1–1.3"),
        _out("Verdict", verdict, ""),
    ]
    notes = ["NPSHa = (Patm − Pvap)/ρg + h_static − h_friction + sump gauge. Hot liquids kill margin."]
    return {"outputs": outputs, "notes": notes}


def _solve_lmtd(p: Dict[str, Any]) -> Dict[str, Any]:
    th_in = _f(p, "th_in"); th_out = _f(p, "th_out")
    tc_in = _f(p, "tc_in"); tc_out = _f(p, "tc_out")
    arrangement = str(p.get("arrangement", "counter"))
    U = _f(p, "u_value") if "u_value" in p else 800.0
    A = _f(p, "area") if "area" in p else 4.0

    if arrangement == "counter":
        dt1, dt2 = th_in - tc_out, th_out - tc_in
    else:
        dt1, dt2 = th_in - tc_in, th_out - tc_out
    if dt1 <= 0 or dt2 <= 0:
        raise HTTPException(status_code=400, detail="Temperature cross infeasible for selected arrangement (ΔT ≤ 0 at an end)")
    lmtd = dt1 if abs(dt1 - dt2) < 1e-9 else (dt1 - dt2) / math.log(dt1 / dt2)
    Q = U * A * lmtd
    # counter-flow check
    lmtd_counter = None
    if arrangement == "parallel":
        c1, c2 = th_in - tc_out, th_out - tc_in
        if c1 > 0 and c2 > 0:
            lmtd_counter = c1 if abs(c1 - c2) < 1e-9 else (c1 - c2) / math.log(c1 / c2)

    outputs = [
        _out("ΔT end 1 / end 2", f"{_num(dt1, 1)} / {_num(dt2, 1)}", "K"),
        _out("LMTD", _num(lmtd, 2), "K", arrangement),
    ]
    if lmtd_counter:
        outputs.append(_out("LMTD if counter-flow", _num(lmtd_counter, 2), "K"))
    outputs += [
        _out("Duty Q = U·A·LMTD", _num(Q / 1e3, 2), "kW", f"U={U} W/m²K, A={A} m²"),
        _out("Heat flux", _num(Q / A / 1e3, 1), "kW/m²"),
    ]
    notes = ["F correction ≈ 1 for pure counter/parallel; multi-pass shells need F charts (TEMA)."]
    return {"outputs": outputs, "notes": notes}


def _solve_heat_sink(p: Dict[str, Any]) -> Dict[str, Any]:
    P = _f(p, "power")              # W
    ta = _f(p, "ambient")           # °C
    tj_max = _f(p, "tj_max") if "tj_max" in p else 105.0
    rjc = _f(p, "rjc") if "rjc" in p else 0.5
    rcs = _f(p, "rcs") if "rcs" in p else 0.3
    regime = str(p.get("regime", "natural"))
    eta_fin = _f(p, "fin_eff") if "fin_eff" in p else 0.85

    h = 10.0 if regime == "natural" else 75.0
    r_total = (tj_max - ta) / P
    r_sa = r_total - rjc - rcs
    if r_sa <= 0:
        verdict = "impossible — reduce Rjc/Rcs or liquid-cool"
        area = None
    else:
        area = 1 / (h * eta_fin * r_sa)
        verdict = ("natural convection feasible" if regime == "natural"
                   else "forced convection feasible")
    outputs = [
        _out("Total Rθ allowed (j→a)", _num(r_total, 3), "K/W"),
        _out("Budget for sink Rθ(sa)", _num(r_sa, 3), "K/W", f"Rjc={rjc}, Rcs={rcs}"),
        _out("Convective h (assumed)", h, "W/m²K", regime),
        _out("Required surface area", _num(area, 3), "m²", f"fin efficiency {eta_fin}"),
        _out("Junction temp at limit", _num(ta + P * (rjc + rcs + (1 / (h * eta_fin * r_sa)) if area else 0), 1), "°C"),
        _out("Verdict", verdict, ""),
    ]
    notes = ["Natural h ≈ 5–15 W/m²K; forced ≈ 25–250. TIM Rcs typically 0.1–0.5 K/W."]
    return {"outputs": outputs, "notes": notes}


def _solve_thermal_expansion(p: Dict[str, Any]) -> Dict[str, Any]:
    alpha = _f(p, "cte") * 1e-6      # 1e-6/K → 1/K
    L = _f(p, "length")              # mm
    dT = _f(p, "delta_t")            # K
    E = _f(p, "youngs") * GPA if "youngs" in p else None
    constrained = str(p.get("constraint", "free")) == "constrained"
    sy = _f(p, "yield") * 1e6 if "yield" in p else None

    dL = alpha * dT * L
    outputs = [
        _out("Thermal expansion ΔL", _num(dL, 4), "mm"),
        _out("Final length", _num(L + dL, 3), "mm"),
        _out("Strain ε = α·ΔT", _num(alpha * dT * 1e6, 1), "µε"),
    ]
    if constrained and E:
        sigma = E * alpha * dT / 1e6  # MPa
        outputs.append(_out("Constrained thermal stress", _num(sigma, 1), "MPa", "compressive"))
        if sy:
            outputs.append(_out("% of yield", _num(sigma / (sy / 1e6), 1), "%"))
        outputs.append(_out("Buckling risk", "check slenderness" if sigma > 50 else "low", "",
                            "fully restrained members can buckle"))
    notes = ["σ = E·α·ΔT when fully restrained; leave expansion joints/free lengths in real layouts."]
    return {"outputs": outputs, "notes": notes}


def _solve_fluid_properties(p: Dict[str, Any]) -> Dict[str, Any]:
    CP = _coolprop()
    if CP is None:
        raise HTTPException(status_code=503, detail="CoolProp not installed")
    fluid = str(p.get("fluid", "Water"))
    T_C = _f(p, "temperature")
    P_bar = _f(p, "pressure") if "pressure" in p else 1.013
    T_K = T_C + 273.15
    P = P_bar * 1e5
    try:
        phase = CP.PhaseSI("T", T_K, "P", P, fluid)
        rho = CP.PropsSI("D", "T", T_K, "P", P, fluid)
        cp = CP.PropsSI("C", "T", T_K, "P", P, fluid)
        cv = CP.PropsSI("O", "T", T_K, "P", P, fluid)
        mu = CP.PropsSI("V", "T", T_K, "P", P, fluid)
        k = CP.PropsSI("L", "T", T_K, "P", P, fluid)
        w = CP.PropsSI("A", "T", T_K, "P", P, fluid)
        z = CP.PropsSI("Z", "T", T_K, "P", P, fluid)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"CoolProp cannot resolve '{fluid}' at this state: {exc}",
        )
    pr = cp * mu / k if k else None
    outputs = [
        _out("Phase", phase, ""),
        _out("Density ρ", _num(rho, 4), "kg/m³"),
        _out("Specific heat cp / cv", f"{_num(cp, 1)} / {_num(cv, 1)}", "J/(kg·K)"),
        _out("Viscosity μ", _num(mu, 8), "Pa·s"),
        _out("Thermal conductivity k", _num(k, 5), "W/(m·K)"),
        _out("Prandtl number", _num(pr, 4), ""),
        _out("Speed of sound", _num(w, 1), "m/s"),
        _out("Compressibility Z", _num(z, 5), ""),
    ]
    if rho < 100 and phase != "supercritical":
        outputs.append(_out("Note", "gas phase — pipe-flow calculator defaults assume liquids", ""))
    notes = ["CoolProp 8.x (MIT) reference EOS/Helmholtz models — feed ρ and μ into pipe-flow & NPSH calculators."]
    return {"outputs": outputs, "notes": notes}


# ---------------------------------------------------------------------------
# Depth-pass solvers (2026-12): column inelastic, gear rating, screw drives,
# chain drives, linear guides, bending/punching, servo inertia, fits.
# ---------------------------------------------------------------------------

# IT grades per ISO 286-1, µm, for nominal-size bands (mm): 1-3 … 400-500
_IT_BANDS = [1, 3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500]
_IT_GRADES: Dict[str, List[int]] = {
    "5":  [4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27, 32],
    "6":  [6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40, 45],
    "7":  [10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63, 70],
    "8":  [14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97, 105],
    "9":  [25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155, 165],
    "11": [60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400, 440],
    "12": [100, 120, 150, 180, 210, 250, 300, 350, 400, 460, 520, 570, 630, 690],
}
# shaft fundamental deviations in µm per band: (es, ei) — None = derived
_SHAFT_DEV: Dict[str, tuple] = {
    "f":  ([-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68], None),
    "g":  ([-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20], None),
    "h":  ([0] * 13, None),
    "js": None,  # ±IT/2 both ways
    "k":  (None, [0, 1, 1, 2, 2, 2, 2, 3, 3, 4, 4, 4, 4, 4]),
    "m":  (None, [2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 18, 20, 21, 21]),
    "n":  (None, [4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40, 41]),
    "p":  (None, [6, 12, 15, 18, 22, 26, 32, 37, 43, 48, 55, 60, 66, 66]),
    "r":  (None, [10, 15, 19, 23, 28, 34, 41, 51, 63, 72, 80, 88, 95, 95]),
    "s":  (None, [14, 19, 23, 28, 35, 43, 53, 71, 91, 109, 128, 148, 168, 168]),
}
_FIT_USE = {
    "h": "sliding/locational precision fit — free assembly, no play",
    "g": "precision running fit — oiled bearings, precision spindles",
    "js": "centering transition fit — location with easy assembly",
    "k": "locational transition fit — light press or hand press",
    "m": "interference for tight location — light press fit",
    "n": "light press fit — permanent location, light interference",
    "p": "press fit — permanent, needs arbor press",
    "r": "medium drive/interference fit — heavy press or shrink",
    "s": "heavy interference fit — shrink fit / press for heavy loads",
    "f": "running clearance fit — free rotation, guided bearings",
}


def _it_um(grade: str, d_nom: float) -> int:
    for i in range(len(_IT_BANDS) - 1):
        if _IT_BANDS[i] < d_nom <= _IT_BANDS[i + 1]:
            return _IT_GRADES[grade][i]
    raise HTTPException(status_code=400, detail="nominal size must be 1–500 mm")


def _solve_tolerance_fit(p: Dict[str, Any]) -> Dict[str, Any]:
    d_nom = _f(p, "nominal")
    hole_grade = str(p.get("hole_grade", "H7"))
    shaft_cls = str(p.get("shaft_class", "h6"))
    if not hole_grade.upper().startswith("H") or hole_grade[1:] not in _IT_GRADES:
        raise HTTPException(status_code=400, detail="hole class must be H5…H12 (H-basis system)")
    it_h = _it_um(hole_grade[1:], d_nom)
    it_s = _it_um(shaft_cls[-1], d_nom)
    dev = _SHAFT_DEV.get(shaft_cls[0].lower())
    if dev is None and shaft_cls[0].lower() != "js":
        raise HTTPException(status_code=400, detail=f"shaft class '{shaft_cls}' not supported")

    def um2mm(v: float) -> float:
        return round(v / 1000.0, 4)

    # hole limits (H basis): EI = 0, ES = +IT
    hole_min, hole_max = 0.0, um2mm(it_h)
    # shaft limits
    bi = next(i for i in range(len(_IT_BANDS) - 1) if _IT_BANDS[i] < d_nom <= _IT_BANDS[i + 1])
    if shaft_cls[0].lower() == "js":
        shaft_min = um2mm(-it_s / 2)
        shaft_max = um2mm(it_s / 2)
    else:
        es_list, ei_list = _SHAFT_DEV[shaft_cls[0].lower()]
        if es_list is not None:  # f, g, h — es given, ei = es − IT
            es = es_list[bi]
            ei = es - it_s
        else:
            ei = ei_list[bi]
            es = ei + it_s
        shaft_min, shaft_max = um2mm(ei), um2mm(es)

    c_min = hole_min - shaft_max   # mm
    c_max = hole_max - shaft_min
    if c_min > 0:
        fit = "CLEARANCE fit"
    elif c_max < 0:
        fit = "INTERFERENCE (press/shrink) fit"
    else:
        fit = "TRANSITION fit"
    c_mean = (c_min + c_max) / 2

    outputs = [
        _out("Hole limits", f"{d_nom + hole_min:.4f} … {d_nom + hole_max:.4f}", "mm",
             f"⌀{d_nom:g} {hole_grade} — EI = 0, ES = +{it_h} µm"),
        _out("Shaft limits", f"{d_nom + shaft_min:.4f} … {d_nom + shaft_max:.4f}", "mm",
             f"{shaft_cls} — IT{shaft_cls[-1]} = {it_s} µm"),
        _out("Min clearance (+)/interference (−)", um2mm(c_min * 1000) if c_min >= 0 else -um2mm(-c_min * 1000), "mm",
             f"{c_min*1000:.0f} µm" if c_min >= 0 else f"{c_min*1000:.0f} µm interference"),
        _out("Max clearance (+)/interference (−)", um2mm(c_max * 1000) if c_max >= 0 else -um2mm(-c_max * 1000), "mm",
             f"{c_max*1000:.0f} µm" if c_max >= 0 else f"{c_max*1000:.0f} µm interference"),
        _out("Mean fit", um2mm(c_mean * 1000), "mm", f"{c_mean*1000:.0f} µm"),
        _out("Fit type", fit, "", _FIT_USE.get(shaft_cls[0].lower(), "")),
    ]
    notes = [
        "ISO 286-1 IT grades & fundamental deviations (H-basis hole system).",
        "Cross-check with /api/cad interference & the CAD standard-parts bore sizes.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_interference_fit(p: Dict[str, Any]) -> Dict[str, Any]:
    d = _f(p, "diameter")            # mm — nominal fit diameter
    delta = _f(p, "interference")    # mm — diametral interference
    L = _f(p, "fit_length")          # mm
    hub_od = _f(p, "hub_od") if "hub_od" in p else 0.0   # mm; 0 = thick hub (D→∞)
    E_h = _f(p, "youngs_hub") * GPA if "youngs_hub" in p else 200e9
    E_s = _f(p, "youngs_shaft") * GPA if "youngs_shaft" in p else 200e9
    nu_h = _f(p, "poissons_hub") if "poissons_hub" in p else 0.30
    nu_s = _f(p, "poissons_shaft") if "poissons_shaft" in p else 0.30
    alpha = _f(p, "cte") * 1e-6 if "cte" in p else 11.5e-6
    mu = _f(p, "friction") if "friction" in p else 0.12
    sy = _f(p, "yield") if "yield" in p else None        # MPa

    r = d / 2 * 1e-3
    # hub (thick cylinder, internal pressure p): (1/E)((D²+d²)/(D²−d²) + ν)
    if hub_od > d * 1.05:
        Do = hub_od / 2 * 1e-3
        c_hub = (1 / E_h) * ((Do ** 2 + r ** 2) / (Do ** 2 - r ** 2) + nu_h)
    else:
        c_hub = (1 / E_h) * (1 + nu_h)   # D → ∞
    c_shaft = (1 / E_s) * (1 - nu_s)     # solid shaft
    # diametral interference δ = 2r·p·(c_hub + c_shaft)
    press = delta * 1e-3 / (2 * r * (c_hub + c_shaft))   # Pa
    press_mpa = press / 1e6
    if hub_od > d * 1.05:
        sigma_hub = press * (Do ** 2 + r ** 2) / (Do ** 2 - r ** 2) / 1e6   # Lamé, bore
    else:
        sigma_hub = press_mpa   # D → ∞ limit: σθ(bore) = p·(D²+d²)/(D²−d²) → p
    torque = mu * press_mpa * math.pi * d * L * (d / 2) / 1e3  # N·m (p in N/mm²)
    axial = mu * press_mpa * math.pi * d * L / 1e3             # kN
    dT = delta / (alpha * d)                                 # K to slip-fit (δ = α·ΔT·d)

    outputs = [
        _out("Contact pressure p", _num(press_mpa, 2), "MPa", "Lamé thick-cylinder shrink-fit theory"),
        _out("Hub hoop stress at bore", _num(sigma_hub, 1), "MPa", "tangential (tensile)"),
        _out("Transmissible torque", _num(torque, 1), "N·m", f"µ = {mu}"),
        _out("Axial push-out force", _num(axial, 1), "kN"),
        _out("Assembly ΔT (slip fit)", _num(dT, 1), "K", "heat hub or cool shaft — α of the mating pair"),
    ]
    if sy:
        sf = sy / sigma_hub if sigma_hub else None
        outputs.append(_out("Hub yield safety factor", _num(sf, 2), "", "SAFE" if sf and sf >= 1.5 else "CHECK — yielding risk"))
    if press_mpa > 60:
        outputs.append(_out("Warning", "contact pressure > 60 MPa — verify hub yielding & FEA", "", ""))
    notes = [
        "δ = 2r·p·[(1/E_h)((D²+d²)/(D²−d²)+ν) + (1/E_s)(1−ν)] — solid shaft, thick hub.",
        "µ ≈ 0.08–0.15 steel/steel dry; press forces need ~1.3·µ·p·π·d·L plus seating allowance.",
    ]
    return {"outputs": outputs, "notes": notes}


# Lewis form factor Y, 20° full-depth involute (Machinery's Handbook / viewmold table)
_LEWIS_Y20 = {10: 0.201, 11: 0.226, 12: 0.245, 13: 0.264, 14: 0.276, 15: 0.289,
              16: 0.295, 17: 0.302, 18: 0.308, 19: 0.314, 20: 0.320, 22: 0.330,
              24: 0.337, 26: 0.344, 28: 0.350, 30: 0.356}
_LEWIS_Y_RACK = 0.484


def _lewis_y(z: int) -> float:
    if z in _LEWIS_Y20:
        return _LEWIS_Y20[z]
    if z < 10:
        raise HTTPException(status_code=400, detail="too few teeth for Lewis rating (min 10)")
    if z > 30:
        # smooth extrapolation toward the rack limit Y(∞) = 0.484
        y30 = _LEWIS_Y20[30]
        return _LEWIS_Y_RACK - (_LEWIS_Y_RACK - y30) * (30 / z) ** 0.8
    # linear interpolation between table entries
    ks = sorted(_LEWIS_Y20)
    for a, b in zip(ks, ks[1:]):
        if a < z < b:
            ta = (z - a) / (b - a)
            return _LEWIS_Y20[a] + ta * (_LEWIS_Y20[b] - _LEWIS_Y20[a])
    return _LEWIS_Y20[ks[-1]]


def _solve_gear_rating(p: Dict[str, Any]) -> Dict[str, Any]:
    m = _f(p, "module")                       # mm
    z1 = int(_f(p, "teeth_pinion"))
    z2 = int(_f(p, "teeth_gear")) if "teeth_gear" in p else int(_f(p, "teeth_pinion")) * 2
    b = _f(p, "face_width")                   # mm
    n1 = _f(p, "rpm_pinion")
    quality = str(p.get("quality", "cut"))
    sigma_allow = _f(p, "allowable_bending") if "allowable_bending" in p else 165.0  # MPa
    sigma_h_allow = _f(p, "allowable_contact") if "allowable_contact" in p else 600.0
    km = _f(p, "load_factor") if "load_factor" in p else 1.25
    ko = _f(p, "overload") if "overload" in p else 1.25

    if "torque" in p and p["torque"] not in (None, ""):
        T1 = _f(p, "torque")                  # N·m
    elif "power" in p and p["power"] not in (None, ""):
        T1 = 60 * _f(p, "power") * 1e3 / (2 * math.pi * n1)  # kW → N·m
    else:
        raise HTTPException(status_code=400, detail="supply torque (N·m) or power (kW)")

    d1, d2 = m * z1, m * z2
    v = math.pi * d1 * n1 / 60000             # m/s pitch line velocity
    Ft = 2 * T1 / (d1 / 1000)                 # N tangential
    u = z2 / z1

    # Barth velocity factor (SI, m/s)
    if quality == "cast":
        kv = (3.05 + v) / 3.05
    elif quality == "hobbed":
        kv = math.sqrt(3.56 + v) / math.sqrt(3.56)
    else:
        kv = (6.1 + v) / 6.1

    y1, y2 = _lewis_y(z1), _lewis_y(z2)
    sigma_b1 = Ft * ko * kv * km / (b * m * y1)     # MPa (pinion, weaker Y)
    sigma_b2 = Ft * ko * kv * km / (b * m * y2)
    sf_bend = sigma_allow / sigma_b1 if sigma_b1 else None

    # ISO 6336-lite contact: σH = ZE·ZH·√(Ft'·(u+1)/(b·d1·u)), ZE=189.8 √MPa steel
    ze, zh = 189.8, 2.43
    ft_dyn = Ft * ko * kv * km
    sigma_h = ze * zh * math.sqrt(ft_dyn * (u + 1) / (b * d1 * u))
    sf_contact = sigma_h_allow / sigma_h if sigma_h else None

    sep = Ft * math.tan(math.radians(20))
    outputs = [
        _out("Pitch line velocity", _num(v, 3), "m/s", f"z1={z1}, m={m:g}, n={n1:g} rpm"),
        _out("Tangential tooth load Ft", _num(Ft, 1), "N"),
        _out("Separating (radial) force", _num(sep, 1), "N", "20° pressure angle"),
        _out("Dynamic factor Kv (Barth)", _num(kv, 4), "", f"{quality} profile — apply to Ft"),
        _out("Lewis Y (pinion / gear)", f"{y1:.3f} / {y2:.3f}", "",
             "20° full-depth table; extrapolated above z30"),
        _out("Bending stress σF (pinion)", _num(sigma_b1, 2), "MPa", f"allow {sigma_allow:g}"),
        _out("Bending stress σF (gear)", _num(sigma_b2, 2), "MPa"),
        _out("Bending safety factor", _num(sf_bend, 3), "",
             "SAFE ≥1.5? " if sf_bend and sf_bend >= 1.5 else "undersized — increase m, b or quality"),
        _out("Contact stress σH", _num(sigma_h, 1), "MPa", f"allow {sigma_h_allow:g} (≈0.35–0.45×HB)"),
        _out("Contact safety factor", _num(sf_contact, 3), "", "pitting check"),
    ]
    notes = [
        "Lewis–Barth bending + ISO 6336-lite contact (preliminary). For certified ratings use AGMA 2101 / ISO 6336-3 with full factors.",
        "Pinion governs when Y1·[σ]1 < Y2·[σ]2; usually the pinion — compare both stresses.",
    ]
    return {"outputs": outputs, "notes": notes}


_SCREW_ENDS = {
    "pinned": ("simply supported–simply supported", 1.0, math.pi),
    "fixed_supported": ("fixed–simply supported", 0.7, 3.927),
    "fixed_fixed": ("fixed–fixed", 0.5, 4.730),
    "fixed_free": ("fixed–free (screw hangs)", 2.0, 1.875),
}


def _solve_screw_drive(p: Dict[str, Any]) -> Dict[str, Any]:
    mode = str(p.get("screw_type", "ball"))
    F = _f(p, "thrust") * 1e3              # kN → N
    lead = _f(p, "lead")                   # mm
    d2 = _f(p, "pitch_diameter")           # mm — pitch/root diameter for torque
    d_root = _f(p, "root_diameter") if "root_diameter" in p else d2 * 0.85
    length = _f(p, "length")               # mm — free screw length
    n = _f(p, "rpm") if "rpm" in p else 0.0
    end = str(p.get("end_support", "fixed_supported"))
    if end not in _SCREW_ENDS:
        raise HTTPException(status_code=400, detail=f"unknown end support '{end}'")
    desc, k_buck, beta = _SCREW_ENDS[end]

    # --- torque & efficiency ---
    if mode == "ball":
        eta = _f(p, "efficiency") / 100 if "efficiency" in p else 0.90
        T = F * lead * 1e-3 / (2 * math.pi * eta)     # N·m
        self_lock = False
        lowering = T * eta          # overrunning torque the drive must absorb when back-driving
        eff_str = f"η = {eta*100:.0f}% (ball nut)"
    else:
        mu = _f(p, "friction") / 100 if "friction" in p else 0.12   # % → fraction
        half_angle = math.radians(15.0 if mode == "trapezoidal" else 14.5)
        mu_eff = mu / math.cos(half_angle)
        tan_l = lead / (math.pi * d2)
        lam = math.atan(tan_l)
        phi = math.atan(mu_eff)
        T_raise = F * d2 / 2 * 1e-3 * (tan_l + mu_eff) / (1 - mu_eff * tan_l)
        denom = 1 + mu_eff * tan_l
        T_lower = F * d2 / 2 * 1e-3 * (mu_eff - tan_l) / denom
        eta = tan_l * (1 - mu_eff * tan_l) / (mu_eff + tan_l) if (mu_eff + tan_l) else 0.0
        self_lock = lam < phi
        T = T_raise
        lowering = T_lower
        eff_str = f"η = {eta*100:.1f}% (µ = {mu*100:.0f}%, {mode})"

    v = lead * n / 60000 if n else 0                  # m/s
    P_motor = F * v / eta / 1e3 if (n and eta) else 0.0   # kW

    # --- critical speed (Euler–Bernoulli whirling, 0.5 safety) ---
    E, rho = 206e9, 7850.0
    dr = d_root / 2 * 1e-3
    Lm = length / 1000
    omega = beta ** 2 * dr / 2 * math.sqrt(E / rho) / Lm ** 2   # (βL)²√(EI/ρA)/L², √(I/A)=d/4
    nc = 0.5 * omega * 60 / (2 * math.pi)               # rpm, 0.5 safety
    dn = d_root * n if n else 0

    # --- buckling (Euler, root diameter) ---
    I = math.pi * (d_root / 2 * 1e-3) ** 4 / 4
    p_cr = math.pi ** 2 * E * I / (k_buck * Lm) ** 2   # N
    buck_sf = p_cr / F if F else None

    outputs = [
        _out("Lead angle λ", _num(math.degrees(math.atan(lead / (math.pi * d2))), 3), "°"),
        _out("Efficiency", eff_str, ""),
        _out("Torque to raise / move", _num(T, 2), "N·m",
             f"F = {F/1e3:.1f} kN, lead {lead:g} mm"),
        _out("Torque to lower (overrunning)", _num(lowering, 2), "N·m",
             "negative = self-locking (needs brake to back-drive)" if lowering is not None and lowering < 0 else ""),
        _out("Self-locking", "YES" if self_lock else "NO — brake/counterbalance required", "",
             "λ < friction angle φ" if mode != "ball" else "ball screws are never self-locking"),
        _out("Linear speed @ n", _num(v, 3) if n else None, "m/s", "" if n else "supply rpm for speed/power"),
        _out("Motor power (at thrust)", _num(P_motor, 3) if n else None, "kW", "" if n else "supply rpm"),
        _out("Critical (whirling) speed", _num(nc, 0), "rpm", f"{desc}; 0.5 safety on Euler–Bernoulli"),
        _out("DN value", _num(dn, 0), "mm·rpm", "nut limit ≈ 70 000 (rolled), ≈ 160 000 (ground)"),
        _out("Euler buckling load", _num(p_cr / 1e3, 1), "kN", f"{desc}; root ⌀{d_root:g} mm"),
        _out("Buckling safety factor", _num(buck_sf, 2), "", "≥ 2.5–3 typical for vertical axes"),
    ]
    notes = [
        "Power-screw torque: T = F·(d₂/2)·(tanλ+µ′)/(1−µ′tanλ), µ′ = µ/cos β (Tr 15°, ACME 14.5°); ball: T = F·L/(2πη).",
        "Critical speed uses the root diameter and half the analytical Euler value — catalogue limits also account for nut mass.",
    ]
    return {"outputs": outputs, "notes": notes}


# ISO 606 B-series + ANSI chains: pitch mm → (min tensile kN, label)
_CHAIN_TABLE = [
    (9.525, 2.24, "06B-1 / ANSI #25"),
    (12.70, 4.40, "08B-1 / ANSI #40"),
    (15.875, 7.34, "ANSI #50"),
    (19.05, 8.85, "12B-1 / ANSI #60"),
    (25.40, 15.7, "16B-1 / ANSI #80"),
    (31.75, 25.2, "20B-1 / ANSI #100"),
    (38.10, 37.2, "24B-1 / ANSI #120"),
    (44.45, 53.9, "28B / #140"),
    (50.80, 75.6, "32B-1 / ANSI #160"),
    (63.50, 123.0, "ANSI #200"),
    (76.20, 176.0, "ANSI #240"),
]


def _solve_chain_drive(p: Dict[str, Any]) -> Dict[str, Any]:
    P = _f(p, "power")                       # kW
    n1 = _f(p, "rpm_driver")
    z1 = int(_f(p, "teeth_driver"))
    z2 = int(_f(p, "teeth_driven")) if "teeth_driven" in p else z1 * 2
    C = _f(p, "center_distance")             # mm
    sf_app = _f(p, "service_factor") if "service_factor" in p else 1.4
    sf_tensile = _f(p, "tensile_sf") if "tensile_sf" in p else 8.0

    if z1 < 17:
        note_z = "z1 < 17 — chordal action & wear accelerate; use ≥ 17 teeth or a smaller pitch"
    elif z1 > 120:
        note_z = "z1 > 120 — sprocket wear becomes visible; check ratio and tension"
    else:
        note_z = ""
    ratio = z2 / z1
    if ratio > 7:
        note_z = (note_z + "; " if note_z else "") + "ratio > 7 — consider two-stage or reduction gearbox"

    d1 = 9.525  # placeholder, set per selected pitch below
    # select smallest pitch whose tensile·strands/SF covers design power at its speed
    Pd = P * sf_app
    selected = None
    for pitch, tensile, label in _CHAIN_TABLE:
        v_try = pitch * z1 * n1 / 60000                  # m/s
        # preliminary capacity heuristic: tensile(kN)·v(m/s)/SF_tensile, de-rated
        # for polygonal impact which grows with speed (stand-in for rating curves)
        cap_kw = tensile * v_try / sf_tensile / (1 + v_try / 20)
        if cap_kw >= Pd:
            selected = (pitch, tensile, label, v_try, cap_kw)
            break
    if selected is None:
        raise HTTPException(status_code=400, detail="no chain pitch in table covers this power — reduce load or use poly-V/multi-strand")
    pitch, tensile, label, v, cap_kw = selected
    strands = max(1, math.ceil(Pd / cap_kw))
    cap_total = cap_kw * strands

    d_pitch1 = pitch / math.sin(math.pi / z1)           # pitch diameter mm
    d_pitch2 = pitch / math.sin(math.pi / z2)
    n2 = n1 * z1 / z2
    v_mean = pitch * z1 * n1 / 60000                    # m/s
    # polygonal (chordal) effect
    chord_var = (1 / math.cos(math.pi / z1) - 1) * 100  # % speed ripple
    v_max = v_mean / math.cos(math.pi / z1)
    articulation_deg = 360 / z1 * n1 / 60               # deg/s articulating at pitch circle

    # chain length in pitches (external-tangent derivation, plus-sign correction)
    x = C / pitch
    Lp = 2 * x + (z1 + z2) / 2 + ((z2 - z1) / (2 * math.pi)) ** 2 / x
    Lp_round = round(Lp / 2) * 2   # even number of pitches (avoid offset link)
    Ft = 1000 * Pd / v_mean if v_mean else None         # N effective tension

    outputs = [
        _out("Selected chain", label, "", f"pitch {pitch:g} mm — min tensile {tensile:g} kN"),
        _out("Strands required", strands, "", f"capacity {cap_total:.2f} kW vs design {Pd:.2f} kW"),
        _out("Sprocket pitch diameters", f"{d_pitch1:.1f} / {d_pitch2:.1f}", "mm", f"z = {z1}/{z2}"),
        _out("Chain speed", _num(v_mean, 2), "m/s", "lubrication critical above ~8 m/s"),
        _out("Output speed", _num(n2, 1), "rpm"),
        _out("Chordal speed variation", _num(chord_var, 2), "%", f"peak {v_max:.2f} m/s; {articulation_deg:.0f}°/s articulation"),
        _out("Effective tension Ft", _num(Ft, 0), "N", f"P_design = {Pd:.2f} kW @ {v_mean:.2f} m/s"),
        _out("Chain length", _num(Lp_round, 1), "pitches", f"= {Lp_round*pitch:.0f} mm; even links (no offset link)"),
        _out("Tensile safety (static)", _num(tensile * strands / (Ft / 1e3) if Ft else None, 2), "",
             f"target ≥ {sf_tensile:g} for fatigue life (shock loads 10–13+)"),
    ]
    notes = [
        "Chain length: Lp = 2x + (z1+z2)/2 + ((z2−z1)/2π)²/x with x = C/p (external tangents).",
        "Preliminary selection by tensile/velocity heuristic — confirm against manufacturer rating curves (peak shock, sprocket teeth, lubrication).",
    ]
    if note_z:
        notes.append(note_z)
    return {"outputs": outputs, "notes": notes}


def _solve_linear_guide(p: Dict[str, Any]) -> Dict[str, Any]:
    C = _f(p, "dynamic_rating") * 1e3      # kN → N
    C0 = _f(p, "static_rating") * 1e3 if "static_rating" in p else None
    P = _f(p, "equivalent_load") * 1e3     # kN → N
    rolling = str(p.get("rolling_element", "ball"))
    stroke = _f(p, "stroke") if "stroke" in p else 0.0        # mm
    cph = _f(p, "cycles_per_hour") if "cycles_per_hour" in p else 0.0

    if rolling == "roller":
        L_km = (C / P) ** (10 / 3) * 100
    else:
        L_km = (C / P) ** 3 * 50

    outputs = [
        _out("Basic rating life L", _num(L_km, 1), "km", f"({rolling} — ISO 14728/281 form)"),
    ]
    if stroke > 0 and cph > 0:
        km_per_hour = 2 * stroke * cph / 1e6
        hours = L_km / km_per_hour if km_per_hour else None
        outputs.append(_out("Life at duty", _num(hours, 0), "hours", f"{2*stroke:.0f} mm/trip, {cph:g} cycles/h"))
    if C0 and P:
        fs = C0 / P
        outputs.append(_out("Static safety factor f_s = C0/P", _num(fs, 2), "",
                            "≥ 1.5 smooth running; ≥ 2–3 with shock/vibration" if fs < 2 else "adequate for smooth service"))
    outputs.append(_out("Mean load vs C", _num(P / C * 100, 1), "%", "keep P ≤ C/3 for long life at speed"))
    notes = [
        "Ball: L = (C/P)³·50 km; roller: L = (C/P)^10/3·100 km (basic, ISO 14728-1).",
        "Apply hardness, temperature, contamination & preload factors per catalog for production design.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_bend_force(p: Dict[str, Any]) -> Dict[str, Any]:
    rm = _f(p, "ultimate")                 # MPa = N/mm² — keep consistent units
    t = _f(p, "thickness")                 # mm
    L = _f(p, "bend_length")               # mm
    k = _f(p, "k_factor") if "k_factor" in p else 1.42
    v_open = _f(p, "die_opening") if "die_opening" in p and p["die_opening"] not in (None, "") else 0.0

    # recommended V-die for air bending: V ≈ 6–8·t (thin), 8–10·t (thick)
    v_rec = 8 * t if t < 3 else 10 * t
    v_use = v_open if v_open > 0 else v_rec
    F = k * rm * t ** 2 * L / v_use        # N (rm in N/mm², t²·L/V → mm·N/mm²·? = N)
    F_t = F / 9806.65                      # metric tons-force
    min_flange = 0.7 * v_use

    outputs = [
        _out("Air-bend force", _num(F / 1e3, 2), "kN", f"k = {k:g} (≈1.33–1.42 typical)"),
        _out("Press capacity needed", _num(F_t, 2), "metric tons", f"bend length {L:g} mm"),
        _out("Force per meter", _num(k * rm * t ** 2 * 1000 / v_use / 9806.65, 2), "tons/m"),
        _out("Recommended V-die", _num(v_rec, 1), "mm", "V ≈ 8·t (t<3) … 10·t (t≥3)"),
        _out("Die opening used", _num(v_use, 1), "mm", "user override or recommended"),
        _out("Minimum flange", _num(min_flange, 1), "mm", "≈ 0.7·V — shorter flanges won't form cleanly"),
    ]
    notes = [
        "F = k·Rm·t²·L/V — free (air) bending; bottoming ≈ 1.5–2× and coining ≈ 3–5× higher (verify with tooling maker).",
        "Springback grows with Rm/E and t/V — overbend or use coining at the bottom dead point for tight tolerances.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_punch_shear(p: Dict[str, Any]) -> Dict[str, Any]:
    rm = _f(p, "ultimate")                 # MPa (N/mm²)
    t = _f(p, "thickness")                 # mm
    perimeter = _f(p, "cut_perimeter")     # mm — total sheared edge length
    tau = _f(p, "shear_strength") if "shear_strength" in p and p["shear_strength"] not in (None, "") else 0.7 * rm
    strip_pct = _f(p, "strip_pct") / 100 if "strip_pct" in p else 0.06

    F = perimeter * t * tau                # N
    strip = strip_pct * F
    energy = 0.33 * F * t                  # N·mm → J? N·mm = mJ
    energy_j = energy / 1000

    outputs = [
        _out("Punch (shear) force", _num(F / 1e3, 2), "kN", f"τ ≈ {tau:.0f} MPa (0.7·Rm typical)"),
        _out("Required press capacity", _num(F / 9806.65, 2), "metric tons"),
        _out("Stripping force", _num(strip / 1e3, 2), "kN", f"{strip_pct*100:.0f}% of punch force (5–10% typical)"),
        _out("Cut energy per stroke", _num(energy_j, 2), "J", "≈ ⅓·F·t — check flywheel/press energy curve"),
    ]
    punch_d = _f(p, "punch_diameter") if "punch_diameter" in p and p["punch_diameter"] not in (None, "") else None
    if punch_d:
        stress = F / (math.pi / 4 * punch_d ** 2)
        outputs.append(_out("Punch compressive stress", _num(stress, 1), "MPa",
                            f"on ⌀{punch_d:g} mm punch — hardened tool-steel limit ≈ 2500–3000 MPa"))
    notes = [
        "F = L·t·τ (τ ≈ 0.7·Rm); shear on the punch (not die) reduces peak force up to 20–30%.",
        "Clearance per side ≈ 5–8% of t per material — affects force and edge quality.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_servo_inertia(p: Dict[str, Any]) -> Dict[str, Any]:
    j_motor = _f(p, "motor_inertia") * 1e-4     # kg·cm² → kg·m²
    j_load = _f(p, "load_inertia") * 1e-4 if "load_inertia" in p else 0.0
    ratio = _f(p, "gear_ratio") if "gear_ratio" in p else 1.0   # motor:load
    mass = _f(p, "moving_mass") if "moving_mass" in p else 0.0  # kg (linear axis)
    lead = _f(p, "screw_lead") if "screw_lead" in p else 0.0    # mm
    t_acc = _f(p, "time_acc") if "time_acc" in p else 0.1       # s
    t_const = _f(p, "time_const") if "time_const" in p else 0.4
    t_dec = _f(p, "time_dec") if "time_dec" in p else 0.1
    t_dwell = _f(p, "dwell") if "dwell" in p else 0.4
    t_friction = _f(p, "friction_torque") if "friction_torque" in p else 0.0   # N·m
    t_rated = _f(p, "rated_torque") if "rated_torque" in p else None
    stroke = _f(p, "stroke") if "stroke" in p else 0.0           # mm

    j_load_ref = j_load / ratio ** 2
    j_lin = mass * (lead / 1000 / (2 * math.pi)) ** 2 / ratio ** 2 if (mass and lead) else 0.0
    j_total = j_motor + j_load_ref + j_lin

    # trapezoidal profile
    if stroke > 0 and lead > 0:
        # v such that stroke = v·(t_const + (t_acc+t_dec)/2)
        v = stroke / 1000 / (t_const + (t_acc + t_dec) / 2)   # m/s
        n_rpm = v / (lead / 1000) * 60
        alpha = v / t_acc if t_acc else 0
    else:
        v = None
        n_rpm = None
        target_rpm = _f(p, "target_rpm") if "target_rpm" in p and p["target_rpm"] not in (None, "") else 3000.0
        alpha = (2 * math.pi * target_rpm / 60) / t_acc if t_acc else 0
        n_rpm = target_rpm

    T_acc = j_total * alpha
    T_peak = t_friction + T_acc
    cycle = t_acc + t_const + t_dec + t_dwell
    # RMS torque: accel/decel at T_peak, const at friction, dwell 0
    T_rms = math.sqrt((T_peak ** 2 * t_acc + t_friction ** 2 * t_const +
                       T_peak ** 2 * t_dec) / cycle) if cycle else 0.0

    outputs = [
        _out("Total inertia at motor", _num(j_total * 1e4, 3), "kg·cm²",
             f"motor {j_motor*1e4:.3f} + load {j_load_ref*1e4:.3f} + linear {j_lin*1e4:.3f}"),
        _out("Inertia ratio (load/motor)", _num((j_load_ref + j_lin) / j_motor if j_motor else None, 2), "",
             "servo rule of thumb: ≤ 5 high dynamics, ≤ 10 general"),
        _out("Acceleration", _num(alpha, 1), "rad/s²"),
        _out("Peak torque (accel + friction)", _num(T_peak, 4), "N·m"),
        _out("RMS torque (cycle)", _num(T_rms, 4), "N·m", f"cycle {cycle:.2f} s incl. dwell"),
    ]
    if v is not None:
        outputs.append(_out("Speed", _num(n_rpm, 0), "rpm", f"v = {v:.3f} m/s over {stroke:g} mm"))
    if t_rated:
        outputs.append(_out("Thermal check RMS vs rated", _num(T_rms / t_rated * 100, 1), "%",
                            "≤ 80% typical continuous duty"))
        outputs.append(_out("Peak check", _num(T_peak / t_rated * 100, 1), "%",
                            "servos allow 200–300% peak for < 1 s"))
    notes = [
        "Reflected inertia J/i²; linear axis via lead: J = m·(L/2π)². Trapezoidal profile RMS over the full cycle.",
    ]
    return {"outputs": outputs, "notes": notes}


def _solve_column_inelastic(p: Dict[str, Any]) -> Dict[str, Any]:
    E = _f(p, "youngs") * GPA
    sy = _f(p, "yield") * 1e6              # MPa → Pa
    A = _f(p, "area") * 1e-4               # cm² → m²
    r = _f(p, "gyration") * MM             # mm → m
    L = _f(p, "length")
    K = _f(p, "end_factor") if "end_factor" in p else 1.0

    I = A * r ** 2
    lam = K * L / r
    lam_crit = math.sqrt(2 * math.pi ** 2 * E / sy)   # Johnson/Euler transition
    if lam >= lam_crit:
        p_cr = math.pi ** 2 * E * I / (K * L) ** 2
        sigma_cr = p_cr / A
        regime = "elastic (Euler)"
    else:
        sigma_cr = sy - sy ** 2 * lam ** 2 / (4 * math.pi ** 2 * E)
        p_cr = sigma_cr * A
        regime = "inelastic (J.B. Johnson)"

    sf = None
    applied = _f(p, "load") * 1e3 if "load" in p and p["load"] not in (None, "") else None
    if applied:
        sf = p_cr / applied
    outputs = [
        _out("Slenderness λ = KL/r", _num(lam, 1), "",
             f"transition λ_crit = {lam_crit:.0f} (σy = {_f(p,'yield'):g} MPa)"),
        _out("Buckling regime", regime, ""),
        _out("Critical stress σcr", _num(sigma_cr / 1e6, 2), "MPa"),
        _out("Critical load Pcr", _num(p_cr / 1e3, 2), "kN"),
    ]
    if sf is not None:
        outputs.append(_out("Safety factor", _num(sf, 2), "", "SAFE" if sf >= 2 else "undersized"))
    outputs.append(_out("Euler-only Pcr (compare)", _num(math.pi ** 2 * E * I / (K * L) ** 2 / 1e3, 2), "kN",
                        "Euler overestimates when λ < λ_crit"))
    notes = [
        "J.B. Johnson: σcr = σy·(1 − σy·λ²/(4π²E)) for intermediate columns; Euler for λ ≥ √(2π²E/σy).",
        "End factors: pinned 1.0, fixed–pinned 0.7, fixed–fixed 0.5, fixed–free 2.0.",
    ]
    return {"outputs": outputs, "notes": notes}


def _inp(key: str, label: str, unit: str, default: Any = None, type_: str = "number",
         min: Any = None, max: Any = None, step: Any = 0.001,
         options: Optional[List[Dict[str, str]]] = None,
         dynamic: Optional[str] = None) -> Dict[str, Any]:
    spec: Dict[str, Any] = {"key": key, "label": label, "unit": unit, "type": type_}
    if default is not None:
        spec["default"] = default
    if min is not None:
        spec["min"] = min
    if max is not None:
        spec["max"] = max
    if type_ == "number":
        spec["step"] = step
    if options:
        spec["options"] = options
    if dynamic:
        spec["dynamic"] = dynamic
    return spec


CALCULATORS: Dict[str, Dict[str, Any]] = {
    # ---- Structure ----
    "beam-section": {
        "name": "Beam cross-section properties",
        "category": "Structure",
        "description": "FEM-computed area, second moments, torsion constant and radii of gyration for standard profiles.",
        "formula": "sectionproperties mesh analysis (A, Ixc, Iyc, J, r)",
        "source": "sectionproperties (MIT)",
        "inputs": [
            _inp("shape", "Shape", "", "rect", "select", options=[
                {"value": "rect", "label": "Solid rectangle"},
                {"value": "circle", "label": "Solid circle"},
                {"value": "hollow_rect", "label": "Hollow rectangle (RHS/SHS)"},
                {"value": "i_section", "label": "Structural I-section"},
            ]),
            _inp("d", "Depth d", "mm", 200, min=1, max=2000),
            _inp("b", "Breadth b", "mm", 100, min=1, max=2000),
            _inp("t", "Wall thickness t", "mm", 8, min=0.5, max=200),
            _inp("t_f", "Flange thickness", "mm", 13, min=1, max=200),
            _inp("t_w", "Web thickness", "mm", 8, min=1, max=200),
            _inp("r", "Fillet radius (I)", "mm", 12, min=0, max=100),
        ],
        "solve": _solve_beam_section,
    },
    "beam-bending": {
        "name": "Beam bending & deflection",
        "material_aware": True,
        "category": "Structure",
        "description": "Max moment, shear, deflection and bending stress for the four classic beam cases.",
        "formula": "δ, M, V standard closed forms; σ = M·c/I",
        "kb_reference": "EQ-BEAM-CANTILEVER",
        "source": "standard formulae",
        "inputs": [
            _inp("case", "Case", "", "ss_center", "select", options=[
                {"value": "ss_center", "label": "Simply supported · centre point load"},
                {"value": "ss_udl", "label": "Simply supported · UDL"},
                {"value": "cant_tip", "label": "Cantilever · tip point load"},
                {"value": "cant_udl", "label": "Cantilever · UDL"},
            ]),
            _inp("load", "Load F (N) or w (N/m)", "", 5000, min=0),
            _inp("length", "Span L", "m", 2.0, min=0.01),
            _inp("youngs", "Young's modulus E", "GPa", 200, min=1),
            _inp("inertia", "Second moment I", "cm⁴", 1000, min=1e-6),
            _inp("neutral_offset", "Neutral-fibre offset c (optional)", "mm", None),
        ],
        "solve": _solve_beam_bending,
    },
    "buckling-euler": {
        "name": "Euler column buckling",
        "material_aware": True,
        "category": "Structure",
        "description": "Critical buckling load, critical stress and slenderness with end-condition factor.",
        "formula": "Pcr = π²EI/(KL)²",
        "kb_reference": "EQ-EULER-BUCKLING",
        "source": "standard formulae",
        "inputs": [
            _inp("youngs", "Young's modulus E", "GPa", 200, min=1),
            _inp("inertia", "Min second moment I", "cm⁴", 500, min=1e-9),
            _inp("length", "Column length L", "m", 3.0, min=0.01),
            _inp("end_factor", "End factor K", "", 1.0, "select", options=[
                {"value": "0.5", "label": "0.5 fixed–fixed"},
                {"value": "0.7", "label": "0.7 fixed–pinned"},
                {"value": "1.0", "label": "1.0 pinned–pinned"},
                {"value": "2.0", "label": "2.0 fixed–free"},
            ]),
            _inp("area", "Cross-section area A (optional)", "cm²", None, min=1e-6),
            _inp("yield", "Yield strength σy (optional)", "MPa", None, min=1),
        ],
        "solve": _solve_buckling,
    },
    "von-mises": {
        "name": "Von Mises stress",
        "material_aware": True,
        "category": "Structure",
        "description": "Equivalent stress from a 6-component stress state with optional yield safety factor.",
        "formula": "σv = √(½[(σx−σy)²+(σy−σz)²+(σz−σx)²] + 3(τxy²+τyz²+τzx²))",
        "kb_reference": "EQ-VON-MISES",
        "source": "standard formulae",
        "inputs": [
            _inp("sx", "σx", "MPa", 100),
            _inp("sy", "σy", "MPa", 0),
            _inp("sz", "σz", "MPa", 0),
            _inp("txy", "τxy", "MPa", 40),
            _inp("tyz", "τyz", "MPa", 0),
            _inp("tzx", "τzx", "MPa", 0),
            _inp("yield", "Yield strength (optional)", "MPa", None, min=1),
        ],
        "solve": _solve_von_mises,
    },
    # ---- Machine elements ----
    "shaft-torsion": {
        "name": "Shaft torsion",
        "material_aware": True,
        "category": "Machine elements",
        "description": "Torque from power/speed, shear stress, twist and required diameter.",
        "formula": "T = 9549·P/n · τ = 16T/πd³ · θ = TL/GJ",
        "kb_reference": "EQ-TORSION",
        "source": "standard formulae",
        "inputs": [
            _inp("power", "Transmitted power", "kW", 15, min=0),
            _inp("rpm", "Shaft speed", "rpm", 1450, min=1),
            _inp("diameter", "Shaft diameter (solid)", "mm", 40, min=1),
            _inp("length", "Shaft length (optional)", "m", None, min=0),
            _inp("shear_modulus", "Shear modulus G (optional)", "GPa", None, min=1),
            _inp("allowable", "Allowable shear τ_allow (optional)", "MPa", None, min=1),
        ],
        "solve": _solve_shaft,
    },
    "gear-drive": {
        "name": "Spur gear drive",
        "category": "Machine elements",
        "description": "Ratio, pitch diameters, centre distance and output torque/speed.",
        "formula": "i = z2/z1 · d = m·z · a = m(z1+z2)/2",
        "kb_reference": "EQ-GEAR-RATIO",
        "source": "standard formulae",
        "inputs": [
            _inp("teeth_driver", "Teeth (driver) z1", "", 20, "number", 6, 400, 1),
            _inp("teeth_driven", "Teeth (driven) z2", "", 60, "number", 6, 800, 1),
            _inp("module", "Module m", "mm", 3, min=0.5),
            _inp("rpm_driver", "Driver speed", "rpm", 1450, min=1),
            _inp("torque", "Driver torque (optional)", "N·m", None, min=0),
            _inp("efficiency", "Mesh efficiency", "%", 98, min=50, max=100, step=0.5),
        ],
        "solve": _solve_gear,
    },
    "spring-rate": {
        "name": "Helical compression spring",
        "material_aware": True,
        "category": "Machine elements",
        "description": "Rate, deflection, Wahl-corrected shear stress and spring index.",
        "formula": "k = Gd⁴/8D³N · τ = 8FD·Kw/πd³",
        "kb_reference": "EQ-SPRING-RATE",
        "source": "standard formulae",
        "inputs": [
            _inp("shear_modulus", "Shear modulus G", "GPa", 79.3, min=1),
            _inp("wire_diameter", "Wire diameter d", "mm", 4, min=0.2),
            _inp("coil_diameter", "Mean coil diameter D", "mm", 32, min=1),
            _inp("active_coils", "Active coils N", "", 8, min=1, step=0.5),
            _inp("load", "Applied load F", "N", 200, min=0),
        ],
        "solve": _solve_spring,
    },
    "bearing-life": {
        "name": "Rolling bearing life (ISO 281)",
        "category": "Machine elements",
        "description": "Basic rating life L10 in revolutions and operating hours.",
        "formula": "L10 = (C/P)^p × 10⁶ rev",
        "kb_reference": "EQ-BEARING-L10",
        "source": "ISO 281 formulae",
        "inputs": [
            _inp("dynamic_capacity", "Dynamic load rating C", "kN", 12.5, min=0.01),
            _inp("load", "Equivalent load P", "kN", 3, min=0.001),
            _inp("rpm", "Shaft speed", "rpm", 1500, min=1),
            _inp("type", "Rolling element", "", "ball", "select", options=[
                {"value": "ball", "label": "Ball (p = 3)"},
                {"value": "roller", "label": "Roller (p = 10/3)"},
            ]),
        ],
        "solve": _solve_bearing,
    },
    "bolt-torque": {
        "name": "Bolt torque–tension",
        "category": "Machine elements",
        "description": "Tightening torque from preload and nut factor, with proof-load utilisation.",
        "formula": "T = K·d·F",
        "source": "standard formulae",
        "inputs": [
            _inp("diameter", "Nominal diameter d", "mm", 12, min=3),
            _inp("preload", "Target preload F", "kN", 15, min=0),
            _inp("nut_factor", "Nut factor K", "", 0.2, min=0.05, max=0.6, step=0.01),
            _inp("proof", "Proof strength (optional)", "MPa", None, min=1),
        ],
        "solve": _solve_bolt,
    },
    # ---- Fluid power (fluids/ChEDL) ----
    "pipe-flow": {
        "name": "Pipe flow & pressure drop",
        "category": "Fluid power",
        "description": "Velocity, Reynolds number, Colebrook/Churchill friction factors and Darcy ΔP.",
        "formula": "Re = ρvD/μ · ΔP = f·(L/D)·ρv²/2",
        "kb_reference": "EQ-REYNOLDS",
        "source": "fluids/ChEDL (MIT)",
        "inputs": [
            _inp("flow", "Volumetric flow Q", "m³/h", 10, min=0),
            _inp("diameter", "Internal diameter D", "mm", 50, min=1),
            _inp("length", "Pipe length L", "m", 30, min=0),
            _inp("roughness", "Roughness ε", "mm", 0.045, min=0, step=0.001),
            _inp("density", "Density ρ", "kg/m³", 998, min=0.01),
            _inp("viscosity", "Viscosity μ", "Pa·s", 0.001, min=1e-6, step=0.0001),
        ],
        "solve": _solve_pipe_flow,
    },
    "control-valve": {
        "name": "Control valve sizing (Cv/Kv)",
        "category": "Fluid power",
        "description": "Liquid Cv/Kv sizing from flow & ΔP, or unit conversion.",
        "formula": "Kv = Q·√(SG/ΔP) · Cv = Kv/0.865",
        "source": "fluids/ChEDL (MIT)",
        "inputs": [
            _inp("mode", "Mode", "", "size_liquid", "select", options=[
                {"value": "size_liquid", "label": "Size liquid valve (Q, ΔP → Kv/Cv)"},
                {"value": "kv_to_cv", "label": "Convert Kv → Cv"},
                {"value": "cv_to_kv", "label": "Convert Cv → Kv"},
            ]),
            _inp("flow", "Flow Q (liquid mode)", "m³/h", 12, min=0),
            _inp("delta_p", "Pressure drop ΔP (liquid mode)", "bar", 1.5, min=0.001),
            _inp("specific_gravity", "Specific gravity SG", "", 1.0, min=0.01),
            _inp("value", "Value to convert (convert modes)", "", None, min=0),
        ],
        "solve": _solve_valve,
    },
    "motor-sizing": {
        "name": "Pump & motor sizing",
        "category": "Fluid power",
        "description": "Hydraulic/shaft/electrical power for a pump duty with NEMA Premium efficiency curve.",
        "formula": "P = ρ·g·Q·H",
        "kb_reference": "EQ-MOTOR-TORQUE",
        "source": "fluids/ChEDL (MIT)",
        "inputs": [
            _inp("flow", "Flow Q", "m³/h", 20, min=0),
            _inp("head", "Head H", "m", 25, min=0),
            _inp("specific_gravity", "Specific gravity SG", "", 1.0, min=0.01),
            _inp("pump_efficiency", "Pump efficiency", "%", 70, min=10, max=100, step=1),
        ],
        "solve": _solve_motor,
    },
    "hydraulic-cylinder": {
        "name": "Hydraulic cylinder",
        "category": "Fluid power",
        "description": "Thrust, rod-side force, speeds and flow demand from bore/rod/pressure.",
        "formula": "F = p·A · v = Q/A",
        "source": "standard formulae",
        "inputs": [
            _inp("bore", "Bore D", "mm", 63, min=10),
            _inp("rod", "Rod d", "mm", 36, min=0),
            _inp("pressure", "System pressure p", "bar", 160, min=1),
            _inp("flow", "Pump flow Q", "L/min", 25, min=0),
        ],
        "solve": _solve_hydraulic_cylinder,
    },
    "npsh": {
        "name": "NPSH & cavitation check",
        "category": "Fluid power",
        "description": "Available vs required NPSH with real vapour pressure from CoolProp at the pumped temperature.",
        "formula": "NPSHa = (Patm − Pvap)/ρg + h_static − h_fric",
        "source": "CoolProp 8 (MIT) + Hydraulic Institute practice",
        "inputs": [
            _inp("fluid", "Fluid", "", "Water", "select", dynamic="coolprop_fluids"),
            _inp("temperature", "Liquid temperature", "°C", 60, min=-50, max=300),
            _inp("altitude", "Site altitude", "m", 0, min=-100, max=5000),
            _inp("static_head", "Static suction head (+suction/−lift)", "m", 2.0, step=0.1),
            _inp("friction_loss", "Suction friction loss", "m", 0.5, min=0),
            _inp("sump_gauge", "Sump pressure (gauge)", "bar", 0.0, step=0.1),
            _inp("npshr", "Pump NPSHr", "m", 3.0, min=0),
        ],
        "solve": _solve_npsh,
    },
    # ---- Strength ----
    "pressure-vessel": {
        "name": "Pressure vessel wall",
        "category": "Strength",
        "description": "Required thickness, MAWP and hoop stress for cylinders/spheres, with Lamé thick-wall check.",
        "formula": "t = PR/(SE − 0.6P) (cyl) · t = PR/(2SE − 0.6P) (sph)",
        "source": "ASME VIII-1 UG-27 formulae",
        "inputs": [
            _inp("shape", "Shape", "", "cylinder", "select", options=[
                {"value": "cylinder", "label": "Cylinder"},
                {"value": "sphere", "label": "Sphere"},
            ]),
            _inp("pressure", "Design pressure P", "MPa", 16, min=0.01),
            _inp("diameter", "Inner diameter D", "mm", 300, min=10),
            _inp("allowable", "Allowable stress S", "MPa", 138, min=1),
            _inp("joint_eff", "Joint efficiency E", "", 0.85, min=0.3, max=1.0, step=0.05),
            _inp("corrosion", "Corrosion allowance c", "mm", 1.5, min=0),
        ],
        "solve": _solve_pressure_vessel,
    },
    "fatigue-goodman": {
        "name": "Shaft fatigue (Goodman/Gerber)",
        "category": "Strength",
        "description": "Marin-corrected endurance limit and safety factors under alternating + mean stress.",
        "formula": "Se = Ka·Kb·Kc·Ke·Se′ · n from Goodman/Gerber/Soderberg loci",
        "source": "Shigley ch. 6",
        "material_aware": True,
        "inputs": [
            _inp("sigma_a", "Alternating stress σa", "MPa", 150, min=0),
            _inp("sigma_m", "Mean stress σm", "MPa", 50),
            _inp("ultimate", "Ultimate strength Su", "MPa", 620, min=100),
            _inp("yield", "Yield strength Sy", "MPa", 340, min=50),
            _inp("surface", "Surface finish", "", "machined", "select", options=[
                {"value": "machined", "label": "Machined / cold-drawn"},
                {"value": "hot_rolled", "label": "Hot-rolled / black"},
                {"value": "forged", "label": "Forged / hot-forged"},
            ]),
            _inp("diameter", "Part diameter (size factor)", "mm", 30, min=2.79, max=51.2),
            _inp("load", "Loading mode", "", "bending", "select", options=[
                {"value": "bending", "label": "Bending (rotating) Kc = 1.00"},
                {"value": "axial", "label": "Axial Kc = 0.85"},
                {"value": "torsion", "label": "Torsion Kc = 0.59"},
            ]),
            _inp("reliability", "Reliability", "", "50", "select", options=[
                {"value": "50", "label": "50% (Ke = 1.000)"},
                {"value": "90", "label": "90% (Ke = 0.897)"},
                {"value": "99", "label": "99% (Ke = 0.814)"},
                {"value": "99.9", "label": "99.9% (Ke = 0.753)"},
            ]),
            _inp("kt", "Stress conc. Kt", "", 1.5, min=1.0, max=4.0, step=0.05),
            _inp("q", "Notch sensitivity q", "", 0.8, min=0, max=1, step=0.05),
        ],
        "solve": _solve_fatigue,
    },
    # ---- Fabrication ----
    "metric-thread": {
        "name": "Metric bolt (ISO 898)",
        "category": "Fabrication",
        "description": "Stress area, proof load, target preload and tightening torque for ISO threads.",
        "formula": "As = π/4·(d − 0.9382p)² · T = K·d·F",
        "source": "ISO 898-1 / ISO 3506",
        "inputs": [
            _inp("size", "Thread size", "", "M12", "select",
                 options=[{"value": k, "label": k} for k in ISO_THREADS]),
            _inp("property_class", "Property class", "", "8.8", "select",
                 options=[{"value": k, "label": f"{k} (Sp {v} MPa)"} for k, v in THREAD_CLASSES.items()]),
            _inp("preload_pct", "Preload (% of proof)", "%", 75, min=30, max=95, step=1),
            _inp("nut_factor", "Nut factor K", "", 0.2, min=0.08, max=0.4, step=0.01),
        ],
        "solve": _solve_thread,
    },
    "fillet-weld": {
        "name": "Fillet weld shear",
        "category": "Fabrication",
        "description": "Throat, shear stress, utilisation and required leg length for fillet weld groups.",
        "formula": "a = 0.707·z · τ = F/(a·L·n)",
        "source": "Shigley / AISC formulae",
        "inputs": [
            _inp("leg", "Leg length z", "mm", 6, min=2),
            _inp("length", "Weld length L", "mm", 120, min=5),
            _inp("count", "Number of welds n", "", 2, "number", 1, 20, 1),
            _inp("load", "Shear load F", "kN", 25, min=0),
            _inp("tau_allow", "Allowable shear τ", "MPa", 115, min=10),
        ],
        "solve": _solve_weld,
    },
    "bend-allowance": {
        "name": "Sheet metal bend allowance",
        "category": "Fabrication",
        "description": "Bend allowance, setback, deduction and flat pattern length with K-factor.",
        "formula": "BA = θ·(r + K·t) · BD = 2·OSSB − BA",
        "source": "sheet-metal practice",
        "inputs": [
            _inp("thickness", "Sheet thickness t", "mm", 2.0, min=0.2),
            _inp("inner_radius", "Inner bend radius r", "mm", 2.0, min=0),
            _inp("angle", "Bend angle", "°", 90, min=10, max=160),
            _inp("k_factor", "K-factor", "", 0.44, min=0.2, max=0.6, step=0.01),
            _inp("flange1", "Flange 1 (outside)", "mm", 60, min=0),
            _inp("flange2", "Flange 2 (outside)", "mm", 60, min=0),
        ],
        "solve": _solve_bend,
    },
    # ---- Machine elements (new) ----
    "shaft-key": {
        "name": "Shaft key (DIN 6885)",
        "category": "Machine elements",
        "description": "Standard key size from shaft diameter with shear/bearing checks and required length.",
        "formula": "τ = 2T/(d·b·L) · p = 4T/(d·k·L)",
        "source": "DIN 6885 / Shigley",
        "inputs": [
            _inp("shaft_diameter", "Shaft diameter d", "mm", 30, min=6, max=110),
            _inp("torque", "Transmitted torque T", "N·m", 100, min=0),
            _inp("key_length", "Key length L", "mm", 50, min=10),
            _inp("tau_allow", "Allowable shear τ", "MPa", 80, min=10),
            _inp("bearing_allow", "Allowable bearing p", "MPa", 180, min=10),
        ],
        "solve": _solve_key,
    },
    "flywheel": {
        "name": "Flywheel energy store",
        "category": "Machine elements",
        "description": "Stored energy, specific energy, hoop stress and burst-speed margin for rims/discs.",
        "formula": "E = ½Iω² · σ = ρv² (rim)",
        "source": "standard formulae",
        "material_aware": True,
        "inputs": [
            _inp("shape", "Rotor type", "", "rim", "select", options=[
                {"value": "rim", "label": "Thin rim (I = mr²)"},
                {"value": "disc", "label": "Solid disc (I = ½mr²)"},
            ]),
            _inp("mass", "Mass m", "kg", 20, min=0.1),
            _inp("radius", "Radius r", "mm", 200, min=10),
            _inp("rpm", "Speed", "rpm", 3000, min=1),
            _inp("allowable", "Allowable stress", "MPa", 160, min=10),
            _inp("density", "Density ρ", "kg/m³", 7850, min=100),
        ],
        "solve": _solve_flywheel,
    },
    "shaft-critical": {
        "name": "Shaft critical speed",
        "category": "Machine elements",
        "description": "Rayleigh first-critical estimate for a disc-loaded simply supported shaft.",
        "formula": "fn = (1/2π)·√(g/δ) · δ = mgL³/48EI",
        "source": "Rayleigh / rotordynamics practice",
        "inputs": [
            _inp("diameter", "Shaft diameter", "mm", 30, min=5),
            _inp("length", "Bearing span L", "m", 1.0, min=0.05),
            _inp("disc_mass", "Disc mass at centre", "kg", 15, min=0.01),
            _inp("youngs", "Young's modulus E", "GPa", 210, min=1),
            _inp("operating_rpm", "Operating speed", "rpm", 1450, min=1),
        ],
        "solve": _solve_critical_speed,
    },
    # ---- Fits & assembly ----
    "tolerance-fit": {
        "name": "ISO 286 tolerance & fit",
        "category": "Fits & assembly",
        "description": "Hole/shaft limit dimensions, min/max clearance or interference and fit classification from ISO 286 IT grades.",
        "formula": "ES/EI from IT grades · fundamental deviations (H-basis)",
        "source": "ISO 286-1 limits & fits tables",
        "inputs": [
            _inp("nominal", "Nominal diameter", "mm", 30, min=1, max=500),
            _inp("hole_grade", "Hole class (H basis)", "", "H7", "select", options=[
                {"value": "H6", "label": "H6 — precision"},
                {"value": "H7", "label": "H7 — general precision (most common)"},
                {"value": "H8", "label": "H8 — general"},
                {"value": "H9", "label": "H9 — coarse"},
                {"value": "H11", "label": "H11 — free tolerance"},
            ]),
            _inp("shaft_class", "Shaft class", "", "h6", "select", options=[
                {"value": "f7", "label": "f7 — running clearance"},
                {"value": "g6", "label": "g6 — precision sliding"},
                {"value": "h6", "label": "h6 — sliding/locational"},
                {"value": "js6", "label": "js6 — centering transition"},
                {"value": "k6", "label": "k6 — locational transition"},
                {"value": "m6", "label": "m6 — light press"},
                {"value": "n6", "label": "n6 — light interference"},
                {"value": "p6", "label": "p6 — press fit"},
                {"value": "r6", "label": "r6 — medium drive fit"},
                {"value": "s6", "label": "s6 — heavy interference"},
            ]),
        ],
        "solve": _solve_tolerance_fit,
    },
    "interference-fit": {
        "name": "Shrink/press-fit assembly",
        "category": "Fits & assembly",
        "description": "Lamé contact pressure, hub stress, torque/axial capacity and assembly temperature rise from diametral interference.",
        "formula": "δ = 2r·p·[(1/E_h)((D²+d²)/(D²−d²)+ν) + (1/E_s)(1−ν)]",
        "source": "thick-cylinder Lamé theory / Machinery's Handbook",
        "inputs": [
            _inp("diameter", "Fit diameter d", "mm", 40, min=5),
            _inp("interference", "Diametral interference δ", "mm", 0.030, min=0, step=0.001),
            _inp("fit_length", "Fit length L", "mm", 40, min=5),
            _inp("hub_od", "Hub outer diameter (0 = thick hub)", "mm", 80, min=0),
            _inp("youngs_hub", "Hub Young's modulus E", "GPa", 200, min=1),
            _inp("youngs_shaft", "Shaft Young's modulus E", "GPa", 200, min=1),
            _inp("poissons_hub", "Hub Poisson's ratio ν", "", 0.30, min=0, max=0.49, step=0.01),
            _inp("friction", "Friction coefficient µ", "", 0.12, min=0.02, max=0.5, step=0.01),
            _inp("cte", "Expansion coeff. α (pair)", "1e-6/K", 11.5, min=0.1),
            _inp("yield", "Hub yield strength (optional)", "MPa", None, min=1),
        ],
        "solve": _solve_interference_fit,
    },
    # ---- Machine elements (depth pass) ----
    "gear-rating": {
        "name": "Gear strength rating (Lewis + contact)",
        "category": "Machine elements",
        "description": "Tangential load, Barth dynamic factor, Lewis bending stress with safety factors and ISO 6336-lite pitting check.",
        "formula": "σF = Ft·Ko·Kv·Km/(b·m·Y) · σH = ZE·ZH·√(Ft'·(u+1)/(b·d₁·u))",
        "kb_reference": "EQ-GEAR-RATIO",
        "source": "Lewis/Barth + ISO 6336-lite (Machinery's Handbook Y table)",
        "inputs": [
            _inp("module", "Module m", "mm", 2.0, min=0.5, max=50, step=0.25),
            _inp("teeth_pinion", "Pinion teeth z1", "", 17, "number", 10, 400, 1),
            _inp("teeth_gear", "Gear teeth z2", "", 51, "number", 10, 400, 1),
            _inp("face_width", "Face width b", "mm", 20, min=2),
            _inp("rpm_pinion", "Pinion speed", "rpm", 1450, min=1),
            _inp("power", "Transmitted power (or torque)", "kW", 3.0, min=0.001),
            _inp("torque", "…or input torque", "N·m", None, min=0.001),
            _inp("quality", "Tooth quality (Barth Kv)", "", "cut", "select", options=[
                {"value": "cast", "label": "Cast profile (Kv = (3.05+v)/3.05)"},
                {"value": "cut", "label": "Cut/milled (Kv = (6.1+v)/6.1)"},
                {"value": "hobbed", "label": "Hobbed/shaped/ground (√ form)"},
            ]),
            _inp("allowable_bending", "Allowable bending σFP", "MPa", 165, min=10),
            _inp("allowable_contact", "Allowable contact σHP", "MPa", 600, min=10),
            _inp("load_factor", "Load distribution Km", "", 1.25, min=1.0, max=2.5, step=0.05),
            _inp("overload", "Service/overload factor Ko", "", 1.25, min=1.0, max=3.0, step=0.05),
        ],
        "solve": _solve_gear_rating,
    },
    "screw-drive": {
        "name": "Ball/lead screw drive",
        "category": "Machine elements",
        "description": "Torque, efficiency, self-locking, critical (whirling) speed, DN limit and buckling for ball or trapezoidal/ACME screws.",
        "formula": "T = F·L/(2πη) · T = F(d₂/2)(tanλ+µ′)/(1−µ′tanλ) · n_c ∝ d_r/L²",
        "source": "power-screw theory + Euler–Bernoulli whirling",
        "inputs": [
            _inp("screw_type", "Screw type", "", "ball", "select", options=[
                {"value": "ball", "label": "Ball screw (η ≈ 90%)"},
                {"value": "trapezoidal", "label": "Trapezoidal Tr (ISO 2904, 30°)"},
                {"value": "acme", "label": "ACME (29°, imperial)"},
            ]),
            _inp("thrust", "Axial thrust F", "kN", 2.0, min=0.01),
            _inp("lead", "Lead L", "mm", 10, min=1),
            _inp("pitch_diameter", "Pitch diameter d₂", "mm", 20, min=4),
            _inp("root_diameter", "Root diameter (optional)", "mm", None, min=2),
            _inp("length", "Free screw length", "mm", 800, min=50),
            _inp("rpm", "Screw speed (optional)", "rpm", 600, min=1),
            _inp("end_support", "End support", "", "fixed_supported", "select", options=[
                {"value": "pinned", "label": "simply supported – simply supported"},
                {"value": "fixed_supported", "label": "fixed – simply supported (BK/BF style)"},
                {"value": "fixed_fixed", "label": "fixed – fixed"},
                {"value": "fixed_free", "label": "fixed – free (hanging)"},
            ]),
            _inp("efficiency", "Ball-screw efficiency (ball mode)", "%", 90, min=30, max=98),
            _inp("friction", "Friction coefficient µ (Tr/ACME mode)", "%", 12, min=2, max=40),
        ],
        "solve": _solve_screw_drive,
    },
    "chain-drive": {
        "name": "Roller chain drive sizing",
        "category": "Machine elements",
        "description": "Pitch/strand selection from ISO 606 & ANSI tables, sprocket diameters, chordal (polygonal) effect, tension and chain length in pitches.",
        "formula": "Lp = 2x + (z1+z2)/2 + ((z2−z1)/2π)²/x · v = p·z·n/60000",
        "source": "ISO 606 min tensile table + external-tangent length formula",
        "inputs": [
            _inp("power", "Transmitted power", "kW", 4.0, min=0.01),
            _inp("rpm_driver", "Driver sprocket speed", "rpm", 1450, min=1),
            _inp("teeth_driver", "Driver teeth z1", "", 19, "number", 11, 120, 1),
            _inp("teeth_driven", "Driven teeth z2", "", 57, "number", 11, 200, 1),
            _inp("center_distance", "Centre distance C", "mm", 500, min=50),
            _inp("service_factor", "Service (application) factor", "", 1.4, min=1.0, max=4.0, step=0.1),
            _inp("tensile_sf", "Tensile safety factor target", "", 8, min=3, max=15, step=0.5),
        ],
        "solve": _solve_chain_drive,
    },
    "linear-guide": {
        "name": "Linear guide life (ISO 14728)",
        "category": "Machine elements",
        "description": "Basic rating life in km (and hours at a duty cycle) plus static safety factor for profile rail blocks.",
        "formula": "L = (C/P)³·50 km (ball) · (C/P)^10/3·100 km (roller)",
        "source": "ISO 14728-1 / ISO 281 form",
        "inputs": [
            _inp("dynamic_rating", "Dynamic rating C", "kN", 22.0, min=0.1),
            _inp("static_rating", "Static rating C0", "kN", 35.0, min=0.1),
            _inp("equivalent_load", "Equivalent load P", "kN", 2.5, min=0.01),
            _inp("rolling_element", "Rolling element", "", "ball", "select", options=[
                {"value": "ball", "label": "Ball (p = 3, L·50 km)"},
                {"value": "roller", "label": "Roller (p = 10/3, L·100 km)"},
            ]),
            _inp("stroke", "Stroke per cycle", "mm", 300, min=0),
            _inp("cycles_per_hour", "Cycles per hour", "", 600, min=0),
        ],
        "solve": _solve_linear_guide,
    },
    "servo-inertia": {
        "name": "Servo inertia & torque sizing",
        "category": "Machine elements",
        "description": "Reflected inertia, inertia ratio, peak and RMS torque for a trapezoidal motion profile — servo/gearbox matching.",
        "formula": "J_ref = J/i² · J_lin = m(L/2π)² · T_rms over cycle",
        "source": "motion-control sizing practice",
        "inputs": [
            _inp("motor_inertia", "Motor rotor inertia", "kg·cm²", 0.3, min=0.001),
            _inp("load_inertia", "Load inertia at output", "kg·cm²", 8.0, min=0),
            _inp("gear_ratio", "Gear ratio (motor:load)", "", 3.0, min=0.1, max=100, step=0.5),
            _inp("moving_mass", "Linear axis moving mass (optional)", "kg", 40, min=0),
            _inp("screw_lead", "Screw/belt lead (optional)", "mm", 10, min=0),
            _inp("stroke", "Stroke", "mm", 200, min=0),
            _inp("time_acc", "Acceleration time", "s", 0.1, min=0.005),
            _inp("time_const", "Constant-speed time", "s", 0.4, min=0),
            _inp("time_dec", "Deceleration time", "s", 0.1, min=0.005),
            _inp("dwell", "Dwell time", "s", 0.4, min=0),
            _inp("friction_torque", "Friction/load torque (constant)", "N·m", 0.15, min=0),
            _inp("rated_torque", "Motor rated torque (optional)", "N·m", 1.27, min=0.001),
            _inp("target_rpm", "Target speed (when no stroke/lead)", "rpm", 3000, min=1),
        ],
        "solve": _solve_servo_inertia,
    },
    # ---- Strength (depth pass) ----
    "column-inelastic": {
        "name": "Column buckling (Johnson + Euler)",
        "category": "Strength",
        "description": "Elastic vs inelastic buckling regime with J.B. Johnson formula for intermediate slenderness — fixes the Euler-only overestimate.",
        "formula": "σcr = σy − σy²λ²/(4π²E) (Johnson) · Pcr = π²EI/(KL)² (Euler)",
        "source": "J.B. Johnson / Timoshenko stability",
        "inputs": [
            _inp("youngs", "Young's modulus E", "GPa", 200, min=1),
            _inp("yield", "Yield strength σy", "MPa", 235, min=1),
            _inp("area", "Cross-section area A", "cm²", 20, min=0.01),
            _inp("gyration", "Min radius of gyration r", "mm", 25, min=0.1),
            _inp("length", "Column length L", "m", 3.0, min=0.05),
            _inp("end_factor", "End factor K", "", 1.0, "select", options=[
                {"value": "0.5", "label": "0.5 fixed–fixed"},
                {"value": "0.7", "label": "0.7 fixed–pinned"},
                {"value": "1.0", "label": "1.0 pinned–pinned"},
                {"value": "2.0", "label": "2.0 fixed–free"},
            ]),
            _inp("load", "Applied compressive load (optional)", "kN", None, min=0.01),
        ],
        "solve": _solve_column_inelastic,
    },
    # ---- Fabrication (depth pass) ----
    "bend-force": {
        "name": "Press-brake bending force",
        "category": "Fabrication",
        "description": "Air-bending tonnage per bend, V-die recommendation and minimum flange length.",
        "formula": "F = k·Rm·t²·L/V (k ≈ 1.33–1.42)",
        "source": "press-brake practice (DIN 6935 form)",
        "inputs": [
            _inp("ultimate", "Tensile strength Rm", "MPa", 400, min=50),
            _inp("thickness", "Sheet thickness t", "mm", 2.0, min=0.2),
            _inp("bend_length", "Bend length L", "mm", 1000, min=10),
            _inp("k_factor", "Bend constant k", "", 1.42, min=1.0, max=2.0, step=0.01),
            _inp("die_opening", "V-die opening (0 = auto)", "mm", 0, min=0),
        ],
        "solve": _solve_bend_force,
    },
    "punch-shear": {
        "name": "Punching & shearing force",
        "category": "Fabrication",
        "description": "Punch force from sheared perimeter, stripping force, cut energy and punch compressive stress check.",
        "formula": "F = L·t·τ (τ ≈ 0.7·Rm) · strip ≈ 5–10% F",
        "source": "presswork practice (Machinery's Handbook)",
        "inputs": [
            _inp("ultimate", "Tensile strength Rm", "MPa", 400, min=50),
            _inp("thickness", "Sheet thickness t", "mm", 3.0, min=0.1),
            _inp("cut_perimeter", "Sheared perimeter (total)", "mm", 120, min=1),
            _inp("shear_strength", "Shear strength τ (0.7·Rm default)", "MPa", None, min=10),
            _inp("strip_pct", "Stripping force % of F", "%", 6, min=2, max=15),
            _inp("punch_diameter", "Punch diameter (optional stress check)", "mm", 12, min=0.5),
        ],
        "solve": _solve_punch_shear,
    },
    # ---- Thermal ----
    "lmtd-exchanger": {
        "name": "Heat exchanger LMTD",
        "category": "Thermal",
        "description": "Log-mean temperature difference and duty for counter/parallel heat exchangers.",
        "formula": "LMTD = (ΔT1 − ΔT2)/ln(ΔT1/ΔT2) · Q = U·A·LMTD",
        "source": "standard formulae",
        "inputs": [
            _inp("th_in", "Hot inlet", "°C", 90),
            _inp("th_out", "Hot outlet", "°C", 60),
            _inp("tc_in", "Cold inlet", "°C", 20),
            _inp("tc_out", "Cold outlet", "°C", 45),
            _inp("arrangement", "Arrangement", "", "counter", "select", options=[
                {"value": "counter", "label": "Counter-flow"},
                {"value": "parallel", "label": "Parallel-flow"},
            ]),
            _inp("u_value", "Overall U", "W/m²K", 800, min=1),
            _inp("area", "Area A", "m²", 4, min=0.01),
        ],
        "solve": _solve_lmtd,
    },
    "heat-sink": {
        "name": "Heat sink sizing",
        "category": "Thermal",
        "description": "Thermal resistance budget junction→ambient and required convective area.",
        "formula": "Rθ(tot) = ΔT/P · A = 1/(h·η·Rθsa)",
        "source": "standard formulae",
        "inputs": [
            _inp("power", "Dissipation P", "W", 50, min=0.1),
            _inp("ambient", "Ambient", "°C", 40),
            _inp("tj_max", "Max junction temp", "°C", 105, min=0),
            _inp("rjc", "R(junction→case)", "K/W", 0.5, min=0),
            _inp("rcs", "R(case→sink, TIM)", "K/W", 0.3, min=0),
            _inp("regime", "Air side", "", "natural", "select", options=[
                {"value": "natural", "label": "Natural convection (h ≈ 10)"},
                {"value": "forced", "label": "Forced convection (h ≈ 75)"},
            ]),
            _inp("fin_eff", "Fin efficiency η", "", 0.85, min=0.3, max=1.0, step=0.05),
        ],
        "solve": _solve_heat_sink,
    },
    "thermal-expansion": {
        "name": "Thermal expansion",
        "category": "Thermal",
        "description": "Free expansion and fully restrained thermal stress from temperature rise.",
        "formula": "ΔL = α·L·ΔT · σ = E·α·ΔT",
        "source": "standard formulae",
        "material_aware": True,
        "inputs": [
            _inp("cte", "Expansion coeff. α", "1e-6/K", 12, min=0.1),
            _inp("length", "Length L", "mm", 1000, min=1),
            _inp("delta_t", "Temperature rise ΔT", "K", 80, min=-200, max=2000),
            _inp("youngs", "Young's modulus E", "GPa", 210, min=0.01),
            _inp("yield", "Yield strength", "MPa", 235, min=1),
            _inp("constraint", "Restraint", "", "free", "select", options=[
                {"value": "free", "label": "Free expansion"},
                {"value": "constrained", "label": "Fully restrained"},
            ]),
        ],
        "solve": _solve_thermal_expansion,
    },
    # ---- Tools ----
    "fluid-properties": {
        "name": "Fluid property lookup",
        "category": "Tools",
        "description": "Reference thermophysical properties (ρ, cp, μ, k, Pr, phase) for 100+ CoolProp fluids.",
        "formula": "CoolProp Helmholtz-EOS reference models",
        "source": "CoolProp 8 (MIT)",
        "inputs": [
            _inp("fluid", "Fluid", "", "Water", "select", dynamic="coolprop_fluids"),
            _inp("temperature", "Temperature", "°C", 25, min=-100, max=800),
            _inp("pressure", "Pressure (absolute)", "bar", 1.013, min=0.01, max=1000),
        ],
        "solve": _solve_fluid_properties,
    },
    "robot-sim": {
        "name": "Robot & URDF tools",
        "category": "Tools",
        "description": "Parse URDF robots (links, joints, limits, masses) and run pybullet drop simulations.",
        "source": "urdfpy + pybullet (Apache-2.0)",
        "kind": "robot",
        "inputs": [],
        "solve": None,
    },
}

CATEGORY_ORDER = ["Structure", "Machine elements", "Fits & assembly", "Fluid power", "Strength", "Fabrication", "Thermal", "Tools"]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

class SolveRequest(BaseModel):
    id: str
    params: Dict[str, Any] = Field(default_factory=dict)


@router.get("/api/mechanical/calculators")
async def mechanical_calculators():
    categories: Dict[str, List[Dict[str, Any]]] = {}
    for calc_id, calc in CALCULATORS.items():
        categories.setdefault(calc["category"], []).append(
            {key: value for key, value in calc.items() if key != "solve"} | {"id": calc_id}
        )
    ordered = {c: categories[c] for c in CATEGORY_ORDER if c in categories}
    ordered.update({k: v for k, v in categories.items() if k not in ordered})
    return {
        "count": len(CALCULATORS),
        "categories": ordered,
        "sources": {
            "sectionproperties": "MIT — FEM cross-section analysis",
            "fluids": "MIT (ChEDL, Caleb Bell) — friction, valves, motors",
            "CoolProp": "MIT — reference thermophysical properties",
            "pybullet/urdfpy": "Apache-2.0 — robot simulation & URDF parsing",
            "formulae": "standard machine-design refs (Shigley / Machinery's Handbook / ISO 281 / ASME VIII), cross-linked to SZM KB entities",
        },
    }


@router.get("/api/mechanical/materials")
async def mechanical_materials():
    """Curated engineering material table (typical handbook values)."""
    return {
        "count": len(MATERIALS),
        "materials": MATERIALS,
        "fields": {
            "youngs": "Young's modulus E [GPa]",
            "shear": "Shear modulus G [GPa]",
            "density": "Density ρ [kg/m³]",
            "yield": "Yield strength [MPa] (null = brittle, no yield)",
            "ultimate": "Ultimate tensile strength [MPa]",
            "endurance": "Endurance limit Se′ [MPa]",
            "cte": "Thermal expansion α [1e-6/K]",
            "conductivity": "Thermal conductivity k [W/(m·K)]",
            "cp": "Specific heat cp [J/(kg·K)]",
            "poissons": "Poisson's ratio ν",
        },
        "note": "Typical handbook values for preliminary sizing — verify against supplier datasheets for production design.",
    }


_COOLPROP_FLUIDS_CACHE: Optional[List[str]] = None
_PREFERRED_FLUIDS = [
    # NB: no "Steam" — CoolProp has no such fluid name; superheated steam is Water (gas phase)
    "Water", "Air", "R134a", "R1234yf", "R1234ze", "R410A", "R407C", "R404A",
    "R32", "R152a", "R290", "R600a", "R717", "R744", "R125", "R1233zd", "R1336mzz",
    "Methane", "Ethane", "Propane", "n-Butane", "Isobutane", "Ethylene", "Propylene",
    "Nitrogen", "Oxygen", "Hydrogen", "Helium", "CarbonDioxide", "Argon", "Krypton",
    "Xenon", "Neon", "Ethanol", "Methanol", "Benzene", "Toluene", "Ammonia",
]


def _coolprop_fluid_list() -> List[str]:
    """Validated CoolProp fluid names (cache of one probe per name)."""
    global _COOLPROP_FLUIDS_CACHE
    if _COOLPROP_FLUIDS_CACHE is not None:
        return _COOLPROP_FLUIDS_CACHE
    CP = _coolprop()
    if CP is None:
        _COOLPROP_FLUIDS_CACHE = ["Water"]
        return _COOLPROP_FLUIDS_CACHE
    good: List[str] = []
    for name in _PREFERRED_FLUIDS:
        try:
            CP.PropsSI("D", "T", 300, "P", 101325, name)
            good.append(name)
        except Exception:
            continue
    _COOLPROP_FLUIDS_CACHE = good or ["Water"]
    return _COOLPROP_FLUIDS_CACHE


@router.get("/api/mechanical/fluids")
async def mechanical_fluids():
    return {"fluids": _coolprop_fluid_list(), "engine": "CoolProp" if _coolprop() else None}


@router.get("/api/mechanical/engines")
async def mechanical_engines():
    import importlib.metadata as md
    import fluids as fluids_mod
    import sectionproperties  # noqa: F401

    def _ver(dist: str) -> Optional[str]:
        try:
            return md.version(dist)
        except Exception:
            return None

    backends = robotics_engine.available_backends()
    thermal_libs = thermal_engine.get_available_libraries()
    return {
        "sectionproperties": _ver("sectionproperties"),
        "fluids": getattr(fluids_mod, "__version__", None),
        "CoolProp": thermal_libs.get("CoolProp", False),
        "urdfpy": backends.get("urdfpy", False),
        "pybullet": backends.get("pybullet", False),
        "openfoam": thermal_libs.get("openfoam", False),
        "elmer": thermal_libs.get("elmer", False),
        "su2": thermal_libs.get("SU2", False),
    }


class SectionPropsRequest(BaseModel):
    rings: List[List[List[float]]] = Field(
        ..., description="ring 0 = outer boundary, remaining rings = holes; [x, y] in mm"
    )


@router.post("/api/mechanical/section-properties")
async def mechanical_section_properties(req: SectionPropsRequest):
    """Beam properties of an arbitrary CAD cross-section (from /api/cad/section rings).

    Uses sectionproperties (MIT) FEM analysis on the exact polygon — same
    engine as the beam-section calculator, no primitive-shape limitation.
    """
    if not req.rings or len(req.rings[0]) < 3:
        raise HTTPException(status_code=400, detail="Need >= 1 ring with >= 3 points")
    try:
        from shapely.geometry import Polygon as ShapelyPolygon
        import sectionproperties.pre.geometry as preg
        import sectionproperties.analysis.section as sec_analysis
    except ImportError:
        raise HTTPException(status_code=503, detail="sectionproperties not installed")

    # rings arrive in mm — sectionproperties works in metres
    outer = [(float(x) * MM, float(y) * MM) for x, y in req.rings[0]]
    holes = [[(float(x) * MM, float(y) * MM) for x, y in r] for r in req.rings[1:]]
    poly = ShapelyPolygon(outer, holes)
    if not poly.is_valid:
        poly = poly.buffer(0)
    geoms = list(poly.geoms) if poly.geom_type == "MultiPolygon" else [poly]
    try:
        if len(geoms) > 1:
            geom = preg.CompoundGeometry(geoms)
        else:
            geom = preg.Geometry(geoms[0])
        xs = [c[0] for g in geoms for c in g.exterior.coords]
        ys = [c[1] for g in geoms for c in g.exterior.coords]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 0.001)
        meshed = geom.create_mesh(mesh_sizes=[max(span / 20.0, 0.0002)])
        section = sec_analysis.Section(meshed)
        section.calculate_geometric_properties()
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"section analysis failed: {type(exc).__name__}: {exc}")

    area_m2 = section.get_area()
    ixc, iyc = section.get_ic()[0], section.get_ic()[1]
    rx = math.sqrt(ixc / area_m2) * 1e3 if area_m2 else float("nan")
    ry = math.sqrt(iyc / area_m2) * 1e3 if area_m2 else float("nan")
    z_top = z_bot = None
    try:
        zv = section.get_z()
        if isinstance(zv, (tuple, list)) and len(zv) >= 2:
            z_top, z_bot = zv[0] * 1e6, zv[1] * 1e6
    except Exception:
        pass
    perim = None
    try:
        perim = section.get_perimeter() * 1e3
    except Exception:
        pass
    outputs = [
        _out("Area", _num(area_m2 * 1e6, 1), "mm²"),
        _out("I (strong axis, x)", _num(ixc * 1e8, 2), "cm⁴"),
        _out("I (weak axis, y)", _num(iyc * 1e8, 2), "cm⁴"),
        _out("Section modulus Z (top)", _num(z_top, 2) if z_top else None, "cm³"),
        _out("Section modulus Z (bottom)", _num(z_bot, 2) if z_bot else None, "cm³"),
        _out("Radius of gyration r-x", _num(rx, 2), "mm"),
        _out("Radius of gyration r-y", _num(ry, 2), "mm"),
        _out("Perimeter", _num(perim, 1) if perim else None, "mm"),
    ]
    notes = [
        "Arbitrary CAD cross-section via sectionproperties FEM — rings from /api/cad/section.",
        "St Venant J not computed for arbitrary profiles (needs warping analysis).",
    ]
    return {
        "status": "success",
        "calculator": "section-properties",
        "name": "CAD section → beam properties",
        "outputs": outputs,
        "notes": notes,
        "source": "sectionproperties (MIT)",
    }


class RobotUrdfRequest(BaseModel):
    content: str = Field(..., min_length=10)


class RobotSimRequest(BaseModel):
    model: str = "r2d2.urdf"
    steps: int = Field(240, ge=24, le=4800)
    drop_height: float = Field(0.5, ge=0.0, le=20.0)


@router.post("/api/mechanical/robot/urdf")
async def robot_urdf(request: RobotUrdfRequest):
    if "<robot" not in request.content:
        raise HTTPException(status_code=400, detail="Content does not look like a URDF (missing <robot> root)")
    result = robotics_engine.parse_urdf_detailed(request.content)
    if result.get("status") != "success":
        raise HTTPException(status_code=400, detail=result.get("message", "URDF parse failed"))
    return result


@router.get("/api/mechanical/robot/models")
async def robot_models():
    try:
        import pybullet_data
        import os
        data_dir = pybullet_data.getDataPath()
        models = sorted(
            f for f in os.listdir(data_dir)
            if f.endswith(".urdf") and not f.startswith(".")
        )
        return {"models": models[:60]}
    except Exception as exc:
        return {"models": [], "error": str(exc)}


@router.post("/api/mechanical/robot/simulate")
async def robot_simulate(request: RobotSimRequest):
    import re
    if not re.fullmatch(r"[A-Za-z0-9_\-./]+\.urdf", request.model):
        raise HTTPException(status_code=400, detail="Invalid model name")
    result = robotics_engine.simulate_pybullet(steps=request.steps, model=request.model, drop_height=request.drop_height)
    if result.get("status") != "success":
        raise HTTPException(status_code=400, detail=result.get("message", "Simulation failed"))
    # keep payload small for the browser: thin the trajectory
    traj = result.get("trajectory", [])
    if len(traj) > 240:
        step = len(traj) // 240
        traj = traj[::step][:241]
    result["trajectory"] = traj
    return result


@router.post("/api/mechanical/solve")
async def mechanical_solve(request: SolveRequest):
    calc = CALCULATORS.get(request.id)
    if calc is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown calculator '{request.id}'. Valid: {sorted(CALCULATORS)}",
        )
    if calc.get("solve") is None:
        raise HTTPException(status_code=400, detail=f"'{request.id}' is a tool panel, not a solve calculator")
    params = dict(request.params or {})
    # apply schema defaults for missing numeric inputs
    for spec in calc["inputs"]:
        if spec["key"] not in params or params[spec["key"]] in ("", None):
            if spec.get("default") is not None:
                params[spec["key"]] = spec["default"]
    try:
        result = calc["solve"](params)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Mechanical solve failed for %s", request.id)
        raise HTTPException(status_code=400, detail=f"{type(exc).__name__}: {exc}")
    return {
        "status": "success",
        "calculator": request.id,
        "name": calc["name"],
        "inputs": params,
        "outputs": result["outputs"],
        "notes": result.get("notes", []),
        "formula": calc.get("formula", ""),
        "kb_reference": calc.get("kb_reference"),
        "source": calc.get("source", ""),
        "visualization": result.get("visualization"),
    }
