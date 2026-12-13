# SZM Forge · Assignment 018 · Compute assembly bounds in the world frame

Day 9 · 19 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Assembly geometry engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 018`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #36](https://github.com/Enigmaticzain/szm_forge/pull/36) is already in the reviewed tree. Verify before editing. The #36 code is present but 007 is a prerequisite. Recheck a rotated unequal block and translated occurrences through the actual editor after 007 is accepted.

## Required inputs

- 005 · Define the canonical part and revision contract
- 007 · Normalize mixed-unit viewport operations
- 010 · Persist CAD documents and expose revision conflicts

**Mistakes register**  F05. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Make manufactured envelope and clearance calculations respect translated, rotated and patterned parts.

## Start in these repository paths

- cad_service/main.py
- webui/src/components/CadWorkbench.tsx
- tests/test_cad_service_contract.py
- src/Assembly/InterferenceCheck.cpp

## Implementation

1. Trace each expanded assembly occurrence through its placement transform. Measure transformed geometry or mathematically correct bounds in a declared frame.
2. Use those values for the assembly min/max and system extents while preserving local-part dimensions separately.
3. Wire report fields to the workbench and test a translated pair, a rotated unequal block, and generated pattern occurrences.

## Sources to reuse

- Forge assembly reporting — Correct the aggregation in /cad/assembly-report. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/main.py
- trimesh transforms — Independently transform fixture vertices before measuring extents. https://trimesh.org/

## Return to the release owner

- World-space bounds and frame-labeled report
- Placement, rotation and pattern regression fixtures

## Independent acceptance checks

1. Two 10 mm cubes centered at 0 and 100 mm span x = −5…105 mm, total width 110 mm. Reversing insertion order gives the same bounds.
2. Rotating a 20 × 10 × 5 mm block 90° about Z exchanges its X/Y extents without changing its volume.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 018` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 018. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
