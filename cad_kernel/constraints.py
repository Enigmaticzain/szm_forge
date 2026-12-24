"""2D sketch constraint solver (Plan 02 work packages 4 and 5).

A small, deterministic Gauss-Newton solver over the sketch parameter vector.
It provides what the sketch UI needs to report honestly:

* converged geometry (or an explicit failure with the offending constraints),
* degrees of freedom remaining (under-constrained / fully constrained),
* redundant and conflicting constraint diagnosis (over-constrained).

The solver is *not* a general CAD constraint engine; the supported constraint
set is declared in :data:`SUPPORTED_CONSTRAINTS` and anything else raises
``ConstraintFailure`` instead of being silently ignored.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .errors import ConstraintFailure

SUPPORTED_CONSTRAINTS = (
    "fix",
    "coincidence",
    "horizontal",
    "vertical",
    "distance",
    "point_on_line",
    "parallel",
    "perpendicular",
    "angle",
    "equal",
    "radius",
    "equal_radius",
    "symmetric",
    "tangent",
    "concentric",
)

TOLERANCE = 1e-9
MAX_ITERATIONS = 100


@dataclass
class ConstraintEquation:
    """A scalar equation contributed by a sketch constraint."""

    constraint_id: str
    label: str
    evaluate: Callable[[Dict[str, float]], float]


@dataclass
class SolveResult:
    status: str  # "fully_constrained" | "under_constrained" | "over_constrained"
    converged: bool
    iterations: int
    max_residual: float
    dof: int
    parameters: Dict[str, float]
    residual_rank: int
    diagnostics: List[str] = field(default_factory=list)
    redundant_constraints: List[str] = field(default_factory=list)
    conflicting_constraints: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "converged": self.converged,
            "iterations": self.iterations,
            "max_residual": self.max_residual,
            "dof": self.dof,
            "residual_rank": self.residual_rank,
            "parameters": {k: round(v, 9) for k, v in self.parameters.items()},
            "diagnostics": self.diagnostics,
            "redundant_constraints": self.redundant_constraints,
            "conflicting_constraints": self.conflicting_constraints,
        }


# ---------------------------------------------------------------------------
# Geometry accessors shared with the sketch model
# ---------------------------------------------------------------------------


def _point(state: Dict[str, float], point_id: str, sketch: Any) -> Tuple[float, float]:
    key_x, key_y = sketch.point_keys(point_id)
    return state[key_x], state[key_y]


def _direction(state: Dict[str, float], entity_id: str, sketch: Any) -> Tuple[float, float, float]:
    entity = sketch.entity(entity_id)
    a = _point(state, entity.points[0], sketch)
    b = _point(state, entity.points[1], sketch)
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    return dx, dy, length


def _radius(state: Dict[str, float], entity: Any, sketch: Any) -> float:
    if entity.kind == "circle":
        return state[sketch.radius_key(entity.id)]
    # arc: radius stored as a parameter kept consistent with its centre
    return state[sketch.radius_key(entity.id)]


# ---------------------------------------------------------------------------
# Equation construction
# ---------------------------------------------------------------------------


def build_equations(sketch: Any) -> List[ConstraintEquation]:
    equations: List[ConstraintEquation] = []
    ids = set()
    for constraint in sketch.constraints:
        if not isinstance(constraint.id, str) or not constraint.id.strip() or constraint.id in ids:
            raise ConstraintFailure("constraint IDs must be unique, nonempty strings")
        ids.add(constraint.id)
        kind = constraint.kind
        if kind in ("distance", "radius", "angle"):
            value = constraint.value
            if (type(value) not in (int, float) or not math.isfinite(value)
                    or (kind == "distance" and value < 0) or (kind == "radius" and value <= 0)):
                raise ConstraintFailure(f"constraint {constraint.id}: invalid {kind} dimension")
        if kind not in SUPPORTED_CONSTRAINTS:
            raise ConstraintFailure(
                f"unsupported constraint '{kind}'",
                diagnostics=[f"supported: {', '.join(SUPPORTED_CONSTRAINTS)}"],
                context={"constraint": constraint.id},
            )
        equations.extend(_equations_for(constraint, sketch))
    return equations


def _equations_for(constraint: Any, sketch: Any) -> List[ConstraintEquation]:
    kind = constraint.kind
    refs = constraint.refs
    cid = constraint.id
    equations: List[ConstraintEquation] = []

    def add(label: str, fn: Callable[[Dict[str, float]], float]) -> None:
        equations.append(ConstraintEquation(cid, label, fn))

    if kind == "fix":
        point_id = refs[0]
        target = constraint.value if constraint.value is not None else None
        anchor = sketch.anchors.get(point_id)
        if anchor is None and target is None:
            raise ConstraintFailure(f"constraint {cid}: fix needs an anchor or a value")
        ax, ay = anchor if anchor is not None else (0.0, 0.0)
        add(f"{cid}:x", lambda s: _point(s, point_id, sketch)[0] - ax)
        add(f"{cid}:y", lambda s: _point(s, point_id, sketch)[1] - ay)

    elif kind == "coincidence":
        p, q = refs[0], refs[1]
        add(f"{cid}:x", lambda s: _point(s, p, sketch)[0] - _point(s, q, sketch)[0])
        add(f"{cid}:y", lambda s: _point(s, p, sketch)[1] - _point(s, q, sketch)[1])

    elif kind == "horizontal":
        line = sketch.entity(refs[0])
        add(cid, lambda s: _point(s, line.points[1], sketch)[1] - _point(s, line.points[0], sketch)[1])

    elif kind == "vertical":
        line = sketch.entity(refs[0])
        add(cid, lambda s: _point(s, line.points[1], sketch)[0] - _point(s, line.points[0], sketch)[0])

    elif kind == "distance":
        p, q = refs[0], refs[1]
        value = float(constraint.value or 0.0)
        add(cid, lambda s: math.hypot(
            _point(s, q, sketch)[0] - _point(s, p, sketch)[0],
            _point(s, q, sketch)[1] - _point(s, p, sketch)[1],
        ) - value)

    elif kind == "point_on_line":
        point_id, line_id = refs[0], refs[1]
        line = sketch.entity(line_id)

        def residual(state: Dict[str, float]) -> float:
            ax, ay = _point(state, line.points[0], sketch)
            bx, by = _point(state, line.points[1], sketch)
            px, py = _point(state, point_id, sketch)
            dx, dy = bx - ax, by - ay
            length = math.hypot(dx, dy)
            if length < 1e-12:
                return 0.0
            return ((px - ax) * dy - (py - ay) * dx) / length

        add(cid, residual)

    elif kind in ("parallel", "perpendicular"):
        first, second = refs[0], refs[1]

        def residual(state: Dict[str, float], first: str = first, second: str = second,
                     perpendicular: bool = kind == "perpendicular") -> float:
            ax, ay, la = _direction(state, first, sketch)
            bx, by, lb = _direction(state, second, sketch)
            if la < 1e-12 or lb < 1e-12:
                return 0.0
            if perpendicular:
                return (ax * bx + ay * by) / (la * lb)
            return (ax * by - ay * bx) / (la * lb)

        add(cid, residual)

    elif kind == "angle":
        first, second = refs[0], refs[1]
        target = math.radians(float(constraint.value or 0.0))

        def residual(state: Dict[str, float], target: float = target) -> float:
            ax, ay, _ = _direction(state, first, sketch)
            bx, by, _ = _direction(state, second, sketch)
            return math.atan2(ax * by - ay * bx, ax * bx + ay * by) - target

        add(cid, residual)

    elif kind == "equal":
        first, second = refs[0], refs[1]
        add(cid, lambda s: _direction(s, first, sketch)[2] - _direction(s, second, sketch)[2])

    elif kind == "radius":
        entity = sketch.entity(refs[0])
        value = float(constraint.value or 0.0)
        add(cid, lambda s: _radius(s, entity, sketch) - value)

    elif kind == "equal_radius":
        first = sketch.entity(refs[0])
        second = sketch.entity(refs[1])
        add(cid, lambda s: _radius(s, first, sketch) - _radius(s, second, sketch))

    elif kind == "concentric":
        first = sketch.entity(refs[0])
        second = sketch.entity(refs[1])
        add(f"{cid}:x", lambda s: _point(s, first.points[0], sketch)[0] - _point(s, second.points[0], sketch)[0])
        add(f"{cid}:y", lambda s: _point(s, first.points[0], sketch)[1] - _point(s, second.points[0], sketch)[1])

    elif kind == "symmetric":
        p, q, line_id = refs[0], refs[1], refs[2]
        line = sketch.entity(line_id)

        def midpoint_residual(state: Dict[str, float]) -> float:
            ax, ay = _point(state, line.points[0], sketch)
            bx, by = _point(state, line.points[1], sketch)
            px, py = _point(state, p, sketch)
            qx, qy = _point(state, q, sketch)
            mx, my = (px + qx) / 2.0, (py + qy) / 2.0
            dx, dy = bx - ax, by - ay
            length = math.hypot(dx, dy)
            if length < 1e-12:
                return 0.0
            return ((mx - ax) * dy - (my - ay) * dx) / length

        def perpendicular_residual(state: Dict[str, float]) -> float:
            ax, ay, la = _direction(state, line_id, sketch)
            px, py = _point(state, p, sketch)
            qx, qy = _point(state, q, sketch)
            length = math.hypot(qx - px, qy - py)
            if la < 1e-12 or length < 1e-12:
                return 0.0
            return ((qx - px) * ax + (qy - py) * ay) / (length * la)

        add(f"{cid}:mid", midpoint_residual)
        add(f"{cid}:perp", perpendicular_residual)

    elif kind == "tangent":
        line_id, round_id = refs[0], refs[1]
        line = sketch.entity(line_id)
        circle = sketch.entity(round_id)

        def tangent_residual(state: Dict[str, float]) -> float:
            ax, ay = _point(state, line.points[0], sketch)
            bx, by = _point(state, line.points[1], sketch)
            cx, cy = _point(state, circle.points[0], sketch)
            dx, dy = bx - ax, by - ay
            length = math.hypot(dx, dy)
            if length < 1e-12:
                return 0.0
            distance = abs((cx - ax) * dy - (cy - ay) * dx) / length
            return distance - _radius(state, circle, sketch)

        add(cid, tangent_residual)

    return equations


# ---------------------------------------------------------------------------
# Solver
# ---------------------------------------------------------------------------


def solve(sketch: Any, tolerance: float = 1e-9, max_iterations: int = MAX_ITERATIONS) -> SolveResult:
    """Solve the sketch constraint system and classify its DOF state."""

    equations = build_equations(sketch)
    names = sketch.free_parameter_names()
    if not names and not equations:
        raise ConstraintFailure("sketch has no free parameters")
    if not all(math.isfinite(value) for value in sketch.parameters.values()):
        raise ConstraintFailure("sketch contains nonfinite parameters")

    values = np.array([sketch.parameters[name] for name in names], dtype=float)
    if equations:
        positions = {name: index for index, name in enumerate(names)}

        def residual_vector(vector: np.ndarray) -> np.ndarray:
            state = dict(sketch.parameters)
            state.update({name: float(vector[positions[name]]) for name in names})
            residual = np.array([eq.evaluate(state) for eq in equations], dtype=float)
            if not np.isfinite(residual).all():
                raise ConstraintFailure("nonfinite sketch constraint residual")
            return residual
    else:
        def residual_vector(vector: np.ndarray) -> np.ndarray:
            return np.zeros(0, dtype=float)

    iterations = 0
    if equations and not names:
        # Anchors eliminate all unknowns, not the obligation to check residuals.
        max_residual = float(np.max(np.abs(residual_vector(values))))
        rank = 0
    elif equations:
        damping = 1e-6
        for iterations in range(1, max_iterations + 1):
            residual = residual_vector(values)
            if float(np.max(np.abs(residual))) <= tolerance:
                break
            jacobian = _numeric_jacobian(residual_vector, values, residual)
            jtj = jacobian.T @ jacobian
            jtr = jacobian.T @ residual
            try:
                step = np.linalg.solve(jtj + damping * np.eye(jtj.shape[0]), -jtr)
            except np.linalg.LinAlgError:
                step = -np.linalg.lstsq(jacobian, residual, rcond=None)[0]
            # backtracking line search keeps the Gauss-Newton step stable
            scale = 1.0
            base = float(residual @ residual)
            for _ in range(20):
                candidate = values + scale * step
                new_residual = residual_vector(candidate)
                if float(new_residual @ new_residual) < base or scale < 1e-3:
                    values = candidate
                    break
                scale *= 0.5
        final_residual = residual_vector(values)
        max_residual = float(np.max(np.abs(final_residual))) if final_residual.size else 0.0
        jacobian = _numeric_jacobian(residual_vector, values, final_residual)
        rank = int(np.linalg.matrix_rank(jacobian, tol=1e-8)) if jacobian.size else 0
    else:
        max_residual = 0.0
        rank = 0

    converged = max_residual <= tolerance
    dof = max(0, len(names) - rank)
    conflicting: List[str] = []
    diagnostics: List[str] = []

    if not converged:
        conflicting = _blame_constraints(equations, residual_vector(values), tolerance)
        diagnostics.append(
            f"constraint system did not converge (max residual {max_residual:.3e}); "
            f"conflicting constraints: {', '.join(conflicting) or 'unknown'}"
        )
    redundant = _duplicate_constraints(sketch.constraints)
    if redundant:
        diagnostics.append(f"duplicate constraints to review: {', '.join(redundant)}")

    if converged and dof == 0:
        status = "fully_constrained"
    elif converged and dof > 0:
        status = "under_constrained"
        diagnostics.append(f"{dof} degree(s) of freedom remain; sketch can still move")
    else:
        status = "over_constrained"

    # A least-squares compromise is diagnostic only. Keep the authored
    # geometry intact on failure, consistent with the editor's rollback.
    if converged:
        sketch.parameters.update({name: float(values[index]) for index, name in enumerate(names)})
    parameters = dict(sketch.parameters)

    return SolveResult(
        status=status,
        converged=converged,
        iterations=iterations,
        max_residual=max_residual,
        dof=dof,
        parameters=parameters,
        residual_rank=rank,
        diagnostics=diagnostics,
        redundant_constraints=redundant,
        conflicting_constraints=conflicting,
    )


def _numeric_jacobian(function: Callable[[np.ndarray], np.ndarray], values: np.ndarray,
                      base: Optional[np.ndarray] = None) -> np.ndarray:
    if base is None:
        base = function(values)
    jacobian = np.zeros((base.size, values.size), dtype=float)
    for index in range(values.size):
        step = 1e-7 * max(1.0, abs(values[index]))
        perturbed = values.copy()
        perturbed[index] += step
        jacobian[:, index] = (function(perturbed) - base) / step
    return jacobian


def _blame_constraints(equations: Sequence[ConstraintEquation], residual: np.ndarray,
                       tolerance: float) -> List[str]:
    offenders: List[str] = []
    for equation, value in zip(equations, residual):
        if abs(float(value)) > tolerance and equation.constraint_id not in offenders:
            offenders.append(equation.constraint_id)
    return offenders


def _duplicate_constraints(constraints: Sequence[Any]) -> List[str]:
    """Report later copies of an equation, without dropping its residual.

    Jacobian rank measures local freedom. Identical derivatives alone do not
    imply equal target dimensions, nor does a repeated ID prove redundancy.
    """
    symmetric = {"distance", "coincidence", "parallel", "perpendicular",
                 "equal", "equal_radius", "concentric", "symmetric"}
    seen = set()
    duplicates = []
    for constraint in constraints:
        refs = tuple(constraint.refs)
        if constraint.kind in symmetric:
            refs = (*sorted(refs[:2]), *refs[2:])
        value = constraint.value if constraint.kind in ("distance", "radius", "angle") else None
        key = constraint.kind, refs, value
        if key in seen:
            duplicates.append(constraint.id)
        seen.add(key)
    return duplicates
