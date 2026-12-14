# SZM Forge · Assignment 044 · Diagnose underconstrained and contradictory assemblies

Day 22 · 01 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Constraint diagnostics engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 044`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 041 · Snap actual part ports in the assembly editor
- 042 · Preserve mating references through parametric edits

## User outcome

Tell the user which motion is free or which mates conflict before running a simulation.

## Start in these repository paths

- src/Assembly/AssemblyGraph.cpp
- src/Assembly/KinematicSolver.cpp
- new ui/src/components/CombinedAssemblyWorkspace.tsx

## Implementation

1. Expose the solver residuals and remaining degrees of freedom per connected component; preserve grounding as an explicit object-level constraint.
2. Map each residual or contradictory mate set to its joint IDs and highlight the corresponding parts in the editor.
3. If solving fails, keep the last consistent pose and clearly distinguish it from a solution for the attempted revision.

## Sources to reuse

- SZM Forge · Kinematics.cpp — Reuse the candidate kinematic state and diagnostics. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Kinematics.cpp
- SZM Forge · test_kinematic_solver_phase02.cpp — Extend current native kinematics regression entry points. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/tests/test_kinematic_solver_phase02.cpp

## Return to the release owner

- Constraint health panel with IDs and actionable messages.
- Solver-level and UI-level negative fixtures for contradictory, disconnected and free components.

## Independent acceptance checks

1. Removing the hinge constraint increases relative freedom in its component; adding it back restores the previous DOF count.
2. Demanding 0 mm and 5 mm on the same grounded slider reports the offending constraints and never stamps the new revision solved.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 044` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 044. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
