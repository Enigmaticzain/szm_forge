# SZM Forge · Assignment 145 · Close the mistakes register on the candidate

Day 73 · 21 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Quality lead

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 145`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 030 · Accept the bolted plate from a fresh installation
- 060 · Accept the editable functional gearbox
- 090 · Accept the gearbox and fan reference experiments
- 120 · Accept the requirement-to-verified-design workflow
- 140 · Score the AI on sealed cross-domain requests
- 141 · Prove the free offline install and optional packs
- 142 · Run a supervised first-use workshop

**Mistakes register**  F01, F02, F03, F04, F05, F06, F07, F08, F09, F10. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Give each known defect a current disposition backed by an independent check on the build people will receive.

## Start in these repository paths

- agent_plans/roadmap_2026-12-06
- new ui/src/offline/projectPersistence.ts
- ai_service/solvers/benchmarks/fixtures.py

## Implementation

1. Replay the documented minimal fixtures for F01 through F10 through the relevant paths. For F09 pin the evaluator revision. For F10 use an old malformed save and verify the recovery behavior.
2. Record base, candidate, exact fixture, expected and observed result, and reviewer. Link any recurrence to its original assignment and attach the changed regression.
3. Resolve pilot and cross-domain blockers on scoped branches or explicitly disable affected capabilities. Build a fresh candidate after fixes and rerun the affected gate and one adjacent end-to-end path.

## Sources to reuse

- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md
- Forge architecture contracts — Preserve identity, units and ownership across application, solver and extension boundaries. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md

## Return to the release owner

- Updated mistakes register, regression logs and affected candidate hashes.
- Disposition for every original defect and every release-blocking pilot issue.

## Independent acceptance checks

1. Ten of ten original records have a replay result or an explicitly disabled/inapplicable capability with the rationale and a gate decision.
2. Any open issue that corrupts dimensions, changes an unapproved design, hides wrong physics or loses project data blocks its affected shipping path.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 145` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 145. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
