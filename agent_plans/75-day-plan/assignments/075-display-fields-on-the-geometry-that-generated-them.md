# SZM Forge · Assignment 075 · Display fields on the geometry that generated them

Day 38 · 17 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Scientific visualization agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 075`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 067 · Generate and qualify volumetric meshes
- 071 · Return CalculiX displacement, stress and reactions

## User outcome

Show trustworthy displacement and stress at selected mesh points on the model.

## Start in these repository paths

- new ui/src/components/SimulationWorkspace.tsx
- webui/src/components/CadWorkbench.tsx
- ai_service/solvers/contracts.py
- ai_service/tests/test_calculix_fea.py

## Implementation

1. Load result values using the saved mesh ID and join them to node or element IDs. Select a documented projection rule for display-only stress averaging.
2. Add a field selector, unit-bearing legend, min/max, probe tooltip, and a clearly labelled deformation amplification factor.
3. Keep the undeformed mesh for physical measurement. Block overlays when the current CAD revision or mesh differs from the result.

## Sources to reuse

- Three.js BufferGeometry — Reuse typed geometry attributes for per-vertex color and deformation displays. https://threejs.org/docs/#api/en/core/BufferGeometry
- Forge implementation — Read existing result provenance and field summaries. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/SimulationWorkspace.tsx

## Return to the release owner

- Mesh field viewer and probe tool
- Regression fixture with known field values at two nodes

## Independent acceptance checks

1. The selected tip probe must match the parsed displacement within displayed rounding. Switching Pa to MPa changes the number by 1e6 and leaves the color ordering stable.
2. A deliberately shuffled mesh index must still map by ID or fail visibly. Changing CAD geometry must disable the old overlay.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 075` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 075. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
