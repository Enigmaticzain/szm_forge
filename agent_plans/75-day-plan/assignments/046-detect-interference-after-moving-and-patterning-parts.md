# SZM Forge · Assignment 046 · Detect interference after moving and patterning parts

Day 23 · 02 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Geometry verification engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 046`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 037 · Switch between lightweight and detailed geometry
- 041 · Snap actual part ports in the assembly editor
- 042 · Preserve mating references through parametric edits

**Mistakes register**  F05. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Locate real interference in assembled solids and distinguish contact from penetration.

## Start in these repository paths

- src/Assembly/InterferenceCheck.cpp
- cad_service/main.py
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Transform occurrence bounds into the same world frame and use them for broad-phase pruning.
2. Run an available exact boolean common or an explicitly labelled mesh intersection on shortlisted pairs. Report overlap volume, units, pair IDs, representation and tolerance.
3. Recompute incrementally after a position edit and include patterned occurrences and allowed thread contact in filtering.

## Sources to reuse

- SZM Forge · InterferenceCheck.cpp — Reuse existing collision pair handling. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/src/Assembly/InterferenceCheck.cpp
- SZM Forge · operations.py — Evaluate the exact-kernel common operation on supported solids. https://github.com/Enigmaticzain/szm_forge/blob/b823e123b423079952a4eb6fae13742354306248/cad_kernel/operations.py
- SZM Forge · main.py — Use the current assembly-clash/report service entry points. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/main.py

## Return to the release owner

- Versioned interference report and viewport selection by part pair.
- A suite of translated, touching, separated and patterned boxes.

## Independent acceptance checks

1. Two 10 mm cubes whose centers are 8 mm apart along x overlap by 200 mm³; touching faces at 10 mm have zero positive-volume overlap within declared tolerance.
2. Translating the whole assembly preserves overlap volumes; rotating a non-cubic occurrence updates its world bounds and pair list.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 046` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 046. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
