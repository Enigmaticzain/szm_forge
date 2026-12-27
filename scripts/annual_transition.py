"""Read-only proof of the boundary between the issued plan and annual previews."""
import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
import csv
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import ModuleType

if __package__:
    from . import annual, plan
else:
    import annual, plan

cycle, flow, require = plan.cycle, plan.flow, plan.require
HERE = annual.REPORT / 'legacy'
CONTROL = 'ff73ca64526cb29b796ae9584efe8f7393f80638'
SECURITY = 'c8464b8bf6018f5e86ddd1734d2ea7c27d7e001801b3f2994018f3a6ad6dd266'


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=plan.unique)


def inventory(snapshot):
    """Extend the original GitHub capture without dropping older PRs or branch-only work."""
    prior = read(annual.REPORT / 'github.json')
    pulls = {k: v for k, v in prior['pulls'].items() if v['state'] == 'open'}
    heads = prior['heads'].copy()
    require(snapshot['main'] == prior['main'] == annual.handoff.BASELINE, 'Control changed')
    for path in ('SECURITY.md', 'agent_plans/record.json'):
        allowed = {snapshot['sha256'][path]}
        if path == 'SECURITY.md':
            allowed.add(SECURITY)  # The combined checkout includes #227's defensive policies.
        require(sha256((plan.ROOT / path).read_bytes()).hexdigest() in allowed, f'Review changes to {path}')
    for number, item in snapshot['additional_pulls'].items():
        require(number not in pulls and item['branch'] not in heads and item['state'] == 'open',
                f'Review changed PR #{number}')
        pulls[number] = item
        heads[item['branch']] = item['head']
    require(len(pulls) == snapshot['open_prs'] == 73 and len(heads) == snapshot['branches'] == 176,
            'Reconcile the full inventory')
    for number, item in pulls.items():
        require(heads[item['branch']] == item['head'] and plan.SHA.fullmatch(item['head']),
                f'Head changed for #{number}')
    for child, parent in [('155', '154'), ('160', '157')]:
        require(pulls[child]['base'] == pulls[parent]['branch'] and pulls[parent]['base'] == 'main',
                f'Review stack #{child} on #{parent}')
    require(pulls['157']['head'] == annual.handoff.ARCH and pulls['158']['head'] == annual.handoff.EXPANDED
            and pulls['160']['head'] == annual.handoff.BOM_SNAPSHOT,
            'Refresh architecture and research evidence')
    other = snapshot['alternate']
    require(other['task'] == '11.008' and other['head'] == heads[other['branch']]
            and other['base'] == flow.SOURCE and other['status'] == 'blocked', 'Recover 11.008')
    return pulls, heads


def verify_ledger(snapshot, jobs, record, rows):
    pulls, _ = inventory(snapshot)
    batches = cycle.execution_batches(jobs)
    assignments = snapshot['assignments']
    require(len(jobs) == 252 and list(batches) == list(range(10, 58))
            and len(record['baseline']) == 14 and len(record['accepted']) == 28
            and plan.available(jobs, record) == ['3.002'], 'Review changed owner history')
    require(set(assignments) == set(batches[11]) and len(assignments) == 24, 'Missing Set 11 worker')
    require(snapshot['issued_base'] == flow.SOURCE and snapshot['package_source'] == flow.ARCHIVE
            and snapshot['working_products'] == {'10': flow.SOURCE} and snapshot['handoffs'] == {},
            'Review changed development or qualification evidence')
    integrators = cycle.batch_ids(batches)
    require(len(rows) == 300 and {r['id'] for r in rows} == jobs.keys() | integrators.keys(),
            'Missing or duplicate legacy card')
    inherited = set()
    for row in rows:
        key = row['id']
        job = jobs.get(key)
        n = plan.task_stage(job, batches) if job else integrators[key]
        card = job.path if job else cycle.card_path(n)
        inputs = job.inputs if job else batches[n]
        require(int(row['execution_batch']) == n and row['card'] == 'agent_plans/' + card
                and row['inputs'] == ' '.join(inputs) and row['kind'] == ('worker' if job else 'integration'),
                f'Restore {key} and its dependencies')
        candidates = assignments.get(key, [])
        evidence = []
        for pr in candidates:
            num = pr['number']
            require(pulls[str(num)]['head'] == pr['head'] and pulls[str(num)]['base'] == 'main'
                    and plan.SHA.fullmatch(pr['tested']) and int(pr['tested'], 16), f'Recheck #{num}')
            require(pr['status'] in plan.returns.STATES, f'Invalid return state for #{num}')
            expected = pr['status']
            if pr['base'] != flow.SOURCE:
                require(num == 146 and pr['base'] == snapshot['main'], f'Unexpected base for #{num}')
                expected = 'wrong-base'
            elif expected == 'ready':
                require(pr['criteria'] in ('covered', 'refresh-evidence'), f'Review evidence for #{num}')
                expected = 'unowned' if pr['criteria'] == 'covered' else 'refresh-evidence'
            require(pr['pr155_dispatch'] == expected and expected != 'ready', f'Review #{num}')
            evidence.append(f"#{num}@{pr['head']}={pr['status']}")
        require(row['snapshot_pr155'] == ' '.join(evidence), f'Reconcile prior contributions for {key}')
        if key in record['accepted']:
            decision = 'preserve'
            require(plan.context_packet(key, jobs, record, products={})['replay_only'], key)
        elif n < 10:
            decision = 'reconcile'
        elif n == 10:
            decision = 'transfer'
        elif n == 11 and job:
            decision = ['recover', 'resume', 'resolve duplicates'][min(len(candidates), 2)]
            inherited.update(set(inputs) & set(batches[10]))
            if key >= '11.004':
                require(job.scope == (f'docs/reports/{key}',) and not any(
                    p.get('product_files') for p in candidates), f'{key} is report-only')
        else:
            decision = 'combine' if n == 11 else 'retain'
        require(decision == row['decision'], f'Restore {key} disposition')
    require(inherited == set(batches[10]), 'Unassigned Set 10 checks')
    for n in range(58, 68):
        require('Retired integration alias' in (plan.PLAN / cycle.card_path(n)).read_text(),
                f'Review alias {n}B')
    return Counter(row['decision'] for row in rows)


def boundary(jobs, products, qualified, *, root=None):
    """Inspect dispatcher results, never turn a qualified product into an annual issue."""
    batches = cycle.execution_batches(jobs)
    first = next(annual.generate())
    gate = f'{max(batches)}B.001'
    require(gate == '57B.001' and first[0]['id'] == '68.001'
            and all(w['inputs'] == [gate] for w in first[:-1]), 'Broken annual dependency')
    require(list(products) == list(range(10, max(products) + 1)) and products.keys() <= batches.keys()
            and products[10] == flow.SOURCE, 'Missing working product')
    require(list(qualified) == list(range(10, 10 + len(qualified))) and qualified.keys() <= batches.keys(),
            'Missing historical handoff')
    matched = (products.keys() == qualified.keys() == batches.keys()
               and qualified[10] in (flow.ARCHIVE, flow.SOURCE)
               and all(qualified[n] == products[n] for n in batches if n >= flow.FIRST_BATCH))
    label, _, _ = flow.next_work(root or plan.ROOT, batches, products, signed=matched)
    require((label is None) == matched, 'Dispatcher and qualification disagree')
    return dict(development=label, handoffs=len(qualified), inherited_gates=len(batches),
                dependency=gate, dependency_verified=matched, annual='preview only')


def published(jobs):
    """Read the actual returns and signed evidence independently, as the dispatcher does."""
    products = plan.working_products(jobs)
    qualified = plan.handoffs(jobs, published=True)
    if 10 in qualified:
        # Working dispatch starts at 11, so bind the carried 10B return separately.
        row = read(plan.ROOT / plan.returns.path('10B.001'))
        require(row['base'] == cycle.START and row['tested'] == qualified[10],
                'Reconcile 10B return with its handoff')
    return products, qualified


def reconcile(frozen, update):
    """Index all submissions, keeping branch-only work and closed PRs separate."""
    pulls, heads = inventory(frozen)
    require(update['classifier'] == pulls['155']['head'], 'Review the ownership rules')
    original = {p['number']: (task, p) for task, rows in frozen['assignments'].items() for p in rows}
    active, prior, others = ({task: [] for task in frozen['assignments']} for _ in range(3))
    numbers = set()
    for row in update['submissions']:
        num, key = row['number'], row['task']
        head, branch = row['head'], row['branch']
        require(key in active and num not in numbers and type(row['draft']) is bool, f'Reconcile #{num}')
        numbers.add(num)
        require(all(plan.SHA.fullmatch(row[k]) and int(row[k], 16)
                    for k in ('head', 'base', 'tested', 'return_blob'))
                and row['status'] in plan.returns.STATES and row['reported_owner'].strip(),
                f'Invalid report for #{num}')
        item = dict(state='open', branch=branch, head=head, base='main', draft=row['draft'])
        if num in original:
            old_key, old = original[num]
            require(old_key == key and pulls[str(num)] == item
                    and all(old[k] == row[k] for k in ('base', 'tested', 'status', 'pr155_dispatch'))
                    and old.get('product_files', []) == row['product_files'], f'Restore #{num}')
        else:
            require(str(num) not in pulls and branch not in heads and row['closed_at'] is None,
                    f'Unexpected branch or closure for #{num}')
            pulls[str(num)] = item
            heads[branch] = head
            expected = 'wrong-base' if row['base'] == frozen['main'] else (
                'unowned' if row['status'] == 'ready' else row['status'])
            require(row['base'] in (flow.SOURCE, frozen['main']) and row['pr155_dispatch'] == expected,
                    f'Replay #155 against #{num}')
        # Keep the actual extra file on #166 visible. A passing rollup cannot expand scope.
        outside = row['product_files'] if key >= '11.004' else []
        require(outside == (['scripts/test_set_cycle.py'] if num == 166 else []), f'Review scope of #{num}')
        pr = row | dict(outside_scope=outside)
        if row['closed_at'] is not None:
            require(row['closed_at'] and row['rollup'] is None, f'Recheck closed #{num}')
            del pulls[str(num)]
            prior[key].append(pr)
        else:
            require(row['rollup'] == ('FAILURE' if num in update['failed_rollups'] else 'SUCCESS'),
                    f'Recheck CI for #{num}')
            active[key].append(pr)
    require(numbers == original.keys() | set(range(161, 180)), 'Missing Set 11 submission')
    require({p['number'] for rows in prior.values() for p in rows} ==
            {125, 126, 127, 130, 135, 136, 138, 139, 140, 148}, 'Reconcile closed PRs')
    alias = active['11.002'][0]
    require(update['alternates'] == [dict(task='11.002', branch='arena/a7c5df9d-szm-forge',
            **{k: alias[k] for k in ('head', 'tested', 'base', 'status')}), frozen['alternate']],
            'Review branch-only work')
    for row in update['alternates']:
        heads[row['branch']] = row['head']
        others[row['task']].append(row)
    require(len(pulls) == update['open_prs'] == 82 and len(heads) == update['branches'] == 196,
            'Reconcile the refreshed inventory')
    return frozen | update | dict(assignments=active, prior=prior, alternates=others,
                                  pulls=pulls, heads=heads)


def remote_inventory():
    """Read all pages, including closed submissions and their actual merge timestamps."""
    repo = plan.returns.REPO

    def run(*args):
        return subprocess.check_output(args, cwd=plan.ROOT, text=True, timeout=90).strip()

    def api(path):
        return json.loads(run('gh', 'api', f'repos/{repo}/{path}'), object_pairs_hook=plan.unique)

    heads = {ref.removeprefix('refs/heads/'): sha for sha, ref in
             (line.split() for line in run('git', 'ls-remote', '--heads', 'origin').splitlines())}
    query = ('.[] | [.number,.head.sha,.head.ref,.base.ref,.draft,.title,.head.repo.full_name,'
             '.state,.closed_at,.merged_at] | @json')
    lines = run('gh', 'api', '--paginate', f'repos/{repo}/pulls?state=all&per_page=100', '--jq', query)
    pulls = {}
    for line in lines.splitlines():
        number, head, branch, target, draft, title, source, state, when, merged = json.loads(line)
        require(source == repo and str(number) not in pulls, f'Check PR source and identity #{number}')
        match = plan.returns.TITLE.match(title) or re.search(r'(?<![\w.])(\d+B?\.\d{3})(?![\d.])', title)
        pulls[str(number)] = dict(head=head, branch=branch, target=target, draft=draft, state=state,
                                  task=match[1] if match else None, closed_at=when, merged_at=merged)
    settings = api('branches/main')
    require(settings['commit']['sha'] == heads['main'], 'Main moved during capture')
    ledger = run('git', 'ls-remote', 'origin', 'refs/claims/ledger').split()
    require(len(ledger) == 2 and plan.SHA.fullmatch(ledger[0]), 'Missing shared ledger')
    raw = run('gh', 'api', f'repos/{repo}/contents/ledger.json?ref={ledger[0]}',
              '-H', 'Accept: application/vnd.github.raw+json')
    state = json.loads(raw, object_pairs_hook=plan.unique)
    # Do not export private ledger fields or infer authority from the absence of a lease.
    require(state['schema'] == 'szm-ownership/2' and state['claims'].keys() == state['receipts'].keys() == {'24.001'},
            'Reconcile new ownership or submission evidence with the shared manager')
    claim, receipt = state['claims']['24.001'], state['receipts']['24.001']
    require(claim['expires_at'] + 120 <= time.time(), 'Review live or expiring ownership')
    expired = {'24.001': {k: claim[k] for k in ('branch', 'holder', 'expires_at')}}
    receipts = {'24.001': {k: receipt[k] for k in ('branch', 'holder', 'base', 'tested')}}
    pr = pulls['231']
    require(pr['task'] == '24.001' and plan.SHA.fullmatch(pr['head']), 'Review submission #231')
    with current_tools() as control:
        validator = control.returns
        raw = run('gh', 'api', f"repos/{repo}/contents/{validator.path('24.001')}?ref={pr['head']}",
                  '-H', 'Accept: application/vnd.github.raw+json')
        row = validator.validate(validator.parse(raw), '24.001', ready=True)
        validator.check_ownership(row, pr['branch'], state['receipts'])
    return dict(main=heads['main'], heads=heads, pulls=pulls, main_protected=settings['protected'],
                status_enforcement=settings['protection']['required_status_checks']['enforcement_level'],
                rules=[r['type'] for r in api('rules/branches/main')], ledger=ledger[0], claims={},
                expired=expired, receipts=receipts)


@contextmanager
def current_tools():
    """Read only three reviewed control modules at the fixed SHA, never code from a PR checkout."""
    package = '_annual_control_27'
    with TemporaryDirectory() as folder:
        for module in ('dispatch', 'returns', 'claims'):
            path = Path(folder) / (module + '.py')
            path.write_bytes(subprocess.check_output(
                ['git', 'show', f'{CONTROL}:scripts/{path.name}'], cwd=plan.ROOT))
        namespace = ModuleType(package)
        namespace.__path__ = [folder]
        sys.modules[package] = namespace
        try:
            yield import_module(package + '.dispatch')
        finally:
            for name in list(sys.modules):
                if name == package or name.startswith(package + '.'):
                    del sys.modules[name]


def summary(key, raw, blob, validator):
    """Retain malformed checkpoints for recovery, without crediting the author's ready label."""
    row = validator.parse(raw)
    result = dict(return_blob=blob, status=row['status'], base=row['base'], tested=row['tested'],
                  reported_owner=row['owner'])
    try:
        validator.validate(row, key)
        validator.coverage(row, plan.returns.checklist(key))
    except ValueError as exc:
        result['problem'] = str(exc)
    return result


def control_evidence(jobs, main, *, remote=None):
    """Replay dispatch from the exact main tree even when the planning branch predates it."""
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=plan.ROOT)

    require(git('rev-parse', 'origin/main').decode().strip() == main, 'Refresh origin/main history')
    if remote is not None:
        require(main == CONTROL and sha256(git('show', main + ':SECURITY.md')).hexdigest() == SECURITY,
                'Review changed main policy or control code')
    for path in ('agent_plans/sets', 'agent_plans/record.json'):
        require(plan.git_ok('diff', '--quiet', main, '--', path), f'Reconcile control changes in {path}')
    batches = cycle.execution_batches(jobs)
    main_returns, replay = {}, {}
    tools = current_tools() if remote is not None else nullcontext(flow)
    with TemporaryDirectory() as folder, tools as dispatcher:
        root = Path(folder)
        # Only read Git objects. Never check out a PR or import code from the receiving tree.
        (root / '.git').write_text('gitdir: ' + git('rev-parse', '--absolute-git-dir').decode())
        files = git('ls-tree', '-r', main, '--', 'docs/reports').decode().splitlines()
        for entry in files:
            info, name = entry.split('\t', 1)
            match = re.fullmatch(r'docs/reports/(\d+B?\.\d{3})/(return|handoff)\.json', name)
            if not match:
                continue
            require(info.startswith('100644 blob '), f'Non-regular evidence {name}')
            blob = info.split()[-1]
            raw = git('cat-file', 'blob', blob)
            file = root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(raw)
            if match[2] == 'return':
                main_returns[match[1]] = summary(match[1], raw, blob, dispatcher.returns)
        products = flow.working(root, batches, plan.git_ok)
        signed = cycle.history(root, jobs, plan.unique, lambda a, b: plan.git_ok(
            'merge-base', '--is-ancestor', a, b), published=True)
        for n in signed:
            previous = flow.SOURCE if n == flow.FIRST_BATCH else signed.get(n - 1, cycle.START)
            plan.returns.require_batch(root, n, batches[n], previous, True)
        if 10 in signed:
            row = main_returns['10B.001']
            require(row['base'] == cycle.START and row['tested'] == signed[10], 'Review 10B')
        stage = boundary(jobs, products, signed, root=root)['development']
        if remote is not None:
            stage, ids, rows = dispatcher.next_work(root, batches, products, live=True, repo=plan.ROOT,
                                                    claims=remote['claims'], receipts=lambda: remote['receipts'])
            replay = dict(current_ids=ids, dispatch={k: v['state'] for k, v in rows.items()})
            require(replay['dispatch'] == {'13.001': 'published', '13.002': 'blocked', '13.003': 'blocked',
                                           '13B.001': 'blocked'}, 'Review changed live dispatch')
    require(git('rev-parse', 'origin/main').decode().strip() == main, 'Main moved during replay')
    return dict(working_products={str(k): v for k, v in products.items()},
                handoffs={str(k): v for k, v in signed.items()}, current=stage, published=main_returns, **replay)


def progress(previous, snapshot, jobs):
    """Distinguish integrated reports, superseded work, live recovery and out-of-order merges."""
    pulls, heads = snapshot['pulls'], snapshot['heads']
    require(snapshot['main'] == heads['main'] and snapshot['claims'] == {}
            and snapshot['ledger'] == 'e007bdd6b53ad14374e99e73c0623db563efbc90'
            and snapshot['receipts'].keys() == snapshot['expired'].keys() == {'24.001'},
            'Recheck main and the ownership ledger')
    require(all(pulls[k]['merged_at'] and pulls[k]['target'] == 'main' for k in ('154', '155'))
            and all(pulls[k]['state'] == 'open' and pulls[k]['head'] == pin
                    and pulls[k]['target'] == previous['pulls'][k]['base'] for k, pin in (
                        ('157', annual.handoff.ARCH), ('158', annual.handoff.LATEST_RESEARCH),
                        ('160', annual.handoff.CURRENT))),
            'Review the current ownership, architecture and research revisions')
    require({(name, sha) for name, sha in heads.items() if name != 'main'}
            <= {(p['branch'], p['head']) for p in pulls.values()}, 'Inspect branch-only work')
    for num, pr in pulls.items():
        require((pr['state'] == 'closed') == bool(pr['closed_at'])
                and (not pr['merged_at'] or pr['closed_at'])
                and (pr['closed_at'] or heads.get(pr['branch']) == pr['head']), f'Review #{num}')
    products, published_rows = snapshot['working_products'], snapshot['published']
    batches = cycle.execution_batches(jobs)
    stages = {key: n for n, keys in batches.items() for key in keys} | cycle.batch_ids(batches)
    last = max(map(int, products))
    require(products['10'] == flow.SOURCE and list(map(int, products)) == list(range(10, last+1)),
            'Broken published chain')
    for n in range(11, last+1):
        gate = f'{n}B.001'
        for key in [*batches[n], gate]:
            row = published_rows.get(key)
            require(row and row['status'] == 'ready' and row['base'] == products[str(n-1)]
                    and (key != gate or row['tested'] == products[str(n)] != row['base']),
                    f'Reconcile published {key}')
    current = snapshot['current']
    require(current == f'{last+1}B' and snapshot['handoffs'] == {}, 'Review changed development or qualification')
    current_ids = snapshot['current_ids']
    require(current_ids == [current + '.001'] and snapshot['dispatch'] == {
        '13.001': 'published', '13.002': 'blocked', '13.003': 'blocked', '13B.001': 'blocked'},
        'Review changed integration eligibility')
    ids = set(published_rows) | set(current_ids)
    tracked = {num: pr for num, pr in pulls.items() if pr['task'] in stages
               and (stages[pr['task']] > 10 or pr['task'] == '10B.001')}
    require(tracked.keys() == snapshot['reports'].keys(), 'Reconcile missing submission evidence')
    ids.update(pr['task'] for pr in tracked.values())
    active, prior, merged = ({k: [] for k in sorted(ids)} for _ in range(3))
    for num, pr in tracked.items():
        key = pr['task']
        report = snapshot['reports'][num]
        require(pr['target'] == 'main' and (report.get('problem') or (
            report['status'] in plan.returns.STATES and report['reported_owner'].strip()
            and all(plan.SHA.fullmatch(report[k]) for k in ('base', 'tested', 'return_blob')))),
            f'Review report #{num}')
        dest = merged if pr['merged_at'] else prior if pr['closed_at'] else active
        dest[key].append(dict(number=int(num), **pr, **report))
    for item in previous['submissions']:
        num = str(item['number'])
        require(num in tracked and tracked[num]['task'] == item['task'], f'Restore Set 11 evidence #{num}')
        if tracked[num]['head'] == item['head']:
            require(snapshot['reports'][num]['return_blob'] == item['return_blob'], f'Restore report #{num}')
    for key, receipt in snapshot['receipts'].items():
        require(len(active[key]) == 1 and all(active[key][0][k] == receipt[k] for k in ('branch', 'base', 'tested')),
                f'Review {key} receipt')
    for key, state in snapshot['dispatch'].items():
        if state == 'published':
            require(published_rows[key]['status'] == 'ready' and not active[key], f'Recheck published {key}')
        else:
            require(len(active[key]) == 1 and active[key][0]['status'] == state, f'Recheck open {key}')
    actions = {}
    for key, rows in active.items():
        if key == '10B.001':
            action = 'reconcile historical package and qualification evidence'
        elif stages[key] <= last:
            action = 'preserve published return and reconcile remaining PRs' if rows else 'preserve published return'
        elif key in snapshot['dispatch']:
            action = snapshot['dispatch'][key]
        else:
            action = 'hold for issued base'
        actions[key] = action
    alternates = {key: [p | dict(still_remote=heads.get(p['branch']) == p['head']) for p in items]
                  for key, items in previous['alternates'].items()}
    return snapshot | dict(assignments=active, prior=prior, merged=merged, alternates=alternates,
                           actions=actions, current_ids=current_ids, issued_base=flow.SOURCE,
                           package_source=flow.ARCHIVE, branches=len(heads),
                           open_prs=sum(p['state']=='open' for p in pulls.values()))


def latest():
    previous = reconcile(read(HERE / 'current.json'), read(HERE / 'set11.json'))
    snapshot = read(HERE / 'dec27.json')
    require(snapshot['main'] == CONTROL
            and len(snapshot['heads']) == 92 and len(snapshot['pulls']) == 230
            and len(snapshot['reports']) == 71 and len(snapshot['published']) == 35,
            'Refresh the complete December 27 inventory')
    return progress(previous, snapshot, plan.load()[0])


def check_remote(snapshot, jobs):
    """The planning PR may advance on its recorded branch. Reconcile every other change."""
    remote = remote_inventory()
    own = snapshot['pulls']['156']['branch']
    require(remote['pulls']['156']['head'] == remote['heads'][own], 'Refresh #156')
    remote['heads'][own] = snapshot['heads'][own]
    remote['pulls']['156']['head'] = snapshot['pulls']['156']['head']
    for key, observed in remote.items():
        require(snapshot[key] == observed, f'Reconcile remote {key} before relying on this audit')
    for num in ('154', '155', '227', '232', '233', *snapshot['reports']):
        pr = snapshot['pulls'][num]
        if pr['merged_at']:
            require(plan.git_ok('merge-base', '--is-ancestor', pr['head'], snapshot['main']),
                    f'Check merge ancestry of #{num}')
    for key, observed in control_evidence(jobs, snapshot['main'], remote=snapshot).items():
        require(snapshot[key] == observed, f'Reconcile published {key}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='also check GitHub and full origin/main history')
    args = parser.parse_args()
    snapshot = read(HERE / 'current.json')
    jobs, record = plan.load()
    with (HERE / 'transition.csv').open(newline='', encoding='utf-8') as file:
        decisions = verify_ledger(snapshot, jobs, record, list(csv.DictReader(file)))
    snapshot = latest()
    if args.live:
        check_remote(snapshot, jobs)
    products = {int(n): sha for n, sha in snapshot['working_products'].items()}
    qualifications = {int(n): sha for n, sha in snapshot['handoffs'].items()}
    with TemporaryDirectory() as empty:
        state = boundary(jobs, products, qualifications, root=Path(empty))
    require(state['development'] + 'B' == snapshot['current'], 'Review changed development stage')
    state['development'] = snapshot['current']
    print(json.dumps(dict(snapshot=snapshot['read_utc'], baseline_decisions=decisions,
                          working_products=products, recovery=snapshot['dispatch'],
                          **state), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f'Transition audit stopped. {exc}') from exc
