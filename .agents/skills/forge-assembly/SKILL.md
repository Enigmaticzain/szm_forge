---
name: forge-assembly
description: Apply this procedure to component interfaces, fits, motion and multibody constraints in a Forge assignment.
---

# Evidence for component interfaces, fits, motion and multibody constraints

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Follow the issued caller and adapter. Start at `src/Assembly/KinematicSolver.cpp` only when that path is active. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. List part, instance and joint frames. Compose parent transforms before testing residuals. Separate free coordinates from redundant constraints and inspect the rank near travel limits.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Offline exercise

Use [case and phase advice](../../../docs/engineering/research/brief_skills/README.md) from trusted CONTROL. For steps 2–3 run `python3.12 -ISB docs/engineering/research/brief_skills/replay.py --track assembly`. Report-only reviewers use step 4 with independent predictions and never edit production.

For W11-12 trace `KinematicSolver.cpp:Solve` with one shaft fixed. Transfer [constraint-rank step 2](../../../docs/engineering/research/skills/constraint-rank/SKILL.md) from a sketch to relative axial displacement and scaled angle. Declare a reference length per radian. Two identical 10 mm stop equations give rank one and leave rotation free. Change only the second stop to 11 mm. Rank stays one but no common displacement fits. Save row IDs, rank, residuals and free motion. Keep the last consistent pose. Full nonlinear mates need a fresh Jacobian at each travel limit.

## Worked control

Use two external gears with 20 and 40 teeth. At +60 rpm expect −30 rpm about equally oriented axes. Reverse the driven local axis and compare the same world motion. A locked driven shaft must expose inconsistency.

## Failure handling

A zero residual with both shafts frozen can hide missing motion. Restore one degree of freedom and rerun forward and reverse travel.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
