"""Deterministic, pure-Python double-precision dense/banded linear algebra.

Small validated engineering systems (1D beam FE modal up to ~64 elements,
1D thermal FV up to thousands of nodes, DC MNA up to dozens of nodes) run with
zero third-party dependencies. Every solve exposes residual and conditioning
information; singular or non-SPD systems raise `SolverError` instead of returning
partial numbers.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from .errors import FailureCode, SolverError

Matrix = List[List[float]]
Vector = List[float]


@dataclass(frozen=True)
class LinearSolveInfo:
    iterations: int
    residual_inf: float
    condition_inf_estimate: Optional[float]
    method: str
    backward_error: Optional[float] = None


def _check_square(A: Sequence[Sequence[float]], name: str = "A") -> int:
    n = len(A)
    if n == 0:
        raise SolverError(FailureCode.INVALID_INPUT, f"{name} must be non-empty")
    for i, row in enumerate(A):
        if len(row) != n:
            raise SolverError(FailureCode.INVALID_INPUT, f"{name} row {i} has length {len(row)}, expected {n}")
        for v in row:
            if not math.isfinite(v):
                raise SolverError(FailureCode.INVALID_INPUT, f"{name} contains non-finite entry")
    return n


def matvec(A: Sequence[Sequence[float]], x: Sequence[float]) -> Vector:
    return [math.fsum(a * xi for a, xi in zip(row, x)) for row in A]


def residual_inf(A: Sequence[Sequence[float]], x: Sequence[float], b: Sequence[float]) -> float:
    ax = matvec(A, x)
    return max((abs(axi - bi) for axi, bi in zip(ax, b)), default=0.0)


def inf_norm(A: Sequence[Sequence[float]]) -> float:
    return max((math.fsum(abs(v) for v in row) for row in A), default=0.0)


def lu_factor(A: Sequence[Sequence[float]], *, rel_pivot_tol: float = 1e-14) -> Tuple[Matrix, List[int], float]:
    """Doolittle LU with partial pivoting. Returns (LU, perm, min_scaled_pivot_ratio).

    Singularity is judged relative to each column's largest entry at step k
    (scaled pivoting), avoiding the mixed-unit absolute-threshold bug where
    conductance [S] and dimensionless voltage stamps share one `1e-12` cutoff.
    """
    n = _check_square(A)
    lu = [list(map(float, row)) for row in A]
    perm = list(range(n))
    min_ratio = math.inf
    for k in range(n):
        piv = max(range(k, n), key=lambda r: abs(lu[r][k]))
        piv_abs = abs(lu[piv][k])
        col_scale = max(abs(lu[r][k]) for r in range(k, n))
        row_norm = max((abs(v) for v in lu[piv]), default=0.0)
        if col_scale == 0.0 or row_norm == 0.0:
            raise SolverError(
                FailureCode.SINGULAR_SYSTEM,
                f"Matrix is exactly singular at column {k}",
                details={"column": k},
            )
        # Relative pivot compared to the largest magnitude in the active row.
        ratio = piv_abs / row_norm
        min_ratio = min(min_ratio, ratio)
        if ratio <= rel_pivot_tol:
            raise SolverError(
                FailureCode.SINGULAR_SYSTEM,
                f"Matrix is numerically singular at step {k} (scaled pivot {ratio:.3e} <= {rel_pivot_tol:.1e})",
                details={"step": k, "scaled_pivot": ratio, "tolerance": rel_pivot_tol},
            )
        if piv != k:
            lu[k], lu[piv] = lu[piv], lu[k]
            perm[k], perm[piv] = perm[piv], perm[k]
        inv_diag = 1.0 / lu[k][k]
        for i in range(k + 1, n):
            factor = lu[i][k] * inv_diag
            lu[i][k] = factor
            if factor != 0.0:
                row_k = lu[k]
                row_i = lu[i]
                for j in range(k + 1, n):
                    row_i[j] -= factor * row_k[j]
    return lu, perm, min_ratio


def lu_solve_factored(lu: Sequence[Sequence[float]], perm: Sequence[int], b: Sequence[float]) -> Vector:
    n = len(lu)
    if len(b) != n:
        raise SolverError(FailureCode.INVALID_INPUT, "Right-hand side length mismatch")
    x = [float(b[perm[i]]) for i in range(n)]
    for i in range(1, n):
        x[i] -= math.fsum(lu[i][j] * x[j] for j in range(i))
    for i in range(n - 1, -1, -1):
        x[i] = (x[i] - math.fsum(lu[i][j] * x[j] for j in range(i + 1, n))) / lu[i][i]
    if not all(math.isfinite(v) for v in x):
        raise SolverError(FailureCode.NOT_CONVERGED, "Linear solve produced non-finite solution")
    return x


def lu_solve(
    A: Sequence[Sequence[float]],
    b: Sequence[float],
    *,
    estimate_condition: bool = True,
    rel_pivot_tol: float = 1e-14,
) -> Tuple[Vector, LinearSolveInfo]:
    n = _check_square(A)
    if len(b) != n:
        raise SolverError(FailureCode.INVALID_INPUT, "Right-hand side length mismatch")
    lu, perm, _ = lu_factor(A, rel_pivot_tol=rel_pivot_tol)
    x = lu_solve_factored(lu, perm, b)
    cond_est: Optional[float] = None
    if estimate_condition and n <= 256:
        # Hager-style exact inf-norm inverse bound via n column solves (deterministic, small n).
        norm_a = inf_norm(A)
        inv_norm = 0.0
        for j in range(n):
            e = [1.0 if i == j else 0.0 for i in range(n)]
            col = lu_solve_factored(lu, perm, e)
            inv_norm = max(inv_norm, math.fsum(abs(v) for v in col))
        cond_est = norm_a * inv_norm
        if math.isfinite(cond_est) and cond_est > 1.0 / rel_pivot_tol:
            raise SolverError(
                FailureCode.SINGULAR_SYSTEM,
                f"Matrix is ill-conditioned beyond invertibility (cond_inf ~ {cond_est:.3e})",
                details={"condition_inf_estimate": cond_est},
            )
    return x, LinearSolveInfo(1, residual_inf(A, x, b), cond_est, "partial_pivot_lu")


def cholesky_spd(A: Sequence[Sequence[float]]) -> Matrix:
    n = _check_square(A)
    L: Matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            if abs(A[i][j] - A[j][i]) > 1e-9 * max(1.0, abs(A[i][j]), abs(A[j][i])):
                raise SolverError(FailureCode.INVALID_INPUT, "Matrix must be symmetric for Cholesky")
            s = A[i][j] - math.fsum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                if s <= 0.0 or not math.isfinite(s):
                    raise SolverError(
                        FailureCode.SINGULAR_SYSTEM,
                        f"Matrix is not symmetric positive-definite at pivot {i} ({s:.3e})",
                    )
                L[i][i] = math.sqrt(s)
            else:
                L[i][j] = s / L[j][j]
    return L


def forward_solve_lower(L: Sequence[Sequence[float]], b: Sequence[float]) -> Vector:
    n = len(L)
    y = [0.0] * n
    for i in range(n):
        y[i] = (b[i] - math.fsum(L[i][j] * y[j] for j in range(i))) / L[i][i]
    return y


def backward_solve_upper_t(L: Sequence[Sequence[float]], y: Sequence[float]) -> Vector:
    n = len(L)
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (y[i] - math.fsum(L[j][i] * x[j] for j in range(i + 1, n))) / L[i][i]
    return x


def cholesky_solve(A: Sequence[Sequence[float]], b: Sequence[float]) -> Tuple[Vector, LinearSolveInfo]:
    L = cholesky_spd(A)
    x = backward_solve_upper_t(L, forward_solve_lower(L, b))
    return x, LinearSolveInfo(1, residual_inf(A, x, b), None, "cholesky_spd")


def jacobi_eigh(
    S: Sequence[Sequence[float]],
    *,
    rel_tol: float = 1e-14,
    max_sweeps: int = 100,
) -> Tuple[Vector, Matrix, LinearSolveInfo]:
    """Cyclic Jacobi eigensolver for a real symmetric matrix.

    Returns (eigenvalues ascending, eigenvectors as list of unit column vectors, info).
    """
    n = _check_square(S, "S")
    a = [list(map(float, row)) for row in S]
    for i in range(n):
        for j in range(i + 1, n):
            avg = 0.5 * (a[i][j] + a[j][i])
            a[i][j] = a[j][i] = avg
    v: Matrix = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    scale = max(1.0, math.sqrt(math.fsum(a[i][j] ** 2 for i in range(n) for j in range(n))))
    threshold = rel_tol * scale
    sweeps = 0
    converged = n <= 1
    for sweep in range(1, max_sweeps + 1):
        sweeps = sweep
        max_off = 0.0
        for p in range(n - 1):
            for q in range(p + 1, n):
                apq = a[p][q]
                max_off = max(max_off, abs(apq))
                if abs(apq) <= threshold * 0.1:
                    continue
                app, aqq = a[p][p], a[q][q]
                tau = (aqq - app) / (2.0 * apq)
                if tau >= 0.0:
                    t = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
                else:
                    t = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c
                a[p][p] = app - t * apq
                a[q][q] = aqq + t * apq
                a[p][q] = a[q][p] = 0.0
                for r in range(n):
                    if r != p and r != q:
                        arp, arq = a[r][p], a[r][q]
                        a[r][p] = a[p][r] = c * arp - s * arq
                        a[r][q] = a[q][r] = s * arp + c * arq
                    vrp, vrq = v[r][p], v[r][q]
                    v[r][p] = c * vrp - s * vrq
                    v[r][q] = s * vrp + c * vrq
        if max_off <= threshold:
            converged = True
            break
    if not converged:
        raise SolverError(FailureCode.NOT_CONVERGED, f"Jacobi eigensolver did not converge in {max_sweeps} sweeps")
    order = sorted(range(n), key=lambda i: a[i][i])
    eigvals = [a[i][i] for i in order]
    eigvecs: Matrix = [[v[r][i] for r in range(n)] for i in order]
    max_res = 0.0
    for lam, vec in zip(eigvals, eigvecs):
        sv = matvec(S, vec)
        max_res = max(max_res, max(abs(svi - lam * vi) for svi, vi in zip(sv, vec)))
    return eigvals, eigvecs, LinearSolveInfo(sweeps, max_res, None, "cyclic_jacobi_eigh")


def generalized_spd_eigh(
    K: Sequence[Sequence[float]],
    M: Sequence[Sequence[float]],
) -> Tuple[Vector, Matrix, LinearSolveInfo]:
    """Solve K x = lambda M x for symmetric K and SPD M.

    Reduces via M = L L^T to S = L^-1 K L^-T without forming explicit inverses.
    Eigenvectors are M-orthonormal: x_i^T M x_j = delta_ij.
    """
    n = _check_square(K, "K")
    if _check_square(M, "M") != n:
        raise SolverError(FailureCode.INVALID_INPUT, "K and M dimensions differ")
    L = cholesky_spd(M)
    # B = L^-1 K (column by column), then S = B L^-T -> compute S row by row: S[i,:]^T = L^-1 B[i,:]^T
    B: Matrix = [[0.0] * n for _ in range(n)]
    for j in range(n):
        col = forward_solve_lower(L, [K[i][j] for i in range(n)])
        for i in range(n):
            B[i][j] = col[i]
    S: Matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        row_solved = forward_solve_lower(L, B[i])
        for j in range(n):
            S[i][j] = row_solved[j]
    for i in range(n):
        for j in range(i + 1, n):
            avg = 0.5 * (S[i][j] + S[j][i])
            S[i][j] = S[j][i] = avg
    eigvals, y_vecs, info = jacobi_eigh(S)
    x_vecs: Matrix = []
    max_gen_res = 0.0
    for lam, y in zip(eigvals, y_vecs):
        x = backward_solve_upper_t(L, y)
        mx = matvec(M, x)
        mnorm = math.sqrt(math.fsum(xi * mxi for xi, mxi in zip(x, mx)))
        if mnorm <= 0.0 or not math.isfinite(mnorm):
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, "Failed to mass-normalize eigenvector")
        x = [xi / mnorm for xi in x]
        kx = matvec(K, x)
        mx = matvec(M, x)
        max_gen_res = max(max_gen_res, max(abs(kxi - lam * mxi) for kxi, mxi in zip(kx, mx)))
        x_vecs.append(x)
    return eigvals, x_vecs, LinearSolveInfo(info.iterations, max_gen_res, None, "cholesky_reduce+jacobi_eigh")


def thomas_solve(
    lower: Sequence[float],
    diag: Sequence[float],
    upper: Sequence[float],
    rhs: Sequence[float],
) -> Tuple[Vector, LinearSolveInfo]:
    """Solve a tridiagonal system of size n in O(n) with zero-pivot detection.

    `lower` has length n-1 (sub-diagonal a_i = A[i+1][i]), `diag` length n,
    `upper` length n-1 (super-diagonal c_i = A[i][i+1]), `rhs` length n.
    """
    n = len(diag)
    if n == 0 or len(rhs) != n or len(lower) != n - 1 or len(upper) != n - 1:
        raise SolverError(FailureCode.INVALID_INPUT, "Invalid tridiagonal system dimensions")
    d = list(map(float, diag))
    b = list(map(float, rhs))
    row_scale = [abs(d[i]) + (abs(lower[i - 1]) if i > 0 else 0.0) + (abs(upper[i]) if i < n - 1 else 0.0) for i in range(n)]
    for i in range(n):
        scale = max(row_scale[i], 1e-300)
        if abs(d[i]) <= 1e-14 * scale:
            raise SolverError(FailureCode.SINGULAR_SYSTEM, f"Zero/near-zero tridiagonal pivot at row {i}")
        if i < n - 1:
            w = lower[i] / d[i]
            d[i + 1] -= w * upper[i]
            b[i + 1] -= w * b[i]
    x = [0.0] * n
    x[-1] = b[-1] / d[-1]
    for i in range(n - 2, -1, -1):
        x[i] = (b[i] - upper[i] * x[i + 1]) / d[i]
    if not all(math.isfinite(v) for v in x):
        raise SolverError(FailureCode.NOT_CONVERGED, "Tridiagonal solve produced non-finite values")
    res = 0.0
    for i in range(n):
        # Use original diagonal for residual check (d was overwritten in elimination).
        ax = float(diag[i]) * x[i]
        if i > 0:
            ax += lower[i - 1] * x[i - 1]
        if i < n - 1:
            ax += upper[i] * x[i + 1]
        res = max(res, abs(ax - rhs[i]))
    return x, LinearSolveInfo(1, res, None, "thomas_tridiagonal")


def banded_cholesky_solve(
    lower_bands: Sequence[Sequence[float]],
    rhs: Sequence[float],
    *,
    equilibrate: bool = True,
) -> Tuple[Vector, LinearSolveInfo]:
    """Solve SPD banded A x = rhs in O(n * b^2) time and O(n * b) memory.

    `lower_bands[k][i] = A[i+k][i]` for `0 <= k <= b` and `0 <= i < n` (entries
    with `i + k >= n` are ignored and may be 0.0). When `equilibrate=True`
    (default), applies symmetric Jacobi scaling D = diag(1/sqrt(A_ii)) so the
    factored matrix has unit diagonal — critical for 4th-order beam operators
    whose [w, h*theta] diagonals differ by ~3/h^2.
    """
    n = len(rhs)
    if n == 0 or not lower_bands:
        raise SolverError(FailureCode.INVALID_INPUT, "Empty banded system")
    b = len(lower_bands) - 1
    for k, band in enumerate(lower_bands):
        if len(band) != n:
            raise SolverError(FailureCode.INVALID_INPUT, f"Band {k} has length {len(band)}, expected {n}")
        for v in band:
            if not math.isfinite(v):
                raise SolverError(FailureCode.INVALID_INPUT, f"Band {k} contains non-finite value")
    if not all(math.isfinite(v) for v in rhs):
        raise SolverError(FailureCode.INVALID_INPUT, "rhs contains non-finite value")

    diag0 = [float(lower_bands[0][i]) for i in range(n)]
    if any(d <= 0.0 for d in diag0):
        bad = next(i for i, d in enumerate(diag0) if d <= 0.0)
        raise SolverError(FailureCode.SINGULAR_SYSTEM, f"Non-positive diagonal at {bad}: matrix is not SPD")

    if equilibrate:
        scale = [1.0 / math.sqrt(d) for d in diag0]
    else:
        scale = [1.0] * n

    B = [[0.0] * n for _ in range(b + 1)]
    for k in range(b + 1):
        src = lower_bands[k]
        dst = B[k]
        for i in range(n - k):
            dst[i] = src[i] * scale[i] * scale[i + k]
    g = [rhs[i] * scale[i] for i in range(n)]

    L = [[0.0] * n for _ in range(b + 1)]
    L0, LB = L[0], L
    B0 = B[0]
    for j in range(n):
        kmax = b if b < j else j
        s = B0[j]
        for k in range(1, kmax + 1):
            v = LB[k][j - k]
            s -= v * v
        if s <= 1e-14 * B0[j] or s <= 0.0:
            raise SolverError(
                FailureCode.SINGULAR_SYSTEM,
                f"Banded Cholesky pivot {j} collapsed ({s:.3e} <= 0): matrix not SPD or unconstrained mode",
            )
        lj = math.sqrt(s)
        L0[j] = lj
        ktop = b if (n - 1 - j) >= b else (n - 1 - j)
        for k in range(1, ktop + 1):
            val = B[k][j]
            mtop = (b - k) if (b - k) < j else j
            for m in range(1, mtop + 1):
                val -= LB[k + m][j - m] * LB[m][j - m]
            LB[k][j] = val / lj

    # Forward: L y = g
    y = [0.0] * n
    for i in range(n):
        s = g[i]
        for k in range(1, (b if b < i else i) + 1):
            s -= LB[k][i - k] * y[i - k]
        y[i] = s / L0[i]
    # Backward: L^T z = y
    z = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = y[i]
        for k in range(1, (b if (n - 1 - i) >= b else (n - 1 - i)) + 1):
            s -= LB[k][i] * z[i + k]
        z[i] = s / L0[i]
    x = [scale[i] * z[i] for i in range(n)]
    if not all(math.isfinite(v) for v in x):
        raise SolverError(FailureCode.NOT_CONVERGED, "Banded Cholesky produced non-finite solution")

    # Exact banded residual in original (unscaled) units + componentwise backward error.
    res_inf = 0.0
    denom_inf = 0.0
    for i in range(n):
        ax = 0.0
        abs_ax = 0.0
        klo = i - b if i >= b else 0
        khi = i + b if (i + b) < n else (n - 1)
        for j in range(klo, khi + 1):
            aij = lower_bands[i - j][j] if j <= i else lower_bands[j - i][i]
            ax += aij * x[j]
            abs_ax += abs(aij) * abs(x[j])
        res_inf = max(res_inf, abs(ax - rhs[i]))
        denom_inf = max(denom_inf, abs_ax + abs(rhs[i]))
    backward = res_inf / denom_inf if denom_inf > 0.0 else 0.0
    return x, LinearSolveInfo(1, res_inf, None, f"banded_cholesky_b{b}_equilibrated" if equilibrate else f"banded_cholesky_b{b}", backward)
