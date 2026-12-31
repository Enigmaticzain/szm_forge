"""Read the architect's and research lead's pinned documents. Never activate a migration."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASELINE = 'd460619d3b59452c34334a6e7846a3cb313b80fb'
RESEARCH_MERGE = '801bf36b86515243906c2b69841bfa2b20013f2d'
RESEARCH_SYNC = 'febc50c87879c2da950b908efec2d9b30ccaf668'
RESEARCH_HEAD = '694cb7d66c16deac635892aa600bacf23070368e'
REPAIR_HEAD = '18867c4aeb29e6c5cf91f1c3c017e1b2154c5723'
ARCH = '0b025df5bba1f5231579585f610ba5debab4b39b'
REVIEWED = '5b1077eeb10ca4385c1cf630a44eaeeea0795696'
STUDY = 'fb6b8b3a165a2a48c326599202d5428560fbf345'
LIBRARY = '21107cdfdc828a4e18b827585cb2d56a4f19cf17'
EXPANDED = '8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e'
LATEST_RESEARCH = 'd5606278c452f451328a0df5cd17a0c2a23e83b8'
PREVIOUS_RESEARCH = 'a3ea301045a4481003437538c64ecf5142b87d3e'
INTERFACE = 'docs/engineering/research/planning-interface/'
COVERAGE = 'c862a2f419f63466f272c441ba6236b8d2e1fb3d20465636fb669d2d81b27065'
CURRENT = 'a32664bf323eac3d0cce969742111b00a366c751'
INTEGRITY_TESTED = 'a3b04e798fd8895ff3c81ad4a42f5e406e7d4d61'
INTEGRITY_PRODUCT = '19cd30637e7d2979ef071a75e4e3aeeaf98b75bf'
BOM_SNAPSHOT = '0b1521e7ce6740aeac45c9090207a5701f830957'
BOM_TESTED = 'ca3a2c0194d6f17272e531f2189e0c70919d9764'
REPAIR = 'a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8'
REPAIR_PRODUCT = '02370ffb4fc3a880b08400abec9a2974ce17e9a8'
REPAIR_TESTED = '933a5466aff6a73547f1519f0ac8f0ae5649301a'
REPAIR_FILE = 'docs/engineering/core-architecture/repair-manifest.json'
PLANNING_SNAPSHOT = 'ce7f4c73d78016b098160933a731eeb0299b0002'
MASTER = 'docs/engineering/research/planning-interface/MASTER_RESEARCH_MANIFEST.json'
MANIFEST = 'docs/engineering/core-architecture/ARCHITECTURE_MANIFEST.json'
RESEARCH = 'docs/engineering/research/manifest.json'
# Planning reservations only. Verify the ownership projection against the author's bytes.
RESERVED = {
    70: ('ARC-COMPONENT-001', 'cad_service/part_contract.py',
         'Shadow the approved component projection behind a disabled-by-default switch. '
         'Retain one shared definition and distinct occurrences. A density edit must advance '
         'only material revision. Reject assumed material and kind-only BOM grouping (UI-02/03). Reject a skipped source revision. Replay metre versus mm volume.'),
    71: ('ARC-RESULTS-001', 'cad_service/result_validity.py',
         'Compare old and approved dependency propagation on the same snapshot. '
         'Keep unchanged local mass, invalidate world inertia after translation and reject a late result. '
         'Require pose for world tensors. Refuse null volume at publication and read (JOB-02). Reject a one-row 36000 mm³ BOM claiming 1 mm³ total. For two such plates at 7800 kg/m³ require quantity 2, 72000 mm³ and 0.5616 kg '
         '(0.2808 kg each, absolute tolerances 1e-6 mm³ and 1e-12 kg). Reject wrong finite mass, volume, '
         'membership, units and completeness at publication and on legacy read after restart. Preserve unknown '
         'density as incomplete and the last good result on failed replacement. Require arithmetic consistency after restart.'),
    72: ('ARC-SOLVER-001', 'ai_service/solvers/jobs.py',
         'Use the approved snapshot boundary in shadow mode. Complete the 72000 mm³ job after '
         'a resize to 60000 mm³. Preserve history, expose no current value and cancel safely on restart. Block forged worker outputs (JOB-01) and stale remesh reads (NAT-05).'),
    73: ('ARC-PERSISTENCE-001', 'new ui/src/offline/projectPersistence.ts',
         'Block cold import until NAT-02 restores two occurrences and one valid joint. Read the original V1 fixture, edit one placement by 0.15 m, preserve its sibling and '
         'reopen twice. Compare backups before any opt-in write. Fail closed on unknown required fields.'),
}
EVIDENCE = {
    2: ['EIL-MASS-001','EIL-MASS-002'], 3: ['EIL-MAT-001'], 8: ['EIL-STEP-001'],
    9: ['EIL-ASSET-001'], 16: ['EIL-MAT-001'], 19: ['EIL-MAT-001'],
    38: ['EIL-CYCLE-001','EIL-CYCLE-002','EIL-LIFE-001'], 47: ['EIL-MASS-001','EIL-MASS-002']
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify_heads(rows):
    heads = {ref: sha for sha, ref in (line.split() for line in rows.splitlines())}
    for number, pin in ((157, ARCH), (158, RESEARCH_MERGE), (160, REPAIR_HEAD)):
        check(heads.get(f'refs/pull/{number}/head') == pin,
              f'PR {number} unavailable or changed. Review new evidence before migrating.')


def read(pin, path, digest=None):
    raw = subprocess.check_output(['git','--no-replace-objects','show',pin+':'+path],cwd=ROOT)
    if digest:
        check(hashlib.sha256(raw).hexdigest()==digest, 'Digest changed for '+path)
    return json.loads(raw)


def verify_inputs(arch, requests, planning, study):
    review = study['architecture_review']
    check(arch['baseline']==review['baseline']==BASELINE, 'Unreviewed baseline')
    check(arch['version']==review['version']==planning['version']==requests['version']==1, 'Version change')
    check(arch['status']=='EXECUTABLE PROTOTYPE', 'Reassess maturity')
    check(arch['owners']=={k:path for k,path,_ in RESERVED.values()}, 'Architecture ownership changed')
    check(set(review['owners'])==set(arch['owners']), 'Research owner mismatch')
    check(set(planning['dependsOn'])=={'ARC-COMPONENT-001','ARC-RESULTS-001'}, 'Dependency change')
    check(set(requests['requests'])==set(review['responses']), 'Unanswered research request')
    check(review['manifest'].endswith('/blob/'+REVIEWED+'/'+MANIFEST), 'Wrong architecture pin')
    for ids in [*EVIDENCE.values(), *review['responses'].values()]:
        check(ids and set(ids)<=study['records'].keys(), 'Missing research reference')


def check_catalog(catalog, study, arch):
    check(catalog['production'] is False and catalog['version']==1, 'Reassess catalog status')
    check(catalog['reviewedCheckpoint']==REVIEWED and catalog['researchReview']==STUDY,
          'Historical coordination mismatch')
    check(catalog['researchResponses']==study['architecture_review']['responses'], 'Research responses changed')
    for owner, path in arch['owners'].items():
        check(catalog['capabilities'][owner]['boundary']==path, 'Catalog owner drift '+owner)


# Advisory evidence selected by the planner. Never import the remote implementation.
PACKETS = {
    '139.001': ('CAP-0004','EXP-0002','Read units independently and require a separate closed-solid volume witness.'),
    '139.002': ('CAP-0004','EXP-0002','Use a separate occurrence map. A repeated entity number cannot establish identity.'),
    '139.005': ('CAP-0017','SKL-0006','Measure the reopened USD reference span in metres before display scaling.'),
    '139.006': ('CAP-0017','SKL-0006','Compare a right-handed axis triad after export. Retain calibration as a device hold.'),
    '150.006': ('CAP-0013','EXP-0106','Repeat the circular shaft comparison before adding segment twists.'),
    '150.010': ('CAP-0013','EXP-0105','Reconcile 600 and 300 N reactions. Do not infer bearing life from the load split.'),
    '160.001': ('CAP-0001','EXP-0107','Reproduce projected overlap for 20/59 and 20/60 pairs. Zero reported interference with 15.900008 mm² overlap fails the clearance claim.'),
    '160.002': ('CAP-0001','EXP-0107','Refine flank and root sampling across a tooth period and bound residual intersection independently.'),
    '160.003': ('CAP-0001','EXP-0107','Check transverse angle units and distinguish pair backlash from each flank allowance.'),
    '170.009': ('CAP-0001','EXP-0107','Compare driven phase before and after translating to the pitch center. Retain interference independent of the rotation residual.'),
    '190.001': ('CAP-0002','EXP-0108','Reject declared external mesh counts 0 and 2 on a single external stage. Recheck both signs on the compound pair.'),
    '190.014': ('CAP-0005','EXP-0004','Translate each centroid into the installation frame before summing first moments.'),
    '190.019': ('CAP-0002','EXP-0108','Recompute the intermediate shaft direction after reopening the package.'),
    '211.004': ('CAP-0010','EXP-0114','Compare tip convergence independently of peak stress at a singular clamp.'),
    '252.001': ('CAP-0012','EXP-0112','Recompute both interface fluxes using this slab geometry. Distinguish flux density from total heat rate.'),
    '354.010': ('CAP-0003','EXP-0101','Contrast single-start travel with the parsed double-start lead. Check travel sign independently of preload.'),
    '375.012': ('CAP-0015','EXP-0011','Check both projection shapes against the base before deriving rank-dependent parameter counts.'),
    '384.019': ('CAP-0015','EXP-0011','Mutate all nine lineage fields independently before the authorized matching offline reload.'),
    '436.015': ('CAP-0009','EXP-0006','Preserve complete asset histories and verify no test serial contributes to calibration.'),
    '446.007': ('CAP-0008','EXP-0005','Check finite residual half cycles before consuming a counted block. Never infer a material curve from counts.'),
    '467.012': ('CAP-0018','SKL-0003','Compare callout pitch and handedness with a second drawing inspection. No production approval follows.'),
}


def verify_packets(master, original, updated):
    check(master['format']=='szm-capabilities-v1' and master['baseline']==BASELINE, 'Research format changed')
    check(master['annual_preview']==PLANNING_SNAPSHOT, 'Research reviewed another planning snapshot')
    check(master['architecture']==updated['architecture_review']['manifest'] and
          master['architecture'].endswith('/blob/'+ARCH+'/'+MANIFEST), 'Stale research architecture')
    check(original['records']==updated['records'] and set(master['aliases'])==set(original['records']),
          'Legacy experiment mapping changed')
    for key, (cap, evidence, _) in PACKETS.items():
        check(cap in master['assignments'].get(key, []), 'Missing assignment mapping '+key)
        packet = master['capabilities'][cap]
        check(evidence in packet['experiment_ids']+packet['skill_ids'], 'Wrong evidence for '+key)


def projection(expanded, inputs):
    return dict(boundaries=inputs['boundaries'], sources=expanded['sources'],
                skills={k:v['skill_ids'] for k,v in expanded['capabilities'].items()})


def coverage():
    base = ROOT/'docs/reports/ops-planning-2027/research'
    raw = (base/'coverage.csv').read_bytes()
    refs = (base/'research-links.json').read_bytes()
    check(hashlib.sha256(raw).hexdigest()==COVERAGE and
          hashlib.sha256(refs).hexdigest()=='fd16035cb58fce07d272151723b32fa86b127408830f4704eb28c5825d06d819',
          'Research crosswalk drift')
    rows = list(csv.DictReader(raw.decode().splitlines()))
    index = {r['case']:r for r in rows}
    check(len(index)==len(rows)==1040, 'Missing case mapping')
    return index, json.loads(refs)


# Preserve the old projection for the indexed pages. Issued instructions use this later review.
CURRENT_MATRIX = '62fef61eff4fa70bd957cdc8633dde202ce52e01dae98ac96abbc9bd3ecf7b21'
CURRENT_LINKS = '60b313fcb59ec78e181b56a001cf8a6a307e977b7f22f3a4754b398ba4bdd5d6'
# The new source still does not measure the named output. Keep the reason from semantic/cases.csv.
HELD = {'W09-14','W31-09','W33-15','W34-10','W34-18','W34-20','W38-09','W49-18','W50-12','W52-08'}


def current_inputs():
    base = ROOT/'docs/reports/ops-planning-2027/research'
    raw = (base/'current.csv').read_bytes()
    refs = (base/'current-links.json').read_bytes()
    check(hashlib.sha256(raw).hexdigest()==CURRENT_MATRIX and hashlib.sha256(refs).hexdigest()==CURRENT_LINKS,
          'Refresh current PR 158 inputs')
    cases = list(csv.DictReader(raw.decode().splitlines()))
    index = {r['case']:r for r in cases}
    check(len(index)==len(cases)==1040 and sum(c['status']=='partial' for c in cases)==405,
          'Reconcile current selections')
    extra = (base/'candidates.json').read_bytes()
    check(hashlib.sha256(extra).hexdigest()=='7ec9be70ccfbdaf267812633922af95284da257e07dd7e0018a022c721064847','Recheck independent review candidates')
    return index,json.loads(refs) | {'candidates':json.loads(extra)}


def current_review(row, current, links, old, refs):
    """Select methods by case. Never promote a capability or its default repository wholesale."""
    key = row['requirement']
    case = current[key]
    for field in ('title','first_worker','last_worker','planning_pins','architecture'):
        check(case[field]==old[key][field], 'Reconcile changed '+field+' for '+key)
    if key in links['candidates']:
        item = links['candidates'][key]
        check(case['status']=='gap' and all(row[f]==item[f] for f in ('method','target','negative')),
              'Changed proposed benchmark '+key)
        source = ' '.join(f"{k} [{v['symbol']}]({v['source']}) · {v['license']} · {v['commercial']}."
                          for k,v in item['source'].items()) or 'Implementation still missing.'
        boundary = refs['boundaries'][case['architecture']]
        trial = (f"In the reviewed checkout run `python3 -B -m docs.engineering.research.trials.revalidate {item['trial']}`."
                 if item['trial'] else 'No registered experiment. Derive an independent fixture before reuse.')
        return dict(status='candidate', text=f"Compare {boundary['boundary']} · {boundary['api']}. "
                    f"{item['capability']} {' '.join(item['skills'])} · {source} {trial} "
                    "Require independent reproduction on the issued product, separate rights review and target hardware. "
                    "Unqualified proposal. Preserve the original control and rejection test.")
    partial = case['status']=='partial'
    check(case['missing_target_hardware']=='True' and (partial or key not in HELD), 'Check prerequisites '+key)
    source_ids = case['implementations'].split()
    methods = [items[key] for items in (links['modules'],links['supplemental']) if key in items]
    check(all(m['repository_id'] in source_ids for m in methods), 'Unbound method '+key)
    boundary = refs['boundaries'][case['architecture']]
    lines = [f"Compare `{boundary['boundary']}` · {boundary['api']}. {boundary['next']}"]
    for code in source_ids:
        value = links['sources'][code]
        method = next((m for m in methods if m['repository_id']==code),value)
        lines.append(f"{code} [{value['name']} · {method['symbol']}]({method['source']}) · "
                     f"{value['license']} · {value['commercial']}.")
        if method.get('method'):
            lines.append(method['method']+' '+method['limits'])
    skills = sorted({s for cap in case['capabilities'].split() for s in links['skills'][cap]})
    ids = ' '.join(x for x in (case['capabilities'],case['experiments'],case['prototypes'],*skills) if x)
    missing = ['target hardware']
    if not source_ids:
        missing.append('implementation')
    if not case['experiments']:
        missing.append('registered experiment')
    if 'EXP-0273' in case['experiments'].split():
        check(key in {'W01-10','W04-08'}, 'Recheck assembly transaction consumers')
        lines.append('Recheck EXP-0273 after the original mismatch on #224. '
                    'Compare every saved field after cold reopen. Compare the computed mate_references '
                    'separately on PUT and GET. Reject persisted views and a changed bore. Reproduce '
                    'docs/reports/ops-planning-2027/research/lineage.py and require specialist replay '
                    'on the issued revision before reuse. For a fixture without mates require an empty, '
                    'unverified report when supported and strict JSON type parity. No target-device evidence.')
    if key in HELD:
        return dict(status='held',text=lines[0]+' Do not use the proposed comparison for this claim. Require a new independent control and target-device evidence.')
    if key=='W37-11':
        check(case['capabilities']=='CAP-0022' and case['experiments']=='EXP-0251'
              and 'Inertia.mo' in methods[0]['source'], 'Recheck rotor input')
        lines.append('Retain the rejected thermal analogy only in history. Compare shaft work with kinetic energy at 3 s, '
                     'both 36 J. Reject zero inertia and energy units on torque. No Modelica execution is implied.')
    if case['rights_review'] or case['special_terms']:
        lines.append('Resolve terms before use for '+(case['rights_review']+' '+case['special_terms']).strip()+'.')
    if case['experiments']:
        lines.append(f"In the reviewed research checkout replay `python3 -B -m docs.engineering.research.trials.revalidate {case['experiments'].split()[0]}`.")
    return dict(status=case['status'],text=' '.join([case['architecture'],ids,
                'Outstanding '+', '.join(missing)+'.',*lines]))


def verify_current():
    data = read(LATEST_RESEARCH, INTERFACE+'EXPANDED_RESEARCH_MANIFEST.json',
                'a0c1acefb61f1b5141ecd5575832a416f6c3409f077e066bc090641bae5ba118')
    stats = read(LATEST_RESEARCH, INTERFACE+'coverage.json',
                 '0e6da2a7d586277d02c2545bedc5a0398c30798bf308db3ee5a71f01ea14b025')
    inputs = read(LATEST_RESEARCH, INTERFACE+'annual-inputs.json',stats['criteria_sha256'])
    extra = read(LATEST_RESEARCH,'docs/engineering/research/'+stats['comparisons'],stats['comparison_sha256'])
    matrix = subprocess.check_output(['git','show',LATEST_RESEARCH+':'+INTERFACE+'coverage.csv'],cwd=ROOT)
    check(data['annual_preview']==stats['annual']==inputs['annual']=='534e4340d0a28c7eef06442cd15be605967133e0'
          and inputs['architecture']==stats['architecture']==data['architecture_preview']==ARCH
          and hashlib.sha256(matrix).hexdigest()==stats['sha256']==CURRENT_MATRIX, 'Review latest research pins')
    _, links = current_inputs()
    check(inputs['boundaries']==coverage()[1]['boundaries'], 'Updated architecture owners')
    check({k:v for k,v in links.items() if k!='candidates'}==dict(sources=data['sources'],skills={k:v['skill_ids'] for k,v in data['capabilities'].items()},
                      modules=data['annual_modules'], supplemental=extra['cases']), 'Changed research modules')
    receipt = 'docs/reports/ops-engineering-intelligence/return.json'
    tested = read(LATEST_RESEARCH,receipt)['tested']
    check(tested=='741d32dc896a55ccba60fef42a09b7701f973100', 'Review research receipt')
    subprocess.run(['git','merge-base','--is-ancestor',tested,LATEST_RESEARCH],cwd=ROOT,check=True)
    check(subprocess.check_output(['git','diff','--name-only',tested,LATEST_RESEARCH],cwd=ROOT,
                                  text=True).splitlines()==[receipt], 'Research product changed after tests')


def attach(row, index, refs):
    case = index[row['requirement']]
    check(case['title']==row['title'] and case['planning_pins'].split()==row['pins'],
          'Research case or pins changed '+row['id'])
    for field, offset in (('first_worker', 1), ('last_worker', 10)):
        check(case[field]==f"{row['set']-row['phase']+offset}.{row['id'].split('.')[1]}",
              'Research assignment moved '+row['id'])
    boundary = refs['boundaries'][case['architecture']]
    items = case['capabilities'].split()
    sources = case['implementations'].split()
    experiments = case['experiments'].split()
    skills = sorted({k for cap in items for k in refs['skills'][cap]})
    # Preserve the upstream mapping for comparison, exclude the rejected use.
    if row['requirement']=='W37-11':
        items, sources, experiments, skills = [], [], [], []
    status = ' '.join(items+sources+experiments+skills)
    gaps = []
    if not sources:
        gaps.append('implementation')
    if not experiments:
        gaps.append('independent experiment')
    if case['missing_target_hardware']=='True':
        gaps.append('target hardware')
    row['coverage'] = (f"{case['architecture']} · {case['status']} in research · {status or 'no usable selection'}"
                       f" · outstanding {', '.join(gaps)}")
    if row['requirement']=='W37-11':
        row['coverage'] += ' · rejected thermal analogy, seek a rotor dynamics reference'
    lines = [f"Compare `{boundary['boundary']}` · {boundary['api']}. {boundary['next']}"]
    for key in sources:
        value = refs['sources'][key]
        lines.append(f"{key} [{value['name']} · {value['symbol']}]({value['source']}) · "
                     f"{value['license']} · {value['commercial']}.")
    if case['special_terms']:
        lines.append('Check additional terms for '+case['special_terms']+'.')
    control = {
        'W15-05':'EXP-0241 recovered root stress 16.67% low on a single element. Check the separate simply supported case at 600 N per support and 300 N·m peak. Refine before any stress claim.',
        'W15-06':'EXP-0241 requires a stress convergence test against bending theory. Check ±37.5 MPa and zero stress at the neutral axis in the pure moment case.',
        'W18-04':'Repeat EXP-0242 at the annual relative roughness 0.001. Independently check f=0.02217453594 and the Colebrook residual. Reject the smooth Blasius shortcut when roughness matters.',
        'W06-03':'Use EXP-0201 for the circular through bore. EXP-0243 supplies only a secondary slot comparison.',
        'W10-16':'Use EXP-0231 to sweep the relative phase through one tooth period. Reject projected interference even with the right ratio.',
        'W11-09':'Check the EXP-0108 shaft sign against EXP-0231 interference. Keep ratio and physical mesh acceptance separate.',
    }.get(row['requirement'])
    if row['week']==24 and 'EXP-0211' in experiments:
        lines.append('Use EXP-0211 for spatial discretization background only. Require an independent time-domain reference for transient behavior.')
    if control:
        lines.append(control)
    row['research'] = ' '.join(lines)


def verify_expansion():
    expanded = read(EXPANDED, INTERFACE+'EXPANDED_RESEARCH_MANIFEST.json',
                    '1afd572b0278f2ef09a19ba49e128b8d8b305188a0db8fb959e26b21bdace8da')
    inputs = read(EXPANDED, INTERFACE+'annual-inputs.json',
                  '38e009e307ac50f75109033a82d70817de767f61ffa98e4f9b80cc9f1ffebe1d')
    stats = read(EXPANDED, INTERFACE+'coverage.json',
                 'a2e885a545fd38d7413adda92de507d8d634a935c0c91da9d2d245a8e2daaf1e')
    raw = subprocess.check_output(['git','show',EXPANDED+':'+INTERFACE+'coverage.csv'], cwd=ROOT)
    check(expanded['annual_preview']==inputs['annual']==stats['annual']=='38058b2bacb742c168c82451e27aac60804d7cbd'
          and expanded['architecture_preview']==inputs['architecture']==stats['architecture']==ARCH,
          'Unreviewed expansion input')
    check(hashlib.sha256(raw).hexdigest()==stats['sha256']==COVERAGE, 'Changed mapping')
    check(coverage()[1]==projection(expanded,inputs), 'Stale specialist links')


def verify_reservations(coordination, records):
    check(coordination['activated'] is False, 'Unexpected migration activation')
    check(coordination['planner']=='38058b2bacb742c168c82451e27aac60804d7cbd'
          and coordination['research']==LIBRARY, 'Repair coordination changed')
    rows = coordination['reservations']
    check(len(rows)==len(RESERVED) and
          {r['slot']:(r['owner'],r['path']) for r in rows} ==
          {n:(owner, path) for n,(owner,path,_) in RESERVED.items()}, 'Repair ownership changed')
    for row in rows:
        check(row['references'] and set(row['references'])<=records.keys(), 'Unknown repair reference')


def verify_repair(study, frozen):
    manifest = read(REPAIR, REPAIR_FILE, '31445be7b9448821f9f94b070feca7cd59dd51c733b4ad12666309ac1e3adf93')
    check(manifest['base']==ARCH and manifest['testedProduct']==REPAIR_PRODUCT
          and manifest['suppliesEvidenceFor']==MANIFEST, 'Repair target drift')
    verify_reservations(manifest['coordination'], study['records'])
    for name, digest in frozen.items():
        read(REPAIR, MANIFEST.rsplit('/',1)[0]+'/'+name, digest)
    receipt = 'docs/reports/ops-core-repairs-2027/return.json'
    check(read(REPAIR, receipt)['tested']==REPAIR_TESTED, 'Unmatched candidate report')
    for before, after in ((ARCH, REPAIR_PRODUCT), (REPAIR_PRODUCT, REPAIR_TESTED), (REPAIR_TESTED, REPAIR)):
        subprocess.run(['git','merge-base','--is-ancestor',before,after],cwd=ROOT,check=True)
    files = subprocess.check_output(['git','diff','--name-only',REPAIR_PRODUCT,REPAIR],
                                    cwd=ROOT,text=True).splitlines()
    check(set(files)=={receipt, REPAIR_FILE, manifest['evidence']['observations'],
                       manifest['evidence']['replay']}, 'Product changed after repair tests')
    for group in manifest['confirmedRepairs']:
        for path in group['tests']:
            subprocess.run(['git','cat-file','-e',REPAIR_PRODUCT+':'+path],cwd=ROOT,check=True)


def candidates(doc,queue,matrix):
    proposed = {}
    for key,item in queue.items():
        if item['action']!='independent review':
            continue
        row = matrix[key]
        check(item['experiments']==row['experiments'] and item['implementations']==row['implementations']
              and row['planner_status']=='gap' and row['status']=='partial','Unbound candidate '+key)
        cap = row['capabilities']
        proposed[key] = dict(trial=item['experiments'],capability=cap,skills=doc['capabilities'][cap]['skill_ids'],
                             source={k:doc['sources'][k] for k in item['implementations'].split()},
                             method=item['requirement'],target=item['comparator'],negative=item['negative'])
    return proposed


def verify_supplement(frozen,study):
    """Verify owner evidence separately from the frozen historical plan projection."""
    for prior,rev,job,tested in (
            (LATEST_RESEARCH,RESEARCH_HEAD,'ops-engineering-intelligence','2d0070ea7299a4cf946064ca154c8d40cd21afd2'),
            (CURRENT,REPAIR_HEAD,'ops-core-repairs-2027','426df41e57e92c093038bfc5b48b4b804c68b216')):
        path = f'docs/reports/{job}/return.json'
        check(read(rev,path)['tested']==tested,'Changed test declaration '+job)
        for base,head in ((prior,tested),(tested,rev)):
            subprocess.run(['git','merge-base','--is-ancestor',base,head],cwd=ROOT,check=True)
        check(subprocess.check_output(['git','diff','--name-only',tested,rev],cwd=ROOT,
                                      text=True).splitlines()==[path],'Post-test changes '+job)
    for name,digest in frozen.items():
        read(REPAIR_HEAD,MANIFEST.rsplit('/',1)[0]+'/'+name,digest)
    repair = read(REPAIR_HEAD,REPAIR_FILE,'60251ed6fed6556db7188fc0fddf085b0f44c9fdd4071e9a28cee365ccf94227')
    verify_reservations(repair['coordination'],study['records'])
    mesh = repair['meshFollowUp']
    check(mesh['priorHead']==CURRENT and repair['base']==ARCH and repair['suppliesEvidenceFor']==MANIFEST
          and mesh['testedProduct']==repair['testedProduct']=='028f6e9a56e09f881c6d30779ce98f011f2200ac'
          and mesh['qualified'] is False and mesh['productionMigrationEnabled'] is False
          and mesh['integrationCandidate']['integrated'] is False,'Reconcile mesh follow-up')
    subprocess.run(['git','merge-base','--is-ancestor',mesh['testedProduct'],REPAIR_HEAD],cwd=ROOT,check=True)
    doc = read(RESEARCH_HEAD,INTERFACE+'EXPANDED_RESEARCH_MANIFEST.json',
               '515c49781724c8d7d1389897d7bd57a72ccbbbcf4406904c9044967bc373567d')
    stats = read(RESEARCH_HEAD,INTERFACE+'coverage.json',
                 'fee6fb47283262145f8cdbca213528337925f010f2375330d364ee079f19f2ae')
    inputs = read(RESEARCH_HEAD,INTERFACE+'annual-inputs.json',stats['criteria_sha256'])
    check(stats['annual']==doc['annual_preview']==inputs['annual']=='d396f27d51d3c5d6165ee61451f1bbeca435b36c'
          and stats['architecture']==doc['architecture_preview']==inputs['architecture']==ARCH
          and inputs['boundaries']==coverage()[1]['boundaries'],'Review changed engineering boundary')

    current,refs = current_inputs()
    latest = research_table(RESEARCH_HEAD,'coverage.csv',stats['sha256'])
    queue = research_table(RESEARCH_HEAD,'remaining.csv','e458c942fde2e2b0bac4b82172de0f1fd1e542118717338b088217e8121971cc')
    check(latest.keys()==current.keys() and set(queue)==HELD | {k for k,r in current.items() if r['status']=='gap'}
          and candidates(doc,queue,latest)==refs['candidates'],'Recheck the specialist queue')
    for key,row in latest.items():
        previous = current[key]
        check(all(row[k]==previous[k] for k in ('title','first_worker','last_worker','architecture','planning_pins')),
              'Changed specialist task '+key)
        if key in HELD:
            check(row['status']=='gap' and not row['experiments'] and not row['implementations'],
                  'Reassess withdrawn comparisons')
        elif key not in refs['candidates']:
            check(all(row[k]==v for k,v in previous.items()),'Changed source mapping '+key)
    if __package__:
        from . import annual
    else:
        import annual
    cases = {f'W{w:02}-{i:02}': value for w, (_,group) in annual.read_cases().items()
             for i,value in enumerate(group,1)}
    for key,item in queue.items():
        check(cases[key]==tuple(item[field] for field in ('title','requirement','comparator','negative')),
              'Incompatible engineering controls '+key)
    return doc, latest, queue


def research_table(pin,name,digest):
    raw = subprocess.check_output(['git','--no-replace-objects','show',pin+':'+INTERFACE+name],cwd=ROOT)
    check(hashlib.sha256(raw).hexdigest()==digest,'Recheck '+name)
    rows = list(csv.DictReader(raw.decode().splitlines()))
    indexed = {row['case']:row for row in rows}
    check(len(indexed)==len(rows),'Duplicate case in '+name)
    return indexed


# Six proposals remain separate from the issued worker selections. Each tuple binds
# a capability, a reviewed method, the original comparison, its tolerance and unit.
ADVISORY = {
    'W03-01': ('CAP-0007','SRC-1239',2,0,'families'),
    'W03-10': ('CAP-0006','SRC-1240',10,.01,'GPa'),
    'W03-16': ('CAP-0006','SRC-1241',18.87,.01,'g'),
    'W21-03': ('CAP-0012','SRC-1242',.43233,.0001,'1'),
    'W21-04': ('CAP-0012','SRC-1242',6,.001,'kW/K'),
    'W21-05': ('CAP-0012','SRC-1242',.54197,.001,'1'),
}


def advisory_return(key, row, source):
    _,code,target,tolerance,unit = ADVISORY[key]
    review = row['report']
    evidence = row['submission']['evidence']
    trial = evidence['benchmark']
    method = evidence['source']
    check(row['scope']=='advisory research only' and row['worker'] and row['reviewer']
          and row['worker']!=row['reviewer']
          and row['case']==review['case']==evidence['case']==key and row['version']==review['version']
          and review['decision']=='accept' and review['negative'] and review['rights'] and review['limits'],
          'Recheck advisory review '+key)
    if key.startswith('W21-'):
        check(method==code and review['independent_replay'] is True and review['negative_passed'] is True,
              'Recheck exchanger controls '+key)
    else:
        check(all(method[k]==v for k,v in source.items()),'Recheck source binding '+key)
    check(source['commercial']=='review' and source['maturity']=='R2' and source['license']
          and trial['unit']==review['unit']==unit and trial['observed']==review['observed']
          and type(review['observed']) in (int,float)
          and type(trial['observed']) in (int,float) and abs(trial['observed']-target)<=tolerance,
          'Recheck advisory control '+key)


def verify_advisory(doc, matrix, queue):
    """Check the newer #158 projection without changing published assignments or accepting evidence."""
    def git(*args):
        return subprocess.check_output(['git','--no-replace-objects',*args],cwd=ROOT,text=True).splitlines()

    control = 'ff73ca64526cb29b796ae9584efe8f7393f80638'
    folder = 'docs/reports/ops-engineering-intelligence/'
    tested = 'b647863577dbfd4ad7252cbcf1d482fa3d6958e5'
    receipt = read(RESEARCH_MERGE,folder+'return.json')
    check(git('show','-s','--format=%P',RESEARCH_SYNC)==[RESEARCH_HEAD+' '+control]
          and not git('diff','--name-only',RESEARCH_HEAD,RESEARCH_SYNC,'--','docs/engineering/research',folder)
          and receipt['base']==control and receipt['tested']==tested and receipt['status']=='working'
          and git('show','-s','--format=%P',RESEARCH_MERGE)==[tested]
          and set(git('diff','--name-only',tested,RESEARCH_MERGE))==
              {folder+f for f in ('CONTINUE.md','FINAL_REPORT.md','PROGRESS.md','INVENTORY.json','return.json')},
          'Reconcile research merge or post-test changes')
    git('merge-base','--is-ancestor',RESEARCH_SYNC,tested)
    latest = read(RESEARCH_MERGE,INTERFACE+'EXPANDED_RESEARCH_MANIFEST.json',
                  '449bea2df4ed1a97ece65b6e9932879ed1a88130338f1a822ffd9bfcf66237b0')
    stats = read(RESEARCH_MERGE,INTERFACE+'coverage.json',
                 '6583cfe26855391850e7328ada19a852b9a0478e9b1bda405eba248f6f919b7d')
    read(RESEARCH_MERGE,INTERFACE+'annual-inputs.json',stats['criteria_sha256'])
    sources = latest['sources']
    additions = {f'SRC-{i}':sources[f'SRC-{i}'] for i in range(1239,1244)}
    check(not additions.keys() & doc['sources'].keys()
          and latest==doc | {'sources':doc['sources'] | additions}
          and stats['annual']==doc['annual_preview'] and stats['architecture']==ARCH
          and stats['status']==dict(full=0,partial=413,gap=627),
          'Recheck specialist source or annual pins')
    proposed, remaining = matrix.copy(), queue.copy()
    for key,(cap,code,*_) in ADVISORY.items():
        check(matrix[key]['status']==matrix[key]['planner_status']=='gap'
              and matrix[key]['missing_target_hardware']==matrix[key]['missing_experiment']=='True'
              and queue[key]['action']=='investigate','Recheck original hold '+key)
        proposed[key] = matrix[key] | dict(capabilities=cap, implementations=code, rights_review=code,
                                           status='partial', missing_implementation='False')
        remaining[key] = queue[key] | dict(action='independent review', implementations=code)
        path = 'docs/engineering/research/knowledge/rehearsal/'+key+'.json'
        advisory_return(key,read(RESEARCH_MERGE,path),sources[code])
    check(research_table(RESEARCH_MERGE,'coverage.csv',stats['sha256'])==proposed
          and research_table(RESEARCH_MERGE,'remaining.csv',
                             '83dd8c99c1c51fa02fda064c55d7ac54f2a072901c8a51df99876ce1487d3e20')==remaining,
          'Reconcile changed tasks, controls, rights or holds')


def verify(live=False):
    try:
        if live:
            verify_heads(subprocess.check_output(['git','ls-remote','origin',
                         'refs/pull/157/head','refs/pull/158/head','refs/pull/160/head'],cwd=ROOT,text=True,timeout=40))
        study = read(STUDY, RESEARCH, 'f8ae28c01ab094465ca4ad21ff2e00b23902f5268c722b3290a2fd0cec23a7dc')
        directory = MANIFEST.rsplit('/', 1)[0]+'/'
        catalog = read(ARCH, directory+'capabilities.json',
                       '9cf6e1701cb51225c4db1e05f0415abef1af56ae1bfd80e10d881f55698b9cfb')
        # The research lead reviewed the earlier snapshot. Verify both sets of bytes.
        frozen = catalog['frozen']
        check(frozen['ARCHITECTURE_MANIFEST.json']==study['architecture_review']['sha256'],
              'Research did not review this manifest')
        for name, digest in frozen.items():
            read(REVIEWED, directory+name, digest)
        arch, requests, planning = (read(ARCH, directory+name, frozen[name])
                                    for name in ('ARCHITECTURE_MANIFEST.json','research.json','planning.json'))
        updated = read(LIBRARY, RESEARCH, '22e5cee604ac5357efc3d80e4301661d417a660b7ba67223c63df798c0e2f369')
        master = read(LIBRARY, MASTER, '829be4539eda9695e9e770d1a690734a46bf7ebf84cc862be2522c17a02edacc')
        verify_packets(master, study, updated)
        verify_repair(study, frozen)
        receipt = 'docs/reports/ops-core-repairs-2027/return.json'
        check(read(BOM_SNAPSHOT, receipt)['tested'] == BOM_TESTED, 'Recheck the latest BOM evidence')
        for before, after in ((REPAIR, BOM_TESTED), (BOM_TESTED, BOM_SNAPSHOT)):
            subprocess.run(['git','merge-base','--is-ancestor',before,after],cwd=ROOT,check=True)
        diff = subprocess.check_output(['git','diff','--name-only',BOM_TESTED,BOM_SNAPSHOT],cwd=ROOT,text=True)
        check(set(diff.splitlines()) == {receipt, 'cad_kernel/constraints.py',
                                          'tests/test_gear_sketch_integrity.py'}, 'Recheck post-test drift')
        for name, digest in frozen.items():
            read(CURRENT, directory+name, digest)
        updated = read(CURRENT, REPAIR_FILE, 'c8068d48fe31c010542c0aa85c11aad4f9670c949875f243b2572492f8af4ebe')
        check(updated['base']==ARCH and updated['testedProduct']==INTEGRITY_PRODUCT
              and updated['suppliesEvidenceFor']==MANIFEST and read(CURRENT,receipt)['tested']==INTEGRITY_TESTED,
              'Review new integrity controls')
        verify_reservations(updated['coordination'], study['records'])
        for before, after in ((BOM_SNAPSHOT, INTEGRITY_PRODUCT), (INTEGRITY_PRODUCT, INTEGRITY_TESTED),
                              (INTEGRITY_TESTED, CURRENT), (PREVIOUS_RESEARCH, LATEST_RESEARCH)):
            subprocess.run(['git','merge-base','--is-ancestor',before,after],cwd=ROOT,check=True)
        def changed(start):
            return set(subprocess.check_output(['git','diff','--name-only',start,CURRENT],
                                               cwd=ROOT,text=True).splitlines())
        check(changed(INTEGRITY_TESTED)=={receipt} and changed(INTEGRITY_PRODUCT)==
              {receipt, REPAIR_FILE, updated['evidence']['observations'], updated['evidence']['replay']},
              'Recheck changes after the integrity replay')
        verify_expansion()
        verify_current()
        verify_advisory(*verify_supplement(frozen,study))
        verify_inputs(arch, requests, planning, study)
        check_catalog(catalog, study, arch)
        for path in arch['owners'].values():
            subprocess.run(['git','cat-file','-e',ARCH+':'+path],cwd=ROOT,check=True)
            check((ROOT/path).is_file(), 'Review moved owner '+path)
    except (subprocess.SubprocessError, KeyError, TypeError, OSError) as exc:
        raise ValueError('Owner evidence unavailable. Fetch PRs 157, 158 and 160 and reconcile the pins.') from exc
    print(f'{ARCH}, {RESEARCH_MERGE} (six advisory additions since {RESEARCH_HEAD}) and {REPAIR_HEAD} match the reviewed inputs. Draft evidence only. Production migration remains held.')


def notes(n, week, gate):
    lines = []
    if week==1:
        lines.append('Follow the Chief Systems Architect’s '+MANIFEST+' at '+ARCH+
                     '. Reserve production edits for approved integration gates only. No independent schema, '
                     'codec, solver lifecycle or identity rules. Use fixtures and adapters until approval.')
    if gate and n in RESERVED:
        lines.append(f'Check {REPAIR_FILE} at {REPAIR} against tested product {REPAIR_PRODUCT}. '
                     'Credit existing fixes only after independent receiving-build replay. Preserve prior files, '
                     'recompute unverifiable results and restore all backups on any mismatch.')
        lines.append(f'Recheck {REPAIR_FILE} at {CURRENT} separately. Its return covers {INTEGRITY_TESTED}. '
                     'Run tests/core_engineering/run_integrity.sh. Preserve the previous assembly, worker and sketch counterexamples. '
                     'Replay tests/test_bom_integrity.py and tests/test_gear_sketch_integrity.py on the actual candidate.')
        owner, path, procedure = RESERVED[n]
        lines.append(f'Conditional production scope for {owner} · `{path}`. {procedure} '
                     'Verify the manifest, architecture review and explicit owner approval first. '
                     'Keep the original route active until parity and restore tests pass. On mismatch '
                     'disable the adapter, restore the untouched fixture and hold advancement.')
    if gate and n==68:
        lines.append('Check the architecture, research and repair heads with python3 -B scripts/plan.py --annual handoff-live. '
                     'Replay tests/core_engineering/run.sh and the separate native/run.sh diagnostic. Compare the three frozen inputs and capabilities.json. '
                     'Block shared integration on drift or failed replay. Keep ordinary planning open.')
    if gate and n==69:
        lines.append('Challenge the two isolated repair candidates for UI-01 and JOB-02. Require a '
                     '0.15 m placement with revisions 2/1 and typed invalid-volume rejection. '
                     'No production patch or second active writer is authorized.')
    if gate and n in (74,75,76,77):
        lines.append('Independently replay component IDs, affected results, solver cancellation and V1 '
                     'recovery together. Prove a rollback from a disposable copy. Keep activation with the owner.')
    if gate and week in (27, 29, 36, 44, 50):
        lines.append('Recheck PR 160 repair evidence against the receiving product. '
                     'Keep CORE-03 automated edits disabled. Measure PERF-01 on representative save and mesh updates. '
                     'Preserve telemetry event time, reject misbound batches and require separate hardware approval.')
    if week in (27,40):
        lines.append('Before AI or manufacturing consumes results require UI-02/03, NAT-06 and '
                     'JOB-01/02 corrections. Reject missing material, kind-only BOMs and unverified values.')
    if week==36:
        lines.append('Gate telemetry on NAT-04a/b/c. Compare late samples by event time, preserve '
                     'two points through interchange and reject a stream reused on a replacement asset.')
    if week in EVIDENCE:
        lines.append('Consult '+', '.join(EVIDENCE[week])+' in '+RESEARCH+' at '+STUDY+
                     ' where applicable. These controls do not establish production qualification.')
    return '\n\n'.join(lines)
