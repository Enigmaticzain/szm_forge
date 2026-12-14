# SZM Forge · Assignment 125 · Expose a suspension load-transfer experiment

Day 63 · 11 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Vehicle dynamics agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 125`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 123 · Measure suspension motion against a second solver
- 090 · Accept the gearbox and fan reference experiments

## User outcome

Compare a quasi-static corner load estimate with an independent calculation under declared assumptions.

## Start in these repository paths

- ai_service/solvers/mechanics.py
- src/Assembly/KinematicSolver.cpp

## Implementation

1. Add a project study with mass, lateral acceleration, centre-of-mass height and track as explicit quantities. Record the simplified level-ground rigid-body assumptions.
2. Compute the axle or vehicle load transfer under one stated convention, label axle allocation when assumed and link wheel loads to the selected corner geometry.
3. Render normal loads over a signed acceleration sweep and include the equations and limitations in the exported report.

## Sources to reuse

- Forge validation framework — Follow the benchmark record and uncertainty conventions for idealized methods. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md
- Project Chrono double-wishbone fixture — Reference the source coordinate convention so left and right wheel loads have consistent signs. https://github.com/projectchrono/chrono/blob/70b583c698292a446f291f2e7d26dc0e83e04a61/data/vehicle/generic/suspension/DoubleWishbone.json

## Return to the release owner

- Editable study linked to the corner revision.
- Unit-tested load and equilibrium curves with an independent hand calculation.

## Independent acceptance checks

1. Total normal force equals supported weight within numerical tolerance. Zero lateral acceleration gives the configured static split.
2. Changing the sign reverses the load shift. If the assumptions predict negative normal force, flag wheel lift and invalidate that region.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 125` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 125. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
