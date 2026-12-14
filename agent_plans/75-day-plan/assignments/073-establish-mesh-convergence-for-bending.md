# SZM Forge · Assignment 073 · Establish mesh convergence for bending

Day 37 · 16 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Numerical verification agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 073`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 067 · Generate and qualify volumetric meshes
- 069 · Map loads and supports into a CalculiX deck
- 071 · Return CalculiX displacement, stress and reactions

## User outcome

Bound discretization error before using structural contours to compare designs.

## Start in these repository paths

- tests/test_fea_static_benchmark.cpp
- ai_service/tests/test_cad_mesh_calculix_deck.py
- ai_service/solvers/beam.py
- src/FEA/LinearSolver.cpp

## Implementation

1. Generate at least three nested or successively finer meshes of the same 200 × 10 × 10 mm cantilever and document element order and aspect ratio.
2. With E=200 GPa and a 10 N distributed transverse end load, compute the tip section's average deflection and a section stress away from clamp singularities. Use beam theory with its slender-beam assumptions as an independent reference.
3. Choose tolerances before comparing outputs, plot error versus mesh size and store wall time and element count. Retain a visibly unconverged status for the coarse model.

## Sources to reuse

- Gmsh reference manual — Fix the mesh parameters and relationship between refinement levels. https://gmsh.info/doc/texinfo/gmsh.html
- CalculiX project and manuals — Compare supported element order and bending behavior. https://www.calculix.de/

## Return to the release owner

- Reproducible refinement study and numerical decision rule
- Convergence plot with reference and signed reaction balance

## Independent acceptance checks

1. The analytical free-end deflection is 0.160 mm. Target finest-mesh mean tip deflection within 5% and less than 3% change over the last two levels; explain any different justified bound before claiming success.
2. The support reaction must balance 10 N to within 1%. A fixture still outside error limits remains unconverged.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 073` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 073. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
