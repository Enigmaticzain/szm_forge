# SZM Forge · Assignment 036 · Specify and inspect a full thread profile

Day 18 · 28 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Fastener specialist

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 036`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 033 · Version family definitions and individual occurrences
- 034 · Add provenance-aware materials to parts

## User outcome

Let a user inspect what is actually defined for a bolt or nut, including values a simple fastener model omits.

## Start in these repository paths

- cad_service/standard_parts.py
- webui/src/components/CadWorkbench.tsx
- src/Assembly/FastenerDataTypes.hpp

## Implementation

1. Add signed hand, starts, pitch, lead, major/pitch/minor diameters, included flank angle, crest/root flats or radius, thread length, fit class and profile revision to the engineering record.
2. Define thread width at a stated reference diameter and identify its axial measurement direction. Draw a dimensioned axial section with a legend for nominal, limit and measured values.
3. Load the supported external and internal M8 profiles through the same typed schema. Use a labelled synthetic two-start fixture to exercise lead independently from pitch.

## Sources to reuse

- SZM Forge · standard_parts.py — Use _thread_profile and _helical_sweep as implementation seams. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/standard_parts.py
- SZM Forge · PART_PORT_CONTRACT.md — Extend thread-port compatibility while preserving existing designation and pitch fields. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/docs/mechanical/PART_PORT_CONTRACT.md

## Return to the release owner

- Editable thread record and dimensioned section inspector.
- M8 and two-start reference fixtures with independently computed checks.

## Independent acceptance checks

1. Single-start M8 coarse shows 1.25 mm pitch and lead, whereas the synthetic two-start 1.25 mm pitch fixture reports 2.50 mm lead.
2. An unknown root radius is labelled unknown; reject inverted diameter order or a positive nominal profile with zero pitch.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 036` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 036. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
