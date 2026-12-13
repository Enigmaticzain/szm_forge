# SZM Forge · Assignment 040 · Install and roll back verified library packs

Day 20 · 30 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Library release engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 040`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 032 · Record redistribution rights for each part source
- 033 · Version family definitions and individual occurrences
- 035 · Build a versioned family generator

## User outcome

Grow the library in independently downloadable packs without breaking older designs.

## Start in these repository paths

- cad_service/documents.py
- cad_service/main.py
- new ui/src/offline/projectPersistence.ts

## Implementation

1. Create a versioned pack format with manifest, source-license references, hashes, supported schema interval and dependency list.
2. Stage and validate the complete pack before switching the local catalogue index. Keep the previous permitted version when referenced by an open design.
3. Expose installation size, variant count, provenance coverage and per-family test coverage before enabling the pack.

## Sources to reuse

- Python importlib.resources — Read installed package data without relying on machine-local paths. https://docs.python.org/3/library/importlib.resources.html
- SZM Forge · documents.py — Connect atomic catalogue resolution to the project document workflow. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/documents.py

## Return to the release owner

- Install/upgrade/rollback flow for a compact curated pack.
- Two version fixtures and interrupted-install tests.

## Independent acceptance checks

1. A project pinned to v1 opens with original geometry after v2 is installed.
2. A truncated pack and a byte-changed mesh are rejected before index replacement. Reinstalling an identical pack leaves variant counts unchanged.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 040` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 040. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
