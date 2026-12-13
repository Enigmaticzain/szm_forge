# SZM Forge · Assignment 108 · Replay recorded machine telemetry against model predictions

Day 54 · 02 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Digital twin engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 108`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 090 · Accept the gearbox and fan reference experiments
- 092 · Expose immutable engineering evidence to the assistant

## User outcome

Overlay a recorded speed or temperature trace on the corresponding machine project.

## Start in these repository paths

- ai_service/telemetry_ws.py
- src/DigitalTwin
- new ui/src/workshop/virtualWorkshop/telemetry.ts

## Implementation

1. Define timestamps, clock basis, sensor ID, unit, calibration, recorded/synthetic status and project revision in each stream.
2. Record or use a redistributable local trace and make deterministic playback at normal and accelerated speed available without accounts.
3. Align source and simulation traces using known calibration and time references. Link a residual plot to the model run and identify missing intervals.

## Sources to reuse

- FMI specification — Use named variables, units and explicit time behavior as interoperability references. https://fmi-standard.org/
- ai_service/telemetry_ws.py — Reuse the existing fan-out path for a labeled replay source. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/telemetry_ws.py

## Return to the release owner

- A versioned trace fixture, reader and playback controls.
- An aligned prediction/measurement plot available after project reopen.

## Independent acceptance checks

1. Twice replaying the same file produces identical sequence, timestamps and residuals irrespective of playback speed.
2. A gap and an RPM vs rad/s mismatch are detected; conversions require explicit metadata and the gap stays visible.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 108` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 108. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
