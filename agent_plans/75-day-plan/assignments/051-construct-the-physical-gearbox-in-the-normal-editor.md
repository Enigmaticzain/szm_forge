# SZM Forge · Assignment 051 · Construct the physical gearbox in the normal editor

Day 26 · 05 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical assembly engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 043 · Expose fixed, revolute and prismatic joints
- 045 · Validate keys, keyways and bearing seats
- 047 · Parametrize the bearing housing and its mounting datums
- 049 · Resolve the two gearbox definitions
- 050 · Measure and constrain spur gear geometry

## User outcome

Turn the branch fixture into an editable project users can construct and inspect.

## Start in these repository paths

- src/Assembly/AssemblyGraph.cpp
- new ui/src/components/MechanicalWorkspace.tsx
- src/Assembly/KinematicSolver.cpp

## Implementation

1. Instantiate the source fixture’s three shafts, four gears, three bearings and three keys from catalogue definitions. Keep the 13 original occurrence IDs distinct from any added housing and fasteners.
2. Create the actual joint graph and fasten the housing to its mounting plane. Use the catalogue port frames for journal seats and record the source of any simplified support condition.
3. Add the assembly as a project template reached via the same create/open workflow used for a blank project.

## Sources to reuse

- SZM Forge · test_mechanical_gearbox_03d.cpp — Reuse the original 13-occurrence branch fixture and gearbox interface pairs. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/tests/test_mechanical_gearbox_03d.cpp
- SZM Forge · MechanicalWorkspace.tsx — Expose the physical assembly on the existing mechanical workspace. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/MechanicalWorkspace.tsx

## Return to the release owner

- Editable gearbox project and template entry point.
- Assembly graph/pose regression report and reference bill.

## Independent acceptance checks

1. Users can select a physical occurrence and inspect its model revision and mates, then save and reopen with all source IDs preserved.
2. An unavailable gear variant is reported as unresolved; an invalid interface prevents the edited revision from being accepted as a working assembly.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 051` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
