---
name: forge-signal
description: Apply this procedure to sensor calibration, digital twins, reliability and maintenance decisions in a Forge assignment.
---

# Evidence for sensor calibration, digital twins, reliability and maintenance decisions

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Start at `src/DigitalTwin/SensorTelemetry.cpp`. From the repository root run `git log -1 -- src/DigitalTwin/SensorTelemetry.cpp` and trace the active caller. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Join asset ID and revision at acquisition time. Preserve raw and corrected channels and calibration window. Model censoring, missing samples and drift separately. Compare a withheld service episode and quantify false alarms.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Worked control

Inject 1 Hz observations at seconds 0,1,4. Expect two missing samples and a gap, even if messages arrive in reverse order. Insert a sensor replacement at second 2 and block interpolation across it.

## Failure handling

A smooth chart can conceal data loss. Rebuild from raw events with known clock correction and retract affected alerts. Never drive a physical actuator.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
