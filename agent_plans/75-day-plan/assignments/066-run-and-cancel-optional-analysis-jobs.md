# SZM Forge · Assignment 066 · Run and cancel optional analysis jobs

Day 33 · 12 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Solver lifecycle agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 066`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 061 · Freeze the input snapshot for each experiment
- 062 · Recover and lock the real solver fixtures

## User outcome

Give expensive solvers a distinct running, failed, cancelled and completed state.

## Start in these repository paths

- ai_service/solvers/jobs.py
- ai_service/solvers/service.py
- ai_service/solvers/registry.py
- new ui/src/components/SimulationWorkspace.tsx

## Implementation

1. Connect the solver-pack discovery result to the existing job lifecycle. Assign each run a workspace, deadline and captured output.
2. Add progress, cancellation and retry handling to the workbench. Reuse immutable result storage and snapshot IDs from task 61.
3. Persist a completion manifest only after process exit, output validation and commit. Retain bounded failure diagnostics and cleanup temporary files.

## Sources to reuse

- Forge implementation — Extend the existing Python job and service lifecycle. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/jobs.py

## Return to the release owner

- Cancelable analysis job with isolated work directory
- UI states and integration test with a bounded test worker

## Independent acceptance checks

1. Cancel a running worker and verify its process exits, the UI shows cancelled and no completed field is attached.
2. Retry the same input after a worker failure. A late completion from the failed attempt cannot replace the successful result.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 066` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 066. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
