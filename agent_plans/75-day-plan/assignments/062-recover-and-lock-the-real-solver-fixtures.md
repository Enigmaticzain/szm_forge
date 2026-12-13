# SZM Forge · Assignment 062 · Recover and lock the real solver fixtures

Day 31 · 10 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Solver infrastructure agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 062`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 030 · Accept the bolted plate from a fresh installation

## User outcome

Make the real Gmsh, ccx and ngspice binaries discoverable under a small optional Linux runner.

## Start in these repository paths

- ai_service/solvers/registry.py
- ai_service/external_engine_bridge.py
- scripts/verify_plan04_physics.py

## Implementation

1. Compare the external-solver branch at 85726e7 against the approved base. Select its fixture decks, version probe, strict invocation and parser tests.
2. Use distribution packages in an isolated runner. Capture executable paths, versions, OS image digest, package license files and exact commands. Keep this dependency profile optional in the editor.
3. Expose capability availability and the verifier report to the job registry. Cache fixture data and retain stdout/stderr per run.

## Sources to reuse

- Forge external-engine verification — Reuse the already executed real-binary fixtures and their versioned expected outputs. https://github.com/Enigmaticzain/szm_forge/blob/85726e7c5a654611f23029d7f6d69bff2e065461/docs/reports/ROADMAP_2026-12-07_PLAN_04_04A.md

## Return to the release owner

- Opt-in local/CI solver runtime with pinned manifest
- Machine-readable result for three independent binary smoke cases

## Independent acceptance checks

1. Run the branch verifier with --require-all. Reproduce unit-cube volume 1 m³ within 1e-6, loaded reaction 200 MN within 1% and resistor node 6.666667 V within 1e-5 relative.
2. Remove one executable from PATH. Strict mode must exit nonzero and list the missing engine; the base editor must still launch.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 062` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 062. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
