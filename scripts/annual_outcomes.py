"""Read-only presentation of annual requirements. No scheduling or product claims."""
from collections import Counter
from functools import lru_cache
import re

if __package__:
    from . import annual_semantics as semantics, annual_tools as tools
else:
    import annual_semantics as semantics, annual_tools as tools

BOOK = semantics.ROOT / 'docs/engineering/annual/SHOWCASES.md'
PILOT = {'W01-05', 'W02-14', 'W03-16', 'W04-04', 'W05-02', 'W05-15', 'W06-09', 'W06-11'}

# The operator must be able to find the result again. These are observation
# points, not instructions to add 1,040 screens or to expand worker scopes.
VIEW = {
    'record': 'Compare the relevant saved fields by stable ID and identify any values that stayed unchanged.',
    'units': 'Show the original notation and normalized value and unit when conversion is valid. Explain any incompatible scales.',
    'evidence': 'Trace the result to its source or missing evidence. Identify stale revisions where present.',
    'graph': 'Trace an affected path or connection. If an independent node exists, show it stayed unaffected.',
    'access': 'Show the permitted or refused effect. For a mutation, check the actual write count.',
    'event': 'Show the first decisive event and the state immediately before and after it.',
    'budget': 'Display the measured or calculated resource use and its assumptions. Include failed attempts when applicable.',
    'exchange': 'Compare source and reopened fields and identify every loss or substitution.',
    'package': 'Match artifacts to their source versions and identify any missing or changed member.',
    'shape': 'Select the feature and show a measured section or invariant beside its dimensions.',
    'frame': 'Locate the witness in its declared frame, with scale and axes. For transforms show the corresponding point or direction.',
    'dof': 'Show the affected geometric relationship and, where motion is modeled, the remaining freedom or blocking constraint.',
    'drawing': 'Locate the affected mark on the sheet and match it to the model or source.',
    'number': 'Show the value, units or dimensionless convention, and governing assumptions together.',
    'balance': 'Show the signed terms in the balance. When a residual limit is specified compare it with the measured imbalance.',
    'limits': 'Show the controlling bound or interval and how it determines the reported quantity or verdict.',
    'numeric': 'Compare the computed value with the reference. If a solver reports a residual, show it separately from solution error.',
    'mesh': 'Locate the affected region or boundary. For a grid show cell connectivity or conservation. For inlet scaling show the dimensions and scale factors.',
    'time': 'Identify the relevant time or step and compare the resulting state against the reference.',
    'stats': 'Show inputs and assumptions. For sampled estimates include count and denominator. For propagated uncertainty show sensitivities and correlations.',
    'search': 'Show the alternatives and selection rule. Explain any rejection. For repeated sweeps compare inputs and results by run.',
    'signal': 'Align raw and derived traces on one time base and mark missing or excluded samples.',
    'rule': 'Show the decisive inputs and the rule that changed the verdict.',
}

ROUTE = {
    'gap': 'No specialist comparison. Test the existing caller and any applicable API step on the same fixture. '
           'Keep only the covered step and isolate the missing behavior.',
    'partial': 'Reproduce the supported step separately. Identify the untested part before extending Forge.',
    'candidate': 'Replay the proposal independently against the existing path. Keep it provisional.',
    'held': 'Exclude the held comparison. Require a new independent control before claiming agreement.',
}


def parse_book(text):
    weeks = {}
    for line in text.splitlines():
        if not line.startswith('| W') or line.startswith('| Week |'):
            continue
        match = re.fullmatch(r'\| W(\d{2}) \| (\d{2}) → (\d{2}) → (\d{2}) \| ([^|]+\?) \|', line)
        if not match:
            raise ValueError('Malformed walkthrough ' + line)
        week, a, b, c, question = match.groups()
        picks = (a, b, c)
        if (int(week) != len(weeks) + 1 or len(set(picks)) != 3
                or not all(1 <= int(i) <= 20 for i in picks)):
            raise ValueError('Check week and distinct case numbers for W' + week)
        weeks[int(week)] = tuple('W' + week + '-' + i for i in picks), question
    if len(weeks) != 52 or len({q for _, q in weeks.values()}) != 52:
        raise ValueError('Expected 52 distinct walkthroughs')
    return weeks


@lru_cache
def book():
    return parse_book(BOOK.read_text(encoding='utf-8'))


def month_weeks(month, ends):
    if not 1 <= month <= len(ends):
        raise ValueError('Use M01 through M12')
    return range((0, *ends)[month-1] + 1, ends[month-1] + 1)


def focus(week):
    cases, question = book()[week]
    return question + ' ' + ' → '.join(cases)


def evidence(row, ends):
    """Bind one visible observation to C3 without changing the role or scope."""
    if row['phase'] == 11:
        weeks = month_weeks(ends.index(row['week']) + 1, ends)
        return (f"Cover W{weeks.start:02}–W{weeks.stop-1:02} on the same candidate. "
                "Link each week's result or explicit hold for this review role.")
    d = semantics.decision(row)
    return (VIEW[d['procedure']] + ' Explain any undefined quantity and show the stated control instead. '
            'Keep the original target and challenge mandatory.')


def guide(row, ends):
    week = row['week']
    gate = 'B.' in row['id']
    if row['phase'] == 11:
        weeks = month_weeks(ends.index(week) + 1, ends)
        return ('**Monthly coverage** · Reconcile all weeks below against one candidate. '
                'Preserve each original input and acceptance bound. Record a separate verdict for each week. '
                'Missing evidence blocks the affected claim.\n\n'
                + '\n\n'.join(f'W{w:02} · {focus(w)}' for w in weeks))
    if gate:
        return ('**Walkthrough** · ' + focus(week) + '\n\n'
                'Show this stage on the combined candidate. Reset each fixture. Link the operator action, '
                'measured change and rejected input to the worker evidence. Replay all 20 cases. '
                'Name the first failed ID and last valid state if any step fails.')
    cases, question = book()[week]
    label = (f'Walkthrough step {cases.index(row["requirement"])+1} of 3'
             if row['requirement'] in cases else 'Supporting check')
    action = ROUTE[row['selection']['status']] if row['phase'] == 1 else (
        f"Read the decision in {row['inputs'][1]}. Identify this stage's new observation. "
        "Recheck the choice if the inputs, version or rights changed.")
    if row['phase'] == 1:
        action += (f" Compare shared operations with python3 -B scripts/plan.py --annual reuse {row['requirement']}. "
                   "Check the installed version against the issued product lock before relying on a probe.")
        if row['requirement'] in PILOT:
            action += (" Optional synthetic reference in python3 -B -m scripts.annual_pilot. "
                       "Exit 2 signals version drift. Preserve the research status and all missing checks.")
    return (f"**{label}** · {question}\n\n{action} "
            "Show the stage result through the existing caller, export or consuming view. "
            "Keep report-only work read-only.")


def audit(groups, ends):
    if set(VIEW) != set(semantics.PROCEDURES):
        raise ValueError('Review the observation points for every procedure')
    rows = [r for g in groups if g[0]['phase'] == 1 for r in g[:-1]]
    operations = Counter(r['operation'] for r in rows)
    selected = {k for picks, _ in book().values() for k in picks}
    keys = {r['requirement'] for r in rows}
    if len(keys) != len(rows) or len(selected) != 156 or not selected <= keys:
        raise ValueError('Walkthrough points to an unavailable case')
    if [w for m in range(1, 13) for w in month_weeks(m, ends)] != list(book()):
        raise ValueError('Review monthly coverage')
    for r in rows:
        if r['selection']['status'] not in ROUTE or not evidence(r, ends):
            raise ValueError('Missing decision for ' + r['id'])
    return dict(weeks=len(book()), featured_cases=len(selected), supporting_cases=len(keys-selected),
                operations=len(operations), research_by_case=Counter(r['selection']['status'] for r in rows))


def demo(key, groups, ends):
    """Derive demonstration IDs directly from the same groups as the dispatcher."""
    if not key or not re.fullmatch(r'W(0[1-9]|[1-4]\d|5[0-2])|M(0[1-9]|1[0-2])', key):
        raise ValueError('Use demo W01 through W52 or M01 through M12')
    index = int(key[1:])
    weeks = month_weeks(index, ends) if key[0] == 'M' else [index]
    lines = ['# ' + key + ' · Preview only', 'Separate synthetic fixtures. Reset between trials. '
             'No dispatch, measured performance or rights approval. Retain all 20 cases per week.']
    for week in weeks:
        steps = [g for g in groups if g[0]['week'] == week and g[0]['phase'] <= 10]
        if [g[0]['phase'] for g in steps] != list(range(1, 11)):
            raise ValueError(f'Incomplete walkthrough W{week:02}')
        cases, question = book()[week]
        lines += [f'## W{week:02} · {question}', steps[0][0]['demo'],
                  f"Entry {steps[0][0]['inputs'][0]} · first result {steps[0][-1]['id']} · "
                  f"preview and cancel {steps[3][-1]['id']} · independent replay {steps[-1][-1]['id']}"]
        for case in cases:
            path = [next(r for r in g[:-1] if r['requirement'] == case) for g in steps]
            r = path[0]
            status = r['selection']['status']
            lines += [f"### {case} · {r['title']} · {r['id']} to {path[-1]['id']}",
                      r['method'], 'Expected · ' + r['target'], 'Challenge · ' + r['negative'],
                      evidence(r, ends), f"Compare {r['adapter']} with {tools.describe(r)}. "
                      f"Research {status}. {ROUTE[status]}",
                      f"Full preview · python3 -B scripts/plan.py --annual prompt {r['id']}"]
    if key[0] == 'M':
        release = next(g for g in groups if g[0]['week'] == weeks[-1] and g[0]['phase'] == 11)
        lines += [f"## Monthly review · {release[-1]['id']}"]
        lines.extend(f"{r['id']} · {r['role']} · {r['environment']}" for r in release[:-1])
    return '\n\n'.join(lines)


def scope(key, groups):
    """Translate a modeled core count to a prefix, never an authorization."""
    if not key or not re.fullmatch(r'0|[1-9][0-9]{0,4}', key) or int(key) > 10400:
        raise ValueError('Supply a projected core count from 0 through 10400')
    budget = int(key)
    core = monthly = cases = gates = 0
    last = '57B.001'
    weeks = []
    for group in groups:
        gate = group[-1]
        count = len(group)-1
        if gate['phase'] == 11:
            monthly += count
        elif core + count > budget:
            break
        else:
            core += count
            if gate['phase'] == 10:
                cases += count
                weeks.append(f"W{gate['week']:02}")
        gates += 1
        last = gate['id']
    return dict(preview='Conditional on the approved bridge, every intervening gate and separate monthly resources.',
                projected_core=budget, whole_set_core=core, unused=budget-core,
                integration_gates=gates, required_monthly_checks=monthly,
                last_required_gate=last, complete_ten_stage_cases=cases,
                complete_walkthroughs=weeks, unfinished_case_stages=core-cases*10,
                remaining_core=10400-core)


def reuse(key, groups):
    """Find comparable library operations without implying interchangeable models."""
    cases = [r for group in groups if group[0]['phase'] == 1 for r in group[:-1]]
    seed = next((r for r in cases if r['requirement'] == key), None)
    if seed is None:
        raise ValueError('Supply a weekly case such as W01-05')
    operation = seed['operation']
    peers = [r for r in cases if r['operation'] == operation]
    lines = ['# ' + key + ' · ' + tools.describe(seed),
             'Preview only. Compare the shared API step. Keep units, model assumptions, rights, '
             'validation and adverse controls specific to each case. Only consult an earlier '
             'implementation if it was received and still matches the caller. Later entries are '
             'planning references. Never inherit approval or use a held comparison.',
             ' | '.join(f'{status} {count}' for status, count in
                        sorted(Counter(r['selection']['status'] for r in peers).items()))]
    for r in peers:
        decision = semantics.decision(r)
        status = r['selection']['status']
        marker = ' · prior comparison quarantined' if decision['quarantine'] else ''
        lines.append(f"{r['requirement']} · {r['id']} · {r['title']} · {decision['procedure']} · "
                     f"{status}{marker}\n{r['method']} → {r['target']}\nChallenge · {r['negative']}")
    return '\n\n'.join(lines)
