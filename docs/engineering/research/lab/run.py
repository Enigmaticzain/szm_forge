"""Small deterministic research controls. No machine control, network, or project writes."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
from time import perf_counter_ns
import tracemalloc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIXTURES = HERE / "machines.json"


def require(valid, message):
    if not valid:
        raise ValueError(message)


def positive(*values):
    require(all(v > 0 for v in values), "positive inputs required")


def thread(pitch_mm, starts, turns, nut_pitch_mm):
    positive(pitch_mm, nut_pitch_mm)
    require(type(starts) is int and starts >= 1, "invalid thread starts")
    require(pitch_mm == nut_pitch_mm, "unmatched pitch")
    lead = pitch_mm * starts
    return dict(lead_mm=lead, travel_mm=lead * turns)


def bolt(diameter_mm, length_mm, flats_mm, head_mm):
    positive(diameter_mm, length_mm, flats_mm, head_mm)
    require(flats_mm > diameter_mm, "head narrower than shank")
    return dict(shank_mm3=math.pi * diameter_mm**2 * length_mm / 4,
                head_mm3=math.sqrt(3) * flats_mm**2 * head_mm / 2)


def joint(bolt_N_m, plates_N_m, preload_N, applied_N):
    positive(bolt_N_m, plates_N_m, preload_N, applied_N)
    opening = applied_N / (bolt_N_m + plates_N_m)
    residual = preload_N - plates_N_m * opening
    require(residual > 0, "joint separated")
    return dict(bolt_N=preload_N + bolt_N_m * opening, clamp_N=residual)


def plate(width_m, thickness_m, hole_m, force_N):
    positive(width_m, thickness_m, hole_m, force_N)
    require(width_m > hole_m, "no net section")
    return dict(net_Pa=force_N / (thickness_m * (width_m - hole_m)),
                bearing_Pa=force_N / (thickness_m * hole_m))


def bearings(span_m, offset_m, force_N, capacity_A_N, capacity_B_N):
    positive(span_m, force_N, capacity_A_N, capacity_B_N)
    require(0 < offset_m < span_m, "load outside span")
    right = offset_m * force_N / span_m
    left = force_N - right
    peak = max(left, right)
    return dict(left_N=left, right_N=right, index_A=(capacity_A_N / peak)**3,
                index_B=(capacity_B_N / peak)**3)


def torsion(diameter_m, length_m, shear_Pa, torque_Nm):
    positive(diameter_m, length_m, shear_Pa)
    polar = math.pi * diameter_m**4 / 32
    return dict(twist_rad=torque_Nm * length_m / (shear_Pa * polar),
                surface_Pa=abs(torque_Nm) * diameter_m / (2 * polar))


def spur(pinion, wheel, module_mm, mate_module_mm, angle_deg):
    positive(module_mm)
    require(module_mm == mate_module_mm, "unmatched modules")
    require(0 < angle_deg < 90, "invalid pressure angle")
    require(all(type(z) is int and z > 0 for z in (pinion, wheel)), "invalid tooth count")
    pitch = pinion * module_mm
    cosine = math.cos(math.radians(angle_deg))
    return dict(pitch_mm=pitch, base_mm=pitch * cosine, base_pitch_mm=math.pi * module_mm * cosine,
                centers_mm=(pitch + wheel * module_mm) / 2)


def train(teeth, speed_rpm, torque_Nm, efficiencies):
    positive(speed_rpm, torque_Nm)
    require(len(teeth) == 4 and all(type(z) is int and z > 0 for z in teeth), "invalid tooth count")
    require(len(efficiencies) == 2 and all(0 < e <= 1 for e in efficiencies), "invalid efficiency")
    power_in = math.tau * speed_rpm * torque_Nm / 60
    power = power_in
    speeds = [speed_rpm]
    for driver, driven, efficiency in zip(teeth[::2], teeth[1::2], efficiencies):
        speeds.append(-speeds[-1] * driver / driven)
        power *= efficiency
    return dict(reduction=speed_rpm / speeds[-1], intermediate_rpm=speeds[1],
                output_rpm=speeds[-1], torque_Nm=power * 60 / (math.tau * speeds[-1]),
                input_W=power_in, output_W=power, loss_W=power_in - power)


def smallest_pair(min_pinion, max_pinion, max_wheel, ratio_num, ratio_den):
    require(all(type(n) is int and n > 0 for n in
                (min_pinion, max_pinion, max_wheel, ratio_num, ratio_den)), "invalid counts")
    require(max_pinion <= 1000 and max_wheel <= 1000, "search budget exceeded")
    pairs = ((p + w, p, w) for p in range(min_pinion, max_pinion + 1)
             for w in range(1, max_wheel + 1) if ratio_num * p == ratio_den * w)
    best = min(pairs, default=None)
    require(best is not None, "no feasible mesh")
    total, pinion, wheel = best
    return dict(total=total, pinion=pinion, wheel=wheel)


def fan(shutoff_Pa, fan_Pa_s2_m6, duct_Pa_s2_m6, efficiency):
    positive(shutoff_Pa, fan_Pa_s2_m6, duct_Pa_s2_m6)
    require(0 < efficiency <= 1, "invalid efficiency")
    low, high = 0, math.sqrt(shutoff_Pa / fan_Pa_s2_m6)
    for _ in range(60):
        q = (low + high) / 2
        if shutoff_Pa - fan_Pa_s2_m6 * q**2 > duct_Pa_s2_m6 * q**2:
            low = q
        else:
            high = q
    dp = duct_Pa_s2_m6 * q**2
    return dict(flow_m3_s=q, pressure_Pa=dp, electrical_W=dp * q / efficiency)


def pipe(rho_kg_m3, viscosity_Pa_s, diameter_m, length_m, velocity_m_s):
    positive(rho_kg_m3, viscosity_Pa_s, diameter_m, length_m, velocity_m_s)
    re = rho_kg_m3 * velocity_m_s * diameter_m / viscosity_Pa_s
    require(re < 2000, "outside laminar control")
    dynamic = rho_kg_m3 * velocity_m_s**2 / 2
    return dict(reynolds=re, flow_m3_s=velocity_m_s * math.pi * diameter_m**2 / 4,
                drop_Pa=64 / re * length_m / diameter_m * dynamic)


def conduction(hot_K, cold_K, area_m2, first_m, second_m, first_W_mK, second_W_mK):
    positive(hot_K, cold_K, area_m2, first_m, second_m, first_W_mK, second_W_mK)
    r1 = first_m / (first_W_mK * area_m2)
    r2 = second_m / (second_W_mK * area_m2)
    q = (hot_K - cold_K) / (r1 + r2)
    return dict(heat_W=q, interface_K=hot_K - q * r1)


def vibration(mass_kg, damping_Ns_m, spring_N_m, initial_m):
    positive(mass_kg, spring_N_m, initial_m, damping_Ns_m)
    require(damping_Ns_m**2 < 4 * mass_kg * spring_N_m, "outside underdamped control")
    # Explicit midpoint integration. Interpolate successive downward zero crossings.
    def accel(x, v):
        return -(damping_Ns_m * v + spring_N_m * x) / mass_kg

    dt = 1e-5
    x, v = initial_m, 0
    crossings = []
    for i in range(50_000):
        xm, vm = x + dt * v / 2, v + dt * accel(x, v) / 2
        old = x
        x, v = x + dt * vm, v + dt * accel(xm, vm)
        if old > 0 >= x:
            crossings.append((i + old / (old - x)) * dt)
            if len(crossings) == 2:
                period = crossings[1] - crossings[0]
                return dict(period_s=period, frequency_Hz=1 / period)
    raise ValueError("insufficient crossings in 0.5 s")


def beam(length_m, width_m, height_m, modulus_Pa, tip_N):
    positive(length_m, width_m, height_m, modulus_Pa, tip_N)
    require(length_m >= 15 * height_m, "outside slender beam control")
    ei = modulus_Pa * width_m * height_m**3 / 12

    def midpoint(n):
        dx = length_m / n
        return math.fsum((length_m - dx * (j + 0.5))**2 for j in range(n)) * tip_N * dx / ei

    a, b, c = (midpoint(n) for n in (8, 16, 32))
    return dict(tip_m=c + (c - b) / 3, convergence=(b - a) / (c - b),
                peak_Pa=6 * tip_N * length_m / (width_m * height_m**2))


def stage(length_m, alpha_per_K, change_K, lead_mm, turns):
    positive(length_m, lead_mm)
    drift = length_m * alpha_per_K * change_K
    travel = lead_mm * turns / 1000
    require(0 <= travel + drift <= length_m, "outside stage stroke")
    return dict(drift_um=drift * 1e6, position_m=travel + drift)


def motor(capacity_J_K, conductance_W_K, heat_W, ambient_K, elapsed_s):
    positive(capacity_J_K, conductance_W_K, ambient_K, elapsed_s, heat_W)
    h = elapsed_s / 2048
    require(h * conductance_W_K < capacity_J_K, "time step too large")
    temp = ambient_K
    for _ in range(2048):
        rate = (heat_W - (temp - ambient_K) * conductance_W_K) / capacity_J_K
        temp += h * rate * (1 - h * conductance_W_K / (2 * capacity_J_K))
    return dict(final_K=temp, rejected_W=conductance_W_K * (temp - ambient_K))


def residual(samples_s, predicted_K, observed_K):
    require(len(samples_s) == len(predicted_K) == len(observed_K) > 1, "unaligned samples")
    require(all(a < b for a, b in zip(samples_s, samples_s[1:])), "nonmonotonic clock")
    positive(*predicted_K, *observed_K)
    errors = [m - p for m, p in zip(observed_K, predicted_K)]
    return dict(bias_K=math.fsum(errors) / len(errors),
                rms_K=math.sqrt(math.fsum(e**2 for e in errors) / len(errors)))


def arm(first_m, second_m, base_deg, elbow_deg, joint_limit_deg):
    positive(first_m, second_m, joint_limit_deg)
    require(abs(elbow_deg) <= joint_limit_deg, "elbow limit exceeded")
    a = math.radians(base_deg)
    b = math.radians(elbow_deg) + a
    x = first_m * math.cos(a) + second_m * math.cos(b)
    y = first_m * math.sin(a) + second_m * math.sin(b)
    return dict(x_m=x, y_m=y, radius_m=math.hypot(x, y))


def contact(stiffness_N_m15, indentation_m):
    positive(stiffness_N_m15)
    compressed = max(indentation_m, 0)
    load = stiffness_N_m15 * compressed**1.5
    return dict(force_N=load, stored_J=0.4 * compressed * load)


METHODS = {f.__name__: f for f in (
    thread, bolt, joint, plate, bearings, torsion, spur, train, smallest_pair, fan, pipe,
    conduction, vibration, beam, stage, motor, residual, arm, contact,
)}


def forge_train(teeth, speed_rpm, torque_Nm, efficiencies):
    """PRT-0108. Translate the isolated case to the existing MEC-01 solver."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from ai_service.solvers.contracts import SolveContext
    from ai_service.solvers.mechanics import solve_gear_train

    eta = math.prod(efficiencies)
    stages = [dict(driver_teeth=a, driven_teeth=b, mesh_type="external")
              for a, b in zip(teeth[::2], teeth[1::2])]
    inputs = dict(input_speed=math.tau * speed_rpm / 60, input_torque=torque_Nm,
                  efficiency=eta, efficiency_basis="ideal" if eta == 1 else "assumed", stages=stages)
    out, quality, _ = solve_gear_train(inputs, SolveContext())
    require(quality.converged and not out["direction_reversed"], "solver disagreement")
    return dict(reduction=out["reduction_ratio"], output_rpm=out["output_speed"] * 60 / math.tau,
                torque_Nm=out["output_torque"], input_W=out["input_power"],
                output_W=out["output_power"], loss_W=out["power_loss"])


def finite(value):
    if isinstance(value, list):
        return all(map(finite, value))
    return type(value) in (int, float) and math.isfinite(value)


def compare(actual, expected, tolerance):
    require(actual.keys() == expected.keys(), "incomplete result")
    for key, target in expected.items():
        value = actual[key]
        if not finite(value) or not finite(target) or not math.isclose(
                value, target, rel_tol=tolerance, abs_tol=1e-12):
            raise AssertionError(f"{key}: observed {value}, expected {target}")


def evaluate(case, inputs, expected):
    require(all(map(finite, inputs.values())), "nonfinite or nonnumeric input")
    require(expected.keys() == case["units"].keys(), "unit declaration mismatch")
    actual = METHODS[case["method"]](**inputs)
    compare(actual, expected, case["tolerance"])
    result = {"actual": actual}
    if case["method"] == "train":
        wired = forge_train(**inputs)
        compare(wired, {k: expected[k] for k in wired}, case["tolerance"])
        result["prototype"] = wired
    return result


def execute(case):
    nominal = case["inputs"]
    start = perf_counter_ns()
    tracemalloc.start()
    try:
        result = evaluate(case, nominal, case["expected"])
        for variant in case.get("variants", []):
            outcome = evaluate(case, nominal | variant["change"], variant["expected"])
            result.setdefault("variants", {})[variant["name"]] = outcome
        try:
            evaluate(case, nominal | case["reject"], case["expected"])
        except ValueError as exc:
            require(str(exc) == case["negative"], f"unexpected rejection {exc}")
            result["rejection"] = str(exc)
        else:
            raise AssertionError(f"{case['id']} accepted invalid control")
        peak_bytes = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return dict(experiment=case["experiment"], status="pass", duration_ns=perf_counter_ns() - start,
                peak_bytes=peak_bytes, **result)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", nargs="?")
    parser.add_argument("--check", action="store_true", help="match stored results, ignoring timings")
    args = parser.parse_args()
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    if args.experiment:
        cases = [c for c in cases if c["experiment"] == args.experiment]
    require(cases and len({c["experiment"] for c in cases}) == len(cases), "unknown or repeated ID")
    record = dict(environment=dict(python=platform.python_version(), os=platform.system(),
                                   cpu=platform.machine()),
                  fixture_sha256=digest(FIXTURES), runner_sha256=digest(Path(__file__)),
                  solver_sha256=digest(ROOT / "ai_service/solvers/mechanics.py"),
                  results=[execute(case) for case in cases])
    if args.check:
        saved = json.loads((HERE / "receipts.json").read_text(encoding="utf-8"))
        if __package__:
            from .. import evidence
        else:
            sys.path.insert(0,str(HERE.parent))
            import evidence
        current=evidence.select()
        require(record["fixture_sha256"] == saved["fixture_sha256"],"stale receipt fixture")
        require(record["solver_sha256"]==current["hashes"]["ai_service/solvers/mechanics.py"],"stale receipt solver")
        require(record["runner_sha256"]==current["hashes"][evidence.reg.PREFIX+"/lab/run.py"],"stale receipt runner")
        indexed = {item["experiment"]: item for item in saved["results"]}
        if not args.experiment:
            require(len(saved["results"]) == len(indexed) == len(cases), "receipt count mismatch")
        for case, live in zip(cases, record["results"]):
            prior = indexed[case["experiment"]]
            require(prior["status"] == "pass" and prior["rejection"] == live["rejection"],
                    "receipt outcome mismatch")
            for key in ("actual", "prototype"):
                compare(prior.get(key, {}), live.get(key, {}), case["tolerance"])
            for name, variant in live.get("variants", {}).items():
                for key, values in variant.items():
                    compare(prior["variants"][name][key], values, case["tolerance"])
        print(f"Matched {len(cases)} experiment receipts")
    else:
        print(json.dumps(record, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
