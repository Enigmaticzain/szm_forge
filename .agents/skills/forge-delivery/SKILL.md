---
name: forge-delivery
description: Apply this procedure to release identity, dependency rights, build review and recovery in a Forge assignment.
---

# Evidence for release identity, dependency rights, build review and recovery

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Follow the issued caller and adapter. Start at `scripts/verify_workshop_identity.py` only when that path is active. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Collect source, toolchain, lock digests, backend, UI, engine and launcher separately. Compare an independent UI digest and build ID using the verifier. Link each bundled file to a license record. Run clean install and rollback only in authorized disposable profiles.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Offline exercise

Use [case and phase advice](../../../docs/engineering/research/brief_skills/README.md) from trusted CONTROL. For steps 2–3 run `python3.12 -ISB docs/engineering/research/brief_skills/replay.py --track delivery`. Report-only reviewers use step 4 with independent predictions and never edit production.

Follow `scripts/verify_workshop_identity.py:verify` through extraction to the served directory. On a disposable copy keep the filename and flip one UI byte. Require a digest mismatch and stop before launch. Record the failed field and expected and observed digests. For a separate, owned minimal build use the [read-only identity exercise](../../../docs/engineering/research/brief_skills/README.md#owned-build). Verify a manifest independently. A build header cannot establish running behavior or permission to redistribute.

## Worked control

Run the stale UI negative case in scripts/test_workshop_identity.py. Change one served byte while keeping the archive name. Require mismatch, then verify a rebuilt archive against the original declared digest and candidate.

## Failure handling

An approved PR cannot substitute for merged bytes. Compare actual main to the tested candidate and rerun any difference. Preserve user projects and previous installers before rollback.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
