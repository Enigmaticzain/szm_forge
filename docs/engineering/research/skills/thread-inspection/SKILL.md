---
name: thread-inspection
description: Compare nominal bolt and nut pitch, signed lead, measured thread sections and compatibility after a parameter change.
---

# SKL-0003 · Thread pitch and mating inspection

## Purpose and scope

Use after a metric bolt or nut edit to distinguish nominal travel, measured display geometry and mate compatibility. Exclude preload, fatigue life, proof strength, stripping, tolerance qualification and tool selection from this check. Each requires separate material, process, friction, loading or inspection evidence.

## Prerequisites and sources

Use an isolated Python 3.12 environment with the [research dependencies](../../requirements.txt), Git and the repository root as working directory. Use the supplied synthetic geometry only. Preserve each part's definition ID, revision and placement.

- [ALG-0101 and EXP-0101](../../lab/machines.json) supply the signed travel control.
- [EXP-0007 and PRT-0007](../../registry/experiments.json) invoke the existing [hex bolt builder](../../../../../cad_service/standard_parts.py).
- [SRC-0103](../../registry/design.json) identifies the cq_warehouse single-start profile reference. Retain its Apache-2.0 terms for reuse. It supplies no manufacturing tolerance tables.
- [Thread records](../../../../../cad_service/thread_records.py) convert the authored dimensions from mm to m and expose the compatibility verdict.

## Workflow

1. Record nominal diameter, pitch, starts, hand, declared tolerance class, shank length, thread coverage, effective engagement and the bolt and nut revisions. Keep missing values unknown. Define positive turns as advance along +Z for this right-hand reference.
2. Run the analytical and geometry controls.

   ```sh
   python3.12 -B docs/engineering/research/lab/run.py EXP-0101
   python -B -m docs.engineering.research.pilots EXP-0007
   python -B -m pytest -q -p no:cacheprovider tests/test_thread_section.py tests/test_cad_thread_contract.py
   ```

3. Compare an M8 × 1.25 single-start bolt with its mate. Lead equals pitch × starts. Multiply lead by signed turns for travel. Change only the nut to M8 × 1.0 and inspect the mismatch. Then change both pitches to 1.0 mm and recompute. An equal nominal diameter alone cannot decide compatibility.
4. Compare the full display mesh section with the nominal pitch. For a right-hand single start, a quarter turn shifts crest position by one quarter pitch. Preserve hand in the comparison and reverse the sign for the opposite direction. An envelope-only display has no measured crests.
5. Compare like diameters. For the nominal 60° reference, H = √3 × pitch / 2. The SRC-0103 minor diameter reference is d − 5H/4. The separate external comparison in Forge uses d − 17H/12. Keep the actual measured root distinct from either idealization.

## Acceptance and negative tests

Four positive turns give 5 mm coarse and 4 mm fine travel, within 10⁻⁹ mm analytically and 10⁻⁶ mm in the pitch-derived pilot values. For the 40 mm partial-thread bolt, the pilot checks 45.3 mm total axial extent within 0.0001 mm. The analytical reverse double-start case gives −10 mm. It tests arithmetic only.

Require rejection of the invalid designation. The unchanged coarse bolt and fine nut must report `E_THREAD_PITCH_MISMATCH`. Opposite hands require `E_THREAD_HAND_MISMATCH`. An unknown class leaves the verdict undetermined and verified fit false. Do not interpret a nominal size field with undeclared zero deviations as a tolerance.

## Integration, recovery and evidence

Keep the [section tests](../../../../../tests/test_thread_section.py) and [compatibility tests](../../../../../tests/test_cad_thread_contract.py) separate. If the section disagrees, isolate unit conversion, hand and display simplification before changing any geometry. In an authorized integration replay, undo the pitch edit, reopen the prior revision and compare the mate result again. Record which actions actually ran.

Return the source revision, input records, hashes, command output, signed travel, measured crest spacing, geometry mode, compatibility issues, remaining uncertainty and scope. A strength class label in a fixture provides no evidence of a manufactured fastener's properties.
