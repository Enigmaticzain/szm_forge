"""Read-only proof of the boundary between the issued plan and annual previews."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import re
import subprocess

if __package__:
    from . import annual, plan
else:
    import annual, plan

cycle, flow, require = plan.cycle, plan.flow, plan.require
HERE = annual.REPORT / 'legacy'


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=plan.unique)


def inventory(snapshot):
    """Extend the original GitHub capture without dropping older PRs or branch-only work."""
    prior = read(annual.REPORT / 'github.json')
    pulls = {k: v for k, v in prior['pulls'].items() if v['state'] == 'open'}
    heads = prior['heads'].copy()
    require(snapshot['main'] == prior['main'] == annual.handoff.BASELINE, 'Control changed')
    for path in ('SECURITY.md', 'agent_plans/record.json'):
        require(sha256((plan.ROOT / path).read_bytes()).hexdigest() == snapshot['sha256'][path],
                f'Review changes to {path}')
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
            and pulls['160']['head'] == annual.handoff.CURRENT,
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


def boundary(jobs, products, qualified):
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
    label, _, _ = flow.next_work(plan.ROOT, batches, products, signed=matched)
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


def check_remote(snapshot, jobs):
    """Compare immutable PR identities and the published chain. No account or claim writes."""
    pulls, heads = inventory(snapshot)
    repo = plan.returns.REPO

    def run(*args):
        return subprocess.check_output(args, cwd=plan.ROOT, text=True, timeout=60).strip()

    remote = {ref.removeprefix('refs/heads/'): sha for sha, ref in
              (line.split() for line in run('git', 'ls-remote', '--heads', 'origin').splitlines())}
    query = '.[] | [.number,.head.sha,.head.ref,.base.ref,.draft,.title] | @json'
    lines = run('gh', 'api', '--paginate', f'repos/{repo}/pulls?state=open&per_page=100', '--jq', query)
    seen, tasks = {}, {}
    for line in lines.splitlines():
        number, head, branch, base, draft, title = json.loads(line)
        seen[str(number)] = dict(state='open', head=head, branch=branch, base=base, draft=draft)
        match = plan.returns.TITLE.match(title) or re.search(r'(?<![\w.])(11\.\d{3})(?![\d.])', title)
        if match and match[1].startswith('11.'):
            tasks[number] = match[1]
    # This report cannot embed the SHA of its own future commit. Still check its PR and target.
    own = pulls['156']['branch']
    require(remote.get(own) and seen.get('156', {}).get('head') == remote[own], 'Refresh #156')
    heads[own] = remote[own]
    pulls['156'] = pulls['156'] | {'head': remote[own]}
    require(pulls == seen and heads == remote, 'PR or branch drift. Reconcile before relying on this audit.')
    require(tasks == {p['number']: key for key, rows in snapshot['assignments'].items() for p in rows},
            'Set 11 submission moved')
    require(run('git', 'rev-parse', 'origin/main') == snapshot['main'], 'Refresh control checkout')
    settings = json.loads(run('gh', 'api', f'repos/{repo}/branches/main'))
    require(settings['commit']['sha'] == snapshot['main'] and settings['protected'] == snapshot['main_protected']
            and settings['protection']['required_status_checks']['enforcement_level'] == snapshot['status_enforcement'],
            'Review current main protections')
    require(published(jobs) == ({10: flow.SOURCE}, {}),
            'Reconcile published integration evidence')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='also check GitHub and full origin/main history')
    args = parser.parse_args()
    snapshot = read(HERE / 'current.json')
    jobs, record = plan.load()
    with (HERE / 'transition.csv').open(newline='', encoding='utf-8') as file:
        decisions = verify_ledger(snapshot, jobs, record, list(csv.DictReader(file)))
    if args.live:
        check_remote(snapshot, jobs)
    products = {int(n): sha for n, sha in snapshot['working_products'].items()}
    qualifications = {int(n): sha for n, sha in snapshot['handoffs'].items()}
    state = boundary(jobs, products, qualifications)
    print(json.dumps(dict(snapshot=snapshot['read_utc'], decisions=decisions, **state), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f'Transition audit stopped. {exc}') from exc
