# SZM Forge · Assignment 007 · Normalize mixed-unit viewport operations

Day 4 · 14 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Desktop geometry engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 007`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #25](https://github.com/Enigmaticzain/szm_forge/pull/25) is outside the reviewed tree. PR #25 contains a blocker report. After 003 and 005 pass, start from their combined receiving revision. Test actual ray picking at two zoom levels and +50 mm edits. A screenshot alone cannot prove the stored coordinate.

## Required inputs

- 003 · Integrate the reviewed USD and thread repairs
- 005 · Define the canonical part and revision contract

## User outcome

Make selection, distance, placement and editing agree with exported dimensions for mixed imported and manual parts.

## Start in these repository paths

- new ui/src/components/BodyDesign/InteractivePartEditor.tsx
- new ui/src/components/BodyDesign/ComponentDesignView.tsx
- new ui/src/offline/usdExport.ts
- new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx

## Implementation

1. Convert each tagged part into a common display frame at the scene boundary while retaining its authored numbers in storage.
2. Make gizmo movement, measurements and inspector edits convert back through the same boundary. For booleans, transform operands into one frame or disable unsupported mixed-unit operations explicitly.
3. Trace a manual 100 mm cube and an imported 10 mm cube through rendering and translation. Warn before editing legacy objects whose unit is unknown.

## Sources to reuse

- Three.js scene transforms — Use object-to-world transforms and ray selection in one display frame. https://threejs.org/docs/
- Forge part editor — Adapt the existing rendering path instead of adding a second scene. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/BodyDesign/InteractivePartEditor.tsx

## Return to the release owner

- Shared viewport conversion and picking tests
- Mixed-unit browser demonstration with measured extents

## Independent acceptance checks

1. The width ratio measured in the viewport is 10:1 at two zoom levels and matches the USD export.
2. Moving a metre-tagged part by 50 mm in the inspector changes its stored coordinate by 0.05; a failed mixed-unit operation preserves both sources.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 007` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 007. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
