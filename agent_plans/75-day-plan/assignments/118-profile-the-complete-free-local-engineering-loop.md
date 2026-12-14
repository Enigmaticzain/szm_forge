# SZM Forge · Assignment 118 · Profile the complete free local engineering loop

Day 59 · 07 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Performance engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 118`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 105 · Recover incomplete assistant actions without stale results
- 109 · Compare Pareto alternatives under physical constraints
- 110 · Present the virtual workshop at true scale on desktop and WebXR
- 111 · Generate and compare candidate machines from a brief

## User outcome

Give users predictable cost, cancellation and progress when the assistant proposes and verifies a design.

## Start in these repository paths

- ai_service/benchmarking.py
- ai_service/ai/pipeline_engine.py
- ai_service/solvers/jobs.py
- new ui/src/components/AIChatBot.tsx

## Implementation

1. Measure cold/warm project open, retrieval, first model token, candidate generation, CAD rebuild and solve with actual peak memory and worker count.
2. Cache established expensive stages by immutable artifact hash and add cancellation with visible job progress. Set profile-specific defaults from measured results.
3. Provide a low-memory path that retains editing, read tools and quick checks if optional inference or high-fidelity solvers exceed that host’s budget.

## Sources to reuse

- Python resource measurements — Capture process resource measurements and document platform-specific units. https://docs.python.org/3/library/resource.html
- ai_service/benchmarking.py — Extend the existing benchmarks with whole-workflow measurements. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/benchmarking.py

## Return to the release owner

- A cold/warm benchmark report, explicit resource budgets and a small-machine profile.
- Visible cancel/progress states and a cache invalidation test.

## Independent acceptance checks

1. Three repeat runs record median and worst duration with test fixture/hardware identified; varying material invalidates the solve cache.
2. Cancelling a long optional job preserves edits and produces no accepted partial result. A missing GPU retains the local baseline tools.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 118` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 118. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
