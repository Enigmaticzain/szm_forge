# SZM Forge · Assignment 052 · Drive the gearbox by an input shaft

Day 26 · 05 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanism simulation engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 052`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 043 · Expose fixed, revolute and prismatic joints
- 049 · Resolve the two gearbox definitions
- 050 · Measure and constrain spur gear geometry

## User outcome

Make preview motion follow the joint graph so a user can compare shaft speed and rotation direction.

## Start in these repository paths

- src/Assembly/KinematicSolver.cpp
- new ui/src/components/mechanical/gearTrainModel.ts
- new ui/src/components/mechanical/IsometricGearViewer.tsx

## Implementation

1. Read shaft and gear occurrence references from the approved gearbox definition and expose one commanded input angle or speed.
2. Propagate angular displacement by signed tooth ratios with a shared shaft angle for each rigidly coupled pair. Render from the result in the viewport.
3. Distinguish kinematic animation from torque/contact analysis. Stop and report a broken connection or unsatisfied graph.

## Sources to reuse

- SZM Forge · Kinematics.cpp — Reuse typed mesh direction and operating-state calculations. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Kinematics.cpp
- SZM Forge · gearTrainModel.ts — Reuse UI motion helpers after they read the physical graph. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/mechanical/gearTrainModel.ts

## Return to the release owner

- Drive controls and live per-shaft angle/speed readout.
- Deterministic signed-angle tests independent of frame rate.

## Independent acceptance checks

1. Six input turns on the 6:1 train produce one output turn in the same direction; reversing input reverses output.
2. The intermediate shaft rotates oppositely and disconnection makes downstream speed unavailable; two different render frame rates produce the same final angle.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 052` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 052. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
