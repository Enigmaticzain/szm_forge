"""Read-only offline checks for outstanding annual evidence. No dispatch or approvals."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess
import sys

REPORT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPORT))
import acceptance
from reconstruction import register

PLAN = acceptance.ROOT / 'agent_plans/annual'
# Keys are independent obligations. Keep the original wording, status, owner and
# local replay command in acceptance.json. No command from a report is executed.
CONTROLS = {
    '41.6': 'incoming_behavior distinct_change feasibility prior_work independent_oracle counterexample',
    '41.16': 'original_owner first_failure repair regression adverse receiving_replay',
    '41.17': 'primary_sources dependency_closure hardware_cost rights alternatives tests consumer restrictions',
    '41.25': 'editable_project exports oracle error_limits edit_undo reopen adverse',
    '41.28': 'host drivers storage thermal cancellation exclusions',
    '41.30': 'configuration locks components launcher runtime version adverse cache',
    '41.34': 'specialty applicability scorecard reuse controls calculation adverse',
    '41.40': 'clean_checkout registry refusal_cases scoped_checks review hosted_ci discrepancies',
    '42.F': 'brief assumptions derivation units tolerance invalid_input',
    '42.H': 'authority reservation restart first_failure fix retest returned_bytes replay stale_refusal',
    '42.I': 'environment installed_identity inputs solver solution refinement adverse held_out',
    '42.J': 'authority ownership return ancestry independent_review checks combined receiving',
    '42.N': 'witness host backup launcher executable ui displayed_version restored_project adverse',
    '42.Q': 'research restrictions outcome independent_control assignments delivered receiving',
    '42.R': 'authority staffing queues ci reviews provider_calls failures rework receiving',
}
BLOCKED = {'42.J', '42.N', '42.R'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def parse(raw):
    return json.loads(raw, object_pairs_hook=acceptance.unique)


def validate_open(rows):
    opened = {k: r for k, r in rows.items() if r['current_status'] != 'documented'}
    require(opened.keys() == CONTROLS.keys(), 'Review changed outstanding IDs')
    require({k for k, r in opened.items() if r['current_status'] == 'blocked'} == BLOCKED,
            'Review changed blockers')
    return opened


def case_workers(records):
    cases = defaultdict(list)
    for record in records:
        if 'B.' not in record['id'] and record['phase'] != 11:
            cases[record['requirement']].append(record['id'])
    return dict(cases)


def audit():
    rows = validate_open(acceptance.validate(acceptance.read(), (REPORT / 'DIRECTIVE.md').read_text()))
    with (PLAN / 'registry.jsonl').open() as stream:
        records = [parse(line) for line in stream]
    jobs = {r['id']: r for r in records}
    gates = {k: r['inputs'] for k, r in jobs.items() if 'B.' in k}
    workers = set(jobs) - gates.keys()
    core = {k for k in workers if jobs[k]['phase'] != 11}
    cases = case_workers(records)
    require(len(jobs) == len(records) == 10980 and len(core) == 10400 and len(gates) == 532
            and all(len(group) in (4, 20) and all((w in core) == (len(group) == 20)
                                                    for w in group) for group in gates.values())
            and Counter(w for group in gates.values() for w in group) == Counter(workers),
            'Reconcile registry or receiving membership')
    intake = register.build()
    require(register.snapshot(intake) == parse(register.SNAPSHOT.read_bytes())
            and len(intake['records']) == 307 and len(cases) == 1040
            and cases == {k: v['workers'] for k, v in intake['cases'].items()},
            'Reconcile source restrictions or stage coverage')
    findings = parse((REPORT / 'current.json').read_bytes())['findings']
    require(len(findings) == 48 and {f'F{n:02}' for n in range(1, 39)} <= findings.keys(),
            'Reconcile defect coverage')
    for key, finding in findings.items():
        worker = finding['assignee']
        require(worker in gates[finding['gate']] and jobs[worker]['phase'] == 10
                and jobs[worker]['requirement'] == finding['case'] and finding['test'],
                f'{key} missing regression or wrong receiving gate')
    demos = re.findall(r'^## (\d\d) · ', (acceptance.ROOT / 'docs/engineering/annual/DEMOS.md').read_text(), re.M)
    require(demos == [f'{n:02}' for n in range(1, 21)], 'Reconcile machine specifications')
    rotor = (PLAN / 'library/436.md').read_text().split('## 436.011 ·')[1].split('## ')[0]
    require('12 rad/s and 18 rad within 1e-5' in rotor and 'Reject zero inertia' in rotor,
            'Review rotor limits')
    bom = (PLAN / 'library/71.md').read_text()
    require('72000 mm³ and 0.5616 kg' in bom and '1e-6 mm³ and 1e-12 kg' in bom,
            'Review BOM limits')
    keys = {
        '41.6': core, '41.16': findings, '41.17': intake['records'], '41.25': demos,
        '41.28': ['lightweight', 'standard'], '41.30': ['build'], '41.34': jobs,
        '41.40': ['planning'], '42.F': cases, '42.H': ['68.003'], '42.I': ['68.017'],
        '42.J': [*gates['68B.001'], '68B.001'],
        '42.N': ['clean', 'upgrade', 'reinstall', 'rollback'],
        '42.Q': [*cases, '71B.001'], '42.R': gates,
    }
    return rows, {k: sorted(v) for k, v in keys.items()}, gates, cases


def fields(obj, expected, context):
    require(isinstance(obj, dict) and obj.keys() == set(expected), f'{context} missing or extra fields')


def hex_id(value, length):
    require(isinstance(value, str) and re.fullmatch(f'[a-f0-9]{{{length}}}', value)
            and value != '0' * length, 'Invalid revision or digest')
    return value


def number(value):
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0, 'Invalid measurement')
    return value


def measurements(row, key, obs, candidate, gates, cases):
    if row == '41.16':
        finding = parse((REPORT / 'current.json').read_bytes())['findings'][key]
        fields(obs, ['assignee', 'gate', 'test', 'repair', 'received'], key)
        for field in ('assignee', 'gate', 'test'):
            require(obs[field] == finding[field], f'{key} wrong regression routing')
        hex_id(obs['repair'], 40)
        hex_id(obs['received'], 40)
    elif row == '41.28':
        fields(obs, ['cold', 'warm'], key)
        for trials in obs.values():
            require(isinstance(trials, list) and len(trials) == 5, 'Need five trials per mode')
            for trial in trials:
                fields(trial, ['startup_s', 'peak_mib', 'frame_ms', 'cancel_s'], key)
                require(all(number(n) > 0 for n in trial.values()), 'Incomplete profile')
    elif row in ('41.30', '42.N'):
        fields(obs, ['source', 'package', 'executable', 'ui', 'loaded_ui', 'displayed_source'], key)
        source = hex_id(obs['source'], 40)
        for name in ('package', 'executable', 'ui'):
            hex_id(obs[name], 64)
        require((source == candidate) == (key != 'rollback') and obs['displayed_source'] == source
                and obs['loaded_ui'] == obs['ui'], 'Stale installation or incorrect rollback')
    elif row in ('41.40', '42.H'):
        fields(obs, ['tested', 'reviewed', 'ci'], key)
        require(obs['tested'] == obs['reviewed'] == obs['ci'] == candidate, 'Stale head')
    elif row == '42.F' and key == 'W37-11':
        fields(obs, ['rad_s', 'rad', 'zero_inertia'], key)
        require(abs(number(obs['rad_s']) - 12) <= 1e-5 and abs(number(obs['rad']) - 18) <= 1e-5
                and obs['zero_inertia'] == 'refused', 'Rotor result or boundary failed')
    elif row == '42.I':
        fields(obs, ['fine_relative', 'coarse_relative'], key)
        require(number(obs['fine_relative']) < .001 < number(obs['coarse_relative']),
                'EXP-0241 convergence or negative control failed')
    elif row == '42.J':
        fields(obs, ['head', 'reviewed', 'ci', 'combined', 'received', 'tree', 'received_tree'], key)
        require(hex_id(obs['head'], 40) == obs['reviewed'] == obs['ci']
                and obs['combined'] == candidate and hex_id(obs['tree'], 40) == obs['received_tree'],
                'Review, CI or receiving tree drift')
        hex_id(obs['received'], 40)
        if key == '68B.001':
            require(obs['head'] == candidate, 'Wrong combined candidate')
    elif row == '42.Q' and key == '71B.001':
        fields(obs, ['quantity', 'mm3', 'kg', 'publication', 'legacy_restart', 'unknown_density'], key)
        require(type(obs['quantity']) is int and obs['quantity'] == 2
                and abs(number(obs['mm3']) - 72000) <= 1e-6 and abs(number(obs['kg']) - .5616) <= 1e-12
                and obs['publication'] == obs['legacy_restart'] == 'refused_mass_and_volume_separately'
                and obs['unknown_density'] == 'incomplete', '71B reconciliation failed')
    elif row == '42.Q':
        fields(obs, ['workers', 'received'], key)
        hex_id(obs['received'], 40)
        require(obs['workers'] == cases[key], f'{key} incomplete research chain')
    elif row == '42.R':
        fields(obs, ['elapsed_week', 'workers', 'received'], key)
        hex_id(obs['received'], 40)
        require(type(obs['elapsed_week']) is int and 1 <= obs['elapsed_week'] <= 52
                and obs['workers'] == gates[key], f'{key} invalid service week or bundle')
    else:
        fields(obs, [], key)


def throughput(items, gates, candidate):
    counts = Counter()
    seen = set()
    previous = 0
    for gate, workers in gates.items():
        obs = items[gate]['metrics']
        week = obs['elapsed_week']
        require(week >= previous and obs['received'] not in seen, 'Repeated or out-of-order receipt')
        previous = week
        seen.add(obs['received'])
        # Four-worker monthly reviews and B gates are required but earn no core credit.
        if len(workers) == 20:
            counts[week] += len(workers)
    require(obs['received'] == candidate, 'Wrong final receiving revision')
    # §05 says approximately 200. Keep individual misses visible even if
    # later weeks restore the annual average. This is never a sign-off.
    require(sum(counts.values()) == 10400, 'Incomplete annual population')
    return dict(core_per_elapsed_week=[counts[i] for i in range(1, 53)],
                below_target=[i for i in range(1, 53) if counts[i] < 200],
                sustained_200=all(counts[i] >= 200 for i in range(1, 53)))


def verify(row, keys, gates, cases, path, digest, candidate):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == hex_id(digest, 64), 'Untrusted index bytes')
    data = parse(raw)
    fields(data, ['requirement', 'candidate', 'items'], row)
    require(data['requirement'] == row and data['candidate'] == hex_id(candidate, 40),
            'Wrong requirement or candidate')
    items = data['items']
    fields(items, keys, 'Coverage')
    seen = set()
    for key, item in items.items():
        fields(item, ['producer', 'reviewer', 'trace', 'citations', 'metrics'], key)
        for role in ('producer', 'reviewer'):
            acceptance.check_text(item[role], role)
            require(re.fullmatch('[a-z0-9][a-z0-9._-]*', item[role]), 'Expected canonical account ID')
        require(item['reviewer'] != item['producer'], f'{key} self-review')
        trace = hex_id(item['trace'], 64)
        source = path.parent / trace
        require(trace not in seen and not source.is_symlink() and source.is_file(),
                f'{key} repeated, missing or linked trace')
        seen.add(trace)
        content = source.read_bytes()
        require(sha256(content).hexdigest() == trace, f'{key} changed trace')
        entries = content.decode().splitlines()
        reserved = {'requirement','candidate','subject','producer','reviewer','metrics',
                    *CONTROLS[row].split()}
        labels = Counter(line.partition('=')[0] for line in entries if '=' in line)
        require(all(labels[label] == 1 for label in reserved), f'{key} ambiguous trace')
        lines = set(entries)
        require({f'candidate={candidate}', f'subject={key}', f'requirement={row}',
                 'producer=' + item['producer'], 'reviewer=' + item['reviewer']} <= lines,
                f'{key} stale or misrouted trace')
        citations = item['citations']
        fields(citations, CONTROLS[row].split(), key)
        for name, excerpt in citations.items():
            acceptance.check_text(excerpt, name)
            require(f'{name}={excerpt}' in lines, f'{key} uncited {name}')
        require('metrics=' + json.dumps(item['metrics'], sort_keys=True, allow_nan=False) in lines,
                f'{key} metrics differ from trace')
        measurements(row, key, item['metrics'], candidate, gates, cases)
    if row == '42.J':
        gate = items['68B.001']['metrics']
        for field in ('tree', 'received'):
            require(all(item['metrics'][field] == gate[field] for item in items.values()),
                    'Multiple receiving products')
        require(len({item['metrics']['head'] for item in items.values()}) == len(items),
                'Repeated worker head')
    if row == '41.6':
        require(len({i['citations']['distinct_change'].strip().casefold() for i in items.values()})
                == len(items), 'Repeated change needs triage')
    if row == '42.N':
        require(items['clean']['metrics'] == items['upgrade']['metrics'] == items['reinstall']['metrics'],
                'Installed bytes changed across transitions')
    if row == '42.R':
        return throughput(items, gates, candidate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    for name in ('show', 'keys', 'verify'):
        mode.add_argument('--' + name, choices=CONTROLS, metavar='ID')
    parser.add_argument('--input', type=Path)
    parser.add_argument('--digest')
    parser.add_argument('--candidate')
    args = parser.parse_args()
    pins = (args.input, args.digest, args.candidate)
    if (args.verify and not all(pins)) or (not args.verify and any(v is not None for v in pins)):
        parser.error('--verify requires --input, --digest and --candidate together')
    try:
        rows, keys, gates, cases = audit()
        if args.keys:
            result = keys[args.keys]
        elif args.show:
            result = dict(rows[args.show], subjects=len(keys[args.show]),
                          required_citations=CONTROLS[args.show].split())
        else:
            observed = None
            if args.verify:
                observed = verify(args.verify, keys[args.verify], gates, cases, *pins)
            result = dict(open={k: r['current_status'] for k, r in rows.items()},
                          checks='coverage and local anchors', export_checked=args.verify,
                          production_credit=False, external_review_required=True)
            if observed is not None:
                result.update(observed)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, IndexError, TypeError, OverflowError,
            subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
