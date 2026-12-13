# SZM Forge · Assignment 082 · Solve the fan and duct operating point

Day 41 · 20 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Fluid systems agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 082`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 074 · Validate duct pressure loss and flow regimes
- 078 · Assemble the motor, impeller and duct reference machine
- 080 · Build a versioned fan performance curve

## User outcome

Calculate the intersection of fan pressure rise and system resistance within their supported operating ranges.

## Start in these repository paths

- ai_service/solvers/fluids.py
- ai_service/solvers/registry.py
- new ui/src/components/SimulationWorkspace.tsx

## Implementation

1. Attach the versioned fan and duct curves to the project and align their units, pressure convention and reference density.
2. Use a bracketed root on the overlapping valid domain and return flow, pressure, residual, iteration count and stability slope. Detect multiple or unbracketed intersections.
3. Render both curves and the operating point. Recalculate when the user changes duct resistance or the chosen fan curve.

## Sources to reuse

- Pinned Forge implementation — Extend the existing fluid solver registry and resolve state from the saved assembly. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/fluids.py

## Return to the release owner

- Fan-system intersection solver and UI curve overlay
- Analytical crossing and no-crossing fixtures

## Independent acceptance checks

1. For the task 80 curve and synthetic system Δp=3000Q², recover Q=0.141421 m³/s and Δp=60 Pa within 0.1%.
2. A constant system pressure 200 Pa on the fixture domain must report no intersection. Increasing resistance must reduce Q in the monotone case.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 082` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 082. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
