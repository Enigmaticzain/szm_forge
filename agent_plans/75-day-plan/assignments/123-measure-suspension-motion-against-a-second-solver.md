# SZM Forge · Assignment 123 · Measure suspension motion against a second solver

Day 62 · 10 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Kinematics reviewer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 123`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 121 · Build an editable suspension corner

## User outcome

Give a wheel-travel sweep an externally reproducible camber and toe curve.

## Start in these repository paths

- src/Assembly/KinematicSolver.cpp
- webui/src/components/MechanicalView.tsx

## Implementation

1. Drive the same fixed-chassis suspension through an agreed bump range in Forge and Project Chrono. Use equal hardpoints, boundary conditions and angle signs.
2. Sample wheel-centre height, camber, toe and constraint residuals at each travel point. Export a labelled working-range plot and raw values from the desktop action.
3. Reverse the sweep, mirror the assembly and remove a required joint as controls. Include the input hash, solver versions and reference command with results.

## Sources to reuse

- Project Chrono double-wishbone fixture — Use the upstream suspension definition and Project Chrono as an independent kinematic reference. https://github.com/projectchrono/chrono/blob/70b583c698292a446f291f2e7d26dc0e83e04a61/data/vehicle/generic/suspension/DoubleWishbone.json

## Return to the release owner

- Queryable travel curve tied to a geometry revision.
- Paired reference data and regression runner.

## Independent acceptance checks

1. Measured curves agree within tolerances set from a refinement study and angle convention. Closed travel returns to the starting pose within the documented residual.
2. Mirroring changes signed coordinates as expected and a free joint prevents a solved status.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 123` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 123. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
