# SZM Forge · Assignment 037 · Switch between lightweight and detailed geometry

Day 19 · 29 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  CAD rendering engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 037`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 035 · Build a versioned family generator
- 036 · Specify and inspect a full thread profile

**Mistakes register**  F04. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Keep large assemblies responsive while letting the user inspect, measure and export a real helical thread.

## Start in these repository paths

- cad_service/standard_parts.py
- webui/src/components/CadWorkbench.tsx
- cad_service/documents.py

## Implementation

1. Cache separate envelope and detailed meshes under the same part definition and occurrence IDs. Set display modes explicitly in the inspector.
2. Route detailed export to the validated thread builder and mark the representation used in exported metadata. Reuse day-15 F04 geometry checks.
3. Instrument cold build time, cache-hit time and vertex count in a 100-fastener scene; choose a threshold based on the recorded test host.

## Sources to reuse

- SZM Forge · standard_parts.py — Use the storage-independent mesh generator. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/standard_parts.py
- trimesh — Reload exports and section triangles to measure winding and extents independently. https://trimesh.org/

## Return to the release owner

- Switchable representation path and cache telemetry.
- M8 left/right export and 100-occurrence benchmark logs.

## Independent acceptance checks

1. Changing display detail leaves all 100 IDs, assembly transforms, and BOM counts unchanged; detailed rods measure 8 mm major diameter and 1.25 mm pitch within the fixture tolerance.
2. A request for a supported detailed export cannot silently emit an envelope. An unsupported exact format reports the actual capability.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 037` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 037. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
