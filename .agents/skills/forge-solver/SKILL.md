---
name: forge-solver
description: Apply this procedure to numerical methods, FEA, CFD, thermal, materials, coupling and optimization in a Forge assignment.
---

# Evidence for numerical methods, FEA, CFD, thermal, materials, coupling and optimization

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Follow the issued caller and adapter. Start at `src/Simulation/SimulationEngine.cpp` only when that path is active. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Write assumptions and a dimensional balance. For solids close supports against loads, for flow integrate signed boundary flux and for thermal include storage. Exchange equal and opposite interface work on synchronized steps. Fit only inside measured material ranges. Re-evaluate optimal designs with the unreduced model.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Offline exercise

Use [case and phase advice](../../../docs/engineering/research/brief_skills/README.md) from trusted CONTROL. For steps 2–3 run `python3.12 -ISB docs/engineering/research/brief_skills/replay.py --track solver`. Report-only reviewers use step 4 with independent predictions and never edit production.

For mesh intake trace `src/Simulation/SimulationEngine.cpp:SubmitTet4Mesh`. Check signed volume before convergence. A tetrahedron at the origin with axis intercepts 2, 3, 4 mm has volume 4 mm³. Invert one axis then collapse it. Stop on either. Also check shape quality, connectivity and boundary labels. A positive volume alone cannot show convergence.

For bearing duty pin speed, rating convention, equivalent load, units and revolutions per block. [Component-evidence step 1](../../../docs/engineering/research/skills/component-evidence/SKILL.md) only screens fit. W38-09 starts from an ideal rating of eight million revolutions. At 1000 rpm this represents 133.333 h, at zero withhold hours. Never infer service life from the support reaction example. Compare cumulative block times separately and keep unmeasured duty unknown.

## Worked control

A linear bar of length 1 m, area 100 mm² and E=200 GPa under 1 kN extends 50 µm. Require reaction balance within 0.1 N and displacement within 0.5 µm on the axial fixture. Vary mesh size and stiffness independently.

## Failure handling

Three resolutions without decreasing error require investigation. Inspect load mapping, conditioning, nonlinear residual and units before tuning. Never classify verification as measured validation.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
