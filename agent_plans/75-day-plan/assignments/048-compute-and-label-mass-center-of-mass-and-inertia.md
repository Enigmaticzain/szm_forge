# SZM Forge · Assignment 048 · Compute and label mass, center of mass and inertia

Day 24 · 03 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical properties engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 048`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 034 · Add provenance-aware materials to parts
- 036 · Specify and inspect a full thread profile
- 046 · Detect interference after moving and patterning parts

**Mistakes register**  F06. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Give downstream simulations reliable mass properties and a way to identify incomplete assemblies.

## Start in these repository paths

- cad_service/main.py
- webui/src/components/MaterialsWorkbench.tsx
- webui/src/components/AssemblyBomView.tsx

## Implementation

1. Compute solid volume, center of mass and inertia about the declared frame with the highest qualified geometry backend; distinguish supplier and derived inputs.
2. Transform and combine occurrence tensors with the parallel-axis theorem, preserving full internal precision while grouping by part definition and material.
3. Report separate totals for known mass and unresolved parts. Surface the part/material revisions and measurement or model category in the UI.

## Sources to reuse

- SZM Forge · properties.py — Reuse exact volume, centroid and inertia evaluation. https://github.com/Enigmaticzain/szm_forge/blob/b823e123b423079952a4eb6fae13742354306248/cad_kernel/properties.py
- SZM Forge · BOM_AND_MASS_CONTRACT.md — Reuse the mass completeness and uncertainty contracts. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/docs/mechanical/BOM_AND_MASS_CONTRACT.md

## Return to the release owner

- Per-part and assembly mass-property panels with frame, unit and method.
- An analytical box test plus a multi-material translated assembly test.

## Independent acceptance checks

1. Two identical 10 mm cubes of 1 g each at x=0 and 100 mm yield center x=50 mm; translation by 10 mm shifts the system center by exactly 10 mm within floating tolerance.
2. Changing densities to 1,000 and 9,000 kg/m³ yields 0.010 kg total and center x=90 mm. An open or density-less component is listed as unresolved.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 048` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 048. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
