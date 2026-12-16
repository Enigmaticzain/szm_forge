# SZM Forge · Assignment 019 · Reconcile BOM masses by material and revision

Day 10 · 20 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  BOM and materials engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 019`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #31](https://github.com/Enigmaticzain/szm_forge/pull/31) is already in the reviewed tree. Verify before editing. Recheck #31 on the current material contract. Swap part insertion order and verify missing density remains visible.

## Required inputs

- 005 · Define the canonical part and revision contract
- 012 · Attach traceable dimensions and material properties
- 016 · Verify mass properties and units against analytic shapes

**Mistakes register**  F06. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Produce a reproducible bill of materials that sums to the assembly mass and preserves material identity.

## Start in these repository paths

- cad_service/main.py
- webui/src/components/CadWorkbench.tsx
- data/knowledge/materials.json
- tests/test_cad_service_contract.py

## Implementation

1. Build BOM grouping keys from the consumed geometry revision plus material/grade and density inputs; keep part occurrences traceable.
2. Aggregate unrounded individual masses in consistent units, round on display and expose unknown densities in the report.
3. Add the mixed-density API case to tests and expose a per-item material selection in the UI for the plate demonstration.

## Sources to reuse

- Forge BOM implementation — Reuse density overrides and fix the shape-only grouping. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/main.py
- Mechanical PR #19 — Compare its BOM occurrence grouping to the supported CAD report. https://github.com/Enigmaticzain/szm_forge/pull/19

## Return to the release owner

- Material-aware BOM and item-to-row mapping
- Order, grouping and rounding regression suite

## Independent acceptance checks

1. Equal 10 mm cubes at 1,000 and 9,000 kg/m³ sum to 0.010 kg in either order; line totals reconcile with system total.
2. Repeat 1,000 light identical fasteners and check using unrounded mass before display; missing material is identified.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 019` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 019. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
