#!/usr/bin/env python3
"""Independent 8-corner world-space bounds reference and F05 verification harness.

Job: 1.021 (P21 — Build independent world bounds controls, technical evidence for 4.001)
Pinned review input: PR #48 at 86967f4b900bfefca1635a841a4810d6dd13e23f
Defect covered: F05 (Assembly bounds ignore part placement)

Design & independence:
- Pure Python standard-library 8-corner world-space reference oracle.
- Does NOT import or read ``scripts/verify_assembly_bounds_018.py`` or
  ``cad_service/bounds.py`` to compute expected bounds.
- Evaluates the assembly world-frame placement convention from first principles:
      p_world = T(x, y, z) @ Rz(rz) @ Ry(ry) @ Rx(rx) @ p_local
  with lengths in millimetres (mm) and angles in degrees (deg), transforming
  all 8 corners of each local axis-aligned box into world space and merging
  them order-independently.
- Runs isolated checks in temporary sparse checkouts (no mutation of the repo):
    1. Pure-Python 8-corner oracle self-checks & analytic expectations.
    2. Built-in meaningful failure controls (F05 local-bounds trap, wrong Euler
       order, wrong translation/rotation order).
    3. Native C++ ``src/Assembly/WorldBounds.hpp`` parity via an independent
       C++20 driver compiled with ``g++`` (if ``g++`` is available).
    4. Live CAD service HTTP checks (``/cad/assembly-report``,
       ``/cad/assembly-bounds`` with ``include_vertices`` true/false, binary
       STL ``/cad/export`` vertex verification, malformed HTTP 422 controls,
       and ``origin/main`` F05 failure reproduction) via ``--service-python``,
       current interpreter (if mesh deps installed), or ``--url``.
    5. Static source vs. prebuilt artifact audit for the F05 dashboard display
       (``webui/src/components/CadWorkbench.tsx`` vs. ``webui/dist/index.html``)
       and non-finite placement input handling.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

PINNED_PR48_SHA = "86967f4b900bfefca1635a841a4810d6dd13e23f"
BASELINE_MAIN_SHA = "3d753bb174c902f7de9cc3dc02c317d8dab2e944"
REPO_ROOT = Path(__file__).resolve().parents[2]

Vec3 = Tuple[float, float, float]
Mat3 = Tuple[Vec3, Vec3, Vec3]


# ---------------------------------------------------------------------------
# Independent pure-Python 8-corner world-space reference oracle
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LocalBox:
    """Axis-aligned local bounding box [lo, hi] in millimetres."""

    lo: Vec3
    hi: Vec3

    @classmethod
    def centered(cls, length: float, width: float, height: float) -> "LocalBox":
        if length <= 0.0 or width <= 0.0 or height <= 0.0:
            raise ValueError("box extents must be positive millimetres")
        return cls(
            lo=(-length / 2.0, -width / 2.0, -height / 2.0),
            hi=(length / 2.0, width / 2.0, height / 2.0),
        )

    @property
    def size(self) -> Vec3:
        return (
            self.hi[0] - self.lo[0],
            self.hi[1] - self.lo[1],
            self.hi[2] - self.lo[2],
        )

    def eight_corners(self) -> List[Vec3]:
        """Return all 8 vertices of the axis-aligned box in local coordinates."""
        xs = (self.lo[0], self.hi[0])
        ys = (self.lo[1], self.hi[1])
        zs = (self.lo[2], self.hi[2])
        return [(x, y, z) for x in xs for y in ys for z in zs]


@dataclass(frozen=True)
class Placement:
    """Rigid placement in assembly_world frame: translation [mm], angles [deg]."""

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    rx: float = 0.0
    ry: float = 0.0
    rz: float = 0.0


@dataclass(frozen=True)
class Envelope:
    """World-frame axis-aligned bounding envelope in millimetres."""

    min_mm: Vec3
    max_mm: Vec3
    size_mm: Vec3
    center_mm: Vec3
    diagonal_mm: float

    @classmethod
    def from_extents(cls, lo: Vec3, hi: Vec3) -> "Envelope":
        size = (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
        center = (
            0.5 * (lo[0] + hi[0]),
            0.5 * (lo[1] + hi[1]),
            0.5 * (lo[2] + hi[2]),
        )
        diag = math.sqrt(size[0] ** 2 + size[1] ** 2 + size[2] ** 2)
        return cls(
            min_mm=lo,
            max_mm=hi,
            size_mm=size,
            center_mm=center,
            diagonal_mm=diag,
        )

    def rounded(self, decimals: int = 4) -> Dict[str, Any]:
        return {
            "min_mm": [round(v, decimals) for v in self.min_mm],
            "max_mm": [round(v, decimals) for v in self.max_mm],
            "size_mm": [round(v, decimals) for v in self.size_mm],
            "center_mm": [round(v, decimals) for v in self.center_mm],
            "diagonal_mm": round(self.diagonal_mm, decimals),
        }

    def contains_point(self, p: Vec3, tol: float = 1e-9) -> bool:
        return (
            self.min_mm[0] - tol <= p[0] <= self.max_mm[0] + tol
            and self.min_mm[1] - tol <= p[1] <= self.max_mm[1] + tol
            and self.min_mm[2] - tol <= p[2] <= self.max_mm[2] + tol
        )


def _mat3_mul(a: Mat3, b: Mat3) -> Mat3:
    rows: List[Vec3] = []
    for i in range(3):
        rows.append(
            (
                a[i][0] * b[0][0] + a[i][1] * b[1][0] + a[i][2] * b[2][0],
                a[i][0] * b[0][1] + a[i][1] * b[1][1] + a[i][2] * b[2][1],
                a[i][0] * b[0][2] + a[i][1] * b[1][2] + a[i][2] * b[2][2],
            )
        )
    return (rows[0], rows[1], rows[2])


def _mat3_vec(m: Mat3, v: Vec3) -> Vec3:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def rotation_matrix_xyz(rx_deg: float, ry_deg: float, rz_deg: float) -> Mat3:
    """Right-handed rotation R = Rz(rz) @ Ry(ry) @ Rx(rx) (degrees)."""
    ax = math.radians(rx_deg)
    ay = math.radians(ry_deg)
    az = math.radians(rz_deg)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)

    rx: Mat3 = ((1.0, 0.0, 0.0), (0.0, cx, -sx), (0.0, sx, cx))
    ry: Mat3 = ((cy, 0.0, sy), (0.0, 1.0, 0.0), (-sy, 0.0, cy))
    rz: Mat3 = ((cz, -sz, 0.0), (sz, cz, 0.0), (0.0, 0.0, 1.0))
    return _mat3_mul(_mat3_mul(rz, ry), rx)


def rotation_matrix_zyx_wrong(rx_deg: float, ry_deg: float, rz_deg: float) -> Mat3:
    """Intentionally wrong Euler order Rx @ Ry @ Rz for negative control."""
    ax = math.radians(rx_deg)
    ay = math.radians(ry_deg)
    az = math.radians(rz_deg)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)

    rx: Mat3 = ((1.0, 0.0, 0.0), (0.0, cx, -sx), (0.0, sx, cx))
    ry: Mat3 = ((cy, 0.0, sy), (0.0, 1.0, 0.0), (-sy, 0.0, cy))
    rz: Mat3 = ((cz, -sz, 0.0), (sz, cz, 0.0), (0.0, 0.0, 1.0))
    return _mat3_mul(_mat3_mul(rx, ry), rz)


def transform_point(p: Vec3, placement: Placement, mode: str = "reference") -> Vec3:
    """Map a local point (mm) into world space under the requested mode.

    Modes:
    - ``reference``: exact world = T(x, y, z) @ Rz(rz) @ Ry(ry) @ Rx(rx) @ p
    - ``f05-local-bug``: reproduces F05 by dropping placement completely (returns p)
    - ``wrong-euler``: applies Rx @ Ry @ Rz instead of Rz @ Ry @ Rx
    - ``wrong-tr``: applies R @ (p + t) instead of (R @ p) + t
    """
    if mode == "f05-local-bug":
        return p
    if mode == "wrong-euler":
        r = rotation_matrix_zyx_wrong(placement.rx, placement.ry, placement.rz)
        rp = _mat3_vec(r, p)
        return (rp[0] + placement.x, rp[1] + placement.y, rp[2] + placement.z)
    if mode == "wrong-tr":
        r = rotation_matrix_xyz(placement.rx, placement.ry, placement.rz)
        shifted = (p[0] + placement.x, p[1] + placement.y, p[2] + placement.z)
        return _mat3_vec(r, shifted)
    if mode != "reference":
        raise ValueError(f"unknown transform mode: {mode}")
    r = rotation_matrix_xyz(placement.rx, placement.ry, placement.rz)
    rp = _mat3_vec(r, p)
    return (rp[0] + placement.x, rp[1] + placement.y, rp[2] + placement.z)


def world_envelope_from_eight_corners(
    box: LocalBox, placement: Placement, mode: str = "reference"
) -> Tuple[Envelope, List[Vec3]]:
    """Compute world-frame AABB from the 8 transformed corners of a local box."""
    corners = [transform_point(c, placement, mode=mode) for c in box.eight_corners()]
    lo = (
        min(c[0] for c in corners),
        min(c[1] for c in corners),
        min(c[2] for c in corners),
    )
    hi = (
        max(c[0] for c in corners),
        max(c[1] for c in corners),
        max(c[2] for c in corners),
    )
    return Envelope.from_extents(lo, hi), corners


def merge_envelopes(envelopes: Sequence[Envelope]) -> Envelope:
    """Order-independent union AABB of one or more world envelopes."""
    if not envelopes:
        raise ValueError("cannot merge empty envelope list")
    lo = (
        min(e.min_mm[0] for e in envelopes),
        min(e.min_mm[1] for e in envelopes),
        min(e.min_mm[2] for e in envelopes),
    )
    hi = (
        max(e.max_mm[0] for e in envelopes),
        max(e.max_mm[1] for e in envelopes),
        max(e.max_mm[2] for e in envelopes),
    )
    return Envelope.from_extents(lo, hi)


def expand_spec_occurrences(
    spec: Dict[str, Any],
) -> List[Tuple[str, LocalBox, Placement]]:
    """Expand an AssemblySpec JSON dict into (label, local_box, placement) tuples.

    Supports BoxSpec, SphereSpec (bounding cube), CylinderSpec (bounding prism),
    TranslateSpec wrapping a supported spec, nested AssemblySpec, and linear /
    polar ItemPattern expansion matching the API schema.
    """
    if spec.get("kind") != "assembly":
        raise ValueError(f"expected assembly spec, got {spec.get('kind')!r}")
    out: List[Tuple[str, LocalBox, Placement]] = []
    for idx, item in enumerate(spec.get("items", [])):
        base_label = item.get("label") or f"item-{idx}"
        local_box = _local_box_of_spec(item["spec"])
        base = Placement(
            x=float(item.get("x", 0.0)),
            y=float(item.get("y", 0.0)),
            z=float(item.get("z", 0.0)),
            rx=float(item.get("rx", 0.0)),
            ry=float(item.get("ry", 0.0)),
            rz=float(item.get("rz", 0.0)),
        )
        pat = item.get("pattern")
        if pat is None:
            out.append((base_label, local_box, base))
            continue
        count = int(pat["count"])
        mode = pat.get("mode", "polar")
        for k in range(count):
            if mode == "polar":
                ang_deg = float(pat.get("start_deg", 0.0)) + 360.0 * k / count
                ang_rad = math.radians(ang_deg)
                rad = float(pat.get("radius", 0.0))
                placed = Placement(
                    x=base.x + rad * math.cos(ang_rad),
                    y=base.y + rad * math.sin(ang_rad),
                    z=base.z,
                    rx=base.rx,
                    ry=base.ry,
                    rz=base.rz + ang_deg,
                )
            elif mode == "linear":
                placed = Placement(
                    x=base.x + k * float(pat.get("dx", 0.0)),
                    y=base.y + k * float(pat.get("dy", 0.0)),
                    z=base.z + k * float(pat.get("dz", 0.0)),
                    rx=base.rx,
                    ry=base.ry,
                    rz=base.rz,
                )
            else:
                raise ValueError(f"unsupported pattern mode: {mode!r}")
            out.append((f"{base_label} #{k + 1}", local_box, placed))
    return out


def _local_box_of_spec(spec: Dict[str, Any]) -> LocalBox:
    kind = spec.get("kind")
    if kind == "box":
        return LocalBox.centered(
            float(spec.get("length", 10.0)),
            float(spec.get("width", 10.0)),
            float(spec.get("height", 10.0)),
        )
    if kind == "sphere":
        r = float(spec.get("radius", 5.0))
        return LocalBox.centered(2.0 * r, 2.0 * r, 2.0 * r)
    if kind == "cylinder":
        r = float(spec.get("radius", 5.0))
        h = float(spec.get("height", 10.0))
        return LocalBox.centered(2.0 * r, 2.0 * r, h)
    if kind == "translate":
        inner = _local_box_of_spec(spec["spec"])
        dx = float(spec.get("x", 0.0))
        dy = float(spec.get("y", 0.0))
        dz = float(spec.get("z", 0.0))
        return LocalBox(
            lo=(inner.lo[0] + dx, inner.lo[1] + dy, inner.lo[2] + dz),
            hi=(inner.hi[0] + dx, inner.hi[1] + dy, inner.hi[2] + dz),
        )
    if kind == "assembly":
        sub_occ = expand_spec_occurrences(spec)
        sub_envs = [
            world_envelope_from_eight_corners(lb, pl)[0] for _, lb, pl in sub_occ
        ]
        merged = merge_envelopes(sub_envs)
        return LocalBox(lo=merged.min_mm, hi=merged.max_mm)
    raise ValueError(f"unsupported geometry kind in 8-corner oracle: {kind!r}")


def reference_assembly_envelope(
    spec: Dict[str, Any], mode: str = "reference"
) -> Tuple[Envelope, List[Dict[str, Any]]]:
    """Compute world envelope & per-occurrence envelopes via 8-corner transforms."""
    occs = expand_spec_occurrences(spec)
    occ_records: List[Dict[str, Any]] = []
    envs: List[Envelope] = []
    for label, local_box, placement in occs:
        env, corners = world_envelope_from_eight_corners(local_box, placement, mode=mode)
        envs.append(env)
        occ_records.append(
            {
                "label": label,
                "local_box": local_box,
                "placement": placement,
                "world_envelope": env,
                "world_corners": corners,
            }
        )
    total = merge_envelopes(envs)
    return total, occ_records


# ---------------------------------------------------------------------------
# Fixtures (exact inputs required by 1.021 and F05 closure criteria)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BoundsFixture:
    name: str
    description: str
    spec: Dict[str, Any]
    exact_expected_min_mm: Optional[Vec3] = None
    exact_expected_max_mm: Optional[Vec3] = None
    exact_expected_size_mm: Optional[Vec3] = None
    expected_volume_mm3: Optional[float] = None
    is_box_exact: bool = True  # True when mesh vertices == 8 box corners (exact match)


def build_fixtures() -> List[BoundsFixture]:
    cube_a = {
        "label": "cube_a",
        "spec": {"kind": "box", "length": 10.0, "width": 10.0, "height": 10.0},
        "x": 0.0,
        "y": 0.0,
        "z": 0.0,
    }
    cube_b = {
        "label": "cube_b",
        "spec": {"kind": "box", "length": 10.0, "width": 10.0, "height": 10.0},
        "x": 100.0,
        "y": 0.0,
        "z": 0.0,
    }
    block_20_10_5 = {"kind": "box", "length": 20.0, "width": 10.0, "height": 5.0}

    return [
        BoundsFixture(
            name="origin_single_cube_control",
            description="Passing control (F05): single 10 mm cube at origin (0, 0, 0)",
            spec={"kind": "assembly", "items": [cube_a]},
            exact_expected_min_mm=(-5.0, -5.0, -5.0),
            exact_expected_max_mm=(5.0, 5.0, 5.0),
            exact_expected_size_mm=(10.0, 10.0, 10.0),
            expected_volume_mm3=1000.0,
        ),
        BoundsFixture(
            name="two_cubes_x_minus5_to_105",
            description="F05 core fixture: two 10 mm cubes at x = 0 and x = 100 mm -> x = -5..105 mm",
            spec={"kind": "assembly", "items": [cube_a, cube_b]},
            exact_expected_min_mm=(-5.0, -5.0, -5.0),
            exact_expected_max_mm=(105.0, 5.0, 5.0),
            exact_expected_size_mm=(110.0, 10.0, 10.0),
            expected_volume_mm3=2000.0,
        ),
        BoundsFixture(
            name="two_cubes_insertion_reversed",
            description="Insertion reversal control: [cube_b @ x=100, cube_a @ x=0] -> identical envelope",
            spec={"kind": "assembly", "items": [cube_b, cube_a]},
            exact_expected_min_mm=(-5.0, -5.0, -5.0),
            exact_expected_max_mm=(105.0, 5.0, 5.0),
            exact_expected_size_mm=(110.0, 10.0, 10.0),
            expected_volume_mm3=2000.0,
        ),
        BoundsFixture(
            name="block_20x10x5_rz_90deg",
            description="90 deg Z-rotated 20x10x5 mm block -> X/Y swapped to 10x20x5 mm, volume 1000 mm^3",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "block_rz90",
                        "spec": block_20_10_5,
                        "x": 0.0,
                        "y": 0.0,
                        "z": 0.0,
                        "rz": 90.0,
                    }
                ],
            },
            exact_expected_min_mm=(-5.0, -10.0, -2.5),
            exact_expected_max_mm=(5.0, 10.0, 2.5),
            exact_expected_size_mm=(10.0, 20.0, 5.0),
            expected_volume_mm3=1000.0,
        ),
        BoundsFixture(
            name="block_20x10x5_ry_90deg",
            description="90 deg Y-rotated 20x10x5 mm block -> X/Z swapped to 5x10x20 mm",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "block_ry90",
                        "spec": block_20_10_5,
                        "ry": 90.0,
                    }
                ],
            },
            exact_expected_min_mm=(-2.5, -5.0, -10.0),
            exact_expected_max_mm=(2.5, 5.0, 10.0),
            exact_expected_size_mm=(5.0, 10.0, 20.0),
            expected_volume_mm3=1000.0,
        ),
        BoundsFixture(
            name="block_20x10x5_rx_90deg",
            description="90 deg X-rotated 20x10x5 mm block -> Y/Z swapped to 20x5x10 mm",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "block_rx90",
                        "spec": block_20_10_5,
                        "rx": 90.0,
                    }
                ],
            },
            exact_expected_min_mm=(-10.0, -2.5, -5.0),
            exact_expected_max_mm=(10.0, 2.5, 5.0),
            exact_expected_size_mm=(20.0, 5.0, 10.0),
            expected_volume_mm3=1000.0,
        ),
        BoundsFixture(
            name="block_20x10x5_rz_90deg_translated",
            description="90 deg Z-rotated + translated to (30, -15, 7) mm -> verifies T @ Rz order",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "block_tr",
                        "spec": block_20_10_5,
                        "x": 30.0,
                        "y": -15.0,
                        "z": 7.0,
                        "rz": 90.0,
                    }
                ],
            },
            exact_expected_min_mm=(25.0, -25.0, 4.5),
            exact_expected_max_mm=(35.0, -5.0, 9.5),
            exact_expected_size_mm=(10.0, 20.0, 5.0),
            expected_volume_mm3=1000.0,
        ),
        BoundsFixture(
            name="block_20x10x5_compound_euler_30_45_60",
            description="Compound Euler rx=30, ry=45, rz=60 deg at (12, -8, 4) mm -> verifies Rz @ Ry @ Rx",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "block_euler",
                        "spec": block_20_10_5,
                        "x": 12.0,
                        "y": -8.0,
                        "z": 4.0,
                        "rx": 30.0,
                        "ry": 45.0,
                        "rz": 60.0,
                    }
                ],
            },
            expected_volume_mm3=1000.0,
        ),
        BoundsFixture(
            name="linear_pattern_4_cubes_dx25",
            description="F05 pattern fixture: 4x 10 mm cubes linear dx=25 mm -> x = -5..80 mm (width 85 mm)",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "rail_cube",
                        "spec": {"kind": "box", "length": 10.0, "width": 10.0, "height": 10.0},
                        "pattern": {"mode": "linear", "count": 4, "dx": 25.0, "dy": 0.0, "dz": 0.0},
                    }
                ],
            },
            exact_expected_min_mm=(-5.0, -5.0, -5.0),
            exact_expected_max_mm=(80.0, 5.0, 5.0),
            exact_expected_size_mm=(85.0, 10.0, 10.0),
            expected_volume_mm3=4000.0,
        ),
        BoundsFixture(
            name="polar_pattern_4_blocks_r40",
            description="F05 polar pattern fixture: 4x 20x10x5 mm blocks on r=40 mm -> 100x100x5 mm",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "lug",
                        "spec": block_20_10_5,
                        "pattern": {"mode": "polar", "count": 4, "radius": 40.0, "start_deg": 0.0},
                    }
                ],
            },
            exact_expected_min_mm=(-50.0, -50.0, -2.5),
            exact_expected_max_mm=(50.0, 50.0, 2.5),
            exact_expected_size_mm=(100.0, 100.0, 5.0),
            expected_volume_mm3=4000.0,
        ),
        BoundsFixture(
            name="local_offset_then_rz_90deg",
            description="Non-origin local box ([5..15, -5..5, -5..5]) rotated rz=90 -> [-5..5, 5..15, -5..5]",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "offset_cube",
                        "spec": {
                            "kind": "translate",
                            "spec": {"kind": "box", "length": 10.0, "width": 10.0, "height": 10.0},
                            "x": 10.0,
                            "y": 0.0,
                            "z": 0.0,
                        },
                        "rz": 90.0,
                    }
                ],
            },
            exact_expected_min_mm=(-5.0, 5.0, -5.0),
            exact_expected_max_mm=(5.0, 15.0, 5.0),
            exact_expected_size_mm=(10.0, 10.0, 10.0),
            expected_volume_mm3=1000.0,
        ),
        BoundsFixture(
            name="nested_assembly_rotated_rz_90deg",
            description="Nested two-cube subassembly rotated rz=90 at (10, 20, 0) -> [5..15, 15..125, -5..5]",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "subassembly",
                        "spec": {"kind": "assembly", "items": [cube_a, cube_b]},
                        "x": 10.0,
                        "y": 20.0,
                        "z": 0.0,
                        "rz": 90.0,
                    }
                ],
            },
            exact_expected_min_mm=(5.0, 15.0, -5.0),
            exact_expected_max_mm=(15.0, 125.0, 5.0),
            exact_expected_size_mm=(10.0, 110.0, 10.0),
            expected_volume_mm3=2000.0,
        ),
        BoundsFixture(
            name="polar_tilted_rx90_start30",
            description="Polar pattern with rx=90, start_deg=30, base=(5,-5,2) -> verifies combined rotation",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "tilted_lug",
                        "spec": block_20_10_5,
                        "x": 5.0,
                        "y": -5.0,
                        "z": 2.0,
                        "rx": 90.0,
                        "pattern": {"mode": "polar", "count": 4, "radius": 30.0, "start_deg": 30.0},
                    }
                ],
            },
            expected_volume_mm3=4000.0,
        ),
        BoundsFixture(
            name="sphere_r10_rz45_tightness_control",
            description="Non-box solid: r=10 mm sphere rotated 45 deg -> vertex AABB <= 8-corner AABB",
            spec={
                "kind": "assembly",
                "items": [
                    {
                        "label": "ball",
                        "spec": {"kind": "sphere", "radius": 10.0},
                        "rz": 45.0,
                    }
                ],
            },
            is_box_exact=False,
        ),
    ]


# ---------------------------------------------------------------------------
# Helpers: comparison, formatting, sparse checkout, binary STL parsing
# ---------------------------------------------------------------------------


def max_vec_delta(a: Sequence[float], b: Sequence[float]) -> float:
    return max(abs(float(x) - float(y)) for x, y in zip(a, b))


def check_envelope_match(
    expected: Envelope,
    measured_min: Sequence[float],
    measured_max: Sequence[float],
    measured_size: Optional[Sequence[float]] = None,
    tol_mm: float = 1e-4,
) -> Tuple[bool, float, str]:
    d_min = max_vec_delta(expected.min_mm, measured_min)
    d_max = max_vec_delta(expected.max_mm, measured_max)
    d_size = (
        max_vec_delta(expected.size_mm, measured_size)
        if measured_size is not None
        else 0.0
    )
    worst = max(d_min, d_max, d_size)
    ok = worst <= tol_mm
    detail = (
        f"expected min={_fmt_vec(expected.min_mm)} max={_fmt_vec(expected.max_mm)} "
        f"size={_fmt_vec(expected.size_mm)} mm | "
        f"measured min={_fmt_vec(measured_min)} max={_fmt_vec(measured_max)}"
        + (f" size={_fmt_vec(measured_size)}" if measured_size is not None else "")
        + f" mm | max_abs_err={worst:.6f} mm (tol={tol_mm:g} mm)"
    )
    return ok, worst, detail


def _fmt_vec(v: Sequence[float]) -> str:
    return "[" + ", ".join(f"{float(x):.4f}" for x in v) + "]"


def make_sparse_checkout(
    repo_root: Path, sha: str, paths: Sequence[str], dest: Path
) -> None:
    """Create an isolated temporary sparse checkout without touching repo_root."""
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=dest, check=True)
    alt = dest / ".git" / "objects" / "info" / "alternates"
    alt.write_text(str(repo_root / ".git" / "objects") + "\n", encoding="utf-8")
    subprocess.run(
        ["git", "sparse-checkout", "init", "--cone", "--sparse-index"],
        cwd=dest,
        check=True,
    )
    subprocess.run(["git", "sparse-checkout", "set", *paths], cwd=dest, check=True)
    subprocess.run(["git", "checkout", "-q", "--detach", sha], cwd=dest, check=True)


def parse_binary_stl_bounds(data: bytes) -> Tuple[int, Vec3, Vec3]:
    """Parse binary STL vertex extents independently with stdlib struct only."""
    if len(data) < 84:
        raise ValueError(f"STL payload too short: {len(data)} bytes")
    tri_count = struct.unpack_from("<I", data, 80)[0]
    expected_len = 84 + tri_count * 50
    if len(data) != expected_len:
        raise ValueError(
            f"binary STL byte length mismatch: got {len(data)}, expected {expected_len} for {tri_count} triangles"
        )
    if tri_count == 0:
        raise ValueError("binary STL has zero triangles")
    lo = [math.inf, math.inf, math.inf]
    hi = [-math.inf, -math.inf, -math.inf]
    offset = 84
    for _ in range(tri_count):
        vals = struct.unpack_from("<12fH", data, offset)
        for v in (vals[3:6], vals[6:9], vals[9:12]):
            for i in range(3):
                if v[i] < lo[i]:
                    lo[i] = v[i]
                if v[i] > hi[i]:
                    hi[i] = v[i]
        offset += 50
    return tri_count, (lo[0], lo[1], lo[2]), (hi[0], hi[1], hi[2])


# ---------------------------------------------------------------------------
# Result tracking
# ---------------------------------------------------------------------------


@dataclass
class CheckResult:
    stage: str
    name: str
    status: str  # PASS, FAIL, UNAVAILABLE, AUDIT_WARN
    detail: str
    metrics: Dict[str, Any]


# ---------------------------------------------------------------------------
# Stage 1: Independent 8-corner oracle verification + negative controls
# ---------------------------------------------------------------------------


def run_oracle_stage(
    fixtures: Sequence[BoundsFixture], mode: str = "reference"
) -> List[CheckResult]:
    results: List[CheckResult] = []
    two_cubes_fwd: Optional[Envelope] = None
    two_cubes_rev: Optional[Envelope] = None

    for fx in fixtures:
        ref_env, ref_occs = reference_assembly_envelope(fx.spec, mode="reference")
        cand_env, cand_occs = reference_assembly_envelope(fx.spec, mode=mode)

        # 1a. Verify closed-form expectations where analytically known
        if fx.exact_expected_min_mm is not None and fx.exact_expected_max_mm is not None:
            analytic = Envelope.from_extents(
                fx.exact_expected_min_mm, fx.exact_expected_max_mm
            )
            ok, err, detail = check_envelope_match(
                analytic, cand_env.min_mm, cand_env.max_mm, cand_env.size_mm, tol_mm=1e-9
            )
            results.append(
                CheckResult(
                    stage="oracle",
                    name=f"analytic::{fx.name}",
                    status="PASS" if ok else "FAIL",
                    detail=detail,
                    metrics={
                        "mode": mode,
                        "expected": analytic.rounded(6),
                        "measured": cand_env.rounded(6),
                        "max_abs_err_mm": err,
                    },
                )
            )
        else:
            ok, err, detail = check_envelope_match(
                ref_env, cand_env.min_mm, cand_env.max_mm, cand_env.size_mm, tol_mm=1e-9
            )
            results.append(
                CheckResult(
                    stage="oracle",
                    name=f"eight_corner::{fx.name}",
                    status="PASS" if ok else "FAIL",
                    detail=detail,
                    metrics={
                        "mode": mode,
                        "expected": ref_env.rounded(6),
                        "measured": cand_env.rounded(6),
                        "max_abs_err_mm": err,
                    },
                )
            )

        # 1b. Verify inclusion invariant: every transformed reference corner lies
        # inside the candidate's reported per-occurrence and system envelopes.
        outside_count = 0
        for ref_occ, cand_occ in zip(ref_occs, cand_occs):
            for corner in ref_occ["world_corners"]:
                if not cand_occ["world_envelope"].contains_point(corner, tol=1e-9):
                    outside_count += 1
                if not cand_env.contains_point(corner, tol=1e-9):
                    outside_count += 1
        results.append(
            CheckResult(
                stage="oracle",
                name=f"inclusion::{fx.name}",
                status="PASS" if outside_count == 0 else "FAIL",
                detail=(
                    f"all {len(ref_occs) * 8} transformed corners contained inside item & system envelopes"
                    if outside_count == 0
                    else f"{outside_count} corner-inclusion violations under mode={mode!r}"
                ),
                metrics={"outside_count": outside_count, "corner_count": len(ref_occs) * 8},
            )
        )

        if fx.name == "two_cubes_x_minus5_to_105":
            two_cubes_fwd = cand_env
        elif fx.name == "two_cubes_insertion_reversed":
            two_cubes_rev = cand_env

    # 1c. Explicit insertion-reversal equality check
    if two_cubes_fwd is not None and two_cubes_rev is not None:
        ok, err, detail = check_envelope_match(
            two_cubes_fwd,
            two_cubes_rev.min_mm,
            two_cubes_rev.max_mm,
            two_cubes_rev.size_mm,
            tol_mm=1e-12,
        )
        results.append(
            CheckResult(
                stage="oracle",
                name="order_invariance::two_cubes_forward_vs_reversed",
                status="PASS" if ok else "FAIL",
                detail=detail,
                metrics={"max_abs_err_mm": err},
            )
        )

    return results


def run_negative_control_stage(fixtures: Sequence[BoundsFixture]) -> List[CheckResult]:
    """Prove the 8-corner oracle reliably catches F05 & transform-order defects."""
    by_name = {fx.name: fx for fx in fixtures}
    controls = [
        (
            "neg_control::f05_local_bounds_detected",
            by_name["two_cubes_x_minus5_to_105"],
            "f05-local-bug",
            100.0,
        ),
        (
            "neg_control::f05_rotation_ignored_detected",
            by_name["block_20x10x5_rz_90deg"],
            "f05-local-bug",
            5.0,
        ),
        (
            "neg_control::wrong_translation_rotation_order_detected",
            by_name["block_20x10x5_rz_90deg_translated"],
            "wrong-tr",
            15.0,
        ),
        (
            "neg_control::wrong_euler_order_detected",
            by_name["block_20x10x5_compound_euler_30_45_60"],
            "wrong-euler",
            0.5,
        ),
    ]
    results: List[CheckResult] = []
    for name, fx, bad_mode, min_expected_err_mm in controls:
        ref_env, _ = reference_assembly_envelope(fx.spec, mode="reference")
        bad_env, _ = reference_assembly_envelope(fx.spec, mode=bad_mode)
        ok_match, err, detail = check_envelope_match(
            ref_env, bad_env.min_mm, bad_env.max_mm, bad_env.size_mm, tol_mm=1e-4
        )
        caught = (not ok_match) and (err >= min_expected_err_mm)
        results.append(
            CheckResult(
                stage="negative_controls",
                name=name,
                status="PASS" if caught else "FAIL",
                detail=(
                    f"oracle CAUGHT defect ({bad_mode}): max_abs_err={err:.4f} mm >= {min_expected_err_mm:g} mm "
                    f"(expected size={_fmt_vec(ref_env.size_mm)} mm vs defective size={_fmt_vec(bad_env.size_mm)} mm)"
                ),
                metrics={
                    "bad_mode": bad_mode,
                    "max_abs_err_mm": err,
                    "expected": ref_env.rounded(4),
                    "defective": bad_env.rounded(4),
                },
            )
        )
    return results


# ---------------------------------------------------------------------------
# Stage 2: Native C++ header parity (src/Assembly/WorldBounds.hpp on PR #48)
# ---------------------------------------------------------------------------


_CPP_DRIVER_SOURCE = r"""
#include <cmath>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "Assembly/WorldBounds.hpp"

using SZM::Assembly::BoundsOfTransformedBox;
using SZM::Assembly::MakeRigidTransform;
using SZM::Assembly::MeasureOccurrences;
using SZM::Assembly::MergeBounds;
using SZM::Assembly::OccurrenceBounds;
using SZM::Assembly::Placement;
using SZM::Geometry::AABB;
using SZM::Geometry::Vector3;

static AABB MakeBox(double lx, double ly, double lz, double hx, double hy, double hz) {
    AABB b;
    b.Expand(Vector3(lx, ly, lz));
    b.Expand(Vector3(hx, hy, hz));
    return b;
}

static void PrintBoxJson(const std::string& name, const AABB& b, bool first) {
    if (!first) std::cout << ",\n";
    std::cout << std::fixed << std::setprecision(10);
    if (!b.IsValid()) {
        std::cout << "  \"" << name << "\": {"
                  << "\"valid\": false, \"min_mm\": null, \"max_mm\": null, \"size_mm\": null}";
        return;
    }
    std::cout << "  \"" << name << "\": {"
              << "\"valid\": true, "
              << "\"min_mm\": [" << b.Min.x << ", " << b.Min.y << ", " << b.Min.z << "], "
              << "\"max_mm\": [" << b.Max.x << ", " << b.Max.y << ", " << b.Max.z << "], "
              << "\"size_mm\": [" << (b.Max.x - b.Min.x) << ", "
              << (b.Max.y - b.Min.y) << ", " << (b.Max.z - b.Min.z) << "]}";
}

int main() {
    std::cout << "{\n";
    bool first = true;

    std::string name;
    while (std::cin >> name) {
        size_t n = 0;
        std::cin >> n;
        std::vector<Placement> placements;
        std::vector<AABB> localBoxes;
        std::vector<std::vector<Vector3>> noVerts;
        for (size_t i = 0; i < n; ++i) {
            double lx, ly, lz, hx, hy, hz, x, y, z, rx, ry, rz;
            std::cin >> lx >> ly >> lz >> hx >> hy >> hz >> x >> y >> z >> rx >> ry >> rz;
            localBoxes.push_back(MakeBox(lx, ly, lz, hx, hy, hz));
            placements.push_back(Placement{x, y, z, rx, ry, rz});
        }
        std::vector<OccurrenceBounds> occs;
        AABB total = MeasureOccurrences(placements, localBoxes, noVerts, occs);
        PrintBoxJson(name, total, first);
        first = false;
    }

    // Also test empty / invalid AABB negative control
    AABB emptyBox;
    PrintBoxJson("__empty_invalid_aabb__", emptyBox, first);
    std::cout << "\n}\n";
    return 0;
}
"""


def run_cpp_header_stage(
    checkout_dir: Path, fixtures: Sequence[BoundsFixture]
) -> List[CheckResult]:
    gxx = shutil.which("g++")
    if not gxx:
        return [
            CheckResult(
                stage="cpp_header",
                name="cpp_world_bounds_header",
                status="UNAVAILABLE",
                detail="g++ compiler not found on PATH",
                metrics={},
            )
        ]

    header = checkout_dir / "src" / "Assembly" / "WorldBounds.hpp"
    if not header.exists():
        return [
            CheckResult(
                stage="cpp_header",
                name="cpp_world_bounds_header",
                status="FAIL",
                detail=f"missing header {header}",
                metrics={},
            )
        ]

    results: List[CheckResult] = []
    with tempfile.TemporaryDirectory(prefix="szm_1021_cpp_") as build_dir:
        src_file = Path(build_dir) / "driver.cpp"
        bin_file = Path(build_dir) / "driver"
        src_file.write_text(_CPP_DRIVER_SOURCE, encoding="utf-8")
        compile_cmd = [
            gxx,
            "-std=c++20",
            "-O2",
            "-Wall",
            "-Wextra",
            f"-I{checkout_dir / 'src'}",
            str(src_file),
            "-o",
            str(bin_file),
        ]
        comp = subprocess.run(compile_cmd, capture_output=True, text=True, timeout=30)
        if comp.returncode != 0:
            return [
                CheckResult(
                    stage="cpp_header",
                    name="cpp_compile_WorldBounds_hpp",
                    status="FAIL",
                    detail=f"g++ exited {comp.returncode}: {comp.stderr.strip()[:400]}",
                    metrics={"returncode": comp.returncode},
                )
            ]
        results.append(
            CheckResult(
                stage="cpp_header",
                name="cpp_compile_WorldBounds_hpp",
                status="PASS",
                detail="compiled independent C++20 driver cleanly against src/Assembly/WorldBounds.hpp",
                metrics={"compiler": gxx, "warnings": comp.stderr.strip()},
            )
        )

        # Build stdin payload for all box-exact fixtures
        lines: List[str] = []
        box_fixtures = [fx for fx in fixtures if fx.is_box_exact]
        for fx in box_fixtures:
            occs = expand_spec_occurrences(fx.spec)
            lines.append(f"{fx.name} {len(occs)}")
            for _, lb, pl in occs:
                lines.append(
                    f"{lb.lo[0]:.17g} {lb.lo[1]:.17g} {lb.lo[2]:.17g} "
                    f"{lb.hi[0]:.17g} {lb.hi[1]:.17g} {lb.hi[2]:.17g} "
                    f"{pl.x:.17g} {pl.y:.17g} {pl.z:.17g} "
                    f"{pl.rx:.17g} {pl.ry:.17g} {pl.rz:.17g}"
                )
        run = subprocess.run(
            [str(bin_file)],
            input="\n".join(lines) + "\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        if run.returncode != 0:
            return results + [
                CheckResult(
                    stage="cpp_header",
                    name="cpp_run_driver",
                    status="FAIL",
                    detail=f"driver exited {run.returncode}: {run.stderr.strip()[:300]}",
                    metrics={"returncode": run.returncode},
                )
            ]

        cpp_data = json.loads(run.stdout)
        for fx in box_fixtures:
            ref_env, _ = reference_assembly_envelope(fx.spec, mode="reference")
            rec = cpp_data[fx.name]
            ok, err, detail = check_envelope_match(
                ref_env, rec["min_mm"], rec["max_mm"], rec["size_mm"], tol_mm=1e-9
            )
            results.append(
                CheckResult(
                    stage="cpp_header",
                    name=f"cpp_parity::{fx.name}",
                    status="PASS" if (ok and rec["valid"]) else "FAIL",
                    detail=detail,
                    metrics={
                        "max_abs_err_mm": err,
                        "measured": rec,
                        "expected": ref_env.rounded(6),
                    },
                )
            )

        empty_rec = cpp_data["__empty_invalid_aabb__"]
        results.append(
            CheckResult(
                stage="cpp_header",
                name="cpp_empty_aabb_invalid_control",
                status="PASS" if (empty_rec["valid"] is False) else "FAIL",
                detail=f"default-constructed AABB.IsValid() == {empty_rec['valid']} (expected False)",
                metrics={"valid": empty_rec["valid"]},
            )
        )

    return results


# ---------------------------------------------------------------------------
# Stage 3: Live CAD service checks (in-process TestClient OR live HTTP --url)
# ---------------------------------------------------------------------------


_SERVICE_PROBE_SUBPROCESS = r"""
import json, sys, base64

checkout_dir = sys.argv[1]
payload = json.loads(sys.stdin.read())
sys.path.insert(0, checkout_dir)

from fastapi.testclient import TestClient
from cad_service import main as cad_main

client = TestClient(cad_main.app, raise_server_exceptions=False)
out = {
    "kernel": getattr(cad_main, "KERNEL", "unknown"),
    "kernel_detail": getattr(cad_main, "_KERNEL_DETAIL", ""),
    "step_capable": getattr(cad_main, "STEP_CAPABLE", False),
    "responses": {},
}

for req in payload["requests"]:
    rid = req["id"]
    path = req["path"]
    if "raw_body" in req:
        r = client.post(path, content=req["raw_body"], headers={"content-type": "application/json"})
    else:
        r = client.post(path, json=req["json"])
    ctype = r.headers.get("content-type", "")
    if req.get("binary"):
        out["responses"][rid] = {
            "status": r.status_code,
            "content_type": ctype,
            "body_b64": base64.b64encode(r.content).decode("ascii"),
        }
    else:
        try:
            body = r.json()
        except Exception:
            body = r.text[:400]
        out["responses"][rid] = {
            "status": r.status_code,
            "content_type": ctype,
            "body": body,
        }

# Also test vertex-budget fallback if _MAX_BOUNDS_VERTICES exists
if hasattr(cad_main, "_MAX_BOUNDS_VERTICES") and payload.get("budget_spec"):
    orig_budget = cad_main._MAX_BOUNDS_VERTICES
    try:
        cad_main._MAX_BOUNDS_VERTICES = 1
        r = client.post("/cad/assembly-bounds", json={"spec": payload["budget_spec"], "include_vertices": True})
        out["responses"]["budget_fallback"] = {
            "status": r.status_code,
            "body": r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text[:400],
        }
    finally:
        cad_main._MAX_BOUNDS_VERTICES = orig_budget

print(json.dumps(out))
"""


def _check_python_has_mesh_deps(py_exe: str) -> Tuple[bool, str]:
    probe = (
        "import fastapi, numpy, shapely, trimesh, manifold3d, httpx; "
        "print(f'fastapi={fastapi.__version__} numpy={numpy.__version__} trimesh={trimesh.__version__}')"
    )
    proc = subprocess.run([py_exe, "-c", probe], capture_output=True, text=True, timeout=20)
    if proc.returncode == 0:
        return True, proc.stdout.strip()
    return False, (proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else f"rc={proc.returncode}")


def _post_live_url(
    base_url: str,
    path: str,
    json_body: Optional[Dict[str, Any]] = None,
    raw_body: Optional[str] = None,
    binary: bool = False,
) -> Dict[str, Any]:
    url = base_url.rstrip("/") + path
    data = (
        raw_body.encode("utf-8")
        if raw_body is not None
        else json.dumps(json_body).encode("utf-8")
    )
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            status = resp.status
            ctype = resp.headers.get("content-type", "")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
        ctype = exc.headers.get("content-type", "")
    if binary:
        import base64

        return {
            "status": status,
            "content_type": ctype,
            "body_b64": base64.b64encode(raw).decode("ascii"),
        }
    try:
        body: Any = json.loads(raw.decode("utf-8"))
    except Exception:
        body = raw.decode("utf-8", errors="replace")[:400]
    return {"status": status, "content_type": ctype, "body": body}


def _build_service_requests(fixtures: Sequence[BoundsFixture]) -> Dict[str, Any]:
    reqs: List[Dict[str, Any]] = []
    for fx in fixtures:
        reqs.append(
            {
                "id": f"report::{fx.name}",
                "path": "/cad/assembly-report",
                "json": {"spec": fx.spec, "density_kg_m3": 7850.0},
            }
        )
        reqs.append(
            {
                "id": f"bounds_v::{fx.name}",
                "path": "/cad/assembly-bounds",
                "json": {"spec": fx.spec, "include_vertices": True},
            }
        )
        reqs.append(
            {
                "id": f"bounds_b::{fx.name}",
                "path": "/cad/assembly-bounds",
                "json": {"spec": fx.spec, "include_vertices": False},
            }
        )
        if fx.name in (
            "two_cubes_x_minus5_to_105",
            "two_cubes_insertion_reversed",
            "block_20x10x5_rz_90deg",
            "block_20x10x5_compound_euler_30_45_60",
            "polar_pattern_4_blocks_r40",
        ):
            reqs.append(
                {
                    "id": f"stl::{fx.name}",
                    "path": "/cad/export",
                    "json": {"spec": fx.spec, "format": "stl"},
                    "binary": True,
                }
            )

    # Meaningful HTTP 422 validation controls (valid RFC-8259 JSON, invalid geometry)
    reqs.extend(
        [
            {
                "id": "invalid::empty_items",
                "path": "/cad/assembly-bounds",
                "json": {"spec": {"kind": "assembly", "items": []}},
            },
            {
                "id": "invalid::zero_box_length",
                "path": "/cad/assembly-bounds",
                "json": {
                    "spec": {
                        "kind": "assembly",
                        "items": [
                            {
                                "label": "bad",
                                "spec": {"kind": "box", "length": 0.0, "width": 10.0, "height": 10.0},
                            }
                        ],
                    }
                },
            },
            {
                "id": "invalid::negative_box_length",
                "path": "/cad/assembly-report",
                "json": {
                    "spec": {
                        "kind": "assembly",
                        "items": [
                            {
                                "label": "bad",
                                "spec": {"kind": "box", "length": -5.0, "width": 10.0, "height": 10.0},
                            }
                        ],
                    }
                },
            },
            {
                "id": "invalid::pattern_count_below_2",
                "path": "/cad/assembly-bounds",
                "json": {
                    "spec": {
                        "kind": "assembly",
                        "items": [
                            {
                                "label": "bad_pat",
                                "spec": {"kind": "box", "length": 10.0, "width": 10.0, "height": 10.0},
                                "pattern": {"mode": "linear", "count": 1, "dx": 20.0},
                            }
                        ],
                    }
                },
            },
            {
                "id": "invalid::over_1024_expanded_items",
                "path": "/cad/assembly-bounds",
                "json": {
                    "spec": {
                        "kind": "assembly",
                        "items": [
                            {
                                "label": f"bank_{i}",
                                "spec": {"kind": "box", "length": 10.0, "width": 10.0, "height": 10.0},
                                "pattern": {"mode": "linear", "count": 64, "dx": 15.0},
                            }
                            for i in range(17)
                        ],
                    }
                },
            },
            {
                "id": "audit::nonfinite_x_infinity",
                "path": "/cad/assembly-bounds",
                "raw_body": (
                    '{"spec":{"kind":"assembly","items":[{"label":"inf_x",'
                    '"spec":{"kind":"box","length":10,"width":10,"height":10},"x":Infinity}]}}'
                ),
            },
        ]
    )
    two_cubes_spec = next(fx.spec for fx in fixtures if fx.name == "two_cubes_x_minus5_to_105")
    return {"requests": reqs, "budget_spec": two_cubes_spec}


def evaluate_service_responses(
    stage_name: str,
    fixtures: Sequence[BoundsFixture],
    probe_out: Dict[str, Any],
    strict_audit: bool = False,
) -> List[CheckResult]:
    import base64

    results: List[CheckResult] = []
    responses = probe_out["responses"]

    if probe_out.get("kernel"):
        results.append(
            CheckResult(
                stage=stage_name,
                name="runtime_kernel_identity",
                status="PASS",
                detail=(
                    f"kernel={probe_out['kernel']} step_capable={probe_out.get('step_capable')} "
                    f"({probe_out.get('kernel_detail', '')})"
                ),
                metrics={
                    "kernel": probe_out["kernel"],
                    "step_capable": probe_out.get("step_capable"),
                },
            )
        )

    two_cubes_rep_bounds: Optional[Dict[str, Any]] = None
    two_cubes_rev_bounds: Optional[Dict[str, Any]] = None

    for fx in fixtures:
        ref_env, ref_occs = reference_assembly_envelope(fx.spec, mode="reference")

        # 1. /cad/assembly-report
        rep = responses[f"report::{fx.name}"]
        if rep["status"] != 200:
            results.append(
                CheckResult(
                    stage=stage_name,
                    name=f"report::{fx.name}",
                    status="FAIL",
                    detail=f"HTTP {rep['status']} (expected 200): {str(rep['body'])[:200]}",
                    metrics={"status": rep["status"]},
                )
            )
        else:
            sys_block = rep["body"].get("system", {})
            bounds_obj = sys_block.get("bounds")
            if bounds_obj is not None:
                lo = bounds_obj["min_mm"]
                hi = bounds_obj["max_mm"]
                sz = bounds_obj["size_mm"]
            else:
                lo = sys_block.get("bbox_min_mm")
                hi = sys_block.get("bbox_max_mm")
                sz = sys_block.get("bbox_size_mm")

            if lo is None or hi is None:
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=f"report::{fx.name}",
                        status="FAIL",
                        detail="system bounds missing from /cad/assembly-report response",
                        metrics={"system": sys_block},
                    )
                )
            elif fx.is_box_exact:
                ok, err, detail = check_envelope_match(ref_env, lo, hi, sz, tol_mm=1e-3)
                # Also verify legacy bbox_min_mm / bbox_max_mm / bbox_size_mm parity
                legacy_lo = sys_block.get("bbox_min_mm")
                legacy_hi = sys_block.get("bbox_max_mm")
                legacy_sz = sys_block.get("bbox_size_mm")
                legacy_ok = True
                if legacy_lo is not None and legacy_hi is not None:
                    legacy_ok, legacy_err, _ = check_envelope_match(
                        ref_env, legacy_lo, legacy_hi, legacy_sz, tol_mm=1e-2
                    )
                # Check volume invariance if expected
                vol_ok = True
                vol_measured = rep["body"].get("total", {}).get("volume_mm3")
                if fx.expected_volume_mm3 is not None and vol_measured is not None:
                    vol_ok = abs(float(vol_measured) - fx.expected_volume_mm3) <= 1e-1
                # Check local_size_mm preserved for 90-deg rotated block
                local_ok = True
                if fx.name == "block_20x10x5_rz_90deg":
                    it0 = rep["body"]["items"][0]
                    if "local_size_mm" in it0:
                        local_ok = max_vec_delta(it0["local_size_mm"], [20.0, 10.0, 5.0]) <= 1e-3
                # Check every transformed 8-corner lies inside reported system bounds
                reported_env = Envelope.from_extents(
                    (float(lo[0]), float(lo[1]), float(lo[2])),
                    (float(hi[0]), float(hi[1]), float(hi[2])),
                )
                contained = all(
                    reported_env.contains_point(c, tol=1e-3)
                    for occ in ref_occs
                    for c in occ["world_corners"]
                )
                all_ok = ok and legacy_ok and vol_ok and local_ok and contained
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=f"report::{fx.name}",
                        status="PASS" if all_ok else "FAIL",
                        detail=(
                            f"{detail} | legacy_ok={legacy_ok} vol_mm3={vol_measured} "
                            f"contained={contained}"
                        ),
                        metrics={
                            "max_abs_err_mm": err,
                            "measured_min_mm": lo,
                            "measured_max_mm": hi,
                            "measured_size_mm": sz,
                            "volume_mm3": vol_measured,
                            "contained": contained,
                        },
                    )
                )
                if fx.name == "two_cubes_x_minus5_to_105":
                    two_cubes_rep_bounds = {"min_mm": lo, "max_mm": hi, "size_mm": sz}
                elif fx.name == "two_cubes_insertion_reversed":
                    two_cubes_rev_bounds = {"min_mm": lo, "max_mm": hi, "size_mm": sz}
            else:
                # Non-box solid (sphere rotated 45 deg): vertex AABB must be inside 8-corner box
                # and within ~20 mm diameter (not inflated to 28.28 mm).
                tight_inside = all(
                    ref_env.min_mm[i] - 1e-3 <= float(lo[i])
                    and float(hi[i]) <= ref_env.max_mm[i] + 1e-3
                    for i in range(3)
                )
                diameter_ok = all(19.5 <= float(sz[i]) <= 20.1 for i in range(3))
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=f"report::{fx.name}",
                        status="PASS" if (tight_inside and diameter_ok) else "FAIL",
                        detail=(
                            f"sphere rotated 45 deg: vertex size={_fmt_vec(sz)} mm "
                            f"<= 8-corner conservative box {_fmt_vec(ref_env.size_mm)} mm"
                        ),
                        metrics={
                            "vertex_size_mm": sz,
                            "eight_corner_box_size_mm": list(ref_env.size_mm),
                        },
                    )
                )

        # 2. /cad/assembly-bounds (include_vertices=True and False)
        for mode_key, expected_method, exact_box_cmp in (
            ("bounds_v", "transformed_vertices", fx.is_box_exact),
            ("bounds_b", "transformed_local_boxes", True),
        ):
            res = responses[f"{mode_key}::{fx.name}"]
            if res["status"] != 200:
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=f"{mode_key}::{fx.name}",
                        status="FAIL",
                        detail=f"HTTP {res['status']} (expected 200)",
                        metrics={"status": res["status"]},
                    )
                )
                continue
            body = res["body"]
            b = body["system"]["bounds"]
            method_ok = body.get("measurement") == expected_method
            if exact_box_cmp:
                ok, err, detail = check_envelope_match(
                    ref_env, b["min_mm"], b["max_mm"], b["size_mm"], tol_mm=1e-3
                )
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=f"{mode_key}::{fx.name}",
                        status="PASS" if (ok and method_ok) else "FAIL",
                        detail=f"method={body.get('measurement')} | {detail}",
                        metrics={
                            "measurement": body.get("measurement"),
                            "max_abs_err_mm": err,
                            "measured": b,
                        },
                    )
                )
            else:
                tight_inside = all(
                    ref_env.min_mm[i] - 1e-3 <= float(b["min_mm"][i])
                    and float(b["max_mm"][i]) <= ref_env.max_mm[i] + 1e-3
                    for i in range(3)
                )
                diameter_ok = all(19.5 <= float(b["size_mm"][i]) <= 20.1 for i in range(3))
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=f"{mode_key}::{fx.name}",
                        status="PASS" if (method_ok and tight_inside and diameter_ok) else "FAIL",
                        detail=(
                            f"method={body.get('measurement')} | tight vertex size={_fmt_vec(b['size_mm'])} mm "
                            f"contained inside 8-corner box {_fmt_vec(ref_env.size_mm)} mm"
                        ),
                        metrics={"measurement": body.get("measurement"), "measured": b},
                    )
                )

        # 3. Binary STL export vertex verification (independent struct parser)
        stl_key = f"stl::{fx.name}"
        if stl_key in responses:
            stl_res = responses[stl_key]
            if stl_res["status"] != 200:
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=stl_key,
                        status="FAIL",
                        detail=f"HTTP {stl_res['status']} on /cad/export STL",
                        metrics={"status": stl_res["status"]},
                    )
                )
            else:
                raw_stl = base64.b64decode(stl_res["body_b64"])
                tri_count, stl_lo, stl_hi = parse_binary_stl_bounds(raw_stl)
                stl_sz = tuple(stl_hi[i] - stl_lo[i] for i in range(3))
                ok, err, detail = check_envelope_match(
                    ref_env, stl_lo, stl_hi, stl_sz, tol_mm=1e-3
                )
                results.append(
                    CheckResult(
                        stage=stage_name,
                        name=stl_key,
                        status="PASS" if ok else "FAIL",
                        detail=f"triangles={tri_count} bytes={len(raw_stl)} | {detail}",
                        metrics={
                            "triangles": tri_count,
                            "bytes": len(raw_stl),
                            "max_abs_err_mm": err,
                            "stl_min_mm": list(stl_lo),
                            "stl_max_mm": list(stl_hi),
                        },
                    )
                )

    # Order-invariance parity between two-cubes forward & reversed reports
    if two_cubes_rep_bounds and two_cubes_rev_bounds:
        d = max(
            max_vec_delta(two_cubes_rep_bounds["min_mm"], two_cubes_rev_bounds["min_mm"]),
            max_vec_delta(two_cubes_rep_bounds["max_mm"], two_cubes_rev_bounds["max_mm"]),
            max_vec_delta(two_cubes_rep_bounds["size_mm"], two_cubes_rev_bounds["size_mm"]),
        )
        results.append(
            CheckResult(
                stage=stage_name,
                name="order_invariance::service_report_fwd_vs_rev",
                status="PASS" if d == 0.0 else "FAIL",
                detail=(
                    f"fwd={two_cubes_rep_bounds} vs rev={two_cubes_rev_bounds} | max_diff={d:.6f} mm"
                ),
                metrics={"max_diff_mm": d},
            )
        )

    # Vertex budget fallback check
    if "budget_fallback" in responses:
        bf = responses["budget_fallback"]
        two_cubes_ref, _ = reference_assembly_envelope(
            next(fx.spec for fx in fixtures if fx.name == "two_cubes_x_minus5_to_105")
        )
        if bf["status"] == 200:
            b = bf["body"]["system"]["bounds"]
            ok, err, detail = check_envelope_match(
                two_cubes_ref, b["min_mm"], b["max_mm"], b["size_mm"], tol_mm=1e-3
            )
            item_methods = [it.get("measurement") for it in bf["body"].get("items", [])]
            fallback_used = all(m == "transformed_local_boxes" for m in item_methods)
            results.append(
                CheckResult(
                    stage=stage_name,
                    name="vertex_budget_fallback::two_cubes",
                    status="PASS" if (ok and fallback_used) else "FAIL",
                    detail=(
                        f"item_methods={item_methods} top_measurement={bf['body'].get('measurement')} | {detail}"
                    ),
                    metrics={"item_methods": item_methods, "max_abs_err_mm": err},
                )
            )
        else:
            results.append(
                CheckResult(
                    stage=stage_name,
                    name="vertex_budget_fallback::two_cubes",
                    status="FAIL",
                    detail=f"HTTP {bf['status']}",
                    metrics={"status": bf["status"]},
                )
            )

    # Malformed RFC-8259 HTTP 422 controls
    for key in (
        "invalid::empty_items",
        "invalid::zero_box_length",
        "invalid::negative_box_length",
        "invalid::pattern_count_below_2",
        "invalid::over_1024_expanded_items",
    ):
        r = responses[key]
        ok = r["status"] == 422
        results.append(
            CheckResult(
                stage=stage_name,
                name=key,
                status="PASS" if ok else "FAIL",
                detail=f"HTTP {r['status']} (expected 422 Unprocessable Entity)",
                metrics={"status": r["status"]},
            )
        )

    # Non-finite placement audit (AssemblyItem x=Infinity lacks allow_inf_nan=False)
    nf = responses["audit::nonfinite_x_infinity"]
    nf_ok = nf["status"] == 422
    results.append(
        CheckResult(
            stage=stage_name,
            name="audit::nonfinite_x_infinity",
            status="PASS" if nf_ok else ("FAIL" if strict_audit else "AUDIT_WARN"),
            detail=(
                f"HTTP {nf['status']} for non-finite AssemblyItem.x=Infinity "
                f"(expected 422; PR #48 AssemblyItem lacks allow_inf_nan=False, causing unhandled 500 on JSON serialization)"
            ),
            metrics={"status": nf["status"]},
        )
    )

    return results


def run_service_stage_inprocess(
    stage_name: str,
    checkout_dir: Path,
    service_python: str,
    fixtures: Sequence[BoundsFixture],
    strict_audit: bool = False,
) -> List[CheckResult]:
    has_deps, info = _check_python_has_mesh_deps(service_python)
    if not has_deps:
        return [
            CheckResult(
                stage=stage_name,
                name="service_runtime_unavailable",
                status="UNAVAILABLE",
                detail=(
                    f"CAD mesh runtime packages (fastapi, numpy, shapely, trimesh, manifold3d, httpx) "
                    f"not installed in {service_python}: {info}"
                ),
                metrics={"python": service_python, "error": info},
            )
        ]
    payload = _build_service_requests(fixtures)
    proc = subprocess.run(
        [service_python, "-c", _SERVICE_PROBE_SUBPROCESS, str(checkout_dir)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=90,
    )
    if proc.returncode != 0:
        return [
            CheckResult(
                stage=stage_name,
                name="service_subprocess_failed",
                status="FAIL",
                detail=f"subprocess exited {proc.returncode}: {proc.stderr.strip()[-500:]}",
                metrics={"returncode": proc.returncode},
            )
        ]
    probe_out = json.loads(proc.stdout)
    return evaluate_service_responses(stage_name, fixtures, probe_out, strict_audit=strict_audit)


def run_service_stage_url(
    base_url: str, fixtures: Sequence[BoundsFixture], strict_audit: bool = False
) -> List[CheckResult]:
    payload = _build_service_requests(fixtures)
    responses: Dict[str, Any] = {}
    for req in payload["requests"]:
        responses[req["id"]] = _post_live_url(
            base_url,
            req["path"],
            json_body=req.get("json"),
            raw_body=req.get("raw_body"),
            binary=bool(req.get("binary", False)),
        )
    probe_out = {"kernel": f"remote({base_url})", "responses": responses}
    return evaluate_service_responses("service_url", fixtures, probe_out, strict_audit=strict_audit)


# ---------------------------------------------------------------------------
# Stage 4: Static F05 dashboard & native-wiring audit on PR #48 checkout
# ---------------------------------------------------------------------------


def run_static_audit_stage(
    checkout_dir: Path, strict_audit: bool = False
) -> List[CheckResult]:
    results: List[CheckResult] = []
    tsx = checkout_dir / "webui" / "src" / "components" / "CadWorkbench.tsx"
    dist_html = checkout_dir / "webui" / "dist" / "index.html"

    if tsx.exists():
        txt = tsx.read_text(encoding="utf-8", errors="replace")
        has_sys = "asmBom.system.bounds" in txt and "world bounds" in txt
        has_item = "it.world_bounds?.size_mm" in txt and "it.local_size_mm" in txt
        results.append(
            CheckResult(
                stage="audit",
                name="dashboard_source_renders_world_bounds",
                status="PASS" if (has_sys and has_item) else "FAIL",
                detail=(
                    f"webui/src/components/CadWorkbench.tsx renders system.bounds={has_sys} "
                    f"and per-item world_bounds/local_size_mm={has_item}"
                ),
                metrics={"has_system_bounds": has_sys, "has_item_bounds": has_item},
            )
        )
    else:
        results.append(
            CheckResult(
                stage="audit",
                name="dashboard_source_renders_world_bounds",
                status="FAIL",
                detail="webui/src/components/CadWorkbench.tsx not found in checkout",
                metrics={},
            )
        )

    if dist_html.exists():
        dist_txt = dist_html.read_text(encoding="utf-8", errors="replace")
        dist_has_bounds = ("world bounds" in dist_txt) or ("system.bounds" in dist_txt)
        results.append(
            CheckResult(
                stage="audit",
                name="dashboard_prebuilt_dist_contains_world_bounds",
                status="PASS" if dist_has_bounds else ("FAIL" if strict_audit else "AUDIT_WARN"),
                detail=(
                    "webui/dist/index.html contains world bounds rendering"
                    if dist_has_bounds
                    else "checked-in webui/dist/index.html is stale (lacks 'world bounds' / 'system.bounds'; "
                    "server.js serves webui/dist by default until rebuilt via `npm --prefix webui run build`)"
                ),
                metrics={"dist_has_world_bounds": dist_has_bounds},
            )
        )

    # Check whether any production .cpp under src/ includes Assembly/WorldBounds.hpp
    src_dir = checkout_dir / "src"
    prod_includers: List[str] = []
    if src_dir.exists():
        for p in src_dir.rglob("*.cpp"):
            if "WorldBounds.hpp" in p.read_text(encoding="utf-8", errors="replace"):
                prod_includers.append(str(p.relative_to(checkout_dir)))
    results.append(
        CheckResult(
            stage="audit",
            name="cpp_world_bounds_production_callers",
            status="PASS" if prod_includers else "AUDIT_WARN",
            detail=(
                f"production .cpp callers of Assembly/WorldBounds.hpp: {prod_includers}"
                if prod_includers
                else "src/Assembly/WorldBounds.hpp has 0 production .cpp callers under src/ (tested via header unit test only)"
            ),
            metrics={"production_callers": prod_includers},
        )
    )

    # Explicitly record unavailable host-level checks
    if shutil.which("cmake") is None or shutil.which("ctest") is None:
        results.append(
            CheckResult(
                stage="unavailable",
                name="cmake_ctest_native_runner",
                status="UNAVAILABLE",
                detail="cmake/ctest not installed on host (compensated by standalone g++ -std=c++20 driver)",
                metrics={},
            )
        )
    results.append(
        CheckResult(
            stage="unavailable",
            name="opencascade_exact_brep_kernel",
            status="UNAVAILABLE",
            detail="CadQuery/OCP exact B-Rep kernel not installed in sandbox (mesh-only manifold3d/trimesh path verified)",
            metrics={},
        )
    )
    results.append(
        CheckResult(
            stage="unavailable",
            name="browser_e2e_dashboard_assembly_report",
            status="UNAVAILABLE",
            detail="Playwright / headless Chromium browser rendering not available in sandbox",
            metrics={},
        )
    )
    return results


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Independent 8-corner world-space bounds controls for SZM Forge (1.021 / F05)."
    )
    p.add_argument(
        "--target",
        choices=("pr48", "main", "f05-local-bug", "wrong-euler", "wrong-tr"),
        default="pr48",
        help=(
            "Subject under test: 'pr48' (default, pinned PR #48 SHA), 'main' (baseline "
            "origin/main SHA reproducing F05), or synthetic broken pure-Python modes "
            "('f05-local-bug', 'wrong-euler', 'wrong-tr') that exit 1."
        ),
    )
    p.add_argument(
        "--sha",
        default=PINNED_PR48_SHA,
        help=f"Commit SHA for --target pr48 (default: {PINNED_PR48_SHA})",
    )
    p.add_argument(
        "--baseline-sha",
        default=BASELINE_MAIN_SHA,
        help=f"Commit SHA for --target main (default: {BASELINE_MAIN_SHA})",
    )
    p.add_argument(
        "--service-python",
        default=sys.executable,
        help="Python interpreter used to run in-process FastAPI TestClient checks (default: sys.executable)",
    )
    p.add_argument(
        "--url",
        default=None,
        help="Optional running CAD service base URL (e.g. http://127.0.0.1:8010) instead of in-process TestClient",
    )
    p.add_argument(
        "--strict-audit",
        action="store_true",
        help="Promote AUDIT_WARN findings (stale webui/dist bundle, non-finite x=Infinity HTTP 500) to FAIL (exit 1)",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="Emit full structured JSON report to stdout",
    )
    return p.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    fixtures = build_fixtures()
    all_results: List[CheckResult] = []

    if args.target in ("f05-local-bug", "wrong-euler", "wrong-tr"):
        all_results.extend(run_oracle_stage(fixtures, mode=args.target))
    elif args.target == "main":
        all_results.extend(run_oracle_stage(fixtures, mode="reference"))
        if args.url:
            all_results.extend(
                run_service_stage_url(args.url, fixtures, strict_audit=args.strict_audit)
            )
        else:
            with tempfile.TemporaryDirectory(prefix="szm_1021_main_") as td:
                wt = Path(td) / "main"
                make_sparse_checkout(REPO_ROOT, args.baseline_sha, ["cad_service"], wt)
                all_results.extend(
                    run_service_stage_inprocess(
                        "service_main",
                        wt,
                        args.service_python,
                        fixtures,
                        strict_audit=args.strict_audit,
                    )
                )
    else:  # pr48
        all_results.extend(run_oracle_stage(fixtures, mode="reference"))
        all_results.extend(run_negative_control_stage(fixtures))
        with tempfile.TemporaryDirectory(prefix="szm_1021_pr48_") as td:
            wt = Path(td) / "pr48"
            make_sparse_checkout(
                REPO_ROOT, args.sha, ["cad_service", "src", "webui"], wt
            )
            all_results.extend(run_cpp_header_stage(wt, fixtures))
            if args.url:
                all_results.extend(
                    run_service_stage_url(args.url, fixtures, strict_audit=args.strict_audit)
                )
            else:
                all_results.extend(
                    run_service_stage_inprocess(
                        "service_pr48",
                        wt,
                        args.service_python,
                        fixtures,
                        strict_audit=args.strict_audit,
                    )
                )
            all_results.extend(run_static_audit_stage(wt, strict_audit=args.strict_audit))

    counts = {
        "PASS": sum(1 for r in all_results if r.status == "PASS"),
        "FAIL": sum(1 for r in all_results if r.status == "FAIL"),
        "AUDIT_WARN": sum(1 for r in all_results if r.status == "AUDIT_WARN"),
        "UNAVAILABLE": sum(1 for r in all_results if r.status == "UNAVAILABLE"),
    }
    exit_code = 1 if counts["FAIL"] > 0 else 0

    if args.json:
        payload = {
            "target": args.target,
            "tested_sha": args.baseline_sha if args.target == "main" else args.sha,
            "summary": counts,
            "exit_code": exit_code,
            "results": [
                {
                    "stage": r.stage,
                    "name": r.name,
                    "status": r.status,
                    "detail": r.detail,
                    "metrics": r.metrics,
                }
                for r in all_results
            ],
        }
        print(json.dumps(payload, indent=2))
    else:
        tested = args.baseline_sha if args.target == "main" else args.sha
        print(f"SZM Forge 1.021 Independent World Bounds Controls | target={args.target} sha={tested[:12]}")
        print("=" * 92)
        for r in all_results:
            print(f"[{r.status:11s}] {r.stage:17s} | {r.name}")
            print(f"              {r.detail}")
        print("=" * 92)
        print(
            f"SUMMARY: PASS={counts['PASS']} FAIL={counts['FAIL']} "
            f"AUDIT_WARN={counts['AUDIT_WARN']} UNAVAILABLE={counts['UNAVAILABLE']} "
            f"EXIT={exit_code}"
        )

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
