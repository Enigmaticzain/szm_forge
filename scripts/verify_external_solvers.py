#!/usr/bin/env python3
"""Independent real-binary smoke benchmarks, not Forge integration tests."""
import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / 'tests' / 'external_solvers'


def run(args, cwd):
    # stdin=DEVNULL: interactive engines (ngspice/banner prompts in newer
    # builds) must see EOF, never inherit a runner's open stdin and hang.
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60,
                            stdin=subprocess.DEVNULL)
    if result.returncode:
        raise RuntimeError(f'{args[0]} exited {result.returncode}: {(result.stdout + result.stderr)[-3000:]}')
    return result.stdout + result.stderr


def mesh_volume(text):
    """Read MSH 2 ASCII and sum tetrahedra; reject empty/degenerate meshes."""
    lines = text.splitlines()
    i = lines.index('$Nodes'); count = int(lines[i + 1]); nodes = {}
    for line in lines[i + 2:i + 2 + count]:
        a = line.split(); nodes[int(a[0])] = tuple(map(float, a[1:4]))
    i = lines.index('$Elements'); count = int(lines[i + 1]); volume = 0.0; tets = 0
    for line in lines[i + 2:i + 2 + count]:
        a = list(map(int, line.split()))
        if a[1] != 4:
            continue
        ids = a[3 + a[2]:]
        if len(ids) != 4:
            raise ValueError('invalid tetrahedron')
        p = [nodes[n] for n in ids]
        u, v, w = ([p[j][k] - p[0][k] for k in range(3)] for j in (1, 2, 3))
        det = u[0]*(v[1]*w[2]-v[2]*w[1])-u[1]*(v[0]*w[2]-v[2]*w[0])+u[2]*(v[0]*w[1]-v[1]*w[0])
        if abs(det) < 1e-15:
            raise ValueError('degenerate tetrahedron')
        volume += abs(det) / 6; tets += 1
    if not tets:
        raise ValueError('no first-order tetrahedra')
    return volume, tets


def physical_names(text):
    """Read MSH 2 $PhysicalNames entries as {name: (dimension, tag)}."""
    lines = text.splitlines()
    if '$PhysicalNames' not in lines:
        return {}
    i = lines.index('$PhysicalNames')
    count = int(lines[i + 1])
    names = {}
    for line in lines[i + 2:i + 2 + count]:
        parts = line.split(None, 2)
        if len(parts) != 3:
            raise ValueError(f'invalid $PhysicalNames entry: {line!r}')
        dimension, tag, raw_name = parts
        names[raw_name.strip().strip('"')] = (int(dimension), int(tag))
    return names


def require_physical_group(text, name):
    """Fail unless the mesh carries the required named physical group.

    Negative control for 12.003: deleting the group from the mesh must make
    the run fail rather than silently reporting a volume for an unnamed mesh.
    """
    names = physical_names(text)
    if name not in names:
        raise ValueError(
            f'required physical group {name!r} missing from mesh '
            f'(found: {sorted(names) or "none"})')
    return names


def force_from_dat(text):
    # CalculiX NODE PRINT emits a header, blank lines, then node, x, y, z.
    match = re.search(r'^.*forces\s*\(\s*fx\s*,\s*fy\s*,\s*fz\s*\)[^\n]*\n', text, re.I | re.M)
    if not match:
        raise ValueError('missing CalculiX force table')
    rows = []
    for line in text[match.end():].splitlines():
        row = re.fullmatch(r'\s*(\d+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s*', line)
        if row:
            rows.append(row.groups())
        elif rows or line.strip():
            break
    if {int(row[0]) for row in rows} != {2, 3, 6, 7} or len(rows) != 4:
        raise ValueError('incomplete force table')
    return sum(float(row[1]) for row in rows)


def voltage_from_output(text):
    match = re.search(r'v\(out\)\s*=\s*([-+\d.eE]+)', text, re.I)
    if not match:
        raise ValueError('missing ngspice voltage')
    return float(match.group(1))


def verify(name, exe, work):
    if name == 'gmsh':
        version = run([exe, '-version'], work).strip()
        # NOTE: do not add a `-batch` flag — Gmsh 4.12 (pinned in CI) rejects
        # it as an unknown option and prints usage. Model+output arguments
        # already run headless on display-less runners.
        run([exe, str(FIXTURES / 'cube.geo'), '-3', '-format', 'msh2', '-o', 'cube.msh'], work)
        mesh_text = (work / 'cube.msh').read_text()
        require_physical_group(mesh_text, 'cube_volume')
        value, count = mesh_volume(mesh_text)
        expected, tolerance, metric = 1.0, 1e-6, f'volume m^3 ({count} tetrahedra)'
    elif name == 'ccx':
        # ccx -v exits nonzero in some versions; the output still identifies the version.
        v = subprocess.run([exe, '-v'], cwd=work, capture_output=True, text=True, timeout=60)
        version = (v.stdout + v.stderr).strip()
        shutil.copy(FIXTURES / 'tension.inp', work / 'tension.inp')
        run([exe, 'tension'], work)
        value = force_from_dat((work / 'tension.dat').read_text())
        expected, tolerance, metric = 2e8, 0.01, 'total x reaction N on loaded face'
    else:
        version_output = run([exe, '--version'], work)
        version = next((line.strip() for line in version_output.splitlines() if 'ngspice' in line.lower()), version_output.strip())
        output = run([exe, '-b', str(FIXTURES / 'divider.cir')], work)
        value = voltage_from_output(output)
        expected, tolerance, metric = 20/3, 1e-5, 'output voltage V'
    if not math.isfinite(value) or abs(value - expected) > tolerance * abs(expected):
        raise ValueError(f'{metric}: got {value}, expected {expected} within {tolerance:.2%}')
    return dict(version=version, metric=metric, observed=value, expected=expected, relative_tolerance=tolerance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-all', action='store_true', help='missing binaries are failures rather than explicit skips')
    args = parser.parse_args()
    results = {}; failed = False
    with tempfile.TemporaryDirectory(prefix='forge-external-') as temp:
        for name in ('gmsh', 'ccx', 'ngspice'):
            exe = shutil.which(name)
            if not exe:
                results[name] = {'status': 'missing', 'reason': 'executable not found on PATH'}
                failed |= args.require_all
                continue
            start = time.monotonic()
            work = Path(temp) / name; work.mkdir()
            try:
                result = verify(name, exe, work)
                result['status'] = 'passed'
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                result = {'status': 'failed', 'error': str(exc)}
                failed = True
                # Surface the failure as a workflow annotation (readable via
                # the API even when job logs/artifacts are not downloadable).
                detail = ' '.join(str(exc).split())[:400]
                print(f'::error title=external-solver {name}::{detail}')
            result['elapsed_seconds'] = round(time.monotonic() - start, 3)
            results[name] = result
    print(json.dumps(results, indent=2))
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
