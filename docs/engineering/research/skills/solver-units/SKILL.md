---
name: solver-units
description: Trace unit and quantity-kind errors across engineering inputs, solver normalization and result display, including absolute temperatures and angular rates.
---

# SKL-0006 · Check a solver unit boundary

## Purpose and limits

Use when comparing mixed-unit geometry, imported measurements, typed solver inputs or results shown in a different unit. Do not infer missing units from magnitudes or use dimensional compatibility alone to infer physical meaning. This procedure cannot resolve ambiguous sensor calibration or an undocumented coordinate frame.

## Prerequisites and sources

Use Git and the [Python 3.12 replay environment](../../README.md) with pytest from the repository root. Inspect [Forge conversions](../../../../../ai_service/solvers/units.py), [field contracts](../../../../../ai_service/solvers/contracts.py) and [EXP-0008](../../registry/experiments.json). [SRC-0203](../../registry/numerics.json) records the [Pint unit registry](https://github.com/hgrecco/pint/blob/bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703/pint/registry.py#L509). That pin requires Python 3.13 or newer. Use a separate reviewed interpreter for an optional differential test. The pilot does not import Pint.

## Workflow

1. Freeze a copy of the raw field, declared physical quantity, source unit, frame, target field and revision. Check `FieldSpec` for the receiving solver. Reject unknown dimensions, missing tags, booleans, strings masquerading as numbers and nonfinite magnitudes.
2. Prepare comparisons before reading the output. One inch is exactly 0.0254 m. One revolution per second is 60 rpm or 2π rad/s. A timing frequency in Hz requires an explicit model connecting cycles to revolutions. For temperature use the absolute offset once, so 20 °C becomes 293.15 K while Δ15 °C becomes a difference of 15 K.
3. Run the pilot and the three contract checks.

```sh
python -B -m docs.engineering.research.pilots EXP-0008
PYTHONPATH=ai_service python -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_contracts.py::test_si_conversions_and_affine_temperature ai_service/tests/test_plan04_contracts.py::test_cyclic_hz_is_not_angular_rad_per_s ai_service/tests/test_plan04_contracts.py::test_unit_mismatch_absolute_vs_delta_and_nonfinite
```

4. For integration review, compare the submitted tag, canonical SI value, stored source revision and displayed round trip. Review quantity kind before calling the helper. Joules and newton-metres share dimensions in the current table. A numeric conversion can succeed even if the target field expects torque and the caller supplied energy. Escalate a missing kind check to the contract owner.
5. For independent Pint comparisons, set `on_redefinition="raise"` and choose explicit absolute or delta units. Compare accepted values with the hand calculation. Keep the Forge angular dimension and semantic rejection rules in the comparison report.

## Acceptance and negative tests

Require `m` = 0.0254 and `rad_s` = 6.283185307179586 within 10⁻¹² absolute in their respective units. Require `negative_passed` for kg to N and three pytest passes. Reject direct Hz to rad/s, absolute °C to a delta, unknown units and nonfinite input. Report lack of quantity-kind protection separately from passing numerical controls.

## Common mistakes and recovery

A repeated conversion can make a round trip appear plausible when both directions share an error. Compare each intermediate number to the SI reference. Inspect the original payload and first wrong conversion before rerunning. If metadata is missing, keep the value unresolved and request the original measurement convention.

## Required evidence

Supply revision, input tags and values, physical kinds, target field, independent SI values, deviations, acceptance bounds, rejected inputs and error codes, test status, pilot hashes and any unverified round-trip or display path.
