# SZM Forge · Assignment 061 · Freeze the input snapshot for each experiment

Day 31 · 10 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Simulation API agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 061`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 030 · Accept the bolted plate from a fresh installation
- 060 · Accept the editable functional gearbox

## User outcome

Tie every numerical result to the exact project state that produced it.

## Start in these repository paths

- ai_service/solvers/contracts.py
- ai_service/solvers/jobs.py
- new ui/src/store/ProjectContext.tsx

## Implementation

1. Inspect SolveContext, snapshot hashing and SolverResult. List the missing CAD revision, material-property revision, coordinate frame, units and boundary-condition references.
2. Create a versioned adapter from one saved gearbox project and one plate project to immutable solve inputs. Hash canonical normalized physics inputs and retain the original authored-unit record.
3. Save a fixture and bind the snapshot ID to the job submission and result read endpoint. Use the same contract in all domain adapters.

## Sources to reuse

- Forge implementation — Extend the existing provenance and quality contracts; reuse their canonical hash. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/contracts.py

## Return to the release owner

- Versioned solve-input adapter and schema
- Small gearbox and plate snapshot examples with expected digest and field mapping

## Independent acceptance checks

1. Reload the same project twice and assert equal input digests. Change load or material revision and assert a different digest.
2. Changing an unrelated view preference must preserve the physics digest. Reject a boundary set pointing to another CAD revision.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 061` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 061. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
