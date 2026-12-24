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
    for number, pin in ((157, ARCH), (158, STUDY)):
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
        verify_inputs(arch, requests, planning, study)
        check_catalog(catalog, study, arch)
        for path in arch['owners'].values():
            subprocess.run(['git','cat-file','-e',ARCH+':'+path],cwd=ROOT,check=True)
            check((ROOT/path).is_file(), 'Review moved owner '+path)
    except (subprocess.SubprocessError, KeyError, TypeError, OSError) as exc:
        raise ValueError('Owner evidence unavailable. Fetch PRs 157 and 158 and reconcile the pins.') from exc
    print(f'{ARCH} and {STUDY} match the reviewed inputs. Prototype only. Production migration remains held.')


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
