# SZM Forge · Assignment 139 · Measure interactive performance on a large project

Day 70 · 18 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Performance engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 139`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 118 · Profile the complete free local engineering loop
- 134 · Ship a scalable rights-cleared catalogue pack
- 138 · Handoff a machine project between two engineers

## User outcome

Keep a large real project navigable on the stated free local hardware profile.

## Start in these repository paths

- new ui/src/workshop/virtualWorkshop/sceneBuilder.ts
- src/Scene/ComponentCatalog.cpp
- new ui/src/offline/projectPersistence.ts

## Implementation

1. Create repeatable assemblies at 100 and 1,000 occurrences from the reviewed pack. Record unique geometries, detailed threads, joints and asset bytes. Use instances for repeated parts and retain exact detail on inspection/export.
2. Measure first open, peak RAM, orbit frame time, part pick, catalogue query and save using cold and warm runs. Define the hardware and budgets before collecting results.
3. Profile the largest regression and fix or cap the expensive operation in the regular UI. Repeat runs with capped memory and a missing optional GPU path.

## Sources to reuse

- Forge resource budgets — Set separate budgets for CPU-only editing, optional physics and optional inference. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md
- OpenUSD — Independently inspect scene transforms, physical scale and exchanged geometry. https://github.com/PixarAnimationStudios/OpenUSD/tree/002504b4341baec8941d6dd83f6e3c9804f7ed28

## Return to the release owner

- Reproducible fixtures, benchmark script and p50/p95 results by hardware profile.
- A measured before/after change and published supported assembly size.

## Independent acceptance checks

1. Independent QA reproduces the 100- and 1,000-occurrence measurements with environment and sample counts recorded.
2. Selecting a repeated part resolves the correct ID and full detail. The large viewport must not alter the exact exchange geometry or BOM.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 139` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 139. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
