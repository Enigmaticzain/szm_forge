# SZM Forge · Assignment 068 · Solve a real DC circuit through the engineering UI

Day 34 · 13 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Circuit agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 068`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 061 · Freeze the input snapshot for each experiment
- 062 · Recover and lock the real solver fixtures
- 064 · Bind material properties and units to solve validity

## User outcome

Carry a schematic through a generated netlist and return node voltages from ngspice.

## Start in these repository paths

- ai_service/solvers/electrical.py
- webui/src/components/CircuitAnalysisPanel.tsx
- ai_service/external_engine_bridge.py
- webui/src/hooks/useCircuitAPI.ts

## Implementation

1. Map component IDs, ground and units from the schematic to a stable netlist. Start with a voltage source and resistor pair.
2. Invoke the installed binary in batch mode under the job adapter, parse node voltages and branch currents and map them back to schematic IDs.
3. Cross-check against the native MNA routine and expose backend, units and unsupported components with the result.

## Sources to reuse

- ngspice documentation — Use the batch netlist and operating-point conventions. https://ngspice.sourceforge.io/docs.html
- Forge external-engine verification — Port the existing 10 V divider smoke fixture to the application adapter. https://github.com/Enigmaticzain/szm_forge/blob/85726e7c5a654611f23029d7f6d69bff2e065461/docs/reports/ROADMAP_2026-12-07_PLAN_04_04A.md

## Return to the release owner

- Schematic-to-ngspice bridge and annotated result
- Two independent electrical fixture outputs

## Independent acceptance checks

1. With 10 V, 1 kΩ upper and 2 kΩ lower, get 6.66667 V within 1 mV and KCL residual below 1 µA.
2. Removing ground must fail before rendering voltages; a missing binary must identify that engine and its status.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 068` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 068. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
