---
name: spur-gears
description: Check involute spur gear geometry, tooth phase and interference against Forge reference measurements before accepting a gearbox edit.
---

# SKL-0001 · Spur gear inspection

## Purpose and scope

Use for nominal, unshifted external spur gears on parallel axes, particularly a pair that appears to rotate correctly but has suspect alignment. Exclude helical, internal or profile-shifted teeth, fatigue, material selection, lubrication and allowable load. These require different evidence. This portable workflow reads the current checkout and creates temporary geometry in memory.

## Prerequisites and sources

Use Python 3.12 and Git from the repository root. The analytical runner needs the local source tree. For the mesh diagnostic use the isolated [research dependencies](../../requirements.txt) including trimesh, NumPy, Shapely and mapbox-earcut. Record the revision with `git rev-parse HEAD`.

- [ALG-0107 and EXP-0107](../../lab/machines.json) define the measurements and rejection control.
- [SRC-0102](../../registry/design.json) pins cq_gears and its Apache-2.0 terms. Compare its sampled flank against Forge's [gear_polygon and build_gear_pair](../../../../../cad_service/standard_parts.py). Preserve attribution, notices and change marks for any approved reuse.
- [gearTrainModel.ts](../../../../../new%20ui/src/components/mechanical/gearTrainModel.ts) provides shaft angles and reduction. Use a separate check for geometry.

## Workflow

1. Record the two part IDs, assembly revision, tooth counts, module in mm, pressure angle, face width, handed coordinate frame and pair backlash in mm. Reject unequal modules, incompatible pressure angles and nonpositive dimensions before meshing. Identify both axes as +Z and record the line of centers.
2. Run the bounded analytical control.

   ```sh
   python3.12 -B docs/engineering/research/lab/run.py EXP-0107
   ```

3. With 20 and 60 teeth, module 2 mm and 20° pressure angle, calculate pitch diameters as module × teeth. Compute each base diameter as pitch diameter × cos(pressure angle), converting degrees to radians. The base pitch is the base circumference divided by teeth. For a positive pinion speed, the driven speed is −20/60 of that speed.
4. Compare the pinion values with the example below. Then run the [actual Forge mesh diagnostic](../../guides/design.md) with even and odd tooth counts. Measure both centers and the projected top-face overlap separately. Rotate the driven **copy** locally before placing it at the target center to isolate transform order.
5. For a new profile, compare tooth thickness at the pitch radius. The upstream backlash parameter is scaled by module × tan(pressure angle). Forge divides total pair clearance between profiles. Start at zero and carry each convention into the comparison explicitly.

## Acceptance and negative tests

Expect 40 and 120 mm pitch diameters, 37.5877048314 mm pinion base diameter, 5.9042628682 mm base pitch and 80 mm center distance within 10⁻⁹ mm for the analytical control. Require the 3 mm mate-module mutation to be rejected. The runner's `pitch_mm` is the pinion diameter. The circular pitch is π × module, a separate quantity.

The measured center distance can remain correct while the driven center moves off +X. The [baseline counterexample](../../guides/design.md) shows approximately 15.900008 mm² of overlap at zero backlash. Reproducing that defect establishes a regression control. Withhold any zero-interference claim while measurable penetration remains. Check multiple tooth phases and refinement levels before proposing a clearance tolerance.

## Integration, recovery and evidence

Report this to the [gear geometry owner](../../../../../agent_plans/sets/20/20.001.md). Preserve editable parameters and stable occurrence IDs. Keep comparison shapes outside the project. A common failure is to compare rounded display metadata to a high-precision reference. Repeat with raw coordinates and a single phase change. On failure, preserve the original geometry, isolate pitch, phase and transform changes one at a time and record unresolved discrepancies.

Return the task and research IDs, Git revision, source pin, fixture hash, dependency versions, input conventions, raw measurements, tolerances, rejection result and runtime. Attach the measured center vectors and areas alongside the ideal ratio. Limit the result to these sampled rigid profiles.
