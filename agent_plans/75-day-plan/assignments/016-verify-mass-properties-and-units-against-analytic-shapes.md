# SZM Forge · Assignment 016 · Verify mass properties and units against analytic shapes

Day 8 · 18 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Geometry verification engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 016`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #30](https://github.com/Enigmaticzain/szm_forge/pull/30) is already in the reviewed tree. Verify before editing. On #30 distinguish exact B-Rep checks from mesh integration. Check coordinate frames, density units and both control and drilled volume.

## Required inputs

- 004 · Qualify the exact CAD kernel runtime
- 012 · Attach traceable dimensions and material properties
- 014 · Create an editable plate extrusion on the exact kernel

## User outcome

Qualify exact and triangulated measurement paths independently before either supplies the library or solver.

## Start in these repository paths

- cad_service/main.py
- tests/test_cad_service_contract.py
- tests/test_cad_integration.cpp
- data/knowledge/materials.json

## Implementation

1. Implement an analytic oracle for box volume, surface area, centroid, inertia and density-derived mass. Keep all reference conversions explicit.
2. Compare the solid and mesh routes against the oracle and label the measurement method and its declared tolerance in the result record.
3. Repeat with the part translated and rotated, checking which coordinate frame each reported quantity uses.

## Sources to reuse

- OCCT geometric properties — Use the version’s mass-properties API and coordinate convention. https://dev.opencascade.org/doc/overview/html/
- trimesh mass properties — Inspect the saved triangulation independently of Forge’s reported values. https://trimesh.org/

## Return to the release owner

- Dimensioned mass-property report and independent oracle
- Regression suite for translation, rotation and density conversion

## Independent acceptance checks

1. A 100 × 60 × 6 mm box at fixture density 7,850 kg/m³ yields 0.2826 kg; rotating a rigid part preserves its mass.
2. Mesh-only mode identifies its representation and reports a broken/open input as unsuitable for a solid mass claim.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 016` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 016. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
