"""Order-independent, revision-aware assembly mass, inertia, bounds and BOM report."""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

from .bom_validation import EngineeringValueError, geometry_key, row_key, require
from .measurement_validation import measurement as check_measurement


def build_assembly_report(
    request: Any,
    measured_occurrences: Sequence[dict[str, Any]],
    measure_spec: Callable[[Any, float | None], dict[str, Any]],
    *,
    uses_exact: Callable[[Any], bool],
    world_frame: dict[str, Any],
    envelope: Callable[[tuple[np.ndarray, np.ndarray]], dict[str, Any]],
    merge_boxes: Callable[[Sequence[tuple[np.ndarray, np.ndarray]]], tuple[np.ndarray, np.ndarray]],
) -> dict[str, Any]:
    """Build all report views from the same occurrence measurements.

    Meshes are used for world-frame surface bounds. Mass/inertia use the
    per-spec exact B-Rep measurement when the exact builder supports it and the
    explicitly labelled mesh integration fallback otherwise. A missing
    material density remains unknown; it is never replaced with steel.
    """
    default_density = request.density_kg_m3
    overrides = {}
    for row in request.item_densities:
        require((row.index is None) != (row.label is None), "specify exactly one density target")
        target = row.index
        if target is None:
            matches = [i for i, occ in enumerate(measured_occurrences) if occ["item"].label == row.label]
            require(row.label and len(matches) == 1, "missing or ambiguous density label")
            target = matches[0]
        require(0 <= target < len(measured_occurrences) and target not in overrides,
                "unknown or duplicate density target")
        overrides[target] = row
    items: list[dict[str, Any]] = []
    volumes: list[float] = []
    known_masses: list[float] = []
    world_moments: list[list[float]] = [[], [], []]
    world_boxes: list[tuple[np.ndarray, np.ndarray]] = []
    inertia_contributions: list[tuple[float, np.ndarray, np.ndarray]] = []
    inertia_complete = True
    representations: set[str] = set()
    measurement_methods: set[str] = set()
    bom: dict[str, dict[str, Any]] = {}
    measurement_cache: dict[tuple[str, float | None, int], dict[str, Any]] = {}

    for index, occurrence in enumerate(measured_occurrences):
        item = occurrence["item"]
        mesh = occurrence["mesh"]
        transform = np.asarray(occurrence["transform"], dtype=float)
        local_lo, local_hi = occurrence["local_bounds"]
        world_lo, world_hi = occurrence["world_bounds"]
        label = item.label or f"item-{index}"
        world_boxes.append((world_lo, world_hi))

        override = overrides.get(index)
        material_id = (
            override.material_id if override and override.material_id is not None else item.material_id
        )
        material_grade = (
            override.material_grade if override and override.material_grade is not None else item.material_grade
        )
        if override is not None:
            density = override.density_kg_m3
        elif item.density_kg_m3 is not None:
            density = item.density_kg_m3
        elif material_id is not None or material_grade is not None:
            density = None
        else:
            density = default_density

        geometry_revision = geometry_key(item.spec.model_dump(mode="json"))
        row_id = row_key(geometry_revision, material_id, material_grade, density)

        try:
            # Pattern copies share one mesh within this request. A distinct
            # surface must earn its own validation even for an identical spec.
            measurement_key = (geometry_revision, density, id(mesh))
            if measurement_key not in measurement_cache:
                observation = measure_spec(item.spec, density)
                exact = uses_exact(item.spec)
                require(isinstance(observation, dict) and observation.get("exact") is exact,
                        "measurement does not match selected representation")
                check_measurement(observation, density, item.spec.model_dump(mode="json"),
                                  component_mesh=None if exact else mesh)
                measurement_cache[measurement_key] = observation
            measurement = measurement_cache[measurement_key]
        except EngineeringValueError as exc:
            raise EngineeringValueError(f"item {index} ({label}): {exc}") from exc
        except Exception as exc:
            # FastAPI HTTPException is passed through by the caller's exception
            # contract; arbitrary builder failures receive item context here.
            from fastapi import HTTPException

            if isinstance(exc, HTTPException):
                raise
            raise ValueError(f"item {index} ({label}) mass measurement failed: {exc}") from exc
        exact = measurement.get("geometry_representation") == "exact_brep"
        if exact:
            volume = float(measurement["volume_mm3"])
            center_local = np.asarray(measurement["center_of_mass_mm"], dtype=float)
            local_tensor = measurement.get("inertia_kg_m2")
            local_tensor = np.asarray(local_tensor, dtype=float).reshape(3, 3) if local_tensor is not None else None
        else:
            # Use the occurrence mesh directly so aggregation never inherits
            # the display measurement's rounded mm³ field (notably for 1,000
            # patterned washers). _measure_spec above validated it as a solid.
            mesh_properties = mesh.mass_properties
            volume = float(mesh_properties["volume"])
            center_local = np.asarray(mesh_properties["center_mass"], dtype=float)
            geometric_mm5 = np.asarray(mesh_properties["inertia"], dtype=float) / float(mesh.density)
            local_tensor = geometric_mm5 * density * 1e-15 if density is not None else None
        if not math.isfinite(volume) or volume <= 0:
            raise ValueError(f"item {index} ({label}) does not have positive finite volume")
        center_world = transform[:3, :3] @ center_local + transform[:3, 3]
        mass = volume * 1e-9 * density if density is not None else None
        volumes.append(volume)
        if mass is not None:
            known_masses.append(mass)
            for axis in range(3):
                world_moments[axis].append(mass * float(center_world[axis]))

        inertia_world = None
        if mass is not None and local_tensor is not None:
            rotation = transform[:3, :3]
            inertia_world = rotation @ local_tensor @ rotation.T
            inertia_contributions.append((mass, center_world, inertia_world))
        else:
            inertia_complete = False

        density_status = (
            "unknown" if density is None
            else "unverified_material" if material_id is not None or material_grade is not None
            else "assumption"
        )
        item_report = {
            "index": index,
            "occurrence_id": item.id or f"occurrence-{index}",
            "world_matrix": transform.tolist(),
            "label": label,
            "bom_row_id": row_id,
            "geometry_revision": geometry_revision,
            "material_id": material_id,
            "material_grade": material_grade,
            "volume_mm3": volume,
            "density_kg_m3": density,
            "density_status": density_status,
            "mass_kg": mass,
            "center_of_mass_mm": [float(value) for value in center_world],
            "world_bounds": envelope((world_lo, world_hi)),
            "bbox_size_mm": [float(world_hi[i] - world_lo[i]) for i in range(3)],
            "local_bounds": {
                "size_mm": [float(local_hi[i] - local_lo[i]) for i in range(3)],
            },
            "local_size_mm": [float(local_hi[i] - local_lo[i]) for i in range(3)],
            "placement": {
                "x": float(item.x), "y": float(item.y), "z": float(item.z),
                "rx": float(item.rx), "ry": float(item.ry), "rz": float(item.rz),
            },
            "pattern_index": (getattr(item, "_pattern_index", None) or {}).get("index"),
            "triangles": int(len(mesh.faces)),
            "geometry_representation": measurement.get("geometry_representation"),
            "measurement_method": measurement.get("measurement_method"),
            "inertia_kg_m2": inertia_world.tolist() if inertia_world is not None else None,
        }
        items.append(item_report)
        representations.add(str(measurement.get("geometry_representation", "unknown")))
        measurement_methods.add(str(measurement.get("measurement_method", "unknown")))

        row = bom.get(row_id)
        if row is None:
            row = bom[row_id] = {
                "row_id": row_id,
                "geometry_revision": geometry_revision,
                "label": label.split(" #")[0],
                "spec_kind": getattr(item.spec, "kind", "?"),
                "material_id": material_id,
                "material_grade": material_grade,
                "density_kg_m3": density,
                "density_status": density_status,
                "quantity": 0,
                "unit_volume_mm3": volume,
                "unit_mass_kg": mass,
                "item_indices": [],
                "item_labels": [],
                "_masses": [],
            }
        row["quantity"] += 1
        row["item_indices"].append(index)
        row["item_labels"].append(label)
        if mass is not None:
            row["_masses"].append(mass)

    for row in bom.values():
        known_total = math.fsum(row.pop("_masses"))
        row["known_total_mass_kg"] = known_total
        # Rows are keyed by density, so a row is uniformly known or unknown.
        row["total_mass_kg"] = known_total if row["density_kg_m3"] is not None else None

    total_volume = math.fsum(volumes)
    known_mass = math.fsum(known_masses)
    unknown_indices = [item["index"] for item in items if item["density_kg_m3"] is None]
    complete = not unknown_indices
    center_world = None
    system_inertia = None
    if complete and known_mass > 0:
        center_world = [math.fsum(world_moments[axis]) / known_mass for axis in range(3)]
        if inertia_complete:
            center_m = np.asarray(center_world, dtype=float) * 1e-3
            tensor = np.zeros((3, 3), dtype=float)
            identity = np.eye(3)
            for mass, item_center, central_tensor in inertia_contributions:
                radius = np.asarray(item_center, dtype=float) * 1e-3 - center_m
                tensor += central_tensor + mass * ((radius @ radius) * identity - np.outer(radius, radius))
            system_inertia = tensor.tolist()

    system_bounds = envelope(merge_boxes(world_boxes)) if world_boxes else None
    report = {
        "status": "success",
        "frame": dict(world_frame),
        "density_kg_m3": default_density,
        "geometry_representation": next(iter(representations)) if len(representations) == 1 else "mixed",
        "measurement_method": next(iter(measurement_methods)) if len(measurement_methods) == 1 else "mixed",
        "items": items,
        "bom": sorted(bom.values(), key=lambda row: row["row_id"]),
        "item_to_bom_row": {str(item["index"]): item["bom_row_id"] for item in items},
        "system": {
            "center_of_mass_mm": center_world,
            "inertia_kg_m2": system_inertia,
            "bounds": system_bounds,
            "bbox_min_mm": system_bounds["min_mm"] if system_bounds else None,
            "bbox_max_mm": system_bounds["max_mm"] if system_bounds else None,
            "bbox_size_mm": system_bounds["size_mm"] if system_bounds else None,
        },
        "total": {
            "count": len(items),
            "volume_mm3": total_volume,
            "mass_kg": known_mass if complete else None,
            "known_mass_kg": known_mass,
            "mass_complete": complete,
            "unknown_density_item_indices": unknown_indices,
            "note": "volumes summed without overlap correction — run /cad/assembly-clash for the full pairwise matrix",
        },
        "bounds_note": (
            "system.bounds is the envelope of every placed occurrence measured from its "
            "transformed vertices in the declared frame; local_size_mm on each item keeps "
            "the authored size of the source geometry"
        ),
    }
    return report
