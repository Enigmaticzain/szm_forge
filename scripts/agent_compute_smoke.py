"""Synthetic numerical sanity check; no network, secrets or third-party dependencies."""
import json
import math
import platform

# Simply supported beam, center load: closed-form elastic deflection.
load_n, length_m, modulus_pa = 1000.0, 2.0, 200e9
width_m, height_m = 0.05, 0.1
inertia_m4 = width_m * height_m ** 3 / 12.0
deflection_m = load_n * length_m ** 3 / (48.0 * modulus_pa * inertia_m4)
expected_m = 0.0002
if not math.isclose(deflection_m, expected_m, rel_tol=1e-12):
    raise RuntimeError("Numerical smoke test failed")
print(json.dumps({"status": "PASS", "python": platform.python_version(),
                  "deflection_m": deflection_m, "expected_m": expected_m}))
