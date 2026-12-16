# SZM Forge · Assignment 004 · Qualify the exact CAD kernel runtime

Day 2 · 12 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  CAD platform engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 004`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #38](https://github.com/Enigmaticzain/szm_forge/pull/38) is already in the reviewed tree. Verify before editing. Run the pinned CAD exact and mesh requirements in separate environments. Confirm a real STEP round trip versus an explicit mesh refusal.

## Required inputs

- 001 · Freeze the working integration base
- 002 · Build a metrology fixture other agents can run

## User outcome

Make the exact solid modeling route observable and reproducible on the target Linux system.

## Start in these repository paths

- cad_service/main.py
- cad_service/requirements.txt
- tests/test_cad_service_contract.py

## Implementation

1. Compare the integrated CadQuery/OCP versions with the independent CAD branch and choose one tested version set. Preserve editor storage and catalogue routes when porting modules.
2. Add capability probing for native libraries, exact shape creation and STEP round trip. Keep the optional mesh preview usable when the kernel is absent.
3. Expose kernel identity and representation on the capability screen and in each measured result. Pin the ABI, native library requirements and dependency notices.

## Sources to reuse

- Candidate CAD implementation — Reuse its exact shape and exchange fixtures. https://github.com/Enigmaticzain/szm_forge/tree/b823e123b423079952a4eb6fae13742354306248
- OCCT overview — Use B-Rep validity and STEP exchange APIs supported by the pinned release. https://dev.opencascade.org/doc/overview/html/

## Return to the release owner

- Reproducible exact-kernel runtime configuration
- Capability probe and representation-aware UI/API response

## Independent acceptance checks

1. Create a 10 mm cube with exact volume 1,000 mm³ and reopen its STEP file in an independent reader.
2. Start with OCP absent; exact-geometry operations expose the missing capability and mesh exports retain their declared representation.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 004` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 004. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
