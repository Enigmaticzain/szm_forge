# SZM Forge · Assignment 057 · Connect operating-point and power-balance results

Day 29 · 08 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Transmission engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 057`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 049 · Resolve the two gearbox definitions
- 051 · Construct the physical gearbox in the normal editor
- 052 · Drive the gearbox by an input shaft
- 053 · Make a tooth change rebuild the housing layout

## User outcome

Show a traceable operating point with efficiency explicitly entered as an assumption.

## Start in these repository paths

- new ui/src/components/mechanical/gearboxOperatingPoint.ts
- new ui/src/components/MechanicalWorkspace.tsx
- new ui/src/components/mechanical/gearTrainModel.ts

## Implementation

1. Read the active graph ratio and input direction from the project and accept input speed, torque and stated overall efficiency.
2. Display input/output speed, torque, power and loss with units. Calculate relative to the input using one consistent efficiency convention on the supported forward-driven domain.
3. Attach results to an immutable revision so tooth edits, a changed efficiency or a broken drivetrain invalidate them.

## Sources to reuse

- SZM Forge · gearboxOperatingPoint.ts — Adapt existing formula and unit handling with reference fixtures. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/mechanical/gearboxOperatingPoint.ts
- SZM Forge · test_mechanical_gearbox_03d.cpp — Correlate results with the canonical physical train ratios and direction. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/tests/test_mechanical_gearbox_03d.cpp

## Return to the release owner

- Operating-point tool connected to physical assemblies.
- Analytical regression fixtures and UI limitations for unsupported drive cases.

## Independent acceptance checks

1. At 1,440 rpm, 10 N·m, 6:1 and assumed efficiency 0.95, expect 240 rpm and 57 N·m; check power loss ≈75.4 W at display rounding.
2. Editing to 4:1 gives 360 rpm and 38 N·m when the new layout is valid. An efficiency exceeding 1 is rejected and an unverified efficiency is visibly labelled assumed.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 057` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 057. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
