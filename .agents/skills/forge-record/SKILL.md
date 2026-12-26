---
name: forge-record
description: Apply this procedure to change history, collaboration, component properties and recovery in a Forge assignment.
---

# Evidence for change history, collaboration, component properties and recovery

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Start at `cad_service/documents.py`. From the repository root run `git log -1 -- cad_service/documents.py` and trace the active caller. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Record project ID, definition, occurrence, revision, source, quantity, uncertainty and allowed actions. Retain unknown and out-of-range as different states. Reject stale writes at commit.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Worked control

Fork a plate at R7. Move one occurrence and change material in the other branch. Merge by field only with a shared ancestor. Expect mass invalidation for material and bounds for pose. A deleted occurrence is a conflict.

## Failure handling

A successful save can still drop provenance. Compare before and after dependency projections and replay a truncated journal on a copy.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
