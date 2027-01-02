"""Compile the 2027 extension of plan.py. Only the existing dispatcher can issue work."""
import argparse
import ast
import math
import calendar
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
import json
from pathlib import Path, PurePosixPath
import re
import sys

if __package__:
    from . import annual_tools as tools, plan, returns, annual_handoff as handoff, annual_semantics as semantics
    from . import annual_outcomes as outcomes
else:
    import annual_tools as tools, plan, returns, annual_handoff as handoff, annual_semantics as semantics
    import annual_outcomes as outcomes

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "agent_plans/annual"
REPORT = ROOT / "docs/reports/ops-planning-2027"
CLOUD = 'CLOUD AI'
LAPTOP = 'PERFORM WITH AI ON YOUR LAPTOP'
MONTHS = (4, 8, 13, 17, 21, 26, 30, 35, 39, 43, 48, 52)
RELEASE = [
    ('Package lineage', 'Compare the gate build to a second clean build. Match source, toolchain, lockfile, engine, UI, backend and runtime manifest. Inject a stale UI while keeping the filename. Require a mismatch before launch.'),
    ('Blind engineering replay', 'Reconstruct this milestone in a new project from the engineering inputs. Use the weekly oracle matrix and withhold one changed dimension per case. Require every applicable residual within its stated bound. Reject one deliberately stale result.'),
    ('Portability and rights', 'Trace every changed package member to notices and permitted actions. Reopen an old project with providers disabled. Test a missing resource and a denied asset. Require a loss report and no silent substitution.'),
    ('Installed acceptance', 'Verify a disposable clean install, upgrade, reinstall and rollback on the reference laptop. Compare the visible version, executable, launcher and served resources to the manifest. Detect a second conflicting install. Restore a project backup and repeat the weekly demonstration.'),
]
HOURS = [6, 4, 5, 6, 6, 5, 5, 5, 6, 4]
require = plan.require


def fields(line, n):
    cols = line.split('|')
    require(len(cols) == n and all(x and x == x.strip() for x in cols), f'Invalid record {line}')
    require(not re.search(r'\b(TODO|TBD|FIXME|lorem ipsum)\b|\[fill in\]', line, re.I), line)
    return cols


def read_cases():
    weeks = {}
    titles, methods = set(), set()
    for file in ('first', 'middle', 'last'):
        for line in (BASE/f'{file}.txt').read_text().splitlines():
            if line.startswith('@'):
                key, demo = fields(line, 2)
                require(key == f'@{len(weeks)+1:02}', key)
                cases = []
                weeks[len(weeks)+1] = (demo, cases)
            else:
                title, method, target, negative = fields(line, 4)
                signature = re.sub(r'\W+', '', title.lower())
                require(signature not in titles and method not in methods, f'Repeated feature {title}')
                titles.add(signature)
                methods.add(method)
                require(len(method) >= 18 and len(target) >= 8 and len(negative) >= 8, line)
                cases.append((title, method, target, negative))
    require(len(weeks) == 52 and all(len(c) == 20 for _, c in weeks.values()), 'Need 52 weeks of 20 cases')
    return weeks


def check_similarity(weeks):
    """Flag lexical clones even when titles, dimensions and numbers differ."""
    seen, postings = {}, defaultdict(list)
    for w, (_, rows) in weeks.items():
        for i, (_, method, target, adverse) in enumerate(rows, 1):
            key = f'W{w:02}-{i:02}'
            tokens = set(re.findall(r'[a-z]{3,}', (method+' '+target+' '+adverse).casefold()))
            tally = Counter(k for token in tokens for k in postings[token])
            for other, overlap in tally.items():
                union = len(tokens)+seen[other]-overlap
                require(2*overlap < union, f'Possible duplicated case {key} / {other}')
            seen[key] = len(tokens)
            for token in tokens:
                postings[token].append(key)


def traceability(weeks):
    text = (ROOT/'docs/engineering/annual/TRACE.md').read_text()
    directive = (REPORT/'DIRECTIVE.md').read_text().split('## 17.')[1].split('## 18.')[0]
    expected = [x[2:] for x in directive.splitlines() if x.startswith('- ')]
    cases = {f'W{w:02}-{i:02}' for w, (_, rows) in weeks.items() for i in range(1,len(rows)+1)}
    found, extensions = [], {}
    for line in text.splitlines():
        if not line.startswith('| ') or line.startswith('| Directive item |'):
            continue
        _, name, refs, _ = [v.strip() for v in line.split('|')]
        found.append(name)
        keys = set(re.findall(r'W[0-9]+-[0-9]+', refs))
        addition = re.search(r'\*\*(\d+\.\d{3})\*\* (.+)$',refs)
        require((keys or addition) and keys<=cases, name)
        if addition:
            key, control = addition.groups()
            require(key not in extensions, key)
            extensions[key] = f' Additional acceptance for {name.lower()} — {control}'
    require(found==expected and len(extensions)==40, 'Check all directive domain controls')
    return extensions


def defect_replays(text):
    """Index independent replays. Preserve all findings that share a worker."""
    replays, findings = defaultdict(list), set()
    for line in text.splitlines():
        if not line.startswith('| ') or ' | [' not in line:
            continue
        _, source, link, control, _ = (v.strip() for v in line.split('|'))
        match = re.fullmatch(r'\[(W\d{2}-\d{2}) · ((\d+)\.\d{3})\]\(\.\./\.\./\.\./agent_plans/annual/library/\3\.md\)', link)
        require(match and control, f'Invalid replay {link}')
        case, key, _ = match.groups()
        label = source[1:4] if source.startswith('[F') else source
        require(label and label not in findings, f'Duplicate finding {label}')
        findings.add(label)
        replays[key].append((case, label, control))
    require(len(findings)==48 and all(f'F{i:02}' in findings for i in range(1,39)), 'Incomplete replay index')
    return replays


def stages():
    data = {}
    for line in (BASE/'stages.txt').read_text().splitlines():
        if line.startswith('@'):
            track = line[1:]
            require(track not in data, track)
            data[track] = []
        else:
            data[track].append(fields(line, 2))
    require(len(data) == 9 and all(len(x) == 10 for x in data.values()), 'Missing engineering stage')
    return data


@lru_cache
def sources():
    refs = plan.source_index()
    rows = json.loads((REPORT/'research/verified.json').read_text())
    found = {}
    for r in rows:
        require(r['url'] in refs and [refs[r['url']]] == r['evidence'] and r['matches']
                and r['inspection']['git_blob'] == r['blob'] and r['permission'].startswith('research only')
                and r['id'] not in found, r['id'])
        found[r['id']] = r
    return found


def routes():
    data = []
    defects = (ROOT/'docs/engineering/DEFECTS.md').read_text()
    for line in (BASE/'routes.txt').read_text().splitlines():
        domain, track, anchor, ids, defect, reason = fields(line, 6)
        path, symbol = anchor.split(':')
        require((ROOT/path).is_file() and symbol in (ROOT/path).read_text(), anchor)
        require('## F'+defect+' ' in defects and re.fullmatch('[A-O]', domain), line)
        pins = [f'U{int(i):03}' for i in ids.split()]
        require(pins and all(i in sources() for i in pins), ids)
        data.append(dict(domain=domain, track=track, anchor=anchor, pins=pins, defect='F'+defect, reason=reason))
    require(len(data) == 52 and len({d['domain'] for d in data}) == 15, 'Domain or week missing')
    return data


def dates(w, gate=None):
    if gate == '599B.001':
        return ['2027-12-31', '2027-12-31']
    start = date(2027, 1, 1) + timedelta(weeks=w-1)
    return [str(start), str(start+timedelta(days=6))]


def requirement(w, phase, i):
    prefix = f'M{MONTHS.index(w)+1:02}' if phase == 11 else f'W{w:02}'
    return f'{prefix}-{i:02}'


# Specialist routing within mixed weeks. Values are inclusive case ranges.
SPECIAL = {
    2: {'record':'1', 'assembly':'10 12-13', 'solver':'4-5 14-19','production':'20'},
    3: {'solver':'9 16','delivery':'4'}, 4: {'record':'1-9 19'},
    8: {'scene':'5-6', 'record':'7 20', 'solver':'10-13', 'production':'14-19'},
    9: {'solid':'1-3', 'solver':'4-6 10 12-15 17'},
    10: {'solid':'1-5', 'solver':'6-8 10-12 14-15 19'},
    11: {'solver':'16-17','record':'18 20','scene':'19'},
    12: {'solver':'6-13 16','signal':'20'},
    13: {'record':'1 16 18','production':'17','solver':'2-4 8-14','delivery':'19-20'},
    14: {'delivery':'20'}, 19: {'record':'20'}, 20: {'solid':'1'}, 23: {'record':'2 16-17'},
    25: {'delivery':'19-20'}, 26: {'delivery':'20'}, 30: {'record':'1 2 6 18'},
    31: {'delivery':'1 18 19'}, 32: {'record':'16 20'},
    35: {'solver':'8-16 18-20'}, 36: {'record':'2 7 17','scene':'20'},
    37: {'record':'1 15'}, 38: {'solver':'8-11 14-18','record':'19'},
    39: {'record':'9 11-16','solver':'10','delivery':'18-20'},
    40: {'scene':'1-6 13 15','record':'18'}, 41: {'solver':'3-6 9-12 15 17-18'},
    42: {'solver':'2 13-15 18-19'}, 43: {'solver':'1-7 13 14 16 17 19','record':'15 18 20'},
    44: {'delivery':'20'}, 45: {'delivery':'1 19','solver':'5 14','record':'17 18 20'},
    46: {'solver':'2-17 19 20','record':'18'}, 47: {'record':'18','delivery':'20'},
    48: {'assembly':'1 2', 'record':'3 18','solver':'4-17 19','delivery':'20'}
}


# Extra comparison points for stages where the weekly host cannot serve as the oracle.
SPECIALIST = {
    'record': ('cad_service/documents.py:DocumentStore', 'U077', 'trace snapshot and restore semantics'),
    'solid': ('cad_service/plate.py:recompute_order', 'U052', 'compare independent volume and frame witnesses'),
    'assembly': ('src/Assembly/KinematicSolver.cpp:Solve', 'U007', 'compare residuals and unresolved freedoms'),
    'solver': ('cad_service/result_validity.py:capture_result_request', 'U055', 'map named inputs, outputs, units and partial derivatives'),
    'intelligence': ('ai_service/tool_registry.py:ToolSpec', 'U040', 'constrain model output and reject syntactically valid unsafe actions'),
    'production': ('ai_service/manufacturing_pipeline.py:ManufacturabilityValidator', 'U024', 'check dimension references before creating production instructions'),
    'scene': ('src/Workshop3D/WorkshopSceneSync.cpp:Sync', 'U078', 'reconcile local and world transforms'),
    'signal': ('src/DigitalTwin/SensorTelemetry.cpp:Initialize', 'U013', 'check channel units and repeated timestamps'),
    'delivery': ('scripts/verify_workshop_identity.py:verify', 'U089', 'check artifact identity across upload and download')
}


def specialist(w, i, route):
    for name, ranges in SPECIAL.get(w, {}).items():
        for item in ranges.split():
            parts = item.split('-')
            if int(parts[0]) <= i <= int(parts[-1]):
                return dict(route, track=name)
    return route


def batch(n, w, phase, prior, demo, cases, route, work, pairs, accepted):
    release = phase == 11
    records = []
    for i, (title, method, target, negative) in enumerate(cases, 1):
        task = f'{n}.{i:03}'
        feature = requirement(w, phase, i)
        local = route if release else specialist(w, i, route)
        adapter, comparison, trial = SPECIALIST[local['track']]
        local = dict(local, adapter=adapter, pins=list(dict.fromkeys(local['pins']+[comparison])), trial=trial)
        role, action = work[i-1] if release else work[local['track']][phase-1]
        if (feature, phase) == ('W18-01', 5):
            role = 'Port orientation coverage'
            action = 'Enumerate all eight direction combinations on the tee. Disconnect each port in turn. Distinguish a balanced reversed junction from one violating prescribed flow direction.'
        if (feature, phase) == ('W28-07', 7):
            role = 'Confirmation replay'
            action = 'Change the proposal, revision and confirming principal separately. Compare exact proposal binding with a deliberately revision-blind fixture in isolation. Require rejection before any write.'
        if (feature, phase) == ('W31-14', 7):
            role = 'Gradient equivalence'
            action = 'Disable dropout and clipping. Compare accumulated gradients tensor by tensor with one concatenated batch before an inference benchmark. Hold learning rate constant. Exclude padding from the denominator.'
        if (feature, phase) == ('W34-12', 2):
            role = 'Diffusion verification'
            action = 'Derive the heat equation residual independently and compare the analytical profile on both grids. Withhold a nonuniform mesh outside the trained domain. Require explicit refusal or full solver fallback.'
        if (feature, phase) == ('W45-12', 3):
            role = 'Controller frame binding'
            action = 'Bind both grip poses to one reference frame and baseline distance. Lose and reacquire one controller. Confirm no yaw jump until a new two-grip baseline is explicitly acquired.'
        if (feature, phase) == ('W46-17', 6):
            role = 'Directional error display'
            action = 'Plot signed error bands for each travel direction at shared targets. Select the reversal gap and compare to independent forward and return readings.'
        inputs = [prior]
        if 1 < phase <= 10:
            inputs.append(f'{n-1}.{i:03}')
        if release:
            local.update(witness=(
                'Reconcile individually hashed outputs and locate the first changed member in the adverse build.',
                'Record blind predictions and residuals before disclosing reference answers.',
                'Account for each missing or restricted file and prove the reader reports the loss.',
                'Show the resolved installed path and verify project bytes before and after rollback.'
            )[i-1], role=role)
            action += f' Candidate workflow · {demo}.'
        else:
            local.update(action=action, role=role, method=method, target=target, negative=negative,
                         custom=action != work[local['track']][phase-1][1],
                         phase=phase, requirement=feature, inputs=inputs, set=n)
            semantics.enrich(local, pairs[i], cases, accepted)
            action = local['action']
        if feature == 'W04-01':
            action += ' Use the document adapter to persist the local face ID, reproject after translation and diagnose a deleted face on reopen.'
        if feature == 'W13-16':
            action += ' Resolve the service policy on the bearing removal path. An equivalent assembly frame reversal must leave the kit unchanged.'
        if feature == 'W34-13':
            action += ' Start with fixed CPU embeddings on a small synthetic split. Require separate approval before any larger training run.'
        if feature == 'W31-19':
            action += ' Compare the SmolLM2 training default against the Qwen provider identity. Reject wrong-base adapters before loading weights.'
        if feature == 'W35-20':
            action += ' Require an independent suspension response replay for withheld road input in addition to clearance tests.'
        report = f'docs/reports/{task}'
        read_only = phase in (10, 11)
        scope = [report] if read_only else [f'{local["adapter"].split("/")[0]}/features/{feature}',
                f'new ui/src/features/{feature}', f'tests/features/{feature}', report]
        local.update(id=task, set=n, week=w, phase=phase, dates=dates(w), requirement=feature,
                     title=title, method=method, target=target, negative=negative,
                     action=action, demo=demo, inputs=inputs, scope=scope,
                     environment=LAPTOP if release and i == 4 else CLOUD,
                     hours=HOURS[phase-1] if not release else [5,8,6,8][i-1])
        records.append(local)
    gate = f'{n}B.001'
    records.append(dict(id=gate, set=n, phase=phase, week=w, dates=dates(w,gate), demo=demo,
                        role='Release integrator' if release else 'Integration engineer',
                        environment=LAPTOP if n == 599 else CLOUD, hours=8 if release else 4,
                        inputs=[r['id'] for r in records],
                        scope=sorted({s for r in records for s in r['scope'] if not s.startswith('docs/') }
                                     | {f'docs/reports/{gate}'} | (set() if phase >= 10 else {route['anchor'].split(':')[0]} - {path for _,path,_ in handoff.RESERVED.values()})),
                        **route))
    if n in handoff.RESERVED:
        records[-1]['scope'].append(handoff.RESERVED[n][1])
    return records


def generate():
    weeks, tracks = read_cases(), stages()
    trials = semantics.interactions((BASE/'interactions.txt').read_text())
    accepted = {}
    controls = traceability(weeks)
    packets = handoff.PACKETS.copy()
    crosswalk, refs = handoff.coverage()
    current, links = handoff.current_inputs()
    replays = defect_replays((ROOT/'docs/engineering/annual/DEFECTS.md').read_text())

    def extend(group):
        for r in group[:-1]:
            if r['phase']<=10:
                handoff.attach(r, crosswalk, refs)
                r['selection'] = handoff.current_review(r,current,links,crosswalk,refs)
            if r['id'] in packets:
                cap, witness, trial = packets.pop(r['id'])
                r['action'] += f' Compare {cap} · {witness} in {handoff.MASTER} at {handoff.LIBRARY}. {trial}'
            if r['id'] in controls:
                r['action'] += controls.pop(r['id'])
            for case, label, control in replays.pop(r['id'], []):
                require(r['phase']==10 and case==r['requirement'], f'Misdirected replay {label}')
                r['action'] += f' Replay {label} from docs/engineering/annual/DEFECTS.md. {control}'
        for row in group:
            row['operation'] = tools.operation(row)
        return group
    n, prior = 68, '57B.001'
    for w, route in enumerate(routes(), 1):
        demo, cases = weeks[w]
        for phase in range(1, 11):
            group = extend(batch(n, w, phase, prior, demo, cases, route, tracks, trials[w], accepted))
            if phase == 10:
                accepted.update((r['requirement'], r['id']) for r in group[:-1])
            yield group
            prior = f'{n}B.001'
            n += 1
        if w in MONTHS:
            month = MONTHS.index(w)+1
            label = calendar.month_name[month] + (f' Q{month//3} candidate' if month%3 == 0 else ' milestone')
            checks = [(label+' · '+role, demo, 'All required checks pass on one artifact with immutable evidence',
                       'Replace the candidate manifest with a prior revision') for role, _ in RELEASE]
            delivery = dict(route, track='delivery', anchor='scripts/verify_workshop_identity.py:verify',
                            pins=['U003', 'U089', 'U084'], defect='F19',
                            reason='A successful build alone cannot identify the installed product.')
            yield extend(batch(n, w, 11, prior, demo, checks, delivery, RELEASE, {}, accepted))
            prior = f'{n}B.001'
            n += 1


    require(not controls and not replays and not packets, 'Unassigned additional requirements')


@lru_cache
def source_text(file):
    return (ROOT/file).read_text()


@lru_cache
def definitions(path):
    """Require an actual definition, not just a similarly named call or a comment."""
    text = source_text(path)
    if path.endswith('.py'):
        return {node.name for node in ast.walk(ast.parse(text,filename=path))
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}
    require(path.endswith('.cpp'),'Review unsupported reference '+path)
    stripped = re.sub(r'//[^\n]*|/\*.*?\*/','',text,flags=re.S)
    return set(re.findall(r'\b\w+::(\w+)\s*\([^;{}]*\)\s*(?:const\s*)?\{',stripped))


@lru_cache
def implementation(ref):
    path,symbol = ref.split(':')
    require((ROOT/path).resolve().is_relative_to(ROOT) and (ROOT/path).is_file()
            and symbol in definitions(path),'Unresolved definition '+ref)


def check_commands(row,group,prompt):
    """Compare the rendered Python commands with each assigned regression and research trial."""
    path = semantics.regression(row)
    require(any(name.startswith('test_') for name in definitions(path)),'No regression in '+path)
    if row['phase']==11:
        local = 'python3 -B -m unittest scripts.test_workshop_identity'
    else:
        env = 'PYTHONPATH=ai_service ' if path.startswith('ai_service/') else ''
        local = env+'python3 -B -m pytest -q '+path
    selected = group[:-1] if row is group[-1] else [row]
    trials = [match for item in selected for match in re.findall(
        r'python3 -B -m docs\.engineering\.research\.trials\.revalidate EXP-\d{4}',
        item.get('selection',{}).get('text',''))]
    commands = [token for token in re.findall(r'`([^`\n]+)`',prompt)
                if 'python' in token or 'pytest' in token]
    require(Counter(commands)==Counter([local,*trials]),'Command or prerequisite changed '+row['id'])


def physical_control(row):
    """Recompute selected scale, dimension and sign controls from independent fixed inputs."""
    case = row['requirement']
    if case=='W01-05':
        x,y = round(10*math.cos(math.pi/2)),round(10*math.sin(math.pi/2))
        expected = f'({x},{y},0) mm within 1 μm'
    elif case=='W02-02':
        expected = f'{3*2*1.5:g} mm within 1 μm with starts offset {360//2} degrees'
    elif case=='W18-07':
        q = math.sqrt((30-3)/(2+1))
        expected = f'{q:g}±0.001 L/s at {3+q*q:g}±0.01 m'
    elif case=='W34-10':
        expected = f'{100*(40-35)/40:g}% imbalance forces deterministic fallback'
    elif case=='W35-08':
        expected = f'{.8+2*.001*20:g}±0.0001 distinguished from average {.8+.001*20:g}'
    elif case=='W37-11':
        alpha = 2/.5
        expected = f'{alpha*3:g} rad/s and {alpha*3**2/2:g} rad within 1e-5'
        text = row['selection']['text']
        require(f'{.5*.5*(alpha*3)**2:g} J' in text and 'EXP-0251' in text
                and 'EXP-0117' not in text and 'Reject zero inertia' in row['negative'],
                'Incompatible rotor control')
    elif case=='W48-09':
        expected = f'{math.sqrt((30-3)/(2+2)):.5f} L/s within 0.001'
    else:
        return
    require(expected in row['target'],'Inconsistent quantity or units '+case)


def check_graph(groups):
    check_similarity(read_cases())
    canonical = generate()
    earlier = {}
    known, prev = {'57B.001'}, '57B.001'
    expected = [(w, step) for w in range(1,53) for step in range(1, 12 if w in MONTHS else 11)]
    require(len(groups) == len(expected), 'Missing set')
    for n, (group, (w, phase)) in enumerate(zip(groups, expected), 68):
        workers, gate = group[:-1], group[-1]
        require(len(workers) == (4 if phase == 11 else 20), f'Set {n} width')
        require(gate['inputs'] == [x['id'] for x in workers], 'Incomplete integration')
        paths, parents = set(), set()
        for i, r in enumerate(group, 1):
            k = r['id']
            is_gate = r is gate
            require(k == (f'{n}B.001' if is_gate else f'{n}.{i:03}') and k not in known, k)
            require((r['week'], r['phase'], r['set'], r['dates']) == (w, phase, n, dates(w,k)), k)
            require(r['environment'] == (LAPTOP if (phase==11 and i==4) or (is_gate and n==599) else CLOUD), k)
            implementation(r['anchor'])
            if not is_gate:
                implementation(r['adapter'])
                physical_control(r)
            require(r['pins'] and all(p in sources() for p in r['pins']), k)
            require((ROOT/f".agents/skills/forge-{r['track']}/SKILL.md").is_file(), k)
            if not is_gate:
                require(r['action'] and not re.search(r'\b(TODO|TBD|FIXME)\b',r['action']), k)
            require(r['scope'] and f'docs/reports/{k}' in r['scope'], k)
            require(set(r['inputs']) <= known, k)
            if not is_gate:
                deps = [prev]+([f'{n-1}.{i:03}'] if 1 < phase <= 10 else [])
                if 3 <= phase <= 10:
                    deps.append(f'{n-1}.{r["peer"]:03}')
                if phase == 1:
                    deps.extend(earlier[x] for (x,y), (reuse, _) in semantics.OVERLAP.items()
                                if reuse and y==r['requirement'])
                if phase == 10:
                    earlier[r['requirement']] = k
                require(r['inputs']==deps and r['requirement']==requirement(w, phase, i), k)
                for field in ('method','action','target','negative','title','role'):
                    require(bool(r[field].strip()), f'{k} {field}')
                require(r['target'] != r['negative'], k)
                for s in r['scope']:
                    p = PurePosixPath(s.casefold())
                    require(p.parts and '..' not in p.parts and not p.is_absolute() and '\\' not in s
                            and str(p)==s.casefold() and p not in paths and p not in parents and paths.isdisjoint(p.parents), k)
                    paths.add(p)
                    parents.update(p.parents)
            for owner_n, (_, path, _) in handoff.RESERVED.items():
                if path in r['scope']:
                    require(is_gate and owner_n==n, f'Unreserved owner path in {k}')
            known.add(k)
        require(group == next(canonical), f'Set {n} differs from canonical inputs')
        prev = gate['id']
    require(next(canonical,None) is None, 'Unreached annual records')
    require(prev == '599B.001' and len(known)==10981, 'Annual continuity')
    projection = (dict(r, requirement=r.get('requirement', f"gate-{r['set']}")) for g in groups for r in g)
    semantics.identity(projection, json.loads((REPORT/'quality-baseline.json').read_text()))
    selection = Counter(r['selection']['status'] for group in groups for r in group if 'selection' in r)
    require(selection==dict(partial=3950,held=100,candidate=120,gap=6230), 'Recheck current research decisions')
    return dict(semantics.audit(groups, read_cases()), current_research_workers=selection,
                outcomes=outcomes.audit(groups, MONTHS))


def scope(r):
    return ' · '.join(f'`{s}`' for s in r['scope'])


def heading(r, title):
    return f"""# {r['id']} · {title}

**Owner** {r['role']}

**Inputs** {', '.join(r['inputs'])}

**Origin** 2027/{r['id']}

**Scope** {scope(r)}

**Where** {r['environment']}

PREVIEW ONLY · Set {r['id'].split('.')[0]} · Week {r['week']:02} · {' to '.join(r['dates'])} · {r['domain']} · {r['hours']} h estimate · P0 gate dependency

**Weekly demonstration** {r['demo']}

**Trace** `{r['anchor']}` on the audit base. Re-resolve on the issued revision. {r['reason']} Recheck {r['defect']} in docs/engineering/DEFECTS.md and F28 at integration.
"""


def references(r):
    out = []
    for p in r['pins']:
        s = sources()[p]
        out.append(f"- {p} [{s['name']} · {s['file']} · {s['symbol']}]({s['url']}) · {s['terms']}")
    return '\n'.join(out)


def worker(r):
    k = r['id']
    objective = r['method']
    implementation = 'Implementation'
    task = 'Extend the scoped path only where an observed gap requires it. Offer shared registration changes to the integrator.'
    destination = f"Report in `docs/reports/{k}/`."
    if r['phase'] < 10:
        primary = r['scope'][{2:2, 4:1, 6:1, 8:2}.get(r['phase'], 0)]
        destination += f" Start in `{primary}`. Keep executable checks in `{r['scope'][2]}`. Reuse the existing caller and approved shared contracts."
    if 3 <= r['phase'] <= 10:
        destination += f" Read {r['inputs'][-1]} at its accepted head. Preserve both original controls. Derive a separate joint example with consistent units, lineage and assumptions. Never edit the peer branch."
    if r['phase']==11:
        destination += f" Use the exact candidate from {r['inputs'][0]} and the demonstration above."
    if r['phase'] >= 10:
        implementation = 'Replay protocol'
        task = 'This assignment is report-only. Do not edit code. Use an independent reviewer outside the prior author group. Attach failing inputs to the originating worker for repair.'
    research = ''
    if 'coverage' in r:
        research = (f"**Specialist review** {r['selection']['status']} · {r['selection']['text']} "
                    f"Inspect {handoff.INTERFACE}EXPANDED_RESEARCH_MANIFEST.json at {handoff.RESEARCH_HEAD} (prior assessment {handoff.LATEST_RESEARCH}). "
                    "Research suggestions only. Require claim-specific evidence and rights review. "
                    "Withhold unsupported conclusions and refer missing evidence to the domain owner.\n\n")
    return heading(r, r['title']+' · '+r['role']) + f"""
## Outcome

{r['requirement']} · {r['role']} · {objective}.

{outcomes.guide(r, MONTHS)}

## Reuse and proof

**Skill** [szm-feature-reconstruction](../../../.agents/skills/szm-feature-reconstruction/SKILL.md) steps 1–3 to recover the active path and [forge-{r['track']}](../../../.agents/skills/forge-{r['track']}/SKILL.md) steps 2–4 for the control, comparison and repair decision.

**Reuse** Trace `{r['adapter']}` alongside the weekly host. {semantics.reuse(r)} Verify bytes and notices against research/verified.json in the planning report. Research only until separate rights and dependency review.

{references(r)}

{research}**Integration** {task} Carry {r['requirement']} through the saved project. Reconcile the result with the authoritative caller and show the effect on the weekly demonstration.

**Prove** {r['target']}

## {implementation}

{semantics.instruction(r)}

{semantics.review(r)}

{destination}

## Independent acceptance checks

1. {r['witness']}
2. On the candidate for {r['set']}B.001 compare {r['title']} through {r['anchor']} with the stage output. Record input digest, before and after values, units or exact state differences, reference and residual. {outcomes.evidence(r, MONTHS)}
3. Negative control · {r['negative']}. Treat this as an adverse test input or unsafe behavior to detect. Require an explicit diagnostic or the specified degraded behavior and preserve the last valid state.
4. {semantics.SAFETY[r['track']]} Recheck {r['defect']} after reopening or document its exact applicability boundary.
""" + operating(r)


def operating(r):
    extra = ''
    if r['environment']==LAPTOP:
        extra = """
Use an isolated profile on the actual device with permission and a verified backup. Record OS, devices, driver, launcher, resolved executable and visible version. Compare the manifest and loaded hashes, disconnect provider services, replay, roll back and verify the original project. Missing hardware leaves this gate blocked.
"""
    return '\n'+tools.instructions(r)+'\n'+handoff.notes(r['set'], r['week'], 'B.' in r['id'])+'\n\n'+(BASE/'protocol.txt').read_text()+extra


def integrate(group):
    g = group[-1]
    matrix = '\n'.join(f"### {x['id']} · {x['title']}\n\n{x['role']} · Evaluate {tools.describe(x)}. {semantics.instruction(x)} {x['witness']} {x.get('selection', {}).get('text', '')} Replay {x['method']} → {x['target']}. Challenge · {x['negative']}.\n" for x in group[:-1])
    policy = outcomes.guide(g, MONTHS) + '\n\n' + (BASE/'integration.txt').read_text()
    policy += f'\nInspect the research matrix at {handoff.RESEARCH_HEAD}. Recheck every selection on this candidate.\n'
    if g['set'] in (70,71,72,73):
        policy += (f'\nApply the mesh controls from {handoff.REPAIR_FILE} at {handoff.REPAIR_HEAD}. '
                   'Verify density and representation before cache reuse. Reject a changed mesh with unchanged '
                   'identity and contradictory surface records on publication and read. Preserve the last '
                   'valid result and require HTTP 422 INVALID_ENGINEERING_RESULT. Migration stays disabled.\n')
    if g['phase'] >= 10:
        policy += '\nEvidence only. Return any required repair to its responsible implementation stage and rebuild before replay. Do not change the candidate during review.\n'
    if g['id']=='599B.001':
        policy += '\nOn December 31 independently reinstall the exact delivered archive. Replay all supported reference machines against the installed application. Confirm rollback and publish only the demonstrated capability envelope, exclusions and retained 2028 defects. A report alone cannot close this gate. After the owner decision, append actual December and Q4 verdicts to the W52-18 archive. Have a replacement operator replay W52-20 against the accepted snapshot and all sixteen immutable records. Keep failed or pending decisions visible and block release claims on missing evidence.\n'
    return heading(g, 'Verify '+g['demo']) + '\n## Collect and reconcile\n\n'+policy+'\n'+semantics.review(g)+'\n\n'+references(g)+'\n\n## Independent replays for this set\n\n'+matrix+operating(g)


def page(group):
    gate = group[-1]
    n = gate['set']
    lines = [f"# Set {n} and {n}B · Week {gate['week']:02}",
             f"[Calendar](../calendar.md) · {' to '.join(group[0]['dates'])} · Preview only",
             gate['demo'], f"**Entry** {group[0]['inputs'][0]} · **Integration** [{n}B.001](#integration)",
             f"**Starting point** `{gate['anchor']}` · {gate['reason']} Check {gate['defect']}.",
             references(gate),
             'From the repository root run `python3 -B scripts/plan.py --annual prompt '+group[0]['id']+
             '` with the selected ID for the complete portable brief. [Shared requirements](../protocol.txt).']
    note = handoff.notes(n,gate['week'],True)
    if note:
        lines.append('**Coordination** · '+note)
    for r in group[:-1]:
        work = r['action'] if r['phase'] in (1, 11) else r['method']+'. '+r['action']
        if 'coverage' in r:
            work += '\n\n**[Evidence](../../../docs/reports/ops-planning-2027/research/coverage.csv)** '+r['coverage']
        lines.extend([f"## {r['id']} · {r['title']}",
                      f"{r['environment']} · {r['role']} · {r['hours']} h · {r['requirement']} · forge-{r['track']}",
                      f"**Adapter** `{r['adapter']}` · {SPECIALIST[r['track']][1]} · {r['trial']}",
                      f"**Inputs** {', '.join(r['inputs'])}\n\n**Scope** {scope(r)}",
                      work, f"**Stage evidence** {r['witness']}", f"**Prove** {r['target']}\n\n**Challenge** {r['negative']}"])
    lines.extend(['## Integration', f"{gate['id']} · {gate['environment']} · {gate['hours']} h",
                  'Reconcile all rows above on the receiving build using the [integration protocol](../integration.txt). '
                  f'Run `python3 -B scripts/plan.py --annual prompt {gate["id"]}` for the full replay matrix.'])
    if n == 599:
        lines.append('**2027-12-31** · Reinstall and verify the exact delivered archive, record the owner decision and rehearse offline recovery of the final evidence.')
    return '\n\n'.join(lines)+'\n'


def outputs(groups):
    months = defaultdict(list)
    registry = []
    for group in groups:
        g = group[-1]
        n = g['set']
        months[g['week']].append(n)
        yield f'library/{n}.md', page(group)
        for r in group:
            row = {k:r[k] for k in ('id','week','dates','phase','role','environment','inputs','scope','hours','track','pins','defect')}
            row['requirement'] = r.get('requirement', f"gate-{n}")
            row['page'] = f'library/{n}.md'
            registry.append(json.dumps(row, separators=(',',':'), ensure_ascii=False)+'\n')
    yield 'registry.jsonl', ''.join(registry)
    lines = ['# 2027 · planned demonstrations and gates','',
             '[One execution plan](../README.md) · [Operator guide](guide.md) · [Release controls](../../docs/engineering/annual/RELEASE.md)','',
             'Each link includes one worker set and its B gate. A final ★ marks the monthly acceptance set. Dates are targets. Prior gates control eligibility.','']
    for w, ids in months.items():
        if w == 1 or w-1 in MONTHS:
            m = 1+sum(j < w for j in MONTHS)
            lines += ['## '+calendar.month_name[m]+(f' · Q{m//3} release candidate' if m%3==0 else ''),'']
        lines += [f"**W{w:02} · {' to '.join(dates(w))}** · {groups[ids[0]-68][0]['demo']}", '',
                  ' · '.join(f'[{n}](library/{n}.md)' for n in ids)+(' ★' if w in MONTHS else ''),'']
    lines += ['**December 31** · [599B.001](library/599.md#integration) · Independent installed acceptance and 2028 transition.','']
    yield 'calendar.md', '\n'.join(lines)


def compile_plan(groups, write=False):
    changed, size, paths = 0, 0, set()
    for name, data in outputs(groups):
        p = BASE/name
        paths.add(p)
        buf = data.encode()
        size += len(buf)
        require(not p.is_symlink() and not p.parent.is_symlink(), name)
        if not p.exists() or p.read_bytes() != buf:
            require(write, f'Stale {name}')
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(buf)
            changed += 1
    require(not set((BASE/'library').iterdir())-paths, 'Unexpected library entry')
    return changed, size


def validate_prompts(groups):
    for group in groups:
        for r in group:
            gate = r is group[-1]
            brief = integrate(group) if gate else worker(r)
            k = r['id']
            require(brief.count('[reuse] '+tools.criterion(r))==1 and
                    r['operation']==tools.operation(r), 'Missing technology decision '+k)
            require(outcomes.guide(r, MONTHS) in brief, 'Missing demonstration '+k)
            check_commands(r,group,brief)
            checks = returns.requirements(k, brief)
            require(len(checks)==(len(group)+1 if gate else 6), k)
            require(brief.startswith('# '+k+' · ') and r['environment'] in brief
                    and '## Handoff' in brief and '## Entry and recovery' in brief, k)
            if not gate:
                require(outcomes.evidence(r, MONTHS) in checks['[C3]'], 'Missing visible result '+k)
                require(r['witness'] == checks['[C2]'] and semantics.SAFETY[r['track']] in checks['[C5]'], k)
                job = plan.Job(k, r['title'], '2027/'+k, r['role'], tuple(r['inputs']), tuple(r['scope']), brief)
                plan.check_reuse(job, reference_links(), directory=BASE/'library')


@lru_cache
def reference_links():
    return plan.source_index()


def cli(argv):
    if argv[:1] == ['operate']:
        if __package__:
            from . import annual_runtime
        else:
            import annual_runtime
        return annual_runtime.cli(argv[1:])
    if argv[:1] in (['results'], ['evidence'], ['probe']):
        if __package__:
            from . import annual_results
        else:
            import annual_results
        return annual_results.cli(argv, list(generate()))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['status','audit','handoff','handoff-live','generate','verify','prompt','set','find','inspect','demo','reuse','scope'])
    parser.add_argument('key',nargs='?')
    args = parser.parse_args(argv)
    if args.action in ('handoff', 'handoff-live'):
        return handoff.verify(live=args.action=='handoff-live')
    groups = list(generate())
    by_id = {r['id']:r for g in groups for r in g}
    if args.action=='audit':
        print(json.dumps(check_graph(groups), indent=2))
    elif args.action == 'scope':
        print(json.dumps(outcomes.scope(args.key, groups), indent=2))
    elif args.action == 'reuse':
        print(outcomes.reuse(args.key, groups))
    elif args.action == 'demo':
        print(outcomes.demo(args.key, groups, MONTHS))
    elif args.action in ('generate','verify'):
        check_graph(groups)
        changed, size = compile_plan(groups, args.action=='generate')
        if args.action=='verify':
            validate_prompts(groups)
        print(f'{len(by_id)} records, {len(groups)} gates, {size} generated bytes, {changed} files changed')
    elif args.action == 'status':
        print('PREVIEW ONLY. No annual reservations, handoffs or acceptances authorized here.')
        print('Use python3 -B scripts/plan.py --next --live on current main for live legacy status.')
        print(Counter(r['environment'] for r in by_id.values()))
    elif args.action == 'find':
        require(args.key, 'Supply a requirement, feature title, source or defect')
        for r in by_id.values():
            if 'title' in r and args.key.casefold() in ' '.join([r['title'],r['requirement'],r['defect'],r['action'],tools.describe(r),*r['pins']]).casefold():
                print(r['id'], r['environment'], r['title'], r['role'])
    elif args.action=='set':
        require(args.key and args.key.isdigit() and 68<=int(args.key)<=599, 'Use 68 through 599')
        group = groups[int(args.key)-68]
        print(page(group))
        print('## Existing technology to evaluate')
        for row in group:
            print(f"- {row['id']} · {tools.describe(row)}")
    else:
        require(args.key in by_id, 'Unknown annual ID')
        row = by_id[args.key]
        group = groups[row['set']-68]
        if args.action=='inspect':
            print(json.dumps(dict(row, technology=tools.describe(row)), indent=2, ensure_ascii=False))
        else:
            print(integrate(group) if row is group[-1] else worker(row))
