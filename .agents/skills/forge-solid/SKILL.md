---
name: forge-solid
description: Apply this procedure to CAD kernels, parametric history, topology and interchange in a Forge assignment.
---

# Evidence for CAD kernels, parametric history, topology and interchange

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Follow the issued caller and adapter. Start at `cad_service/plate.py` only when that path is active. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Locate the profile and body frame. Check wire closure, orientation, manifoldness and dimension before a Boolean. Tag generated faces and map references only when unique. Recompute from the earliest edited feature.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Offline exercise

Use [case and phase advice](../../../docs/engineering/research/brief_skills/README.md) from trusted CONTROL. For steps 2–3 run `python3.12 -ISB docs/engineering/research/brief_skills/replay.py --track solid`. Report-only reviewers use step 4 with independent predictions and never edit production.

For W02-02 start at `cad_service/thread_records.py:check_thread_compatibility` and trace the authored inputs to the section. In [thread-inspection step 3](../../../docs/engineering/research/skills/thread-inspection/SKILL.md) vary starts alone. Three turns at 1.5 mm pitch advance 4.5 then 9 mm. Check the two 180°-separated starts on actual geometry. Reject fractional starts.

For W10-01 trace `cad_service/standard_parts.py:build_gear_pair`. Preserve both axis coordinates, then use [spur-gears steps 3–4](../../../docs/engineering/research/skills/spur-gears/SKILL.md). A 40/120 mm pitch pair at 80 mm can still intersect. Hold clearance without a mounted sweep. For constrained profiles use [constraint-rank steps 2–3](../../../docs/engineering/research/skills/constraint-rank/SKILL.md). Compare free, locked and duplicated lengths before adding a conflicting one.

## Worked control

Bore radius 2 mm through a 10 mm cube reduces volume from 1000 to 1000−40π mm³. Compare an independent section and center after moving the bore 1 mm off axis. Reject an open circle.

## Failure handling

A shared kernel reader can repeat a writer bug. Compare analytic volume and positions before trying a tighter tolerance. Preserve failing B-reps only with asset permission.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
