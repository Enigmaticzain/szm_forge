"""Read the architect's and research lead's pinned documents. Never activate a migration."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASELINE = 'd460619d3b59452c34334a6e7846a3cb313b80fb'
ARCH = '0b025df5bba1f5231579585f610ba5debab4b39b'
REVIEWED = '5b1077eeb10ca4385c1cf630a44eaeeea0795696'
STUDY = 'fb6b8b3a165a2a48c326599202d5428560fbf345'
LIBRARY = '21107cdfdc828a4e18b827585cb2d56a4f19cf17'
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
         'Require pose for world tensors. Refuse null volume at publication and read (JOB-02).'),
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
    for number, pin in ((157, ARCH), (158, LIBRARY)):
        check(heads.get(f'refs/pull/{number}/head') == pin,
              f'PR {number} unavailable or changed. Review new evidence before migrating.')


def read(pin, path, digest=None):
    raw = subprocess.check_output(['git','show',pin+':'+path],cwd=ROOT)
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


def verify(live=False):
    try:
        if live:
            verify_heads(subprocess.check_output(['git','ls-remote','origin',
                         'refs/pull/157/head','refs/pull/158/head'],cwd=ROOT,text=True,timeout=40))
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
        verify_inputs(arch, requests, planning, study)
        check_catalog(catalog, study, arch)
        for path in arch['owners'].values():
            subprocess.run(['git','cat-file','-e',ARCH+':'+path],cwd=ROOT,check=True)
            check((ROOT/path).is_file(), 'Review moved owner '+path)
    except (subprocess.SubprocessError, KeyError, TypeError, OSError) as exc:
        raise ValueError('Owner evidence unavailable. Fetch PRs 157 and 158 and reconcile the pins.') from exc
    print(f'{ARCH} and {LIBRARY} match the reviewed inputs. Prototype only. Production migration remains held.')


def notes(n, week, gate):
    lines = []
    if week==1:
        lines.append('Follow the Chief Systems Architect’s '+MANIFEST+' at '+ARCH+
                     '. Reserve production edits for approved integration gates only. No independent schema, '
                     'codec, solver lifecycle or identity rules. Use fixtures and adapters until approval.')
    if gate and n in RESERVED:
        owner, path, procedure = RESERVED[n]
        lines.append(f'Conditional production scope for {owner} · `{path}`. {procedure} '
                     'Verify the manifest, architecture review and explicit owner approval first. '
                     'Keep the original route active until parity and restore tests pass. On mismatch '
                     'disable the adapter, restore the untouched fixture and hold advancement.')
    if gate and n==68:
        lines.append('Check both PR heads with python3 -B scripts/plan.py --annual handoff-live. '
                     'Replay tests/core_engineering/run.sh and the separate native/run.sh diagnostic. Compare the three frozen inputs and capabilities.json. '
                     'Block shared integration on drift or failed replay. Keep ordinary planning open.')
    if gate and n==69:
        lines.append('Challenge the two isolated repair candidates for UI-01 and JOB-02. Require a '
                     '0.15 m placement with revisions 2/1 and typed invalid-volume rejection. '
                     'No production patch or second active writer is authorized.')
    if gate and n in (74,75,76,77):
        lines.append('Independently replay component IDs, affected results, solver cancellation and V1 '
                     'recovery together. Prove a rollback from a disposable copy. Keep activation with the owner.')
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
