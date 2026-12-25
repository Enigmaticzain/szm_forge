"""Independent publication and read checks for Plan 04's built-in SI results.

Use algebra, boundary conditions and the submitted revision's sampled fields.
Never rerun an eigensolve, an integration or a linear system to read a result.
"""
from __future__ import annotations

import math
import sys

from .beam import exact_eb_frequencies, peak_deflection, root_stress_accuracy
from .dynamics import _step_grid, pendulum_period_series
from .electrical import parse_components
from .errors import FailureCode, SolverError
from .fluids import colebrook_x
from .mechanics import analytic_spring_mass
from .thermal import parse_thermal_bc
from .units import to_si


def _require(ok, name):
    if not ok:
        raise ValueError(f"inconsistent {name}")


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _close(name, value, reference, *, absolute=0.0, relative=1e-12):
    # Recomputed algebraic identities, not an engineering/model tolerance.
    _require(_finite(value) and math.isfinite(reference) and math.isfinite(absolute)
             and math.isclose(value, reference, rel_tol=relative, abs_tol=absolute), name)


def _checks(quality, required, residual_unit=None):
    rows = quality["conservation"]
    _require(len(rows) == len(required) and {r["name"]: r["unit"] for r in rows} == required,
             "conservation evidence or units")
    if residual_unit is not None:
        _require(_finite(quality["residual_norm"]) and quality["residual_unit"] == residual_unit,
                 "residual or residual unit")
    return {row["name"]: row["value"] for row in rows}


def _profile(fields, name, unit, length=None, n=None):
    field = fields[name]
    values, coords = field["values"], field["coordinates"]
    _require(field["name"] == name and field["unit"] == unit and isinstance(values, list)
             and values and all(map(_finite, values)) and len(values) == len(coords), name)
    if "count" in field:  # Saved wire fields also declare a sample count and extrema locations.
        _require(type(field["count"]) is int and field["count"] == len(values), name)
    for op in (min, max):
        key = op.__name__
        index = field[f"arg{key}_index"]
        _require(type(index) is int and 0 <= index < len(values) and values[index] == op(values), name)
        _close(name, field[key + "_value"], values[index])
        if "count" in field:
            _require(field[key + "_location"] == coords[index], name)
    if length is None:
        _require(field["coordinate_unit"] == "s" and all(len(c) == 1 and _finite(c[0]) for c in coords)
                 and coords[0][0] == 0 and all(a[0] < b[0] for a, b in zip(coords, coords[1:])), name)
    else:
        _require(field["coordinate_unit"] == "m" and len(values) == n + 1, name)
        dx = length / n
        for i, point in enumerate(coords):
            _require(len(point) == 3 and point[1:] == [0., 0.] and all(map(_finite, point))
                     and math.isclose(point[0], i * dx, rel_tol=1e-12), name)
    return values


def _gears(p, o, q, fields):
    _checks(q, {"ideal_power_balance": "W", "assumed_loss_power_balance": "W"})
    if p["stages"]:
        ratio = math.prod(s["driven_teeth"] / s["driver_teeth"] for s in p["stages"])
        count = sum(s.get("mesh_type", "external") == "external" for s in p["stages"])
        _require(p["external_meshes"] in (None, count), "external mesh count")
        if p["reduction_ratio"] is not None:
            _close("declared ratio", p["reduction_ratio"], ratio)
    else:
        ratio = p["reduction_ratio"]
        count = 1 if p["external_meshes"] is None else p["external_meshes"]
    speed, torque, efficiency = p["input_speed"], p["input_torque"], p["efficiency"]
    if efficiency < 1:
        _require(p["efficiency_basis"] == "assumed" and any("ASSUMED" in w for w in q["warnings"]),
                 "efficiency uncertainty")
    _require(o["direction_reversed"] is bool(count % 2) and o["power_loss"] >= 0, "gear direction/loss")
    _close("reduction_ratio", o["reduction_ratio"], ratio)
    _close("output_speed", o["output_speed"], (-1 if count % 2 else 1) * speed / ratio)
    _close("output_speed_magnitude", o["output_speed_magnitude"], abs(o["output_speed"]))
    _close("ideal_output_torque", o["ideal_output_torque"], torque * ratio)
    _close("output_torque", o["output_torque"], torque * ratio * efficiency)
    _close("input_power", o["input_power"], speed * torque)
    _close("output_power", o["output_power"], abs(o["output_torque"] * o["output_speed"]))
    _close("power_loss", o["power_loss"], o["input_power"] - o["output_power"])


def _spring(p, o, q, fields):
    _checks(q, {"spring_work_energy": "J"})
    k = p["stiffness"]
    if p["arrangement"] != "single":
        values = [to_si(v, "N/m", field="stiffnesses") for v in p["stiffnesses"]]
        k = math.fsum(values) if p["arrangement"] == "parallel" else 1 / math.fsum(1 / v for v in values)
    x = p["displacement"]
    _close("equivalent_stiffness", o["equivalent_stiffness"], k)
    _close("elastic_force", o["elastic_force"], k * x)
    _close("force", o["force"], k * x + p["preload_force"])
    _close("strain_energy", o["strain_energy"], .5 * k * x * x)


def _history(p, o, q, fields, name, unit, first, last):
    n, dt = _step_grid(p["duration"], p["time_step"])
    _require(o["steps"] == n == q["iterations"], "steps")
    _close("time step", q["time_step_s"], dt)
    values = _profile(fields, name, unit)
    _close("initial state", values[0], first)
    _close("final state", values[-1], last)
    # The integrators save every stride and the terminal step, which may be shorter.
    stride = max(1, n // (200 if name == "position_history" else 250))
    _require(len(values) == 1 + math.ceil(n / stride), "history sample count")
    for index, (t,) in enumerate(fields[name]["coordinates"]):
        expected = index * stride * dt if index + 1 < len(values) else p["duration"]
        _close("elapsed time", t, expected, relative=max(1e-12, 4 * n * sys.float_info.epsilon))
    return dt


def _fall(p, o, q, fields, *, euler):
    checks = _checks(q, {"position_vs_closed_form": "m", "velocity_vs_closed_form": "m/s",
                         "specific_mechanical_energy_drift": "J/kg"}, "J/kg")
    y, v, a, t = p["initial_position"], p["initial_velocity"], p["acceleration"], p["duration"]
    dt = _history(p, o, q, fields, "position_history", "m", y, o["final_position"])
    exact_y, exact_v = y + v * t + .5 * a * t * t, v + a * t
    _close("analytic_position", o["analytic_position"], exact_y)
    _close("analytic_velocity", o["analytic_velocity"], exact_v)
    # SIE displacement error is a/2 times the sum of squared steps, including a short last step.
    n = o["steps"]
    correction = .5 * a * ((n - 1) * dt**2 + (t - (n - 1) * dt)**2) if euler else 0.
    _close("final_position", o["final_position"], exact_y + correction,
           absolute=1e-12 + 1e-10 * (abs(y) + abs(v * t) + abs(a * t * t)))
    _close("final_velocity", o["final_velocity"], exact_v, absolute=1e-12 + 1e-10 * (abs(v) + abs(a * t)))
    field = fields["position_history"]
    for (time,), position in zip(field["coordinates"][:-1], field["values"][:-1]):
        expected = y + v*time + .5*a*time*(time + (dt if euler else 0))
        _close("position history", position, expected,
               absolute=1e-12 + 1e-10 * (abs(y) + abs(v*time) + abs(a*time*time)))
    for key in ("position", "velocity"):
        error = abs(o["final_" + key] - o["analytic_" + key])
        _close(key + "_error", o[key + "_error"], error)
        _close(key + " residual", checks[key + "_vs_closed_form"], error)
    _close("energy drift", q["residual_norm"], checks["specific_mechanical_energy_drift"])
    initial = .5*v*v - a*y
    final = .5*o["final_velocity"]**2 - a*o["final_position"]
    scale = max(abs(initial), .5*exact_v**2, abs(a)*(abs(y) + abs(exact_y)), 1.)
    # For constant acceleration the semi-implicit step loses a²*h²/2 per step.
    _close("energy loss", q["residual_norm"], abs(a*correction), absolute=1e-10 * scale)
    _require(abs(final - initial) <= q["residual_norm"] + 4*sys.float_info.epsilon*scale, "final energy")


def _pendulum(p, o, q, fields):
    checks = _checks(q, {"pendulum_energy_drift": "J/kg"}, "J/kg")
    length, g = p["length"], p["gravity"]
    dt = _history(p, o, q, fields, "angle_history", "rad", p["initial_angle"], o["final_angle"])
    def energy(angle, velocity):
        return .5 * (length * velocity)**2 + g * length * (1 - math.cos(angle))
    initial = energy(p["initial_angle"], p["initial_angular_velocity"])
    drift = o["max_energy_drift_specific"]
    rate = math.sqrt(g / length)
    _close("small_angle_period", o["small_angle_period"], 2 * math.pi / rate)
    _close("nonlinear_period_series", o["nonlinear_period_series"],
           pendulum_period_series(length, g, abs(p["initial_angle"])))
    _close("initial_energy_specific", o["initial_energy_specific"], initial)
    _close("pendulum energy drift", checks["pendulum_energy_drift"], drift)
    _close("pendulum residual", q["residual_norm"], drift)
    bound = max(1e-11 * g * length, .2 * max(initial, 1e-6 * g * length) * rate * p["duration"] * (rate * dt)**4)
    _require(abs(energy(o["final_angle"], o["final_angular_velocity"]) - initial) <= drift <= bound,
             "pendulum energy")
    for angle in fields["angle_history"]["values"]:
        # Kinetic energy is nonnegative. A trapped trajectory cannot cross the inverted state.
        _require(energy(angle, 0.) <= initial + drift + 4*sys.float_info.epsilon*g*length
                 and (initial + drift >= 2*g*length or abs(angle) < math.pi), "pendulum history")


def _oscillator(p, o, q, fields):
    checks = _checks(q, {"state_vs_analytic_lti": "m", "mechanical_plus_dissipated_energy": "J"})
    m, k, c = p["mass"], p["stiffness"], p["damping"]
    x, v, t = p["initial_displacement"], p["initial_velocity"], p["duration"]
    dt = _history(p, o, q, fields, "displacement_history", "m", x, o["final_displacement"])
    xr, vr = analytic_spring_mass(m, k, c, x, v, t)
    w = math.sqrt(k / m)
    z = c / (2 * math.sqrt(k * m))
    rate = w * (max(1., z + math.sqrt(max(0., z*z - 1))))
    tolerance = max(1e-10, .2 * rate * t * (rate * dt)**4)
    _require(_finite(q["residual_norm"]) and q["residual_norm"] <= 1, "spring-mass residual")
    _close("natural_frequency", o["natural_frequency"], w / (2 * math.pi))
    _close("damping_ratio", o["damping_ratio"], z)
    _close("analytic_displacement", o["analytic_displacement"], xr)
    _close("analytic_velocity", o["analytic_velocity"], vr)
    _close("final_displacement", o["final_displacement"], xr,
           absolute=tolerance * max(abs(x), abs(v)/w, abs(xr), 1e-12))
    _close("final_velocity", o["final_velocity"], vr,
           absolute=tolerance * max(abs(v), abs(x)*w, abs(vr), 1e-12))
    field = fields["displacement_history"]
    for (time,), value in zip(field["coordinates"][1:-1], field["values"][1:-1]):
        expected, _ = analytic_spring_mass(m, k, c, x, v, time)
        _close("oscillator history", value, expected, absolute=tolerance*max(abs(x), abs(v)/w, abs(expected), 1e-12))
    _close("displacement_error", o["displacement_error"], abs(o["final_displacement"] - xr))
    _close("displacement residual", checks["state_vs_analytic_lti"], o["displacement_error"])
    e0 = .5*m*v*v + .5*k*x*x
    end = .5*m*o["final_velocity"]**2 + .5*k*o["final_displacement"]**2
    _require(o["dissipated_energy"] >= 0 and (c or o["dissipated_energy"] == 0), "dissipation")
    _close("dissipation residual", checks["mechanical_plus_dissipated_energy"],
           abs(e0 - end - o["dissipated_energy"]), absolute=1e-14 * e0)


def _beam(p, o, q, fields, *, static):
    length, b, h, young = p["length"], p["width"], p["height"], p["youngs_modulus"]
    force, load = p["tip_force"], p["distributed_load"]
    inertia = b * h**3 / 12
    ei = young * inertia
    moment = force * length + .5 * load * length**2
    bending = (force * length**3 / 3 + load * length**4 / 8) / ei
    shear_compliance = 0.
    if p.get("theory") == "timoshenko":
        shear_compliance = 2 * (1 + p["poisson_ratio"]) / ((5/6) * young * b * h)
    tip = bending + moment * shear_compliance
    root = abs(moment) * (.5 * h) / inertia
    n = p["element_count"] if static else 20
    # Forward error scales as O(eps N^4) for the fourth-order beam operator.
    eps = sys.float_info.epsilon
    rel = max(1e-10, 8 * eps * n**4) if static else 1e-12
    load_scale = abs(force) + abs(load) * length
    deflection_scale = load_scale * (length**3 / ei + shear_compliance * length)
    _close("tip_deflection", o["tip_deflection"], tip, absolute=rel * deflection_scale)
    values = _profile(fields, "deflection_profile", "m", length, n)
    _close("tip_deflection profile", values[-1], o["tip_deflection"], absolute=1e-14 * deflection_scale)
    profile = fields["deflection_profile"]
    _require(profile["undeformed"] == profile["coordinates"] and _finite(profile["display_scale"])
             and profile["display_scale"] == p["display_scale"]
             and len(profile["displacements"]) == len(profile["deformed"]) == n + 1, "deformation metadata")
    slopes = _profile(fields, "slope_profile", "rad", length, n) if static else None
    for i, w in enumerate(values):
        x = length * i / n
        reference = (force * x*x * (3*length - x) / 6
                     + load * x*x * (x*x - 4*length*x + 6*length**2) / 24) / ei
        _close("deflection_profile", w, reference + x*(force + load*(length - x/2))*shear_compliance,
               absolute=rel * deflection_scale)
        if static:
            slope = (force*x*(length - x/2) + load*x*(3*length**2 - 3*length*x + x*x)/6) / ei
            _close("slope_profile", slopes[i], slope, absolute=rel * deflection_scale / length)
        disp, deformed = profile["displacements"][i], profile["deformed"][i]
        _require(disp == [0., w, 0.] and all(map(_finite, disp))
                 and deformed == [profile["coordinates"][i][0], w*p["display_scale"], 0.]
                 and all(map(_finite, deformed)), "profile displacement")
    if not static:
        _checks(q, {"vertical_force_equilibrium": "N"})
        _close("root_bending_moment", o["root_bending_moment"], moment, absolute=rel * length * load_scale)
        peak_stress = root
        if load:
            xcrit = length + force / load
            if 0 < xcrit < length:
                critical = force * (length - xcrit) + load * (length - xcrit)**2 / 2
                peak_stress = max(peak_stress, abs(critical) * h / (2 * inertia))
        _close("max_bending_stress", o["max_bending_stress"], peak_stress,
               absolute=rel * length * load_scale * h / (2 * inertia))
        peak = peak_deflection(length, ei, force, load, shear_compliance, tip)
        _close("max_abs_deflection", o["max_abs_deflection"], peak, absolute=rel * deflection_scale)
        _require(max(map(abs, values)) <= o["max_abs_deflection"] + rel * deflection_scale, "span deflection")
        _close("bending_deflection", o["bending_deflection"], bending, absolute=rel * deflection_scale)
        _close("shear_deflection", o["shear_deflection"], moment * shear_compliance,
               absolute=rel * load_scale * length * shear_compliance)
        return

    checks = _checks(q, {"discrete_force_equilibrium": "N", "discrete_moment_equilibrium": "N*m",
                         "nodal_tip_deflection_vs_eb": "m"}, "N")
    _require(o["free_dofs"] == 2*n and values[0] == slopes[0] == 0, "cantilever clamp or mesh")
    _require(o["analytic_root_stress"] >= 0 and o["recovered_root_stress"] >= 0, "stress magnitudes")
    _close("analytic_tip_deflection", o["analytic_tip_deflection"], bending, absolute=1e-12 * deflection_scale)
    _close("analytic_root_stress", o["analytic_root_stress"], root,
           absolute=1e-12 * length * load_scale * h / (2 * inertia))
    _close("reaction_force", o["reaction_force"], -(force + load*length), absolute=rel * load_scale)
    _close("reaction_moment", o["reaction_moment"], -moment, absolute=rel * length * load_scale)
    _close("force residual", checks["discrete_force_equilibrium"], abs(o["reaction_force"] + (force + load*length)))
    _close("moment residual", checks["discrete_moment_equilibrium"], abs(o["reaction_moment"] + moment),
           absolute=4 * eps * length * load_scale)
    _close("tip residual", checks["nodal_tip_deflection_vs_eb"], abs(values[-1] - o["analytic_tip_deflection"]))
    dx = length / n
    # Upper bound on ||abs(K)abs(u) + abs(F)||_inf for the scaled banded
    # stiffness rows. Reuse the solver's 1e-12 backward-error limit.
    norm_u = max(max(map(abs, values)), dx * max(map(abs, slopes)))
    scale = 48 * ei / dx**3 * norm_u + load_scale
    _require(q["residual_norm"] <= 1e-12 * scale, "static residual")
    # Hermite interpolation of the quartic UDL displacement loses q*dx^2/12 in end moment.
    recovered = abs(moment - load*dx**2/12) * h / (2 * inertia)
    _close("recovered_root_stress", o["recovered_root_stress"], recovered,
           absolute=rel * length * load_scale * h / (2 * inertia))
    curvature = (6*values[1] - 2*dx*slopes[1]) / dx**2
    _close("curvature stress", o["recovered_root_stress"], abs(curvature)*young*h/2,
           absolute=1e-12 * length * load_scale * h / (2 * inertia))
    expected = root_stress_accuracy(o["recovered_root_stress"], o["analytic_root_stress"], n)
    _close("root_stress_error", o["root_stress_error"], expected["absolute_error_pa"])
    reported = q["field_accuracy"]["recovered_root_stress"]
    _require(reported == expected and all(type(reported[k]) is type(v) for k, v in expected.items()),
             "root stress evidence")
    if not expected["accepted"]:
        _require(any(w.startswith("ROOT STRESS NOT ACCEPTED") for w in q["warnings"]), "stress warning")


def _modal(p, o, q, fields):
    n, count = p["element_count"], p["num_modes"]
    checks = _checks(q, {f"mode_{i}_frequency_vs_exact_eb": "-" for i in range(1, count+1)}, "-")
    freqs, refs = o["frequencies"], o["exact_frequencies"]
    _require(o["free_dofs"] == 2*n and q["residual_norm"] <= 1e-9
             and isinstance(freqs, list) and isinstance(refs, list) and len(freqs) == len(refs) == count,
             "modal mesh, residual or count")
    b, h = p["width"], p["height"]
    exact = exact_eb_frequencies(p["length"], p["youngs_modulus"], p["density"], b*h, b*h**3/12, count)
    for i, (f, ref, theory) in enumerate(zip(freqs, refs, exact), 1):
        _close("exact frequency", ref, theory)
        err = abs(f - ref) / ref
        _require(f > 0 and (i == 1 or f > freqs[i-2]) and err <= max(1e-10, .05*(i/n)**4), "frequency")
        _close("modal residual", checks[f"mode_{i}_frequency_vs_exact_eb"], err)
    _close("first_frequency", o["first_frequency"], freqs[0])
    _close("exact_first_frequency", o["exact_first_frequency"], refs[0])
    _close("first_frequency_rel_error", o["first_frequency_rel_error"], abs(freqs[0] - refs[0])/refs[0])
    shape = _profile(fields, "mode_1_shape", "-", p["length"], n)
    _require(shape[0] == 0 and abs(shape[-1]) == 1, "clamp or mode normalization")
    _require(all((b - a)*shape[-1] > 0 for a, b in zip(shape, shape[1:])), "first cantilever mode")


def _thermal(p, o, q, fields):
    checks = _checks(q, {"steady_thermal_energy_balance": "W"}, "W")
    length, area, n = p["length"], p["area"], p["element_count"]
    temps = _profile(fields, "temperature_profile", "K", length, n)
    _require(temps == o["temperatures"] and min(temps) >= 0 and o["min_temperature"] == min(temps)
             and o["max_temperature"] == max(temps), "absolute temperatures or extrema")
    dx = length / n
    conductance = p["conductivity"] * area / dx
    side = p["side_convection_coeff"] * p["perimeter"] * dx
    generated = p["volumetric_heat"] * area * dx
    ambient = p["ambient_temperature"]
    _close("generated_power", o["generated_power"], p["volumetric_heat"] * area * length)
    _close("side_convection_loss", o["side_convection_loss"], math.fsum(
        side * (t - ambient) * (.5 if i in (0, n) else 1.) for i, t in enumerate(temps)))
    for end, i in (("left", 0), ("right", n)):
        bc = parse_thermal_bc(p[end + "_bc"], end + "_bc")
        if bc["type"] == "dirichlet":
            _close(end + " temperature", temps[i], bc["temperature"])
        else:
            flux = bc["q_in"] if bc["type"] == "heat_flux" else bc["h"] * (bc["fluid_temperature"] - temps[i])
            _close(end + " end heat", o[end + "_heat_in"], flux * area)
    # A zero global residual does not rule out wrong interior temperatures.
    # Check the balance on each finite volume, including both half cells.
    scale = max(temps) * conductance + abs(generated) + side * (ambient + max(temps))
    _require(q["residual_norm"] <= 1e-12 * scale, "thermal residual")
    for i, t in enumerate(temps):
        balance = (.5 if i in (0, n) else 1.) * (generated + side * (ambient-t))
        balance += conductance * (temps[i-1]-t) if i else o["left_heat_in"]
        balance += conductance * (temps[i+1]-t) if i < n else o["right_heat_in"]
        _close("local heat balance", balance, 0., absolute=1e-12 * scale)
    flows = [o["left_heat_in"], o["right_heat_in"], o["generated_power"], -o["side_convection_loss"]]
    power = math.fsum(map(abs, flows))
    _close("energy_imbalance", o["energy_imbalance"], abs(math.fsum(flows)), absolute=1e-14 * power)
    _close("thermal residual", checks["steady_thermal_energy_balance"], o["energy_imbalance"])
    _require(o["energy_imbalance"] <= max(1e-10, 1e-9 * power), "thermal balance")


def _dc(p, o, q, fields):
    checks = _checks(q, {"kirchhoff_current_law": "A", "tellegen_power_balance": "W"}, "A")
    parts = parse_components(p["components"], allow_negative_resistance=p["allow_negative_resistance"])
    volts, currents = o["node_voltages"], o["voltage_source_currents"]
    nodes = {str(node) for c in parts for node in (c.n1, c.n2) if node}
    _close("DC residual", q["residual_norm"], o["max_kcl_residual"])
    _require(isinstance(volts, dict) and set(volts) == nodes and isinstance(currents, dict)
             and set(currents) == {c.name for c in parts if c.kind == "voltage_source"}, "DC topology")
    net = {node: [] for node in nodes}
    resistor, source = [], []
    peak = max(map(abs, volts.values()))
    for c in parts:
        a, b = str(c.n1), str(c.n2)
        drop = volts.get(a, 0.) - volts.get(b, 0.)
        if c.kind == "resistor":
            current = drop / c.value
            resistor.append(drop * current)
        else:
            if c.kind == "voltage_source":
                _close(c.name, drop, c.value, absolute=1e-12 * peak)
                current = currents[c.name]
            else:
                current = c.value
            source.append(drop * current)
        if c.n1:
            net[a].append(current)
        if c.n2:
            net[b].append(-current)
    scale = max(1e-15, math.fsum(abs(i) for branch in net.values() for i in branch))
    bound = max(1e-12, 1e-13 * min(q["condition_estimate"] or 1., 1e6)) * scale
    kcl = max(abs(math.fsum(currents)) for currents in net.values())
    _require(kcl <= bound, "KCL")
    _close("max_kcl_residual", o["max_kcl_residual"], kcl, absolute=1e-12 * scale)
    _close("KCL evidence", checks["kirchhoff_current_law"], o["max_kcl_residual"])
    power = math.fsum(abs(w) for w in resistor + source)
    _close("resistor_dissipation", o["resistor_dissipation"], math.fsum(resistor), absolute=1e-12*power)
    _close("source_delivered_power", o["source_delivered_power"], -math.fsum(source), absolute=1e-12*power)
    imbalance = abs(math.fsum(resistor + source))
    _close("DC power evidence", checks["tellegen_power_balance"], imbalance, absolute=1e-12*power)
    _require(imbalance <= max(1e-11*power, bound*peak*len(parts)), "DC power balance")


def _pipe(p, o, q, fields):
    checks = _checks(q, {"darcy_weisbach_mechanical_power_identity": "W",
                         "correlation_algebraic_residual": "-"}, "-")
    diameter, flow, rho = p["diameter"], p["volumetric_flow"], p["density"]
    velocity = flow / (math.pi * diameter * diameter / 4)
    re, roughness = rho * velocity * diameter / p["dynamic_viscosity"], p["roughness"] / diameter
    factor = o["darcy_friction_factor"]
    _require(factor > 0 and o["pressure_drop"] > 0 and q["residual_norm"] <= 1e-11, "pipe range")
    _close("correlation residual", q["residual_norm"], checks["correlation_algebraic_residual"])
    _close("velocity", o["velocity"], velocity)
    _close("Reynolds number", o["reynolds_number"], re)
    correlation = p["turbulent_correlation"]
    if re < 2300:
        regime, model = "laminar", "hagen_poiseuille_exact"
        _close("laminar friction", factor, 64 / re)
    elif re <= 4000:
        regime, model = "transitional_interpolated", "linear_transition_interpolation"
        _require(p["transition_policy"] == "linear_interpolate"
                 and any("APPROXIMATE" in w for w in q["warnings"]), "transition uncertainty")
        alpha = (re-2300)/1700
        _close("transition friction", factor, (1-alpha)*64/2300 + alpha / colebrook_x(4000, roughness)[0]**2)
    elif correlation == "blasius" or (correlation == "auto" and roughness == 0 and re <= 1e5):
        regime, model = "turbulent_smooth", "blasius_1913"
        _require(roughness == 0 and re <= 1e5, "Blasius range")
        _require(any("scatter" in w for w in q["warnings"]), "Blasius uncertainty")
        _close("smooth pipe friction", factor, .3164 * re**(-.25))
    else:
        regime = "turbulent_rough" if roughness > 0 else "turbulent_smooth_high_re"
        model = "colebrook_white_haaland_newton"
        x = 1 / math.sqrt(factor)
        _close("Colebrook residual", x + 2 * math.log10(roughness/3.7 + 2.51*x/re), 0., absolute=1e-11)
    _require((o["flow_regime"], o["correlation_used"]) == (regime, model), "pipe model")
    _close("pressure_drop", o["pressure_drop"], factor * (p["length"]/diameter) * (.5*rho*velocity**2))
    _close("head_loss", o["head_loss"], o["pressure_drop"] / (rho * p["gravity"]))
    _close("friction_power_loss", o["friction_power_loss"], o["pressure_drop"] * flow)


# A custom descriptor can use another version with different field semantics.
# Validate only implementations matching these built-in contracts.
_BUILTINS = {
    "beam.cantilever.analytic": ("1.0.1", lambda *args: _beam(*args, static=False), {"deflection_profile"}),
    "beam.cantilever.fe_static": ("1.0.1", lambda *args: _beam(*args, static=True), {"deflection_profile", "slope_profile"}),
    "beam.cantilever.fe_modal": ("1.0.1", _modal, {"mode_1_shape"}),
    "mechanism.gear_train.analytic": ("1.0.0", _gears, set()),
    "mechanism.spring.linear": ("1.0.0", _spring, set()),
    "dynamics.free_fall.rk4": ("1.0.0", lambda *args: _fall(*args, euler=False), {"position_history"}),
    "dynamics.free_fall.semi_implicit_euler": ("1.0.0", lambda *args: _fall(*args, euler=True), {"position_history"}),
    "dynamics.pendulum.rk4": ("1.0.1", _pendulum, {"angle_history"}),
    "dynamics.spring_mass.rk4": ("1.0.0", _oscillator, {"displacement_history"}),
    "electrical.mna.dc": ("1.0.1", _dc, set()),
    "thermal.conduction_1d.steady_fv": ("1.0.1", _thermal, {"temperature_profile"}),
    "fluids.pipe.darcy_weisbach": ("1.0.0", _pipe, set()),
}


def validate_physics(descriptor, inputs, outputs, quality, fields):
    """Check external evidence *before* any type coercion or rebuilding of summaries."""
    sid = descriptor.solver_id
    try:
        _require(quality["converged"] is True and isinstance(quality["conservation"], list), "convergence")
        for row in quality["conservation"]:
            _require(row["passed"] is True and _finite(row["value"]) and _finite(row["tolerance"])
                     and abs(row["value"]) <= row["tolerance"], "conservation")
        for key in ("residual_norm", "condition_estimate", "time_step_s"):
            value = quality.get(key)
            _require(value is None or (_finite(value) and value >= 0), key)
        if sid in _BUILTINS and descriptor.version == _BUILTINS[sid][0]:
            _, validate, expected_fields = _BUILTINS[sid]
            _require(type(quality["iterations"]) is int and quality["iterations"] > 0, "iteration count")
            _require(isinstance(quality["warnings"], list) and all(isinstance(w, str) for w in quality["warnings"]),
                     "warnings")
            _require(isinstance(fields, dict) and set(fields) == expected_fields, "field set")
            if "element_count" in inputs:
                _require(type(quality["element_count"]) is int and quality["element_count"] == inputs["element_count"],
                         "element count")
            validate(inputs, outputs, quality, fields)
    except (SolverError, ArithmeticError, ValueError, TypeError, AttributeError, LookupError) as exc:
        raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"{sid}: {exc}") from exc
