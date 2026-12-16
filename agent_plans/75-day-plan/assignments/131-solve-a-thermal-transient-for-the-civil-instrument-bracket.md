# SZM Forge · Assignment 131 · Solve a thermal transient for the civil instrument bracket

Day 66 · 14 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Thermal analyst

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 131`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 127 · Build the civil instrument-mount fixture
- 128 · Import a measured heating transient
- 129 · Run and refine the bracket modal analysis

## User outcome

Predict the instrument interface temperature under a stated bench heating cycle and show the uncertainty in the input power.

## Start in these repository paths

- src/FEA/CalculiXThermalSolver.cpp
- cad_service/documents.py
- ai_service/external_engine_bridge.py

## Implementation

1. Bind ambient, initial temperature, material properties, interface and time-dependent heat load to the bracket revision. Choose a bench-safe load with documented units and convection assumptions.
2. Run the transient through the application and compare a simple uniform-body control against its closed-form heating or cooling curve. Halve the time step and refine the mesh at the mount.
3. Plot interface temperatures and energy residual against time. Distinguish measured heater-bench performance from the prediction for the bracket geometry.

## Sources to reuse

- CalculiX verification suite — Run the released solver on the control deck and retain its version and outputs. https://www.calculix.de/
- Forge thermal model — Reuse the existing heat-transfer entry point and its declared units. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/thermal.py

## Return to the release owner

- Saved transient, boundary manifest and refinement table.
- Exported temperature series and a control deck with independently calculated values.

## Independent acceptance checks

1. Zero applied heat with uniform ambient and initial temperature gives no drift beyond solver tolerance.
2. Time-step and mesh changes meet the preregistered limit, and measured correlation names the actual instrumented object.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 131` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 131. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
