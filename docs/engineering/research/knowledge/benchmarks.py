"""Small owned analytical controls. A returned file can never supply executable code."""
from math import isclose, isfinite, sqrt

from .ledger import check

RULES = {
    "W03-01": (2, 0, "families", "wrong dimension rejected"),
    "W03-10": (10, 0.01, "GPa", "nonorthogonal basis rejected"),
    "W03-16": (18.87, 0.01, "g", "unknown correlation rejected"),
}


def quantity(item):
    name, unit = {"bearing": ("bore", "m"), "motor": ("rated_voltage", "V")}[item["family"]]
    check(item["id"] and name in item and set(item) <= {"id", "family", "label", name}, "family fields")
    check(isinstance(item[name], (tuple, list)) and len(item[name]) == 2, "tagged pair")
    value, tag = item[name]
    check(tag == unit and type(value) in (int, float) and isfinite(value) and value > 0, "quantity")
    return value


def compliance_modulus(a, b):
    # Direction cosines of the two local basis vectors in the plane. Plane stress,
    # E in GPa, engineering shear. G12=5 GPa, nu12=0.3 for oblique test only.
    near = lambda x, y: isclose(x, y, rel_tol=0, abs_tol=1e-12)
    x, y = a
    u, v = b
    check(near(x*x+y*y, 1) and near(u*u+v*v, 1) and near(x*u+y*v, 0)
          and near(x*v-y*u, 1), "proper orthonormal material frame")
    return 1 / (x**4/120 + u**4/10 + x*x*u*u*(1/5 - 2*0.3/120))


def mass_sd(rho):
    check(type(rho) in (int, float) and -1 <= rho <= 1, "explicit correlation")
    # First order. Values in cm^3, g/cm^3 and g. No second order bias correction.
    a, b = 8*2, 100*0.1
    return sqrt(a*a + b*b + 2*rho*a*b)


def reference(key):
    if key == "W03-01":
        bearing = dict(id="B", family="bearing", bore=(0.02, "m"))
        motor = dict(id="M", family="motor", rated_voltage=(24, "V"), label="drive")
        x = len({p["family"] for p in (bearing, motor) if quantity(p) > 0})
        reject = lambda: quantity(dict(bearing, bore=(24, "V")))
    elif key == "W03-10":
        x = compliance_modulus((0, 1), (-1, 0))
        reject = lambda: compliance_modulus((0, 1), (-0.8, 0.6))
    elif key == "W03-16":
        x = mass_sd(0)
        check((mass_sd(-1), mass_sd(1)) == (6, 26), "correlation limits")
        reject = lambda: mass_sd(None)
    else:
        raise ValueError("manual independent comparison required")
    try:
        reject()
    except ValueError:
        return x
    raise ValueError("control accepted")


def compare(key, result):
    check(set(result) == {"observed", "method", "unit", "control"}, "benchmark fields")
    check(all(isinstance(result[k], str) and result[k].strip() for k in ("method", "unit", "control")),
          "benchmark scope")
    x = result["observed"]
    if key not in RULES:
        check((isinstance(x, str) and x.strip()) or (type(x) in (int, float) and isfinite(x)),
              "manual observation")
        return {"mode": "manual", "automatic_agreement": False}
    nominal, tol, unit, control = RULES[key]
    expected = reference(key)
    check(abs(expected - nominal) <= tol, "analytical reference mismatch")
    check(type(x) in (float, int) and isfinite(x) and abs(x - nominal) <= tol
          and result["unit"] == unit and result["control"] == control, "benchmark disagreement")
    return dict(mode="analytical", automatic_agreement=True, reference=expected, tolerance=tol,
                unit=unit, control=control, observed=x)
