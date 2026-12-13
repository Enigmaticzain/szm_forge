# SZM Forge · Assignment 084 · Close the motor–shaft–fan power balance

Day 42 · 21 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Multiphysics integration agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 084`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 076 · Verify a steady brushed-DC motor model
- 078 · Assemble the motor, impeller and duct reference machine
- 081 · Couple gearbox losses to a thermal boundary
- 082 · Solve the fan and duct operating point

## User outcome

Expose electrical input, fan shaft power, useful air power and heat for one assembled machine.

## Start in these repository paths

- src/Simulation/CouplingManager.cpp
- ai_service/solvers/electrical.py
- ai_service/solvers/fluids.py
- ai_service/solvers/thermal.py

## Implementation

1. Connect shaft speed and torque across motor and fan, with α=2π/60 for rpm to rad/s. Calculate air power QΔp from a consistent pressure convention.
2. Offer a prescribed-speed experiment that returns required voltage/current with winding parameters and a separate fixed-voltage solve only if its coupled residual converges. Track motor copper loss and fan losses separately.
3. Show each port and an energy ledger, including the assumed fan efficiency, on the saved reference machine. Handle disconnected ports and unavailable data.

## Sources to reuse

- Pinned Forge implementation — Reuse the coupled simulation manager, power calculation and domain result contracts. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/src/Simulation/CouplingManager.cpp

## Return to the release owner

- Saved coupled fan/motor study and structured power ledger
- UI comparison against an independent hand-calculated fixture

## Independent acceptance checks

1. At 1000 rpm, Q≈0.141421 m³/s and Δp=60 Pa, air power ≈8.485 W. With assumed fan efficiency 0.5, shaft power ≈16.971 W and torque ≈0.1621 N·m; require <0.2% relative error.
2. For the synthetic DC model with Ke=Kt=0.1 SI and R=1 Ω, electrical input must equal shaft power plus I²R within 0.1%. Disconnecting the shaft invalidates the coupled result.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 084` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 084. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
