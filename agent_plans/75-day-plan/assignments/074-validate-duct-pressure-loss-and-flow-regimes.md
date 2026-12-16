# SZM Forge · Assignment 074 · Validate duct pressure loss and flow regimes

Day 37 · 16 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Fluid systems agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 074`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 061 · Freeze the input snapshot for each experiment
- 064 · Bind material properties and units to solve validity
- 066 · Run and cancel optional analysis jobs

## User outcome

Give the fan demonstrator a unit-aware system pressure curve with a known domain.

## Start in these repository paths

- ai_service/solvers/fluids.py
- ai_service/solvers/benchmarks/fixtures.py
- ai_service/solvers/service.py

## Implementation

1. Reuse the pipe pressure-loss solver. Expose density, viscosity, diameter, length and roughness as revisioned inputs.
2. Implement the laminar control and the supported turbulent relationship with declared transition handling. Keep fittings and assumed minor-loss coefficients separate.
3. Publish Δp versus flow values with units, regime, Reynolds number and source of fluid properties. Add fixture data with fixed properties for offline runs.

## Sources to reuse

- Forge implementation — Reuse existing Colebrook and pipe pressure-loss cases. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/fluids.py
- CoolProp fluid-property API — Use a pinned property lookup in an optional comparison with the constant-property fixture. https://coolprop.org/coolprop/HighLevelAPI.html

## Return to the release owner

- Duct loss curve result and regime labels
- Analytic laminar verification plus regime transition controls

## Independent acceptance checks

1. For D=0.02 m, L=2 m, Q=1e-5 m³/s, μ=0.001 Pa·s and ρ=1000 kg/m³, verify Re about 637 and Δp about 5.09 Pa within 1%.
2. Q=0 produces zero loss; negative diameter and unsupported fluid-property ranges must raise explicit input errors.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 074` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 074. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
