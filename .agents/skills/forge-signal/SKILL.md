---
name: forge-signal
description: Apply this procedure to sensor calibration, digital twins, reliability and maintenance decisions in a Forge assignment.
---

# Evidence for sensor calibration, digital twins, reliability and maintenance decisions

Use on a scoped assignment with the issued SHA, fixture, expected result, negative case and a second reviewer. Follow the issued caller and adapter. Start at `src/DigitalTwin/SensorTelemetry.cpp` only when that path is active. Read [qualification](../../../docs/engineering/QUALIFICATION.md), [pinned files](../../../docs/engineering/REUSE.md) and the assignment's exact source links.

1. Capture the receiving behavior before changes. Verify rights and source identity before adapting a dependency. Write down a disconfirming observation.
2. Join asset ID and revision at acquisition time. Preserve raw and corrected channels and calibration window. Model censoring, missing samples and drift separately. Compare a withheld service episode and quantify false alarms.
3. Run the named fixture through the ordinary user path and a second implementation or independent hand calculation. Compare units, expected and observed results, error and rejection behavior after reopening.
4. Persist commands, environment, revisions, result files, measurements and remaining uncertainty under the assignment report. Have a different reviewer reproduce them from clean inputs.

## Offline exercise

Use [case and phase advice](../../../docs/engineering/research/brief_skills/README.md) from trusted CONTROL. For steps 2–3 run `python3.12 -ISB docs/engineering/research/brief_skills/replay.py --track signal`. Report-only reviewers use step 4 with independent predictions and never edit production.

For W36-01 trace the stream binding, then apply [rigid-frame-chain step 3](../../../docs/engineering/research/skills/rigid-frame-chain/SKILL.md) before rotating acceleration. A +90° Z mount sends +2 m/s² along X to +Y with the same sensor ID. Omit translation. Reject reflection. Sort by corrected acquisition time and show missing slots before scoring alerts. Never bridge a sensor replacement.

For W37-10 calibrate an ideal heating step from 20 to 60 °C. At 10 s, 45.28482 °C gives a time constant of about 10 s. Reject values above the asymptote. Retain raw units, fitted window and a different episode for monitoring residuals. With no independent episode withhold predictive claims.

## Worked control

Inject 1 Hz observations at seconds 0,1,4. Expect two missing samples and a gap, even if messages arrive in reverse order. Insert a sensor replacement at second 2 and block interpolation across it.

## Failure handling

A smooth chart can conceal data loss. Rebuild from raw events with known clock correction and retract affected alerts. Never drive a physical actuator.

Start with the small local case and one worker thread. Measure peak memory and elapsed time before scaling. A missing device or unavailable reference leaves that qualification open. Finish only when the positive and negative controls, regression, independent replay and integration evidence agree. Transfer the branch and first failing command on interruption.
