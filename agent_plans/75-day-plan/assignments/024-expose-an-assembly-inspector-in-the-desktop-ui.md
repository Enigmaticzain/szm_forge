# SZM Forge · Assignment 024 · Expose an assembly inspector in the desktop UI

Day 12 · 22 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Desktop workflow engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 024`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Report authored units, model units and measured dimensions after save and reopen where applicable.

## Required inputs

- 010 · Persist CAD documents and expose revision conflicts
- 018 · Compute assembly bounds in the world frame
- 019 · Reconcile BOM masses by material and revision
- 020 · Assemble the first two-plate joint

## User outcome

Present assembly dimensions, material, mass and clashes for the same project revision and occurrence.

## Start in these repository paths

- new ui/src/ModernApp.tsx
- new ui/src/store/ProjectContext.tsx
- new ui/src/components/ProjectHierarchy.tsx
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Map the dashboard reporting API and desktop project selection onto a shared request/response boundary.
2. Link part selection to the matching BOM row and show unit-aware measurements, material and revision status.
3. Connect unavailable-service and failed-calculation states to visible controls while preserving local authoring state.

## Sources to reuse

- Forge CAD workbench — Reuse service payloads and existing report semantics. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/webui/src/components/CadWorkbench.tsx

## Return to the release owner

- Linked desktop assembly inspector
- Browser regression for selection, editing and service failure

## Independent acceptance checks

1. Picking the second placed cube highlights that exact occurrence and shows the same world bounds and mass as the report.
2. Stopping the optional CAD service preserves project navigation and marks its report unavailable or stale.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 024` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 024. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
