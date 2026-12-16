# SZM Forge · Assignment 028 · Test undo, interruption and project restoration

Day 14 · 24 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Reliability engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 028`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Report authored units, model units and measured dimensions after save and reopen where applicable.

## Required inputs

- 008 · Reject dangling project references and recover valid saves
- 010 · Persist CAD documents and expose revision conflicts
- 020 · Assemble the first two-plate joint
- 025 · Invalidate and recompute dependent results

**Mistakes register**  F03, F10. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Keep a saved assembly recoverable across failed edits and interrupted operations.

## Start in these repository paths

- new ui/src/offline/projectPersistence.ts
- new ui/tests/e2e/project-file.spec.ts
- cad_service/documents.py
- new ui/src/store/ProjectContext.persistence.test.tsx

## Implementation

1. Inject canceled imports, failed disk writes and interrupted saves. Exercise undo/redo across placement, hole and material changes.
2. Compare semantic snapshots including IDs, units, revision and stale-result flags before and after recovery.
3. Open both historical and current fixtures and display the operation, failed record and recoverable source when a change is rejected.

## Sources to reuse

- Forge project-file browser tests — Extend existing file picker, save and reopen coverage. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/tests/e2e/project-file.spec.ts

## Return to the release owner

- Fault-injection and undo/redo suite
- Recovery report for historical and current project formats

## Independent acceptance checks

1. Invalid orphan-joint import and failed writes preserve prior recovery content when no change was committed.
2. Undo/redo restores the shape, material and IDs consistently. A stale solver result does not become current after reload.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 028` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 028. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
