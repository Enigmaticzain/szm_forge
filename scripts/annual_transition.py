"""Read-only proof of the boundary between the issued plan and annual previews."""
import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
import csv
from datetime import datetime, timezone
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
FAILED_13B = '49626091ad992ff7d7ea64bb15790cba5416b7ab'
RECOVERY_13B = 'c89d4d75de0dfed71af9950aab5ab4522a39ad76'
REVIEW_13B = 'https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346'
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


def remote_inventory(*, recorded=None):
    """Read all pages, including closed submissions and their actual merge timestamps."""
    repo = plan.returns.REPO

    def run(*args):
        return subprocess.check_output(args, cwd=plan.ROOT, text=True, timeout=90).strip()

    def api(path):
        return json.loads(run('gh', 'api', f'repos/{repo}/{path}'), object_pairs_hook=plan.unique)

    heads = {ref.removeprefix('refs/heads/'): sha for sha, ref in
             (line.split() for line in run('git', 'ls-remote', '--heads', 'origin').splitlines())}
    query = ('.[] | [.number,.head.sha,.head.ref,.base.ref,.draft,.title,.head.repo.full_name,'
             '.state,.closed_at,.merged_at,.user.id] | @json')
    lines = run('gh', 'api', '--paginate', f'repos/{repo}/pulls?state=all&per_page=100', '--jq', query)
    pulls, titles = {}, {}
    for line in lines.splitlines():
        number, head, branch, target, draft, title, source, state, when, merged, author_id = json.loads(line)
        require(source == repo and str(number) not in pulls, f'Check PR source and identity #{number}')
        if number in (190, 193, 216) or number > 253:
            titles[str(number)] = title
        match = plan.returns.TITLE.match(title) or re.search(r'(?<![\w.])(\d+B?\.\d{3})(?![\d.])', title)
        pulls[str(number)] = dict(head=head, branch=branch, target=target, draft=draft, state=state,
                                  task=match[1] if match else None, closed_at=when, merged_at=merged)
        # Keep the frozen historical projection byte-identical. For new bot
        # updates verify GitHub's account ID, never infer identity from a ref.
        if number > 253 and author_id == 49699333 and branch.startswith('dependabot/'):
            pulls[str(number)].update(task=None, dependabot=True)
    settings = api('branches/main')
    require(settings['commit']['sha'] == heads['main'], 'Main moved during capture')
    ledger = run('git', 'ls-remote', 'origin', 'refs/claims/ledger').split()
    require(len(ledger) == 2 and plan.SHA.fullmatch(ledger[0]), 'Missing shared ledger')
    raw = run('gh', 'api', f'repos/{repo}/contents/ledger.json?ref={ledger[0]}',
              '-H', 'Accept: application/vnd.github.raw+json')
    state = json.loads(raw, object_pairs_hook=plan.unique)
    # Do not export private ledger fields or infer authority from the absence of a lease.
    with current_tools() as control:
        claims = import_module(control.__package__+'.claims')
        claims._check_state(state)
        now = time.time()
        active, expired = {}, {}
        for key, claim in state['claims'].items():
            if claim['expires_at'] + claims.MAX_CLOCK_GRACE_SECONDS <= now:
                expired[key] = {k:claim[k] for k in ('branch', 'holder', 'expires_at')}
            else:
                active[key] = {k: claim[k] for k in ('assignment', 'holder', 'branch', 'base_sha',
                                                      'expires_at', 'pr_number')}
    if recorded is not None:
        recorded.update(state['receipts'])
    receipts = {key:{k:v[k] for k in ('branch', 'holder', 'base', 'tested')}
                for key,v in state['receipts'].items()}
    pr = pulls['231']
    require(pr['task'] == '24.001' and plan.SHA.fullmatch(pr['head']), 'Review submission #231')
    with current_tools() as control:
        validator = control.returns
        raw = run('gh', 'api', f"repos/{repo}/contents/{validator.path('24.001')}?ref={pr['head']}",
                  '-H', 'Accept: application/vnd.github.raw+json')
        row = validator.validate(validator.parse(raw), '24.001', ready=True)
        # An authorized later replay has a new receipt. The archived head stays
        # bound to the original ledger, never to the replacement's author.
        original = state
        if state['receipts'].get('24.001') != row.get('ownership'):
            prior = '570e16f9777ffa1478c26d1a97d5fe1a1e0a185d'
            original = json.loads(run('gh','api',f'repos/{repo}/contents/ledger.json?ref={prior}',
                                      '-H','Accept: application/vnd.github.raw+json'), object_pairs_hook=plan.unique)
            claims._check_state(original)
        validator.check_ownership(row, pr['branch'], original['receipts'])
    return dict(main=heads['main'], heads=heads, pulls=pulls, main_protected=settings['protected'],
                status_enforcement=settings['protection']['required_status_checks']['enforcement_level'],
                rules=[r['type'] for r in api('rules/branches/main')], ledger=ledger[0], claims=active,
                expired=expired, receipts=receipts, **({'titles': titles} if '247' in pulls else {}))


# Review pins are control code, never inferred approval or eligibility.
CORRECTION = 'ff1be1d81601c3d4f2efb01e04795499a97fc835'
REUSE = '7e08cd0c855d67b1e683a99923334b4b0b10ecdc'
SUBMISSION = '364353a95621fe79927d197e252227661a716b80'
COMBINED = '81db83b510e11a8faeb5084ed08f2e32cc9549da'
OWNER_CONTROL = '56e54fc069c4c68642a409c432d8a64d0ad6f5e5'
PLANNING = '2c6cdd66d1caa928f0e60f554591837ef35bd69a'
# The original annual cards and policy stay pinned above. Also bind the added planning tools.
REUSE_CANDIDATE = '98b38faa806fb5a5b3229dc14fc6710c319eade9'
REPAIRED = '9b545eccaf2286acd080bb583d9e8f5877098c94'
ADAPTER_TESTS = '32972170ec8fb0c506a241c42387acf74bb72ae6'
MAINTENANCE = {'235': REUSE, '236': SUBMISSION}
MODULES = ('dispatch', 'returns', 'claims', 'finish', 'set_cycle', 'plan')
POLICY_PATHS = ['scripts/'+module+'.py' for module in MODULES] + [
    'scripts/closeout.py', 'SECURITY.md', 'agent_plans/sets', 'agent_plans/record.json', '.github/workflows']
# Immutable first-parent successors to the planning merge. Their existence is
# inventory evidence only. They do not qualify the product or resolve CI.
PLAN_MERGE = 'cc3f4ad2a81a39ab42796f22281ff00fe148c69d'
JAN_MAIN = '71da76675ea926429ab34105c7ba4279c8820445'
JAN_PULLS = 'bdbef8f6177adc34eba7d98e8effa3db791887b6d7625681f653666acc0e2027'
PROFILES = {
    'de5e4e455a0d6669183fd4568d7face287f9b1305b90cd2af2991823c51a0534': PLANNING,  # verified cleanup ancestry
    '796d3aa1e1b6366fa337ae86422af6efbe438ca7c2f46a2a12a132e9d1ac43a2': PLANNING,  # verified batch delivery
    'eaf1c46889a38d82cd675ad1a6754c1f1beac782f48037dde2fb2f1cadecbfb0': PLANNING,
    'f1607d0cc5f79a05c696077795c3123a12510a300c746fb85bafb3ad2efa8761': OWNER_CONTROL,
    'b5551d29499199ad13333f505e38943476b198247dd6cd47b66f41f68c2051d2': PLANNING,
    '42a533ad68c2bc96ec653edc76143df541d5c03510f52e21bb6a57bd2fafa4bf': CONTROL,
    'b6343bc15466c4d78c9f612bcfaddd0d622f60e7d51ae53730910942b35110c7': CORRECTION,
    '4d7c3291396c9437c45e770bd07c860e6b1ed5d86c62a16ea5fbb618f4bf0e66': REUSE,
    '69eb5c0f8ea49702ee08cfffc5bf5ee469b5d7d95a808aa9779b285171932b86': COMBINED,
}


def control_git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', '--no-lazy-fetch', *args], cwd=plan.ROOT)


def control_file(module, rev=CONTROL):
    return control_git('show', f'{rev}:scripts/{module}.py')


def profile(rev):
    # A new product may change unrelated files, never any executable control,
    # workflow, security policy, brief or owner record in the reviewed profile.
    digest = sha256(control_git('ls-tree', '-z', rev, '--', *POLICY_PATHS)).hexdigest()
    require(digest in PROFILES, 'Review changed main policy or control code')
    return PROFILES[digest]


def reviewed_control(main):
    require(plan.git_ok('merge-base', '--is-ancestor', CONTROL, main)
            and not control_git('replace', '-l')
            and not Path(control_git('rev-parse','--path-format=absolute','--git-path',
                                     'info/grafts').decode().strip()).exists(),
            'Require original main ancestry')
    return profile(main) in (CORRECTION, COMBINED, OWNER_CONTROL, PLANNING)


def control_patch():
    require(profile(CORRECTION)==CORRECTION and profile(CONTROL)==CONTROL, 'Review changed control pins')
    return control_git('diff', '--no-ext-diff', '--no-textconv', CONTROL, CORRECTION, '--',
                       'scripts/dispatch.py', 'scripts/returns.py', 'scripts/test_returns.py').decode()


@contextmanager
def current_tools(*, revision=CONTROL):
    """Load only the six immutable modules covered by a reviewed tree listing."""
    profile(revision)
    package = '_annual_control_28'
    with TemporaryDirectory() as tmp:
        folder = Path(tmp) / 'scripts'
        folder.mkdir()
        (Path(tmp) / 'agent_plans').symlink_to(plan.ROOT / 'agent_plans', target_is_directory=True)
        for module in MODULES:
            (folder / (module + '.py')).write_bytes(control_file(module, revision))
        namespace = ModuleType(package)
        namespace.__path__ = [str(folder)]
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


def control_evidence(jobs, main, *, remote=None, recorded=None):
    """Replay dispatch from the exact main tree even when the planning branch predates it."""
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=plan.ROOT)

    require(git('rev-parse', 'origin/main').decode().strip() == main, 'Refresh origin/main history')
    if remote is not None:
        reviewed_control(main)
    for path in ('agent_plans/sets', 'agent_plans/record.json'):
        require(plan.git_ok('diff', '--quiet', main, '--', path), f'Reconcile control changes in {path}')
    batches = cycle.execution_batches(jobs)
    main_returns, replay = {}, {}
    tools = current_tools(revision=main) if remote is not None else nullcontext(flow)
    with TemporaryDirectory() as folder, tools as dispatcher:
        root = Path(folder)
        # Only read Git objects. Never check out a PR or import code from the receiving tree.
        (root / '.git').write_text('gitdir: ' + git('rev-parse', '--absolute-git-dir').decode())
        files = git('ls-tree', '-r', main, '--', 'docs/reports').decode().splitlines()
        for entry in files:
            info, name = entry.split('\t', 1)
            match = re.fullmatch(r'docs/reports/(\d+B?\.\d{3}|ops-repair-\d+b)/(return|handoff)\.json', name)
            if not match:
                continue
            require(info.startswith('100644 blob '), f'Non-regular evidence {name}')
            blob = info.split()[-1]
            raw = git('cat-file', 'blob', blob)
            file = root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(raw)
            if match[2] == 'return' and not match[1].startswith('ops-'):
                main_returns[match[1]] = summary(match[1], raw, blob, dispatcher.returns)
        products = dispatcher.working(root, batches, plan.git_ok)
        signed = cycle.history(root, jobs, plan.unique, lambda a, b: plan.git_ok(
            'merge-base', '--is-ancestor', a, b), published=True)
        for n in signed:
            previous = flow.SOURCE if n == flow.FIRST_BATCH else signed.get(n - 1, cycle.START)
            dispatcher.returns.require_batch(root, n, batches[n], previous, True)
        if 10 in signed:
            row = main_returns['10B.001']
            require(row['base'] == cycle.START and row['tested'] == signed[10], 'Review 10B')
        for n, product in products.items():
            key = f'{n}B.001'
            if n >= 14 and product != main_returns[key]['tested']:
                main_returns[key]['corrected'] = product
        stage = boundary(jobs, products, signed, root=root)['development']
        if remote is not None:
            # The legacy dispatcher tolerates a failed open-PR read by falling back
            # to files. Refuse any missing or divergent open heads in this audit.
            stage, ids, rows = dispatcher.next_work(root, batches, products, live=True, repo=plan.ROOT,
                                                    signed=stage is None, claims=remote['claims'],
                                                    receipts=lambda: recorded if recorded is not None else remote['receipts'])
            replay = dict(current_ids=ids, dispatch={k: v['state'] for k, v in rows.items()})
            for key, item in rows.items():
                expected = {(int(num),p['head']) for num,p in remote['pulls'].items()
                            if p['state']=='open' and p['task']==key}
                require({(p['number'],p['head']) for p in item['prs']}==expected, f'Refresh open PRs for {key}')
    require(git('rev-parse', 'origin/main').decode().strip() == main, 'Main moved during replay')
    return dict(working_products={str(k): v for k, v in products.items()},
                handoffs={str(k): v for k, v in signed.items()}, current=stage, published=main_returns, **replay)


def progress(previous, snapshot, jobs, *, receiving=None, verified_recovery=False):
    """Distinguish integrated reports, superseded work, live recovery and out-of-order merges."""
    pulls, heads = snapshot['pulls'], snapshot['heads']
    require(snapshot['main'] == heads['main'], 'Recheck main')
    updated = '236' in pulls
    gate_id = '13B.001'
    claims = snapshot['claims']
    if not receiving and not verified_recovery:
        if updated:
            # A lease is evidence of an occupied slot only. The underlying
            # submission must independently match the recorded PR and return.
            require(plan.SHA.fullmatch(snapshot['ledger']) and set(claims) <= {gate_id}
                    and set(snapshot['expired']) <= {gate_id, '24.001'}
                    and not set(claims).intersection(snapshot['expired'])
                    and snapshot['receipts'] == read(HERE / 'dec27.json')['receipts'],
                    'Reconcile current ownership ledger')
            if claims:
                claim = claims[gate_id]
                require(claim['assignment'] == gate_id and claim['holder'].strip()
                        and claim['pr_number'] == 216 and claim['branch'] == pulls['216']['branch']
                        and claim['base_sha'] == snapshot['working_products']['12']
                        and claim['expires_at'] + 120 > datetime.fromisoformat(snapshot['read_utc']).timestamp(),
                        'Reconcile owner, input or lease of #216')
        else:
            require(not claims and snapshot['ledger'] == 'e007bdd6b53ad14374e99e73c0623db563efbc90'
                    and snapshot['receipts'].keys() == snapshot['expired'].keys() == {'24.001'},
                    'Recheck historical ownership ledger')
    specialist = {'158': 'd5606278c452f451328a0df5cd17a0c2a23e83b8',
                  '160': 'a32664bf323eac3d0cce969742111b00a366c751'}
    continued = snapshot.get('inventory_base') == JAN_MAIN
    if '234' in pulls and not continued:
        change = read(HERE / 'dec27-ops.json')
        require(pulls['234'] == change['new']['234'], 'Reconcile combined integration #234')
        specialist = {num: change['heads'][num] for num in specialist}
    if updated:
        specialist['158'] = annual.handoff.RESEARCH_MERGE
        if not receiving and not verified_recovery:
            require(pulls['216']['head'] == RECOVERY_13B and pulls['216']['state'] == 'open'
                    and pulls['216']['draft'] and pulls['216']['task'] == gate_id,
                    'Reconcile changed 13B checkpoint')
        require(all(pulls[num]['head'] == head and pulls[num]['target'] == 'main'
                    for num, head in MAINTENANCE.items()), 'Review changed maintenance input')
    require(all(pulls[k]['merged_at'] and pulls[k]['target'] == 'main' for k in ('154', '155'))
            and (continued or all(pulls[k]['state'] == 'open' and pulls[k]['head'] == pin
                    and pulls[k]['target'] == previous['pulls'][k]['base'] for k, pin in (
                        ('157', annual.handoff.ARCH), *specialist.items()))),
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
            require(row and row['status'] == 'ready' and (row['base'] == products[str(n-1)]
                    or (receiving and key in ('13.001', '13.003')
                        and row['base'] == '7eba4da4d17e317cf725381fb25022b128dc5ca4'))
                    and (key != gate or row.get('corrected', row['tested']) == products[str(n)] != row['base']),
                    f'Reconcile published {key}')
    current = snapshot['current']
    current_ids = snapshot['current_ids']
    ids = set(published_rows) | set(current_ids)
    if receiving:
        n = last + 1
        require((last == 13 or (continued and 13 < last <= 57))
                and (current in (str(n), f'{n}B') if last < 57 else current in ('57B', None))
                and receiving['finish'] == 'DONE' and receiving['number'] == 216
                and receiving['head'] == pulls['216']['head'] and receiving['main'] == heads['main']
                and receiving['tested'] == products['13']
                and set(current_ids) <= (set(batches[n]) if current == str(n) else {current and current+'.001'})
                and not set(current_ids).intersection(snapshot['claims']),
                'Invalid Set 14 continuation or successor')
        ids.update(batches[min(n, 57)])
        ids.update(snapshot['dispatch'])
    elif verified_recovery:
        require(last == 12 and current == '13B' and snapshot['handoffs'] == {}
                and current_ids == ([] if gate_id in claims else [gate_id])
                and snapshot['dispatch'] == {
                    '13.001': 'published', '13.002': 'ready', '13.003': 'ready',
                    gate_id: 'claimed' if gate_id in claims else (
                        'draft' if pulls['216']['draft'] and snapshot['reports']['216']['status'] == 'ready'
                        else snapshot['reports']['216']['status'])},
                'Reconcile live 13B recovery before relying on this board')
    else:
        require(current == f'{last+1}B' and snapshot['handoffs'] == {}, 'Review changed development or qualification')
        require(current_ids == ([] if claims else [current + '.001']) and snapshot['dispatch'] == {
            '13.001': 'published', '13.002': 'blocked', '13.003': 'blocked', gate_id: 'claimed' if claims else 'blocked'},
            'Review changed integration eligibility')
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
        if (receiving or verified_recovery) and (key != '24.001' or (continued and last >= stages[key]-1)):
            continue  # The live receipt is checked against the submission in receiving_evidence or dispatch.
        matches = ([row for row in prior[key] if row['number'] == 231]
                   if continued and key == '24.001' else active[key])
        require(len(matches) == 1 and all(matches[0][k] == receipt[k] for k in ('branch', 'base', 'tested')),
                f'Review {key} receipt')
    for key, state in snapshot['dispatch'].items():
        if state == 'published':
            require(published_rows[key]['status'] == 'ready' and not active[key], f'Recheck published {key}')
        elif not receiving:
            reported = snapshot['reports']['216']['status'] if verified_recovery and key == gate_id else (
                'blocked' if state == 'claimed' else state)
            require(len(active[key]) == 1 and active[key][0]['status'] == reported, f'Recheck open {key}')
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
    return snapshot | dict(receiving=receiving, assignments=active, prior=prior, merged=merged, alternates=alternates,
                           actions=actions, current_ids=current_ids, issued_base=flow.SOURCE,
                           package_source=flow.ARCHIVE, branches=len(heads),
                           open_prs=sum(p['state']=='open' for p in pulls.values()))


def dec27():
    previous = reconcile(read(HERE / 'current.json'), read(HERE / 'set11.json'))
    snapshot = read(HERE / 'dec27.json')
    require(snapshot['main'] == CONTROL
            and len(snapshot['heads']) == 92 and len(snapshot['pulls']) == 230
            and len(snapshot['reports']) == 71 and len(snapshot['published']) == 35,
            'Refresh the complete December 27 inventory')
    change = read(HERE / 'dec27-ops.json')
    require(change['base'] == 'dec27.json' and change['heads'].keys() == {'156', '158', '160'}
            and change['new'].keys() == {'234'}, 'Review changed operations capture')
    for num, tip in change['heads'].items():
        row = snapshot['pulls'][num]
        row['head'] = snapshot['heads'][row['branch']] = tip
    for num, item in change['new'].items():
        require(num not in snapshot['pulls'] and item['branch'] not in snapshot['heads'], 'Review new PR')
        snapshot['pulls'][num] = item
        snapshot['heads'][item['branch']] = item['head']
    snapshot['read_utc'] = change['read_utc']
    return progress(previous, snapshot, plan.load()[0])


def latest():
    previous = reconcile(read(HERE / 'current.json'), read(HERE / 'set11.json'))
    snapshot = dec27()
    # Copy only raw fields. Rebuild the derived board, retaining prior versions
    # even when the same PR acquired a new return on its original branch.
    change = read(HERE / 'dec28-ops.json')
    obsolete = change.pop('retired_heads')
    for branch, tip in obsolete.items():
        require(snapshot['heads'].pop(branch) == tip, f'Reconcile archived branch {branch}')
    history = []
    for num, report in change['reports'].items():
        old = snapshot['pulls'][num]
        new = change['pulls'][num]
        require(new['task'] == old['task'] and new['branch'] == old['branch']
                and new['head'] != old['head'], f'Reconcile changed submission #{num}')
        history.append(dict(number=int(num), **old, **snapshot['reports'][num]))
    for key in ('heads', 'pulls', 'reports'):
        snapshot[key].update(change.pop(key))
    snapshot.update(change)
    result = progress(previous, snapshot, plan.load()[0])
    for row in history:
        result['prior'][row['task']].append(row)
    return result


def receiving_evidence(snapshot, remote, jobs, recorded):
    """Verify the gate against the exact receiving merge, using the merged-only finish path."""
    if __package__:
        from . import annual_runtime
    else:
        import annual_runtime
    gate, main = '13B.001', remote['main']
    pr = remote['pulls']['216']
    head = pr['head']
    require(pr['state'] == 'closed' and pr['merged_at'] and not pr['draft']
            and pr['task'] == gate and pr['target'] == 'main'
            and pr['branch'] == snapshot['pulls']['216']['branch']
            and plan.SHA.fullmatch(head), 'Require merged #216 on its recorded branch')
    require(head != FAILED_13B, 'Failed independent review on this exact head. See '+REVIEW_13B)
    require(head != RECOVERY_13B, 'Blocked submission cannot establish receipt')
    require(reviewed_control(main), 'Review the 13.001 worker input correction before continuing')
    require(plan.git_ok('merge-base','--is-ancestor',snapshot['pulls']['216']['head'],head),
            'Retain the recorded #216 repair history')
    batches = cycle.execution_batches(jobs)
    workers = batches[13]
    require(not set(remote['claims']).intersection([gate, *workers]), 'Reconcile active Set 13 ownership')
    with current_tools(revision=main) as control:
        finish = import_module(control.__package__ + '.finish')
        validator = control.returns
        repo, merged, key, _ = finish.inspect(216)
        require(key == gate and merged['state'] == 'MERGED' and merged['headRefOid'] == head
                and merged['headRefName'] == pr['branch'] and not merged['isDraft']
                and merged['headRepository']['nameWithOwner'] == validator.REPO
                and repo['ref']['target']['oid'] == main, 'Refresh #216 identity and main')
        commit = merged['mergeCommit']['oid']
        require(plan.SHA.fullmatch(commit) and plan.git_ok('merge-base', '--is-ancestor', commit, main),
                'Require the #216 receiving commit on main')
        planning_base = commit
        if remote['pulls'].get('251', {}).get('merged_at'):
            planning_base = adapter_successor(finish, remote, commit)
        parents = validator.git('show', '-s', '--format=%P', commit, cwd=plan.ROOT).split()
        require(len(parents) == 2 and parents[1] == head and reviewed_control(parents[0])
                and profile(parents[0]) == (OWNER_CONTROL if profile(main) == PLANNING else profile(main))
                and plan.git_ok('merge-base', '--is-ancestor', SUBMISSION, parents[0])
                and (profile(main) == CORRECTION or plan.git_ok('merge-base', '--is-ancestor', REUSE, parents[0]))
                and plan.git_ok('diff', '--quiet', head, commit, '--'),
                'Reconcile receiving tree or control')
        if profile(main) == PLANNING:
            planning_successor(finish, remote, planning_base)
        elif planning_base != commit:
            require(main == planning_base, 'Reconcile subsequent changes after #251')
        else:
            require(plan.git_ok('diff', '--quiet', commit, main, '--', '.', ':!docs/reports'),
                    'Reconcile subsequent product changes')
        candidate = merged['commits']['nodes'][0]['commit']
        require(candidate['oid'] == head and finish.ci(candidate, False) is None, 'Recheck #216 CI')
        annual_runtime.secure_checks(finish, candidate, False)
        annual_runtime.secure_checks(finish, merged['mergeCommit'], True)
        # No integrate, replay, settle or claim operations. A draft can never reach this point.
        state, detail = finish.follow(216, expected=head)
        require(state == 'DONE', f'Hold #216 for {state}. {detail}')
        gate_data = validator.inspect_pr(parents[0], head, merged['title'], False, pr['branch'],
                                         source=validator.REPO, target='main', receipts=recorded, cwd=plan.ROOT)
        tested = gate_data['tested']
        require(gate_data['base'] == snapshot['working_products']['12']
                and gate_data == read_at(validator, gate, main)
                and gate_data == read_at(validator, gate, commit), 'Recheck #216 receiving return')
        validator.verify_git(gate_data, commit, plan.ROOT)
        for worker in workers:
            row = read_at(validator, worker, tested)
            validator.coverage(row, validator.checklist(worker))
            validator.carried(gate_data, row, plan.ROOT)
            require(row == read_at(validator, worker, commit) == read_at(validator, worker, main),
                    f'Reconcile changing worker evidence for {worker}')
            if worker == '13.001':
                require(row == read_at(validator, worker, CONTROL)
                        and plan.git_ok('diff', '--quiet', CONTROL, main, '--', str(validator.review_file(worker))),
                        'Retain immutable published 13.001 and its independent review')
                record = read_review(validator, worker, main)
                validator.validate_independent_record(record, worker, remote['pulls']['191']['head'],
                                                      row['owner'], validator.review_tags(row))
            else:
                number = {'13.002':'190', '13.003':'193'}[worker]
                source = remote['pulls'][number]
                validator.obtain(source['head'], plan.ROOT)
                require(plan.git_ok('merge-base','--is-ancestor',snapshot['pulls'][number]['head'],source['head'])
                        and plan.git_ok('merge-base','--is-ancestor',source['head'],tested)
                        and source['task'] == worker and source['target'] == 'main' and not source['draft']
                        and row == read_at(validator, worker, source['head']),
                        f'Reconcile carried submission for {worker}')
                validator.verify_git(row, source['head'], plan.ROOT)
                validator.check_ownership(row, source['branch'], recorded, plan.ROOT)
                expected = validator.rows_for(validator.checklist(worker))
                tags = validator.review_tags(dict(task=worker, checks=expected))
                if tags:
                    # 13.003/C2 requires a distinct replay of the combined revision.
                    if profile(main) in (OWNER_CONTROL, PLANNING):
                        # finish.follow already checked the merged gate, author and trusted replay.
                        # Its combined C2 belongs to 13B.001 on this head, never to a different worker.
                        verify_combined_rows(validator, expected, gate_data)
                        require_owner_merge(finish, merged)
                        body = merged['mergeCommit']['messageBody']
                        require(body.startswith(finish.PREFIX), 'Require the merged C2 record')
                        review = validator.parse(body[len(finish.PREFIX):])
                        validator.validate_independent_record(review, gate, head, gate_data['owner'], tags)
                        require(review['reviewer'].strip().casefold() != row['owner'].strip().casefold(),
                                'Require independent worker replay')
                    else:
                        review = read_review(validator, worker, main)
                        require(review['head'] in (tested, head), f'Replay {worker} on the combined input')
                        validator.validate_independent_record(review, worker, review['head'], row['owner'], tags)
        return dict(number=216, head=head, merge=commit, tested=tested, main=main, finish=state)


def read_review(validator, key, rev):
    path = validator.review_file(key)
    require(validator.git('ls-tree', rev, '--', str(path), cwd=plan.ROOT).startswith('100644 blob '),
            f'Require published independent replay at {path}')
    return validator.parse(validator.git('show', f'{rev}:{path}', cwd=plan.ROOT))


def read_at(validator, key, rev):
    raw = validator.git('show', f'{rev}:{validator.path(key)}', cwd=plan.ROOT)
    return validator.validate(validator.parse(raw), key, ready=True)


def maintenance(snapshot, remote):
    # Permit retirement only after the exact submitted commit reaches main.
    adopted = set()
    for num, head in MAINTENANCE.items():
        pr = remote['pulls'][num]
        old = snapshot['pulls'][num]
        require(pr['head'] == head and all(pr[k] == old[k] for k in ('task','branch','target')),
                f'Reconcile PR #{num}')
        if pr['merged_at']:
            require(pr['closed_at'] and pr['state'] == 'closed' and not pr['draft']
                    and plan.git_ok('merge-base', '--is-ancestor', head, remote['main'])
                    and remote['heads'].get(pr['branch'], head) == head, f'Reconcile merge #{num}')
            adopted.add(num)
        else:
            require(pr['state'] == 'open' and not pr['closed_at']
                    and remote['heads'].get(pr['branch']) == head, f'Reconcile open #{num}')
    return adopted


def received(snapshot, remote, jobs, recorded):
    """Retain every earlier checkpoint. Only known batch PRs may move automatically."""
    pulls, heads = remote['pulls'], remote['heads']
    allowed = {'190', '193', '216'}
    for name in ('main_protected', 'status_enforcement', 'rules'):
        require(remote[name] == snapshot[name], f'Reconcile remote {name}')
    require(snapshot['pulls'].keys() <= pulls.keys(), 'Restore missing PR history')
    adopted = maintenance(snapshot, remote)
    for num, old in snapshot['pulls'].items():
        if num in MAINTENANCE:
            continue
        new = pulls[num]
        fields = ('task', 'branch', 'target') if num in allowed else old.keys()
        require(all(old[k] == new[k] for k in fields), f'Reconcile PR #{num}')
    require('236' in adopted and profile(remote['main']) == (COMBINED if '235' in adopted else CORRECTION),
            'Reconcile receiving policy with merged maintenance PRs')
    for num in pulls.keys() - snapshot['pulls'].keys():
        pr = pulls[num]
        require((pr['task'] or '').startswith('ops-') and pr['target'] == 'main'
                and pr['merged_at'] and not pr['draft']
                and plan.git_ok('merge-base', '--is-ancestor', pr['head'], remote['main']),
                f'Reconcile additional PR #{num}')
    for branch, sha in snapshot['heads'].items():
        if branch != 'main' and not any(snapshot['pulls'][i]['branch'] == branch for i in allowed | adopted):
            require(heads.get(branch) == sha, f'Reconcile moved branch {branch}')
    require(remote['receipts'].get('24.001') == snapshot['receipts']['24.001'],
            'Reconcile #231 receipt')
    proof = receiving_evidence(snapshot, remote, jobs, recorded)
    evidence = control_evidence(jobs, remote['main'], remote=remote, recorded=recorded)
    require(evidence['working_products'] == snapshot['working_products'] | {'13': proof['tested']}
            and evidence['current'] in ('14', '14B'), 'Stop at the single successor batch')
    for key, row in snapshot['published'].items():
        require(evidence['published'].get(key) == row, f'Preserve published {key}')
    reports = snapshot['reports'].copy()
    with current_tools(revision=remote['main']) as dispatcher:
        validator = dispatcher.returns
        for num in allowed:
            pr = pulls[num]
            if pr['head'] == snapshot['pulls'][num]['head']:
                continue
            validator.obtain(pr['head'], plan.ROOT)
            path = validator.path(pr['task'])
            blob = validator.git('rev-parse', f"{pr['head']}:{path}", cwd=plan.ROOT)
            raw = validator.git('cat-file', 'blob', blob, cwd=plan.ROOT)
            reports[num] = summary(pr['task'], raw, blob, validator)
    previous = reconcile(read(HERE / 'current.json'), read(HERE / 'set11.json'))
    observed = remote | evidence | dict(reports=reports, read_utc=datetime.now(timezone.utc).isoformat())
    updated = progress(previous, observed, jobs, receiving=proof)
    for key, rows in snapshot['prior'].items():
        for row in rows:
            if row not in updated['prior'][key]:
                updated['prior'][key].append(row)
    for num in allowed:
        pr = snapshot['pulls'][num]
        if pulls[num]['head'] != pr['head']:
            updated['prior'][pr['task']].append(dict(number=int(num), **pr, **snapshot['reports'][num]))
    return updated


def require_owner_merge(finish, merged):
    owner = finish.REPO.split('/')[0]
    require(all((merged.get(key) or {}).get('login') == owner for key in ('author', 'mergedBy'))
            and (merged.get('headRepository') or {}).get('nameWithOwner') == finish.REPO,
            'Require the owner-authenticated internal merge for the combined replay')


def verify_combined_rows(validator, expected, gate):
    for row in expected:
        if validator.REVIEWER_ROW.match(row['expected']):
            require(sum(r['expected'] == row['expected'] and r['result'] == 'pass'
                        for r in gate['checks']) == 1, 'Require the exact worker replay criterion')


def adapter_successor(finish, remote, received_commit):
    """Recognize only the reviewed, test-only repair directly on received Set 13."""
    if __package__:
        from . import annual_runtime
    else:
        import annual_runtime
    pr = remote['pulls']['251']
    task = 'ops-rea-adapter-tests'
    require(pr['head'] == ADAPTER_TESTS and pr['task'] == task and pr['target'] == 'main'
            and pr['branch'] == 'test/rea-adapter-portability' and pr['state'] == 'closed'
            and pr['merged_at'] and not pr['draft'], 'Check the identity of the #251 repair')
    repo, merged, key, _ = finish.inspect(251)
    require_owner_merge(finish, merged)
    commit = merged['mergeCommit']
    revision = commit['oid']
    candidate = merged['commits']['nodes'][0]['commit']
    require(key == task and merged['state'] == 'MERGED' and not merged['isDraft']
            and merged['headRefName'] == pr['branch'] and merged['headRefOid'] == ADAPTER_TESTS
            and repo['ref']['target']['oid'] == remote['main'] and plan.SHA.fullmatch(revision)
            and commit['messageBody'].startswith(finish.PREFIX)
            and candidate['oid'] == ADAPTER_TESTS and finish.ci(candidate, False, maintenance=True) is None,
            'Check the reviewed #251 submission and current main')
    parents = control_git('show', '-s', '--format=%P', revision).decode().split()
    paths = control_git('diff', '--no-renames', '--name-only', '-z', received_commit, revision)
    require(parents == [received_commit, ADAPTER_TESTS]
            and plan.git_ok('merge-base', '--is-ancestor', received_commit, ADAPTER_TESTS)
            and plan.git_ok('merge-base', '--is-ancestor', revision, remote['main'])
            and plan.git_ok('diff', '--quiet', ADAPTER_TESTS, revision, '--')
            and set(paths.decode().split('\0')) == {'ai_service/evidence/tests/test_adapter.py',
                                                    'docs/reports/ops-rea-adapter-tests/return.json', ''},
            'Reconcile #251 ancestry, test or return')
    annual_runtime.secure_checks(finish, candidate, False)
    annual_runtime.secure_checks(finish, commit, True)
    state, detail = finish.follow(251, expected=ADAPTER_TESTS)
    require(state == 'DONE', f'Hold #251 for {state}. {detail}')
    return revision


def planning_successor(finish, remote, received_commit):
    """Require a direct planning merge on the verified base."""
    pr = remote['pulls']['156']
    main = PLAN_MERGE if remote.get('inventory_base') == JAN_MAIN else remote['main']
    parents = control_git('show', '-s', '--format=%P', main).decode().split()
    require(pr['state'] == 'closed' and pr['merged_at'] and not pr['draft']
            and parents == [received_commit, pr['head']]
            and plan.git_ok('merge-base', '--is-ancestor', received_commit, pr['head'])
            and plan.git_ok('diff', '--quiet', pr['head'], main, '--')
            and plan.git_ok('diff', '--quiet', PLANNING, main, '--', 'agent_plans/annual')
            and plan.git_ok('merge-base', '--is-ancestor', REUSE_CANDIDATE, pr['head'])
            and plan.git_ok('diff', '--quiet', received_commit, main, '--', 'src', 'new ui', 'webui',
                            'cad_kernel', 'cad_service', 'ai_service', 'tests'),
            'Reconcile the planning merge and its product boundary')
    changed = control_git('diff', '--no-renames', '--name-only', '-z', received_commit, main).decode().split('\0')
    planned = set(control_git('diff', '--no-renames', '--name-only', '-z', OWNER_CONTROL, REUSE_CANDIDATE)
                  .decode().split('\0'))
    mutable = {'scripts/annual_transition.py', 'scripts/test_annual_transition.py',
               'docs/reports/ops-planning-2027/return.json', 'docs/reports/ops-planning-2027/OPERATIONS.md'}
    fixed = sorted(planned - mutable - {''})
    require(set(changed) <= planned and fixed
            and plan.git_ok('diff', '--quiet', REUSE_CANDIDATE, main, '--', *fixed)
            and control_git('show', '-s', '--format=%b', main).startswith(finish.PREFIX.encode()),
            'Verify the reviewed planning scope and independent replay')
    if __package__:
        from . import annual_runtime
    else:
        import annual_runtime
    repo, merged, task, _ = finish.inspect(156)
    require_owner_merge(finish, merged)
    candidate = merged['commits']['nodes'][0]['commit']
    commit = merged['mergeCommit']
    require(task == 'ops-planning-2027' and merged['state'] == 'MERGED' and not merged['isDraft']
            and merged['headRefName'] == pr['branch'] and merged['headRefOid'] == pr['head']
            and repo['ref']['target']['oid'] == remote['main'] and commit['oid'] == main
            and commit['messageBody'].startswith(finish.PREFIX)
            and candidate['oid'] == pr['head'] and finish.ci(candidate, False, maintenance=True) is None,
            'Require the verified planning head and merge on main')
    annual_runtime.secure_checks(finish, candidate, False)
    annual_runtime.secure_checks(finish, commit, True)
    state, detail = finish.follow(156, expected=pr['head'])
    require(state == 'DONE', f'Hold #156 for {state}. {detail}')
    return True


def check_unassigned_refresh(pr, main):
    """Account for the separate open #252 without crediting it as a task or received product."""
    head = 'b28ce1578163cd89cdf601f87626339147411d80'
    require(pr == dict(head=head, branch='arena/5da39437-szm-forge', target='main', draft=False,
                       state='open', task=None, closed_at=None, merged_at=None),
            'Reconcile the separate unassigned PR #252')
    plan.returns.obtain(head, plan.ROOT)
    common = control_git('merge-base', '--all', head, main).decode().split()
    require(common == ['a5ceb21bc8f129fc6babf76ae26fc02c1d1bbd31'],
            'Review main history and the unassigned PR #252')


def continued_inventory(snapshot, remote):
    """Recheck the Dec 31 retirements against actual tags and merged Git objects."""
    main, pulls = remote['main'], remote['pulls']
    require(plan.git_ok('merge-base', '--is-ancestor', PLAN_MERGE, JAN_MAIN)
            and plan.git_ok('merge-base', '--is-ancestor', JAN_MAIN, main)
            and plan.git_ok('diff', '--quiet', PLAN_MERGE, main, '--', 'agent_plans/annual'),
            'Reconcile the planning and architecture history')
    # All pages of the normalized, closed PR inventory through #253. This
    # binds the exact heads, branches, targets, timestamps and dispositions,
    # including the superseded bot updates and the separate #160 -> work.
    history = {n: p for n, p in pulls.items() if int(n) <= 253}
    require(len(history) == 249 and sha256(json.dumps(history, sort_keys=True).encode()).hexdigest()
            == JAN_PULLS, 'Reconcile changed historical PR inventory through #253')
    tags = {ref: sha for sha, ref in (line.split() for line in control_git(
        'ls-remote', '--tags', 'origin', 'refs/tags/archive/*').decode().splitlines())}
    for n, row in history.items():
        if snapshot['pulls'].get(n) == row:
            continue
        if row['merged_at'] and n != '160':
            require(plan.git_ok('merge-base', '--is-ancestor', row['head'], JAN_MAIN),
                    f'Check actual merge ancestry #{n}')
        elif n not in {'195','196','197','198','199','206','208','209','213','214'}:
            ref = 'refs/tags/archive/2026-12-31/' + row['branch']
            earlier = 'refs/tags/archive/2026-12-29/' + row['branch'].replace('/', '-')
            require(row['head'] in (tags.get(ref), tags.get(earlier)), f'Restore archived tip #{n}')
    expected = {'main': main}
    for n in pulls.keys() - history.keys():
        row = pulls[n]
        bot = row['task'] is None and row.get('dependabot') and row['branch'].startswith('dependabot/')
        require(row['target'] == 'main' and (row['task'] or bot) and row['branch'] != 'main',
                f'Reconcile new PR #{n}')
        if row['merged_at']:
            require(plan.git_ok('merge-base', '--is-ancestor', row['head'], main),
                    f'Check new merge #{n}')
        if row['state'] == 'open' or row['branch'] in remote['heads']:
            require(row['branch'] not in expected, f'Reconcile duplicate branch #{n}')
            expected[row['branch']] = row['head']
    require(expected == remote['heads'], 'Reconcile changed or unclaimed branch tips')


def check_inventory(snapshot, remote):
    """Check the known branch retirements, replacements and unaffected PRs independently."""
    pulls = remote['pulls']
    require(all(remote[k] == snapshot[k] for k in ('main_protected', 'rules', 'status_enforcement')),
            'Reconcile changed repository protection')
    require(snapshot['pulls'].keys() <= pulls.keys(), 'Restore missing PR history')
    require(maintenance(snapshot, remote) == {'235', '236'}, 'Require both receiving corrections')
    owner = pulls['247']
    require(owner['task'] == 'ops-sole-owner-review' and owner['state'] == 'closed'
            and owner['target'] == 'main' and not owner['draft'] and owner['merged_at']
            and owner['head'] == control_git('rev-parse', OWNER_CONTROL+'^2').decode().strip()
            and plan.git_ok('merge-base', '--is-ancestor', OWNER_CONTROL, remote['main']),
            'Verify sole-owner adoption on main')
    if '253' in pulls:
        return continued_inventory(snapshot, remote)
    retired = {'78','79','80','81','82','83','85','88','92','94','95','98','102','103','104','105'}
    superseded = {'195','196','197','198','199','206','208','209','213','214'}
    archives = {ref: sha for sha, ref in (line.split() for line in control_git(
        'ls-remote', '--tags', 'origin', 'refs/tags/archive/2026-12-29/*').decode().splitlines())}
    for num, old in snapshot['pulls'].items():
        pr = pulls[num]
        if num in MAINTENANCE:
            continue
        if num in retired | superseded:
            require(old['state'] == 'open' and pr['closed_at'] and not pr['merged_at']
                    and pr == old | dict(state='closed', closed_at=pr['closed_at'])
                    and old['branch'] not in remote['heads'], f'Check withdrawn PR #{num}')
            if num in retired:
                ref = 'refs/tags/archive/2026-12-29/' + old['branch'].replace('/', '-')
                require(archives.get(ref) == old['head'], f'Restore archived tip #{num}')
            continue
        if num in ('156', '190', '193', '216'):
            require(all(pr[k] == old[k] for k in ('branch', 'task', 'target')),
                    f'Check PR identity #{num}')
        else:
            require(old == pr, f'Reconcile PR #{num}')
    require('252' in pulls, 'Restore the separate PR #252 history')
    check_unassigned_refresh(pulls['252'], remote['main'])
    for num in pulls.keys() - snapshot['pulls'].keys() - {'247', '252'}:
        pr = pulls[num]
        if num == '251' and pr['merged_at']:
            # The complete repair identity, history and checks are verified in receiving_evidence.
            require(pulls['216']['merged_at'] and pr['head'] == ADAPTER_TESTS,
                    'Reconcile the reviewed test repair after #216')
            continue
        require(pr['state'] == 'open' and pr['target'] == 'main' and not pr['merged_at']
                and ((pr['task'] or '').startswith('ops-') or
                     (pr['task'] is None and pr['branch'].startswith('dependabot/'))),
                f'Reconcile additional PR #{num}')
    expected = {'main': remote['main']}
    for num, pr in pulls.items():
        if pr['state'] == 'open' or (num in {'156','190','193','216','235','236','247','251'}
                                     and pr['branch'] in remote['heads']):
            require(pr['branch'] not in expected, f'Check duplicate branch #{num}')
            expected[pr['branch']] = pr['head']
    require(expected == remote['heads'], 'Reconcile branch tips')
    for num, base in (('216', REPAIRED), ('156', PLANNING)):
        head = pulls[num]['head']
        plan.returns.obtain(head, plan.ROOT)
        require(plan.git_ok('merge-base','--is-ancestor',base,head), f'Preserve reviewed history #{num}')


def owner_checkpoint(snapshot, remote, jobs, recorded):
    """Read the disabled board at the owner-control checkpoint or its verified Set 13 successor."""
    check_inventory(snapshot, remote)
    if '253' in remote['pulls']:
        remote = remote | dict(inventory_base=JAN_MAIN)
    main, pulls = remote['main'], remote['pulls']
    require(reviewed_control(main) and profile(main) in (OWNER_CONTROL, PLANNING),
            'Reconcile current dispatch controls')
    if '253' not in pulls or remote['receipts'].get('24.001') == snapshot['receipts']['24.001']:
        require(remote['receipts'].get('24.001') == snapshot['receipts']['24.001'], 'Reconcile #231 receipt')
    else:
        require(any(int(num) > 253 and pr['task'] == '24.001' for num, pr in pulls.items()),
                'Reconcile #231 receipt')
    gate = '13B.001'
    proof = None
    if pulls['216']['merged_at']:
        proof = receiving_evidence(snapshot, remote, jobs, recorded)
        require(bool(pulls['156']['merged_at']) == (profile(main) == PLANNING),
                'Review planning adoption against received main')
    else:
        require(main == OWNER_CONTROL and all(pulls[n]['state'] == 'open' for n in ('156','190','193','216'))
                and set(remote['claims']) <= {gate} and set(remote['expired']) <= {gate,'24.001'}
                and set(remote['receipts']) == {'24.001','13.002','13.003',gate},
                'Reconcile pre-receiving main and ledger')
        claim = remote['claims'].get(gate)
        if claim:
            require(claim['assignment'] == gate and claim['holder'].strip() and claim['pr_number'] == 216
                    and claim['branch'] == pulls['216']['branch']
                    and claim['base_sha'] == snapshot['working_products']['12']
                    and claim['expires_at'] + 120 > time.time(), 'Check the live 13B lease')
    reports = snapshot['reports'].copy()
    with current_tools(revision=main) as dispatcher:
        validator = dispatcher.returns
        current = [num for num, pr in pulls.items() if int(num) > 253 and pr['task']
                   and not pr['task'].startswith('ops-')]
        for num in ('216', '190', '193', *current):
            pr = pulls[num]
            key = pr['task']
            validator.obtain(pr['head'], plan.ROOT)
            path = validator.path(key)
            blob = validator.git('rev-parse', f"{pr['head']}:{path}", cwd=plan.ROOT)
            raw = validator.git('cat-file', 'blob', blob, cwd=plan.ROOT)
            reports[num] = summary(key, raw, blob, validator)
            if not proof:
                row = validator.inspect_pr(main, pr['head'], remote['titles'][num], pr['draft'], pr['branch'],
                                           source=validator.REPO, target=pr['target'], receipts=recorded, cwd=plan.ROOT)
                if num == '216':
                    gate_data = row
                    require(row['base'] == snapshot['working_products']['12'], 'Check the integration base')
                else:
                    require(not pr['draft'] and row['status'] == 'ready'
                            and plan.git_ok('merge-base', '--is-ancestor', pr['head'], gate_data['tested']),
                            f'Verify worker history #{num}')
                    validator.carried(gate_data, row, plan.ROOT)
    evidence = control_evidence(jobs, main, remote=remote, recorded=recorded)
    products = snapshot['working_products'].copy()
    if proof:
        products['13'] = proof['tested']
    if '253' in pulls:
        last = max(map(int, evidence['working_products']))
        batches = cycle.execution_batches(jobs)
        if last >= 14:
            plan.confirm_previous({int(k):v for k,v in evidence['working_products'].items()}, batches)
        for key, old in snapshot['published'].items():
            if old != evidence['published'].get(key):
                require(any(key in batches[n] for n in range(14,last+1)),
                        f'Unverified changed return for {key}')
        require(all(evidence['working_products'].get(k)==v for k,v in products.items())
                and all(evidence['handoffs'].get(k)==v for k,v in snapshot['handoffs'].items()),
                'Preserve published results and handoffs')
    else:
        require(evidence['working_products'] == products and evidence['handoffs'] == snapshot['handoffs']
                and all(evidence['published'].get(k) == row for k, row in snapshot['published'].items()),
            'Preserve published results and handoffs')
    observed = remote | evidence | dict(reports=reports, read_utc=datetime.now(timezone.utc).isoformat())
    previous = reconcile(read(HERE / 'current.json'), read(HERE / 'set11.json'))
    result = progress(previous, observed, jobs, receiving=proof, verified_recovery=not proof)
    for key, rows in snapshot['prior'].items():
        for row in rows:
            if row not in result['prior'][key]:
                result['prior'][key].append(row)
    for num in ('190', '193', '216'):
        old = snapshot['pulls'][num]
        result['prior'][old['task']].append(dict(number=int(num), **old, **snapshot['reports'][num]))
    return result


def check_remote(snapshot, jobs):
    """Keep the original audit frozen and return a fresh read-only continuation."""
    recorded = {}
    remote = remote_inventory(recorded=recorded)
    if '247' in remote['pulls']:
        result = owner_checkpoint(snapshot, remote, jobs, recorded)
        require(remote_inventory() == remote, 'Inventory moved during the current audit')
        return result
    own = snapshot['pulls']['156']['branch']

    def normalize(inventory):
        require(inventory['pulls']['156']['head'] == inventory['heads'][own], 'Refresh #156')
        inventory['heads'][own] = snapshot['heads'][own]
        inventory['pulls']['156']['head'] = snapshot['pulls']['156']['head']
        return inventory

    normalize(remote)
    advancing = remote['pulls']['216']['merged_at']
    if not advancing:
        # The public ledger may renew, expire or release the same slot. A
        # different PR, product, receipt or policy still needs reconciliation.
        if remote.get('ledger') != snapshot['ledger']:
            require({'claims','expired','receipts'} <= remote.keys(), 'Reconcile remote ledger')
        adopted = maintenance(snapshot, remote)
        expected = snapshot['heads'].copy()
        pulls = snapshot['pulls'] | {k:remote['pulls'][k] for k in MAINTENANCE}
        if adopted:
            require(control_git('rev-parse', remote['main']+'^{tree}').decode().strip()
                    == (COMBINED if len(adopted) == 2 else
                        control_git('rev-parse', MAINTENANCE[next(iter(adopted))]+'^{tree}').decode().strip()),
                    'Review changed pre-receiving main')
            expected['main'] = remote['main']
            for num in adopted:
                branch = pulls[num]['branch']
                if branch not in remote['heads']:
                    expected.pop(branch)
        for key, observed in remote.items():
            if key in ('ledger', 'claims', 'expired'):
                continue
            target = {'main': expected['main'], 'pulls': pulls, 'heads': expected}.get(key, snapshot[key])
            require(target == observed, f'Reconcile remote {key} before relying on this audit')
    for num in ('154', '155', '227', '232', '233', *snapshot['reports']):
        pr = remote['pulls'][num]
        if pr['merged_at']:
            require(plan.git_ok('merge-base', '--is-ancestor', pr['head'], remote['main']),
                    f'Check merge ancestry of #{num}')
    if advancing:
        updated = received(snapshot, remote, jobs, recorded)
        require(normalize(remote_inventory()) == remote, 'Inventory moved during #216 verification')
        return updated
    live = control_evidence(jobs, remote['main'], remote=remote, recorded=recorded)
    for key, observed in live.items():
        if key not in ('current_ids', 'dispatch'):
            require(snapshot[key] == observed, f'Reconcile published {key}')
    require(normalize(remote_inventory()) == remote, 'Inventory moved during recovery verification')
    if all(snapshot[k] == v for k, v in remote.items()) and all(snapshot[k] == v for k, v in live.items()):
        return snapshot
    previous = reconcile(read(HERE / 'current.json'), read(HERE / 'set11.json'))
    result = progress(previous, snapshot | remote | live | dict(read_utc=datetime.now(timezone.utc).isoformat()), jobs)
    result['prior'] = snapshot['prior']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='also check GitHub and full origin/main history')
    parser.add_argument('--control-patch', action='store_true', help='print the exact pinned maintenance diff without applying it')
    args = parser.parse_args()
    if args.control_patch:
        require(not args.live, 'Review a control proposal offline')
        print(control_patch(), end='')
        return
    snapshot = read(HERE / 'current.json')
    jobs, record = plan.load()
    with (HERE / 'transition.csv').open(newline='', encoding='utf-8') as file:
        decisions = verify_ledger(snapshot, jobs, record, list(csv.DictReader(file)))
    snapshot = latest()
    if args.live:
        snapshot = check_remote(snapshot, jobs)
    products = {int(n): sha for n, sha in snapshot['working_products'].items()}
    qualifications = {int(n): sha for n, sha in snapshot['handoffs'].items()}
    with TemporaryDirectory() as empty:
        state = boundary(jobs, products, qualifications, root=Path(empty))
    stage = state['development']
    require(snapshot['current'] == stage or (stage is not None and snapshot['current'] == stage + 'B'),
            'Review changed development stage')
    state['development'] = snapshot['current']
    print(json.dumps(dict(snapshot=snapshot['read_utc'], baseline_decisions=decisions,
                          working_products=products, recovery=snapshot['dispatch'], receiving=snapshot['receiving'],
                          **state), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f'Transition audit stopped. {exc}') from exc
