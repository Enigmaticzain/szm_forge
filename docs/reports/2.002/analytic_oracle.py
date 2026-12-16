"""Dependency-free analytic reference for the 2.002 mass-property fixtures.

This computes expectations only; it does not call Forge, CadQuery/OCP, or
trimesh, and therefore is not evidence that a backend returned these values.
Run: python3 handoff/2.002/analytic_oracle.py
"""
from __future__ import annotations

import math


def matmul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [
        [sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))]
        for i in range(len(a))
    ]


def transpose(a: list[list[float]]) -> list[list[float]]:
    return [list(row) for row in zip(*a)]


def box_reference(
    dimensions_mm: tuple[float, float, float],
    density_kg_m3: float,
    translation_mm: tuple[float, float, float] = (0.0, 0.0, 0.0),
    angles_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> dict[str, object]:
    """Return volume, area, mass, world COM and centroidal world-axis inertia."""
    a, b, c = (value / 1000.0 for value in dimensions_mm)
    volume_m3 = a * b * c
    mass_kg = density_kg_m3 * volume_m3
    local = [
        [mass_kg * (b * b + c * c) / 12.0, 0.0, 0.0],
        [0.0, mass_kg * (a * a + c * c) / 12.0, 0.0],
        [0.0, 0.0, mass_kg * (a * a + b * b) / 12.0],
    ]
    x, y, z = (math.radians(value) for value in angles_xyz_deg)
    cx, cy, cz = math.cos(x), math.cos(y), math.cos(z)
    sx, sy, sz = math.sin(x), math.sin(y), math.sin(z)
    rx = [[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]]
    ry = [[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]]
    rz = [[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]]
    rotation = matmul(matmul(rz, ry), rx)
    inertia = matmul(matmul(rotation, local), transpose(rotation))
    surface_area_m2 = 2.0 * (a * b + a * c + b * c)
    return {
        "volume_mm3": volume_m3 * 1e9,
        "surface_area_mm2": surface_area_m2 * 1e6,
        "center_of_mass_mm": translation_mm,
        "mass_kg": mass_kg,
        "inertia_kg_m2": inertia,
    }


def main() -> None:
    ref = box_reference((100.0, 60.0, 6.0), 7850.0, (17.0, -23.0, 11.0), (20.0, -35.0, 30.0))
    for key, value in ref.items():
        print(f"{key}={value}")

    cube = box_reference((10.0, 10.0, 10.0), 7800.0)
    print(f"10_mm_cube_mass_kg={cube['mass_kg']:.12g}")
    print(f"10_mm_cube_centroidal_diagonal_kg_m2={cube['inertia_kg_m2'][0][0]:.12g}")
    print(f"closed_triangle_prism_volume_mm3={0.5 * 100.0 * 60.0 * 6.0:.12g}")


if __name__ == "__main__":
    main()
