# SZM Forge · Assignment 089 · Exercise revisions, invalid jobs and replay on both machines

Day 45 · 24 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Cross-domain QA agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 089`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 079 · Solve a gearbox mounting load case
- 083 · Inspect governed results across workspaces
- 084 · Close the motor–shaft–fan power balance
- 085 · Expose uncertainty and local design sensitivity
- 088 · Publish reusable engineering result evidence for the AI

## User outcome

Prove that changes in the authoring UI invalidate exactly the dependent engineering results.

## Start in these repository paths

- new ui/src/components/SimulationWorkspace.tsx
- new ui/src/offline/projectPersistence.ts
- ai_service/solvers/jobs.py
- tests/test_shared_simulation_fixes.cpp

## Implementation

1. Drive the saved gearbox and fan via the actual desktop web surface. Run one eligible solve on each and record revision, output and display value.
2. Change tooth count or bracket load and then duct resistance or motor voltage. Verify each dependency invalidates the right results, run again, export and reopen.
3. Exercise one cancelled remote job, one absent binary and one malformed results file. Compare the reopened project and result provenance in a fresh profile.

## Sources to reuse

- Playwright assertions — Reuse Playwright context isolation, downloads and visible assertions. https://playwright.dev/docs/test-assertions

## Return to the release owner

- Executable two-project end-to-end regression
- Evidence bundle with input snapshots, result IDs, screenshots and native job logs

## Independent acceptance checks

1. The older result remains searchable with its old revision, while the fresh project view labels it stale. A rerun must attach to the new revision only.
2. After reopening, display units and values must match the exported record within its declared precision. A failed solve leaves valid history intact.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 089` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 089. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
