# SZM Forge · Assignment 030 · Accept the bolted plate from a fresh installation

Day 15 · 25 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Independent product acceptance lead

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 030`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Review the entire bolted assembly from a clean install. A synthetic fixture is only a reference. Verify all open holds against this exact candidate.

## Required inputs

- 002 · Build a metrology fixture other agents can run
- 017 · Represent thread geometry and mating limits
- 019 · Reconcile BOM masses by material and revision
- 020 · Assemble the first two-plate joint
- 021 · Pattern holes and fasteners from one definition
- 022 · Distinguish clearance, contact and interference
- 023 · Round-trip exact parts through STEP
- 024 · Expose an assembly inspector in the desktop UI
- 025 · Invalidate and recompute dependent results
- 026 · Generate a dimensioned plate drawing
- 028 · Test undo, interruption and project restoration
- 029 · Build and replay the Linux release candidate

**Mistakes register**  F01, F02, F03, F04, F05, F06, F08, F10, F11, F12, F13, F14. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Decide whether the first complete mechanical workflow is ready for the gearbox and fan teams.

## Start in these repository paths

- scripts/smoke_desktop_linux.sh
- new ui/tests/e2e/project-file.spec.ts
- tests/test_cad_service_contract.py
- agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md

## Implementation

1. From the package, author the 100 × 60 × 6 mm plate with a central 9 mm hole. Add a second plate, sourced M8 bolt, washer and nut and a 10 mm imported scale witness.
2. Change a dimension and a material, inspect invalidation, recompute, save, reopen in a fresh profile and export the supported representations.
3. Measure exports independently and calculate expected masses and world bounds from input transforms and densities. Record exact revision, fixture, deltas and the release verdict.

## Sources to reuse

- OpenUSD geometry API — Measure physical dimensions and world coordinates independently after round trip. https://openusd.org/release/api/usd_geom_page_front.html

## Return to the release owner

- Passing packaged candidate or a returned gate with named fix owner
- Bolted-plate project and machine-readable evidence for later teams

## Independent acceptance checks

1. Width and witness measure 100 and 10 mm before edits and their authored values afterward. M8 pitch is 1.25 mm, both handed controls show opposite winding, and each synthetic M8 rod has an 8 mm modeled nominal major diameter within fixture measurement tolerance. Judge a production-grade bolt against its declared tolerance band.
2. After reopen, endpoint IDs resolve, BOM line masses reconcile with an independent total, and placed bounds enclose all items. Wrong-hand and orphan-joint controls are rejected.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 030` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 030. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
