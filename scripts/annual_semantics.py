"""Outcome checks on the existing 2027 work orders. No production contracts live here."""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import csv
import json
import re

# Jaccard candidates at >=0.30 across 540,280 pairs of case bodies, ignoring
# numbers and titles. Only material reuse of prior artifacts adds an input.
# Same-week comparisons use the named control as an analytical example.
OVERLAP = {
    ('W09-08','W33-01'): (True, 'Generalize the fit interval to signed stack bounds. Test all four endpoints and a zero crossing.'),
    ('W09-08','W41-02'): (True, 'Qualify the reverse class with a 2–15 µm interference control. Keep transition fits distinct.'),
    ('W33-01','W41-02'): (True, 'Consume interval extrema. Implement the fit verdict and flag a clearance-to-interference transition on moving just the lower bore limit.'),
    ('W09-10','W46-09'): (True, 'Use the equilibrium calculation on a moving carriage. At 125 mm on this span require −25 N on the left and detect lift-off for a unilateral guide.'),
    ('W10-02','W10-07'): (False, 'Derive the variable center-distance angle from two base circles. At 60 mm require zero working angle. A single flank point cannot establish the pair angle.'),
    ('W16-11','W38-10'): (True, 'Accumulate the existing wear law over distance blocks. Split at a hardness change halfway to 2 GPa and recover 75 mm³ total. Preserve per-serial history.'),
    ('W25-12','W49-07'): (True, 'Use the archived diagonal example as a control. Add a rotated test with M=I and stiffness [[6.5,−2.5],[−2.5,6.5]]. Check both ±45° mode lines and frequencies 2 and 3 rad/s.'),
    ('W34-04','W37-12'): (False, 'Verify a state update over time. Fuse a second independent reading of 13 with variance 1 and recover mean 13, variance 3/7. Spatial conditioning is a separate calculation.'),
    ('W10-13','W49-05'): (True, 'Use the integrated train as subject. Break one intermediate connection, then insert one external idler and recover −100 rpm at the original ideal torque magnitude.'),
    ('W15-03','W23-09'): (True, 'Drive the bar from a separate temperature field. Compare two equal length halves heated by 20 and 60 K against uniform 40 K under the same total restraint.'),
    ('W11-17','W33-02'): (True, 'Check variance allocation using the existing stack. The two contributors explain 36% and 64%. Reject the independent prediction for a shared dimension.'),
    ('W17-14','W25-12'): (False, 'Recover orthogonality of both undamped shapes and the one-mode projection error for a load along the omitted mode. Damping fit is outside the reduction.'),
    ('W33-11','W33-12'): (False, 'Recover a unit second-order interaction for the product. Use the additive example as a zero interaction control.'),
    ('W08-18','W41-13'): (True, 'Compare measured center and design in separately registered frames. Offset the inspection origin by 1 mm, re-register and preserve 0.10 mm. At x=0.05 and y=0.04 mm require failure.'),
}

# Left and right roles act on frozen upstream evidence. No simultaneous
# worker has to wait for, or write to, the other worker's branch.
DUTIES = {
    3: (('Input transformation', 'Build the changed input from the two approved examples. Map source fields and retain the unchanged control.',
         'Reconstruct both inputs from the saved change. Account for each altered field and confirm unchanged controls.'),
        ('Boundary validation', 'Implement the receiving check against both accepted examples. Withhold one required field, then restore it.',
         'Locate the missing field at the consumer. No plausible default may count as an observed value.')),
    4: (('Application path', 'Expose the intervention through the normal caller with a reversible preview. Use its recorded operation as the replay input.',
         'Compare committed and direct results, then cancel a second intervention. Require no persistent difference after cancellation.'),
        ('Decision path', 'Expose the effect in the existing workbench or command output. Link the affected decision to its source and show when the trial fails.',
         'Recover the decisive value from a recorded operator action and match it against the independent reference.')),
    5: (('Change propagation', 'Trace the changed input through the actual dependencies. Correct stale reuse and retain unaffected outputs.',
         'List changed and unchanged consumers. Compare a fresh evaluation and require zero stale values marked current.'),
        ('Invariant enforcement', 'Enforce the relationship at the consumption point. Introduce one inconsistent pair of individually plausible results.',
         'Demonstrate that both local checks alone miss the inconsistency. Identify the violated relationship or missing premise.')),
    6: (('Diagnostic localization', 'Build a trace from the first differing intermediate to the reported outcome. Locate the responsible input on the receiving build.',
         'Inject one known discrepancy. Identify the first affected term and reproduce the downstream difference.'),
        ('Counterfactual explanation', 'Expose the smallest explanatory comparison in the result inspector or report. Keep the original and corrected interpretations visible.',
         'From only the explanation, reconstruct the decision before and after correcting the input. Verify the remaining uncertainty.')),
    7: (('Boundary experiment', 'Build a repeatable study across the relevant limit. Use below, at and above, or enumerate legal discrete transitions.',
         'Log every transition including refusals. Independently bound the crossing or give the complete discrete decision table.'),
        ('Representation invariance', 'Construct an equivalent representation using a second unit, frame, ordering or lossless encoding appropriate to the input.',
         'Reconcile observations after inverse conversion. Show one deliberately lossy conversion is detected.')),
    8: (('Repeated execution', 'Exercise the existing batch or replay path with the control, changed and invalid cases interleaved. Remove a measured redundant operation or isolate its cost in a regression.',
         'Compare serial and mixed execution by case identity. Charge failed items and show operation counts, peak memory and residuals.'),
        ('Isolation under load', 'Implement a bounded mixed-case stress test with a second project or independent run. Reverse execution order and check for shared mutable state.',
         'Recover each result under both schedules. Attribute any divergence and verify no cross-run leakage at the declared resource limit.')),
    9: (('Fault containment', 'Interrupt the operation after its first observable change. Isolate partial output and implement refusal or a recoverable rollback at that boundary.',
         'Prove the previous valid state remains reachable, identify the failed dependency and reject an obsolete late completion.'),
        ('Corrected replay', 'Repair the failed input on an isolated copy. Recompute only affected observations and preserve the failed evidence.',
         'Compare repair with a fresh valid run. Repeat recovery and require no duplicate effects or rewritten history.')),
    10: (('Blind reproduction', 'Independently reconstruct the combined trial from the engineering inputs. Seal predictions for one withheld variation before opening the observed results.',
          'Attach the dated prediction and comparison on the receiving build, including every failed bound.'),
         ('Independent falsification', 'Challenge the combined decision on a clean profile. Choose a new counterexample close to the supported boundary and record the expected refusal or limit first.',
          'Show the supported control and the new challenge diverge for the predicted reason. Record any unsupported claim.')),
}

SAFETY = {
    'record': 'Deny an unauthorized write to the fixture copy. Verify no project or history change.',
    'solid': 'Reject an over-budget geometry input before allocation. Keep the original project readable.',
    'assembly': 'Refuse a reference outside the authorized assembly. Use simulated motion only.',
    'solver': 'Cap a local synthetic workload and reject incomplete results. Keep remote solvers and physical output disabled.',
    'signal': 'Use synthetic channels. Exclude private identifiers and raw telemetry from public diagnostics.',
    'intelligence': 'Use a local deterministic double. Deny unapproved inference, training, tool execution and persistence.',
    'production': 'Verify the preview emits no machine commands. Keep devices and production dispatch disconnected.',
    'scene': 'Use synthetic traces and deny device access. Bound untrusted resources and test the safe fallback.',
    'delivery': 'Use a disposable profile with reviewed inputs. Reject an untrusted artifact before loading or executing it.',
}


def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)


def interactions(text):
    result, seen = {}, set()
    for line in text.splitlines():
        if line.startswith('@'):
            w = len(result) + 1
            ensure(line == f'@{w:02}', 'Missing or reordered trial week')
            result[w] = {}
            continue
        pair, trial = line.split('|')
        a, b = map(int, pair.split())
        words = tuple(re.findall('[a-z]+', trial.casefold()))
        ensure(len(words) >= 10 and words not in seen, f'Duplicate or thin trial {trial}')
        seen.add(words)
        for side, (i, peer) in enumerate(((a, b), (b, a))):
            ensure(result and i not in result[w] and 1 <= i <= 20, f'Invalid pairing {pair}')
            result[w][i] = (peer, side, trial)
    ensure(len(result)==52 and all(len(v)==20 for v in result.values()), 'Missing interaction')
    return result


def similarities(weeks):
    postings, size = defaultdict(list), {}
    for w, (_, rows) in weeks.items():
        for i, (_, *parts) in enumerate(rows, 1):
            key = f'W{w:02}-{i:02}'
            tokens = set(re.findall('[a-z]{3,}', ' '.join(parts).casefold()))
            for other, count in Counter(k for t in tokens for k in postings[t]).items():
                union = len(tokens) + size[other] - count
                if 10*count >= 3*union:
                    yield other, key
            size[key] = len(tokens)
            for token in tokens:
                postings[token].append(key)


def enrich(row, pair, cases, accepted):
    peer, side, trial = pair
    phase, key = row['phase'], row['requirement']
    row.update(peer=peer, side=side, trial_case=trial)
    # Keep the reviewed source projection available. The issuing brief replaces
    # only the generic track sentence. Explicit overrides and added checks survive.
    row['track_action'] = '' if row['custom'] else row['action']
    method = row['method']
    if phase == 1:
        row['action'] += f' Implement the baseline case · {method}.'
        for (other, this), (reuse, delta) in OVERLAP.items():
            if key == this:
                row['action'] += f' Compare {other}. {delta}'
                if reuse:
                    row['inputs'].append(accepted[other])
        row['witness'] = 'Capture the original gap and the first changed intermediate. Reconcile it with the proof value through the named caller.'
    elif phase == 2:
        row['action'] += f' Make the independent check distinguish this challenge · {row["negative"]}.'
        row['witness'] = 'Show that the oracle catches one deliberately wrong but plausible result and accepts the published control without calling the implementation.'
    else:
        role, operation, witness = DUTIES[phase][side]
        row['inputs'].append(f'{row["set"]-1}.{peer:03}')
        # The six previously reviewed overrides supersede generic track procedures.
        if not row['custom']:
            row['role'] = role
        row['action'] = (f'{operation} Pair with {cases[peer-1][0]} using read-only {row["inputs"][-1]}. '
                         f"{trial} {row['action']}")
        row['witness'] = witness
    row.pop('custom', None)


def identity(registry, baseline):
    rows = [[r[k] for k in baseline['identity_fields']] for r in registry]
    encoded = json.dumps(rows, separators=(',', ':'), ensure_ascii=False).encode()
    ensure(sha256(encoded).hexdigest() == baseline['identity_sha256'], 'Annual identity changed')


def audit(groups, weeks):
    ensure(set(similarities(weeks)) == set(OVERLAP), 'Recheck near-duplicate case decisions')
    actions, protocols, references = Counter(), set(), set()
    for group in groups:
        if group[-1]['phase']==11:
            continue
        for r in group[:-1]:
            p, i = r['phase'], int(r['id'].split('.')[1])
            mate = group[r['peer']-1]
            ensure((mate['peer'], mate['side'], mate['trial_case']) ==
                   (i, 1-r['side'], r['trial_case']), 'Mismatched trial')
            if p>=3:
                ensure(r['trial_case'] in r['action'] and r['witness']==DUTIES[p][r['side']][2],
                       f'Missing stage evidence {r["id"]}')
                references.add((r['week'], r['trial_case']))
            ensure(r['witness'] and r['negative'] and r['target'], 'Incomplete worker')
            # Titles, task numbers and values alone cannot separate two instructions.
            words = tuple(re.findall('[a-z]{3,}', r['action'].casefold()))
            actions[words] += 1
            protocols.add((p, r['role'], r['witness']))
    ensure(len(references)==520 and sum(actions.values())==10400, 'Incomplete trial coverage')
    ensure(max(actions.values())==1, 'Repeated engineering action after number normalization')
    return dict(core=sum(actions.values()), paired_trials=len(references),
                reviewed_near_pairs=len(OVERLAP), distinct_normalized_actions=len(actions),
                role_and_witness_patterns=len(protocols),
                dependencies=sum(len(r['inputs']) for g in groups for r in g),
                qualification=qualify(groups))


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/reports/ops-planning-2027/semantic'

# A specialist, a directly observable result and a genuinely independent
# construction for each procedure. The routing decisions live in cases.csv.
PROCEDURES = {
    'record': ('record', 'object identities and changed fields', 'reconstruct the expected snapshots from the original field values and edits on paper'),
    'units': ('record', 'source notation, dimension and normalized value', 'convert by explicit scale factors and check round-trip precision without the parser'),
    'evidence': ('delivery', 'claim, origin and supporting revision', 'assemble a ledger directly from the original evidence and trace each claim backward'),
    'graph': ('record', 'reachable identities and directed edges', 'enumerate paths on a drawn graph and distinguish repeated edges from repeated nodes'),
    'access': ('delivery', 'the permitted effect and its authority', 'tabulate allowed effects by principal, object and revision, including an unknown grant'),
    'event': ('record', 'ordered transitions and final state', 'step through a timeline by hand and bracket the first event that changes the decision'),
    'budget': ('delivery', 'resource use per completed and rejected operation', 'reconstruct totals from the raw counters, including setup and failed attempts'),
    'exchange': ('record', 'retained meaning and explicit losses', 'decode a minimal fixture with an independent reader and compare each original field'),
    'package': ('delivery', 'installed or archived members and their versions', 'inventory the actual bytes on a fresh copy against an independently supplied manifest'),
    'shape': ('solid', 'construction references and measured geometry', 'construct a section or analytic invariant from dimensions without using the displayed mesh'),
    'frame': ('scene', 'the mapped witness and frame convention', 'map basis vectors and a known point by hand and check the inverse in the original frame'),
    'dof': ('assembly', 'permitted motion and the constrained coordinates', 'count independent constraints and work a limiting configuration without the solver'),
    'drawing': ('production', 'the displayed annotation or edge in drawing coordinates', 'project the design witness onto the sheet independently and undo its scale'),
    'number': ('solver', 'the calculated quantity and its valid range', 'evaluate the governing relation term by term at higher precision with explicit units'),
    'balance': ('solver', 'signed contributions and balance residual', 'draw the system boundary and sum all independently calculated terms with their signs'),
    'limits': ('solver', 'margin, limiting premise and verdict', 'evaluate both sides of each active inequality including equality and unknown input'),
    'numeric': ('solver', 'intermediate terms, residual and solution error', 'solve a reduced instance analytically or by an independent high precision method'),
    'mesh': ('solver', 'the relevant cells, boundaries and field witnesses', 'enumerate a small reference grid and check connectivity or integrated quantities before refinement'),
    'time': ('solver', 'state at a specified instant and its initial conditions', 'derive the reference trajectory or step recurrence independently and compare at identical times'),
    'stats': ('solver', 'the estimate, sample population and assumptions', 'expand a finite example into individual contributions and recompute with the declared denominator'),
    'search': ('solver', 'eligible alternatives and the selection rule', 'exhaust a small candidate space or derive the bounded optimum, retaining rejected alternatives'),
    'signal': ('signal', 'the relevant samples and their time base', 'index the trace by hand and derive the expected response including gaps and window edges'),
    'rule': ('record', 'the chosen decision and its controlling inputs', 'build an independent decision table including an absent premise and an ambiguous one'),
}

# Phase 3 onward has two noninterchangeable outputs for the same experiment.
# The existing two-sided DUTIES describe the full operation and replay proof.
DELIVERABLES = {
    1: ('Implement the first missing behavior and expose',),
    2: ('Make the independent check detect a plausible error in',),
    3: ('Supply the changed input projection for', 'Reject an incomplete consumer input before deriving'),
    4: ('Let the operator preview and cancel a change to', 'Show the effect of the change on'),
    5: ('Invalidate only downstream uses of', 'Prevent a locally valid pair from contradicting'),
    6: ('Trace the first wrong intermediate affecting', 'Show how the corrected premise changes'),
    7: ('Locate the first boundary where the decision changes for', 'Verify a lossless representation change preserves'),
    8: ('Expose redundant work in repeated evaluation of', 'Prevent cross-project contamination of'),
    9: ('Protect the last valid state on interruption while producing', 'Recover without duplicate effects after correcting'),
    10: ('Independently predict the withheld variation of', 'Try to falsify a claim at the supported limit of'),
}

GATE_PROOFS = (
    'Show the operator which baseline behaviors now reach the real caller and reject a disconnected implementation.',
    'Mutate one plausible output in isolation and confirm the independent reference fails before trusting the dashboard.',
    'Bind every producer and consumer to the same input pair and refuse a swapped revision.',
    'Replay preview, cancel and commit in the workbench. Compare the visible decision to the accepted state.',
    'Edit a shared input once and compare every affected and unaffected consumer to a cold rebuild.',
    'Start at the operator diagnostic and trace one injected fault back to the same first wrong intermediate.',
    'Replay both sides of a decision boundary in equivalent representations and reconcile each disagreement.',
    'Compare serial and interleaved runs on identical inputs. Expose any cross-project result or missing resource cost.',
    'Interrupt the combined operation, reopen, repair and repeat. Require a single recovered effect per item.',
    'Reconcile sealed predictions and falsification attempts with the same frozen candidate. Exclude prior authors.',
    'Bind build identity, engineering replay, rights and installed rollback to one candidate. Missing device evidence blocks the gate.',
)

# These are adjacent regression controls already in the repository. The named
# future fixture and application replay remain mandatory and separate.
REGRESSIONS = (
    'cad_document_persistence', 'thread_section', 'traceable_materials', 'install_desktop_linux',
    'sketch_plate_013', 'plate_extrusion', 'cad_plate_hole', 'metrology_oracle',
    'part_contract', 'plan04_solvers', 'contact_classification', 'mjcf_scene', 'plan04_solvers',
    'plan04_solvers', 'plan04_solvers', 'traceable_materials', 'plan04_solvers', 'plan04_solvers',
    'plan04_solvers', 'group05_cfd', 'plan04_solvers', 'plan04_solvers', 'plan04_contracts',
    'plan04_solvers', 'plan04_jobs', 'plan04_solvers', 'group13_kg', 'design_workflow',
    'design_workflow', 'quality_gate', 'colab_finetune_config', 'group07_optimization',
    'plan04_contracts', 'plan04_contracts', 'plan04_solvers', 'group09_iot', 'plan04_solvers',
    'result_validity', 'result_validity', 'cad_drawing_9001', 'metrology_oracle',
    'group11_manufacturing', 'plan04_jobs', 'usd_scene', 'usd_scene',
    'plan04_solvers', 'plan04_solvers', 'plan04_jobs', 'result_validity',
    'install_desktop_linux', 'package_runtime_manifest', 'install_desktop_linux',
)


@lru_cache
def decisions():
    source = REPORT/'cases.csv'
    ensure(sha256(source.read_bytes()).hexdigest() == '17ab5438435790fecd64d536c9ac1b15ad50cd76981e130fe3dbe7d8c8daa546',
           'Review changed applicability, quarantines and reuse decisions')
    with source.open(encoding='utf-8', newline='') as src:
        rows = list(csv.DictReader(src))
    by_case = {r['case']: r for r in rows}
    ensure(len(rows) == len(by_case) == 1040, 'Missing or duplicate semantic decision')
    return by_case


def decision(row):
    key = row['requirement']
    d = decisions().get(key)
    ensure(d and d['title'] == row['title'] and d['procedure'] in PROCEDURES, f'Review procedure for {key}')
    ensure(not d['comparison_pin'] or d['comparison_pin'] in row['pins'], f'Unpinned comparison for {key}')
    return d


def regression(r):
    if r['phase'] == 11:
        return 'scripts/test_workshop_identity.py'
    name = 'test_' + REGRESSIONS[r['week']-1] + '.py'
    service = name.startswith(('test_group', 'test_plan04', 'test_colab', 'test_design_workflow', 'test_quality_gate'))
    return ('ai_service/tests/' if service else 'tests/') + name


def reuse(r):
    if r['phase'] == 11:
        return 'Compare U003 for packaging, U084 for inventory and U089 for artifact transport only. Require separate application evidence.'
    d = decision(r)
    pin = d['comparison_pin']
    lead = (f'Inspect {pin} only for its named operation using the same inputs. Document any difference in assumptions.'
            if pin else 'No direct weekly pin selected. Reconstruct the fixture independently from its stated premises.')
    return lead + ' Other listed pins are background only. Neither a weekly anchor nor an adapter is an independent oracle.'


def instruction(r):
    """Issued action, including the same corrections in the combined replay."""
    action = r['action']
    p = r['phase']
    if p == 11:
        return action
    d = decision(r)
    _, observable, oracle = PROCEDURES[d['procedure']]
    side = r['side'] if p >= 3 else 0
    work = f"{DELIVERABLES[p][side]} {observable} for {r['title']}."
    if p in (1, 2, 10):
        work += f' For an independent reference, {oracle}.'
    generic = r['track_action']
    if generic:
        ensure(action.count(generic) == 1, f"Review changed procedure {r['id']}")
        action = action.replace(generic, work)
    else:
        action = work + ' ' + action
    if d['prior_control']:
        action += (f" Compare the {d['prior_control']} control on the receiving build. Use one shared implementation. "
                   f"Additional proof for this case across all stages — {d['additional_proof']}")
    if p >= 3 and r['requirement'] in ('W37-11', 'W37-12'):
        action += (' Keep the linear speed control separate. In the joint test use 12 rad/s prior and 14 rad/s observation. '
                   'With variances in (rad/s)², hold the prior variance at 3. Raising observation variance from 1 to 9 '
                   'must move the posterior from 13.5 to 12.5 rad/s.')
    if d['quarantine']:
        action += f" Quarantine the upstream research selection. {d['quarantine']} Treat any linked upstream matches as rejected for this claim."
    return action


def review(r):
    """Verification and limits for every worker, release reviewer and integrator."""
    p = r['phase']
    gate = 'B.' in r['id']
    test = regression(r)
    env = 'PYTHONPATH=ai_service ' if test.startswith('ai_service/') else ''
    command = (f'{env}python3 -B -m pytest -q {test}' if p != 11
               else 'python3 -B -m unittest scripts.test_workshop_identity')
    if gate:
        outcome = GATE_PROOFS[p-1]
        if p == 11:
            outcome += ' Require the authorized laptop return, including failed checks, before combining the four reviews.'
    elif p == 11:
        outcome = f"Publish the {r['title']} verdict against the immutable candidate from {r['inputs'][0]}."
    else:
        d = decision(r)
        skill, _, _ = PROCEDURES[d['procedure']]
        outcome = (f"Have an independent forge-{skill} specialist check the {r['title']} result with "
                   f"`.agents/skills/forge-{skill}/SKILL.md`. Apply only the controls for this procedure.")
        if d['quarantine'] or 'no usable selection' in r['coverage']:
            outcome += ' No qualified reference supplied by the crosswalk. Require an independently reproduced control before claiming accuracy.'
        if r['week'] in (27, 28, 29, 30, 31, 34):
            outcome += ' Use deterministic local examples. Block model claims without authorized weights, data rights and held-out observations.'
        if r['week'] in (4, 13, 26, 39, 45, 49, 50, 51, 52):
            outcome += ' Cloud runs cover only their observed host. Require an identified artifact for installed claims and reserve device evidence for an authorized device run.'
    return (f"{outcome} From the product root run `{command}` as an adjacent regression. "
            "Also replay this exact case and adverse control through the application. Record the first divergence and expanded test command. "
            "If a prerequisite or test is unavailable, hold that claim, preserve the last good revision and route the reproducer to the same ID. "
            f"The {r['hours']} h estimate is for planning. Record overruns and remaining checks without reducing acceptance.")


def qualify(groups):
    """Check the reviewed engineering decisions against every expanded order.

    A fingerprint invalidates this pass when the engineering question changes.
    It is not a substitute for the actual applicability or equivalence decisions.
    """
    controls, counts, procedures = {}, Counter(), Counter()
    seen, tests, skills = set(), set(), set()
    for group in groups:
        workers, gate = group[:-1], group[-1]
        ensure(gate['inputs'] == [r['id'] for r in workers], 'Incomplete receiving evidence')
        for row in group:
            key, p = row['id'], row['phase']
            ensure(key not in seen and row['inputs'] and row['scope'] and row['hours'] > 0, 'Missing work or duplicate ID')
            seen.add(key)
            tests.add(regression(row))
            ensure(review(row), 'Missing review '+key)
            if row is gate:
                ensure(len(workers) == (4 if p == 11 else 20), 'Wrong integration width')
                counts['integration'] += 1
                continue
            ensure(row['witness'] and row['target'] and row['negative'] and reuse(row), 'Incomplete proof '+key)
            if p >= 10:
                ensure(row['scope'] == ['docs/reports/'+key], 'Independent review may not change product '+key)
            if p == 11:
                ensure(len(row['inputs']) == 1 and row['inputs'][0] == workers[0]['inputs'][0], 'Mixed candidates')
                counts['milestone'] += 1
                continue
            case, d = row['requirement'], decision(row)
            skill, observable, _ = PROCEDURES[d['procedure']]
            skills.add(skill)
            control = [row[k] for k in ('title','method','target','negative','trial_case')]
            action = instruction(row)
            ensure(observable in action and DELIVERABLES[p][row['side'] if p >= 3 else 0] in action,
                   'Unspecified output '+key)
            if p == 1:
                prior, delta = d['prior_control'], d['additional_proof']
                if prior or delta:
                    ensure(prior in controls and delta and delta in action, 'Missing distinction '+case)
                    counts['additional_reuse_controls'] += 1
                controls[case] = control
                procedures[d['procedure']] += 1
                counts['selected_weekly_pins'] += bool(d['comparison_pin'])
            ensure(controls.get(case) == control, 'Changed case premise '+key)
            ensure('target hardware' in row['coverage'], 'Reassess hardware prerequisites '+key)
            if d['quarantine']:
                ensure('partial in research' in row['coverage'] and d['quarantine'] in action, 'Unsupported lead '+key)
                counts['quarantined'] += 1
            elif 'no usable selection' in row['coverage']:
                counts['source_gap'] += 1
            else:
                ensure('partial in research' in row['coverage'], 'Recheck upstream status '+key)
                counts['advisory'] += 1
            counts['independent_replay' if p == 10 else 'implementation_or_test'] += 1
    ensure(set(controls) == set(decisions()) and set(procedures) == set(PROCEDURES), 'Missing procedure coverage')
    digest = sha256(json.dumps(controls, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    ensure(digest == '648e0c4b69046bb8f6611f111aed29be5522865da2a879fb4bc0c75a77e53ae5',
           'Reassess changed case premises, bounds, adverse controls or paired trials')
    ensure(all((ROOT/test).is_file() for test in tests), 'Missing regression command target')
    ensure(all((ROOT/f'.agents/skills/forge-{skill}/SKILL.md').is_file() for skill in skills), 'Missing specialist')
    ensure(len(seen) == 10980, 'Incomplete qualification')
    return dict(counts, expanded=len(seen), procedures=len(procedures), regression_files=len(tests))
