# SZM Forge · Assignment 059 · Round-trip the gearbox across independent readers

Day 30 · 09 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Interoperability QA engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 059`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 048 · Compute and label mass, center of mass and inertia
- 053 · Make a tooth change rebuild the housing layout
- 055 · Publish a revisioned engineering BOM

**Mistakes register**  F02, F04. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Verify the assembly model and derived exchange files through readers independent of the Forge UI.

## Start in these repository paths

- cad_service/main.py
- new ui/src/offline/projectPersistence.ts
- new ui/src/offline/usdExport.ts

## Implementation

1. Export the saved assembly as the supported STEP product structure and USD scene plus BOM. Document whether an export carries authored history, names and topology IDs.
2. Measure occurrence bounds, centers and selected shaft distances in an independent reader. Compare with the physical project and record tolerances and reader versions.
3. Repeat after reopening and after the 32-tooth edit. Record individual geometry and transform evidence where a wire-format name can change.

## Sources to reuse

- SZM Forge · exchange.py — Reuse XCAF/STEP exchange fixtures and flattened-history declarations. https://github.com/Enigmaticzain/szm_forge/blob/b823e123b423079952a4eb6fae13742354306248/cad_kernel/exchange.py
- OpenUSD — Read stage units, composed transforms and mesh data outside Forge. https://openusd.org/release/api/index.html

## Return to the release owner

- Exchange acceptance report plus saved local projects and exported files for both variants.
- Independent inspection script and failure cases for unavailable backend or missing geometry.

## Independent acceptance checks

1. Supported exports preserve stage-2 shaft spacing at 68 mm for the 48-tooth layout and 52 mm for the approved 32-tooth layout within 0.05 mm in this fixture.
2. Removing STEP support yields a visible unavailable status. The project file still restores editable feature/part records and the known M8 diameter remains 8 mm.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 059` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 059. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
