# SZM Forge · Assignment 009 · Route standard-part exports to their real geometry representation

Day 5 · 15 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  CAD service engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 009`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #34](https://github.com/Enigmaticzain/szm_forge/pull/34) is already in the reviewed tree. Verify before editing. Retain the structured refusal for mesh-native STEP. Assert the response format and exact geometry as well as HTTP status.

## Required inputs

- 003 · Integrate the reviewed USD and thread repairs
- 004 · Qualify the exact CAD kernel runtime

## User outcome

Allow supported fastener mesh exports under both runtime configurations and report exact-exchange capability by part type.

## Start in these repository paths

- cad_service/main.py
- cad_service/standard_parts.py
- tests/test_cad_service_contract.py
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Inspect /cad/export when OpenCascade is active. Route mesh-native standard part definitions through their existing mesh builder for STL/PLY.
2. Keep exact export on a verified B-Rep implementation for classes with that capability. Return a structured unsupported status for mesh-only exact STEP requests.
3. Populate export controls from representation capability and cache by representation, parameter set and source revision.

## Sources to reuse

- CAD export dispatcher — Preserve primitive B-Rep export while routing catalogue meshes. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/main.py
- trimesh — Reread and measure exported triangle meshes independently. https://trimesh.org/

## Return to the release owner

- Per-spec export capability and dispatch
- Backend-mode and cache-invalidation regression tests

## Independent acceptance checks

1. With and without OCP, an M8 threaded-rod STL imports as a closed mesh with 8 mm major diameter; the OCP-enabled box still exports valid STEP.
2. Requesting exact STEP for an unsupported mesh-native rod gives a named capability response and leaves no stale download.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 009` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 009. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
