# SZM Forge · Assignment 109 · Compare Pareto alternatives under physical constraints

Day 55 · 03 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Optimization engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 107 · Optimize a small gearbox design space with the real solver

## User outcome

Allow an engineer to choose between lighter and stiffer feasible designs.

## Start in these repository paths

- ai_service/engines/optimization_engine.py
- ai_service/tests/test_group07_optimization.py
- webui/src/components/OptimizationChart.tsx

## Implementation

1. Expose two explicit objectives with units, hard feasibility limits and dependency revisions backed by the verified sweep.
2. Compute the nondominated set for a tractable grid. Compare an optional seeded search with exhaustive results on this small fixture before using it for a larger budget.
3. Let the user select an alternative, inspect trade-offs and preview its parameter diff through the common project command path.

## Sources to reuse

- pymoo — Reuse nondominated sorting or multiobjective algorithms after pinning a compatible dependency. https://pymoo.org/
- Optuna optimization — Compare a budget-limited sampler against the same physics-backed evaluations. https://optuna.readthedocs.io/en/stable/

## Return to the release owner

- A Pareto plot with unit-bearing axes and traceable candidate records.
- A comparison of exhaustive and budget-limited results with timings.

## Independent acceptance checks

1. On the reference grid each displayed point is feasible and nondominated under an independent pairwise check.
2. A deliberately dominated candidate disappears from the frontier, and cancellation leaves completed evaluations available.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 109` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
