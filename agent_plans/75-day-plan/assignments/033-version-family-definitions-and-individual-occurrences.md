# SZM Forge · Assignment 033 · Version family definitions and individual occurrences

Day 17 · 27 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Project model engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 033`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 031 · Reconcile the mechanical branches
- 032 · Record redistribution rights for each part source

## User outcome

Keep one reusable family definition while preserving each placed part’s identity and material overrides.

## Start in these repository paths

- new ui/src/offline/projectPersistence.ts
- cad_service/documents.py
- src/Assembly/AssemblyGraph.cpp

## Implementation

1. Represent family ID, definition revision and normalized parameters separately from occurrence UUID, transform and instance overrides.
2. Adapt one PR #19 part and one editable recipe to that record, including explicit source units. Persist the recipe and a content key for derived previews.
3. Migrate a historical project fixture by preserving its static geometry and unit provenance when a family cannot be identified.

## Sources to reuse

- SZM Forge · Persistence.cpp — Reuse assembly serialization and occurrence/reference semantics. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Persistence.cpp
- SZM Forge · PARAMETRIC_COMPONENTS.md — Use the existing compact recipe lifecycle, including detach-on-edit behavior. https://github.com/Enigmaticzain/szm_forge/blob/598fcab80079d59fec0410769a9c38b3c7173da1/docs/development/PARAMETRIC_COMPONENTS.md

## Return to the release owner

- A versioned family/occurrence codec and migration fixture.
- A normal project-file round-trip test with two instances of one bolt.

## Independent acceptance checks

1. Two occurrences retain different UUIDs and poses while resolving to the same definition revision after reopen.
2. An unknown future family revision leaves the original file intact and shows the affected occurrence ID.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 033` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 033. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
