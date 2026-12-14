# SZM Forge · Assignment 072 · Validate steady heat transfer and heat balance

Day 36 · 15 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Thermal agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 072`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 061 · Freeze the input snapshot for each experiment
- 064 · Bind material properties and units to solve validity
- 066 · Run and cancel optional analysis jobs

## User outcome

Report temperature and heat flow with a conservation check and explicit boundary conditions.

## Start in these repository paths

- ai_service/solvers/thermal.py
- webui/src/components/ThermalAnalysisPanel.tsx
- ai_service/thermal_engine.py

## Implementation

1. Expose the existing one-dimensional conduction solver through the common project job. Attach prescribed temperature and heat-flux conditions to thermal ports.
2. Add a wall fixture with constant conductivity, known area and thickness. Report heat entering and leaving plus their signed residual.
3. Register the supported steady-state assumptions and show heat rate in W, heat flux in W/m² and temperature units in the result view.

## Sources to reuse

- Forge implementation — Extend the existing 1D conduction solver and thermal panel. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/thermal.py
- CalculiX project and manuals — Use steady heat transfer as an independent optional comparison. https://www.calculix.de/

## Return to the release owner

- Thermal study input/output contract and UI
- Wall conduction fixture and energy residual

## Independent acceptance checks

1. With k=10 W/(m·K), A=0.01 m², thickness 0.02 m and boundary difference 20 K, the heat rate is 100 W within 0.5 W.
2. Equal boundary temperatures yield zero heat rate. Missing thermal reference or conductivity produces a diagnostic.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 072` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 072. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
