# SZM Forge · Assignment 043 · Expose fixed, revolute and prismatic joints

Day 22 · 01 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical constraints engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 043`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 038 · Classify shaft fits from signed tolerance limits
- 041 · Snap actual part ports in the assembly editor

**Mistakes register**  F03. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Construct mechanisms whose permitted motions are determined by joints rather than animation.

## Start in these repository paths

- src/Assembly/Mates.hpp
- src/Assembly/KinematicSolver.cpp
- new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx

## Implementation

1. Map joint commands to the existing C++ operators. Persist type, axis, bounds, reference position and instance IDs in the shared project.
2. Display allowed degrees of freedom and units and expose a single controlled rotation or linear slide from the normal editor.
3. Bridge command results to the UI and reject invalid limits and missing endpoints without partially updating the assembly.

## Sources to reuse

- SZM Forge · Joints.cpp — Reuse the tested joint types and validation. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Joints.cpp
- SZM Forge · KinematicSolver.cpp — Adapt the native solver already used by assembly features. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/src/Assembly/KinematicSolver.cpp

## Return to the release owner

- Three joint types with persistent editing and a reviewable state transition.
- An automated fixed-bracket, hinge and slider fixture.

## Independent acceptance checks

1. The fixed pair has zero relative DOF, the hinge has one angular DOF, and the slider has one translational DOF.
2. A 10 mm slider limit excludes a requested 15 mm position with a bounded result or clear rejection; a nonexistent endpoint leaves the saved assembly intact.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 043` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 043. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
