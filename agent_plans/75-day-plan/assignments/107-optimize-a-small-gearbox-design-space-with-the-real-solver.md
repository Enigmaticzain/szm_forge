# SZM Forge · Assignment 107 · Optimize a small gearbox design space with the real solver

Day 54 · 02 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Optimization engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 107`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 090 · Accept the gearbox and fan reference experiments
- 103 · Let the AI launch a real solver job

## User outcome

Find feasible design choices using actual model outputs and an inspectable baseline.

## Start in these repository paths

- ai_service/engines/optimization_engine.py
- ai_service/tests/test_group07_optimization.py
- ai_service/solvers

## Implementation

1. Select two bounded design variables such as shaft diameter and housing wall thickness. Bind them to parameter IDs and define dimensions, load case, constraints and minimization of mass.
2. Replace the demonstration objective with CAD mass plus a verified solver-derived constraint. Cache results by complete input revision, solver version and settings.
3. Run a small fixed grid to establish the feasible set before introducing any search library. Show rejected candidates and failed solves separately.

## Sources to reuse

- ai_service/engines/optimization_engine.py — Use the objective-function extension point and isolate its demonstration default from engineering output. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/engines/optimization_engine.py
- SciPy optimization — Compare simple bounded methods to the reproducible grid baseline. https://docs.scipy.org/doc/scipy/reference/optimize.html

## Return to the release owner

- A solver-backed parameter sweep and result table.
- A saved baseline and independently rerunnable best-feasible candidate.

## Independent acceptance checks

1. Rebuilding the winning candidate directly reproduces mass and governing response within the respective CAD and solver tolerances.
2. An infeasible or failed candidate remains visible with reason and never wins by receiving a default low numeric objective.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 107` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 107. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
