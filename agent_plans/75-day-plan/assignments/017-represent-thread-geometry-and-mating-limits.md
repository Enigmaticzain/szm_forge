# SZM Forge · Assignment 017 · Represent thread geometry and mating limits

Day 9 · 19 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Mechanical library engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 017`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #33](https://github.com/Enigmaticzain/szm_forge/pull/33) is already in the reviewed tree. Verify before editing. Measure pitch and hand on the generated geometry, then prove an incompatible hand or pitch cannot commit a mate.

## Required inputs

- 011 · Expose only buildable catalogue combinations
- 012 · Attach traceable dimensions and material properties

## User outcome

Let users distinguish a nominal fastener callout, its rendered thread and whether two parts can connect.

## Start in these repository paths

- cad_service/standard_parts.py
- src/Assembly/FastenerDataTypes.hpp
- cad_service/main.py
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Add supported thread-family, designation, pitch, lead, starts, hand, flank angle, class, major/pitch/minor diameter and thread-length fields to the part/port model. Reuse PR 19 contracts.
2. Keep head, shank, drive, material and tolerance records attached to the same part revision. Distinguish catalogue data from derived or unavailable attributes.
3. Implement a compatibility result for bolt/nut ports with specific reasons for mismatch. Include simplified display and measured detail modes where supported.

## Sources to reuse

- Mechanical compatibility candidate — Carry over tested part/port and tolerance records. https://github.com/Enigmaticzain/szm_forge/pull/19
- Existing standard-part builder — Derive rendered geometry from the same authored thread parameters. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/standard_parts.py

## Return to the release owner

- Versioned threaded-part/port record and inspector
- Compatibility fixtures for matching and incompatible pairs

## Independent acceptance checks

1. A right-hand single-start M8 × 1.25 fixture reports 1.25 mm lead, 60° nominal ISO profile and accepts the matching nut.
2. An M8 × 1.0 nut or opposite-hand nut returns the mismatched parameter; an unknown tolerance class never claims a verified fit.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 017` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 017. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
