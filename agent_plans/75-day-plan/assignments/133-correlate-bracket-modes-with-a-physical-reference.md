# SZM Forge · Assignment 133 · Correlate bracket modes with a physical reference

Day 67 · 15 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Structural validation engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 133`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 122 · Lock reference measurements before tuning
- 129 · Run and refine the bracket modal analysis
- 131 · Solve a thermal transient for the civil instrument bracket

## User outcome

Report how much evidence supports the vibration prediction for an instrument mount.

## Start in these repository paths

- src/FEA/CalculiXModalSolver.cpp
- ai_service/solvers/benchmarks/fixtures.py

## Implementation

1. Use a licensed measured modal record for the same fixture or arrange a supervised bench test with the lab booked in week one. Record geometry, mass, fixtures, sensor locations and uncertainty. Keep raw data and analysis revisions separate.
2. Pair measured and solved modes by shape where channel coverage permits. Compare frequency error and document unresolved modes. Show the effect of moving a clamp or changing payload.
3. Store the overlay, operating limits and pass/fail decision alongside the solver result. If only a beam or a different bracket was measured, publish precisely that correlation and leave the specific mount claim open.

## Sources to reuse

- CalculiX verification suite — Run the released solver on the control deck and retain its version and outputs. https://www.calculix.de/
- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md

## Return to the release owner

- Raw or fetchable measurement, fixture manifest and matching table.
- Saved comparison report with calibration history and qualification scope.

## Independent acceptance checks

1. Changing payload or restraint invalidates the correlation until rerun.
2. Independent review can recover at least two matched modes and their uncertainties for any mount-specific empirical claim. Missing suitable data leaves the claim open.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 133` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 133. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
