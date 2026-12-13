# SZM Forge · Assignment 067 · Generate and qualify volumetric meshes

Day 34 · 13 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Meshing agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 067`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 062 · Recover and lock the real solver fixtures
- 065 · Carry real CAD faces into mesh groups

## User outcome

Turn saved exact geometry into a validated volume mesh that a structural solver can consume.

## Start in these repository paths

- ai_service/cad_mesher.py
- src/FEA/MeshQuality.cpp
- ai_service/tests/test_cad_mesh_calculix_deck.py

## Implementation

1. Drive Gmsh on the saved solid with explicit mesh size and element order. Store node/element IDs, units, surface groups and engine version.
2. Extend the quality report with positive signed volumes, degenerate elements, aspect or Jacobian statistics and a comparison to CAD volume.
3. Return a mesh ID derived from source geometry, settings and backend. Make mesh generation unavailable when only display triangles are supplied.

## Sources to reuse

- Gmsh reference manual — Use 3D generation, element measures and physical group APIs. https://gmsh.info/doc/texinfo/gmsh.html
- Forge external-engine verification — Reuse the independent summed-tetrahedron volume case. https://github.com/Enigmaticzain/szm_forge/blob/85726e7c5a654611f23029d7f6d69bff2e065461/docs/reports/ROADMAP_2026-12-07_PLAN_04_04A.md

## Return to the release owner

- Reusable volume-mesh artifact with quality summary
- Mesh preview with source, units and applicability state

## Independent acceptance checks

1. Sum tetrahedral volumes for a 100 mm cube and obtain 0.001 m³ within 0.1%. Check both end groups remain addressable.
2. An open shell, inverted test element or empty group must fail eligibility for structural solve with a named reason.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 067` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 067. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
