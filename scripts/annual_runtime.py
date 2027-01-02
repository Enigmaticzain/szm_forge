"""Resolve a single batch from protected history. No local cursor, approval or merge switch."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess

if __package__:
    from . import annual_index as index
    from . import annual, annual_transition as transition, plan, returns
else:
    import annual_index as index
    import annual, annual_transition as transition, plan, returns

require = plan.require
DIRECTORY = Path('docs/engineering/annual')
POLICY = DIRECTORY / 'activation.json'
ISSUES = DIRECTORY / 'issued'
REPO = returns.REPO
OWNERSHIP = 'ff73ca64526cb29b796ae9584efe8f7393f80638'


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))+'\n').encode()


def brief(group, row):
    return annual.integrate(group) if row == group[-1] else annual.worker(row)


def criteria(group, row):
    checks = returns.requirements(row['id'], brief(group,row))
    checks['[reuse]'] = annual.tools.criterion(row)
    return checks


def issue(group):
    # A base-only PR check needs criteria, never imports code from a proposed change.
    return {row['id']: criteria(group,row) for row in group}


def manifest(groups, out=None):
    index = {}
    for group in groups:
        name = str(group[-1]['set']) + '.json'
        raw = encoded(issue(group))
        index[name] = sha256(raw).hexdigest()
        if out:
            (out / ISSUES / name).write_bytes(raw)
    return index


def stage(out):
    out = Path(out).resolve()
    require(not out.exists() and not out.is_relative_to(plan.ROOT), 'Use a new directory outside CONTROL')
    groups = list(annual.generate())
    annual.check_graph(groups)
    annual.compile_plan(groups)
    annual.validate_prompts(groups)
    (out / ISSUES).mkdir(parents=True)
    policy = dict(enabled=False, repository=REPO, ownership=OWNERSHIP, bridge=None,
                  activation_pr=None, registry=registry(), issues=manifest(groups, out))
    (out / POLICY).write_bytes(encoded(policy))
    return dict(proposal=str(out / POLICY), enabled=False, sets=len(groups))


def registry():
    return sha256((annual.BASE/'registry.jsonl').read_bytes()).hexdigest()


def verify_policy(policy, products, qualified, jobs, groups):
    boundary = transition.boundary(jobs, products, qualified)
    require(boundary['dependency_verified'], 'Reconcile every published handoff through 57B')
    require(policy.get('enabled') is True and policy.get('repository') == REPO
            and policy.get('ownership') == OWNERSHIP and policy.get('registry') == registry()
            and policy.get('bridge') == qualified[57], 'Unapproved migration, registry or bridge')
    require(type(policy['activation_pr']) is int and policy['activation_pr'] > 0, 'Missing migration PR')
    require(set(policy['issues']) == {f"{g[-1]['set']}.json" for g in groups}, 'Incomplete issue index')


def git(*args):
    proc = subprocess.run(['git',*args],cwd=plan.ROOT,text=True,capture_output=True,timeout=60)
    require(proc.returncode==0, f'Cannot resolve {args[0]} on CONTROL. Verify refs and history')
    return proc.stdout.rstrip('\n')


def load_at(sha, path):
    return returns.parse(git('show', f'{sha}:{path}'))


def build_observation(sha, live):
    """Advisory only. A passing workflow does not identify an installed package."""
    details = dict(revision=sha, full_build='unverified', installed_package='unverified',
                   checks=f'https://github.com/{REPO}/commit/{sha}/checks')
    if not live:
        return details
    require(plan.SHA.fullmatch(sha), 'Invalid build input')
    response = json.loads(subprocess.check_output(
        ['gh', 'api', f'repos/{REPO}/commits/{sha}/check-runs?per_page=100'],
        cwd=plan.ROOT, timeout=60, text=True), object_pairs_hook=plan.unique)
    jobs = response['check_runs']
    require(len(jobs)==response['total_count'] and all(row['head_sha']==sha for row in jobs),
            'Reconcile incomplete or mismatched build inventory')
    matches = [row for row in jobs if row['name']=='Build Full App (Linux x86_64)'
               and (row.get('app') or {}).get('slug')=='github-actions']
    if len(matches)==1:
        row = matches[0]
        details.update(full_build=(row['conclusion'] or 'unverified') if row['status']=='completed'
                       else row['status'], run=row['html_url'])
    details.update(observed_at=datetime.now(timezone.utc).isoformat())
    return details


def milestones(groups, count):
    """Show progress by planned week. A late gate still belongs to its original cohort."""
    weekly = {}
    for group in groups[:count]:
        if group[-1]['phase'] != 11:
            week = str(group[0]['week'])
            weekly[week] = weekly.get(week, 0) + len(group)-1
    pending = next((g for g in groups[count:] if g[-1]['phase']==11), None)
    return dict(target_per_week=200, accepted_by_planned_week=weekly,
                next_monthly_gate=pending[-1]['id'] if pending else None,
                demonstration=pending[0]['demo'] if pending else None)


def legacy(snapshot, task=None, *, live=False):
    products = {int(k):v for k,v in snapshot['working_products'].items()}
    if max(products) == 57:
        return dict(mode='disabled', eligible=[], current='57B', product_sha=products[57],
                    handoffs=len(snapshot['handoffs']), control=snapshot['main'],
                    next='Stop for verified 57B qualification, protected reviews and separate owner migration to 68.')
    n = max(products)+1
    current = snapshot['current']
    require(current in (str(n), f'{n}B'), 'Reconcile the published sequence')
    rows = {}
    for key, submissions in snapshot['assignments'].items():
        action = snapshot['actions'].get(key, 'Retain earlier evidence and verify the current owner')
        rows[key] = dict(action=action, existing=submissions, prior=snapshot['prior'].get(key, []),
                         merged=snapshot['merged'].get(key, []), alternates=snapshot['alternates'].get(key, []),
                         owner=snapshot['claims'].get(key), receipt=snapshot['receipts'].get(key),
                         published=snapshot['published'].get(key),
                         resume=f'python3 -B scripts/plan.py --resume {key} --live')
    jobs, record = plan.load()
    workers = list(plan.cycle.execution_batches(jobs)[n])
    held = [k for k in snapshot['claims'] if k in [*workers, f'{n}B.001']]
    recover = list(dict.fromkeys([*workers, *snapshot['current_ids'], *held]))
    groups = list(annual.generate())
    result = dict(build=build_observation(snapshot['main'], live),
                  ownership=dict(ledger=snapshot['ledger'], active=snapshot['claims'],
                                 live_checked=live, main_protected=snapshot['main_protected']),
                  milestones=milestones(groups,0),
                  environment={k:plan.context_packet(k,jobs,record,products=products)['where'] for k in recover},
                  mode='disabled', as_of=snapshot['read_utc'], current=current, eligible=[],
                  current_workers=workers, active_ids=snapshot['current_ids'], held_ids=held, handoffs=len(snapshot['handoffs']),
                  owner='Check the protected ledger and local work before replacement',
                  product_sha=products[n-1], control=snapshot['main'],
                  recovery={k:rows[k] for k in recover},
                  retained=sorted(rows), package_source=snapshot['package_source'],
                  next=f'{n+1} only after reconciliation and a verified {n}B return. All 48 signed handoffs and separate activation precede 68.',
                  history='docs/reports/ops-planning-2027/legacy/transition.csv')
    if n == 57:
        result['next'] = '57B completes development. Await qualification, protected reviews and owner migration to 68.'
    result.update(accepted=progress([],0),receiving=snapshot.get('receiving'))
    if snapshot['pulls']['216']['head']==transition.FAILED_13B:
        result.update(failed_review=transition.REVIEW_13B,
                      repair_required='Reconcile asset permissions with server receipts, refuse duplicate identities, '
                                      'resolve the receiving TypeScript failure and obtain fresh independent replay.')
    elif snapshot['pulls']['216']['head'] == transition.RECOVERY_13B:
        result.update(previous_failed_review=transition.REVIEW_13B,
                      repair_required='Current checkpoint is blocked. Preserve #191. Reconcile independently '
                                      'owned #190 and #193 on their existing branches after gate release. '
                                      'Require fresh receipts, exact combined C2 replay and receiving CI.',
                      procedure='docs/reports/ops-planning-2027/legacy/TRANSITION.md')
    if task in rows:
        packet = plan.context_packet(task,jobs,record,products=products)
        packet.pop('note',None)  # Historic instructions can describe a superseded starting state.
        result.update(assignment=rows[task], card=packet['brief'], packet=packet,
                      scope=packet['scope'], brief=(plan.ROOT/packet['brief']).read_text(),
                      reconciliation='Current product_sha applies to the active set. Use packet.product_sha '
                                     'for the selected historical replay. Preserve all old evidence. '
                                     'Do not launch from an earlier brief or an out-of-order PR.',
                      context=f'python3 -B scripts/plan.py --context {task}')
    elif task:
        group = next((g for g in groups if any(r['id']==task for r in g)), None)
        require(group, 'Use a current recovery or annual ID')
        row = next(r for r in group if r['id']==task)
        result.update(preview=brief(group,row), annual_product_sha=None)
    return result


def bundle_path(key):
    return returns.path(key).with_name('bundle.json')


def check_scope(group, row, base, head):
    key = row['id']
    allowed = list(row['scope'])
    if row == group[-1]:
        allowed.extend(f"docs/reports/{r['id']}" for r in group[:-1])
    diff = git('diff', '--raw', '--no-renames', '-z', base, head, '--').split('\0')
    require(diff[-1] == '' and len(diff)%2, 'Truncated path list')
    for meta, path in zip(diff[::2], diff[1::2]):
        require(not (path.endswith('/return.json') and path != str(returns.path(key))
                     and path not in {str(returns.path(r['id'])) for r in group[:-1] if row==group[-1]}),
                f'Unrelated return in {key}')
        require(meta.split()[1] in ('100644','100755','000000') and
                any(path == p or path.startswith(p+'/') for p in allowed), f'{key} scope violation {path}')


def submission(group, row, base, pr, receipts):
    key = row['id']
    require(pr.identified and pr.source == REPO and pr.target == 'main' and not pr.draft
            and pr.title.startswith(f'[{key}] '), f'{key} needs one internal ready PR into main')
    data = returns.inspect_pr(base, pr.head, pr.title, False, pr.branch, source=pr.source,
                              target=pr.target, receipts=receipts, cwd=plan.ROOT)
    require(data['task'] == key and data['base'] == base, f'{key} stale input')
    expected = criteria(group,row)
    returns.coverage(data, expected)
    annual.tools.verify_result(data, expected, git)
    check_scope(group, row, base, pr.head)
    return data


def bundle(group, base, pulls):
    gate = group[-1]['id']
    require(all(len(pulls.get(r['id'], []))==1 for r in group), 'Resolve missing or duplicate PRs')
    return dict(gate=gate, base=base, number=pulls[gate][0].number,
                workers={r['id']: [pulls[r['id']][0].number, pulls[r['id']][0].head] for r in group[:-1]})


def combined(group, base, pulls, receipts):
    expected = bundle(group, base, pulls)
    gate = expected['gate']
    data = submission(group, group[-1], base, pulls[gate][0], receipts)
    require(load_at(data['tested'], bundle_path(gate)) == expected, 'Rebuild the gate from exact submissions')
    for row in group[:-1]:
        key = row['id']
        pr = pulls[key][0]
        submission(group, row, base, pr, receipts)
        require(returns.contains(pr.head, data['tested'], cwd=plan.ROOT), f'Missing worker history {key}')
        require(git('rev-parse', f'{pr.head}:{returns.path(key)}') ==
                git('rev-parse', f"{data['tested']}:{returns.path(key)}"), f'Rewritten return {key}')
        require(not git('diff','--name-only',pr.head,data['tested'],'--',*row['scope']),
                f'Replay {key} on its own branch before combining')
    return data


def state(group, base, pulls, active, receipts, review):
    """Review is the protected finish verdict. A draft, conflict or unreadable result never advances."""
    stages, details = {}, {}
    gate = group[-1]['id']
    for row in group:
        key = row['id']
        prs = pulls.get(key, [])
        holder = active.get(key)
        detail = details[key] = dict(owner=holder and holder['holder'],
                                    branch=holder and holder['branch'],
                                    existing=[dict(number=p.number,head=p.head,branch=p.branch) for p in prs],
                                    receipt=receipts.get(key))
        stage = 'hold'
        if key == gate and not all(s == 'accepted' for s in stages.values()):
            note = 'Finish and release every worker first'
        elif len(prs)>1:
            note = 'Preserve all heads. Reconcile duplicate PRs under one owner'
        elif key != gate and gate in active and not prs:
            note = 'Pause repairs until the integration owner releases the batch'
        elif holder:
            stage = 'writing' if holder['base_sha']==base else 'hold'
            note = 'Continue the owner session or use claims.py transfer. Recheck the base'
        elif not prs:
            if receipts.get(key):
                note = 'Locate prior submission and reopen the same PR'
            else:
                stage, note = 'ready', 'Check unpublished local work and reserve before editing'
        else:
            pr = prs[0]
            if pr.source != REPO or pr.target != 'main':
                note = 'Reconcile repository or target'
            elif pr.draft:
                stage, note = 'repair', 'Continue the original draft and preserve its history'
            else:
                try:
                    if key == gate:
                        data = combined(group, base, pulls, receipts)
                    else:
                        data = submission(group, row, base, pr, receipts)
                    detail['result'] = next((json.loads(c['observed']) for c in data['checks']
                                             if c['expected'].startswith('[reuse] ')), None)
                    verdict, note = review(pr.number, expected=pr.head)
                    if verdict=='ELIGIBLE' and key!=gate:
                        note = f'Carry this exact head into {gate}. Never merge a worker separately'
                    stage = {'REPAIR':'repair','WAIT_CI':'testing','REVIEW':'review',
                             'ELIGIBLE':'accepted'}.get(verdict,'hold')
                except ValueError as exc:
                    note = str(exc)
        if key != gate and gate in active and stage in ('ready','repair'):
            stage, note = 'hold', 'Release the integration claim before repairing a worker'
        stages[key] = stage
        detail.update(stage=stage, action=note)
    return stages, details


def reserve(manager, group, key, base, pulls, stages, holder, branch):
    row = next(r for r in group if r['id']==key)
    if stages[key] == 'writing':
        session = manager.held_here(key)
        held = manager.get(key)
        require(session and held['branch'] == branch and held['base_sha'] == base
                and held['holder'] == holder, 'Resume or transfer the same annual assignment')
        return {field: held[field] for field in ('holder','branch','session_id','files','base_sha')}
    require(stages[key] in ('repair','ready'), 'Only a free current assignment can start')
    prs = pulls.get(key, [])
    require(not prs or len(prs)==1 and prs[0].branch == branch, 'Continue the same PR branch')
    require(branch and branch != 'main' and plan.git_ok('check-ref-format','--branch',branch), 'Invalid branch')
    gate = group[-1]['id']
    exclusive = group[-1]['inputs'] if key==gate else [gate]
    if __package__:
        from . import claims
    else:
        import claims
    require(not any(c['branch']==branch for c in manager.active_claims().values()),
            'Branch already held. Transfer the existing session')
    files = claims.repository_scope(row['scope'],plan.ROOT)
    held = manager.claim(key, holder=holder, branch=branch, base_sha=base, files=files,
                         pr_number=prs[0].number if prs else None, exclusive_with=exclusive)
    return {field: held[field] for field in ('holder','branch','session_id','files','base_sha')}


def receiving_tree(group, base, sha, pulls, receipts):
    """A gate is a non-squashed merge, even if a correction follows it."""
    gate = group[-1]['id']
    pr = pulls[gate][0]
    require(git('show','-s','--format=%P',sha).split() == [base, pr.head]
            and git('rev-parse',sha+'^{tree}') == git('rev-parse',pr.head+'^{tree}'),
            'Receiving history or tree differs. Stop at this gate')
    combined(group, base, pulls, receipts)


def receive(group, base, sha, pulls, receipts, done):
    receiving_tree(group, base, sha, pulls, receipts)
    gate = group[-1]['id']
    pr = pulls[gate][0]
    verdict, reason = done(pr.number, expected=pr.head)
    require(verdict=='DONE', f'{gate} {verdict} {reason}')
    return sha


def history(groups, start, tip, verify):
    chain = git('rev-list','--first-parent','--reverse',start+'..'+tip).splitlines()
    require(len(chain)<=len(groups), 'Unexpected changes on main. Reconcile before issue')
    base = start
    for group, sha in zip(groups, chain):
        base = verify(group, base, sha)
        require(base == sha, 'Unconfirmed receiving SHA')
    require(base == tip, 'Migration no longer on first parent')
    return groups[len(chain)] if len(chain)<len(groups) else None


SECURITY = {'Repository security policy', 'Security regression tests'}
DEPENDENCY_CHECK = 'Dependency diff (pull requests)'


def secure_checks(finish, commit, merged):
    required = SECURITY if merged else SECURITY | {DEPENDENCY_CHECK}
    found = set()
    for row in finish.nodes(commit['statusCheckRollup']['contexts']):
        suite = row.get('checkSuite') or {}
        run = suite.get('workflowRun') or {}
        if ((run.get('workflow') or {}).get('name') == 'Security gate'
                and run.get('event') == ('push' if merged else 'pull_request')
                and (not merged or (suite.get('branch') or {}).get('name') == 'main')
                and row.get('status') == 'COMPLETED' and row.get('conclusion') == 'SUCCESS'):
            found.add(row['name'])
    require(required <= found, 'Missing security checks: '+', '.join(sorted(required-found)))


def protection(finish):
    main = git('rev-parse','origin/main')
    require(main == git('rev-parse','HEAD') and not git('status','--porcelain')
            and git('rev-parse','--is-shallow-repository')=='false', 'Refresh clean full-history CONTROL')
    for args in (('origin',), ('--push','origin')):
        require(plan.ownership.repository_of(git('remote','get-url',*args)) == REPO.lower(),
                'Wrong ownership repository')
    plan.verify_checkout()
    settings = finish.api(f'repos/{REPO}/branches/main/protection')
    review = settings['required_pull_request_reviews']
    checks = settings['required_status_checks']
    require(settings['enforce_admins']['enabled'] and review['required_approving_review_count']>=1
            and review['dismiss_stale_reviews'] and checks['strict']
            and (finish.BASE_CHECKS | SECURITY | {'required-return',DEPENDENCY_CHECK}) <= set(checks['contexts']),
            'Require enforced protected reviews and CI on main')
    require(finish.api(f'repos/{REPO}/git/ref/heads/main')['object']['sha']==main, 'Refresh main')
    return main


def activation(finish, policy):
    repo, pr, task, _ = finish.inspect(policy['activation_pr'])
    merge = pr['mergeCommit']
    head = pr['headRefOid']
    commit = pr['commits']['nodes'][0]['commit']
    require(commit['oid']==head and finish.ci(commit,False) is None
            and pr['isDraft'] is False and pr['baseRefName']=='main'
            and task.startswith('ops-') and pr['state']=='MERGED'
            and (pr['headRepository'] or {}).get('nameWithOwner')==REPO
            and (pr['mergedBy'] or {}).get('login') == REPO.split('/')[0]
            and finish.approval(pr, head) is None and finish.ci(merge,True) is None,
            'Require owner migration with independent review and receiving CI')
    secure_checks(finish,commit,False)
    secure_checks(finish,merge,True)
    start = merge['oid']
    require(plan.git_ok('merge-base','--is-ancestor',policy['bridge'],start)
            and git('rev-parse',start+'^2')==head and git('rev-parse',start+'^{tree}')==git('rev-parse',head+'^{tree}')
            and git('show',start+':'+str(POLICY)) == git('show','HEAD:'+str(POLICY)),
            'Migration changed after review')
    require(not git('diff','--name-only',policy['bridge'],start,'--','.',':!docs/reports',
                    ':!docs/engineering/annual',':!agent_plans',':!scripts',':!.github',':!.agents'),
            'Requalify product changes after 57B')
    return start


def verify_batch(group,previous,sha,saved,receipts,finish,observed=None,*,correction=None):
    key = group[-1]['id']
    pulls = {}
    for row in group:
        k = row['id']
        number = saved['number'] if k==key else saved['workers'][k][0]
        kwargs = {}
        if observed is None:
            _, pr, task, _ = finish.inspect(number)
        else:
            pr, task, rights = observed[number]
            kwargs['permissions'] = rights
        head = pr['headRefOid']
        require(k==task and (pr['headRepository'] or {}).get('nameWithOwner')==REPO,
                f'Wrong receiving PR for {k}')
        pulls[k] = [returns.PullRequest(number,head,'',pr['headRefName'],REPO,'main',pr['isDraft'],pr['title'])]
        if k == key:
            require(pr['state']=='MERGED' and pr['mergeCommit']['oid']==sha, 'Unexpected merge')
            secure_checks(finish,pr['mergeCommit'],True)
        report = load_at(sha,returns.path(k))
        commit = pr['commits']['nodes'][0]['commit']
        secure_checks(finish,commit,False)
        require(commit['oid']==head and finish.ci(commit,False) is None
                and finish.approval(pr,head,task=k,owner=report['owner'],
                                    review_tags=returns.review_tags(report), **kwargs) is None,
                f'Reconcile CI and approval for {k}')
    if correction:
        # The corrected CI, delivery, exact parents and both independent
        # reviews were rechecked before consulting the index on this read.
        receiving_tree(group, previous, sha, pulls, receipts)
        return correction
    return receive(group, previous, sha, pulls, receipts, finish.follow)


def accepted_history(groups, start, main, receipts, finish):
    def verify(group, previous, sha):
        key = group[-1]['id']
        saved = load_at(sha, bundle_path(key))
        return verify_batch(group,previous,sha,saved,receipts,finish)
    return history(groups,start,main,verify)


def bundles(groups, chain):
    """Read immutable bundles at their receiving commits in one Git batch."""
    paths = [f"{sha}:{bundle_path(g[-1]['id'])}\n" for g,sha in zip(groups,chain)]
    raw = subprocess.check_output(['git','cat-file','--batch'],input=''.join(paths).encode(),
                                  cwd=plan.ROOT,timeout=90)
    pos = 0
    for _ in paths:
        end = raw.index(b'\n',pos)
        _,kind,size = raw[pos:end].split()
        pos = end+1
        end = pos+int(size)
        require(kind==b'blob' and raw[end:end+1]==b'\n','Missing or truncated bundle')
        yield returns.parse(raw[pos:end])
        pos = end+1
    require(pos==len(raw),'Trailing bundle data')


def receiving_chain(groups, start, main, finish):
    """Pair an owner-approved repair only with the immediately preceding failed gate."""
    if __package__:
        from . import closeout
    else:
        import closeout
    chain = git('rev-list','--first-parent','--reverse',start+'..'+main).splitlines()
    paths = set(git('ls-tree','-r','--name-only',main,'--','docs/reports').splitlines())
    original, corrected = [], {}
    pos = 0
    for group in groups:
        if pos == len(chain):
            break
        gate = group[-1]['id']
        sha = chain[pos]
        original.append(sha)
        pos += 1
        task = returns.repair_task(gate)
        if str(returns.path(task)) not in paths:
            continue
        related, _ = closeout.inventory({task})
        require(len(related) == 1 and pos < len(chain), f'Reconcile {task} before issuing work')
        number = load_at(sha, bundle_path(gate))['number']
        _, pr, key, _ = finish.inspect(number)
        require(key == gate and pr['mergeCommit']['oid'] == sha, 'Check the original annual gate')
        _, merge, _ = closeout.verified_correction(finish,gate,number,pr,next(iter(related)),main)
        require(merge == chain[pos], 'Correction is not the direct successor')
        corrected[sha] = merge
        pos += 1
    require(pos == len(chain) and (chain[-1] if chain else start) == main, 'Unexpected receiving history')
    return original, corrected


def indexed_history(groups,start,main,receipts,finish,opened,*,rebuild=False):
    """Acquire all volatile evidence again, replay only the changed suffix."""
    control = Path(git('rev-parse','--absolute-git-dir'))
    require(not git('replace','-l') and not Path(git('rev-parse','--path-format=absolute',
            '--git-path','info/grafts')).exists(), 'Require original Git ancestry')

    def observe(stats):
        chain, corrected = receiving_chain(groups, start, main, finish)
        tree = git('ls-tree',main,'scripts','agent_plans/annual','docs/engineering/annual')
        rules = index.digest([start,tree,index.WIDTH,index.FIELDS,index.CHECKS])
        blocks, numbers = [], []
        base = start
        for group,sha,saved in zip(groups[:len(chain)],chain,bundles(groups,chain),strict=True):
            gate = group[-1]['id']
            require(saved['gate']==gate and saved['base']==base and
                    set(saved['workers'])=={r['id'] for r in group[:-1]},f'Invalid bundle for {gate}')
            ids = [saved['workers'][r['id']][0] for r in group[:-1]]+[saved['number']]
            blocks.append((group,base,sha,saved,ids))
            numbers.extend(ids)
            base = corrected.get(sha, sha)
        remote = index.fresh(REPO,main,numbers,finish.api,stats,workers=3)
        for group,base,sha,saved,ids in blocks:
            observed, owners = {}, {}
            for row,number in zip(group,ids,strict=True):
                k = row['id']
                pr,rights = next(remote)
                match = returns.TITLE.match(pr['title'])
                require(match and match[1]==k and pr['number']==number,f'Unexpected submission {k}')
                live = [(p.number,p.head,p.branch) for p in opened.get(k,[])]
                expected = [(number,pr['headRefOid'],pr['headRefName'])] if pr['state']=='OPEN' else []
                require(live==expected,f'Superseded or changed submission {k}')
                require(k in receipts,f'Missing receipt {k}')
                owners[k] = receipts[k]
                observed[number] = (pr,k,rights)
            received = corrected.get(sha, sha)
            # A correction invalidates the replay without rewriting the original merge.
            inputs = dict(rules=rules,receiving=sha,correction=corrected.get(sha),dependencies=index.digest(group),
                          ownership=index.digest(owners),reviews_and_ci=index.digest(observed))

            def replay():
                require(verify_batch(group,base,sha,saved,receipts,finish,observed,
                                     correction=corrected.get(sha)) == received,
                        'Unverified receiving revision')

            yield index.Batch(group[-1]['id'],len(group),inputs,replay)

    stats = index.refresh(control/'annual-verification',main,observe,rebuild=rebuild)
    return (groups[stats['batches']] if stats['batches']<len(groups) else None), stats


def progress(groups,count):
    done = groups[:count]
    core = sum(len(g)-1 for g in done if g[-1]['phase']!=11)
    monthly = sum(len(g)-1 for g in done if g[-1]['phase']==11)
    return dict(core=core,monthly=monthly,integrations=count,target_core=10400,
                last_verified=done[-1][-1]['id'] if done else None)


def resolve(*,rebuild=False,report=None,closing=None):
    if __package__:
        from . import finish
    else:
        import finish
    require(hasattr(plan,'ownership') and hasattr(returns,'annual_criteria'),
            'Adopt reviewed ownership and the trusted return adapter first')
    main = protection(finish)
    jobs, record = plan.load()
    groups = list(annual.generate())
    policy = transition.read(plan.ROOT/POLICY)
    products, qualified = transition.published(jobs)
    verify_policy(policy, products, qualified, jobs, groups)
    require(plan.current(jobs,record)==(58,policy['bridge']),
            'Legacy owner decisions through 57 must match the approved product')
    start = activation(finish,policy)
    manager = plan.ownership.open_manager(plan.ROOT, backend='git', remote='origin')
    active = manager.active_claims()
    require(not manager.store.inactive, 'Shared ownership unavailable')
    receipts = manager.receipts()
    pulls = returns.pull_requests()
    group,stats = indexed_history(groups,start,main,receipts,finish,pulls,rebuild=rebuild)
    require(manager.receipts()==receipts and manager.active_claims()==active and not manager.store.inactive,
            'Ownership changed during verification')
    require(returns.pull_requests()==pulls,'PR inventory changed during verification')
    if report is not None:
        report.update(history=stats,accepted=progress(groups,stats['batches']),verified_main=main,
                      milestones=milestones(groups,stats['batches']))
    if closing is not None:
        # A receiving merge must pass the full protected history check before
        # cleanup. This path returns no next stage, even for a repeated call.
        require(stats['batches'] and groups[stats['batches']-1][-1]['id'] == closing
                and protection(finish) == main, 'Only close the latest verified annual gate')
        return [row['id'] for row in groups[stats['batches']-1][:-1]]
    if not stats['batches']:
        plan.confirm_previous(products, plan.cycle.execution_batches(jobs))
    else:
        if __package__:
            from . import closeout
        else:
            import closeout
        previous = groups[stats['batches']-1]
        lead = previous[-1]['id']
        tested = returns.working_revision(plan.ROOT, lead, load_at(main, returns.path(lead))['tested'])
        closeout.confirm(finish, previous[-1]['set'], tested,
                         [row['id'] for row in previous[:-1]])
    if group is None:
        require(protection(finish)==main and all(k.startswith('ops-') for k in active),'Reconcile final claims')
        return None
    require(active.keys() <= {r['id'] for r in group} | {k for k in active if k.startswith('ops-')},
            'Another set is active. Reconcile ownership')
    name = f"{group[-1]['set']}.json"
    raw = (plan.ROOT/ISSUES/name).read_bytes()
    require(sha256(raw).hexdigest()==policy['issues'][name] and raw==encoded(issue(group)),
            'Reconcile trusted criteria with reviewed programme')
    for row in group:
        for pr in pulls.get(row['id'],[]):
            if pr.source == REPO:
                returns.obtain(pr.head)
    def review(number, *, expected):
        verdict = finish.follow(number, expected=expected)
        if verdict[0]=='ELIGIBLE':
            _, pr, _, _ = finish.inspect(number)
            commit = pr['commits']['nodes'][0]['commit']
            require(commit['oid']==expected==pr['headRefOid'], 'Refresh changed PR')
            secure_checks(finish,commit,False)
        return verdict

    stages, details = state(group,main,pulls,active,receipts,review)
    require(protection(finish)==main, 'Control changed during review')
    return group, main, manager, pulls, stages, details


def authorize(task, number, head, main):
    """Hook from the adoption overlay inside finish.candidate. This function never merges."""
    context = resolve()
    require(context, 'Annual programme already closed')
    group, base, manager, pulls, stages, details = context
    require(task == group[-1]['id'] and base==main and stages[task]=='accepted'
            and [(p.number,p.head) for p in pulls[task]]==[(number,head)],
            'Only the current, released and independently reviewed B can integrate')
    require(not manager.active_claims().keys() & stages.keys(), 'Recheck active claims')
    combined(group,base,pulls,manager.receipts())


def board(context, args):
    if __package__:
        from . import annual_schedule
    else:
        import annual_schedule
    if context is None:
        require(not args.launch, 'Programme closed')
        return dict(mode='verified through 599B', eligible=[])
    group, base, manager, pulls, stages, details = context
    queue = annual_schedule.routes(group,stages,args.agents)
    gate = group[-1]['id']
    n = group[-1]['set']
    result = dict(mode='protected', current=queue['set'], product_sha=base, eligible=queue['write'],
                  queue=queue, assignments=details, integration=gate,
                  environment={r['id']:r['environment'] for r in group},
                  next=(n+1 if n<599 else 'close') if queue['set'].endswith('B') else gate.split('.')[0],
                  recovery='Preserve branch and report. Transfer ownership, retest the failed control and restamp.',
                  route='Independently review workers and the combined B. Merge only B once. Verify receiving CI '
                        'and delivery, refresh CONTROL, run finish.py NUMBER --closeout HEAD and re-read this board. '
                        'Wait for explicit selection. Stop at 599B.')
    if args.task:
        require(args.task in stages, 'Outside current batch')
        row = next(r for r in group if r['id']==args.task)
        text = brief(group,row).replace('PREVIEW ONLY ·','CONTROL ·',1)
        result.update(row={**row,'action': annual.semantics.instruction(row)} if args.task!=gate else row, brief=text, base=base,
                      evidence=f'python3 -B scripts/returns.py criteria {args.task}',
                      checks=issue(group)[args.task])
        if args.task==gate and stages[gate]!='hold' and pulls.get(gate):
            result.update(bundle=bundle(group,base,pulls),bundle_path=str(bundle_path(gate)))
        if args.launch:
            require(args.task in queue['write'] or stages[args.task] == 'writing', 'Wait for a free lane and reconcile existing work')
            result.update(reservation=reserve(manager,group,args.task,base,pulls,stages,args.holder,args.branch))
    return result


def cli(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--task')
    p.add_argument('--agents',type=int,choices=(20,24,30,50),default=20)
    p.add_argument('--live',action='store_true')
    p.add_argument('--launch',action='store_true')
    p.add_argument('--holder')
    p.add_argument('--branch')
    p.add_argument('--index-audit',action='store_true')
    p.add_argument('--rebuild-index',action='store_true')
    p.add_argument('--stage',metavar='NEW_EXTERNAL_DIRECTORY')
    args = p.parse_args(argv)
    require(not args.launch or all((args.live,args.task,args.holder,args.branch)),
            'Launch needs live mode, task, holder and branch')
    require(not args.rebuild_index or (args.live and not args.launch and (plan.ROOT/POLICY).is_file()),
            'Independent reconstruction requires activated read-only live mode')
    if args.index_audit:
        require(not any((args.live,args.launch,args.stage,args.task,args.rebuild_index)), 'Read the audit separately')
        control = Path(git('rev-parse','--absolute-git-dir'))
        result = dict(mode='local diagnostics only',eligible=[],events=index.audit(control/'annual-verification'))
    elif args.stage:
        require(not args.live and not args.launch and not args.task, 'Stage separately, offline')
        result = stage(args.stage)
    elif args.live and (plan.ROOT/POLICY).is_file():
        report = {}
        result = board(resolve(rebuild=args.rebuild_index,report=report),args)
        result.update(report)
    else:
        require(not args.launch, 'Annual production dispatch disabled')
        snap = transition.latest()
        if args.live:
            jobs, _ = plan.load()
            snap = transition.check_remote(snap,jobs)
        result = legacy(snap,args.task,live=args.live)
    print(json.dumps(result,ensure_ascii=False,indent=2))
