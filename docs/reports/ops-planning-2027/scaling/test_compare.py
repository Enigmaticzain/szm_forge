"""Negative controls for the recorded release workload and independent forecast math."""
from copy import deepcopy
import json
import unittest
import compare as c


class Workload(unittest.TestCase):
    def test_exhaustive_floor_and_batched_reads(self):
        sizes = [len(rows)+1 for rows, _ in c.model.old.chain()]
        self.assertEqual((len(sizes),sum(sizes)),(532,10980))
        # Count each ID once for every later group's worker starts, gate start,
        # gate finish, then the single closing check. No prefix iteration.
        inspected = sum(size * (1+sum(s+1 for s in sizes[i+1:])) for i,size in enumerate(sizes))
        self.assertEqual(inspected,63095400)
        for t in c.calculate()['annual_teams'].values():
            self.assertEqual(t['minimum']['previous'],inspected)
            self.assertGreater(t['reduction_pct'],94)
            self.assertLess(t['minimum']['calls'],t['including_modeled_retries']['history_calls'])
            self.assertGreater(t['indexed_original_serial']['core'],t['prior_model_core'])
            self.assertLess(t['indexed_original_serial']['core'],10400)

    def test_transfer_and_refusal_evidence(self):
        obj = json.loads((c.HERE/'transfer.json').read_text())
        c.verify_git('transfer.json', obj)
        for row in obj['sets']:
            for text in ['former owner could not stamp after transfer', 'wrong receiving tree refused']:
                row['controls'].remove(text)
                with self.assertRaisesRegex(ValueError, 'Missing transfer'):
                    c.verify_git('transfer.json', obj)
                row['controls'].append(text)

    def test_three_page_workloads_and_maintenance(self):
        loads = json.loads((c.HERE/'windows.json').read_text())
        self.assertEqual(set(loads), {'20','24','30','50'})
        for n, workload in loads.items():
            c.verify_load(workload, int(n))
            self.assertEqual(workload['pages_in_flight'], 3)
            self.assertEqual(workload['history']['revocation']['pages'], 3)
        data = json.loads((c.HERE/'receiving-adapters.json').read_text())
        self.assertEqual(data['control']['control_tree'], 'd6769b6a3aeaa14c79c9049e219ee3f6c8f3478e')
        from scripts import annual_transition
        self.assertEqual(data['maintenance']['control_tree'], annual_transition.COMBINED)
        for run in data.values():
            c.verify_git('transfer.json', run['transport'])
        for a, b in zip(data['control']['transport']['sets'], data['maintenance']['transport']['sets'], strict=True):
            self.assertEqual(a['observations'], b['observations'])

    def test_recorded_controls(self):
        track = json.loads((c.HERE/'20.json').read_text())
        c.verify_load(track,20)
        for fields, bad in [(('synthetic',),False), (('clients',), 50), (('claims','refused'),1),
                            (('claims','gates'),531), (('history','revocation','invalidated'),0),
                            (('history','warm','rights'),0), (('history','recovery','checked'),10979),
                            (('history','dependency_change','first_change'),'335B.001')]:
            obj = deepcopy(track)
            row = obj
            for key in fields[:-1]:
                row = row[key]
            row[fields[-1]] = bad
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                c.verify_load(obj,20)


if __name__=='__main__':
    unittest.main()
