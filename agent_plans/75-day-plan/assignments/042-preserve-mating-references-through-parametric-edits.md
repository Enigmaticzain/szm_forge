# SZM Forge · Assignment 042 · Preserve mating references through parametric edits

Day 21 · 31 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  CAD kernel engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 042`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 033 · Version family definitions and individual occurrences
- 035 · Build a versioned family generator

## User outcome

Keep a joint tied to its intended authored datum when a model changes topology.

## Start in these repository paths

- cad_service/documents.py
- src/Assembly/AssemblyGraph.cpp
- cad_service/main.py

## Implementation

1. Expose stable feature/port references alongside B-rep face evidence in the adapter. Resolve authored datums before searching regenerated faces.
2. Edit the thickness of a drilled plate and regenerate. Reattach the mate only if the selection resolves uniquely to the expected feature and orientation.
3. Carry an ambiguous or deleted target as an actionable unresolved reference in project validation. Invalidate dependent reports and preserve the user’s original selection.

## Sources to reuse

- SZM Forge · document.py — Reuse the feature dependency and topology naming candidate. https://github.com/Enigmaticzain/szm_forge/blob/b823e123b423079952a4eb6fae13742354306248/cad_kernel/document.py
- SZM Forge · PortMates.cpp — Connect stable datum IDs to mechanical mates. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/PortMates.cpp

## Return to the release owner

- Persistent mating-reference resolver and repair affordance.
- Fixture covering a surviving hole, an ambiguous pair and a deleted feature.

## Independent acceptance checks

1. A plate thickness edit preserves the hole-axis mate and updates its world location; the matching instance IDs survive reopen.
2. Deleting the hole marks only dependent mates unresolved and leaves unrelated mates valid, with no silent attachment to a nearest face.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 042` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 042. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
