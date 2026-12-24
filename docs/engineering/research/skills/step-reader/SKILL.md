---
name: step-reader
description: Independently inspect an owned STEP Part 21 fixture for assigned length units, vertex spans and cylindrical radius before exchange signoff.
---

# SKL-0002 · Independent STEP readback

## Purpose and scope

Use for a controlled, single-context, axis-aligned exchange fixture when an exporter and its usual reader share a CAD kernel. The independent parser checks explicit entities. Exclude arbitrary supplier files, assemblies, topology repair, curved-surface extrema, general volume reconstruction and manufacturing approval. Use a separately authorized reader and controlled process for unfamiliar layouts.

## Prerequisites and sources

Start from the repository root with Git and a Python 3.12 environment containing the [research requirements](../../requirements.txt). The check uses steputils 0.1 to read text and OCCT for a separate writer control. Record the reader and writer versions.

- [SRC-0002 and EIL-STEP-001](../../manifest.json) identify the steputils implementation and MIT obligations. Preserve copyright and permission notices for approved redistribution. Check parser dependencies and STEP file rights separately.
- [DAT-0001 fixture manifest](../../../../../tests/fixtures/step_replay/manifest.json) identifies the owned AP214 plate, source dimensions and hashes.
- [EXP-0002 and PRT-0002](../../registry/experiments.json) link the [reader](../../replay.py) to an executable fixture check.

## Workflow

1. Record the shape ID, source revision, expected unit, coordinate frame and sidecar digest. Compare the following output with the matching file entry in the fixture manifest. Stop on a mismatch.

   ```sh
   sha256sum tests/fixtures/step_replay/plate_100x60x6_h9.step
   python -B -m docs.engineering.research.pilots EXP-0002
   python -B -m pytest -q -p no:cacheprovider docs/engineering/research/checks.py -k step
   ```

2. Read `inspect_step` before extending the fixture. Check entity numbers before constructing the parser map, since repeated numbers can replace prior entries. Follow the references in the assigned unit context and require one millimetre length unit. An unused SI unit declaration elsewhere is insufficient.
3. Resolve the referenced Cartesian points for vertex entities and compute the span on each axis. Read cylindrical radii independently. Compare against the authored plate dimensions, without taking sizes from its product name.
4. Compare the secondary OCCT-written box with the same text reader. Keep source identity and the exchange digest in the task evidence even if the STEP representation flattens the editable model.

## Acceptance and negative tests

The 100 × 60 × 6 mm plate should yield `x_mm=100`, `y_mm=60`, `z_mm=6` and `radius_mm=4.5` within 10⁻⁹ mm for this exact text fixture. The temporary box must return spans of 100, 20 and 10 mm with no cylinders. Confirm that the negative cases reject missing and ambiguous assigned length units, duplicate IDs, a truncated footer and empty input. Reopen the valid fixture after an invalid one.

A 9 mm **diameter** corresponds to a 4.5 mm radius. Do not turn an observed cylinder into an assumed through-hole. The known plate specification independently predicts a volume of 100 × 60 × 6 − π × 4.5² × 6 = 35618.296493 mm³. The entity check alone cannot establish that volume.

## Integration, recovery and evidence

For [10.011](../../../../../agent_plans/sets/10/10.011.md), return read-only comparison results to the existing [two-pass exchange tests](../../../../../tests/test_step_two_pass.py). Keep exact solid validity, geometry readback, units and identity as separate findings. If parsing fails, preserve the original bytes, compare the hash and unit context to the last passing fixture, then isolate the smallest failing **owned** copy. Never repair an unknown unit by guessing a scale. Return the revision, SHA-256, commands and exit codes, numerical deltas, negative cases, source license and any unsupported layout.
