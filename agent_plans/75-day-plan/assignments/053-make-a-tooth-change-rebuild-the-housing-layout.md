# SZM Forge · Assignment 053 · Make a tooth change rebuild the housing layout

Day 27 · 06 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Design-history engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 053`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 042 · Preserve mating references through parametric edits
- 047 · Parametrize the bearing housing and its mounting datums
- 051 · Construct the physical gearbox in the normal editor
- 052 · Drive the gearbox by an input shaft

## User outcome

Expose the geometric consequences of changing the final gear from 48 to 32 teeth.

## Start in these repository paths

- new ui/src/components/mechanical/gearTrainModel.ts
- src/Assembly/AssemblyGraph.cpp
- cad_service/main.py
- new ui/src/offline/projectPersistence.ts

## Implementation

1. Edit the output gear through the normal property command and invalidate its prior mesh, motion result and dependent mates.
2. Generate a compatible output-shaft layout as an explicit project change. Keep the original layout available for comparison or undo, including the bearing seats.
3. Distinguish reconfiguring a parametric housing from replacing a gear in an existing fixed-center housing. Record the resulting gap or interference.

## Sources to reuse

- SZM Forge · test_mechanical_gearbox_03d.cpp — Reuse the tested reference center distances of 68 mm and 52 mm for module-2 z20/z48 and z20/z32 pairs. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/tests/test_mechanical_gearbox_03d.cpp
- SZM Forge · projectPersistence.ts — Keep both source and edited states restorable. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/offline/projectPersistence.ts

## Return to the release owner

- Regenerated 32-tooth variant with a reviewable dependent-change list.
- Regression for fixed-center failure, parametric repositioning and undo.

## Independent acceptance checks

1. The declared unshifted pitch-center distance changes by 16 mm; the redesigned output gear, shaft and bearing datums move together.
2. In the fixed original housing the fixture reports an incompatible mesh until the user approves a layout edit. Undo restores the original tooth count, center distance and active mating state.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 053` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 053. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
