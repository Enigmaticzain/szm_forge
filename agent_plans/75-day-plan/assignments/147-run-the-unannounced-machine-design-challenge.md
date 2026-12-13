# SZM Forge · Assignment 147 · Run the unannounced machine design challenge

Day 74 · 22 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Independent product acceptance lead

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 147`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 140 · Score the AI on sealed cross-domain requests
- 144 · Replay domain evidence on the packaged application
- 145 · Close the mistakes register on the candidate

## User outcome

Demonstrate the full engineering loop when the reviewer changes a design requirement the builders have never seen.

## Start in these repository paths

- agent_plans/roadmap_2026-12-06
- ai_service/solvers/benchmarks/fixtures.py
- new ui/src/offline/projectPersistence.ts

## Implementation

1. Seal a short change request against an existing reference machine, including a numerical acceptance target and one intentional ambiguity. Provide only the user-facing brief to the operator and assistant.
2. From the candidate app inspect the current project, clarify the ambiguous input, propose and approve a scoped edit, solve, compare, check manufacturability and save/reopen. Record all interventions and tool results.
3. Have a second reviewer open the project on another installation, check dimensions and solver results and roll back the design. Include one infeasible requirement as a negative control.

## Sources to reuse

- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md
- Forge architecture contracts — Preserve identity, units and ownership across application, solver and extension boundaries. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md

## Return to the release owner

- A reusable challenge protocol, sealed expected results and product trace.
- A task-by-task decision record showing every intervention and any unsupported step.

## Independent acceptance checks

1. The accepted solution meets the sealed numerical target and physical constraints using sourced values, with no hidden manual file edits.
2. The infeasible variation produces a bounded explanation or request for a changed requirement and leaves the last accepted project intact.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 147` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 147. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
