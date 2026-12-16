# SZM Forge · Assignment 144 · Replay domain evidence on the packaged application

Day 72 · 20 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Independent engineering reviewer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 144`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 130 · Replay the motor-fan digital twin
- 132 · Compare suspension and duct design alternatives
- 133 · Correlate bracket modes with a physical reference
- 139 · Measure interactive performance on a large project
- 141 · Prove the free offline install and optional packs

## User outcome

Verify which structural, thermal, mechanical and flow claims a user can reproduce on the candidate installer.

## Start in these repository paths

- ai_service/solvers/benchmarks/fixtures.py
- ai_service/external_engine_bridge.py
- agent_plans/roadmap_2026-12-06

## Implementation

1. Freeze benchmark decks, validation data and tolerances before the independent run. Run the four families of engineering analyses from the normal UI or its documented production interface on the packaged revision.
2. Compare against the analytic, measured or second-solver reference named by each card. Report numerical setting, mesh/time resolution, hardware, runtime, error and supported range per claim.
3. Change one material, load or boundary condition after reopen and confirm previous results become stale. Verify failure handling for a missing solver and an out-of-domain input.

## Sources to reuse

- CalculiX verification suite — Run the released solver on the control deck and retain its version and outputs. https://www.calculix.de/
- Project Chrono — Replay the same hardpoints in an independent multibody implementation. https://github.com/projectchrono/chrono/tree/70b583c698292a446f291f2e7d26dc0e83e04a61
- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md

## Return to the release owner

- Signed-off benchmark ledger with actual measurements and raw evidence hashes.
- A published envelope for each accepted solver/case and a reproducible list of failures.

## Independent acceptance checks

1. A clean replay can independently recover the Day 45 reference quantities and the stated Day 61–70 benchmark results.
2. Unsupported physics, empirical gaps and failed convergence are visible per case. An analytic or solver agreement alone cannot close a measured-validation claim.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 144` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 144. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
