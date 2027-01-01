---
name: solid-oracle
description: Verify a controlled Forge bore, box clearance or exact STEP solid using an independent volume formula, mesh refinement and revision checks.
---

# SKL-0009 · Distinguish solid volume from display approximation

Use for a plate through-cut, a pair of rectangular boxes or the 139.001 closed-block fixture. A pass supports only that representation, scale and revision. Exclude arbitrary assemblies, imported vendor geometry, certified fit and contact forces. Use [SKL-0002](../step-reader/SKILL.md) for a separate Part 21 entity check.

## Preconditions

Read the [implementation and rights record](../../trials/geometry/src.json) for SRC-1038 and the [test definitions](../../trials/geometry/cases.json). Work from the repository root in the reviewed [research environment](../../requirements.txt). EXP-0201 and EXP-0202 check the Linux x86-64 CPython 3.12 wheel. The CAD service must be in mesh-only mode, with OCP available to the independent STEP comparison. Never disable the exact kernel in a production installation to satisfy a test.

## Worked example

1. Record the baseline, source shape revision, unit, placement, representation and tolerance before measuring. For a centered 100 × 60 × 6 mm plate with a through bore of diameter 9 mm, compute 36,000 − π × 4.5² × 6 = 35,618.296493 mm³. Preserve the translation from the service origin to the STEP centroid (50, 30, 3) mm.
2. Run the controls in the same checkout.

```sh
git rev-parse HEAD
python -B -m docs.engineering.research.trials.run EXP-0201
python -B -m docs.engineering.research.trials.run EXP-0202
python -B -m docs.engineering.research.trials.run EXP-0203
```

3. Compare the service measurement 35,618.9094 mm³ with a regular 64-sided cutter. It should agree within 0.0001 mm³ yet miss the analytic hole by 0.6129 mm³. Confirm that the 512-sided direct comparison first crosses 0.01 mm³ in this sweep. Require both watertight geometry and the correct representation flag. Reject a zero-radius tool.
4. Move a second plate blank by 99, 100, 101 and 103 mm along X. Require 360 mm³ overlap, face contact, a 1 mm gap and an unresolved distance respectively for a 2 mm search. An open triangle must fail the topology check.
5. For the separate exact path, require a single closed 100 × 10 × 2 mm STEP block within 0.000001 mm³ of 2,000 mm³. Verify all three axis extents, assigned units, source identity and digest. Reject a stale shape revision, mesh substitution and a rehashed file in metres.

## Recovery and handoff

If a control fails, preserve the response, package identity, shape and negative result. Check kernel selection, cutter segmentation, body frame, length assignment and search horizon in that order. Retry only in a reviewed isolated environment. Report the analytic and numeric results side by side with the largest deviation and unresolved topology or process limits. Route changes to the geometry owner through [ARC-GEOMETRY-001](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/capabilities.json). Retain the last accepted revision during review.
