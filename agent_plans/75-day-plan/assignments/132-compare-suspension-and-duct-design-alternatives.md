# SZM Forge · Assignment 132 · Compare suspension and duct design alternatives

Day 66 · 14 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Vehicle dynamics engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 132`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 109 · Compare Pareto alternatives under physical constraints
- 123 · Measure suspension motion against a second solver
- 125 · Expose a suspension load-transfer experiment
- 126 · Qualify the duct flow solver against measurements

## User outcome

Select a feasible suspension or cooling variant under a changed packaging requirement and quantify what it costs in performance.

## Start in these repository paths

- src/Assembly/KinematicSolver.cpp
- ai_service/solvers/fluids.py
- ai_service/engines/optimization_engine.py

## Implementation

1. Freeze baseline travel, clearance, camber and pressure-drop requirements. Choose one editable pickup and one permitted duct dimension with bounded ranges.
2. Run at least three feasible alternatives and one deliberately infeasible case. Map each result to its own geometry, solver deck and operating case. Keep separate objectives in their own units.
3. Expose the trade-off table on the project, let the designer pick a variant, then reopen and reproduce its result with the independent reviewer.

## Sources to reuse

- Project Chrono — Replay the same hardpoints in an independent multibody implementation. https://github.com/projectchrono/chrono/tree/70b583c698292a446f291f2e7d26dc0e83e04a61
- OpenMDAO — Use a small component/driver example as a cross-check for constrained sweeps. https://github.com/OpenMDAO/OpenMDAO/tree/cf04a4e798f21a7e0a2022a313bf0949d7627bb1

## Return to the release owner

- Two saved alternatives and a rejected design with reasons.
- A comparison table with inputs, outputs, uncertainty and a reversible selection.

## Independent acceptance checks

1. The infeasible variant remains excluded even if it optimizes one objective.
2. A fresh solve on the selected variant reproduces its reported design metrics within the predeclared repeatability limit.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 132` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 132. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
