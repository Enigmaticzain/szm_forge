# SZM Forge · Assignment 079 · Solve a gearbox mounting load case

Day 40 · 19 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Structural application agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 079`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 071 · Return CalculiX displacement, stress and reactions
- 073 · Establish mesh convergence for bending
- 077 · Turn gearbox operation into bearing loads

## User outcome

Use gearbox reaction loads in a geometric FEA case with honest contact assumptions.

## Start in these repository paths

- ai_service/calculix_fea.py
- ai_service/tests/test_cad_mesh_calculix_deck.py
- new ui/src/components/SimulationWorkspace.tsx
- new ui/src/components/mechanical/gearboxOperatingPoint.ts

## Implementation

1. Select a shaft support bracket or housing mount from the gearbox. Map fixture and bearing loads to named face groups and declare linear elasticity, small displacement and the supported interface approximation.
2. Run the documented mesh refinement and extract displacement and section stress away from singularities. Keep individual pin, bolt preload, tooth contact and fatigue claims outside the model unless separately solved.
3. Store a baseline and one modified bracket dimension. Display the model assumptions, reaction balance and independent beam/section sanity calculation next to the field result.

## Sources to reuse

- CalculiX project and manuals — Use real small-displacement static analysis with explicit constraints. https://www.calculix.de/
- Forge implementation — Pass gear-derived loads through the verified deck pipeline. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/calculix_fea.py

## Return to the release owner

- Mounting-bracket study with two geometric revisions
- Mesh quality, reaction and convergence evidence for the UI

## Independent acceptance checks

1. Sum forces and moments at the supports and compare to the imported gearbox loads within a predeclared 1% equilibrium tolerance.
2. A free rigid body or undefined bearing interface must prevent a verified stress result. A dimension edit marks prior results stale.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 079` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 079. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
