# SZM Forge · Assignment 020 · Assemble the first two-plate joint

Day 10 · 20 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Mechanical assembly engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 020`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #39](https://github.com/Enigmaticzain/szm_forge/pull/39) is outside the reviewed tree. PR #39 has an empty src/Mechanical/CMakeLists.txt and references SZM_Mechanical_Port. Reuse the compatible components after 015 and other inputs pass. Prove configure, link, two-plate UI assembly, undo, save and reopen. Keep unrelated #19 changes out.

## Required inputs

- 008 · Reject dangling project references and recover valid saves
- 015 · Drill a datum-referenced clearance hole
- 017 · Represent thread geometry and mating limits
- 018 · Compute assembly bounds in the world frame

**Mistakes register**  F03. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Place a bolt, washer and nut through aligned clearance holes using reusable port and mate commands.

## Start in these repository paths

- new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx
- src/Assembly/AttachmentManager.cpp
- src/Assembly/Mates.hpp
- src/Assembly/AssemblyGraph.cpp

## Implementation

1. Compare the #39 port implementation with #19. Select one compatible mating path after matching identifiers to the canonical project.
2. Pick hole axes and seating faces in the supported desktop surface, preview the transform and commit the two-plate connection with stable occurrence IDs.
3. Show constrained/free degrees of freedom, hardware mate compatibility and recoverable diagnostics. Undo and reopen must preserve part identities.

## Sources to reuse

- Existing snap/joint work — Reuse compatible snapping, transform and mate tests. https://github.com/Enigmaticzain/szm_forge/pull/19
- Forge assembly graph — Persist occurrences, joints and dependency order. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/src/Assembly/AssemblyGraph.cpp

## Return to the release owner

- Interactive two-plate bolted joint
- Saved valid and intentionally incompatible assembly files

## Independent acceptance checks

1. Two 6 mm plates have aligned axes and coincident mating faces within the declared CAD placement tolerance; a matching M8 assembly reopens without drift.
2. Wrong-handed nuts, inconsistent mate directions or missing part references are reported before committing the joint.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 020` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 020. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
