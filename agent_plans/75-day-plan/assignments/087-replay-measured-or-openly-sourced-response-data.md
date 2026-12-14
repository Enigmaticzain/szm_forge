# SZM Forge · Assignment 087 · Replay measured or openly sourced response data

Day 44 · 23 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Test and instrumentation agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 087`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 073 · Establish mesh convergence for bending
- 083 · Inspect governed results across workspaces
- 084 · Close the motor–shaft–fan power balance

## User outcome

Provide traceable empirical comparison where suitable measured data is available.

## Start in these repository paths

- ai_service/telemetry_ws.py
- src/DigitalTwin/SensorTelemetry.cpp
- new ui/src/components/SimulationWorkspace.tsx

## Implementation

1. Create a CSV fixture importer for time, shaft speed and one of pressure, current, temperature or displacement, including sensor units, calibration date, source, license and instrument uncertainty.
2. Use a legally reusable bench dataset matching the modeled boundary conditions or owner-supplied measurements. Import synthetic controls separately and label their origin.
3. Align observed and predicted sample windows, report residual with units and range of agreement, and make coverage visible to the reviewer.

## Sources to reuse

- NIST uncertainty guidance — Use NIST definitions for measurement uncertainty and reporting. https://www.nist.gov/pml/nist-technical-note-1297
- Pinned Forge implementation — Reuse the telemetry ingestion and project-bound study inspector. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/telemetry_ws.py

## Return to the release owner

- Replay importer with provenance and unit validation
- Comparison plot plus a manifest identifying measured versus synthetic evidence

## Independent acceptance checks

1. An injected 2 Pa offset in a synthetic parser-control file must be recovered within displayed precision. Time reversal and unknown pressure units must be diagnosed.
2. A measured-validation badge requires actual licensed measurement data, compatible operating conditions and declared residual criteria. Without them, ship analytic verification with empirical validation still open.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 087` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 087. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
