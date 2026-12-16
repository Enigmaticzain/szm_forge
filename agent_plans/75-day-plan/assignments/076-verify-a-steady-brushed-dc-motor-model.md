# SZM Forge · Assignment 076 · Verify a steady brushed-DC motor model

Day 38 · 17 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Electromechanical agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 076`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 068 · Solve a real DC circuit through the engineering UI
- 072 · Validate steady heat transfer and heat balance

## User outcome

Provide the fan with a bounded speed, current, shaft torque and loss model.

## Start in these repository paths

- ai_service/solvers/electrical.py
- ai_service/solvers/dynamics.py
- src/Simulation/CouplingManager.cpp
- ai_service/solvers/cases.py

## Implementation

1. Add or adapt a lumped steady DC model using winding resistance, back-EMF and torque constants with explicit SI conventions. Allow only the operating quadrant implemented.
2. Expose matched electrical, rotational and heat ports. Return electrical input, shaft output, copper loss and residual per operating point.
3. Label illustrative motor parameters as synthetic; provide fields for source and valid ranges so measured motor data can be added later.

## Sources to reuse

- Forge implementation — Reuse electrical and dynamics contracts and the existing coupling manager. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/electrical.py

## Return to the release owner

- DC motor component with typed port outputs
- Power-balance fixture and invalid-input cases

## Independent acceptance checks

1. For 12 V, R=1 Ω, Ke=0.1 V·s/rad, Kt=0.1 N·m/A and 100 rad/s with zero mechanical loss, expect 2 A, 0.2 N·m, 20 W shaft and 4 W copper loss.
2. Zero speed produces zero shaft power. Negative resistance or an unimplemented regeneration case must be rejected or explicitly unavailable.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 076` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 076. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
