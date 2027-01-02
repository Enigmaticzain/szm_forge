---
name: forge-scene
description: Apply this procedure to 3D presentation, large assemblies, accessible interaction and XR in a Forge assignment.
---

# Evidence for 3D presentation, large assemblies, accessible interaction and XR

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Follow the issued caller and adapter. Start at `src/Workshop3D/WorkshopSceneSync.cpp` only when that path is active. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Resolve source frame, handedness and units. Map picks back to occurrence IDs. Record transforms before projection. Measure frame times during repeated updates. Verify overlays after clipping, loss of tracking and restore.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Offline exercise

Use [case and phase advice](../../../docs/engineering/research/brief_skills/README.md) from trusted CONTROL. For steps 2–3 run `python3.12 -ISB docs/engineering/research/brief_skills/replay.py --track scene`. Report-only reviewers use step 4 with independent predictions and never edit production.

For W44-01 trace `WorkshopSceneSync.cpp:Sync` to occurrence lookup and compare [viewport buffers](../../../docs/engineering/research/guides/viewport.py). Count one local mesh, 10,000 distinct IDs and 80,000 transformed corners. Challenge double scaling and a duplicate pick. For actual bolts measure resident allocations, edit one shape, check it leaves the batch and retest both picks. Save IDs, bytes and mismatches. Packed cubes give no GPU, tracking or headset evidence.

## Worked control

Display a 100 mm block at 0.100 m with a 50 mm offset. Compare the world bound and controller distance with a measured reference on a real device. Keep browser simulation evidence separate.

## Failure handling

A matching screenshot can hide the wrong scale. Reset the reference space and check physical alignment before restoring interaction. Stop the device test on discomfort or unsafe tracking.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
