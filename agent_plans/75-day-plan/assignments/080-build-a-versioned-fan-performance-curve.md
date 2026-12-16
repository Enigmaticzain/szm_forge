# SZM Forge · Assignment 080 · Build a versioned fan performance curve

Day 40 · 19 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Fluid machinery agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 080`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 074 · Validate duct pressure loss and flow regimes
- 078 · Assemble the motor, impeller and duct reference machine

## User outcome

Supply a bounded pressure-rise versus airflow curve with known density and shaft speed.

## Start in these repository paths

- ai_service/solvers/fluids.py
- ai_service/solvers/cases.py
- new ui/src/components/MechanicalWorkspace.tsx
- ai_service/solvers/contracts.py

## Implementation

1. Define a curve schema for flow, static or total pressure convention, reference density, rpm, efficiency definition, source and uncertainty. Reject mixed pressure conventions.
2. Implement interpolation over the supported range. Include a clearly labelled synthetic reference curve Δp=120[1−(Q/0.2)²] Pa at 1,000 rpm for 0≤Q≤0.2 m³/s, plus a table generated from it.
3. Expose a curve inspector and a compatible CSV import. Preserve raw samples and the method used between them. Use affinity scaling only under declared similarity assumptions.

## Sources to reuse

- EnergyPlus engineering reference — Consult the fan model and performance curve conventions. https://bigladdersoftware.com/epx/docs/24-2/engineering-reference/
- Forge implementation — Represent inputs and uncertainty in the existing solver contracts. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/fluids.py

## Return to the release owner

- Fan performance curve schema and bounded interpolation
- Versioned synthetic CSV and a curve preview with source metadata

## Independent acceptance checks

1. On the analytic fixture at Q=0.1 m³/s require 90 Pa. A sufficiently sampled imported table must recover selected held-out values within its declared interpolation tolerance.
2. Reject duplicate contradictory samples, out-of-range extrapolation and data lacking the reference speed or pressure convention.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 080` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 080. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
