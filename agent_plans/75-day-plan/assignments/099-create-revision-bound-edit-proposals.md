# SZM Forge · Assignment 099 · Create revision-bound edit proposals

Day 50 · 29 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Project command engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 099`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 096 · Translate requests into reviewable design requirements
- 097 · Expose read-only engineering tools with typed results

## User outcome

Show exactly which CAD parameters and dependent results an AI proposes to change.

## Start in these repository paths

- new ui/src/store/ProjectContext.tsx
- ai_service/evidence/feature_history.py
- ai_service/evidence/spec_builder.py

## Implementation

1. Represent an edit as a typed command carrying base revision, old/new value and unit, affected stable IDs, preconditions and an inverse operation.
2. Preview a change from 48 to 32 teeth without updating the live project. Ask the authoritative assembly model which derived results would become stale.
3. Render a dimensional before/after comparison with links to requirements and the impact list; persist the proposal separately from accepted design state.

## Sources to reuse

- ai_service/evidence/feature_history.py — Reuse project history semantics and the existing change trail. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/evidence/feature_history.py
- JSON Patch — Use test-before-replace semantics where appropriate and preserve domain validation. https://www.rfc-editor.org/rfc/rfc6902

## Return to the release owner

- A typed proposal schema and preview widget.
- A persisted two-revision gear-edit fixture.

## Independent acceptance checks

1. Preview leaves geometry, BOM, solver cache and revision unchanged.
2. The proposal identifies the correct output gear, displays 48 → 32 teeth, and rejects a negative or fractional tooth count.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 099` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 099. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
