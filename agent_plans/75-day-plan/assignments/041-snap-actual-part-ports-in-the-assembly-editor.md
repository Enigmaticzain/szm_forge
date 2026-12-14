# SZM Forge · Assignment 041 · Snap actual part ports in the assembly editor

Day 21 · 31 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Assembly interaction engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 041`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 033 · Version family definitions and individual occurrences
- 038 · Classify shaft fits from signed tolerance limits

## User outcome

Place a shaft into a bearing using the same physical interfaces consumed by the solver.

## Start in these repository paths

- src/Assembly/AttachmentManager.cpp
- new ui/src/components/BodyDesign/AssemblyView.tsx
- src/Assembly/AssemblyGraph.cpp

## Implementation

1. Port the tested PR #19 snap transform through the existing placement command. Read the two part-local port frames and compose their world pose once.
2. Show candidate port IDs, compatibility and translation/rotation changes in a preview. Commit the placement as a single undoable transaction.
3. Keep a valid unsnapped state if a required mate fails. Store instance and port references plus the snap transform in the project.

## Sources to reuse

- SZM Forge · Snap.cpp — Use the tested frame-alignment operations. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Snap.cpp
- SZM Forge · PlacementHistory.cpp — Reuse reversible placement history rather than recreating it in the view. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/PlacementHistory.cpp

## Return to the release owner

- Clickable port highlight and placement command in the normal assembly UI.
- Two-pose round-trip and undo/redo test.

## Independent acceptance checks

1. A rotated/translated bearing frame accepts its compatible shaft with coincident centers and axes within 1 µm and 0.01° on the fixture.
2. Select an oversized journal and confirm the target stays fixed, the project revision is unchanged and the UI names the failed fit.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 041` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 041. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
