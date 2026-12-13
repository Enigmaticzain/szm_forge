# SZM Forge · Assignment 063 · Conserve the applied load in the structural estimator

Day 32 · 11 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Structural implementation agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 063`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 061 · Freeze the input snapshot for each experiment

**Mistakes register**  F07. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Correct F07 in both supported implementations before exposing force-derived stress.

## Start in these repository paths

- new ui/src/offline/structuralSolver.ts
- src/WebAPI/StructuralSolveService.cpp
- new ui/src/services/structuralApi.ts
- webui/src/offline/structuralSolver.ts

## Implementation

1. Replay the 200 kg ladder preset. Trace the offline, native and dashboard call paths and compare the normalization denominators.
2. Compute each member's unnormalized weight once, then distribute load against the common sum. Specify zero-weight and zero-load behavior and share the same fixture between languages.
3. Exercise the normal preset UI, record per-member forces and label the load-sharing method as an estimator.

## Sources to reuse

- Forge implementation — Keep the existing presets and compare the native and JS load-sharing implementations. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/offline/structuralSolver.ts

## Return to the release owner

- Corrected estimator and native parity fixture
- Before/after member-force table and UI observation

## Independent acceptance checks

1. The former 1,944.051764 N ladder total must become 1,962 N within 1e-6 N before display rounding. Repeat with table, chair and unequal members.
2. Permuting member IDs must preserve each member's force. Zero applied load yields zero individual forces and no NaN.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 063` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 063. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
