# SZM Forge · Assignment 121 · Build an editable suspension corner

Day 61 · 09 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Vehicle mechanisms agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 121`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 060 · Accept the editable functional gearbox
- 120 · Accept the requirement-to-verified-design workflow

## User outcome

Let a designer change the pickup geometry of a civilian race-car-style suspension and measure how the wheel moves.

## Start in these repository paths

- src/Assembly/KinematicSolver.cpp
- src/Assembly/AssemblyGraph.cpp

## Implementation

1. Import a permitted generic double-wishbone example from Project Chrono into a fixture manifest with a pinned revision, coordinate convention and source units.
2. Map hardpoints, upright, two arms, tie rod and wheel carrier to Forge parts, joints and stable parameter IDs. Add a desktop command that loads the fixture into a normal project.
3. Show ride-height and bump inputs in millimetres alongside signed camber in degrees. Expose a visibly invalid state for coincident pickup points.

## Sources to reuse

- Project Chrono double-wishbone fixture — Use the generic hardpoint file and its declared axes as the comparison geometry. Check data terms before shipping it. https://github.com/projectchrono/chrono/blob/70b583c698292a446f291f2e7d26dc0e83e04a61/data/vehicle/generic/suspension/DoubleWishbone.json

## Return to the release owner

- Editable suspension-corner project with an origin and hardpoint diagram.
- Hardpoint mapping and a desktop acceptance test.

## Independent acceptance checks

1. Recover the authored hardpoints after reopen within the declared CAD tolerance and show unchanged joint IDs.
2. Moving one pickup invalidates the old travel curve. Collapsing two hinge points reports a bad joint.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 121` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 121. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
