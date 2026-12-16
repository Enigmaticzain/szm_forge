# SZM Forge · Assignment 038 · Classify shaft fits from signed tolerance limits

Day 19 · 29 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical metrology engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 038`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 033 · Version family definitions and individual occurrences

## User outcome

Use explicit hole and shaft limits to decide clearance, transition or interference at a bearing seat.

## Start in these repository paths

- src/Assembly/AttachmentManager.cpp
- src/Assembly/Mates.hpp
- src/Assembly/Definitions.hpp

## Implementation

1. Adapt PR #19’s cylindrical-fit classifier and distinguish undeclared limits from exact design dimensions.
2. Display minimum and maximum clearance in micrometres in the mating inspector, preserving SI internally. Connect the result to snap eligibility.
3. Add a small synthetic table for tests and cite licensed or shareable data separately for any named standard fit class.

## Sources to reuse

- SZM Forge · Compatibility.cpp — Reuse boundary checks and explicit indeterminate outcomes. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Compatibility.cpp
- SZM Forge · PART_PORT_CONTRACT.md — Match the existing tolerance and issue-code conventions. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/docs/mechanical/PART_PORT_CONTRACT.md

## Return to the release owner

- Fit inspector and reason-coded compatibility response.
- Exact-limit regression cases for clearance, transition and interference.

## Independent acceptance checks

1. A 20.000–20.020 mm hole with 19.970–19.990 mm shaft gives 0.010–0.050 mm clearance.
2. An interval straddling zero is transition; missing limits remain undetermined. A reversed lower/upper limit is rejected.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 038` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 038. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
