#!/usr/bin/env python3
"""1.016 / F15 independent open-vs-closed CAD mass-measurement check.

The scalene triangle and analytic expectations were authored and hashed before
reading PR #51's submitted tests or the earlier 016 box tests. This runner is
self-contained: its oracle uses exact rational shoelace/first-moment arithmetic,
never CadQuery, OpenCascade, Shapely, or trimesh.

Run from a pinned CAD Python environment:

  python independent_f15.py --product-root /path/to/worktree \
    --expected-sha FULL_SHA --backend exact --output result.json
  python independent_f15.py --product-root /path/to/worktree \
    --expected-sha FULL_SHA --backend mesh --output result.json

Exit 0 = every check passed; 1 = product contract failure(s); 2 = wrong SHA,
wrong/unavailable backend, dirty product source, or runner setup error.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from fractions import Fraction as F
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
from typing import Any, Iterator
from unittest.mock import patch

PREREAD_FIXTURE_SHA256 = "110f3d85a930d07c7865c5e8b91f1ff82cd37dc14f69b640f993793502059fb4"
BASE_POINTS = ((F(13), F(-7)), (F(101), F(11)), (F(37), F(55)))
HEIGHT = F(9)
XY_TRANSLATION = (F(549, 4), F(-169, 2))  # (137.25, -84.5) mm
TRANSLATED_POINTS = tuple((x + XY_TRANSLATION[0], y + XY_TRANSLATION[1]) for x, y in BASE_POINTS)
SECOND_HEIGHT = F(4)
DENSITY_AL = F(2700)
DENSITY_STEEL = F(7850)
INNER_TRANSLATION = (F(35, 2), F(-93, 4), F(11))
OUTER_PLACEMENT = (F(-17, 4), F(17, 2), F(11, 4))
NESTED_TRANSLATION = tuple(INNER_TRANSLATION[i] + OUTER_PLACEMENT[i] for i in range(3))

# Route-source review before execution revealed API serialization steps: exact
# B-Rep positions round to 1e-6 mm and mass to 1e-9 kg; mesh positions round to
# 1e-4 mm and mass to 1e-6 kg. These quantization-aware floors match prior P16
# ceilings. Analytic inputs/expectations did not change after pre-read sealing.
TOLERANCES = {
    "exact": {
        "volume_mm3": (1e-6, 1e-9),
        "surface_area_mm2": (1e-6, 1e-9),
        "position_mm": (1e-6, 1e-9),
        "mass_kg": (1e-9, 1e-9),
    },
    "mesh": {
        "volume_mm3": (1e-3, 1e-8),
        "surface_area_mm2": (1e-3, 1e-8),
        "position_mm": (1e-4, 1e-8),
        "mass_kg": (1e-6, 1e-8),
    },
}

cad: Any = None
TestClient: Any = None
DocumentStore: Any = None


class CheckFailure(AssertionError):
    """A measured product result differs from the independent contract."""


class SetupFailure(RuntimeError):
    """The requested product revision or kernel was not actually exercised."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckFailure(message)


def plain_number(value: F | int | float) -> int | float:
    value = F(value)
    return int(value) if value.denominator == 1 else float(value)


def plain_vector(values) -> list[int | float]:
    return [plain_number(value) for value in values]


def sketch_spec(points=BASE_POINTS, height: F = HEIGHT, *, closed: bool = True,
                include_closed: bool = True) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "kind": "sketch",
        "points": [plain_vector(point) for point in points],
        "height": plain_number(height),
    }
    if include_closed:
        spec["closed"] = closed
    return spec


def nested_spec(profile: dict[str, Any]) -> dict[str, Any]:
    return {
        "kind": "assembly",
        "items": [{
            "label": "nested-triangle",
            "spec": {
                "kind": "translate",
                "spec": profile,
                "x": plain_number(INNER_TRANSLATION[0]),
                "y": plain_number(INNER_TRANSLATION[1]),
                "z": plain_number(INNER_TRANSLATION[2]),
            },
            "x": plain_number(OUTER_PLACEMENT[0]),
            "y": plain_number(OUTER_PLACEMENT[1]),
            "z": plain_number(OUTER_PLACEMENT[2]),
        }],
    }


def prism_oracle(points, height: F, density: F, offset=(F(0), F(0), F(0))) -> dict[str, Any]:
    """Exact triangular-prism volume, mass, centroid, bounds; analytic area."""
    twice_area = abs(sum(
        p[0] * q[1] - q[0] * p[1]
        for p, q in zip(points, points[1:] + points[:1])
    ))
    require(twice_area > 0, "oracle triangle must have non-zero area")
    area = twice_area / 2
    volume = area * height
    center = (
        sum(p[0] for p in points) / 3 + offset[0],
        sum(p[1] for p in points) / 3 + offset[1],
        height / 2 + offset[2],
    )
    perimeter = math.fsum(
        math.hypot(float(q[0] - p[0]), float(q[1] - p[1]))
        for p, q in zip(points, points[1:] + points[:1])
    )
    return {
        "volume_mm3": volume,
        "surface_area_mm2": 2 * float(area) + perimeter * float(height),
        "center_of_mass_mm": center,
        "mass_kg": volume * density / F(10**9),
        "bounding_box_mm": {
            "min": tuple(min(p[i] for p in points) + offset[i] for i in (0, 1)) + (offset[2],),
            "max": tuple(max(p[i] for p in points) + offset[i] for i in (0, 1)) + (height + offset[2],),
        },
    }


def combined_oracle(parts: list[dict[str, Any]], *, weight_by: str,
                    common_density: F | None = None) -> dict[str, Any]:
    weights = [part["mass_kg"] if weight_by == "mass" else part["volume_mm3"] for part in parts]
    total_weight = sum(weights, F(0))
    volume = sum((part["volume_mm3"] for part in parts), F(0))
    density = common_density if common_density is not None else F(1)
    mass = volume * density / F(10**9) if common_density is not None else total_weight
    center = tuple(
        sum((weights[i] * parts[i]["center_of_mass_mm"][axis] for i in range(len(parts))), F(0))
        / total_weight
        for axis in range(3)
    )
    return {
        "volume_mm3": volume,
        "surface_area_mm2": math.fsum(part["surface_area_mm2"] for part in parts),
        "center_of_mass_mm": center,
        "mass_kg": mass,
        "bounding_box_mm": {
            "min": tuple(min(part["bounding_box_mm"]["min"][axis] for part in parts) for axis in range(3)),
            "max": tuple(max(part["bounding_box_mm"]["max"][axis] for part in parts) for axis in range(3)),
        },
    }


BASE_ORACLE = prism_oracle(BASE_POINTS, HEIGHT, DENSITY_AL)
REVERSED_ORACLE = prism_oracle(tuple(reversed(BASE_POINTS)), HEIGHT, DENSITY_AL)
TRANSLATED_ORACLE = prism_oracle(TRANSLATED_POINTS, HEIGHT, DENSITY_AL)
NESTED_ORACLE = prism_oracle(BASE_POINTS, HEIGHT, DENSITY_AL, NESTED_TRANSLATION)
SECOND_SPEC = sketch_spec(TRANSLATED_POINTS, SECOND_HEIGHT)
SECOND_ORACLE = prism_oracle(TRANSLATED_POINTS, SECOND_HEIGHT, DENSITY_STEEL)
MULTI_SPEC = {
    "kind": "assembly",
    "items": [
        {"label": "triangle-al", "spec": sketch_spec(), "density_kg_m3": 2700},
        {"label": "triangle-steel-translated", "spec": SECOND_SPEC, "density_kg_m3": 7850},
    ],
}
MULTI_MASS_ROUTE_ORACLE = combined_oracle(
    [BASE_ORACLE, SECOND_ORACLE], weight_by="volume", common_density=DENSITY_AL
)
MULTI_REPORT_ORACLE = combined_oracle([BASE_ORACLE, SECOND_ORACLE], weight_by="mass")


def tolerance_for(mode: str, quantity: str, expected: Any) -> float:
    absolute, relative = TOLERANCES[mode][quantity]
    return max(absolute, relative * abs(float(expected)))


def assert_near(actual: Any, expected: Any, mode: str, quantity: str, label: str) -> dict[str, Any]:
    require(isinstance(actual, (int, float)) and not isinstance(actual, bool),
            f"{label}: expected numeric measurement, got {actual!r}")
    actual_float = float(actual)
    expected_float = float(expected)
    tolerance = tolerance_for(mode, quantity, expected)
    error = abs(actual_float - expected_float)
    require(math.isfinite(actual_float) and error <= tolerance,
            f"{label}: measured={actual_float:.17g}, expected={expected_float:.17g}, "
            f"error={error:.6g}, tolerance={tolerance:.6g}")
    return {
        "quantity": label,
        "quantity_kind": quantity,
        "measurement_mode": mode,
        "measured": actual_float,
        "expected": expected_float,
        "error": error,
        "tolerance": tolerance,
    }


def assert_vector(actual: Any, expected, mode: str, label: str) -> list[dict[str, Any]]:
    require(isinstance(actual, list) and len(actual) == 3,
            f"{label}: expected three components, got {actual!r}")
    return [assert_near(actual[i], expected[i], mode, "position_mm", f"{label}[{'xyz'[i]}] [mm]")
            for i in range(3)]


def expected_metadata(mode: str) -> tuple[str, str, str, bool]:
    if mode == "exact":
        return "opencascade", "exact_brep", "OpenCascade_GProp", True
    return "manifold", "triangulated_solid", "mesh_integration", False


def check_measurement_payload(data: dict[str, Any], oracle: dict[str, Any], mode: str,
                              label: str) -> dict[str, Any]:
    kernel, representation, method, exact = expected_metadata(mode)
    require(data.get("kernel") == kernel, f"{label}: kernel={data.get('kernel')!r}, expected {kernel!r}")
    require(data.get("geometry_representation") == representation,
            f"{label}: representation={data.get('geometry_representation')!r}, expected {representation!r}")
    require(data.get("measurement_method") == method,
            f"{label}: method={data.get('measurement_method')!r}, expected {method!r}")
    require(data.get("exact") is exact, f"{label}: exact={data.get('exact')!r}, expected {exact}")
    require(data.get("units", {}).get("volume") == "mm^3", f"{label}: volume units missing/wrong")
    require(data.get("units", {}).get("mass") == "kg", f"{label}: mass units missing/wrong")
    measurements = [
        assert_near(data.get("volume_mm3"), oracle["volume_mm3"], mode, "volume_mm3",
                    f"{label} volume [mm^3]"),
        assert_near(data.get("surface_area_mm2"), oracle["surface_area_mm2"], mode, "surface_area_mm2",
                    f"{label} surface area [mm^2]"),
        assert_near(data.get("mass_kg"), oracle["mass_kg"], mode, "mass_kg",
                    f"{label} mass [kg]"),
    ]
    measurements.extend(assert_vector(data.get("center_of_mass_mm"), oracle["center_of_mass_mm"],
                                      mode, f"{label} centroid"))
    box = data.get("bounding_box_mm") or {}
    measurements.extend(assert_vector(box.get("min"), oracle["bounding_box_mm"]["min"],
                                      mode, f"{label} bounds.min"))
    measurements.extend(assert_vector(box.get("max"), oracle["bounding_box_mm"]["max"],
                                      mode, f"{label} bounds.max"))
    if exact:
        require(data.get("solid_count") == 1 and data.get("brep_valid") is True,
                f"{label}: expected one valid exact solid")
    else:
        require(data.get("watertight") is True and data.get("triangles", 0) > 0,
                f"{label}: expected a watertight triangulated solid")
    return {
        "representation": representation,
        "method": method,
        "volume_mm3": data.get("volume_mm3"),
        "surface_area_mm2": data.get("surface_area_mm2"),
        "mass_kg": data.get("mass_kg"),
        "center_of_mass_mm": data.get("center_of_mass_mm"),
        "bounding_box_mm": box,
        "triangles": data.get("triangles"),
        "comparisons": measurements,
    }


def post_measurement(client, spec: dict[str, Any], oracle: dict[str, Any], mode: str,
                     label: str, density: int = 2700) -> dict[str, Any]:
    response = client.post("/cad/mass-properties", json={"spec": spec, "density_kg_m3": density})
    require(response.status_code == 200,
            f"{label}: HTTP {response.status_code}, expected 200; body={response.text[:800]}")
    return check_measurement_payload(response.json(), oracle, mode, label)


def solid_measure_paths(value: Any, path: str = "$") -> list[str]:
    found: list[str] = []
    exact_keys = {
        "mass", "area", "bounds", "com", "center_of_mass", "centerofmass", "properties",
        "measurement", "derived_results", "derived_mesh", "solid", "solids", "solid_payload",
        "solid_count", "brep_valid", "watertight", "triangles", "mesh", "step", "step_data",
        "stl", "obj",
    }
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).lower()
            child_path = f"{path}.{key}"
            if (normalized in exact_keys or "volume" in normalized or "inertia" in normalized
                    or "centroid" in normalized or "mass" in normalized
                    or "center_of_mass" in normalized or "centerofmass" in normalized
                    or "surface_area" in normalized or "surfacearea" in normalized
                    or "bounding_box" in normalized or "boundingbox" in normalized
                    or normalized.startswith(("solid_", "step_", "mesh_", "stl_", "obj_"))
                    or normalized.endswith(("_solid", "_solids", "_step", "_mesh", "_stl", "_obj"))):
                found.append(child_path)
            found.extend(solid_measure_paths(child, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(solid_measure_paths(child, f"{path}[{index}]"))
    return found


def response_observation(response) -> dict[str, Any]:
    try:
        data = response.json()
    except ValueError:
        return {"status": response.status_code, "text": response.text[:500]}
    observed: dict[str, Any] = {"status": response.status_code}
    if isinstance(data, dict):
        if "detail" in data:
            observed["detail"] = data["detail"]
        source = data.get("measurement") if isinstance(data.get("measurement"), dict) else data
        for key in ("volume_mm3", "mass_kg", "center_of_mass_mm", "geometry_representation",
                    "measurement_method", "exact", "id", "revision", "total"):
            if key in source:
                observed[key] = source[key]
        if isinstance(data.get("system"), dict):
            observed["system_center_of_mass_mm"] = data["system"].get("center_of_mass_mm")
    return observed


def assert_open_refusal(response, label: str) -> dict[str, Any]:
    observed = response_observation(response)
    require(response.status_code == 422,
            f"{label}: expected HTTP 422 with no solid measures; observed={json.dumps(observed, default=str)}")
    require("open sketch perimeter" in response.text,
            f"{label}: 422 did not identify the open sketch perimeter; body={response.text[:800]}")
    leaked = solid_measure_paths(response.json())
    require(not leaked, f"{label}: 422 leaked solid measure fields {leaked}")
    require("volume_mm3" not in response.text and "mass_kg" not in response.text,
            f"{label}: 422 text contains serialized volume/mass measures")
    return observed


def multi_spec_with_open(open_first: bool) -> dict[str, Any]:
    open_item = {"label": "open-triangle", "spec": sketch_spec(closed=False), "density_kg_m3": 2700}
    closed_item = {"label": "closed-control", "spec": SECOND_SPEC, "density_kg_m3": 7850}
    return {"kind": "assembly", "items": [open_item, closed_item] if open_first else [closed_item, open_item]}


def byte_snapshot(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*") if path.is_file()
    }


def hashes(snapshot: dict[str, bytes]) -> dict[str, str]:
    return {name: hashlib.sha256(content).hexdigest() for name, content in sorted(snapshot.items())}


def changed_bytes(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    return sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))


@contextmanager
def isolated_client() -> Iterator[tuple[Any, Path, Any]]:
    with tempfile.TemporaryDirectory(prefix="f15-independent-") as directory:
        root = Path(directory)
        store = DocumentStore(root)
        with patch.object(cad, "DOCUMENT_STORE", store):
            with TestClient(cad.app, raise_server_exceptions=False) as client:
                yield client, root, store


def check_analytic_control() -> dict[str, Any]:
    # Fresh scalene, acute, counter-clockwise triangle: no axis-aligned edge and
    # no right angle. Squared side lengths and vertex dot products are exact.
    a, b, c = BASE_POINTS
    ab = (b[0] - a[0], b[1] - a[1])
    ac = (c[0] - a[0], c[1] - a[1])
    bc = (c[0] - b[0], c[1] - b[1])
    squared_sides = {ab[0]**2 + ab[1]**2, bc[0]**2 + bc[1]**2, ac[0]**2 + ac[1]**2}
    require(squared_sides == {F(4420), F(6032), F(8068)}, "fixture is not the intended scalene triangle")
    require(ab[0] * ac[0] + ab[1] * ac[1] > 0, "triangle is not acute at A")
    require((-ab[0]) * bc[0] + (-ab[1]) * bc[1] > 0, "triangle is not acute at B")
    require((-ac[0]) * (-bc[0]) + (-ac[1]) * (-bc[1]) > 0, "triangle is not acute at C")
    require(ab[0] * ac[1] - ab[1] * ac[0] == 5024, "shoelace cross product changed")
    require(BASE_ORACLE["volume_mm3"] == 22608 and BASE_ORACLE["surface_area_mm2"] > 0,
            "base analytic volume changed")
    require(TRANSLATED_ORACLE["volume_mm3"] == BASE_ORACLE["volume_mm3"],
            "XY translation changed analytic volume")
    require(MULTI_REPORT_ORACLE["volume_mm3"] == 32656, "multi-item volume changed")
    require(MULTI_REPORT_ORACLE["mass_kg"] == F(87449, 625000), "multi-item mass changed")
    require(MULTI_REPORT_ORACLE["center_of_mass_mm"] == (
        F(426793, 3342), F(-46736, 1671), F(3443, 1114)
    ), "multi-item mass-weighted centroid changed")
    # Detector sensitivity: a 1 mm^3 error and a synthetic solid-bearing refusal
    # must both be rejected by this runner's own assertions.
    try:
        assert_near(22609, 22608, "exact", "volume_mm3", "deliberate wrong volume")
    except CheckFailure:
        pass
    else:
        raise CheckFailure("volume comparator accepted a deliberate 1 mm^3 error")
    synthetic_leaks = solid_measure_paths({
        "measurement": {"volume_mm3": 22608, "bounds": [0, 1]},
        "com": [0, 0, 0], "solid_payload": "deliberate leak",
    })
    expected_leaks = {
        "$.measurement", "$.measurement.volume_mm3", "$.measurement.bounds",
        "$.com", "$.solid_payload",
    }
    require(expected_leaks.issubset(synthetic_leaks),
            "refusal scanner failed its synthetic solid-payload control")
    return {
        "preread_fixture_sha256": PREREAD_FIXTURE_SHA256,
        "twice_area_mm2": 5024,
        "area_mm2": 2512,
        "closed_volume_mm3": 22608,
        "closed_centroid_mm": ["151/3", "59/3", "9/2"],
        "translated_centroid_mm": ["2251/12", "-389/6", "9/2"],
        "nested_total_translation_mm": plain_vector(NESTED_TRANSLATION),
        "multi_volume_mm3": 32656,
        "multi_mass_kg": "87449/625000 = 0.1399184",
        "multi_mass_centroid_mm": ["426793/3342", "-46736/1671", "3443/1114"],
        "deliberate_wrong_volume_rejected": True,
        "synthetic_solid_refusal_rejected": True,
    }


def check_assembly_report(client, mode: str) -> dict[str, Any]:
    response = client.post("/cad/assembly-report", json={"spec": MULTI_SPEC})
    require(response.status_code == 200,
            f"multi-item assembly report: HTTP {response.status_code}; {response.text[:800]}")
    data = response.json()
    kernel, representation, method, exact = expected_metadata(mode)
    require(data.get("geometry_representation") == representation,
            f"assembly report representation={data.get('geometry_representation')!r}")
    require(data.get("measurement_method") == method,
            f"assembly report method={data.get('measurement_method')!r}")
    items = data.get("items") or []
    require(len(items) == 2, f"assembly report expected 2 items, got {len(items)}")
    comparisons: list[dict[str, Any]] = []
    for index, (item, oracle) in enumerate(zip(items, (BASE_ORACLE, SECOND_ORACLE))):
        require(item.get("geometry_representation") == representation,
                f"assembly item {index}: wrong representation")
        require(item.get("measurement_method") == method,
                f"assembly item {index}: wrong measurement method")
        comparisons.append(assert_near(item.get("volume_mm3"), oracle["volume_mm3"], mode,
                                       "volume_mm3", f"assembly item {index} volume [mm^3]"))
        comparisons.append(assert_near(item.get("mass_kg"), oracle["mass_kg"], mode,
                                       "mass_kg", f"assembly item {index} mass [kg]"))
        comparisons.extend(assert_vector(item.get("center_of_mass_mm"), oracle["center_of_mass_mm"],
                                         mode, f"assembly item {index} world centroid"))
    total = data.get("total") or {}
    require(total.get("count") == 2 and total.get("mass_complete") is True,
            "assembly report total is incomplete")
    comparisons.append(assert_near(total.get("volume_mm3"), 32656, mode, "volume_mm3",
                                   "assembly total volume [mm^3]"))
    comparisons.append(assert_near(total.get("mass_kg"), MULTI_REPORT_ORACLE["mass_kg"], mode,
                                   "mass_kg", "assembly total mass [kg]"))
    system = data.get("system") or {}
    comparisons.extend(assert_vector(system.get("center_of_mass_mm"),
                                     MULTI_REPORT_ORACLE["center_of_mass_mm"], mode,
                                     "assembly mass-weighted centroid"))
    comparisons.extend(assert_vector(system.get("bbox_min_mm"),
                                     MULTI_REPORT_ORACLE["bounding_box_mm"]["min"], mode,
                                     "assembly bounds.min"))
    comparisons.extend(assert_vector(system.get("bbox_max_mm"),
                                     MULTI_REPORT_ORACLE["bounding_box_mm"]["max"], mode,
                                     "assembly bounds.max"))
    return {
        "route": "/cad/assembly-report",
        "representation": representation,
        "method": method,
        "exact_kernel_host": cad.STEP_CAPABLE,
        "items": [{key: item.get(key) for key in (
            "label", "volume_mm3", "mass_kg", "center_of_mass_mm", "geometry_representation"
        )} for item in items],
        "total": total,
        "system_center_of_mass_mm": system.get("center_of_mass_mm"),
        "comparisons": comparisons,
    }


def check_document_open_read_and_extrusion_control() -> dict[str, Any]:
    with isolated_client() as (client, root, store):
        document = store.create("Legacy open scalene drawing", sketch_spec(closed=False), None, 2700)
        url = f"/cad/documents/{document['id']}"
        before = byte_snapshot(root)
        reopened = client.get(url)
        reopened_data = reopened.json()
        require(reopened.status_code == 200 and reopened_data["spec"]["closed"] is False
                and "measurement" not in reopened_data,
                "legacy open drawing did not reopen cleanly without a solid measurement")
        response = client.post(url + "/extrusion", json={
            "expected_revision": document["revision"], "thickness": 9,
        })
        after = byte_snapshot(root)
        changed = changed_bytes(before, after)
        observed = response_observation(response)
        if response.status_code == 422:
            assert_open_refusal(response, "legacy open document extrusion")
        require(response.status_code == 422 and not changed,
                f"editor extrusion control failed: observed={observed}, changed={changed}")
        return {"legacy_read_status": reopened.status_code, "extrusion": observed,
                "saved_bytes_unchanged": True, "file_sha256": hashes(before)}


def check_document_open_measurement() -> dict[str, Any]:
    with isolated_client() as (client, root, store):
        document = store.create("Open drawing measurement", sketch_spec(closed=False), None, 2700)
        before = byte_snapshot(root)
        response = client.post(
            f"/cad/documents/{document['id']}/mass-properties",
            params={"expected_revision": document["revision"]},
        )
        after = byte_snapshot(root)
        changed = changed_bytes(before, after)
        observed = response_observation(response)
        require(response.status_code == 422 and not changed,
                "saved open measurement must return 422 and leave every file byte-identical; "
                f"observed={json.dumps(observed, default=str)}, changed_files={changed}, "
                f"before_sha256={hashes(before)}, after_sha256={hashes(after)}")
        assert_open_refusal(response, "saved open document mass-properties")
        return {"response": observed, "saved_bytes_unchanged": True,
                "file_sha256": hashes(before)}


def check_document_legacy_closed_default(mode: str) -> dict[str, Any]:
    legacy_spec = sketch_spec(include_closed=False)  # historical records default closed=True
    with isolated_client() as (client, root, store):
        document = store.create("Legacy closed drawing without flag", legacy_spec, None, 2700)
        url = f"/cad/documents/{document['id']}"
        reopened = client.get(url)
        require(reopened.status_code == 200, "legacy closed drawing did not reopen")
        response = client.post(url + "/mass-properties", params={"expected_revision": document["revision"]})
        require(response.status_code == 200,
                f"legacy closed document measurement failed: {response.status_code} {response.text[:800]}")
        data = response.json()
        measured = check_measurement_payload(data["measurement"], BASE_ORACLE, mode,
                                             "legacy closed document")
        stored = client.get(url).json()
        require("closed" not in stored["spec"] and stored["spec"]["points"] == legacy_spec["points"],
                "measuring a legacy closed drawing rewrote its authored sketch")
        return {"legacy_closed_flag_absent": True, "measurement": measured,
                "source_revision": data.get("source_revision")}


def check_validated_create_open() -> dict[str, Any]:
    with isolated_client() as (client, root, _store):
        response = client.post("/cad/documents", json={
            "name": "Rejected open scalene",
            "spec": sketch_spec(closed=False),
            "density_kg_m3": 2700,
            "validate_geometry": True,
        })
        json_files = sorted(path.name for path in root.glob("*.json"))
        observed = response_observation(response)
        require(response.status_code == 422 and not json_files,
                f"validated save accepted open profile or wrote JSON: observed={observed}, files={json_files}")
        assert_open_refusal(response, "validated create with open profile")
        return {"response": observed, "json_files_written": json_files}


def runtime_metadata(product_root: Path, backend: str) -> dict[str, Any]:
    packages = ["fastapi", "starlette", "httpx2", "trimesh", "manifold3d", "numpy", "shapely"]
    if backend == "exact":
        packages += ["cadquery", "cadquery-ocp"]
    versions: dict[str, str | None] = {}
    for package in packages:
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "packages": versions,
        "ld_library_path": os.environ.get("LD_LIBRARY_PATH"),
        "product_main_py_sha256": hashlib.sha256(
            (product_root / "cad_service" / "main.py").read_bytes()
        ).hexdigest(),
    }


def verify_revision_and_backend(product_root: Path, expected_sha: str, backend: str) -> dict[str, Any]:
    actual_sha = subprocess.check_output(
        ["git", "-C", str(product_root), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual_sha != expected_sha:
        raise SetupFailure(f"product HEAD {actual_sha} != required {expected_sha}")
    dirty = subprocess.check_output(
        ["git", "-C", str(product_root), "status", "--porcelain", "--", "cad_service"], text=True
    ).strip()
    if dirty:
        raise SetupFailure(f"product cad_service is dirty; refusing contaminated measurement:\n{dirty}")
    if backend == "exact":
        if not (cad.STEP_CAPABLE and cad.cq is not None and cad.KERNEL == "opencascade"):
            raise SetupFailure(
                "exact backend requested but OpenCascade did not load; this is an unavailable "
                f"check, not a fallback pass: STEP_CAPABLE={cad.STEP_CAPABLE}, detail={cad._KERNEL_DETAIL}"
            )
    else:
        if importlib.util.find_spec("cadquery") is not None:
            raise SetupFailure("mesh environment unexpectedly contains cadquery; use a separate mesh venv")
        if cad.STEP_CAPABLE or cad.cq is not None or cad.KERNEL != "manifold":
            raise SetupFailure("mesh backend requested but service selected an exact/other backend")
    return {
        "expected_sha": expected_sha,
        "actual_sha": actual_sha,
        "cad_service_dirty": False,
        "requested_backend": backend,
        "step_capable": bool(cad.STEP_CAPABLE),
        "kernel": cad.KERNEL,
        "kernel_detail": cad._KERNEL_DETAIL,
    }


def run_checks(backend: str) -> list[dict[str, Any]]:
    def closed_control():
        with isolated_client() as (client, _root, _store):
            return post_measurement(client, sketch_spec(), BASE_ORACLE, backend,
                                    "closed scalene passing control")

    def reversed_control():
        with isolated_client() as (client, _root, _store):
            return post_measurement(client, sketch_spec(tuple(reversed(BASE_POINTS))),
                                    REVERSED_ORACLE, backend, "closed reversed-winding control")

    def translated_control():
        with isolated_client() as (client, _root, _store):
            return post_measurement(client, sketch_spec(TRANSLATED_POINTS), TRANSLATED_ORACLE,
                                    backend, "closed fractional XY-translated profile")

    def nested_control():
        with isolated_client() as (client, _root, _store):
            return post_measurement(client, nested_spec(sketch_spec()), NESTED_ORACLE,
                                    backend, "closed nested translate + single assembly")

    def open_refusal(spec: dict[str, Any], label: str):
        with isolated_client() as (client, _root, _store):
            response = client.post("/cad/mass-properties", json={"spec": spec, "density_kg_m3": 2700})
            return assert_open_refusal(response, label)

    def multi_mass_closed():
        with isolated_client() as (client, _root, _store):
            observed = post_measurement(client, MULTI_SPEC, MULTI_MASS_ROUTE_ORACLE, "mesh",
                                        "multi-item mass-properties common density")
            observed["route_note"] = (
                "Multi-body /cad/mass-properties intentionally concatenates meshes even on an "
                "exact host; exact per-item multi-body authority is checked via /cad/assembly-report."
            )
            observed["exact_kernel_host"] = bool(cad.STEP_CAPABLE)
            return observed

    def multi_mass_open(open_first: bool):
        with isolated_client() as (client, _root, _store):
            response = client.post("/cad/mass-properties", json={
                "spec": multi_spec_with_open(open_first), "density_kg_m3": 2700,
            })
            return assert_open_refusal(response, f"multi-item mass-properties open_first={open_first}")

    def multi_report_open(open_first: bool):
        with isolated_client() as (client, _root, _store):
            response = client.post("/cad/assembly-report", json={"spec": multi_spec_with_open(open_first)})
            return assert_open_refusal(response, f"multi-item assembly-report open_first={open_first}")

    checks = [
        ("analytic_pre_read_and_detector_control", check_analytic_control),
        ("closed_scalene_passing_control", closed_control),
        ("closed_reversed_winding_control", reversed_control),
        ("closed_fractional_xy_translation", translated_control),
        ("closed_nested_placement", nested_control),
        ("open_direct_returns_422_without_solid_measures",
         lambda: open_refusal(sketch_spec(closed=False), "direct open scalene")),
        ("open_fractional_xy_translation_returns_422",
         lambda: open_refusal(sketch_spec(TRANSLATED_POINTS, closed=False), "translated open scalene")),
        ("open_nested_placement_returns_422",
         lambda: open_refusal(nested_spec(sketch_spec(closed=False)), "nested open scalene")),
        ("multi_item_mass_route_closed_mesh_control", multi_mass_closed),
        ("multi_item_assembly_report_closed_control", lambda: isolated_assembly_report(backend)),
        ("multi_item_mass_route_open_first", lambda: multi_mass_open(True)),
        ("multi_item_mass_route_open_second", lambda: multi_mass_open(False)),
        ("multi_item_assembly_report_open_first", lambda: multi_report_open(True)),
        ("multi_item_assembly_report_open_second", lambda: multi_report_open(False)),
        ("legacy_open_read_and_editor_extrusion_control", check_document_open_read_and_extrusion_control),
        ("saved_open_measurement_refuses_and_preserves_bytes", check_document_open_measurement),
        ("legacy_closed_default_still_measures", lambda: check_document_legacy_closed_default(backend)),
        ("validated_save_rejects_open_without_json", check_validated_create_open),
    ]
    results: list[dict[str, Any]] = []
    for name, function in checks:
        started = time.perf_counter()
        try:
            observation = function()
        except Exception as exc:  # continue to expose the whole failure matrix
            elapsed = time.perf_counter() - started
            results.append({
                "name": name, "status": "FAIL", "seconds": round(elapsed, 6),
                "error_type": type(exc).__name__, "error": str(exc),
            })
            print(f"FAIL {name}: {exc}", flush=True)
        else:
            elapsed = time.perf_counter() - started
            results.append({
                "name": name, "status": "PASS", "seconds": round(elapsed, 6),
                "observation": observation,
            })
            print(f"PASS {name} ({elapsed:.3f}s)", flush=True)
    return results


def isolated_assembly_report(mode: str) -> dict[str, Any]:
    with isolated_client() as (client, _root, _store):
        return check_assembly_report(client, mode)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-root", type=Path, default=Path.cwd())
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--backend", choices=("exact", "mesh"), required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    product_root = args.product_root.resolve()
    started = time.perf_counter()
    report: dict[str, Any] = {
        "task": "1.016",
        "defect": "F15",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "preread_fixture_sha256": PREREAD_FIXTURE_SHA256,
        "inputs": {
            "base_closed": sketch_spec(),
            "translated_closed": sketch_spec(TRANSLATED_POINTS),
            "nested_closed": nested_spec(sketch_spec()),
            "multi_item": MULTI_SPEC,
            "open_direct": sketch_spec(closed=False),
        },
        "tolerances": TOLERANCES,
    }
    try:
        os.chdir(product_root)
        sys.path.insert(0, str(product_root))
        global cad, TestClient, DocumentStore
        cad = importlib.import_module("cad_service.main")
        TestClient = importlib.import_module("fastapi.testclient").TestClient
        DocumentStore = importlib.import_module("cad_service.documents").DocumentStore
        report["revision_backend"] = verify_revision_and_backend(
            product_root, args.expected_sha, args.backend
        )
        report["runtime"] = runtime_metadata(product_root, args.backend)
    except Exception as exc:
        report["setup_error"] = f"{type(exc).__name__}: {exc}"
        report["summary"] = {"exit_code": 2}
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(f"SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    results = run_checks(args.backend)
    passed = sum(result["status"] == "PASS" for result in results)
    failed = len(results) - passed
    report["results"] = results
    report["summary"] = {
        "checks": len(results), "passed": passed, "failed": failed,
        "seconds": round(time.perf_counter() - started, 6),
        "exit_code": 0 if failed == 0 else 1,
    }
    encoded = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded)
    print(f"SUMMARY sha={args.expected_sha} backend={args.backend} "
          f"passed={passed} failed={failed} exit={report['summary']['exit_code']}")
    return report["summary"]["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
