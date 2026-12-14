# SZM Forge · Assignment 086 · Compare a bounded CFD reference to a closed form

Day 43 · 22 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  CFD validation agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 086`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 062 · Recover and lock the real solver fixtures
- 074 · Validate duct pressure loss and flow regimes
- 082 · Solve the fan and duct operating point

## User outcome

Qualify an optional CFD adapter on a laminar duct before allowing a 3D fluid capability claim.

## Start in these repository paths

- ai_service/external_engine_bridge.py
- ai_service/solvers/fluids.py
- ai_service/tests/test_group05_cfd.py

## Implementation

1. Prepare a small steady, incompressible fully developed circular-pipe case in an isolated pinned OpenFOAM Foundation runtime, with compatible boundary conditions and no entrance-region comparison.
2. Run two mesh resolutions; extract axial pressure gradient and inlet/outlet mass balance from actual solver output with version and dictionary hashes. Use the task 74 laminar case as an independent reference.
3. Expose this optional benchmark through the same job adapter. Keep the compact curve-based fan workflow available without this runtime; report 3D support unavailable when its benchmark cannot run.

## Sources to reuse

- OpenFOAM Foundation user guide — Use the pinned Foundation release’s incompressible laminar case and dictionary conventions. https://doc.cfd.direct/openfoam/user-guide-v12/
- Pinned Forge implementation — Connect the existing CFD bridge to a real bounded run. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/external_engine_bridge.py

## Return to the release owner

- Versioned small OpenFOAM case with optional runner and parser
- Pressure-gradient/refinement evidence plus explicit capability flag

## Independent acceptance checks

1. For the task 74 parameters, compare developed Δp/L to about 2.55 Pa/m. Set engineering target ≤5% relative on the fine grid and <1% inlet/outlet mass imbalance.
2. Disconnect the executable or remove its pressure file: no pressure field may be marked verified. Wall runtime and peak memory must be recorded.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 086` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 086. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
