---
name: forge-solver
description: Apply this procedure to numerical methods, FEA, CFD, thermal, materials, coupling and optimization in a Forge assignment.
---

# Evidence for numerical methods, FEA, CFD, thermal, materials, coupling and optimization

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Start at `src/Simulation/SimulationEngine.cpp`. From the repository root run `git log -1 -- src/Simulation/SimulationEngine.cpp` and trace the active caller. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Write assumptions and a dimensional balance. For solids close supports against loads, for flow integrate signed boundary flux and for thermal include storage. Exchange equal and opposite interface work on synchronized steps. Fit only inside measured material ranges. Re-evaluate optimal designs with the unreduced model.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Worked control

A linear bar of length 1 m, area 100 mm² and E=200 GPa under 1 kN extends 50 µm. Require reaction balance within 0.1 N and displacement within 0.5 µm on the axial fixture. Vary mesh size and stiffness independently.

## Failure handling

Three resolutions without decreasing error require investigation. Inspect load mapping, conditioning, nonlinear residual and units before tuning. Never classify verification as measured validation.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
