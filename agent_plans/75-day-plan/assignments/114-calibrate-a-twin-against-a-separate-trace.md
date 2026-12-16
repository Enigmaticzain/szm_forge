# SZM Forge · Assignment 114 · Calibrate a twin against a separate trace

Day 57 · 05 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Digital twin validation engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 114`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 108 · Replay recorded machine telemetry against model predictions
- 090 · Accept the gearbox and fan reference experiments

## User outcome

Quantify how well the fan or thermal model predicts a time series it has never used for fitting.

## Start in these repository paths

- ai_service/iot_bridge.py
- ai_service/telemetry_ws.py
- src/DigitalTwin

## Implementation

1. Pick an identifiable parameter such as a thermal time constant. Declare its range, a calibration trace, a separate validation trace and metric before fitting.
2. Estimate the parameter on calibration data only, preserving units, sample spacing and timestamp alignment. Persist the original and fitted parameter sets.
3. Compare predicted transient rise and steady response against the independent trace, and record uncertainty, sensors and data source. Label synthetic-only evidence in the result.

## Sources to reuse

- SciPy least squares — Fit a bounded identifiable parameter and expose termination status. https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html
- ai_service/telemetry_ws.py — Use the same stream contract as workshop playback. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/telemetry_ws.py

## Return to the release owner

- A parameter-fit record, quoted units, residuals and holdout comparison.
- A project view comparing predictions before and after calibration.

## Independent acceptance checks

1. On a synthetic known-time-constant control with stated noise, recover the seeded parameter within a predeclared tolerance.
2. A fitting run with overlapping calibration/validation IDs is rejected; an unidentifiable constant-input run is labeled insufficient.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 114` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 114. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
