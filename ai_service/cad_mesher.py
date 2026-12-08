"""CAD B-Rep to volumetric Tet4 meshing with real Gmsh.

This module is the bridge between the CAD data model and the structural
solvers.  It uses the genuine Gmsh/OpenCASCADE libraries (the ``gmsh`` Python
package ships ``libgmsh`` and the OCC kernel); nothing here is a synthetic
mesh generator.

The produced dictionary is the same contract consumed by
``calculix_fea.validate_static_model`` and by the C++
``SZM::FEA::LinearStaticSolver``:

    {
      "nodes": [[x, y, z], ...],                    # metres, 0-based indices
      "elements": [[n0, n1, n2, n3], ...],          # C3D4 / Tet4 connectivity
      "boundary_conditions": [{"node_id": n, "dofs": [1, 2, 3]}, ...],
      "loads": [{"node_id": n, "force_n": [fx, fy, fz]}, ...],
      "metadata": {...}                             # provenance, units, quality
    }

Face selection is explicit: the caller names the faces that are clamped and
the faces that carry the load.  The default is the two end caps perpendicular
to X, which is what a cantilever part looks like after import.  Loads are
distributed to the nodes of the loaded face with tributary-area weights of the
surface triangles (consistent lumping of a uniform traction), not by dividing
the force equally among nodes.
"""

from __future__ import annotations

import math
import os
import signal
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Sequence

MAX_ELEMENTS = 400_000
MAX_NODES = 400_000
REQUIRED_DIMENSION = 3
TET4_NODE_COUNT = 4
GMSH_TRIANGLE = 2
GMSH_TETRAHEDRON = 4

try:  # optional, but present in the validated environment
    import gmsh as _gmsh
except Exception:  # pragma: no cover - import-time environment failure
    _gmsh = None


class MeshingUnavailable(RuntimeError):
    """Gmsh/OpenCASCADE is not importable in this environment."""


class MeshingError(RuntimeError):
    """The CAD shape could not be meshed into a valid Tet4 volume."""


def gmsh_available() -> bool:
    return _gmsh is not None


def _require_gmsh():
    if _gmsh is None:  # pragma: no cover - environment dependent
        raise MeshingUnavailable(
            "Gmsh is not available. Install the 'gmsh' wheel (it bundles "
            "libgmsh and the OpenCASCADE kernel) to mesh CAD geometry."
        )
    return _gmsh


@dataclass(frozen=True)
class MeshSettings:
    """Discretisation controls in SI units (metres)."""

    max_element_size_m: float
    min_element_size_m: float | None = None
    element_order: int = 1  # only first-order C3D4/Tet4 is supported by the solvers
    optimize: bool = True

    def __post_init__(self) -> None:
        if not math.isfinite(self.max_element_size_m) or self.max_element_size_m <= 0.0:
            raise MeshingError("max_element_size_m must be a positive finite length [m]")
        if self.min_element_size_m is not None:
            if (not math.isfinite(self.min_element_size_m)
                    or self.min_element_size_m <= 0.0
                    or self.min_element_size_m > self.max_element_size_m):
                raise MeshingError("min_element_size_m must be positive and <= max_element_size_m")
        if self.element_order != 1:
            raise MeshingError(
                "only first-order Tet4 meshes are supported; the validated solvers "
                "reject C3D10/Tet10 rather than silently downgrading them"
            )


@dataclass(frozen=True)
class FaceSelector:
    """Pick surfaces by their normal axis and side (or by explicit tags)."""

    axis: str = "x"
    side: str = "min"
    explicit_tags: tuple[int, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.axis not in ("x", "y", "z"):
            raise MeshingError("face axis must be one of x, y, z")
        if self.side not in ("min", "max"):
            raise MeshingError("face side must be 'min' or 'max'")


@dataclass(frozen=True)
class MaterialAssignment:
    youngs_modulus_pa: float
    poissons_ratio: float
    density_kg_m3: float
    yield_strength_pa: float

    def __post_init__(self) -> None:
        for name, value in (
            ("youngs_modulus_pa", self.youngs_modulus_pa),
            ("density_kg_m3", self.density_kg_m3),
            ("yield_strength_pa", self.yield_strength_pa),
        ):
            if not math.isfinite(value) or value <= 0.0:
                raise MeshingError(f"{name} must be positive and finite")
        if not (math.isfinite(self.poissons_ratio) and -1.0 < self.poissons_ratio < 0.5):
            raise MeshingError("poissons_ratio must satisfy -1 < nu < 0.5")


def _face_centres(tags: Iterable[int]) -> list[tuple[int, tuple[float, ...]]]:
    gmsh = _require_gmsh()
    centres: list[tuple[int, tuple[float, ...]]] = []
    for tag in tags:
        box = gmsh.model.getBoundingBox(2, tag)  # xmin, ymin, zmin, xmax, ymax, zmax
        centre = tuple((box[i] + box[i + 3]) * 0.5 for i in range(3))
        centres.append((tag, centre))
    return centres


def _select_faces(selector: FaceSelector, surface_tags: Sequence[int]) -> list[int]:
    """Resolve a FaceSelector to surface tags of the imported/build B-Rep."""
    if selector.explicit_tags:
        missing = [t for t in selector.explicit_tags if t not in surface_tags]
        if missing:
            raise MeshingError(f"explicit face tags not present in the shape: {missing}")
        return list(selector.explicit_tags)

    axis_index = "xyz".index(selector.axis)
    centres = _face_centres(surface_tags)
    values = [centre[axis_index] for _, centre in centres]
    if not values:
        raise MeshingError("the CAD shape exposes no surfaces to select")
    target = min(values) if selector.side == "min" else max(values)
    # A face is "at the extreme" when its centre lies on the extreme plane.
    span = max(values) - min(values)
    tolerance = max(1e-9, span * 1e-6)
    selected = [tag for tag, centre in centres if abs(centre[axis_index] - target) <= tolerance]
    if not selected:
        raise MeshingError(f"no face found at {selector.axis}_{selector.side}")
    return selected


def _triangle_area(a, b, c) -> float:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    cx = uy * vz - uz * vy
    cy = uz * vx - ux * vz
    cz = ux * vy - uy * vx
    return 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)


def _tet_volume(p0, p1, p2, p3) -> float:
    ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    cx, cy, cz = p3[0] - p0[0], p3[1] - p0[1], p3[2] - p0[2]
    det = ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return det / 6.0


_GMSH_LOCK = threading.Lock()


def _initialize(gmsh) -> None:
    """Initialise Gmsh, tolerating worker-thread callers.

    ``gmsh.initialize`` installs a SIGINT handler with ``signal.signal``, which
    Python only permits on the main thread. HTTP endpoints are executed on a
    worker thread, so the handler installation is suppressed for that call.
    """
    if threading.current_thread() is not threading.main_thread():
        original = signal.signal
        signal.signal = lambda *args, **kwargs: None  # type: ignore[assignment]
        try:
            gmsh.initialize([], readConfigFiles=False)
        finally:
            signal.signal = original  # type: ignore[assignment]
    else:
        gmsh.initialize([], readConfigFiles=False)


@contextmanager
def _gmsh_session():
    """Serialise access to the process-global Gmsh state."""
    gmsh = _require_gmsh()
    _GMSH_LOCK.acquire()
    try:
        _initialize(gmsh)
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("General.Verbosity", 1)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 1)
        gmsh.option.setNumber("Mesh.ElementOrder", 1)
        gmsh.model.add("szm_part")
        yield gmsh
    finally:
        try:
            gmsh.finalize()
        finally:
            _GMSH_LOCK.release()


def mesh_box(
    length_m: float,
    width_m: float,
    height_m: float,
    settings: MeshSettings,
    material: MaterialAssignment,
    *,
    fixed_face: FaceSelector = FaceSelector("x", "min"),
    loaded_face: FaceSelector = FaceSelector("x", "max"),
    total_force_n: tuple[float, float, float] = (0.0, 0.0, -1.0),
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
    write_msh_path: str | None = None,
) -> dict[str, Any]:
    """Mesh a parametric prism (the CAD kernel's exact box B-Rep)."""
    for name, value in (("length_m", length_m), ("width_m", width_m), ("height_m", height_m)):
        if not math.isfinite(value) or value <= 0.0:
            raise MeshingError(f"{name} must be positive and finite [m]")

    def build(gmsh):
        return [gmsh.model.occ.addBox(origin[0], origin[1], origin[2], length_m, width_m, height_m)]

    return _mesh_volume(
        build, settings, material,
        fixed_face=fixed_face, loaded_face=loaded_face, total_force_n=total_force_n,
        write_msh_path=write_msh_path, source={"kind": "parametric_box",
                                               "dims_m": [length_m, width_m, height_m]},
    )


def mesh_step(
    step_path: str,
    settings: MeshSettings,
    material: MaterialAssignment,
    *,
    fixed_face: FaceSelector = FaceSelector("x", "min"),
    loaded_face: FaceSelector = FaceSelector("x", "max"),
    total_force_n: tuple[float, float, float] = (0.0, 0.0, -1.0),
    write_msh_path: str | None = None,
) -> dict[str, Any]:
    """Mesh a STEP file through the OpenCASCADE B-Rep importer."""
    if not os.path.isfile(step_path):
        raise MeshingError(f"STEP file not found: {step_path}")

    def build(gmsh):
        # importShapes preserves the exact B-Rep faces; no tessellation happens
        # until the volumetric mesher runs.
        imported = gmsh.model.occ.importShapes(step_path)
        return [tag for dim, tag in imported if dim == 3]

    return _mesh_volume(
        build, settings, material,
        fixed_face=fixed_face, loaded_face=loaded_face, total_force_n=total_force_n,
        write_msh_path=write_msh_path,
        source={"kind": "step_brep", "path": os.path.abspath(step_path)},
    )


def _mesh_volume(
    build: Callable[[Any], list[int]],
    settings: MeshSettings,
    material: MaterialAssignment,
    *,
    fixed_face: FaceSelector,
    loaded_face: FaceSelector,
    total_force_n: tuple[float, float, float],
    write_msh_path: str | None,
    source: dict[str, Any],
) -> dict[str, Any]:
    for name, value in zip(("fx", "fy", "fz"), total_force_n):
        if not math.isfinite(value):
            raise MeshingError(f"total_force_n.{name} must be finite")

    with _gmsh_session() as gmsh:
        volumes = build(gmsh)
        gmsh.model.occ.synchronize()
        surfaces = [tag for _, tag in gmsh.model.getEntities(2)]
        solid_tags = [tag for _, tag in gmsh.model.getEntities(3)]
        if not solid_tags:
            raise MeshingError("the CAD operation produced no solid volume")
        volumes = [tag for tag in volumes if tag in solid_tags] or solid_tags

        gmsh.model.addPhysicalGroup(3, volumes, name="SOLID")
        gmsh.option.setNumber("Mesh.MeshSizeMax", settings.max_element_size_m)
        if settings.min_element_size_m is not None:
            gmsh.option.setNumber("Mesh.MeshSizeMin", settings.min_element_size_m)
        gmsh.model.mesh.generate(3)
        if settings.optimize:
            try:
                gmsh.model.mesh.optimize("Netgen")
            except Exception:
                # Optimisation is an improvement, not a validity requirement.
                pass

        node_tags, coords, _ = gmsh.model.mesh.getNodes()
        node_index = {int(tag): i for i, tag in enumerate(node_tags)}
        nodes = [[float(coords[3 * i]), float(coords[3 * i + 1]), float(coords[3 * i + 2])]
                 for i in range(len(node_tags))]
        if len(nodes) > MAX_NODES:
            raise MeshingError(f"mesh has {len(nodes)} nodes (limit {MAX_NODES})")

        element_types, _, element_nodes = gmsh.model.mesh.getElements(3)
        elements: list[list[int]] = []
        for etype, block in zip(element_types, element_nodes):
            if int(etype) != GMSH_TETRAHEDRON:
                raise MeshingError(
                    f"volume mesh contains element type {etype}; expected C3D4/Tet4 only"
                )
            block = [int(v) for v in block]
            for i in range(0, len(block), TET4_NODE_COUNT):
                tags = block[i:i + TET4_NODE_COUNT]
                try:
                    elements.append([node_index[t] for t in tags])
                except KeyError as exc:  # pragma: no cover - Gmsh consistency
                    raise MeshingError(f"tetrahedron references unknown node {exc}") from exc
        if not elements:
            raise MeshingError("Gmsh produced no tetrahedra")
        if len(elements) > MAX_ELEMENTS:
            raise MeshingError(f"mesh has {len(elements)} elements (limit {MAX_ELEMENTS})")

        bad = [i for i, e in enumerate(elements) if _tet_volume(*[nodes[n] for n in e]) <= 0.0]
        if bad:
            raise MeshingError(
                f"{len(bad)} tetrahedra have non-positive volume (first: {bad[0]}); "
                "the mesh is inverted and cannot be used"
            )
        mesh_volume = sum(_tet_volume(*[nodes[n] for n in e]) for e in elements)
        brep_volume = sum(gmsh.model.occ.getMass(3, v) for v in volumes)
        if brep_volume <= 0.0:
            raise MeshingError("the CAD volume is degenerate (non-positive mass)")
        relative_volume_error = abs(mesh_volume - brep_volume) / brep_volume

        fixed_tags = _select_faces(fixed_face, surfaces)
        load_tags = _select_faces(loaded_face, surfaces)
        if set(fixed_tags) & set(load_tags):
            raise MeshingError("fixed and loaded faces overlap; select distinct faces")

        boundary_conditions: list[dict[str, Any]] = []
        seen_fixed: set[int] = set()
        for tag in fixed_tags:
            tags, _, _ = gmsh.model.mesh.getNodes(2, tag, includeBoundary=True)
            for tag_value in tags:
                index = node_index.get(int(tag_value))
                if index is None or index in seen_fixed:
                    continue
                seen_fixed.add(index)
                boundary_conditions.append({"node_id": index, "dofs": [1, 2, 3]})
        if len(boundary_conditions) < 3:
            raise MeshingError("the clamped face resolved to fewer than three nodes")

        # Tributary-area lumping of a uniform traction on the loaded face.
        weights: dict[int, float] = {}
        for tag in load_tags:
            etypes, _, enodes = gmsh.model.mesh.getElements(2, tag)
            for etype, block in zip(etypes, enodes):
                if int(etype) != GMSH_TRIANGLE:
                    raise MeshingError(
                        f"loaded face uses surface element type {etype}; expected triangles"
                    )
                block = [int(v) for v in block]
                for i in range(0, len(block), 3):
                    tri = block[i:i + 3]
                    pts = [nodes[node_index[t]] for t in tri]
                    area = _triangle_area(*pts)
                    for t in tri:
                        index = node_index[t]
                        weights[index] = weights.get(index, 0.0) + area / 3.0
        if not weights:
            raise MeshingError("the loaded face resolved to no surface triangles")
        total_weight = sum(weights.values())
        if total_weight <= 0.0:
            raise MeshingError("the loaded face has zero area")
        loads = [
            {
                "node_id": index,
                "force_n": [total_force_n[0] * w / total_weight,
                            total_force_n[1] * w / total_weight,
                            total_force_n[2] * w / total_weight],
            }
            for index, w in sorted(weights.items())
        ]

        if write_msh_path:
            gmsh.write(write_msh_path)

        metadata = {
            "mesher": "Gmsh",
            "mesher_version": gmsh.option.getString("General.Version"),
            "kernel": "OpenCASCADE",
            "element_type": "C3D4/Tet4 (first order)",
            "node_count": len(nodes),
            "element_count": len(elements),
            "mesh_volume_m3": mesh_volume,
            "brep_volume_m3": brep_volume,
            "relative_volume_error": relative_volume_error,
            "max_element_size_m": settings.max_element_size_m,
            "min_element_size_m": settings.min_element_size_m,
            "fixed_faces": fixed_tags,
            "loaded_faces": load_tags,
            "fixed_node_count": len(boundary_conditions),
            "loaded_node_count": len(loads),
            "total_force_n": list(total_force_n),
            "units": {"nodes": "m", "volume": "m^3", "force": "N"},
            "material": {
                "youngs_modulus_pa": material.youngs_modulus_pa,
                "poissons_ratio": material.poissons_ratio,
                "density_kg_m3": material.density_kg_m3,
                "yield_strength_pa": material.yield_strength_pa,
            },
            **source,
        }
        return {
            "nodes": nodes,
            "elements": elements,
            "boundary_conditions": boundary_conditions,
            "loads": loads,
            "metadata": metadata,
        }


def export_step_box(
    length_m: float,
    width_m: float,
    height_m: float,
    path: str,
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> str:
    """Write a real STEP B-Rep box; useful for the CAD import regression test."""
    gmsh = _require_gmsh()
    for name, value in (("length_m", length_m), ("width_m", width_m), ("height_m", height_m)):
        if not math.isfinite(value) or value <= 0.0:
            raise MeshingError(f"{name} must be positive and finite [m]")
    with _gmsh_session():
        gmsh.model.occ.addBox(origin[0], origin[1], origin[2], length_m, width_m, height_m)
        gmsh.model.occ.synchronize()
        gmsh.write(path)
        return path


def main(argv: Sequence[str] | None = None) -> int:
    """CLI evidence run: mesh a box, print measured metrics as JSON."""
    import argparse
    import json
    import time

    parser = argparse.ArgumentParser(description="Mesh a CAD part with real Gmsh")
    parser.add_argument("--length", type=float, default=0.10)
    parser.add_argument("--width", type=float, default=0.05)
    parser.add_argument("--height", type=float, default=0.02)
    parser.add_argument("--size", type=float, default=0.01)
    parser.add_argument("--force", type=float, default=1000.0, help="downward tip load [N]")
    parser.add_argument("--step", default=None, help="mesh this STEP file instead of a box")
    args = parser.parse_args(argv)

    material = MaterialAssignment(210e9, 0.3, 7850.0, 250e6)
    settings = MeshSettings(args.size)
    started = time.perf_counter()
    if args.step:
        mesh = mesh_step(args.step, settings, material,
                         total_force_n=(0.0, 0.0, -abs(args.force)))
    else:
        mesh = mesh_box(args.length, args.width, args.height, settings, material,
                        total_force_n=(0.0, 0.0, -abs(args.force)))
    elapsed = time.perf_counter() - started
    meta = dict(mesh["metadata"])
    meta["elapsed_s"] = elapsed
    meta["python"] = os.sys.version.split()[0]
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
