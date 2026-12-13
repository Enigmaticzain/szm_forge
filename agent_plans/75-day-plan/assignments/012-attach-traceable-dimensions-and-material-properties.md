# SZM Forge · Assignment 012 · Attach traceable dimensions and material properties

Day 6 · 16 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Materials and standards engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 012`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #28](https://github.com/Enigmaticzain/szm_forge/pull/28) is already in the reviewed tree. Verify before editing. Verify #28 after a material edit and restart. An untraceable density cannot silently change mass or BOM.

## Required inputs

- 002 · Build a metrology fixture other agents can run
- 005 · Define the canonical part and revision contract

## User outcome

Make each released dimension or material property traceable to a source, units, range and version.

## Start in these repository paths

- cad_service/standard_parts.py
- src/Assembly/FastenerDataTypes.hpp
- data/knowledge/materials.json
- new ui/src/offline/materials.ts

## Implementation

1. Start with the M8 fixture and its washer and nut. Separate nominal, limit, measured and derived properties in the catalogue schema.
2. Add source revision, unit, property class or grade, material density, applicable temperature range and rights/attribution for any redistributable input. Preserve unknown values explicitly.
3. Expose provenance and chosen density in the part inspector and BOM input. Use the existing materials register for IDs and store a snapshot on the project revision.

## Sources to reuse

- Forge materials data — Reuse existing records and verify property scope before adoption. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/data/knowledge/materials.json
- Mechanical parts and ports — Evaluate the branch’s dimensional records and source metadata. https://github.com/Enigmaticzain/szm_forge/pull/19

## Return to the release owner

- Traceable parameter records for the sample fastener set
- Material/property inspector and fixture data dictionary

## Independent acceptance checks

1. Changing density for a 1,000 mm³ synthetic body from 1,000 to 9,000 kg/m³ changes its computed mass from 0.001 to 0.009 kg.
2. A material missing density remains visibly unknown until a sourced value or explicit assumption is supplied.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 012` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 012. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
