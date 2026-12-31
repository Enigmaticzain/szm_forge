---
name: forge-delivery
description: Apply this procedure to release identity, dependency rights, build review and recovery in a Forge assignment.
---

# Evidence for release identity, dependency rights, build review and recovery

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Start at `scripts/verify_workshop_identity.py`. From the repository root run `git log -1 -- scripts/verify_workshop_identity.py` and trace the active caller. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Collect source, toolchain, lock digests, backend, UI, engine and launcher separately. Compare an independent UI digest and build ID using the verifier. Link each bundled file to a license record. Run clean install and rollback only in authorized disposable profiles.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Worked control

Run the stale UI negative case in scripts/test_workshop_identity.py. Change one served byte while keeping the archive name. Require mismatch, then verify a rebuilt archive against the original declared digest and candidate.

## Failure handling

An approved PR cannot substitute for merged bytes. Compare actual main to the tested candidate and rerun any difference. Preserve user projects and previous installers before rollback.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
