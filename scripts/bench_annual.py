"""Measure local plan costs, without dispatch, external systems or checkout writes."""
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

if __package__:
    from . import annual
else:
    import annual


def timed(fn):
    start = perf_counter()
    result = fn()
    return result, round(perf_counter() - start, 5)


def scale(rows, count):
    # Re-key additional stress rows to keep the load test distinct from assignment IDs.
    known = set()
    size = edges = 0
    for i in range(count):
        source = rows[i % len(rows)]
        cycle = i // len(rows)
        k = (cycle,source['id'])
        annual.require(k not in known, 'Duplicate')
        for dep in source['inputs']:
            annual.require(dep=='57B.001' or (cycle, dep) in known, 'Missing input')
            edges += 1
        size += len(json.dumps(source).encode())
        known.add(k)
    return dict(edges=edges, expanded_bytes=size)


def main():
    groups, generate = timed(lambda:list(annual.generate()))
    rows = [r for g in groups for r in g]
    report = dict(python=annual.sys.version.split()[0], generate_seconds=generate)
    _, report['graph_seconds'] = timed(lambda:annual.check_graph(groups))
    _, report['validate_prompts_seconds'] = timed(lambda:annual.validate_prompts(groups))
    with TemporaryDirectory() as folder, patch.object(annual, 'BASE', Path(folder)):
        initial, report['initial_write_seconds'] = timed(lambda:annual.compile_plan(groups, True))
        report['generated_bytes'] = initial[1]
        report['registry_bytes'] = (Path(folder)/'registry.jsonl').stat().st_size
        changed, report['unchanged_seconds'] = timed(lambda:annual.compile_plan(groups, True))
        annual.require(changed[0]==0, 'Rewrote identical files')
        (Path(folder)/'library/68.md').write_text('stale')
        edited, report['single_page_seconds'] = timed(lambda:annual.compile_plan(groups, True))
        annual.require(edited[0]==1, 'Incremental repair')
    _, report['100_warm_worker_prompts_seconds'] = timed(lambda:[annual.worker(g[3]) for g in groups[:100]])
    for n in (300,1000,5000,10400,len(rows),20000):
        data, seconds = timed(lambda:scale(rows,n))
        report[str(n)] = dict(data, index_seconds=seconds)
    report['peak_rss_KiB_linux'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(report, indent=2))


if __name__=='__main__':
    main()
