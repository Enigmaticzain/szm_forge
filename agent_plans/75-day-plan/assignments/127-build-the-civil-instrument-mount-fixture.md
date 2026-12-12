# SZM Forge · Assignment 127 · Build the civil instrument-mount fixture

Day 64 · 12 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Civil aerospace CAD agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 060 · Accept the editable functional gearbox
- 090 · Accept the gearbox and fan reference experiments

## User outcome

Build a civil aircraft instrument mounting bracket as an editable part with a traceable load path.

## Start in these repository paths

- cad_service/documents.py
- src/Assembly/AssemblyGraph.cpp
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Parameterise the mounting faces, bolt locations, wall thickness and instrument mass attachment. Save the material source, density, modulus and operating range.
2. Define supports and payload inertial properties in a declared frame. Transfer face references into a structural analysis without hand-renumbering nodes.
3. Publish a lightweight project and a mesh recipe. Supply simplified cut-stock mass and centre-of-mass checks independent of the production solid.

## Sources to reuse

- Gmsh meshing API — Generate first-order volume elements and label loading and support regions. https://gmsh.info/doc/texinfo/gmsh.html
- CalculiX upstream manual and test examples — Use the supported structural element and constraint definitions for the fixture. https://www.calculix.de/

## Return to the release owner

- Editable instrument-mount project and reference dimensions.
- Revision-bound material, support and payload manifest.

## Independent acceptance checks

1. A thickness change changes mass and invalidates modal results while retaining the mounting face references.
2. Removing a supported face blocks an analysis until a replacement is chosen.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 127` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
