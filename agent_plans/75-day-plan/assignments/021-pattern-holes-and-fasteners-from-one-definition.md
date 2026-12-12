# SZM Forge · Assignment 021 · Pattern holes and fasteners from one definition

Day 11 · 21 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Mechanical feature engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 015 · Drill a datum-referenced clearance hole
- 017 · Represent thread geometry and mating limits
- 020 · Assemble the first two-plate joint

## User outcome

Create repeated mounting positions with shared definitions and independently identifiable occurrences.

## Start in these repository paths

- cad_service/main.py
- cad_service/documents.py
- src/Assembly/AssemblyGraph.cpp
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Represent a linear two-position pattern by pitch and parent definition ID. Assign stable IDs to the two occurrences.
2. Link the holes and hardware locations to its parameters. Regenerate transforms, quantity and revision on pitch changes.
3. Support suppressing one occurrence while preserving the other ID across save and reopen.

## Sources to reuse

- Forge assembly patterns — Reuse the existing placement expansion and pattern API. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/main.py

## Return to the release owner

- Shared-definition pattern and occurrence commands
- Saved two-position fixture and parameter-edit regression

## Independent acceptance checks

1. A two-position pattern at 40 mm measures 40 mm between axes. Changing pitch to 45 mm updates geometry and the report.
2. Suppressing the second occurrence reduces quantity to one without changing the first ID or source definition.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 021` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
