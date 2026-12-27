"""Independent least-squares oracle for assignment 24.001.

Replicates native fixtures with scipy.optimize.least_squares
(pinned reference: scipy 4b9e859, scipy/optimize/_lsq/least_squares.py,
BSD-3-Clause; test oracle only, no code copied) and compares against
the C++ KinematicSolver measurements in
tests/test_assembly_constraint_diagnostics.cpp:

1. Coincident planar mate from z=0.3 m: both solvers converge to z=0
   with ~zero residual. The smooth-basis oracle Jacobian has ideal
   rank 3 at the solution (free DOF 3: Tx, Ty, Rz). The C++ mate's
   finite-difference Jacobian loses one row at the coincident aligned
   pose when the *first* body is the free one (measured rank 2, free
   DOF 4 in test_kinematic_solver_phase02), because its residual basis
   is recomputed from the perturbed normal. That is a pre-existing
   Mates.hpp artifact, documented as a defect in return.json; it does
   not affect the 24.001 diagnostics, which faithfully report the
   rank of the Jacobian they are given.

2. Contradictory slider distances 0 mm / 5 mm: the least-squares
   compromise is z=2.5 mm with 2.5 mm residual on each owner — exactly
   the C++ report (slider-0mm=0.002500 m, slider-5mm=0.002500 m).
   The C++ solver additionally restores the body to its last
   consistent pose (z=0), which no pure least-squares call does.

Rank rule identical to C++: sigma > max(M,N) * sigmaMax * 1e-12.

Run:  python3 scipy_comparison.py   (needs numpy + scipy)
Exits 0 when every oracle-side value matches the documented expectation
(the planar rank divergence is an expected, documented finding).
"""

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

FAILURES = []


def check(label, ok, detail):
    print(f"{'PASS' if ok else 'FAIL'}  {label}: {detail}")
    if not ok:
        FAILURES.append(label)


def rank_with_threshold(jacobian):
    sigmas = np.linalg.svd(jacobian, compute_uv=False)
    if sigmas.size == 0 or sigmas[0] == 0:
        return 0
    threshold = max(jacobian.shape) * sigmas[0] * 1e-12
    return int(np.sum(sigmas > threshold))


# --- Fixture 1: coincident planar mate, free second body ---------------------
def planar_residuals(x):
    t = x[:3]
    wnb = Rotation.from_rotvec(x[3:]).apply([0.0, 0.0, 1.0])
    # First body grounded at identity: wPA = 0, wNA = +Z, aligned target +Z.
    # Smooth fixed basis X/Y (the oracle-side idealisation).
    return np.array([t[2], wnb[0], wnb[1]])


sol = least_squares(planar_residuals, [0.0, 0.0, 0.3, 0.0, 0.0, 0.0],
                    jac="2-point", xtol=1e-12, ftol=1e-12, gtol=1e-12)
rank = rank_with_threshold(sol.jac)
print(f"planar: z={sol.x[2]:.3e} m, |residual|={np.linalg.norm(sol.fun):.3e}, "
      f"oracle rank={rank}, oracle free DOF={6 - rank}")
check("planar solution z=0 (matches C++)", abs(sol.x[2]) < 1e-9, f"z={sol.x[2]:.3e}")
check("planar residual ~0 (matches C++)", np.linalg.norm(sol.fun) < 1e-9,
      f"|r|={np.linalg.norm(sol.fun):.3e}")
check("planar oracle rank is the ideal 3", rank == 3, f"rank={rank}")
print("DIVERGENCE (documented): C++ planar-mate FD Jacobian rank at the "
      "coincident aligned pose measures 2 (free DOF 4) when the first body "
      "is free, vs oracle 3 — pre-existing Mates.hpp basis artifact, see "
      "return.json defects.")

# --- Fixture 2: contradictory distances 0 mm / 5 mm --------------------------
sol2 = least_squares(lambda z: np.array([z[0], z[0] - 0.005]), [0.0],
                     jac="2-point", xtol=1e-12, ftol=1e-12, gtol=1e-12)
print(f"distances: compromise z={sol2.x[0]:.6f} m, residuals="
      f"{sol2.fun[0]:.6f}, {sol2.fun[1]:.6f} m")
check("compromise at 2.5 mm", abs(sol2.x[0] - 0.0025) < 1e-9, f"z={sol2.x[0]:.6f}")
check("each owner residual 2.5 mm (matches C++ 0.002500/0.002500)",
      abs(abs(sol2.fun[0]) - 0.0025) < 1e-9 and abs(abs(sol2.fun[1]) - 0.0025) < 1e-9,
      f"r0={sol2.fun[0]:.6f} r5={sol2.fun[1]:.6f}")

print("RESULT:", "FAIL" if FAILURES else "PASS", f"({len(FAILURES)} failures)")
raise SystemExit(1 if FAILURES else 0)
