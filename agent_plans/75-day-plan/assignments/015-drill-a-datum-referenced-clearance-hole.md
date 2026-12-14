# SZM Forge · Assignment 015 · Drill a datum-referenced clearance hole

Day 8 · 18 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Feature-history engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 015`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #37](https://github.com/Enigmaticzain/szm_forge/pull/37) is outside the reviewed tree. Do not merge #37 wholesale. Map PlateSpec and PlateHistory to the receiving ExtrusionSpec and stable feature IDs. Demonstrate the 9 mm through-hole across a width and thickness change. Include independent source and receiver fixtures.

## Required inputs

- 013 · Constrain the plate sketch in real units
- 014 · Create an editable plate extrusion on the exact kernel

## User outcome

Keep a centered 9 mm hole attached to a design datum when the plate dimensions change.

## Start in these repository paths

- cad_service/main.py
- cad_service/documents.py
- webui/src/components/CadWorkbench.tsx
- new ui/src/components/geometry/SketchEditor.tsx

## Implementation

1. Reproduce the source-branch hole fixture and adapt the smallest compatible operation to the receiving history contract.
2. Reference the plate’s midplanes/center datum, define a through-all feature, and persist its stable feature ID and diameter.
3. Test recalculation, suppression and reselection after dimensional changes. Highlight missing feature references and invalidate downstream measurements.

## Sources to reuse

- CAD feature-graph candidate — Reuse feature recompute and invalid-reference behavior. https://github.com/Enigmaticzain/szm_forge/tree/b823e123b423079952a4eb6fae13742354306248
- Forge CAD API — Expose the hole through the supported geometry service. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/main.py

## Return to the release owner

- Editable through-hole feature and dependency record
- Recompute/suppress tests with measured diameter and centering

## Independent acceptance checks

1. The 100 × 60 × 6 mm plate loses π × 4.5² × 6 mm³; after changing width to 120 mm the hole remains centered.
2. Suppressing the hole restores the solid plate volume. Deleting its supporting datum flags the feature for repair.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 015` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 015. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
