# SZM Forge · Assignment 112 · Connect DFM findings to revisioned engineering changes

Day 56 · 04 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Manufacturing workflow engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 112`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 101 · Commit and undo confirmed assistant edits
- 102 · Evaluate geometric design-for-manufacture rules
- 104 · Export a dimensioned manufacturing drawing
- 106 · Simulate a plate toolpath against stock and fixtures

## User outcome

Let a user correct a manufacturing issue, then regenerate the drawing and simulation together.

## Start in these repository paths

- ai_service/manufacturing_pipeline.py
- new ui/src/components/ManufacturingDashboard.tsx
- new ui/src/store/ProjectContext.tsx

## Implementation

1. Trace a failing access rule to a specific bore and tool/profile using stable IDs. Offer a bounded geometry or tooling proposal with the expected measurable improvement.
2. Apply the selected change through the common confirmation transaction. Rebuild the drawing and replay only the affected process checks and toolpath.
3. Package the revisioned drawing, BOM, setup sheet and virtual inspection results in one manufacturing handoff. Preserve older artifacts under their original revision.

## Sources to reuse

- ai_service/manufacturing_pipeline.py — Drive the handoff from the existing process validator. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/manufacturing_pipeline.py
- FreeCAD — Validate one exported drawing or process artifact in a second engineering application. https://github.com/FreeCAD/FreeCAD

## Return to the release owner

- An editable DFM-to-repair workflow and versioned handoff.
- A verification fixture where changing tool reach clears one reported failure.

## Independent acceptance checks

1. The accepted edit removes the original violation; drawing, BOM, CAM study and setup sheet list the same new revision.
2. Undo restores the old geometry and finding; reopening a prior package shows its original measurements.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 112` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 112. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
