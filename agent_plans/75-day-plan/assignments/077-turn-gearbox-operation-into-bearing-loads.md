# SZM Forge · Assignment 077 · Turn gearbox operation into bearing loads

Day 39 · 18 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Mechanics agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 077`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 060 · Accept the editable functional gearbox
- 061 · Freeze the input snapshot for each experiment
- 064 · Bind material properties and units to solve validity
- 069 · Map loads and supports into a CalculiX deck

## User outcome

Connect editable gear dimensions and operating torque to traceable structural load cases.

## Start in these repository paths

- new ui/src/components/mechanical/gearboxOperatingPoint.ts
- new ui/src/components/MechanicalWorkspace.tsx
- ai_service/solvers/mechanics.py
- src/Simulation/CouplingManager.cpp

## Implementation

1. Read pitch radii, shaft frames, bearing positions, tooth data and shaft torques from the saved assembly. Define rotation and force signs in one frame.
2. Implement a documented supported load model. Compute tangential mesh force from torque and pitch radius, and solve bearing reactions under static equilibrium; include axial or radial components only where explicitly modeled.
3. Persist source gear ID and revision with every force, identify assumed efficiency separately and expose a free-body diagram in the workbench.

## Sources to reuse

- Forge implementation — Extend the existing gearbox operating point and assembly coupling paths. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/mechanical/gearboxOperatingPoint.ts

## Return to the release owner

- Revision-linked gear and bearing load table
- Free-body diagram and reaction-sum tests

## Independent acceptance checks

1. For the isolated test gear at 10 N·m and pitch radius 0.025 m, tangential force is 400 N. A centered load between ideal simple supports gives 200 N per support in that direction.
2. Move the gear off-center: check ΣF and ΣM balance within declared rounding. Reject missing pitch radius or coincident supports.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 077` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 077. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
