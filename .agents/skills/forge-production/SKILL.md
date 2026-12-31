---
name: forge-production
description: Apply this procedure to manufacturing preparation, tolerance and inspection workflows in a Forge assignment.
---

# Evidence for manufacturing preparation, tolerance and inspection workflows

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Start at `ai_service/manufacturing_pipeline.py`. From the repository root run `git log -1 -- ai_service/manufacturing_pipeline.py` and trace the active caller. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Identify the datum, process, stock, operation sequence and inspection method. Separate drawing limits from instrument uncertainty. Carry revision and units into offline exchange. Require human release before shop use.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Worked control

For an 8.00 ±0.02 mm bore and 8.015 ±0.010 mm observation, the upper interval reaches 8.025 mm. Under a containment rule mark indeterminate. A nominal pass alone is unsafe.

## Failure handling

Do not apply root-sum-square to correlated limits by default. Recompute worst case after a datum change. Keep machine output disabled and route nonconformities to review.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
