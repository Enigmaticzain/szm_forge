# SZM Forge · Assignment 049 · Resolve the two gearbox definitions

Day 25 · 04 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical integration engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 043 · Expose fixed, revolute and prismatic joints
- 045 · Validate keys, keyways and bearing seats

## User outcome

Ensure the physical gearbox, schematic and operating study all read the same tooth counts and shaft graph.

## Start in these repository paths

- new ui/src/components/mechanical/gearTrainModel.ts
- new ui/src/components/mechanical/gearboxOperatingPoint.ts
- new ui/src/components/MechanicalWorkspace.tsx
- src/Assembly/AssemblyGraph.cpp

## Implementation

1. Compare the existing desktop schematic with PR #19’s physical 20:50 and 20:48 train. They have equal total reduction but different gears and shaft centers.
2. Keep existing saved-schematic IDs and migrate intentionally. Bind the new physical demonstrator’s schematic and operating study to one project-owned train graph and label legacy templates.
3. Route readouts and gear selection through the active graph. Render a diagram from model data and expose stage parameters rather than hard-coding the 6:1 result.

## Sources to reuse

- SZM Forge · gearTrainModel.ts — Identify the older 20:40 and 16:48 default schematic. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/mechanical/gearTrainModel.ts
- SZM Forge · test_mechanical_gearbox_03d.cpp — Use the real catalogue train, 20:50 and 20:48, for the new physical gearbox. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/tests/test_mechanical_gearbox_03d.cpp

## Return to the release owner

- One authoritative physical demonstrator definition and an explicit legacy-template migration.
- A native/UI parity test covering tooth IDs, stage ratios, shaft references and direction.

## Independent acceptance checks

1. For the physical fixture both interfaces show stage reductions 2.5 and 2.4, total 6.0, and positive overall direction.
2. A saved legacy study retains its existing geometry assumptions; a graph with an unresolved gear ID is rejected rather than filled with defaults.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 049` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
