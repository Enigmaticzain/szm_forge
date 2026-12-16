# SZM Forge · Assignment 045 · Validate keys, keyways and bearing seats

Day 23 · 02 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Mechanical interfaces engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 045`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 038 · Classify shaft fits from signed tolerance limits
- 041 · Snap actual part ports in the assembly editor

## User outcome

Assemble a keyed gear and supported shaft using geometric and dimensional compatibility.

## Start in these repository paths

- cad_service/standard_parts.py
- src/Assembly/AttachmentManager.cpp
- src/Assembly/AssemblyGraph.cpp

## Implementation

1. Import the existing PR #19 key and shaft families and their port rules. Check the hub and shaft sides separately for width, available depth and seat extent.
2. Model the visible keyway cuts or record their omission in each representation. Surface any range-only and undeclared properties to the user.
3. Provide a small bench assembly using a shaft, keyed gear and one bearing. Attach all components through port IDs.

## Sources to reuse

- SZM Forge · Library.cpp — Reuse the existing gearbox keys, stepped journals and bearing records. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Library.cpp
- SZM Forge · Compatibility.cpp — Use existing key/keyway conflict and seat-width outcomes. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/src/Mechanical/Compatibility.cpp

## Return to the release owner

- A keyed shaft subassembly that can be reopened and edited.
- Port-level compatibility results and annotated cross-section fixture.

## Independent acceptance checks

1. A valid key/shaft/hub fixture reaches its intended seated pose and the measured key and slot widths match the selected records.
2. An oversized key and a too-short bearing seat give distinct diagnostics; absent load capacity is shown as unknown.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 045` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 045. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
