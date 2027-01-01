---
name: rotor-balance
description: Verify signed rotor acceleration, work, angular impulse and checkpoint replay on a fixed-axis machine model.
---

# SKL-0015 · Free-shaft balance and delayed corrections

Use this before connecting a fixed-axis rotor predictor to a twin. Require constant scalar inertia about the specified axis and a known net torque history. Stop if the machine has unmodelled geared loads, slip, variable inertia or coupled axes. A stopped, unloaded analytical fixture cannot establish service life or bearing safety.

## Inputs and tools

Use the isolated Python 3.12 [research environment](../../README.md#reproduce-the-comparisons) at the repository root. Record the model revision, positive axis, initial unwrapped angle and angular speed, SI inertia, signed torque, duration, sample interval and correction phase. Read the [flange sign convention and numerical controls](../../trials/rotation/README.md) and [fixture definitions](../../trials/rotation/cases.json). The [runner](../../trials/rotation/run.py) uses Forge unit conversion and RK4. No external simulator or live plant is required.

```sh
python -B -m docs.engineering.research.trials.revalidate EXP-0251
python -B -m docs.engineering.research.trials.revalidate EXP-0252
python -B -m docs.engineering.research.trials.revalidate EXP-0257
```

## Worked W37-11 example

1. Start from rest at 0 rad. Apply +2 N·m for 3 s to 0.5 kg·m². Divide torque by inertia to obtain 4 rad/s². Integrate to 12 rad/s and 18 rad. Retain full turns for the work check.
2. Cross-check angular impulse against the change in angular momentum. Both equal 6 N·m·s. Integrate torque over angle to obtain 36 J, matching the increase in rotational kinetic energy.
3. Compare 1, 30 and 300 equal RK4 steps. The 300-step replay returned 11.99999999999992 rad/s and 17.999999999999968 rad, giving 35.999999999999936 J. Require absolute error at most 10⁻¹⁰ in each runner balance. A single step suffices for constant acceleration, so this case alone cannot demonstrate convergence order.
4. Reject zero inertia and an input tagged `J` as torque even though the dimensions agree. Reverse the drive to −2000 mN·m and require −4 rad/s². If polarity differs, trace connector reactions and check that the drive enters the sum once.

## Two further checks

For W37-09, fit log speed ratios to 100, 50 and 25 rad/s one second apart. Keep the next point out of the fit. Expect a decay rate of ln(2) s⁻¹ and 12.5 rad/s one second later. The 8-step absolute error was 4.3741 × 10⁻⁶ rad/s. Require a reduction factor between 15 and 18 at each doubling to 32 steps and final error below 10⁻⁷ rad/s. Split a trace at speed reversals and reject zero speeds before taking logarithms.

For W37-19, start with the free rotor, use 0.1 s steps and add 1 rad/s **after** tick 17. Restart at tick 10. Require exact agreement with the ordered run at ticks 20 and 30. The final angle increases by 1.3 rad to 19.3 rad and speed reaches 13 rad/s. A wrong model digest or a restart at tick 20 must fail. Restore a compatible checkpoint strictly before the correction. This intervention changes the energy budget, so keep its results separate from the free-rotor work check.

## Evidence and handoff

Save the commands, revision, inputs, grids, signed results, residuals, failed controls and replay comparison. Keep predictions in a derived result with explicit units and checkpoint identity. Withhold publication on any mismatch. Investigate time alignment, torque direction and angle wrapping before adjusting solver tolerances. Establish plant agreement separately with measured traces and sensor uncertainty.
