# SZM Forge · Assignment 102 · Evaluate geometric design-for-manufacture rules

Day 51 · 30 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Manufacturing geometry engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 100 · Define measured manufacturing profiles

## User outcome

Measure tool access, hole depth and fixture conflicts on the actual reference geometry.

## Start in these repository paths

- ai_service/manufacturing_pipeline.py
- cad_service/main.py
- ai_service/tests/test_group11_manufacturing.py

## Implementation

1. Extract authoritative hole/plate dimensions and placement from the CAD adapter and join them to the machine profile used by this study.
2. Implement a bounded rule set for supported cylindrical holes and axis-aligned plate faces: tool reach, travel, and clearance to the fixture envelope. Mark unsupported surface/topology cases indeterminate.
3. Display each warning against the affected feature ID with measured value, threshold, unit and recommended design change. Reevaluate after parameter edits.

## Sources to reuse

- ai_service/manufacturing_pipeline.py — Replace unconditional assumed checks for the supported plate family. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/manufacturing_pipeline.py
- Open CASCADE documentation — Use analytic face types and measured solid bounds for supported cases. https://dev.opencascade.org/doc/overview/html/

## Return to the release owner

- Three executable geometric DFM rules and UI overlays.
- Paired feasible/infeasible mounting-plate projects with expected rule values.

## Independent acceptance checks

1. A 12 mm deep bore exceeds a 10 mm usable reach by 2 mm; increasing reach to 15 mm clears only that rule.
2. An unrecognized undercut yields indeterminate and no green tool-access verdict; a moved fixture changes its overlap result.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 102` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
