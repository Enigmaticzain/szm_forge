# SZM Forge · Assignment 130 · Replay the motor-fan digital twin

Day 65 · 13 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Digital twin agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 130`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 090 · Accept the gearbox and fan reference experiments
- 120 · Accept the requirement-to-verified-design workflow
- 128 · Import a measured heating transient

## User outcome

Let a user replay a bench trace and compare measured response with the model without a connected machine.

## Start in these repository paths

- src/DigitalTwin/SensorTelemetry.cpp
- new ui/src/workshop/virtualWorkshop/telemetry.ts
- new ui/src/components/DigitalTwinDashboard.tsx

## Implementation

1. Map fan or motor sensor channels to persistent component IDs, units, clocks and calibration revisions. Supply one labelled measured or authorised recorded trace and one synthetic control.
2. Implement seek, pause, speed change and deterministic resampling. Preserve time gaps, out-of-order samples and the original time base in the saved project.
3. Plot prediction and observation together with residuals and export the comparison. Add a read-only replay indicator in the workshop.

## Sources to reuse

- Forge validation framework — Reuse validation record fields for provenance, units, model and uncertainty. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md
- TCLab step-response series — Use a known time/step series to test edge handling even when a fan bench trace is unavailable. https://github.com/jckantor/CBE30338/blob/93418114a42775804cd419126e6e1d09f609ee3d/notebooks/data/0B.99-Step_Test_Data.csv

## Return to the release owner

- Replayable twin session and residual series.
- Saved channel mapping and one fixture with a deliberate gap.

## Independent acceptance checks

1. Seeking back and replaying yields identical timestamp/value sequences and the same residual summary.
2. Disconnection or missing calibration is explicit. A synthetic trace is visibly labelled throughout export and replay.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 130` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 130. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
