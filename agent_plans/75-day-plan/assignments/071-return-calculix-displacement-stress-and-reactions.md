# SZM Forge · Assignment 071 · Return CalculiX displacement, stress and reactions

Day 36 · 15 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Structural solver agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 066 · Run and cancel optional analysis jobs
- 069 · Map loads and supports into a CalculiX deck

## User outcome

Solve the meshed beam through Forge and return verifiable fields to its project.

## Start in these repository paths

- ai_service/calculix_fea.py
- ai_service/tests/test_calculix_fea.py
- src/FEA/CalculiXPipeline.cpp
- tests/test_simulation_tet4_job.cpp

## Implementation

1. Run the verified deck with ccx through the cancellable adapter and request displacement, support reactions and the stress tensor explicitly.
2. Map nodal and integration-point fields back to mesh IDs. Preserve native field locations, tensor convention and units before deriving von Mises stress.
3. Compare the result with analytical elasticity and retain the binary version, deck, output file hash and equilibrium residual alongside the solution.

## Sources to reuse

- CalculiX project and manuals — Use the official output variable and element conventions. https://www.calculix.de/
- Forge external-engine verification — Reuse the externally verified axial-reaction benchmark as a control. https://github.com/Enigmaticzain/szm_forge/blob/85726e7c5a654611f23029d7f6d69bff2e065461/docs/reports/ROADMAP_2026-12-07_PLAN_04_04A.md

## Return to the release owner

- End-to-end linear-elastic solve and parsed field artifact
- Reaction and stress verification report

## Independent acceptance checks

1. For the verified 1 m cube with E=200 GPa, A=1 m² and imposed axial extension 0.001 m under the fixture's uniaxial conditions, recover 200 MN reaction within 1%.
2. A truncated result file or an unknown mesh node must yield failed status and no numerical success payload.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 071` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
