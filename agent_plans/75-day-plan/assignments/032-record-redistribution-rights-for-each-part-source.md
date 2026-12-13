# SZM Forge · Assignment 032 · Record redistribution rights for each part source

Day 16 · 26 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Library data engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 032`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 030 · Accept the bolted plate from a fresh installation

## User outcome

Let users and distributors see which definitions, meshes and data they may reuse commercially.

## Start in these repository paths

- cad_service/standard_parts.py
- data/knowledge/standards.json
- cad_service/main.py

## Implementation

1. Add provenance fields for author, upstream URL, revision, file hash, SPDX expression or documented terms, attribution, allowed uses and review state to the catalogue ingestion path.
2. Inspect source, asset and dataset licenses independently. Store a citation to standard/edition; import tables or drawings only with documented redistribution rights. Provide an original synthetic family for contract tests.
3. Implement a filter in the pack exporter and generate the notice file from included records. Unreviewed content stays outside distributable packs while its citation remains available.

## Sources to reuse

- SPDX License List — Normalize identifiers and retain full texts/notices when required. https://spdx.org/licenses/
- SZM Forge · PART_PORT_CONTRACT.md — Extend the existing source keys and provenance labels. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/docs/mechanical/PART_PORT_CONTRACT.md

## Return to the release owner

- Machine-readable part-source manifest and generated NOTICE file.
- Pack-builder tests that exercise permitted, ambiguous and noncommercial records.

## Independent acceptance checks

1. A fixture with one redistributable definition and two restricted/unknown assets exports exactly the approved bytes and their attribution.
2. A changed asset hash or absent license evidence invalidates its existing approval; a citation alone never grants rights.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 032` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 032. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
