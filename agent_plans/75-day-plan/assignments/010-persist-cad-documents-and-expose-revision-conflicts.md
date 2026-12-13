# SZM Forge · Assignment 010 · Persist CAD documents and expose revision conflicts

Day 5 · 15 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  CAD persistence engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 010`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #32](https://github.com/Enigmaticzain/szm_forge/pull/32) is already in the reviewed tree. Verify before editing. Check the #32 persistence work with the #29 extrusion schema. Save a historical fixture, attempt a stale write and reopen the last valid version.

## Required inputs

- 004 · Qualify the exact CAD kernel runtime
- 005 · Define the canonical part and revision contract
- 008 · Reject dangling project references and recover valid saves

## User outcome

Let a user change a part safely across two sessions and preserve its source definition on disk.

## Start in these repository paths

- cad_service/documents.py
- cad_service/main.py
- webui/src/components/CadWorkbench.tsx
- tests/test_cad_service_contract.py

## Implementation

1. Use the existing DocumentStore API to open, edit and save the fixture from the CAD workbench with an expected revision.
2. On successful edit, mark derived meshes and measurement results stale. Keep authored feature data and material identity in the durable record.
3. Handle a simultaneous edit with reload or explicit reapply. Apply a failed write in a temporary test directory and verify the previous document remains recoverable.

## Sources to reuse

- Forge document store — Build on the existing on-disk format, revisions and atomic writes. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/documents.py
- CAD workbench — Connect revision conflict feedback to the editing surface. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/webui/src/components/CadWorkbench.tsx

## Return to the release owner

- Revision-aware save/reopen flow
- Two-session conflict and interrupted-write tests

## Independent acceptance checks

1. A stale second editor gets a conflict while the first editor’s 6→8 mm change persists after restart.
2. A failed write or failed geometry build preserves the last valid definition and exposes its revision.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 010` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 010. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
