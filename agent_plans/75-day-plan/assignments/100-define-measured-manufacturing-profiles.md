# SZM Forge · Assignment 100 · Define measured manufacturing profiles

Day 50 · 29 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Manufacturing engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 100`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 060 · Accept the editable functional gearbox
- 090 · Accept the gearbox and fan reference experiments

## User outcome

Represent the virtual process envelope for the mounting plate and gearbox housing.

## Start in these repository paths

- ai_service/manufacturing_pipeline.py
- ai_service/tests/test_group11_manufacturing.py
- new ui/src/components/ManufacturingDashboard.tsx

## Implementation

1. Inspect the current validator and label unsupported rules such as assumed tool access. Replace global thresholds with a revisioned machine, stock, tool and fixture profile.
2. Record stock dimensions, work coordinate origin, cutter diameter/reach, permissible axis travel and material source. Keep fixture clearances and tolerances explicit.
3. Add editable local profiles for a representative plate setup and an intentionally incompatible setup. Persist their IDs with every DFM study.

## Sources to reuse

- ai_service/manufacturing_pipeline.py — Replace broad hard-coded advice with fixture-bound profile values. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/manufacturing_pipeline.py
- FreeCAD CAM documentation — Use documented CAM stock/tool/job concepts as interoperability references; verify installed release behavior. https://www.freecad.org/

## Return to the release owner

- A typed manufacturing profile, two fixtures and profile UI.
- A round-trip study record keyed to model and machine revisions.

## Independent acceptance checks

1. A 120 × 80 mm stock profile displays and saves correctly under millimetre and metre project views.
2. A cutter with missing diameter or insufficient travel yields an explicit unavailable/incompatible rule before analysis.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 100` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 100. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
