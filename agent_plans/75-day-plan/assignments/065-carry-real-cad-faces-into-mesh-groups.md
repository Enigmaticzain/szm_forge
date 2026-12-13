# SZM Forge · Assignment 065 · Carry real CAD faces into mesh groups

Day 33 · 12 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  CAD-to-mesh agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 065`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 030 · Accept the bolted plate from a fresh installation
- 061 · Freeze the input snapshot for each experiment
- 062 · Recover and lock the real solver fixtures

## User outcome

Let the user select a support or a load face on the same solid they authored.

## Start in these repository paths

- ai_service/cad_mesher.py
- cad_service/main.py
- ai_service/tests/test_cad_mesh_endpoint.py

## Implementation

1. Export the verified plate and a rectangular beam from authoritative CAD with explicit source units. Keep face IDs and shape fingerprints with the export.
2. Resolve selected faces onto Gmsh physical groups and persist their names, areas and outward normals. Flag ambiguous remapping after a topology edit.
3. Expose selected support/load groups in the meshing request and include the association map with the mesh response.

## Sources to reuse

- Gmsh reference manual — Reuse physical groups and OpenCASCADE import. https://gmsh.info/doc/texinfo/gmsh.html
- Forge implementation — Extend the existing face selector and STEP mesher. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/cad_mesher.py

## Return to the release owner

- Unit-aware geometry/face mapping and fixtures
- Inspectable CAD-to-mesh group manifest

## Independent acceptance checks

1. On a 200 × 10 × 10 mm beam, both end-face groups must have area 1e-4 m² within 1% and opposite normals.
2. Delete a selected face and re-run. It must request re-selection without attaching the old load to a nearby face.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 065` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 065. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
