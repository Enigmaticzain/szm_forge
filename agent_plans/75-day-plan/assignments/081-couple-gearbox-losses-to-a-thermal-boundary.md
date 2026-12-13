# SZM Forge · Assignment 081 · Couple gearbox losses to a thermal boundary

Day 41 · 20 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Thermal coupling agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 081`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 060 · Accept the editable functional gearbox
- 072 · Validate steady heat transfer and heat balance
- 077 · Turn gearbox operation into bearing loads

## User outcome

Turn the declared efficiency assumption into a traceable heat source.

## Start in these repository paths

- src/Simulation/CouplingManager.cpp
- ai_service/solvers/thermal.py
- new ui/src/components/mechanical/gearboxOperatingPoint.ts

## Implementation

1. Read shaft power and declared efficiency at the same operating point. Calculate aggregate loss and require explicit allocation fractions for heat-producing components.
2. Connect that heat source to a lumped housing thermal resistance or a supported wall model. Label boundary temperature, heat split and steady-state assumption.
3. Return a power ledger with input, shaft output, heat and residual. Recompute after a speed, torque or efficiency edit.

## Sources to reuse

- Pinned Forge implementation — Reuse the gearbox result and existing thermal solver ports. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/src/Simulation/CouplingManager.cpp

## Return to the release owner

- Mechanical-to-thermal study adapter
- Editable gearbox heat ledger and synthetic housing fixture

## Independent acceptance checks

1. At 1440 rpm, 10 N·m and efficiency 0.95, aggregate loss is about 75.398 W, within 0.01 W. Efficiency 1 produces zero loss.
2. With a synthetic 0.2 K/W resistance and all loss assigned to the housing, rise is about 15.08 K. Reject allocation fractions whose sum differs from one.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 081` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 081. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
