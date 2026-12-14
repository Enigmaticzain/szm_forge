# SZM Forge · Assignment 006 · Repair physical dimensions on DXF import

Day 3 · 13 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Sketch and exchange engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 006`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #35](https://github.com/Enigmaticzain/szm_forge/pull/35) is already in the reviewed tree. Verify before editing. Preserve the #35 physical DXF path. Test two zoom levels, 10 and 100 mm and a one-inch input through save and reopen.

## Required inputs

- 001 · Freeze the working integration base
- 002 · Build a metrology fixture other agents can run

**Mistakes register**  F01. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Import a drawing at physical scale at every viewport size.

## Start in these repository paths

- new ui/src/offline/dxfImport.ts
- new ui/src/ModernApp.tsx
- new ui/src/components/geometry/SketchEditor.tsx
- new ui/src/offline/dxfImport.test.ts

## Implementation

1. Remove the fit-to-view multiplier from sketch model coordinates. Retain unit conversion at a single import boundary.
2. Pass drawing extents to camera fit/zoom and keep authored coordinates or a documented origin transform for re-export.
3. Exercise import, extrusion, save/reopen and remeasurement through the supported UI. Replace tests that enshrine viewport-scaled geometry.

## Sources to reuse

- Forge DXF import — Fix profile-to-segment modeling coordinates. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/offline/dxfImport.ts
- ezdxf units — Verify unit header behavior and unitless input handling. https://ezdxf.readthedocs.io/en/stable/concepts/units.html

## Return to the release owner

- Dimension-preserving import and viewport fitting
- DXF round-trip regression fixtures

## Independent acceptance checks

1. 10 mm and 100 mm squares remain distinct at two viewport sizes; the inch fixture measures 25.4 mm within 0.01 mm.
2. A drawing with absent units prompts for a unit or visibly records the assumption before creating geometry.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 006` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 006. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
