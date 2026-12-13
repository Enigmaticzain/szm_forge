# SZM Forge · Assignment 005 · Define the canonical part and revision contract

Day 3 · 13 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Project model engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 005`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #43](https://github.com/Enigmaticzain/szm_forge/pull/43) is already in the reviewed tree. Verify before editing. Reuse the arriving #43 part contract. Test both the producer and an independent reader with a stale revision and an invalid unit.

## Required inputs

- 001 · Freeze the working integration base
- 003 · Integrate the reviewed USD and thread repairs

## User outcome

Keep geometry, material, units and revision consistent across project state, CAD documents and future solver jobs.

## Start in these repository paths

- new ui/src/store/ProjectContext.tsx
- new ui/src/offline/projectPersistence.ts
- cad_service/documents.py

## Implementation

1. Extend the existing project and CAD records with stable part instance ID, source identity, revision, unit, coordinate frame and material reference as needed.
2. Define how an authored definition differs from an occurrence. Allow two placements to refer to the same definition without sharing transform state.
3. Publish a small serialized fixture with two occurrences, unit-bearing placements and a result keyed to the shape/material revision. Provide an adapter for the existing project-file format.

## Sources to reuse

- Forge project codec — Extend serialization and migration at the authoritative boundary. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/offline/projectPersistence.ts
- Forge CAD documents — Reuse document identity and revision validation. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/documents.py

## Return to the release owner

- Versioned contract and migration tests
- One fixture consumed by project and CAD adapters

## Independent acceptance checks

1. Changing an occurrence transform leaves the sibling placement unchanged and updates the relevant revision.
2. An old project lacking optional unit metadata preserves its previous interpretation; an unknown future schema refuses a destructive save.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 005` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 005. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
