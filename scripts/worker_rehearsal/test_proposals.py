"""Apply the two proposed owner changes to a fresh disposable copy only."""
import sys
import unittest
from scripts.worker_rehearsal import combined, lab

REPORT = lab.ROOT / "docs/reports/ops-worker-rehearsal"


class Proposals(unittest.TestCase):
    def test_proposals(self):
        base = lab.git(lab.ROOT, "rev-parse", "origin/main")
        with combined.isolated() as root:
            combined.checkout(root, base)
            paths = [str(REPORT / name) for name in ("batch-returns.patch", "missing-input.patch")]
            lab.git(root, "apply", "--check", *paths)
            lab.git(root, "apply", *paths)
            lab.command(root, sys.executable, "-IB", "-c", PROBE, str(lab.ROOT))
            lab.git(root, "apply", "--reverse", *paths)
            self.assertFalse(lab.git(root, "status", "--porcelain"))


PROBE = """
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path[:0] = [str(Path.cwd()), sys.argv[1]]
from scripts import annual, annual_runtime as rt, plan
from scripts.worker_rehearsal.lab import fixture, git, put, commit
jobs, record = plan.load()
for key, previous in [('11.001','10B.001'), ('15.001','13B.001')]:
    note = plan.context_packet(key, jobs, record, products={})['note']
    assert previous in note and 'unverified' in note and '--context ' + key in note
assert plan.context_packet('11.001', jobs, record)['product_sha'] == plan.flow.SOURCE
group = next(annual.generate())
with TemporaryDirectory() as temp, patch.object(plan, 'ROOT', Path(temp)):
    root = Path(temp)
    snap = fixture(root, group)
    pulls = {e['id']: [SimpleNamespace(**e)] for e in snap['entries']}
    workers = snap['bundle']['workers']
    tested = git(root, 'rev-parse', snap['entries'][-1]['head']+'^')
    with patch.object(rt, 'submission', return_value={'tested': tested}) as verify:
        rt.combined(group, snap['base'], pulls, {})
        assert verify.call_count == 21
    put(root, Path('docs/reports/68.001/return.json'), {'changed': True})
    rewritten = commit(root, 'rewrite', [tested])
    for bad in (rewritten, snap['base']):
        try:
            rt.compare_reports(workers, bad, pulls)
        except ValueError as e:
            assert '68.001' in str(e)
        else:
            raise AssertionError('Missing or rewritten report was accepted')
"""
