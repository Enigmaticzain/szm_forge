# SZM Forge · Assignment 056 · Measure collision clearance throughout a cycle

Day 28 · 07 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical validation engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 056`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 046 · Detect interference after moving and patterning parts
- 051 · Construct the physical gearbox in the normal editor
- 052 · Drive the gearbox by an input shaft

**Mistakes register**  F05. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Inspect clearance between moving bodies and the gearbox housing over a reversible input cycle.

## Start in these repository paths

- src/Assembly/KinematicSolver.cpp
- src/Assembly/InterferenceCheck.cpp
- cad_service/main.py

## Implementation

1. Select declared contacting pairs separately from housing/shaft collision pairs, documenting each controlled exclusion.
2. Sweep the input through one complete repeating fixture interval, beginning with coarse samples and refining near the smallest separation; record the step and discretization limits.
3. Show the minimum observed separation and corresponding input angle, pair IDs and geometry revisions in the workbench. Label the result as a sampled check.

## Sources to reuse

- SZM Forge · InterferenceCheck.cpp — Reuse transformed pair testing and conservative bounding boxes. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/src/Assembly/InterferenceCheck.cpp
- SZM Forge · Kinematics.cpp — Bind sweep angles to the authoritative train state. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Kinematics.cpp

## Return to the release owner

- Interactive clearance report and a reproducible angular sweep fixture.
- An interference control and two-resolution comparison.

## Independent acceptance checks

1. A deliberately intruding housing tab is detected and the implicated pair can be highlighted at the saved angle.
2. Halving the angle step yields a reported difference in the sampled minimum. A coarse sweep with unresolved contact uncertainty cannot be called collision-free.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 056` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 056. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
