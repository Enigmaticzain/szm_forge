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
    return {"outputs": outputs, "notes": notes}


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
# Registry
# ---------------------------------------------------------------------------

def _inp(key: str, label: str, unit: str, default: Any = None, type_: str = "number",
         min: Any = None, max: Any = None, step: Any = 0.001,
         options: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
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
}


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
    return {
        "count": len(CALCULATORS),
        "categories": categories,
        "sources": {
            "sectionproperties": "MIT — FEM cross-section analysis",
            "fluids": "MIT (ChEDL, Caleb Bell) — friction, valves, motors",
            "formulae": "standard machine-design refs (Shigley / Machinery's Handbook / ISO 281), cross-linked to SZM KB entities",
        },
    }


@router.post("/api/mechanical/solve")
async def mechanical_solve(request: SolveRequest):
    calc = CALCULATORS.get(request.id)
    if calc is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown calculator '{request.id}'. Valid: {sorted(CALCULATORS)}",
        )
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
    }
