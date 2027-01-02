---
name: forge-production
description: Apply this procedure to manufacturing preparation, tolerance and inspection workflows in a Forge assignment.
---

# Evidence for manufacturing preparation, tolerance and inspection workflows

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Follow the issued caller and adapter. Start at `ai_service/manufacturing_pipeline.py` only when that path is active. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Identify the datum, process, stock, operation sequence and inspection method. Separate drawing limits from instrument uncertainty. Carry revision and units into offline exchange. Require human release before shop use.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Offline exercise

Use [case and phase advice](../../../docs/engineering/research/brief_skills/README.md) from trusted CONTROL. For steps 2–3 run `python3.12 -ISB docs/engineering/research/brief_skills/replay.py --track production`. Report-only reviewers use step 4 with independent predictions and never edit production.

For a bore follow `cad_service/main.py:drawing_export_route` with [the owned sheet](../../../tests/fixtures/drawing/plate_100x60x6.json). Rebind the datum at each revision. Require the center at (50,30) mm and diameter 9 then 10 mm. Reject an inch label or unresolved hole after removal. Save the feature ID, revision and measured interval. This input exercise leaves export open. Use [drawing_check](../../../docs/engineering/research/guides/drawing_check.py) only in the reviewed drawing environment with ezdxf and CAD dependencies. Record the raw DXF circles and stale references separately. Keep machine actions disabled.

## Worked control

For an 8.00 ±0.02 mm bore and 8.015 ±0.010 mm observation, the upper interval reaches 8.025 mm. Under a containment rule mark indeterminate. A nominal pass alone is unsafe.

## Failure handling

Do not apply root-sum-square to correlated limits by default. Recompute worst case after a datum change. Keep machine output disabled and route nonconformities to review.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
