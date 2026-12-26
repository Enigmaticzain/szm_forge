"""Outcome checks on the existing 2027 work orders. No production contracts live here."""
from collections import Counter, defaultdict
from hashlib import sha256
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
                dependencies=sum(len(r['inputs']) for g in groups for r in g))
