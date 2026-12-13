# SZM Forge · Assignment 128 · Import a measured heating transient

Day 64 · 12 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Thermal data agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 128`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 122 · Lock reference measurements before tuning
- 090 · Accept the gearbox and fan reference experiments

## User outcome

Convert a real heater and two sensor readings into a replayable validation experiment.

## Start in these repository paths

- ai_service/solvers/thermal.py
- ai_service/telemetry_ws.py

## Implementation

1. Import the verified TCLab step record into the public-data adapter using its actual time and sensor channels. Document whether each series is measured, synthetic or uncertain from source notes.
2. Handle repeated timestamps as a documented step event. Keep heater command percent, power calibration and temperatures in their proper units. Record ambient and assumptions explicitly.
3. Add a calibration panel for a bounded thermal resistance/capacitance model. Reserve the predeclared interval or separate run for scoring, and render model and sensor traces together.

## Sources to reuse

- TCLab step-response series — Read the experimental CSV and review adjacent course materials for command and sensor definitions. https://github.com/jckantor/CBE30338/blob/93418114a42775804cd419126e6e1d09f609ee3d/notebooks/data/0B.99-Step_Test_Data.csv

## Return to the release owner

- Trace loader, source hash and parameter-estimation fixture.
- Diagnostic view for command, measurements and residuals.

## Independent acceptance checks

1. A constant test trace remains constant through resampling and a unit mismatch is rejected.
2. A fit never treats percent heater command as watts without a calibrated mapping. Missing calibration limits claims to normalized response.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 128` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 128. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
