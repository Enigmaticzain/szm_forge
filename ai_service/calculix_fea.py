"""CalculiX-backed linear static analysis for Tet4 finite-element meshes.

This module is deliberately independent of FastAPI so model validation, deck
creation, and result parsing can be tested without an installed solver. It does
not mesh CAD geometry: callers pass a mesh from the existing geometry/meshing
pipeline.
"""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

MAX_NODES = 100_000
MAX_ELEMENTS = 100_000
MAX_TIMEOUT_SECONDS = 300


class FEAInputError(ValueError):
    """The model is not a supported, well-formed Tet4 problem."""


class CalculiXUnavailable(RuntimeError):
    """No supported CalculiX executable is installed."""


class CalculiXRunError(RuntimeError):
    """CalculiX failed or did not produce parseable results."""


@dataclass(frozen=True)
class NodalLoad:
    node_id: int
    force: tuple[float, float, float]


@dataclass(frozen=True)
class StaticModel:
    nodes: tuple[tuple[float, float, float], ...]
    elements: tuple[tuple[int, int, int, int], ...]
    fixed_nodes: tuple[int, ...]
    fixed_dofs: tuple[tuple[int, tuple[int, ...]], ...]
    loads: tuple[NodalLoad, ...]
    youngs_modulus_pa: float
    poissons_ratio: float
    yield_strength_pa: float
    density_kg_m3: float


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool):
        raise FEAInputError(f"{label} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise FEAInputError(f"{label} must be a finite number") from exc
    if not math.isfinite(number):
        raise FEAInputError(f"{label} must be finite")
    return number


def _sequence(value: Any, label: str, length: int | None = None) -> Sequence[Any]:
    if not isinstance(value, (list, tuple)):
        raise FEAInputError(f"{label} must be an array")
    if length is not None and len(value) != length:
        raise FEAInputError(f"{label} must contain exactly {length} values")
    return value


def validate_static_model(payload: dict[str, Any]) -> StaticModel:
    """Validate an explicit zero-based Tet4 mesh and static load case."""
    if not isinstance(payload, dict):
        raise FEAInputError("mesh must be an object")
    raw_nodes = _sequence(payload.get("nodes"), "nodes")
    raw_elements = _sequence(payload.get("elements"), "elements")
    if not raw_nodes or len(raw_nodes) > MAX_NODES:
        raise FEAInputError(f"nodes must contain between 1 and {MAX_NODES} entries")
    if not raw_elements or len(raw_elements) > MAX_ELEMENTS:
        raise FEAInputError(f"elements must contain between 1 and {MAX_ELEMENTS} entries")

    nodes: list[tuple[float, float, float]] = []
    for index, raw in enumerate(raw_nodes):
        row = _sequence(raw, f"nodes[{index}]", 3)
        point = tuple(_finite_number(v, f"nodes[{index}]") for v in row)
        if any(abs(value) > 1.0e9 for value in point):
            raise FEAInputError(f"nodes[{index}] coordinate exceeds the 1e9 m safety limit")
        nodes.append(point)

    elements: list[tuple[int, int, int, int]] = []
    used: set[int] = set()
    for index, raw in enumerate(raw_elements):
        row = _sequence(raw, f"elements[{index}]", 4)
        ids: list[int] = []
        for node_id in row:
            if isinstance(node_id, bool) or not isinstance(node_id, int):
                raise FEAInputError(f"elements[{index}] node IDs must be integers")
            if node_id < 0 or node_id >= len(nodes):
                raise FEAInputError(f"elements[{index}] references node {node_id} outside the mesh")
            ids.append(node_id)
        if len(set(ids)) != 4:
            raise FEAInputError(f"elements[{index}] repeats a node ID")
        points = [nodes[node_id] for node_id in ids]
        a = tuple(points[1][i] - points[0][i] for i in range(3))
        b = tuple(points[2][i] - points[0][i] for i in range(3))
        c = tuple(points[3][i] - points[0][i] for i in range(3))
        cross = (b[1] * c[2] - b[2] * c[1],
                 b[2] * c[0] - b[0] * c[2],
                 b[0] * c[1] - b[1] * c[0])
        signed_six_volume = sum(a[i] * cross[i] for i in range(3))
        six_volume = abs(signed_six_volume)
        scale = max(
            math.dist(points[i], points[j])
            for i in range(4) for j in range(i + 1, 4)
        )
        if not math.isfinite(scale) or scale <= 0.0 or six_volume <= 6.0e-12 * scale ** 3:
            raise FEAInputError(f"elements[{index}] is degenerate or numerically singular")
        # CalculiX expects a consistent positive orientation for solid Tet4s.
        if signed_six_volume < 0.0:
            ids[1], ids[2] = ids[2], ids[1]
        elements.append(tuple(ids))
        used.update(ids)
    if len(used) != len(nodes):
        raise FEAInputError("mesh contains unconnected nodes")

    raw_bcs = payload.get("boundary_conditions", [])
    raw_bcs = _sequence(raw_bcs, "boundary_conditions")
    fixed_nodes: list[int] = []
    fixed_dofs: list[tuple[int, tuple[int, ...]]] = []
    for index, bc in enumerate(raw_bcs):
        if not isinstance(bc, dict):
            raise FEAInputError(f"boundary_conditions[{index}] must be an object")
        node_id = bc.get("node_id")
        if isinstance(node_id, bool) or not isinstance(node_id, int) or not 0 <= node_id < len(nodes):
            raise FEAInputError(f"boundary_conditions[{index}] has an invalid node_id")
        dofs = _sequence(bc.get("dofs", [1, 2, 3]), f"boundary_conditions[{index}].dofs")
        if not dofs or any(isinstance(d, bool) or not isinstance(d, int) or d not in (1, 2, 3) for d in dofs):
            raise FEAInputError(f"boundary_conditions[{index}].dofs must contain DOF numbers 1, 2, or 3")
        fixed_nodes.append(node_id)
        fixed_dofs.append((node_id, tuple(sorted(set(dofs)))))
    if not fixed_nodes:
        raise FEAInputError("at least one fixed boundary condition is required")

    raw_loads = _sequence(payload.get("loads"), "loads")
    if not raw_loads:
        raise FEAInputError("at least one nodal load is required")
    loads: list[NodalLoad] = []
    for index, load in enumerate(raw_loads):
        if not isinstance(load, dict):
            raise FEAInputError(f"loads[{index}] must be an object")
        node_id = load.get("node_id")
        if isinstance(node_id, bool) or not isinstance(node_id, int) or not 0 <= node_id < len(nodes):
            raise FEAInputError(f"loads[{index}] has an invalid node_id")
        force = _sequence(load.get("force_n"), f"loads[{index}].force_n", 3)
        loads.append(NodalLoad(node_id, tuple(_finite_number(v, f"loads[{index}].force_n") for v in force)))

    youngs_modulus = _finite_number(payload.get("youngs_modulus_pa", 210e9), "youngs_modulus_pa")
    poissons_ratio = _finite_number(payload.get("poissons_ratio", 0.3), "poissons_ratio")
    yield_strength = _finite_number(payload.get("yield_strength_pa", 250e6), "yield_strength_pa")
    density = _finite_number(payload.get("density_kg_m3", 7850.0), "density_kg_m3")
    if youngs_modulus <= 0 or not -1.0 < poissons_ratio < 0.5 or yield_strength <= 0 or density <= 0:
        raise FEAInputError("material requires E, yield strength, and density > 0 and -1 < Poisson ratio < 0.5")

    return StaticModel(tuple(nodes), tuple(elements), tuple(fixed_nodes), tuple(fixed_dofs),
                       tuple(loads), youngs_modulus, poissons_ratio, yield_strength, density)


def build_cantilever_beam_proxy(force_n: float, area_m2: float, length_m: float) -> dict[str, Any]:
    """Build a small structured Tet4 proxy for the existing beam-analysis UI.

    This path is only for the legacy three-scalar beam form. Real CAD jobs must
    submit their upstream mesher's actual nodes and tetrahedra in `mesh`.
    The bar has a square cross-section of area `area_m2`, is fixed at x=0, and
    receives the requested z-direction force uniformly on its free end.
    """
    force = _finite_number(force_n, "force_n")
    area = _finite_number(area_m2, "area_m2")
    length = _finite_number(length_m, "thickness_m")
    if area <= 0.0 or length <= 0.0:
        raise FEAInputError("beam proxy area_m2 and thickness_m must be positive")
    width = math.sqrt(area)
    axial_cells = max(1, min(8, int(math.ceil(length / width))))
    cross_cells = 2
    nodes: list[list[float]] = []
    node_index: dict[tuple[int, int, int], int] = {}
    for i in range(axial_cells + 1):
        for j in range(cross_cells + 1):
            for k in range(cross_cells + 1):
                node_index[(i, j, k)] = len(nodes)
                nodes.append([
                    length * i / axial_cells,
                    width * j / cross_cells,
                    width * k / cross_cells,
                ])

    # Consistent six-tetrahedron subdivision about each hexahedron's 0-6 body
    # diagonal. Neighboring cells share the same face diagonals.
    split = ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6),
             (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6))
    corners = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
               (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))
    elements: list[list[int]] = []
    for i in range(axial_cells):
        for j in range(cross_cells):
            for k in range(cross_cells):
                cube = [node_index[(i + di, j + dj, k + dk)] for di, dj, dk in corners]
                elements.extend([[cube[index] for index in tet] for tet in split])

    fixed = [node_index[(0, j, k)] for j in range(cross_cells + 1) for k in range(cross_cells + 1)]
    end_nodes = [node_index[(axial_cells, j, k)] for j in range(cross_cells + 1) for k in range(cross_cells + 1)]
    load_per_node = force / len(end_nodes)
    return {
        "nodes": nodes,
        "elements": elements,
        "boundary_conditions": [{"node_id": node_id, "dofs": [1, 2, 3]} for node_id in fixed],
        "loads": [{"node_id": node_id, "force_n": [0.0, 0.0, -load_per_node]} for node_id in end_nodes],
    }


def build_calculix_deck(model: StaticModel) -> str:
    """Create a deterministic CalculiX input deck for the validated Tet4 model."""
    lines = ["*HEADING", "SZM Forge linear static Tet4 analysis", "*NODE"]
    for index, (x, y, z) in enumerate(model.nodes, 1):
        lines.append(f"{index}, {x:.12g}, {y:.12g}, {z:.12g}")
    lines.append("*ELEMENT, TYPE=C3D4, ELSET=EALL")
    for index, element in enumerate(model.elements, 1):
        lines.append(f"{index}, " + ", ".join(str(node_id + 1) for node_id in element))
    lines.extend(["*NSET, NSET=NALL, GENERATE", f"1, {len(model.nodes)}, 1",
                  "*MATERIAL, NAME=SZM_MAT", "*ELASTIC",
                  f"{model.youngs_modulus_pa:.12g}, {model.poissons_ratio:.12g}",
                  "*DENSITY", f"{model.density_kg_m3:.12g}",
                  "*SOLID SECTION, ELSET=EALL, MATERIAL=SZM_MAT", ""])
    lines.append("*BOUNDARY")
    for node_id, dofs in model.fixed_dofs:
        # Emit one range for each constrained degree of freedom.
        for dof in dofs:
            lines.append(f"{node_id + 1}, {dof}, {dof}, 0.")
    lines.extend(["*STEP", "*STATIC", "*CLOAD"])
    for load in model.loads:
        for dof, force in enumerate(load.force, 1):
            if force != 0.0:
                lines.append(f"{load.node_id + 1}, {dof}, {force:.12g}")
    lines.extend(["*NODE PRINT, NSET=NALL", "U", "*EL PRINT, ELSET=EALL", "S",
                  "*END STEP", ""])
    return "\n".join(lines)


_NUMBER = re.compile(r"^[+-]?(?:(?:\d+(?:\.\d*)?)|(?:\.\d+))(?:[EeDd][+-]?\d+)?$")


def _parse_numbers(line: str) -> list[float] | None:
    tokens = line.replace(",", " ").split()
    if not tokens or any(not _NUMBER.match(token) for token in tokens):
        return None
    try:
        values = [float(token.replace("D", "E").replace("d", "e")) for token in tokens]
        return values if all(math.isfinite(value) for value in values) else None
    except ValueError:
        return None


def von_mises(stress: Sequence[float]) -> float:
    """Compute von Mises stress from (Sxx,Syy,Szz,Sxy,Sxz,Syz)."""
    sxx, syy, szz, sxy, sxz, syz = stress
    value = 0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2) + 3.0 * (sxy ** 2 + sxz ** 2 + syz ** 2)
    return math.sqrt(max(0.0, value))


def parse_calculix_dat(text: str, model: StaticModel) -> dict[str, Any]:
    """Extract nodal displacements and element stress rows from CalculiX .dat.

    The parser keys off the solver's section headings and tolerates blank lines,
    page headers, and Fortran D exponents. Stress rows are averaged over their
    integration points and then averaged onto attached nodes for visualization.
    """
    section: str | None = None
    displacements: dict[int, tuple[float, float, float]] = {}
    element_stresses: dict[int, list[float]] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        lower = line.lower()
        if "displacement" in lower and ("vx" in lower or "u1" in lower or "displacements" in lower):
            section = "displacement"
            continue
        if "stress" in lower and ("sxx" in lower or "integ" in lower or "stress" in lower):
            section = "stress"
            continue
        if not line:
            continue
        values = _parse_numbers(line)
        if values is None:
            # A fresh printed heading may terminate the preceding result block.
            if any(key in lower for key in ("temperatures", "forces", "strains", "energy")):
                section = None
            continue
        if section == "displacement" and len(values) >= 4:
            node_id = int(values[0]) - 1
            if 0 <= node_id < len(model.nodes) and values[0].is_integer():
                displacements[node_id] = (values[1], values[2], values[3])
        elif section == "stress" and len(values) >= 8:
            element_id = int(values[0]) - 1
            if 0 <= element_id < len(model.elements) and values[0].is_integer():
                # CalculiX EL PRINT row: element id, integration point, six components.
                element_stresses.setdefault(element_id, []).append(von_mises(values[-6:]))

    if len(displacements) != len(model.nodes):
        raise CalculiXRunError(
            f"CalculiX .dat displacement field is incomplete ({len(displacements)}/{len(model.nodes)} nodes)"
        )
    if len(element_stresses) != len(model.elements):
        raise CalculiXRunError(
            f"CalculiX .dat stress field is incomplete ({len(element_stresses)}/{len(model.elements)} elements)"
        )

    node_stress_sum = [0.0] * len(model.nodes)
    node_stress_count = [0] * len(model.nodes)
    element_field = [0.0] * len(model.elements)
    for element_id, integration_values in element_stresses.items():
        value = sum(integration_values) / len(integration_values)
        element_field[element_id] = value
        for node_id in model.elements[element_id]:
            node_stress_sum[node_id] += value
            node_stress_count[node_id] += 1
    node_stresses = [
        node_stress_sum[i] / node_stress_count[i] if node_stress_count[i] else 0.0
        for i in range(len(model.nodes))
    ]
    nodal_displacements = [list(displacements.get(i, (0.0, 0.0, 0.0))) for i in range(len(model.nodes))]
    max_displacement = max((math.sqrt(sum(component * component for component in value)) for value in nodal_displacements), default=0.0)
    max_stress = max(element_field, default=0.0)
    stress_ratio = max_stress / model.yield_strength_pa
    return {
        "node_stresses_pa": node_stresses,
        "element_stresses_pa": element_field,
        "nodal_displacements_m": nodal_displacements,
        "max_stress_pa": max_stress,
        "max_displacement_m": max_displacement,
        "stress_ratio": stress_ratio,
        "is_dangerous": stress_ratio >= 0.8,
    }


def find_calculix() -> str | None:
    for name in ("ccx", "ccx_2.20", "ccx_2.17", "calculix"):
        executable = shutil.which(name)
        if executable:
            return executable
    return None


def run_calculix(model: StaticModel, timeout_seconds: int = 120) -> dict[str, Any]:
    """Run CalculiX in an isolated temporary directory and parse its .dat output."""
    executable = find_calculix()
    if not executable:
        raise CalculiXUnavailable("CalculiX (ccx) is not installed; no analytical result is reported as a solver result")
    timeout = max(1, min(int(timeout_seconds), MAX_TIMEOUT_SECONDS))
    with tempfile.TemporaryDirectory(prefix="szm_fea_") as directory:
        job = Path(directory) / "szm_job"
        job.with_suffix(".inp").write_text(build_calculix_deck(model), encoding="utf-8")
        log_path = Path(directory) / "solver.log"
        try:
            with log_path.open("w", encoding="utf-8") as log_file:
                result = subprocess.run(
                    [executable, "-i", job.name], cwd=directory,
                    stdout=log_file, stderr=subprocess.STDOUT,
                    text=True, timeout=timeout, check=False,
                )
        except subprocess.TimeoutExpired as exc:
            raise CalculiXRunError(f"CalculiX exceeded the {timeout}s job timeout") from exc
        except OSError as exc:
            raise CalculiXRunError(f"Could not start CalculiX: {exc}") from exc
        if result.returncode != 0:
            try:
                with log_path.open("rb") as log_file:
                    log_file.seek(0, os.SEEK_END)
                    size = log_file.tell()
                    log_file.seek(max(0, size - 2000))
                    detail = log_file.read().decode("utf-8", errors="replace")
            except OSError:
                detail = "no solver diagnostics"
            raise CalculiXRunError(f"CalculiX exited with code {result.returncode}: {detail}")
        dat_path = job.with_suffix(".dat")
        if not dat_path.is_file():
            raise CalculiXRunError("CalculiX completed without producing a .dat results file")
        return parse_calculix_dat(dat_path.read_text(encoding="utf-8", errors="replace"), model)
