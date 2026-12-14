# SZM Forge · Assignment 069 · Map loads and supports into a CalculiX deck

Day 35 · 14 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  FEA interface agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 069`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 064 · Bind material properties and units to solve validity
- 065 · Carry real CAD faces into mesh groups
- 067 · Generate and qualify volumetric meshes

## User outcome

Preserve total force and units when loading mesh faces.

## Start in these repository paths

- ai_service/calculix_fea.py
- ai_service/cad_mesher.py
- ai_service/tests/test_cad_mesh_calculix_deck.py

## Implementation

1. Convert constraints and surface tractions from stable CAD groups to the solver's node/element sets using face-area weights.
2. Add a total applied force/moment audit in consistent SI units and require E and Poisson ratio from the resolved material record.
3. Emit human-readable deck, group provenance and a small independently summable load table. Reject singularly underconstrained fixtures.

## Sources to reuse

- CalculiX project and manuals — Use documented node sets, boundary and load records. https://www.calculix.de/
- Forge implementation — Extend the existing CalculiX deck builder and CAD-mesh deck tests. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/calculix_fea.py

## Return to the release owner

- Deck adapter with load-distribution audit
- Cantilever fixture with named clamp and loaded faces

## Independent acceptance checks

1. Apply 10 N uniformly over an end face. Sum nodal forces to 10 N within 1e-8 N and compare moment about the clamp to the prescribed resultant.
2. On mesh refinement the integrated load and moment remain stable. A load on an empty group must fail before invoking ccx.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 069` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 069. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
