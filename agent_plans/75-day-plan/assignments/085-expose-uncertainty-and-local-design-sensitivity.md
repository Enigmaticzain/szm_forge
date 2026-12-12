# SZM Forge · Assignment 085 · Expose uncertainty and local design sensitivity

Day 43 · 22 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Numerical methods agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 073 · Establish mesh convergence for bending
- 079 · Solve a gearbox mounting load case
- 082 · Solve the fan and duct operating point
- 084 · Close the motor–shaft–fan power balance

## User outcome

Separate numerical refinement error from uncertain inputs on gearbox and fan results.

## Start in these repository paths

- ai_service/solvers/contracts.py
- ai_service/solvers/benchmarks/fixtures.py
- new ui/src/components/SimulationWorkspace.tsx

## Implementation

1. Add an input-range record carrying units, source and whether it is a tolerance, interval or statistical uncertainty. Keep solver refinement estimates separate.
2. Implement a deterministic low/nominal/high sweep for one bracket dimension and fan resistance. Store all actual input snapshots and outputs.
3. Add a sensitivity table with units and method. Report a sampled range unless assumptions justify a coverage probability.

## Sources to reuse

- NIST uncertainty guidance — Use documented terminology for uncertainty components and reporting. https://www.nist.gov/pml/nist-technical-note-1297

## Return to the release owner

- Reproducible parameter sweep adapter and sensitivity display
- Reference data for monotonicity and repeatability

## Independent acceptance checks

1. Increasing positive duct resistance must decrease the task 82 flow at fixed speed. Replaying the same grid yields identical ordered inputs and numerically equivalent outputs.
2. An inverted interval, missing unit or unsupported range must fail before jobs start. A three-point sensitivity calculation must not invent a 95% confidence interval.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 085` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
