# SZM Forge · Assignment 058 · Generate the first solver input from the physical assembly

Day 29 · 08 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Simulation interface engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 058`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 042 · Preserve mating references through parametric edits
- 047 · Parametrize the bearing housing and its mounting datums
- 048 · Compute and label mass, center of mass and inertia
- 051 · Construct the physical gearbox in the normal editor

## User outcome

Prepare a reproducible static load case using real component geometry and recorded support assumptions.

## Start in these repository paths

- cad_service/main.py
- src/FEA/LinearSolver.cpp
- tests/test_cad_mesh_fea.cpp

## Implementation

1. Select a housing bracket occurrence and named support/load faces. Resolve them through the project’s stable topology IDs and material revision.
2. Export the qualified geometry and meshing-control parameters to the existing CAD-to-FEA entry point. Record transforms, system units, material source, load vector and connector model in a run manifest.
3. Run a mesh/input validation step with element counts, nonzero volumes, boundary groups and applied resultant. Supply this manifest to the physics team for the next wave.

## Sources to reuse

- SZM Forge · test_cad_mesh_fea.cpp — Reuse the current meshing integration path and negative controls. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/tests/test_cad_mesh_fea.cpp
- Gmsh reference manual — Map model entities to physically named element groups and inspect mesh dimensions. https://gmsh.info/doc/texinfo/gmsh.html

## Return to the release owner

- A project-derived mesh and solver-input bundle with reproducible hashes.
- Adapter test for force units, material presence, face identity and stale revisions.

## Independent acceptance checks

1. A 100 N load case carries a 100 N resultant along the chosen axis, and changing curve tessellation alone never relabels a surface mesh as valid volume elements.
2. Deleting a support face or omitting the material causes named input validation errors before solve. No accuracy claim is inferred from generating the deck.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 058` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 058. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
