# SZM Forge · Assignment 090 · Accept the gearbox and fan reference experiments

Day 45 · 24 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Independent engineering reviewer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 090`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Keep gearbox and fan experiment inputs, convergence data, residuals and resource use. A rendered field without the reference comparison cannot close the wave.

## Required inputs

- 060 · Accept the editable functional gearbox
- 063 · Conserve the applied load in the structural estimator
- 070 · Capture electrical transient time and energy
- 073 · Establish mesh convergence for bending
- 079 · Solve a gearbox mounting load case
- 081 · Couple gearbox losses to a thermal boundary
- 084 · Close the motor–shaft–fan power balance
- 085 · Expose uncertainty and local design sensitivity
- 086 · Compare a bounded CFD reference to a closed form
- 087 · Replay measured or openly sourced response data
- 088 · Publish reusable engineering result evidence for the AI
- 089 · Exercise revisions, invalid jobs and replay on both machines

## User outcome

Promote the tested solver and machine capabilities only to the extent verified on the release candidate.

## Start in these repository paths

- scripts/verify_plan04_physics.py
- ai_service/solvers/benchmarks/fixtures.py
- new ui/src/components/SimulationWorkspace.tsx
- tests/test_fea_static_benchmark.cpp

## Implementation

1. Use a clean candidate and replay the 21 historical references plus the new geometry-to-solve, circuit, thermal and fluid fixtures. List skipped optional engines per platform and rerun the required physical binaries in the designated verified environment.
2. Have an independent reviewer rebuild both machines from saved assets, change one dimension, run and inspect the ensuing results, save, reopen and compare exports to a separate calculation or reader.
3. Publish a signed-off scope table with SHA, package/runtime versions, result IDs, tolerances set before running, actual error, resource measurements and known limits. If a required fixture fails, return its exact case and owner for repair.

## Sources to reuse

- Pinned Forge implementation — Extend the existing verification suite and preserve its previous baseline cases. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/scripts/verify_plan04_physics.py
- CalculiX project — Check solver assumptions when reviewing the structural fixture. https://www.calculix.de/

## Return to the release owner

- Reproducible two-machine acceptance bundle and capability registry changes
- Independent pass/fail report and next-owner exception list

## Independent acceptance checks

1. Gearbox: at 1440 rpm, 10 N·m, 6:1 and assumed 95% efficiency, recover 240 rpm, 57 N·m and ≈75.398 W loss; after 4:1 edit recover 360 rpm. Trace bracket reaction to the edited operating state.
2. Fan: at the published synthetic curve crossing recover about 0.141421 m³/s, 60 Pa and 8.485 W of air power; repeat after changing resistance and demonstrate power and mass balance. Explicitly distinguish an analytic reference pass from empirical agreement.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 090` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 090. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
