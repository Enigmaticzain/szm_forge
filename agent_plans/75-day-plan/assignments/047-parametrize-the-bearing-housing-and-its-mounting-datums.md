# SZM Forge · Assignment 047 · Parametrize the bearing housing and its mounting datums

Day 24 · 03 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical CAD engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 047`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 035 · Build a versioned family generator
- 038 · Classify shaft fits from signed tolerance limits
- 042 · Preserve mating references through parametric edits

## User outcome

Build one editable housing around a bearing seat with accessible dimensions, mounting plane and bolt pattern.

## Start in these repository paths

- cad_service/standard_parts.py
- cad_service/documents.py
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Use a sketch and extrusion or the existing kernel adapter to construct one housing with a bearing seat, mounting base and bolt holes.
2. Tie seat diameter, wall thickness, bolt spacing and shoulder position to named recipe parameters and expose them in the feature tree.
3. Bind stable ports for the bearing axis, mounting plane and hole pattern. Attach an M8 fastener from the approved pack to one mounting hole.

## Sources to reuse

- SZM Forge · operations.py — Reuse exact parametric hole, extrusion and boolean features when available. https://github.com/Enigmaticzain/szm_forge/blob/b823e123b423079952a4eb6fae13742354306248/cad_kernel/operations.py
- SZM Forge · PARAMETRIC_COMPONENTS.md — Adapt the existing flange and editable bolt-pattern recipe to the housing. https://github.com/Enigmaticzain/szm_forge/blob/598fcab80079d59fec0410769a9c38b3c7173da1/docs/development/PARAMETRIC_COMPONENTS.md

## Return to the release owner

- A housing family with an editable example in the catalogue.
- Declared mounting datums and regeneration fixtures.

## Independent acceptance checks

1. Changing hole spacing moves both hole axes symmetrically while retaining stable port IDs.
2. An edit that opens the bearing seat through a wall yields a specific invalid-geometry diagnostic and preserves the last valid revision.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 047` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 047. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
