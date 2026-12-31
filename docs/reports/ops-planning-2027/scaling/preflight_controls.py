"""Exercise the existing two-target preflight on a pinned reviewed local revision."""
import json
from pathlib import Path
import platform
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scheduling'))
import benchmark as native

REVISION = '534e4340d0a28c7eef06442cd15be605967133e0'


def run(files):
    runner = native.Native()
    serial = runner.verify(files, jobs=1)
    runner.cache.clear()
    cold = runner.verify(files)
    warm = runner.verify(files)
    changed = native.BOUNDS
    bad = {**files, changed: files[changed].replace(b'out.t[0] = p.x;', b'out.t[0] = 0;')}
    # A lost event, a misclassified change and an unknown dependency must all fail.
    trials = dict(serial=serial, parallel=cold, warm=warm,
                  affected=runner.verify(bad, [changed]), lost=runner.verify(bad),
                  wrong=runner.verify(bad, [native.SOURCES['raster'][0]]),
                  unknown=runner.verify(bad, ['new/build-input']),
                  restored=runner.verify(files, [changed]))
    for name, sample in trials.items():
        targets = {r['target']: r for r in sample['results']}
        if name in ('affected', 'lost', 'wrong', 'unknown'):
            if sample['complete'] or targets['assembly']['code'] != 1 or targets['assembly']['reused']:
                raise ValueError('Stale assembly escaped check', sample)
            if name == 'affected' and len(targets) != 1:
                raise ValueError('Failure should stop local preflight', sample)
            if name != 'affected' and targets['raster']['code'] != 0:
                raise ValueError('Independent regression failed', sample)
        elif (not sample['complete'] or
              [r['output'] for r in sample['results']] != [r['output'] for r in serial['results']] or
              any(r['reused'] != (name in ('warm', 'restored')) for r in sample['results'])):
            raise ValueError('Clean and warm results diverged', sample)
    return {k: dict(seconds=v['seconds'], affected=v['affected'], complete=v['complete'],
                    tests=[[r['target'], r['reused'], r['code'], r['output']] for r in v['results']])
            for k, v in trials.items()}


if __name__ == '__main__':
    ref, sources = native.read(REVISION)
    print(json.dumps(dict(revision=ref, compiler=native.Native().version, flags=native.FLAGS,
                          python=platform.python_version(), machine=platform.machine(),
                          inputs={f: native.digest(v) for f, v in sources.items()},
                          trials=[run(sources) for _ in range(3)]), indent=2))
