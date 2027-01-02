"""Offline compiler and historical plan regression tests. Run python3 -B scripts/test_annual.py."""
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import annual as a
else:
    import annual as a


class AnnualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = list(a.generate())

    def reject(self, group, row, **changes):
        # Replace one record, retaining the full graph so length checks cannot
        # mask acceptance of bad data.
        groups = self.groups.copy()
        groups[group] = deepcopy(groups[group])
        groups[group][row].update(changes)
        with self.assertRaises(ValueError):
            a.check_graph(groups)

    def test_implementation_and_command_substitutions(self):
        group = self.groups[0]
        row = group[0]
        text = a.worker(row)
        a.check_commands(row,group,text)
        for wrong in (text.replace('pytest','fake_pytest'),text.replace('EXP-0311','EXP-6666'),
                      text.replace('test_cad_document_persistence.py','test_missing.py')):
            with self.assertRaises(ValueError):
                a.check_commands(row,group,wrong)
        for ref in ['cad_service/documents.py:DocumentSto','src/Assembly/KinematicSolver.cpp:Sol']:
            with self.assertRaises(ValueError):
                a.implementation(ref)

    def test_units_and_incompatible_trials(self):
        cases = {r['requirement']:r for g in self.groups for r in g[:-1] if r['phase']==1}
        for key in ('W01-05','W02-02','W18-07','W34-10','W35-08','W37-11','W48-09'):
            row = cases[key]
            a.physical_control(row)
            with self.assertRaisesRegex(ValueError,'quantity or units'):
                a.physical_control(row | dict(target='9 m/s'))
        rotor = cases['W37-11']
        with self.assertRaisesRegex(ValueError,'rotor'):
            a.physical_control(rotor | dict(selection={'text':'36 J EXP-0117'}))

    def test_semantic_controls(self):
        cases = a.read_cases()
        controls = a.traceability(cases)
        for k in ('70.001', '124.008'):
            self.assertNotIn(k, controls)
        for k in ('558.004','599.004','428.002'):
            self.assertIn(k, controls)
        workers = {r['id']:r for g in self.groups for r in g[:-1]}
        for k, control in controls.items():
            self.assertIn(control, workers[k]['action'])
        self.assertIn('calibration', workers['558.004']['action'])
        self.assertEqual(workers['558.004']['environment'], a.LAPTOP)
        a.check_similarity(cases)
        title, method, target, adverse = cases[1][1][0]
        cases[3][1][2] = ('Different title',method.replace('R7','R8'),target,adverse)
        with self.assertRaisesRegex(ValueError,'duplicated case'):
            a.check_similarity(cases)

    def test_replays(self):
        text = (a.ROOT/'docs/engineering/annual/DEFECTS.md').read_text()
        for change in (text.replace('[F38]', '[F01]'), text.replace('W08-03 · 148.003', 'W08-03 · 149.003')):
            with self.assertRaises(ValueError):
                a.defect_replays(change)
        workers = {r['id']:r for g in self.groups for r in g[:-1]}
        for key, items in a.defect_replays(text).items():
            for case, label, control in items:
                worker = workers[key]
                self.assertEqual((worker['phase'], worker['requirement']), (10, case))
                self.assertIn(label, worker['action'])
                self.assertIn(control, worker['action'])

    def test_review_repairs(self):
        stages = {(r['requirement'], r['phase']):r for g in self.groups for r in g[:-1]}
        for key, phase, field, witness in [
            ('W05-06', 1, 'target', 'Absolute dot'),
            ('W18-01', 5, 'action', 'eight direction'),
            ('W22-06', 2, 'method', '√3'),
            ('W28-07', 7, 'action', 'revision-blind'),
            ('W31-14', 7, 'action', 'accumulated gradients'),
            ('W34-12', 2, 'action', 'nonuniform mesh'),
            ('W42-03', 10, 'target', 'obstructed holder'),
            ('W52-18', 10, 'method', 'Q4 pending'),
            ('W52-20', 10, 'method', 'previously accepted'),
        ]:
            self.assertIn(witness, stages[key, phase][field])
        self.assertIn('After the owner decision', a.integrate(self.groups[-1]))

    def test_bad_fields(self):
        for line in ('A||B', 'A|B', 'A|B| C', 'A|TODO|C', 'A|[fill in]|C'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                a.fields(line, 3)

    def test_duplicate_case_and_header_gap(self):
        rows = (a.BASE/'first.txt').read_text().splitlines()
        with TemporaryDirectory() as temp, patch.object(a, 'BASE', Path(temp)):
            for bad in ([rows[0], rows[1], rows[1]], ['@02|Wrong start']):
                (a.BASE/'first.txt').write_text('\n'.join(bad))
                with self.assertRaises(ValueError):
                    a.read_cases()

    def test_historical_boundary(self):
        jobs, record = a.plan.load()
        batches = a.plan.cycle.execution_batches(jobs)
        self.assertEqual((len(jobs), len(batches), max(batches)), (252, 48, 57))
        self.assertEqual(len(record['baseline']), 14)
        self.assertEqual(self.groups[0][0]['inputs'], ['57B.001'])
        self.assertTrue(set(jobs).isdisjoint(
            row['id'] for group in self.groups for row in group))
        self.assertIn('[negative]', a.returns.checklist('11.001'))
        self.assertIn('[11.001]', a.returns.checklist('11B.001'))

    def test_all_records_reach_final_gate(self):
        a.check_graph(self.groups)
        deps = {r['id']: r['inputs'] for g in self.groups for r in g}
        self.assertEqual(len(deps), 10980)
        visited = {'57B.001'}
        stack = ['599B.001']
        while stack:
            key = stack.pop()
            if key not in visited:
                visited.add(key)
                stack.extend(deps[key])
        self.assertEqual(visited, set(deps) | {'57B.001'})

    def test_orphan_cycle_and_bypass(self):
        self.reject(0, -1, inputs=self.groups[0][-1]['inputs'][1:])
        self.reject(0, 0, inputs=['599B.001'])
        self.reject(0, 0, inputs=['68.001'])
        self.reject(1, 0, inputs=['68B.001'])
        self.reject(1, 0, inputs=['57B.001', '68.001'])
        self.reject(1, 0, inputs=['68B.001', '68.002'])
        with self.assertRaises(ValueError):
            a.check_graph(self.groups[1:])

    def test_scope_alias_and_escape(self):
        first = self.groups[0][0]['scope'][0]
        for path in (first, first.upper(), first + '/inner', str(Path(first).parent),
                     '../other', '/absolute', 'a//b', r'a\b'):
            with self.subTest(path=path):
                self.reject(0, 1, scope=[path, 'docs/reports/68.002'])

    def test_report_only_and_gate_scope(self):
        for g, r in ((0, -1), (9, 0), (9, -1), (40, 3)):
            with self.subTest(group=g, row=r):
                self.reject(g, r, scope=self.groups[g][r]['scope'] + ['src/unassigned'])

    def test_identity_and_evidence(self):
        for mutation in (dict(id='68.002'), dict(requirement='W01-02'),
                         dict(role=' '), dict(method=''), dict(pins=['U999999']),
                         dict(track='missing'), dict(negative=self.groups[0][0]['target'])):
            with self.subTest(mutation=mutation):
                self.reject(0, 0, **mutation)

    def test_calendar(self):
        day = date(2027, 1, 1)
        for week in range(1, 53):
            self.assertEqual(a.dates(week), [str(day), str(day + timedelta(days=6))])
            day += timedelta(days=7)
        self.assertEqual(day, date(2027, 12, 31))
        self.assertIn('December 31', a.integrate(self.groups[-1]))
        self.assertEqual(self.groups[-1][-1]['dates'], ['2027-12-31']*2)
        self.assertEqual(self.groups[-1][-2]['dates'], a.dates(52))
        self.assertIn('2027-12-31', a.page(self.groups[-1]))
        self.reject(0, 0, dates=a.dates(2))
        self.reject(0, 0, hours=-1)
        self.reject(0, -1, hours=0)

    def test_release_environments(self):
        laptops = [r for g in self.groups for r in g if r['environment'] == a.LAPTOP]
        self.assertEqual(len(laptops), 13)
        self.assertEqual(laptops[-1]['id'], '599B.001')
        self.assertEqual([r['requirement'] for r in laptops[:-1]],
                         [f'M{m:02}-04' for m in range(1, 13)])
        self.reject(0, 0, environment=a.LAPTOP)
        self.reject(40, 3, environment=a.CLOUD)

    def test_return_criteria_roundtrip(self):
        for group in (self.groups[0], self.groups[9], self.groups[-1]):
            a.validate_prompts([group])
            gate = group[-1]
            matrix = a.returns.requirements(gate['id'], a.integrate(group))
            self.assertEqual(set(matrix), {'[combined]', '[negative]'} |
                             {f"[{r['id']}]" for r in group[:-1]})
            row = group[-2]
            checks = a.returns.requirements(row['id'], a.worker(row))
            self.assertIn(row['target'], checks['[C1]'])
            evidence = a.returns.rows_for(checks)
            for entry in evidence:
                entry['result'] = 'pass'
            data = dict(status='ready', checks=evidence, task=row['id'])
            a.returns.coverage(data, checks)
            evidence.pop()
            with self.assertRaises(ValueError):
                a.returns.coverage(data, checks)

    def test_walkthrough_coverage_and_bad_inputs(self):
        book = a.outcomes.book()
        report = a.outcomes.audit(self.groups, a.MONTHS)
        self.assertEqual((report['weeks'], report['featured_cases'], report['supporting_cases']), (52, 156, 884))
        self.assertEqual(report['operations'], 111)
        self.assertEqual(report['research_by_case'], dict(candidate=12, gap=623, partial=395, held=10))
        text = a.outcomes.BOOK.read_text()
        for bad in (text.replace('W01 |', 'W02 |'), text.replace('04 → 10 → 16', '04 → 04 → 16'),
                    text.replace('04 → 10 → 16', '21 → 10 → 16'), text.split('| W52 |')[0]):
            with self.assertRaises(ValueError):
                a.outcomes.parse_book(bad)
        for key in (None, 'W00', 'M00', 'M13', 'W53', '68.001'):
            with self.assertRaises(ValueError):
                a.outcomes.demo(key, self.groups, a.MONTHS)
        with self.assertRaises(ValueError):
            a.outcomes.demo('W01', self.groups[1:], a.MONTHS)
        for w, (picks, question) in book.items():
            brief = a.outcomes.demo(f'W{w:02}', self.groups, a.MONTHS)
            self.assertIn(question, brief)
            source = next(g for g in self.groups if g[0]['phase'] == 1 and g[0]['week'] == w)
            for k in picks:
                r = source[int(k[-2:])-1]
                for field in ('id', 'method', 'target', 'negative'):
                    self.assertIn(r[field], brief)

    def test_monthly_review_includes_each_week_once(self):
        seen = []
        for n, end in enumerate(a.MONTHS, 1):
            weeks = list(a.outcomes.month_weeks(n, a.MONTHS))
            seen.extend(weeks)
            g = next(g for g in self.groups if g[0]['week'] == end and g[0]['phase'] == 11)
            brief = a.outcomes.demo(f'M{n:02}', self.groups, a.MONTHS)
            self.assertIn(g[-1]['id'], brief)
            self.assertIn(a.LAPTOP, brief)
            for w in weeks:
                self.assertEqual(brief.count(a.outcomes.book()[w][1]), 1)
                for row in g:
                    self.assertIn(a.outcomes.focus(w), a.outcomes.guide(row, a.MONTHS))
            checks = a.returns.requirements(g[0]['id'], a.worker(g[0]))
            self.assertIn(f"W{weeks[0]:02}–W{end:02}", checks['[C3]'])
        self.assertEqual(seen, list(range(1, 53)))

    def test_capacity_counts_only_whole_groups(self):
        for budget, used, gate, cases, monthly in [
            (0, 0, '57B.001', 0, 0), (19, 0, '57B.001', 0, 0), (21, 20, '68B.001', 0, 0),
            (200, 200, '77B.001', 20, 0), (800, 800, '108B.001', 80, 4),
            (1360, 1360, '136B.001', 120, 4), (10400, 10400, '599B.001', 1040, 48)
        ]:
            r = a.outcomes.scope(str(budget), self.groups)
            self.assertEqual((r['whole_set_core'], r['last_required_gate'], r['complete_ten_stage_cases'],
                              r['required_monthly_checks']), (used, gate, cases, monthly))
            self.assertEqual(used + r['remaining_core'], 10400)
            self.assertEqual(r['unused'], budget-used)
        for key in (None, '-1', '17.5', '10401', 'all'):
            with self.assertRaises(ValueError):
                a.outcomes.scope(key, self.groups)

    def test_reuse_lookup_preserves_research_boundaries(self):
        with self.assertRaises(ValueError):
            a.outcomes.reuse('W01-21', self.groups)
        for key in ('W01-05', 'W34-10', 'W03-16'):
            report = a.outcomes.reuse(key, self.groups)
            reference = a.tools.routes()[key][1]
            for g in self.groups:
                if g[0]['phase'] != 1:
                    continue
                for r in g[:-1]:
                    self.assertEqual(r['requirement'] + ' · ' + r['id'] in report, r['operation'] == reference)
        self.assertIn(' · held', a.outcomes.reuse('W34-10', self.groups))
        self.assertIn('prior comparison quarantined', a.outcomes.reuse('W03-16', self.groups))

    def test_stage_handover_and_visible_return(self):
        for phase in range(1, 11):
            row = self.groups[phase-1][3]
            brief = a.worker(row)
            self.assertIn(row['method'], brief)
            self.assertIn('Walkthrough step 1 of 3', brief)
            self.assertIn('normalized value', a.returns.requirements(row['id'], brief)['[C3]'])
            self.assertIn('reuse W01-04' if phase == 1 else f"decision in {row['inputs'][1]}", brief)
        self.assertIn('Supporting check', a.worker(self.groups[0][0]))
        self.assertIn('Replay all 20 cases', a.integrate(self.groups[0]))

    def test_analytic_cases_do_not_require_fabricated_measurements(self):
        examples = {'W03-16': 'For propagated uncertainty', 'W18-01': 'If an independent node exists',
                    'W20-02': 'For inlet scaling', 'W47-13': 'If a solver reports',
                    'W52-10': 'For repeated sweeps'}
        for group in self.groups:
            if group[0]['phase'] == 1:
                for r in group[:-1]:
                    if r['requirement'] in examples:
                        expected = examples.pop(r['requirement'])
                        checks = a.returns.requirements(r['id'], a.worker(r))
                        self.assertIn(expected, checks['[C3]'])
                        self.assertIn('original target and challenge mandatory', checks['[C3]'])
                        self.assertIn(r['target'], checks['[C1]'])
                        self.assertIn(r['negative'], checks['[C4]'])
        self.assertFalse(examples)

    def test_output_drift_and_repair(self):
        # The initial contiguous pair exercises real pages, calendar and registry.
        groups = self.groups[:2]
        with TemporaryDirectory() as temp, patch.object(a, 'BASE', Path(temp)):
            self.assertEqual(a.compile_plan(groups, write=True)[0], 4)
            self.assertEqual(a.compile_plan(groups, write=True)[0], 0)
            for name in ('library/68.md', 'calendar.md', 'registry.jsonl'):
                path = a.BASE/name
                original = path.read_bytes()
                path.write_bytes(original[:-1])
                with self.assertRaisesRegex(ValueError, 'Stale'):
                    a.compile_plan(groups)
                self.assertEqual(path.read_bytes(), original[:-1])
                self.assertEqual(a.compile_plan(groups, write=True)[0], 1)
                self.assertEqual(path.read_bytes(), original)
            (a.BASE/'library/orphan.md').touch()
            with self.assertRaisesRegex(ValueError, 'Unexpected'):
                a.compile_plan(groups)


if __name__ == '__main__':
    unittest.main()
