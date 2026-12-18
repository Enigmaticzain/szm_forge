"""World-frame assembly report: bounds, mass properties and BOM.

This module is the single authority for ``POST /cad/assembly-report`` (and the
companion ``/cad/assembly-bounds`` measurement). It is kept free of FastAPI
route registration so the shared ``cad_service/main.py`` owner can wire it with
one exact diff; the mesh builders and the placement-expansion helper are
injected by the caller.

Frame and units
---------------
Every occurrence is measured in the **assembly world frame** (see
:mod:`cad_service.bounds`). ``local_size_mm`` / ``local_bounds`` always keep the
authored, *untransformed* size of the source geometry; ``world_bounds`` /
``system.bounds`` are measured after the placement transform. The two are
published side by side and labelled, so a dashboard cannot silently substitute
one for the other.

Rejection contract (F22)
------------------------
A non-finite placement (NaN or infinite translation/rotation) and a finite
placement whose transform or transformed coordinates overflow are refused with
``HTTPException(422)`` *before* the report is composed, before
``model_dump``/JSON serialization of the bad value and before any document
write. :class:`cad_service.bounds.NonFinitePlacementError` is the internal
signal; :func:`assembly_report_response` is the HTTP boundary that maps it.
"""

from __future__ import annotations

import math
import os
from typing import Any, Callable, Dict, List, Optional, Sequence

import numpy as np
from fastapi import HTTPException

from .bounds import (
    WORLD_FRAME,
    Bounds,
    NonFinitePlacementError,
    aabb_of_transformed_box,
    aabb_of_transformed_points,
    envelope,
    merge_boxes,
    placement_matrix,
)

#: Above this many transformed vertices the exact vertex scan falls back to the
#: transformed local box. The transformed box always contains the transformed
#: geometry, so the fallback is a conservative upper bound and never
#: under-reports an envelope.
_MAX_BOUNDS_VERTICES = int(os.environ.get("SZM_CAD_BOUNDS_MAX_VERTICES", 2_000_000))

#: Default assembly density (structural steel) when the request omits one.
DEFAULT_DENSITY_KG_M3 = 7850.0

#: Published decimals for local/world millimetre values.
MM_DECIMALS = 4


def _default_item_placement(item: Any) -> np.ndarray:
    """Canonical world placement of one assembly item (mm, deg)."""
    return placement_matrix(item.x, item.y, item.z, item.rx, item.ry, item.rz)


def _label(index: int, item: Any) -> str:
    return getattr(item, "label", None) or f"item-{index}"


def measure_occurrences(
    spec: Any,
    build_mesh: Callable[[Any], Any],
    expand_items: Callable[[Any], Sequence[Any]],
    *,
    include_vertices: bool = True,
    item_placement: Optional[Callable[[Any], np.ndarray]] = None,
) -> List[dict]:
    """Measure every expanded occurrence in the assembly world frame.

    For each placed copy the local mesh is built once, its local bounds are
    recorded *untransformed*, and its world bounds are measured from the
    vertices after the placement transform. Nothing is measured from the
    untransformed local box, which is what ignored rotation and translation.

    Raises :class:`NonFinitePlacementError` for a NaN/inf placement or for a
    finite placement that overflows during transformation.
    """
    placement_fn = item_placement or _default_item_placement
    try:
        items = list(expand_items(spec))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"assembly expansion failed: {type(exc).__name__}: {exc}") from exc

    measured: List[dict] = []
    vertex_budget = _MAX_BOUNDS_VERTICES
    for idx, it in enumerate(items):
        label = _label(idx, it)
        try:
            mesh = build_mesh(it.spec)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, f"item {idx} ({label}) failed: {exc}") from exc

        try:
            tf = placement_fn(it)
        except NonFinitePlacementError as exc:
            raise NonFinitePlacementError(f"item {idx} ({label}): {exc}") from exc

        local_lo, local_hi = (np.asarray(v, dtype=float).reshape(3) for v in mesh.bounds)
        vertex_count = int(len(mesh.vertices))
        use_vertices = include_vertices and vertex_count > 0 and vertex_count <= vertex_budget
        try:
            if use_vertices:
                world_lo, world_hi = aabb_of_transformed_points(mesh.vertices, tf)
                vertex_budget -= vertex_count
                method = "transformed_vertices"
            else:
                world_lo, world_hi = aabb_of_transformed_box(local_lo, local_hi, tf)
                method = "transformed_local_boxes"
        except NonFinitePlacementError as exc:
            raise NonFinitePlacementError(f"item {idx} ({label}): {exc}") from exc

        measured.append({
            "index": idx,
            "item": it,
            "mesh": mesh,
            "transform": tf,
            "local_bounds": (local_lo, local_hi),
            "world_bounds": (world_lo, world_hi),
            "measurement": method,
        })
    return measured


def _placement_view(item: Any) -> dict:
    """Authored placement of one occurrence, distinct from measured bounds."""
    pattern = getattr(item, "_pattern_index", None) or {}
    return {
        "x": float(item.x),
        "y": float(item.y),
        "z": float(item.z),
        "rx": float(item.rx),
        "ry": float(item.ry),
        "rz": float(item.rz),
        "pattern_index": pattern.get("index") if isinstance(pattern, dict) else None,
    }


def build_assembly_bounds(
    measured: Sequence[dict],
    *,
    world_frame: Dict[str, Any] = WORLD_FRAME,
    include_vertices: bool = True,
) -> dict:
    """World-frame envelope of the assembly and of each placed occurrence."""
    items: List[dict] = []
    boxes: List[Bounds] = []
    for occ in measured:
        it = occ["item"]
        world_lo, world_hi = occ["world_bounds"]
        local_lo, local_hi = occ["local_bounds"]
        boxes.append((world_lo, world_hi))
        items.append({
            "index": occ["index"],
            "label": _label(occ["index"], it),
            "placement": _placement_view(it),
            "world_bounds": envelope((world_lo, world_hi)),
            "local_size_mm": [round(float(local_hi[i] - local_lo[i]), MM_DECIMALS) for i in range(3)],
            "measurement": occ["measurement"],
            "triangles": int(len(occ["mesh"].faces)),
        })
    return {
        "status": "success",
        "frame": dict(world_frame),
        "measurement": "transformed_vertices" if include_vertices else "transformed_local_boxes",
        "items": items,
        "system": {"bounds": envelope(merge_boxes(boxes)) if boxes else None},
    }


def build_assembly_report(
    request: Any,
    measured: Sequence[dict],
    *,
    world_frame: Dict[str, Any] = WORLD_FRAME,
) -> dict:
    """Build the report views from one shared set of occurrence measurements.

    Meshes are used for world-frame surface bounds and for mass properties; the
    placement is applied once, to the centre of mass, so mass, bounds and BOM
    keep one transform authority.
    """
    default_density = getattr(request, "density_kg_m3", None) or DEFAULT_DENSITY_KG_M3
    overrides = getattr(request, "item_densities", None) or []
    by_index = {d.index: d for d in overrides if getattr(d, "index", None) is not None}
    by_label = {d.label: d for d in overrides if getattr(d, "label", None)}

    items_out: List[dict] = []
    world_boxes: List[Bounds] = []
    bom: Dict[str, dict] = {}
    total_volume = 0.0
    total_mass = 0.0
    com_acc = np.zeros(3)

    for occ in measured:
        idx = occ["index"]
        it = occ["item"]
        mesh = occ["mesh"]
        tf = occ["transform"]
        world_lo, world_hi = occ["world_bounds"]
        local_lo, local_hi = occ["local_bounds"]
        label = _label(idx, it)
        world_boxes.append((world_lo, world_hi))

        mp = mesh.mass_properties
        vol = float(mp["volume"])
        if not math.isfinite(vol) or vol <= 0:
            raise HTTPException(422, f"item {idx} ({label}) does not have a positive finite volume")
        com_local = np.asarray(mp["center_mass"], dtype=float)
        com = (tf[:3, :3] @ com_local) + tf[:3, 3]
        if not np.all(np.isfinite(com)):
            raise HTTPException(422, f"item {idx} ({label}) produced a non-finite centre of mass")

        override = by_label.get(it.label) if getattr(it, "label", None) else None
        if override is None:
            override = by_index.get(idx)
        item_density = float(override.density_kg_m3) if override is not None else float(default_density)
        if not math.isfinite(item_density) or item_density <= 0:
            raise HTTPException(422, f"item {idx} ({label}) density must be a positive finite kg/m^3 value")
        mass = vol * 1e-9 * item_density

        total_volume += vol
        total_mass += mass
        com_acc += mass * com

        items_out.append({
            "index": idx,
            "label": label,
            "volume_mm3": round(vol, 2),
            "density_kg_m3": item_density,
            "mass_kg": round(mass, 4),
            "center_of_mass_mm": [round(float(c), 2) for c in com],
            # world-frame envelope of this placed occurrence
            "world_bounds": envelope((world_lo, world_hi)),
            "bbox_size_mm": [round(float(world_hi[i] - world_lo[i]), 2) for i in range(3)],
            # authored, untransformed size of the source geometry
            "local_bounds": {
                "size_mm": [round(float(local_hi[i] - local_lo[i]), MM_DECIMALS) for i in range(3)],
            },
            "local_size_mm": [round(float(local_hi[i] - local_lo[i]), MM_DECIMALS) for i in range(3)],
            "placement": _placement_view(it),
            "pattern_index": _placement_view(it)["pattern_index"],
            "triangles": int(len(mesh.faces)),
        })

        # grouped BOM: identical specs collapse to one row with a quantity
        try:
            key = it.spec.model_dump_json()
        except Exception:  # noqa: BLE001
            key = label
        row = bom.get(key)
        if row is None:
            bom[key] = {
                "label": label.split(" #")[0],
                "spec_kind": getattr(it.spec, "kind", "?"),
                "quantity": 1,
                "unit_volume_mm3": round(vol, 2),
                "unit_mass_kg": round(mass, 4),
                "total_mass_kg": round(mass, 4),
            }
        else:
            row["quantity"] += 1
            row["total_mass_kg"] = round(row["unit_mass_kg"] * row["quantity"], 4)

    system_env = envelope(merge_boxes(world_boxes)) if world_boxes else None
    return {
        "status": "success",
        "frame": dict(world_frame),
        "density_kg_m3": getattr(request, "density_kg_m3", None),  # None = default (steel) applied
        "items": items_out,
        "bom": sorted(bom.values(), key=lambda r: -(r["total_mass_kg"] or 0)),
        "system": {
            "center_of_mass_mm": [round(float(c), 2) for c in (com_acc / total_mass)] if total_mass else None,
            "bounds": system_env,
            "bbox_min_mm": system_env["min_mm"] if system_env else None,
            "bbox_max_mm": system_env["max_mm"] if system_env else None,
            "bbox_size_mm": system_env["size_mm"] if system_env else None,
        },
        "total": {
            "count": len(items_out),
            "volume_mm3": round(total_volume, 2),
            "mass_kg": round(total_mass, 4) if total_mass else None,
            "note": "volumes summed without overlap correction — run /cad/assembly-clash for the full pairwise matrix",
        },
        "bounds_note": (
            "system.bounds is the envelope of every placed occurrence measured from its "
            "transformed vertices in the declared frame; local_size_mm on each item keeps "
            "the authored size of the source geometry"
        ),
    }


def assembly_report_response(
    request: Any,
    *,
    build_mesh: Callable[[Any], Any],
    expand_items: Callable[[Any], Sequence[Any]],
    include_vertices: bool = True,
    item_placement: Optional[Callable[[Any], np.ndarray]] = None,
) -> dict:
    """HTTP boundary for ``POST /cad/assembly-report``.

    Returns the report, or raises ``HTTPException(422)`` for a non-finite or
    overflowing placement before any value is serialized or written.
    """
    try:
        measured = measure_occurrences(
            request.spec,
            build_mesh,
            expand_items,
            include_vertices=include_vertices,
            item_placement=item_placement,
        )
    except NonFinitePlacementError as exc:
        raise HTTPException(422, str(exc)) from exc
    return build_assembly_report(request, measured)


def assembly_bounds_response(
    request: Any,
    *,
    build_mesh: Callable[[Any], Any],
    expand_items: Callable[[Any], Sequence[Any]],
    include_vertices: bool = True,
    item_placement: Optional[Callable[[Any], np.ndarray]] = None,
) -> dict:
    """HTTP boundary for ``POST /cad/assembly-bounds`` (measurement only)."""
    try:
        measured = measure_occurrences(
            request.spec,
            build_mesh,
            expand_items,
            include_vertices=include_vertices,
            item_placement=item_placement,
        )
    except NonFinitePlacementError as exc:
        raise HTTPException(422, str(exc)) from exc
    return build_assembly_bounds(measured, include_vertices=include_vertices)
