# SZM Forge · Assignment 054 · Report a dimensional tolerance stack

Day 27 · 06 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Dimensional analysis engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 054`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 034 · Add provenance-aware materials to parts
- 038 · Classify shaft fits from signed tolerance limits
- 047 · Parametrize the bearing housing and its mounting datums
- 051 · Construct the physical gearbox in the normal editor

## User outcome

Quantify axial endplay from explicit component limits and show which dimensions drive the result.

## Start in these repository paths

- src/Assembly/AssemblyGraph.cpp
- cad_service/main.py
- webui/src/components/MechanicalView.tsx

## Implementation

1. Build a signed axial chain between housing shoulder datums, bearings and spacer. Tag contributions by occurrence and source revision.
2. Compute worst-case min/max endplay with consistent units. Add optional statistical analysis only if the dataset defines the distributions and the user selects it.
3. Display the signed chain and highlight dimensions changed since the last solved revision.

## Sources to reuse

- SZM Forge · Ports.cpp — Reuse declared local frames and signed deviations. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Ports.cpp
- SZM Forge · AssemblyGraph.cpp — Resolve each contribution by instance relationship. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/src/Assembly/AssemblyGraph.cpp

## Return to the release owner

- Repeatable axial stack calculation and component-linked result display.
- Synthetic 50 mm and missing-tolerance reference projects.

## Independent acceptance checks

1. For housing span [49.95,50.05] mm and captured stack [49.78,49.82] mm, report endplay [0.13,0.27] mm.
2. An omitted component tolerance yields an incomplete bound with the source ID. Swapping endpoints reverses the signed convention consistently.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 054` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 054. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
