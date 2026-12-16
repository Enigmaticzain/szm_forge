# SZM Forge · Assignment 025 · Invalidate and recompute dependent results

Day 13 · 23 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Project graph engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 025`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Report authored units, model units and measured dimensions after save and reopen where applicable.

## Required inputs

- 010 · Persist CAD documents and expose revision conflicts
- 015 · Drill a datum-referenced clearance hole
- 019 · Reconcile BOM masses by material and revision
- 024 · Expose an assembly inspector in the desktop UI

## User outcome

Keep BOM, envelope and derived geometry correct when inputs change.

## Start in these repository paths

- new ui/src/store/ProjectContext.tsx
- cad_service/documents.py
- cad_service/main.py
- new ui/src/offline/projectPersistence.ts

## Implementation

1. Associate each derived result with the specific geometry, material, placement and membership revisions it consumes.
2. Invalidate only affected results on edit and reject old results that finish after newer changes.
3. Persist validity state and expose recompute in the inspector after opening a saved project.

## Sources to reuse

- Forge document revisions — Build on CAD revision and derived-mesh checks. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/documents.py

## Return to the release owner

- Dependency-based invalidation and immutable result references
- Race, selective-recompute and reopen regression suite

## Independent acceptance checks

1. Changing density invalidates mass/BOM but preserves solid volume. Moving a part invalidates envelope but preserves mass.
2. Completing an older job after an edit never overwrites the current result or resurrects it after reopen.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 025` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 025. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
