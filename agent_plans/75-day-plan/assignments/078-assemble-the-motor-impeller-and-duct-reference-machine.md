# SZM Forge · Assignment 078 · Assemble the motor, impeller and duct reference machine

Day 39 · 18 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Mechanical workflow agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 078`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 060 · Accept the editable functional gearbox
- 068 · Solve a real DC circuit through the engineering UI
- 074 · Validate duct pressure loss and flow regimes

## User outcome

Give the fluid and electrical workflows a second saved machine with editable geometry.

## Start in these repository paths

- new ui/src/components/MechanicalWorkspace.tsx
- webui/src/components/CadWorkbench.tsx
- new ui/src/store/ProjectContext.tsx
- new ui/src/offline/projectPersistence.ts

## Implementation

1. Create an original lightweight fan fixture from parameterized motor mount, shaft, impeller, housing and duct. Reuse library fasteners and port/constraint definitions.
2. Place a physical unit, reference frame, material and connector ID on each instance. Bind airflow inlet/outlet, motor terminals and rotating shaft ports to the appropriate entities.
3. Ship the authored project with one intentionally incompatible connection and an alternate duct diameter for QA. Exercise the actual project UI.

## Sources to reuse

- Forge implementation — Use the canonical assembly and project save/load entry points. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/MechanicalWorkspace.tsx
- Gmsh reference manual — Preserve the surface tagging convention of the external CAD-to-solver adapter. https://gmsh.info/doc/texinfo/gmsh.html

## Return to the release owner

- Editable fan-and-duct project fixture
- Port mapping and reference layout with two duct configurations

## Independent acceptance checks

1. Round-trip the assembly through the normal project save/open workflow and verify IDs, shaft alignment, clearances and authored diameters.
2. An electrical-to-fluid port connection must fail with the two selected IDs; changing the duct diameter must change the calculated flow area.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 078` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 078. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
