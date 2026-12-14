# SZM Forge · Assignment 101 · Commit and undo confirmed assistant edits

Day 51 · 30 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Project transaction engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 101`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 099 · Create revision-bound edit proposals

## User outcome

Apply one approved edit to the correct project revision and make it recoverable.

## Start in these repository paths

- new ui/src/store/ProjectContext.tsx
- new ui/src/store/ProjectContext.persistence.test.tsx
- ai_service/evidence/feature_history.py

## Implementation

1. Accept only validated proposal IDs. Recheck project identity, user confirmation and revision immediately before the write.
2. Group changes and invalidations into a single undoable transaction; make retry after a response timeout idempotent.
3. Persist the audit entry with old/new values, user action, model/provider identity and affected outputs. Show undo and redo in the normal project history.

## Sources to reuse

- new ui/src/store/ProjectContext.tsx — Route commands through the current project authority and its save path. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/store/ProjectContext.tsx
- JSON Patch — Use conditional tests to detect stale expectations. https://www.rfc-editor.org/rfc/rfc6902

## Return to the release owner

- An atomic edit application path and undo/redo controls.
- Regression cases for duplicate delivery, rejection, undo and concurrent edits.

## Independent acceptance checks

1. Two submissions of the same confirmed command generate one logical revision, one change and one audit entry.
2. Edit the gear manually after preview. The old proposal must fail without altering any part; undoing a fresh approved edit restores its original parameters.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 101` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 101. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
