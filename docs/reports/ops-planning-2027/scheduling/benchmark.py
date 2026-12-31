"""Two local native regressions on trusted Git inputs. Never replaces required CI."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts import annual, annual_schedule as schedule

BOUNDS = 'src/Assembly/WorldBounds.hpp'
SOURCES = {
    'assembly': ('tests/test_assembly_world_bounds.cpp', BOUNDS,
                 'src/Geometry/AABB.hpp', 'src/Geometry/MathTypes.hpp'),
    'raster': ('tests/test_workshop_rasterizer.cpp', 'src/Workshop3D/WorkshopRasterizer.hpp'),
}
FLAGS = ['-std=c++20', '-O0']
ENV = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, timeout=30)


def read(revision):
    sha = git('rev-parse', '--verify', '--end-of-options', revision + '^{commit}').decode().strip()
    files = {f: git('show', f'{sha}:{f}') for names in SOURCES.values() for f in names}
    return sha, files


def digest(blob):
    return sha256(blob).hexdigest()


def elapsed(start):
    return round(perf_counter() - start, 6)


class Native:
    """Use private in-memory binaries per run. Re-execute every test on every pass."""

    def __init__(self):
        self.cache = {}
        self.compiler = shutil.which('g++', path=ENV['PATH'])
        self.version = subprocess.check_output([self.compiler, '--version'], env=ENV).splitlines()[0].decode()
        self.key = json.dumps([self.version, digest(Path(self.compiler).read_bytes()),
                               platform.machine(), FLAGS, ENV]).encode()

    def test(self, root, name):
        start = perf_counter()
        command = [self.compiler, *FLAGS, '-Isrc', '-E', SOURCES[name][0]]
        unit = subprocess.check_output(command, cwd=root, env=ENV, timeout=30)
        key = digest(self.key + unit)
        with TemporaryDirectory() as scratch:
            exe = Path(scratch) / 'test'
            hit = key in self.cache
            if hit:
                exe.write_bytes(self.cache[key])
            else:
                subprocess.run([self.compiler, *FLAGS, '-x', 'c++-cpp-output', '-', '-o', 'test'],
                               input=unit, cwd=scratch, check=True, env=ENV, timeout=60)
            exe.chmod(0o500)
            binary = exe.read_bytes()
            result = subprocess.run([exe], cwd=scratch, capture_output=True, env=ENV, timeout=15)
            if result.returncode == 0:
                self.cache[key] = binary
            return dict(target=name, key=key, binary=digest(binary), reused=hit,
                        code=result.returncode, output=digest(result.stdout + result.stderr),
                        seconds=elapsed(start))

    def verify(self, files, changed=(), jobs=2):
        """Prioritize affected tests. Always drain the full local matrix on success."""
        start = perf_counter()
        affected = [name for name, deps in SOURCES.items() if set(changed).intersection(deps)]
        if set(changed) - files.keys():
            affected = list(SOURCES)
        rest = [name for name in SOURCES if name not in affected]
        results = []
        with TemporaryDirectory() as folder, ThreadPoolExecutor(max_workers=jobs) as pool:
            root = Path(folder)
            for name, blob in files.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(blob)
                target.chmod(0o400)
            for batch in (affected, rest):
                results.extend(pool.map(lambda name: self.test(root, name), batch))
                if any(r['code'] for r in results):
                    break
        return dict(seconds=elapsed(start), jobs=jobs, affected=affected, results=results,
                    complete=len(results) == len(SOURCES) and all(r['code'] == 0 for r in results))


def trial(files):
    runner = Native()
    serial = runner.verify(files, jobs=1)
    runner.cache.clear()
    cold = runner.verify(files)
    warm = runner.verify(files)
    stale = files[BOUNDS].replace(b'out.t[0] = p.x;', b'out.t[0] = 0;')
    failed = runner.verify({**files, BOUNDS: stale}, [BOUNDS])
    fixed = files[BOUNDS].replace(b'out.t[0] = p.x;', b'out.t[0] = 0.0 + p.x;')
    repaired = runner.verify({**files, BOUNDS: fixed}, [BOUNDS])
    if (not all(r['complete'] for r in (serial, cold, warm, repaired))
            or not all(r['reused'] for r in warm['results'])
            or failed['complete'] or failed['results'][0]['code'] != 1
            or failed['results'][0]['reused'] or len(failed['results']) != 1
            or [r['reused'] for r in repaired['results']] != [False, True]):
        raise ValueError('Incremental, stale translation or repair control failed', failed, repaired)
    for row in (cold, warm, repaired):
        if [r['output'] for r in row['results']] != [r['output'] for r in serial['results']]:
            raise ValueError('Divergent output')
    return dict(serial=serial, cold=cold, warm=warm, failed=failed, repaired=repaired,
                cache_bytes=sum(map(len, runner.cache.values())))


def queue_trial(groups, agents):
    stages = [{row['id']: 'ready' for row in g[:-1]} for g in groups]
    schedule.reservations.cache_clear()
    start = perf_counter()
    initial = [schedule.routes(g, st, agents) for g, st in zip(groups, stages, strict=True)]
    cold = elapsed(start)
    start = perf_counter()
    repeat = [schedule.routes(g, st, agents) for g, st in zip(groups, stages, strict=True)]
    warm = elapsed(start)
    if repeat != initial or schedule.reservations.cache_info().hits != len(groups):
        raise ValueError('Stale scope or queue')
    return dict(cold_seconds=cold, warm_seconds=warm)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', default='HEAD', help='Reviewed, trusted local commit')
    parser.add_argument('--previous', help='Reviewed previous commit for optional incremental preflight')
    parser.add_argument('--benchmark', action='store_true', help='Include controlled failure and timings')
    args = parser.parse_args()
    sha, files = read(args.revision)
    runner = Native()
    report = dict(revision=sha, compiler=runner.version, flags=FLAGS, python=platform.python_version(),
                  machine=platform.machine(), inputs={f: digest(v) for f, v in files.items()})
    ok = True
    if args.benchmark:
        groups = list(annual.generate())
        report['queues'] = {n: [queue_trial(groups, n) for _ in range(3)] for n in (20, 24, 30, 50)}
        report['native'] = [trial(files) for _ in range(3)]
        report['max_child_rss_KiB_linux'] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    else:
        changed = ()
        if args.previous:
            base, previous = read(args.previous)
            report['previous'] = dict(revision=base, **runner.verify(previous))
            ok = report['previous']['complete']
            changed = git('diff', '--name-only', '--no-renames', '-z', base, sha).decode().split('\0')[:-1]
        report['verification'] = runner.verify(files, changed)
        ok = ok and report['verification']['complete']
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
