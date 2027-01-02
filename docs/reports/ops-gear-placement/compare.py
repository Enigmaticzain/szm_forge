"""Offline audit from the repository root. Write a standalone SVG outside Git."""
import argparse
import hashlib
import importlib.util
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import manifold3d as md
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from cad_service import standard_parts as current
from test_gear_placement import roll, sections, shaft, sweep

BASE = "1a52b386e68365b6eeba50cd82beb95276691b5b"
DIGEST = "11c3b62feffed4fcc6d1bcf70db671ee81173c63d9d8c46a15aa1d028aa55caa"


def baseline():
    # Only the reviewed standard-parts module on main. Never run archive scripts.
    data = subprocess.check_output(["git", "show", BASE + ":cad_service/standard_parts.py"],
                                   cwd=ROOT)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("unexpected baseline module")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "baseline_parts.py"
        path.write_bytes(data)
        spec = importlib.util.spec_from_file_location("baseline_parts", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


def solid_slice(body):
    # Independent mid-plane from the full triangle soup, using Manifold's
    # double precision import and cross-section Boolean instead of GEOS.
    mesh = md.Mesh64(np.array(body.vertices), np.array(body.faces, dtype=np.uint64))
    solid = md.Manifold(mesh)
    assert solid.status() == md.Error.NoError and not solid.is_empty()
    return solid.slice(0)


def measure(label, builder, z=60, module=2, lost=0, align=False):
    start = time.perf_counter()
    mesh, _ = builder.build_gear_pair(module, 20, z, 20, 10, 0, 0, False, lost)
    pair = sections(mesh)
    x, y = shaft(pair[1])
    if align:
        dx = module * (20 + z) / 2 - x
        a, b = sorted(mesh.split(), key=lambda p: p.bounds[0, 0])
        b.apply_translation([dx, -y, 0])
        mesh = trimesh.util.concatenate([a, b])
        pair = sections(mesh)
        x, y = shaft(pair[1])
    areas = sweep(pair, (x, y), z)
    i = int(areas.argmax())
    print(f"{label:17} ({x:.9f}, {y:.9f}) mm  area mm² @ driver degrees")
    for n in (64, 128, 256, 512):
        sub = areas[::512 // n]
        print(f"  {n:3}   {sub.max():.12g} @ {18 * sub.argmax() / n:.9f}")
    # Refine a grid maximum at 1/16 step spacing, including wraparound.
    angles = (i + np.linspace(-1, 1, 33)) % 512 * 18 / 512
    def overlap(deg):
        a, b = roll(pair, (x, y), z, math.radians(deg))
        return a.intersection(b).area
    peak, angle = max(((overlap(t), t) for t in angles), key=lambda item: item[0])
    if not peak:
        angle = 0.0
    print(f"  fine  {peak:.12g} @ {angle:.9f}   gap at rest {pair[0].distance(pair[1]):.10g} mm")
    p, q = map(solid_slice, sorted(mesh.split(), key=lambda b: b.bounds[0, 0]))
    errors = []
    for deg in (0, 4.5, angle):
        wheel = q.translate((-x, -y)).rotate(-deg * 20 / z).translate((x, y))
        independent = (p.rotate(deg) ^ wheel).area()
        errors.append(abs(independent - overlap(deg)))
    print(f"  mid-plane peak station {independent:.12g}, max delta {max(errors):.3g}, "
          f"{time.perf_counter() - start:.2f} s", flush=True)
    assert max(errors) < 1e-6
    return pair, (x, y), z, peak, angle


def refined(n, z):
    # Change only the number of radial samples per flank in this replay.
    # Keep library calls and the rest of NumPy untouched.
    class Sampling:
        calls = 0

        @classmethod
        def linspace(cls, start, end, count):
            if (start, end, count) == (0, 1, 12):
                count = n
                cls.calls += 1
            return np.linspace(start, end, count)

        def __getattr__(self, name):
            return getattr(np, name)

    with patch.object(current, "np", Sampling()):
        item = measure(f"20/{z}  flank {n}", current, z)
    assert Sampling.calls == 2 * (20 + z)
    return item


def main(output):
    start = time.perf_counter()
    old = baseline()
    before = measure("Original", old)
    aligned = measure("Placement only", old, align=True)
    odd = measure("Original odd", old, 59)
    after = measure("Corrected", current)
    risk = measure("Undercut", current, 12)
    assert before[3] > 10 and min(aligned[3], odd[3], risk[3]) > 1e-5
    assert after[3] < 1e-10
    for z, module, lost in [(59, 2, 0), (59, 2, .1), (60, 2, .1), (60, 1, 0)]:
        case = measure(f"20/{z} m{module} b{lost}", current, z, module, lost)
        assert case[3] < 1e-10
    for n in (24, 48):
        for z in (60, 12):
            result = refined(n, z)
            if z == 60:
                assert result[3] < 1e-10
            else:
                assert result[3] > 1e-5
    from diagram import draw
    draw(output, before, aligned, after, risk)
    print(f"Wall time {time.perf_counter() - start:.2f} s. Wrote {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path)
    main(parser.parse_args().svg)
