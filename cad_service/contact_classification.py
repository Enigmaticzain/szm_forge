"""Placement-aware contact classification for assembly occurrences.

Ports the classification core of PR #85 (ab6bd780f, job 8.001) out of the
HTTP route into a standalone module so the same named occurrence pair can be
qualified after translation and rotation, with the exact (OpenCascade) and
mesh (manifold3d) responses computed and checked independently.

Contract of the returned report:
  * pair identity — stable occurrence IDs, labels and both 4x4 transforms;
  * representation — ``opencascade_brep`` (exact) or ``triangulated_solid``
    (tessellated fallback), named per response and as the report authority;
  * units — every length is millimetres, every volume cubic millimetres,
    declared in ``units`` and in the field names;
  * tolerance — the caller's linear classification tolerance is echoed as
    ``tolerance_mm`` and every approximate value is labelled ``approximate``.

Reuse (no source copied): OCCT ``BRepExtrema_DistShapeShape`` distance and
common-solid volume are reached through the CadQuery ``Shape.distance`` /
``Shape.intersect`` APIs (cadquery Apache-2.0, OCCT LGPL-2.1 — see
docs/engineering/REUSE.md); the mesh response uses manifold3d booleans and
``min_gap`` exactly as the live ``/cad/assembly-clash`` route does today.
The AABB broad phase follows the same per-axis prune as that route.

This module registers no routes: ``cad_service.main`` keeps the HTTP surface
and is imported lazily so the route can import this module without a cycle.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import trimesh

# --- report vocabulary ------------------------------------------------------
LENGTH_UNIT = "mm"
VOLUME_UNIT = "mm³"
REPRESENTATION_EXACT = "opencascade_brep"
REPRESENTATION_MESH = "triangulated_solid"
METHOD_EXACT = "occt_dist_shapecs_and_common_solids"
METHOD_MESH = "manifold3d_boolean_and_min_gap"

CLASSIFY_INTERSECTING = "intersecting"
CLASSIFY_TOUCHING = "touching"
CLASSIFY_SEPARATED = "separated"

# Classification limits mirrored from the #85 route contract.
MAX_TOLERANCE_MM = 1.0
MAX_SEARCH_LENGTH_MM = 500.0


class ClassificationInputError(ValueError):
    """Rejected classification input (mapped to HTTP 422 by the route)."""


@dataclass(frozen=True)
class PlacedOccurrence:
    """One occurrence already placed into world space (mm, row-major 4x4)."""

    occurrence_id: str
    label: str
    transform: np.ndarray
    mesh: "trimesh.Trimesh"
    exact_shape: Optional[Any] = None
    index: int = 0

    @property
    def bounds(self) -> Tuple[np.ndarray, np.ndarray]:
        lo, hi = self.mesh.bounds
        return np.asarray(lo, dtype=float), np.asarray(hi, dtype=float)

    def identity(self) -> Dict[str, Any]:
        return {
            "occurrence_id": self.occurrence_id,
            "label": self.label,
            "transform": np.asarray(self.transform, dtype=float).tolist(),
        }


def _validate_tolerance(tolerance_mm: float) -> float:
    try:
        tol = float(tolerance_mm)
    except (TypeError, ValueError) as exc:  # pragma: no cover - defensive
        raise ClassificationInputError("tolerance_mm must be a number") from exc
    if not math.isfinite(tol) or tol <= 0.0 or tol > MAX_TOLERANCE_MM:
        raise ClassificationInputError(
            f"tolerance_mm must be > 0 and <= {MAX_TOLERANCE_MM:g} mm, got {tolerance_mm!r}"
        )
    return tol


def _validate_search_length(search_length_mm: float) -> float:
    try:
        search = float(search_length_mm)
    except (TypeError, ValueError) as exc:  # pragma: no cover - defensive
        raise ClassificationInputError("search_length_mm must be a number") from exc
    if not math.isfinite(search) or search <= 0.0 or search > MAX_SEARCH_LENGTH_MM:
        raise ClassificationInputError(
            f"search_length_mm must be > 0 and <= {MAX_SEARCH_LENGTH_MM:g} mm, "
            f"got {search_length_mm!r}"
        )
    return search


def _volume_eps_mm3(tolerance_mm: float) -> float:
    """Minimum common volume (mm³) that counts as penetration.

    Same threshold the #85 route applied: ``max(1e-9, tol**3 * 1e-6)``.
    """
    return max(1e-9, tolerance_mm ** 3 * 1e-6)


# ---------------------------------------------------------------------------
# Placement — built on the real assembly specification in cad_service.main
# ---------------------------------------------------------------------------

def _placed_exact_shape(main: Any, item: Any) -> Any:
    """Exact world shape for one assembly item (ported from #85 ab6bd780f).

    Matches ``main._item_placement``: translate o Rz o Ry o Rx (degrees).
    Trimesh cylinders/tubes are centred about z=0 while the CadQuery
    extrusion constructors start at z=0, so those two primitives are aligned
    first.
    """
    shape = main._cq_build(item.spec).val()
    if isinstance(item.spec, (main.CylinderSpec, main.TubeSpec)):
        shape = shape.translate((0, 0, -float(item.spec.height) / 2.0))
    shape = shape.rotate((0, 0, 0), (1, 0, 0), float(item.rx))
    shape = shape.rotate((0, 0, 0), (0, 1, 0), float(item.ry))
    shape = shape.rotate((0, 0, 0), (0, 0, 1), float(item.rz))
    return shape.translate((float(item.x), float(item.y), float(item.z)))


def place_occurrences(
    spec: Any,
    *,
    ids: Optional[Sequence[str]] = None,
    exact: Optional[bool] = None,
) -> List[PlacedOccurrence]:
    """Expand, build and place every item of a real ``AssemblySpec``.

    ``ids`` overrides occurrence identity (stable project IDs); otherwise the
    item's own ``id`` attribute is used when the model carries one, falling
    back to ``occurrence-<index>``. ``exact`` forces the exact-shape attempt
    on/off; by default it follows the service kernel capability. If any item
    lacks an exact builder the whole check falls back to meshes, so one
    representation serves every pair (same rule as #85).
    """
    from cad_service import main  # lazy: avoids a cycle with the route hook

    if isinstance(spec, dict):
        spec = main.AssemblySpec.model_validate(spec)
    items = main._expand_items(spec)
    if ids is not None and len(ids) != len(items):
        raise ClassificationInputError(
            f"{len(ids)} occurrence IDs supplied for {len(items)} placed items"
        )

    exact_enabled = bool(main.STEP_CAPABLE) if exact is None else (
        bool(exact) and bool(main.STEP_CAPABLE)
    )

    placed: List[PlacedOccurrence] = []
    for idx, item in enumerate(items):
        transform = np.asarray(main._item_placement(item), dtype=float)
        mesh = main._build_mesh(item.spec)
        mesh.apply_transform(transform)
        occurrence_id = (
            str(ids[idx]) if ids is not None
            else (str(getattr(item, "id", "") or "") or f"occurrence-{idx}")
        )
        label = item.label or f"item-{idx}"
        exact_shape = None
        if exact_enabled:
            try:
                exact_shape = _placed_exact_shape(main, item)
            except Exception:  # noqa: BLE001 - unsupported exact builder
                exact_enabled = False
        placed.append(
            PlacedOccurrence(
                occurrence_id=occurrence_id,
                label=label,
                transform=transform,
                mesh=mesh,
                exact_shape=exact_shape,
                index=idx,
            )
        )

    if not exact_enabled:
        placed = [replace(occ, exact_shape=None) for occ in placed]
    return placed


def _exact_unavailable_reason(main: Any) -> str:
    if not main.STEP_CAPABLE:
        return str(
            getattr(
                main,
                "_KERNEL_DETAIL",
                "OpenCascade backend not active (cadquery/OCP unavailable)",
            )
        )
    return "exact shape was not built for every occurrence"


# ---------------------------------------------------------------------------
# The two independent responses
# ---------------------------------------------------------------------------

def _exact_response(left: PlacedOccurrence, right: PlacedOccurrence) -> Dict[str, Any]:
    """OCCT response: B-Rep minimum distance + common-solid volume (mm, mm³)."""
    a, b = left.exact_shape, right.exact_shape
    if a is None or b is None:
        from cad_service import main

        return {"available": False, "reason": _exact_unavailable_reason(main)}
    try:
        distance_mm = float(a.distance(b))
        common = a.intersect(b)
        volume_mm3 = 0.0
        if common is not None:
            for solid in common.Solids():
                volume_mm3 += max(0.0, float(solid.Volume()))
        return {
            "available": True,
            "representation": REPRESENTATION_EXACT,
            "method": METHOD_EXACT,
            "distance_mm": distance_mm,
            "overlap_volume_mm3": volume_mm3,
            "approximate": False,
        }
    except Exception as exc:  # noqa: BLE001 - disclose, never fabricate
        return {
            "available": False,
            "reason": f"{type(exc).__name__}: {exc}",
        }


def _mesh_response(
    left: PlacedOccurrence,
    right: PlacedOccurrence,
    *,
    search_length_mm: float,
) -> Dict[str, Any]:
    """Mesh response: manifold3d boolean volume + minimum gap (mm, mm³)."""
    from cad_service import main

    if not main._HAS_MANIFOLD:
        return {"available": False, "reason": "manifold3d not installed"}
    try:
        a = main._to_manifold(left.mesh)
        b = main._to_manifold(right.mesh)
        common = a ^ b
        volume_mm3 = 0.0 if common.is_empty() else max(0.0, float(common.volume()))
        if volume_mm3 > 0.0:
            distance_mm = 0.0
        else:
            distance_mm = float(a.min_gap(b, search_length_mm))
        return {
            "available": True,
            "representation": REPRESENTATION_MESH,
            "method": METHOD_MESH,
            "distance_mm": distance_mm,
            "overlap_volume_mm3": volume_mm3,
            "approximate": True,
        }
    except Exception as exc:  # noqa: BLE001 - disclose, never fabricate
        return {
            "available": False,
            "reason": f"{type(exc).__name__}: {exc}",
        }


def _state_of(response: Dict[str, Any], tolerance_mm: float) -> str:
    if not response.get("available"):
        return "indeterminate"
    if response["overlap_volume_mm3"] > _volume_eps_mm3(tolerance_mm):
        return CLASSIFY_INTERSECTING
    if response["distance_mm"] <= tolerance_mm:
        return CLASSIFY_TOUCHING
    return CLASSIFY_SEPARATED


# ---------------------------------------------------------------------------
# Pair and assembly classification
# ---------------------------------------------------------------------------

def _pruned(
    lo_i: np.ndarray,
    hi_i: np.ndarray,
    lo_j: np.ndarray,
    hi_j: np.ndarray,
    search_length_mm: float,
) -> bool:
    """AABB broad phase: drop pairs whose boxes are beyond the search length."""
    return bool(
        np.any(hi_i + search_length_mm < lo_j)
        or np.any(hi_j + search_length_mm < lo_i)
    )


def classify_pair(
    left: PlacedOccurrence,
    right: PlacedOccurrence,
    *,
    tolerance_mm: float = 0.01,
    search_length_mm: float = 25.0,
    revision: Optional[Any] = None,
) -> Optional[Dict[str, Any]]:
    """Classify one occurrence pair. ``None`` means the broad phase pruned it.

    Both responses are computed independently whenever their representation is
    available; the row's authority is the exact response, falling back to the
    mesh response (labelled approximate).
    """
    tol = _validate_tolerance(tolerance_mm)
    search = _validate_search_length(search_length_mm)

    lo_i, hi_i = left.bounds
    lo_j, hi_j = right.bounds
    if _pruned(lo_i, hi_i, lo_j, hi_j, search):
        return None

    exact = _exact_response(left, right)
    mesh = _mesh_response(left, right, search_length_mm=search)

    authority = exact if exact.get("available") else mesh
    if not authority.get("available"):
        raise ClassificationInputError(
            "no geometry response available: "
            f"exact: {exact.get('reason', 'n/a')}; mesh: {mesh.get('reason', 'n/a')}"
        )
    classification = _state_of(authority, tol)

    row: Dict[str, Any] = {
        "i": left.index,
        "j": right.index,
        "occurrence_id_i": left.occurrence_id,
        "occurrence_id_j": right.occurrence_id,
        "label_i": left.label,
        "label_j": right.label,
        "transform_i": np.asarray(left.transform, dtype=float).tolist(),
        "transform_j": np.asarray(right.transform, dtype=float).tolist(),
        "revision": revision,
        "classification": classification,
        "tolerance_mm": tol,
        "units": {"length": LENGTH_UNIT, "volume": VOLUME_UNIT},
        "geometry_representation": authority["representation"],
        "approximate": bool(authority["approximate"]),
        "distance_mm": authority["distance_mm"],
        "responses": {"exact": exact, "mesh": mesh},
    }
    if classification == CLASSIFY_INTERSECTING:
        row["overlap_volume_mm3"] = authority["overlap_volume_mm3"]
    elif classification == CLASSIFY_TOUCHING:
        row["distance_mm"] = authority["distance_mm"]
    else:
        row["clearance_mm"] = authority["distance_mm"]
        # Compat key the existing CadWorkbench UI renders for near contacts.
        row["min_gap_mm"] = authority["distance_mm"]
    return row


def _validate_mate_rules(
    mate_rules: Sequence[Sequence[str]],
    occurrence_ids: Sequence[str],
) -> List[frozenset]:
    known = set(occurrence_ids)
    allowed: List[frozenset] = []
    for rule in mate_rules:
        try:
            a, b = (str(rule[0]), str(rule[1]))
        except (TypeError, IndexError) as exc:
            raise ClassificationInputError(
                "mate rule must be a pair of occurrence IDs"
            ) from exc
        if a not in known or b not in known:
            raise ClassificationInputError(
                f"mate rule references an unknown occurrence ID: {a!r}, {b!r}"
            )
        if a == b:
            raise ClassificationInputError(
                "mate rule must reference two different occurrences"
            )
        allowed.append(frozenset((a, b)))
    return allowed


def classify_occurrences(
    occurrences: Sequence[PlacedOccurrence],
    *,
    tolerance_mm: float = 0.01,
    search_length_mm: float = 25.0,
    revision: Optional[Any] = None,
    document_id: Optional[str] = None,
    mate_rules: Sequence[Sequence[str]] = (),
) -> Dict[str, Any]:
    """Classify every pair of already-placed occurrences into a full report."""
    from cad_service import main  # lazy: avoids a cycle with the route hook

    tol = _validate_tolerance(tolerance_mm)
    search = _validate_search_length(search_length_mm)
    occurrences = list(occurrences)
    if len(occurrences) < 2:
        raise ClassificationInputError("an assembly needs at least two placed occurrences")

    allowed_mates = _validate_mate_rules(
        mate_rules, [occ.occurrence_id for occ in occurrences]
    )

    clashes: List[dict] = []
    contacts: List[dict] = []
    mate_exclusions: List[dict] = []
    clearances: List[dict] = []
    errors: List[dict] = []
    pairs_tested = 0

    for i, left in enumerate(occurrences):
        for j in range(i + 1, len(occurrences)):
            right = occurrences[j]
            try:
                row = classify_pair(
                    left,
                    right,
                    tolerance_mm=tol,
                    search_length_mm=search,
                    revision=revision,
                )
            except ClassificationInputError:
                raise
            except Exception as exc:  # noqa: BLE001 - per-pair failure stays visible
                errors.append({
                    "i": left.index,
                    "j": right.index,
                    "occurrence_id_i": left.occurrence_id,
                    "occurrence_id_j": right.occurrence_id,
                    "label_i": left.label,
                    "label_j": right.label,
                    "error": f"{type(exc).__name__}: {exc}",
                })
                continue
            if row is None:
                continue
            pairs_tested += 1
            state = row["classification"]
            if state == CLASSIFY_INTERSECTING:
                clashes.append(row)
            elif state == CLASSIFY_TOUCHING:
                pair_key = frozenset(
                    (row["occurrence_id_i"], row["occurrence_id_j"])
                )
                if pair_key in allowed_mates:
                    mate_exclusions.append({**row, "excluded_by_mate_rule": True})
                else:
                    contacts.append(row)
            else:
                clearances.append(row)

    # One representation serves the whole check (the #85 rule): exact only
    # when every occurrence carries an exact shape.
    exact_available = all(o.exact_shape is not None for o in occurrences)
    exact_used = exact_available

    return {
        "status": "success",
        "items": len(occurrences),
        "pairs_tested": pairs_tested,
        "clash_count": len(clashes),
        "clashes": clashes,
        "contacts": contacts,
        "mate_exclusions": mate_exclusions,
        "near_contacts": clearances,
        "errors": errors,
        "revision": revision,
        "document_id": document_id,
        "tolerance_mm": tol,
        "search_length_mm": search,
        "units": {"length": LENGTH_UNIT, "volume": VOLUME_UNIT},
        "geometry_representation": (
            REPRESENTATION_EXACT if exact_used else REPRESENTATION_MESH
        ),
        "responses_available": {
            "exact": exact_available,
            "mesh": True,
        },
        "exact_unavailable_reason": (
            None if exact_available else _exact_unavailable_reason(main)
        ),
        "note": (
            "exact OCCT B-Rep distance and common-solid volume in mm/mm³; "
            "mesh fallback labelled approximate"
            if exact_used
            else "mesh (triangulated) classification, approximate; "
            "overlap volume in mm³, distance/tolerance in mm"
        ),
    }


def classify_assembly(
    spec: Any,
    *,
    tolerance_mm: float = 0.01,
    search_length_mm: float = 25.0,
    revision: Optional[Any] = None,
    document_id: Optional[str] = None,
    ids: Optional[Sequence[str]] = None,
    mate_rules: Sequence[Sequence[str]] = (),
    exact: Optional[bool] = None,
) -> Dict[str, Any]:
    """Place a real ``AssemblySpec`` and classify every occurrence pair."""
    occurrences = place_occurrences(spec, ids=ids, exact=exact)
    return classify_occurrences(
        occurrences,
        tolerance_mm=tolerance_mm,
        search_length_mm=search_length_mm,
        revision=revision,
        document_id=document_id,
        mate_rules=mate_rules,
    )
