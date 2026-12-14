# SZM Forge · Assignment 060 · Accept the editable functional gearbox

Day 30 · 09 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Independent product acceptance lead

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 060`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Use a clean install with a reviewer-selected gear ratio. Compare tooth count, rotation, bounds and reopened dimensions to independent calculations.

## Required inputs

- 039 · Provide a searchable offline part catalogue
- 044 · Diagnose underconstrained and contradictory assemblies
- 053 · Make a tooth change rebuild the housing layout
- 054 · Report a dimensional tolerance stack
- 055 · Publish a revisioned engineering BOM
- 056 · Measure collision clearance throughout a cycle
- 057 · Connect operating-point and power-balance results
- 058 · Generate the first solver input from the physical assembly
- 059 · Round-trip the gearbox across independent readers

**Mistakes register**  F02, F03, F04, F05, F06, F08. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Demonstrate the same mechanism from part selection through motion, measurement, persistence and solver input in the supported app.

## Start in these repository paths

- new ui/src/components/MechanicalWorkspace.tsx
- cad_service/main.py
- new ui/src/offline/projectPersistence.ts
- new ui/src/components/MechanicalWorkspace.test.tsx

## Implementation

1. Start with a clean profile, build or instantiate the same catalogue-backed gearbox and inspect one bolt, key, bearing, shaft and gear revision.
2. Drive the mechanism under the agreed conditions, change the 48-tooth output to 32 teeth, observe the fixed-housing mismatch, accept the redesigned layout and rerun. Save, close and reopen before exporting.
3. Give the next team the editable projects, analytical and geometric outputs, per-capability pass/fail matrix, exact release SHA and first solver-input bundle. Return any failed workflow to its feature owner.

## Sources to reuse

- SZM Forge · test_mechanical_gearbox_03d.cpp — Reuse PR #19’s independently checkable part list, fits and altered center distances. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/tests/test_mechanical_gearbox_03d.cpp
- SZM Forge · gearboxOperatingPoint.ts — Check the operating equations at the app boundary. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/mechanical/gearboxOperatingPoint.ts

## Return to the release owner

- Two independently replayable gearbox projects and a scripted normal-app acceptance run.
- An evidence bundle for the next wave with results, input deck, tolerances, commit, limits, and owner for every failed check.

## Independent acceptance checks

1. At 1,440 rpm and 10 N·m with assumed efficiency 0.95, verify 240 rpm/57 N·m at 6:1 and 360 rpm/38 N·m at 4:1; two external meshes preserve direction.
2. Verify the 16 mm center shift, persistent occurrence IDs, corrected bounds and order-independent BOM on reopened projects. Deleting a support face invalidates the solver input; unverified strength and efficiency remain labelled.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 060` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 060. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
