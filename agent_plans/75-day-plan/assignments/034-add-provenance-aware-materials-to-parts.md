# SZM Forge · Assignment 034 · Add provenance-aware materials to parts

Day 17 · 27 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Materials engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 034`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 031 · Reconcile the mechanical branches
- 032 · Record redistribution rights for each part source

## User outcome

Calculate mass from an explicitly selected material and reveal uncertainties at the point of use.

## Start in these repository paths

- webui/src/components/MaterialsWorkbench.tsx
- webui/src/data/materials.json
- new ui/src/offline/materials.ts

## Implementation

1. Map existing material IDs to density, units, temperature/range, source and revision. Keep strength and elastic properties independently nullable.
2. Expose material selection on the part recipe and retain overrides per occurrence through a project round trip.
3. Compute mass from a closed solid’s volume and the selected density; distinguish measured supplier mass, calculated mass and unavailable mass in the inspector.

## Sources to reuse

- SZM Forge · materials.json — Reuse existing records after checking each property’s units and source. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/webui/src/data/materials.json
- SZM Forge · BOM_AND_MASS_CONTRACT.md — Carry provenance and completeness into mechanical outputs. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/docs/mechanical/BOM_AND_MASS_CONTRACT.md

## Return to the release owner

- Material adapter and inspector with source/range display.
- Unit, density override and missing-property regression cases.

## Independent acceptance checks

1. A 10 mm cube at an explicitly supplied 7,850 kg/m³ reports 0.00785 kg within its declared mesh tolerance.
2. Changing density changes computed mass only; missing density leaves calculated mass unavailable and preserves the geometric volume.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 034` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 034. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
