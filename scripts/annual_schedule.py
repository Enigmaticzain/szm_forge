"""Read-only work queues for the single group selected by the annual resolver."""
import argparse
import csv
from functools import lru_cache
from io import StringIO
from pathlib import PurePosixPath
import subprocess
import sys

if __package__:
    from . import annual
else:
    import annual

HERE = annual.REPORT / 'scheduling'
BRIDGE = '57B.001'
STAGES = {'ready', 'writing', 'testing', 'review', 'repair', 'accepted', 'hold'}
ACTIVE = 24
RUNNERS = 8


def pools(agents):
    """Keep independent reviewers in reserve, even when writers are busy."""
    if type(agents) is not int or agents < 2:
        raise ValueError('Require writer and independent reviewer')
    reviewers = min(20, max(agents - 20, (agents + 1) // 3))
    return min(20, agents - reviewers), reviewers


def paths(scope):
    for name in scope:
        path = PurePosixPath(name.casefold())
        if (not path.parts or path.is_absolute() or '..' in path.parts
                or str(path) != name.casefold() or '\\' in name):
            raise ValueError(f'Unsafe reservation {name}')
        yield path


@lru_cache(maxsize=532)
def reservations(contract):
    """Cache only immutable graph inputs. Never cache eligibility or test results."""
    *workers, (gate, inputs, scope) = contract
    n = int(gate.partition('B.')[0])
    previous = BRIDGE if n == 68 else f'{n - 1}B.001'
    if (not 68 <= n <= 599 or gate != f'{n}B.001' or len(workers) not in (4, 20)
            or inputs != tuple(r[0] for r in workers)):
        raise ValueError(f'Incomplete worker matrix at {gate}')
    taken, parents = {}, {}
    for i, (key, deps, files) in enumerate(workers, 1):
        if (key != f'{n}.{i:03}' or not deps or deps[0] != previous
                or any(not d.partition('.')[0].isdigit() or int(d.partition('.')[0]) >= n
                       for d in deps[1:])
                or f'docs/reports/{key}' not in files):
            raise ValueError(f'Invalid dependency or assignment at {key}')
        for path in paths(files):
            other = parents.get(path) or taken.get(path)
            if not other:
                other = next((taken[p] for p in path.parents if p in taken), None)
            if other:
                raise ValueError(f'Conflict {key} and {other} at {path}')
            taken[path] = key
            parents.update(dict.fromkeys(path.parents, key))
    for path, key in taken.items():
        if (str(path) != f'docs/reports/{key.casefold()}' and 'features' not in path.parts):
            raise ValueError(f'Worker encroaches on shared path {path}')
    shared = []
    for name, path in zip(scope, paths(scope), strict=True):
        if path in taken:
            continue  # B replays each worker's product scope.
        if path in parents or not taken.keys().isdisjoint(path.parents):
            raise ValueError(f'Worker encroaches on owner path {path}')
        if name != f'docs/reports/{gate}':
            shared.append(name)
    covered = {s.casefold() for s in scope}
    if any(str(p) not in covered for p in taken if p.parts[0] != 'docs'):
        raise ValueError(f'Uncovered product scope at {gate}')
    return tuple(shared)


def shared_paths(group):
    if (not group or len(group) != (5 if group[-1]['phase'] == 11 else 21)
            or group[-1]['id'] != f"{group[-1]['set']}B.001"
            or any(r['set'] != group[-1]['set'] or r['phase'] != group[-1]['phase'] for r in group)):
        raise ValueError('Expected one complete annual group')
    return reservations(tuple((r['id'], tuple(r['inputs']), tuple(r['scope'])) for r in group))


def routes(group, stages, agents=20):
    """Suggest lanes from trusted resolver states. This function issues no claims."""
    shared = shared_paths(group)
    *workers, gate = group
    ids = {r['id'] for r in group}
    if stages.keys() - ids or set(stages.values()) - STAGES:
        raise ValueError('Unknown assignment or queue state')
    by_stage = {stage: [] for stage in STAGES}
    for row in sorted(group, key=lambda r: (-r['hours'], r['id'])):
        key = row['id']
        by_stage[stages.get(key, 'hold')].append(key)
    returned = all(stages.get(w['id']) == 'accepted' for w in workers)
    if not returned and stages.get(gate['id'], 'hold') != 'hold':
        raise ValueError('B requires every worker acceptance')
    writers, reviewers = pools(agents)
    if returned:
        writers = reviewers = 1
    writing = by_stage['writing']
    if len(writing) > min(20, agents):
        raise ValueError('Existing writer count exceeds safety limit')
    pending = by_stage['repair'] + by_stage['ready']
    write = pending[:max(0, writers - len(writing))]
    nreview = min(reviewers, min(agents, ACTIVE) - len(write) - len(writing))
    review = by_stage['review'][:nreview]
    verify = by_stage['testing'][:RUNNERS]
    return dict(set=gate['id'].split('.')[0] if returned else str(gate['set']),
                limits=dict(writers=writers, reviewers=reviewers, runners=RUNNERS),
                writing=writing, write=write, repair=by_stage['repair'],
                verify=verify, review=review, accepted=by_stage['accepted'],
                hold=by_stage['hold'], shared_paths=list(shared),
                queued=(pending[len(write):] + by_stage['review'][len(review):]
                        + by_stage['testing'][len(verify):]))


def trace(groups):
    """Topologically layer every direct input. Same-level work can share a queue."""
    levels = {BRIDGE: 0}
    buf = StringIO()
    table = csv.writer(buf, lineterminator='\n')
    table.writerow(('id', 'old_set', 'execution_set', 'level', 'integration', 'inputs', 'owner_only'))
    for n, group in enumerate(groups, 68):
        shared = shared_paths(group)
        gate = group[-1]['id']
        for row in group:
            key = row['id']
            layer = 1 + max(levels.get(d, -1) for d in row['inputs'])
            is_gate = key == gate
            expected = 2 * (n - 68) + 1 + is_gate
            if key in levels or layer != expected or set(row['inputs']) - levels.keys():
                raise ValueError(f'Duplicate, dangling or out-of-order input at {key}')
            levels[key] = layer
            table.writerow((key, key.partition('.')[0], f'{n}B' if is_gate else n,
                            layer, gate, ' '.join(row['inputs']), '|'.join(shared) if is_gate else ''))
    if len(levels) != 10981 or levels.get('599B.001') != 1064:
        raise ValueError('Incomplete annual graph')
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--check', action='store_true', help='Check graph, trace and modeled outcomes')
    options.add_argument('--map', action='store_true', help='Print the complete traceability CSV')
    args = parser.parse_args()
    groups = list(annual.generate())
    annual.check_graph(groups)
    annual.compile_plan(groups)
    data = trace(groups)
    if args.map:
        print(data, end='')
        return
    if (HERE / 'map.csv').read_text() != data:
        parser.error('Dependency map changed. Inspect --map against the registry.')
    subprocess.run([sys.executable, '-B', HERE / 'model.py', '--check'], check=True)
    print('Verified all 10,980 IDs across 1,064 execution sets')


if __name__ == '__main__':
    main()
