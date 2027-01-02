"""Close an integrated batch from clean CONTROL. A retry re-reads GitHub, never merges."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

if __package__:
    from . import claims, returns
else:
    import claims
    import returns

require = returns.require
git = returns.git
REPO = returns.REPO
OWNER = REPO.split('/')[0]


def pages(path, expression):
    rows = '.[]'
    if path.startswith('actions/'):
        rows = '.jobs[]' if path.startswith('actions/runs/') else '.workflow_runs[]'
    raw = subprocess.check_output(['gh', 'api', '--paginate', f'repos/{REPO}/{path}',
                                   '--jq', rows + ' | ' + expression + ' | @json'], text=True, timeout=900)
    return [json.loads(line) for line in raw.splitlines()]


def inventory(keys, *, only_open=False):
    """Audit full history at both boundaries. Refresh open dependencies between writes."""
    state = 'open' if only_open else 'all'
    pulls = pages(f'pulls?state={state}&per_page=100',
                  '[.number,.title,.state,.head.repo.full_name,.head.ref,.head.sha,.base.ref,.merged_at]')
    require((only_open or pulls) and len({p[0] for p in pulls}) == len(pulls), 'Incomplete PR inventory')
    related, opened = {}, {}
    for num, title, state, source, branch, head, target, merged in pulls:
        if state == 'open':
            opened[num] = (branch, target)
        match = returns.TITLE.match(title) or re.search(r'(?<![\w.])(\d+B?\.\d{3})(?![\d.])', title)
        if match and match[1] in keys:
            require(source == REPO and target == 'main' and branch != 'main' and returns.SHA.fullmatch(head),
                    f'Reconcile source, branch or target of #{num}')
            related[num] = (match[1], branch, head, bool(merged))
    issues = pages('issues?state=open&per_page=100', 'select(.pull_request == null) | [.number,.title]')
    outstanding = [n for n, title in issues if any(re.search(r'(?<![\w.])' + re.escape(k) + r'(?![\d.])', title)
                                                   for k in keys)]
    require(not outstanding, f'Reconcile unresolved issues with implementation evidence: {outstanding}')
    return related, opened


def heads():
    return {ref.removeprefix('refs/heads/'): sha for sha, ref in
            (line.split() for line in git('ls-remote', '--heads', 'origin').splitlines())}


def archive(branch, head, write):
    prefix = 'refs/tags/archive/'
    def lookup():
        return [(sha, ref) for sha, ref in (line.split() for line in
                git('ls-remote', '--tags', 'origin', prefix + '*').splitlines())
                if ref.split('/', 4)[-1] == branch and sha == head]
    found = lookup()
    if not found and write:
        ref = prefix + datetime.now(timezone.utc).date().isoformat() + '/' + branch
        git('push', 'origin', f'{head}:{ref}')
        found = lookup()
    require(found, f'Preserve and verify archive for {branch} at {head}')
    return found[0][1]


def comment(api, number, body, write):
    messages = pages(f'issues/{number}/comments?per_page=100', '[.user.login,.body]')
    if [OWNER, body] not in messages:
        require(write, f'Missing cleanup record on #{number}. Resume finish.py --closeout.')
        api('--method', 'POST', f'repos/{REPO}/issues/{number}/comments', '-f', 'body=' + body)


def local_cleanup(branch, sha, write):
    ref = 'refs/heads/' + branch
    if ref not in git('for-each-ref', '--format=%(refname)', ref).splitlines():
        return
    require(git('rev-parse', ref) == sha, f'Preserve changed local branch {branch}')
    for entry in git('worktree', 'list', '--porcelain', '-z').split('\0\0'):
        fields = entry.split('\0')
        if 'branch ' + ref not in fields:
            continue
        path = Path(fields[0].removeprefix('worktree '))
        require(write and path.resolve() != Path.cwd().resolve() and 'HEAD ' + sha in fields
                and not any(f.startswith(('locked', 'prunable')) for f in fields)
                and not git('status', '--porcelain', '--ignored', cwd=path),
                f'Preserve and inspect worktree {path}')
        git('worktree', 'remove', '--', str(path))
    require(write, f'Reconcile local branch {branch}')
    git('update-ref', '-d', ref, sha)


def depends_on_topic(sha, tip, main):
    """Distinguish direct forks of a submission from work inheriting it through main."""
    # Inspect every edge into published history. A later refresh from main
    # must not hide a fork of an intermediate commit, submission or B head.
    boundary = {line[1:] for line in git('rev-list', '--boundary', tip, '--not', main).splitlines()
                if line.startswith('-')}
    require(boundary, f'Cannot prove branch ancestry at {tip}')
    trunk = git('rev-list', '--first-parent', main).splitlines()
    # Follow all parents here: workers can be several merges below the B head.
    descendants = set(git('rev-list', '--ancestry-path', f'{sha}..{main}').splitlines()) | {sha}
    require(main in descendants, f'Cannot prove receipt of {sha}')
    # Exclude older topics already published before this one reached main.
    prior = next((commit for commit in trunk if commit not in descendants), None)
    require(prior, f'Cannot prove the previous main revision for {sha}')
    topic = set(git('rev-list', sha, '--not', prior).splitlines())
    # Walk published side histories from every boundary, stopping at main.
    # A sibling may share only a draft. A later topic may include the entire
    # submission solely via main. Topological order visits children first.
    trunk = set(trunk)
    reachable = set(boundary)
    for line in git('rev-list', '--parents', '--topo-order', main, '--not', prior).splitlines():
        commit, *parents = line.split()
        if commit not in reachable:
            continue
        if commit in topic:
            return True
        if commit not in trunk:
            reachable.update(parents)
    return False


def safe_ref(api, branch, sha, opened, active, remote):
    require(remote.get(branch) == sha and branch != 'main', f'Preserve changed tip {branch}')
    require(not any(branch in refs for refs in opened.values()), f'Open PR depends on {branch}')
    require(not any(c['branch'] == branch for c in active.values()), f'Claim depends on {branch}')
    from urllib.parse import quote
    info = api(f'repos/{REPO}/branches/' + quote(branch, safe=''))
    require(info['protected'] is False and info['commit']['sha'] == sha, f'Protected or moved {branch}')
    require(returns.contains(sha, remote['main']), f'Preserve unmerged tip {branch}')
    for name, tip in remote.items():
        if name in (branch, 'main'):
            continue
        returns.obtain(tip)
        if returns.contains(tip, remote['main']):
            continue
        require(not depends_on_topic(sha, tip, remote['main']), f'Preserve {branch}, dependent branch {name}')
    pins = git('ls-remote', '--tags', 'origin').splitlines()
    require(not any(line.startswith(sha + '\t') and 'refs/tags/archive/' not in line for line in pins),
            f'Preserve pinned {branch}')


def verify_delivery(merge):
    """Match a delivery to the exact main push and latest build attempt, even after main moves."""
    require(returns.SHA.fullmatch(merge), 'Expected the receiving merge SHA')
    hold = f'Await successful delivery on {merge}'
    fields = '[.head_sha,.head_branch,.event,.created_at,.id,.run_attempt,.display_title,.status,.conclusion]'
    builds = pages(f'actions/workflows/full-build-release.yml/runs?head_sha={merge}&per_page=100', fields)
    build = max((row for row in builds if row[:3] == [merge, 'main', 'push']),
                key=lambda row: row[3:6], default=None)
    require(build and build[-2:] == ['completed', 'success'], hold)
    title = f'delivery {merge} build {build[4]} attempt {build[5]}'
    # GitHub assigns the downstream run the default-branch tip at trigger
    # time. Its title records the upstream event, its own SHA identifies the job.
    runs = pages('actions/workflows/verify-delivery.yml/runs?per_page=100', fields)
    latest = max((row for row in runs if row[1:3] == ['main', 'workflow_run'] and row[6] == title),
                 key=lambda row: row[3:6], default=None)
    require(latest and latest[-2:] == ['completed', 'success'], hold)
    run, attempt = latest[4:6]
    jobs = pages(f'actions/runs/{run}/attempts/{attempt}/jobs?per_page=100',
                 '[.head_sha,.run_id,.run_attempt,.name,.status,.conclusion,'
                 '[.steps[]? | select(.conclusion == "success") | .name]]')
    matching = [row for row in jobs if row[:4] == [latest[0], run, attempt, 'delivery']]
    # No-PR and dependency-only exits leave the assignment marker skipped.
    require(len(matching) == 1 and matching[0][4:6] == ['completed', 'success']
            and f'Verified assignment {merge}' in matching[0][6], hold)


def check_correction(gate, original, row, head):
    """Bind the retest to the actual failed merge, including its immutable evidence."""
    task = returns.repair_task(gate)
    require(row['task'] == task and row['base'] == original and row['tested'] != original,
            f'Replay {task} from the original receiving merge')
    returns.verify_git(row, head)
    checks = returns.checklist(task)
    returns.coverage(row, checks)
    if not returns.batch_gate(gate):
        if __package__:
            from . import annual_runtime
        else:
            import annual_runtime
        returns.verify_result(row, checks, git)
        group = next(g for g in annual_runtime.annual.generate() if g[-1]['id'] == gate)
        # Retain the protected gate's scope, including evidence-only phases.
        scoped = dict(id=task, scope=[*group[-1]['scope'], 'docs/reports/' + task])
        annual_runtime.check_scope(group, scoped, original, head)
    require(not git('diff', '--name-only', original, head, '--', 'docs/reports', 'agent_plans',
                    'docs/engineering/annual', '.github', 'AGENTS.md', 'SECURITY.md', ':!docs/reports/' + task),
            'Preserve the original reports, policy and issues during requalification')


def verified_correction(finish, gate, number, pr, fix, main):
    """Never treat an unrelated passing main build as evidence for a failed B."""
    original = pr['mergeCommit']['oid']
    require(pr['state'] == 'MERGED' and returns.contains(original, main)
            and finish.merged_evidence(number, pr, gate, main) is None,
            'Reconcile the original review and tested history')
    finish.require_security(pr['mergeCommit'])
    repo, replacement, task, _ = finish.inspect(fix)
    head = replacement['headRefOid']
    require(task == returns.repair_task(gate) and repo['ref']['target']['oid'] == main
            and replacement['state'] == 'MERGED' and replacement['mergedBy']['login'] == OWNER
            and replacement['headRepository']['nameWithOwner'] == REPO,
            f'Check linked correction #{fix}')
    commit = replacement['mergeCommit']
    merge = commit['oid']
    require(git('show', '-s', '--format=%P', merge).split() == [original, head]
            and git('rev-parse', merge + '^{tree}') == git('rev-parse', head + '^{tree}')
            and returns.contains(merge, main), 'Unexpected correction parents or tree')
    candidate = replacement['commits']['nodes'][0]['commit']
    require(candidate['oid'] == head and finish.ci(candidate, False, maintenance=True) is None,
            'Recheck the correction submission')
    if not returns.batch_gate(gate):
        require(finish.approval(replacement, head) is None, 'Require protected independent approval')
    row = returns.validate(returns.parse(git('show', f'{merge}:{returns.path(task)}')), task, ready=True)
    check_correction(gate, original, row, head)
    require(git('rev-parse', f'{merge}:{returns.path(task)}') ==
            git('rev-parse', f'{main}:{returns.path(task)}'), f'Changed published correction {task}')
    state, detail = finish.follow(fix, expected=head)
    require(state == 'DONE', detail)
    finish.require_security(commit)
    verify_delivery(merge)
    return row, merge, head


def reconcile(finish, number, head, tested, workers, *, write=False):
    """Only a verified combined result can retire contributing heads. No force or resets."""
    repo, pr, gate, viewer = finish.inspect(number)
    main = repo['ref']['target']['oid']
    require(not write or (viewer == OWNER and repo['viewerPermission'] == 'ADMIN'),
            'Use the authorized owner session for cleanup')
    require(pr['state'] == 'MERGED' and pr['headRefOid'] == head and
            git('rev-parse', 'HEAD') == git('rev-parse', 'origin/main') == main
            and not git('status', '--porcelain') and git('rev-parse', '--is-shallow-repository') == 'false',
            'Refresh clean full-history CONTROL on main before cleanup')
    merge = pr['mergeCommit']['oid']
    require(git('rev-parse', merge + '^2') == head and git('rev-parse', merge + '^{tree}') ==
            git('rev-parse', head + '^{tree}'), 'Receiving tree or parent changed. Repair before cleanup.')
    keys = {gate, *workers}
    correction = returns.repair_task(gate) if workers else None
    if correction:
        keys.add(correction)
    related, opened = inventory(keys)
    fixes = [n for n, row in related.items() if row[0] == correction]
    link = ''
    fixed_head = None
    if fixes:
        require(len(fixes) == 1 and related[fixes[0]][3], f'Reconcile the single {correction} PR')
        fix = fixes[0]
        row, repaired, fixed_head = verified_correction(finish, gate, number, pr, fix, main)
        require(row['tested'] == tested and related[fix][2] == fixed_head, 'Refresh corrected product')
        link = f' Requalified by #{fix} at {repaired}.'
    else:
        state, detail = finish.follow(number, expected=head)
        require(state == 'DONE', detail)
        finish.require_security(pr['mergeCommit'])
        verify_delivery(merge)
    manager = claims.open_manager()
    evidence = {}
    for key in {gate, *workers}:
        row = returns.validate(returns.parse(git('show', f'{merge}:{returns.path(key)}')), key, ready=True)
        require(git('rev-parse', f'{merge}:{returns.path(key)}') ==
                git('rev-parse', f'{main}:{returns.path(key)}'), f'Changed published {key}')
        returns.coverage(row, returns.checklist(key))
        evidence[key] = row
    original = evidence[gate]['tested']
    require(fixes or original == tested, 'Unexpected tested product')
    returns.verify_git(evidence[gate], head)
    require(related.get(number) == (gate, pr['headRefName'], head, True), 'Missing receiving PR')
    if workers:
        require(not manager.store.inactive, 'Shared ownership unavailable')
        receipts = manager.receipts()
        for key, row in evidence.items():
            returns.check_ownership(row, receipts=receipts)
            if key != gate:
                returns.carried(evidence[gate], row)
                require(any(k == key and branch == row['ownership']['branch'] and returns.contains(tip, original)
                            and git('rev-parse', f'{tip}:{returns.path(key)}') ==
                            git('rev-parse', f'{original}:{returns.path(key)}')
                            for k, branch, tip, _ in related.values()), f'No tested submission for {key}')
    # The claim ledger is independent of GitHub PR state. Never release another live writer.
    if write and workers:
        manager.retire(evidence)
    require(not keys.intersection(manager.public()), 'Unresolved set claims. Resume verified cleanup.')
    def dependencies(num):
        current, open_now = inventory(keys, only_open=True)
        require(all(related.get(n) == item for n, item in current.items()), 'New or changed submission')
        _, candidate, task, _ = finish.inspect(num)
        key, branch, sha, merged = related[num]
        require(task == key and candidate['headRefOid'] == sha and candidate['headRefName'] == branch
                and (candidate['headRepository'] or {}).get('nameWithOwner') == REPO
                and (candidate['state'] == 'MERGED') == merged
                and (candidate['state'] == 'OPEN') == (num in open_now),
                f'Preserve changed PR #{num}')
        return open_now

    record = f'Forge batch {gate} via #{number} at {merge}.{link} Tested {tested}.'
    for num, (key, branch, sha, merged) in related.items():
        remote = heads()
        require(remote.get('main') == main, 'Main advanced during cleanup')
        carried = (sha == fixed_head if num in fixes else
                   returns.contains(sha, head if num == number else original))
        if num in opened or branch in remote:
            require(carried, f'Preserve unintegrated or changed #{num} at {sha}')
        if not merged:
            archive(branch, sha, write and carried)
        if num in opened:
            require(write and key in workers and evidence[key]['ownership']['branch'] == branch,
                    f'Reconcile open #{num}')
            _, worker, identity, _ = finish.inspect(num)
            require(identity == key and worker['headRefOid'] == sha and worker['state'] == 'OPEN'
                    and not any(not t['isResolved'] for t in finish.nodes(worker['reviewThreads']))
                    and not any(r['state'] == 'CHANGES_REQUESTED' for r in finish.nodes(worker['latestOpinionatedReviews'])),
                    f'Address changed submission or review on #{num}')
            require(heads().get(branch) == sha, f'Preserve changed head #{num}')
            comment(finish.api, num, f'{record} Supersedes #{num} at {sha}.', True)
            require(num in dependencies(num), 'PR changed before closure')
            finish.api('--method', 'PATCH', f'repos/{REPO}/pulls/{num}', '-f', 'state=closed')
        if branch in remote:
            require(write, f'Resolve branch {branch} before dispatch')
            open_now = dependencies(num)
            require(num not in open_now, 'Submissions changed during cleanup')
            safe_ref(finish.api, branch, sha, open_now, manager.public(), remote)
            comment(finish.api, num, f'{record} Retiring {branch} at {sha}.', True)
            require(not any(branch in ends for ends in dependencies(num).values())
                    and not any(c['branch'] == branch for c in manager.public().values())
                    and heads() == remote, 'PR, claim or remote changed during cleanup')
            ref = 'refs/heads/' + branch
            git('push', f'--force-with-lease={ref}:{sha}', 'origin', ':' + ref)
            require(branch not in heads(), f'Check deletion of {branch}')
            comment(finish.api, num, f'{record} Deleted {branch} at {sha}.', True)
        if carried:
            local_cleanup(branch, sha, write)
        else:
            require(not git('for-each-ref', '--format=%(refname)', 'refs/heads/' + branch),
                    f'Preserve unmerged local {branch}')
        comment(finish.api, num, f'{record} Verified absent {branch} at {sha}.', write)
    latest, open_now = inventory(keys)
    remote = heads()
    require(latest == related and not set(latest).intersection(open_now) and remote.get('main') == main
            and not keys.intersection(manager.public()), 'Refresh PRs, claims and main after cleanup')
    recorded = {branch for _, branch, _, _ in latest.values()}
    require(not any(branch in recorded or any(re.search(r'(?<![\w.])' + re.escape(k) + r'(?![\d.])', branch)
                    for k in keys) for branch in remote), 'Unresolved set branch')
    digest = hashlib.sha256(json.dumps(related, sort_keys=True).encode()).hexdigest()
    comment(finish.api, number, f'{record} Cleanup verified {digest}', write)
    return record


def confirm(finish, n, tested, workers):
    gate = f'{n}B.001'
    related, _ = inventory({gate})
    merged = [(num, sha) for num, (_, _, sha, done) in related.items() if done]
    require(len(merged) == 1, f'Find the unique merged {gate} submission before advancing')
    number, head = merged[0]
    try:
        return reconcile(finish, number, head, tested, workers)
    except ValueError as exc:
        raise ValueError(f'{exc} Resume python3 -B scripts/finish.py {number} --closeout {head}') from exc
