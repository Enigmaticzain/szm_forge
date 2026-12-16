#!/usr/bin/env python3
"""Independent analytic oracle and isolated CAD-service probe for plan 1.018.

The reference path uses only Python's standard library.  Optional ``--check-api``
mode exercises the receiving tree's real ``POST /cad/mass-properties`` route via
FastAPI TestClient; install that tree's mesh-test dependencies to use it.

Geometry is a uniform 100 x 60 x 6 mm rectangular prism centered at its local
origin, with density 7,850 kg/m^3.  The placed case translates it by
(23.5, -17.25, 41) mm and rotates it +30 degrees about world Z.  The compared
tensor is central (about the center of mass), expressed in world XYZ, matching
the service's declared frame.  Translation changes the center of mass but does
not change this central tensor; an origin-based tensor is also returned for
clarity, using the parallel-axis theorem.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from contextlib import nullcontext
from typing import Any, Iterable, Sequence

LENGTH_MM = 100.0
WIDTH_MM = 60.0
HEIGHT_MM = 6.0
DENSITY_KG_M3 = 7850.0
PLACEMENT_MM = (23.5, -17.25, 41.0)
ROTATION_Z_DEG = 30.0

OPEN_TRIANGLE = {
    "kind": "sketch",
    "points": [[0.0, 0.0], [100.0, 0.0], [100.0, 60.0]],
    "height": 6.0,
    "closed": False,
}


def _matmul(a: Sequence[Sequence[float]], b: Sequence[Sequence[float]]) -> list[list[float]]:
    return [
        [sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))]
        for i in range(len(a))
    ]


def _transpose(a: Sequence[Sequence[float]]) -> list[list[float]]:
    return [list(column) for column in zip(*a)]


def _parallel_axis(
    central: Sequence[Sequence[float]], mass_kg: float, center_m: Sequence[float]
) -> list[list[float]]:
    radius_squared = sum(component * component for component in center_m)
    return [
        [
            central[i][j]
            + mass_kg * ((radius_squared if i == j else 0.0) - center_m[i] * center_m[j])
            for j in range(3)
        ]
        for i in range(3)
    ]


def box_reference(
    translation_mm: Sequence[float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    density_kg_m3: float = DENSITY_KG_M3,
) -> dict[str, Any]:
    """Derive prism properties by direct uniform-volume integration in SI."""
    if len(translation_mm) != 3 or not all(math.isfinite(float(v)) for v in translation_mm):
        raise ValueError("translation_mm must contain three finite coordinates")
    if not math.isfinite(density_kg_m3) or density_kg_m3 <= 0:
        raise ValueError("density_kg_m3 must be finite and positive")

    length_m = LENGTH_MM * 1e-3
    width_m = WIDTH_MM * 1e-3
    height_m = HEIGHT_MM * 1e-3
    volume_m3 = length_m * width_m * height_m
    area_m2 = 2.0 * (
        length_m * width_m + length_m * height_m + width_m * height_m
    )
    mass_kg = density_kg_m3 * volume_m3

    # Integrate Ixx = integral rho*(y^2 + z^2)dV (and cyclic permutations)
    # over the centered rectangular domain.  The odd cross terms vanish.
    inertia_x = mass_kg * (width_m**2 + height_m**2) / 12.0
    inertia_y = mass_kg * (length_m**2 + height_m**2) / 12.0
    inertia_z = mass_kg * (length_m**2 + width_m**2) / 12.0
    inertia_body = [
        [inertia_x, 0.0, 0.0],
        [0.0, inertia_y, 0.0],
        [0.0, 0.0, inertia_z],
    ]

    angle = math.radians(rotation_z_deg)
    cosine, sine = math.cos(angle), math.sin(angle)
    rotation = [
        [cosine, -sine, 0.0],
        [sine, cosine, 0.0],
        [0.0, 0.0, 1.0],
    ]
    inertia_world_central = _matmul(_matmul(rotation, inertia_body), _transpose(rotation))
    center_world_m = [float(v) * 1e-3 for v in translation_mm]

    return {
        "dimensions_mm": [LENGTH_MM, WIDTH_MM, HEIGHT_MM],
        "density_kg_m3": density_kg_m3,
        "volume_m3": volume_m3,
        "volume_mm3": volume_m3 * 1e9,
        "surface_area_m2": area_m2,
        "surface_area_mm2": area_m2 * 1e6,
        "mass_kg": mass_kg,
        "center_of_mass_local_m": [0.0, 0.0, 0.0],
        "center_of_mass_world_m": center_world_m,
        "center_of_mass_world_mm": [float(v) for v in translation_mm],
        "rotation_z_deg": rotation_z_deg,
        "rotation_matrix_world_from_body": rotation,
        "central_inertia_body_kg_m2": inertia_body,
        "central_inertia_world_xyz_kg_m2": inertia_world_central,
        "inertia_about_world_origin_kg_m2": _parallel_axis(
            inertia_world_central, mass_kg, center_world_m
        ),
    }


def triangle_reference(density_kg_m3: float = DENSITY_KG_M3) -> dict[str, Any]:
    """Closed-profile positive control for the F15 open-profile check."""
    profile_area_mm2 = 0.5 * 100.0 * 60.0
    volume_mm3 = profile_area_mm2 * 6.0
    perimeter_mm = 100.0 + 60.0 + math.hypot(100.0, 60.0)
    surface_area_mm2 = 2.0 * profile_area_mm2 + perimeter_mm * 6.0
    return {
        "volume_mm3": volume_mm3,
        "surface_area_mm2": surface_area_mm2,
        "center_of_mass_mm": [200.0 / 3.0, 20.0, 3.0],
        "mass_kg": density_kg_m3 * volume_mm3 * 1e-9,
    }


def _git_revision() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _summary(body: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "kernel",
        "geometry_representation",
        "measurement_method",
        "exact",
        "density_kg_m3",
        "volume_mm3",
        "surface_area_mm2",
        "center_of_mass_mm",
        "mass_kg",
        "inertia_kg_m2",
        "frame",
    )
    return {key: body[key] for key in keys if key in body}


def _scalar_check(
    checks: list[dict[str, Any]], name: str, actual: Any, expected: float, tolerance: float
) -> None:
    valid = isinstance(actual, (int, float)) and math.isfinite(float(actual))
    error = abs(float(actual) - expected) if valid else None
    checks.append(
        {
            "check": name,
            "actual": actual,
            "expected": expected,
            "absolute_error": error,
            "tolerance": tolerance,
            "pass": bool(valid and error is not None and error <= tolerance),
        }
    )


def _vector_check(
    checks: list[dict[str, Any]],
    name: str,
    actual: Any,
    expected: Sequence[float],
    tolerance: float,
) -> None:
    valid = (
        isinstance(actual, (list, tuple))
        and len(actual) == len(expected)
        and all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in actual)
    )
    error = max((abs(float(a) - e) for a, e in zip(actual, expected)), default=None) if valid else None
    checks.append(
        {
            "check": name,
            "actual": actual,
            "expected": list(expected),
            "maximum_absolute_error": error,
            "tolerance": tolerance,
            "pass": bool(valid and error is not None and error <= tolerance),
        }
    )


def _matrix_check(
    checks: list[dict[str, Any]],
    name: str,
    actual: Any,
    expected: Sequence[Sequence[float]],
    tolerance: float,
) -> None:
    valid = (
        isinstance(actual, (list, tuple))
        and len(actual) == len(expected)
        and all(
            isinstance(row, (list, tuple))
            and len(row) == len(expected[i])
            and all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in row)
            for i, row in enumerate(actual)
        )
    )
    error = (
        max(
            abs(float(actual[i][j]) - expected[i][j])
            for i in range(len(expected))
            for j in range(len(expected[i]))
        )
        if valid
        else None
    )
    checks.append(
        {
            "check": name,
            "actual": actual,
            "expected": [list(row) for row in expected],
            "maximum_absolute_error": error,
            "tolerance": tolerance,
            "pass": bool(valid and error is not None and error <= tolerance),
        }
    )


def _metadata_checks(
    checks: list[dict[str, Any]], body: dict[str, Any], backend: str
) -> None:
    if backend == "mesh":
        expected_method, expected_representation, expected_exact = (
            "mesh_integration",
            "triangulated_solid",
            False,
        )
    else:
        expected_method, expected_representation, expected_exact = (
            "OpenCascade_GProp",
            "exact_brep",
            True,
        )
    for key, expected in (
        ("measurement_method", expected_method),
        ("geometry_representation", expected_representation),
        ("exact", expected_exact),
    ):
        actual = body.get(key, "<missing>")
        checks.append(
            {"check": key, "actual": actual, "expected": expected, "pass": actual == expected}
        )

    units = body.get("units", {})
    expected_units = {
        "length": "mm",
        "volume": "mm^3",
        "area": "mm^2",
        "density": "kg/m^3",
        "mass": "kg",
        "inertia_kg_m2": "kg*m^2",
    }
    checks.append(
        {
            "check": "units",
            "actual": units,
            "expected": expected_units,
            "pass": all(units.get(key) == value for key, value in expected_units.items()),
        }
    )
    frame = body.get("frame", {})
    expected_frame = {
        "handedness": "right",
        "center_of_mass": "world",
        "inertia_origin": "center_of_mass",
        "inertia_axes": "world_xyz",
    }
    checks.append(
        {
            "check": "frame",
            "actual": frame,
            "expected": expected_frame,
            "pass": all(frame.get(key) == value for key, value in expected_frame.items()),
        }
    )


def _check_box_measurement(
    client: Any,
    backend: str,
    label: str,
    spec: dict[str, Any],
    translation_mm: Sequence[float],
    rotation_z_deg: float,
    checks: list[dict[str, Any]],
    responses: list[dict[str, Any]],
) -> None:
    expected = box_reference(translation_mm, rotation_z_deg)
    response = client.post(
        "/cad/mass-properties",
        json={"spec": spec, "density_kg_m3": DENSITY_KG_M3},
    )
    body = response.json()
    responses.append({"case": label, "status": response.status_code, "measurement": _summary(body)})
    checks.append(
        {
            "check": f"{label}.http_status",
            "actual": response.status_code,
            "expected": 200,
            "pass": response.status_code == 200,
        }
    )
    if response.status_code != 200:
        return

    _metadata_checks(checks, body, backend)
    if body.get("density_kg_m3") != DENSITY_KG_M3:
        checks.append(
            {
                "check": f"{label}.density_kg_m3",
                "actual": body.get("density_kg_m3"),
                "expected": DENSITY_KG_M3,
                "pass": False,
            }
        )
    else:
        checks.append(
            {
                "check": f"{label}.density_kg_m3",
                "actual": body["density_kg_m3"],
                "expected": DENSITY_KG_M3,
                "pass": True,
            }
        )

    # Tolerances are fixed here from backend serialization precision, not read
    # from the service response. The mesh endpoint rounds linear quantities to
    # 1e-4 mm/mm^2 and mass to 1e-6 kg; both paths round SI inertia to 1e-12.
    geometry_tolerance = 1e-6 if backend == "exact" else 1e-4
    mass_tolerance = 1e-9 if backend == "exact" else 1e-6
    _scalar_check(checks, f"{label}.volume_mm3", body.get("volume_mm3"), expected["volume_mm3"], geometry_tolerance)
    _scalar_check(
        checks,
        f"{label}.surface_area_mm2",
        body.get("surface_area_mm2"),
        expected["surface_area_mm2"],
        geometry_tolerance,
    )
    _vector_check(
        checks,
        f"{label}.center_of_mass_mm",
        body.get("center_of_mass_mm"),
        expected["center_of_mass_world_mm"],
        geometry_tolerance,
    )
    _scalar_check(checks, f"{label}.mass_kg", body.get("mass_kg"), expected["mass_kg"], mass_tolerance)
    _matrix_check(
        checks,
        f"{label}.central_inertia_world_xyz_kg_m2",
        body.get("inertia_kg_m2"),
        expected["central_inertia_world_xyz_kg_m2"],
        1e-12,
    )


def _check_missing_and_zero_density(client: Any, checks: list[dict[str, Any]], responses: list[dict[str, Any]]) -> None:
    box = {"kind": "box", "length": LENGTH_MM, "width": WIDTH_MM, "height": HEIGHT_MM}
    absent = client.post("/cad/mass-properties", json={"spec": box})
    absent_body = absent.json()
    responses.append(
        {"case": "density_unavailable", "status": absent.status_code, "measurement": _summary(absent_body)}
    )
    absent_ok = (
        absent.status_code == 200
        and absent_body.get("density_kg_m3") is None
        and "mass_kg" not in absent_body
        and "inertia_kg_m2" not in absent_body
        and absent_body.get("volume_mm3") == 36000.0
    )
    checks.append(
        {
            "check": "density_unavailable_omits_mass_and_inertia",
            "actual": _summary(absent_body),
            "expected": "200 with density null, geometric measures present, mass/inertia omitted",
            "pass": absent_ok,
        }
    )

    zero = client.post("/cad/mass-properties", json={"spec": box, "density_kg_m3": 0.0})
    zero_body = zero.json()
    responses.append({"case": "density_zero", "status": zero.status_code, "measurement": zero_body})
    zero_ok = (
        zero.status_code == 422
        and "mass_kg" not in zero_body
        and "inertia_kg_m2" not in zero_body
    )
    checks.append(
        {
            "check": "density_zero_rejected_without_mass_or_inertia",
            "actual": {"status": zero.status_code, "body": zero_body},
            "expected": "422 validation error; no mass or inertia fields",
            "pass": zero_ok,
        }
    )


def _check_f15(client: Any, backend: str, checks: list[dict[str, Any]], responses: list[dict[str, Any]]) -> None:
    opened = client.post(
        "/cad/mass-properties",
        json={"spec": OPEN_TRIANGLE, "density_kg_m3": DENSITY_KG_M3},
    )
    open_body = opened.json()
    responses.append({"case": "F15_explicitly_open_triangle", "status": opened.status_code, "measurement": _summary(open_body) if opened.status_code == 200 else open_body})
    detail = open_body.get("detail", "")
    refused_without_measures = (
        opened.status_code == 422
        and "open sketch perimeter" in str(detail)
        and "volume_mm3" not in open_body
        and "mass_kg" not in open_body
        and "inertia_kg_m2" not in open_body
    )
    checks.append(
        {
            "check": "F15_open_profile_refused_before_mass_measurement",
            "actual": {
                "status": opened.status_code,
                "measurement": _summary(open_body) if opened.status_code == 200 else open_body,
            },
            "expected": "422 naming open sketch perimeter and no volume/mass/inertia",
            "pass": refused_without_measures,
        }
    )

    closed_spec = dict(OPEN_TRIANGLE, closed=True)
    closed = client.post(
        "/cad/mass-properties",
        json={"spec": closed_spec, "density_kg_m3": DENSITY_KG_M3},
    )
    closed_body = closed.json()
    responses.append(
        {"case": "F15_closed_triangle_control", "status": closed.status_code, "measurement": _summary(closed_body)}
    )
    checks.append(
        {
            "check": "F15_closed_triangle_http_status",
            "actual": closed.status_code,
            "expected": 200,
            "pass": closed.status_code == 200,
        }
    )
    if closed.status_code == 200:
        expected = triangle_reference()
        geometry_tolerance = 1e-6 if backend == "exact" else 1e-4
        mass_tolerance = 1e-9 if backend == "exact" else 1e-6
        _scalar_check(checks, "F15_closed_triangle.volume_mm3", closed_body.get("volume_mm3"), expected["volume_mm3"], geometry_tolerance)
        _scalar_check(
            checks,
            "F15_closed_triangle.surface_area_mm2",
            closed_body.get("surface_area_mm2"),
            expected["surface_area_mm2"],
            geometry_tolerance,
        )
        _vector_check(
            checks,
            "F15_closed_triangle.center_of_mass_mm",
            closed_body.get("center_of_mass_mm"),
            expected["center_of_mass_mm"],
            geometry_tolerance,
        )
        _scalar_check(checks, "F15_closed_triangle.mass_kg", closed_body.get("mass_kg"), expected["mass_kg"], mass_tolerance)


def run_api_checks(backend: str) -> int:
    try:
        from fastapi.testclient import TestClient
        from unittest.mock import patch
        from cad_service import main as service
    except Exception as exc:  # dependency/runtime availability, not a product pass
        print(
            json.dumps(
                {
                    "status": "unavailable",
                    "backend": backend,
                    "revision": _git_revision(),
                    "reason": f"could not import CAD service test runtime: {type(exc).__name__}: {exc}",
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 77

    if backend == "exact" and (not service.STEP_CAPABLE or service.cq is None):
        print(
            json.dumps(
                {
                    "status": "unavailable",
                    "backend": "exact",
                    "revision": _git_revision(),
                    "reason": getattr(service, "_KERNEL_DETAIL", "CadQuery/OCP exact backend is not active"),
                    "kernel_import_error": service._compact_kernel_identity().get("import_error"),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 77

    checks: list[dict[str, Any]] = []
    responses: list[dict[str, Any]] = []
    patcher = (
        patch.multiple(service, cq=None, STEP_CAPABLE=False, KERNEL="manifold")
        if backend == "mesh"
        else nullcontext()
    )
    with patcher:
        with TestClient(service.app) as client:
            box = {"kind": "box", "length": LENGTH_MM, "width": WIDTH_MM, "height": HEIGHT_MM}
            placed = {
                "kind": "assembly",
                "items": [
                    {
                        "label": "analytic-prism",
                        "spec": box,
                        "x": PLACEMENT_MM[0],
                        "y": PLACEMENT_MM[1],
                        "z": PLACEMENT_MM[2],
                        "rx": 0.0,
                        "ry": 0.0,
                        "rz": ROTATION_Z_DEG,
                    }
                ],
            }
            _check_box_measurement(client, backend, "box_centered", box, (0.0, 0.0, 0.0), 0.0, checks, responses)
            _check_box_measurement(
                client,
                backend,
                "box_translated_and_rotated",
                placed,
                PLACEMENT_MM,
                ROTATION_Z_DEG,
                checks,
                responses,
            )
            _check_missing_and_zero_density(client, checks, responses)
            _check_f15(client, backend, checks, responses)

    failed = [check for check in checks if not check["pass"]]
    result = {
        "status": "pass" if not failed else "fail",
        "backend": backend,
        "revision": _git_revision(),
        "fixture": {
            "dimensions_mm": [LENGTH_MM, WIDTH_MM, HEIGHT_MM],
            "density_kg_m3": DENSITY_KG_M3,
            "translation_mm": list(PLACEMENT_MM),
            "rotation_z_deg": ROTATION_Z_DEG,
        },
        "checks": checks,
        "responses": responses,
        "failures": failed,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if failed else 0


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-api",
        action="store_true",
        help="also exercise the current checkout through FastAPI TestClient",
    )
    parser.add_argument(
        "--backend",
        choices=("mesh", "exact"),
        help="force the mesh path or require the exact OpenCascade path (with --check-api)",
    )
    args = parser.parse_args(argv)
    if args.check_api:
        if args.backend is None:
            parser.error("--check-api requires --backend")
        return run_api_checks(args.backend)
    if args.backend is not None:
        parser.error("--backend is only meaningful with --check-api")

    print(
        json.dumps(
            {
                "source": "independent closed-form integration; standard library only",
                "centered": box_reference(),
                "translated_and_rotated": box_reference(PLACEMENT_MM, ROTATION_Z_DEG),
                "F15_closed_triangle_control": triangle_reference(),
                "F15_open_triangle": OPEN_TRIANGLE,
                "F15_expected_open_route": "HTTP 422; no volume, mass, or inertia",
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
