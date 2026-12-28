"""Portable planning exercises on synthetic records, with no provider, hardware or launch."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from math import isclose, pi
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'reconstruction'))
from index import Index, ROOT, ensure


def digest(data):
    return sha256(data).hexdigest()


def existing(catalog):
    main = (ROOT / 'cad_service/main.py').read_text()
    ensure('check_thread_compatibility(describe_threaded_part(req.a)' in main, 'Trace thread entry')

    def travel(starts, hand=1):
        if type(starts) is int and starts > 0:
            return 3 * 1.5 * hand * starts, 360 / starts

    ensure(travel(1) == (4.5, 360) and travel(2) == (9, 180) and travel(2, -1) == (-9, 180)
           and travel(1.5) is None and travel(None) is None, 'Thread starts')
    yield 'szm-feature-reconstruction', dict(mm=[travel(n) for n in (1, 2)], missing='unknown')

    fixture = dict(task='98.019', artifact=digest(b'package'), checks={
        name: digest(name.encode()) for name in ('layout', 'identity')})
    handoff = json.loads(json.dumps(fixture))

    def pending(data):
        valid = handoff['checks'] if digest(data) == handoff['artifact'] else {}
        return [name for name in ('layout', 'identity', 'install', 'reopen', 'rollback')
                if valid.get(name) != digest(name.encode())]

    ensure(len(pending(b'package')) == 3 and len(pending(b'changed')) == 5, 'Stale artifact')
    yield 'forge-agent-resource-sharing', dict(**handoff, due=pending(b'package'), reissue=pending(b'changed'))

    gear = ROOT / 'new ui/src/components/mechanical/gearTrainModel.ts'
    ensure('teeth: number' in gear.read_text(), 'Gear definition')
    teeth = (20, 60)
    radii = [n * 2 / 2 for n in teeth]  # illustrative module 2 mm
    output = -90 * radii[0] / radii[1]
    ensure(output == -30 and 20*90 + 60*output == 0 and 20*90 + 60*0 != 0, 'Locked output')
    yield 'anatomy-mechanical-visualization', dict(spacing_mm=sum(radii), output_deg=output, free=1)

    missing = [name for name, row in catalog.leads.items() if row['probe'].get('error')]
    rights = {'A': 'retrieve', 'B': 'internal training', 'C': 'redistribute', 'D': None}
    def permits_training(has_card, grant):
        return bool(has_card and grant == 'internal training')

    eligible = [key for key, action in rights.items() if permits_training(True, action)]
    ensure(len(missing) == 8 and eligible == ['B'] and
           all(not permits_training(catalog.leads[key]['probe'].get('card'), rights['B'])
               for key in missing), 'Missing card or grant')
    yield 'hf-cli', dict(synthetic_training=eligible, other_rights=rights, offline_holds=len(missing))

    parents = dict(view1='drawing', view2='drawing', text1='view1', text2='view2', text3='view2')

    def root(key):
        seen = set()
        while key in parents and key not in seen:
            seen.add(key)
            key = parents[key]
        return key if key == 'drawing' else None

    parents['view2'] = None
    lost = [k for k in parents if not root(k)]
    parents['view2'] = 'drawing'
    ensure(lost == ['view2', 'text2', 'text3'] and {root(k) for k in parents} == {'drawing'}, 'Split')
    yield 'huggingface-datasets', dict(quarantined=lost, restored={k: root(k) for k in parents})

    manifest = dict(base='A', tokenizer='T', special=[0, 1], modules=['q'], shapes=[4, 8],
                    rank=4, quantization='fp32', format='local')
    changed = dict(base='B', tokenizer='U', special=[1, 0], modules=['v'], shapes=[4, 7],
                   rank=8, quantization='int8', format='other')
    def reload_tokens(candidate):
        if candidate == manifest:
            # The fixture replays token IDs only. No tokenizer or weights are loaded.
            return json.loads(json.dumps([candidate['special'][0], 7, candidate['special'][1]]))

    for field, value in changed.items():
        copy = json.loads(json.dumps(manifest))
        copy[field] = value
        ensure(reload_tokens(copy) is None, field)
        copy[field] = manifest[field]
        ensure(reload_tokens(copy) == [0, 7, 1], 'Restore adapter')
    yield 'huggingface-llm-trainer', dict(rejected=list(changed), restored=copy, jobs=False)

    ensure('def sketch_solve_route(' in main and 'return _solve_kernel_sketch(payload)' in main, 'Handler')
    dims = [('x', 2), ('x', 3), ('y', 5)]
    incompatible = [(a, b) for a, b in combinations(dims, 2) if a[0] == b[0] and a[1] != b[1]]
    ensure(incompatible == [(dims[0], dims[1])] and dims[2] == ('y', 5), 'Conflicting dimensions')
    yield 'debug-issue', dict(conflict=incompatible, retained=dims)

    ensure('from cad_service.documents import (' in main and 'DOCUMENT_STORE = DocumentStore(' in main,
           'Document service')
    child = dict(id='fork', parent='plate', revision='R7', access='read-only')
    def resolve(row):
        if row['id'] != row['parent'] and row['access'] == 'read-only':
            return {('plate', 'R7'): 'plate/R7'}.get((row['parent'], row['revision']))

    bad = dict(child, parent='fork')
    ensure(resolve(bad) is None and resolve(child) == 'plate/R7', 'Fork or cycle')
    yield 'explore-codebase', dict(fork=child, rejected=bad)

    def projection(order):
        volume, color = None, None
        for op in order:
            if op == 'pad':
                volume = 1000
            if op == 'bore':
                if volume is None:
                    return None
                volume -= 40*pi
            if op == 'color':
                color = 'blue'
        return volume, color

    baseline = projection(['pad', 'bore', 'color'])
    ensure(projection(['bore', 'pad', 'color']) is None and
           projection(['pad', 'color', 'bore']) == baseline, 'Missing support')
    yield 'refactor-safely', dict(dependency='pad before bore', projection=baseline)

    ensure('test_spring_single_series_parallel_and_preload' in
           (ROOT / 'ai_service/tests/test_plan04_solvers.py').read_text(), 'Spring regression')
    seal = digest(b'18 N')
    predictions = {15: 5, 18: 6}
    reviewer = 'replacement-operator'
    ensure(digest(b'18 N') == seal and all(abs(force / 3000 * 1000 - mm) <= .01
           for force, mm in predictions.items()), 'Spring displacement')
    reviewers = [name for name in ('fixture-author', reviewer) if name != 'fixture-author']
    ensure(reviewers == [reviewer], 'Self-review')
    yield 'review-changes', dict(synthetic_roles=reviewers, seal=seal, mm=predictions)


def specialists():
    parent = dict(key='plate', rev='R7', occurrence='bolt', material='steel', pose=0)
    changes = [dict(pose=1), dict(material='brass')]
    ensure(not changes[0].keys() & changes[1].keys(), 'Conflicting edits')
    def merge(left, right):
        if all(branch['rev'] == parent['rev'] and branch['occurrence'] == parent['occurrence']
               for branch in (left, right)):
            return parent | {k: v for branch in (left, right) for k, v in branch.items() if v != parent[k]}

    pose, material = [parent | update for update in changes]
    journal = json.dumps(merge(pose, material))
    try:
        json.loads(journal[:-1])
    except json.JSONDecodeError:
        recovered = json.loads(journal)
    else:
        raise ValueError('Truncated journal accepted')
    deleted = dict(parent, occurrence=None)
    ensure(merge(deleted, material) is None and recovered['pose'] == 1
           and recovered['material'] == 'brass', 'Merge conflict')
    yield 'forge-record', dict(recovered=recovered, invalidated=['mass', 'bounds'], deletion='conflict')

    def bore(center, closed):
        if closed and abs(center) + 2 <= 5:
            return (100 - pi*2**2)*10, (center-2, center+2)

    volume, span = bore(1, True)
    ensure(isclose(volume, 1000 - 40*pi) and sum(span)/2 == 1 and bore(1, False) is None, 'Profile')
    yield 'forge-solid', dict(volume_mm3=volume, section_mm=span, open='rejected')

    gears = []
    for speed in (60, -60):
        for axis in (1, -1):
            local = -speed * 20 / (40*axis)
            ensure(local*axis == -speed/2 and speed*20 + 0*40 != 0, 'Lock or axis')
            gears.append([speed, axis, local, local*axis])
    yield 'forge-assembly', dict(input_axis_local_world=gears, locked='inconsistent')

    lengths = {}
    for modulus in (200, 100):
        for n in (1, 2, 4):
            stiffness = modulus * 1e9 * 100e-6 / (1/n)
            dx = 1000 / stiffness
            extension = sum([dx]*n)*1e6
            ensure(abs(dx*stiffness - 1000) <= .1 and abs(extension - 50*200/modulus) <= .5,
                   'Bar reaction or displacement')
            lengths[f'{modulus}GPa/{n}'] = extension
    ensure(abs(lengths['100GPa/4'] - 50) > .5, 'Stale stiffness reference')
    yield 'forge-solver', dict(extension_um=lengths, stale_reference='rejected')

    def supported(source, field, starts, value):
        return source == 'plate/R7' and field == 'travel_mm' and value == 4*1.25*starts

    ensure(supported('plate/R7', 'travel_mm', 1, 5) and supported('plate/R7', 'travel_mm', 2, 10)
           and not supported('other/R7', 'travel_mm', 1, 5)
           and not supported('plate/R7', 'torque', 1, 5), 'Unsupported answer')
    yield 'forge-intelligence', dict(source='plate/R7', mm=[5, 10], refused=['torque', 'wrong project'])

    raw = [4, 1, 0]
    times = sorted(raw)
    gap = sorted(set(range(times[0], times[-1]+1)) - set(times))
    replacement = 2
    ensure(gap == [2, 3] and times[1] < replacement < times[2], 'Sensor boundary')
    yield 'forge-signal', dict(raw=raw, missing=gap, interpolate=False)

    def decision(center, uncertainty):
        lo, hi = center-uncertainty, center+uncertainty
        if lo > 8020 or hi < 7980:
            return 'outside'
        return 'inside' if 7980 <= lo and hi <= 8020 else 'indeterminate'

    values = [decision(8015, 0), decision(8015, 10), decision(8015 + 20, 10)]
    ensure(values == ['inside', 'indeterminate', 'outside'], 'Uncertainty containment')
    yield 'forge-production', dict(interval_um=[8005, 8025], nominal_interval_shifted=values, release=False)

    def bounds(scale):
        return [x * scale for x in (50, 150)]

    ensure(bounds(1) != [.05, .15] and bounds(.001) == [.05, .15], 'Scene scale')
    yield 'forge-scene', dict(world_m=bounds(.001), wrong_scale='rejected', device='unmeasured')

    from scripts import test_workshop_identity as package
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        bundle, expected = package.stage_bundle(path)
        package.write_manifest(bundle, digest=expected)
        asset = bundle / 'new ui/dist/assets/app.js'
        data = asset.read_bytes()
        verdicts = []
        for step, content in enumerate((data, bytes([data[0] ^ 1]) + data[1:], data)):
            asset.write_bytes(content)
            archive = package.pack_tar(bundle, path / 'same.tar.gz')
            result = package.run_cli(*package.cli_args(archive, path / str(step), expected))
            verdicts.append((result.returncode, json.loads(result.stdout)['verdict']))
        ensure(verdicts == [(0, 'verified'), (1, 'mismatch'), (0, 'verified')], 'Served bytes')
    yield 'forge-delivery', dict(ui_digest=expected, verdicts=verdicts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', required=True, action='store_true')
    parser.parse_args()
    catalog = Index()
    evidence = {}
    for name, observation in [*existing(catalog), *specialists()]:
        guide = catalog.skill(name)
        if 'host' in guide:
            path, symbol = guide['host'].split(':')
            ensure(symbol in (ROOT / path).read_text(), f'Trace {name} caller')
        evidence[name] = dict(path=guide['path'], step=guide['step'], fixture=guide.get('fixture'),
                              observation=observation, recovery=guide['recovery'].split('\n')[0])
    ensure(evidence.keys() == catalog.guides.keys(), 'Guide coverage changed')
    print(json.dumps(evidence, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
