# SZM Forge · Assignment 070 · Capture electrical transient time and energy

Day 35 · 14 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Electrical dynamics agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 070`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 062 · Recover and lock the real solver fixtures
- 068 · Solve a real DC circuit through the engineering UI

## User outcome

Add the first time-dependent circuit fixture with explicit time units and accuracy.

## Start in these repository paths

- ai_service/solvers/electrical.py
- ai_service/external_engine_bridge.py
- webui/src/components/CircuitAnalysisPanel.tsx

## Implementation

1. Extend the ngspice adapter to support the supported RC charge circuit and request an explicit output interval and duration.
2. Return time, voltage and current arrays with units and sample provenance. Plot the response from the stored series.
3. Compare against the analytical charge curve and integrated source, resistor and capacitor energy. Record timestep dependence.

## Sources to reuse

- ngspice documentation — Use transient analysis and explicit initial-condition handling. https://ngspice.sourceforge.io/docs.html

## Return to the release owner

- RC transient adapter and timeline plot
- Energy-balance and timestep regression fixture

## Independent acceptance checks

1. For 1 kΩ, 1 µF, a 1 V step and initially discharged capacitor, V at 1 ms must be 0.6321 V within 0.01 V.
2. A negative capacitance or nonpositive timestep is rejected. Halving the sampling/timestep bound must retain or improve the declared error.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 070` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 070. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
