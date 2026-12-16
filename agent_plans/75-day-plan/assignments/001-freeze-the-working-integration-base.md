# SZM Forge · Assignment 001 · Freeze the working integration base

Day 1 · 11 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Release integrator

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 001`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #24](https://github.com/Enigmaticzain/szm_forge/pull/24) is already in the reviewed tree. Verify before editing. Recheck the combined tree after #45. Match the compiled SHA and served bytes on a fresh profile. A subset of workflows cannot close F13.

## Required inputs

No numbered prerequisites. Check the existing submission and the release decision before assigning any builder.

**Mistakes register**  F13. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Give every lane a reproducible Forge checkout, an application entry point and evidence of what has already landed.

## Start in these repository paths

- scripts/forge_dev.py
- .github/workflows/full-build-release.yml
- AGENTS.md

## Implementation

1. Fetch main and compare ancestry with 01ec46730. Record the current SHA, active desktop UI location and exact Linux package workflow.
2. Inspect PRs 19 and 22 for existing mechanical work and UI path changes. Map touched paths and choose one owner for an overlapping interface.
3. Run the project’s existing frontend and CAD contract suites at the pinned base. Save the commands, skipped checks, logs and branch manifest with a baseline tag or immutable commit reference.
4. With the release owner, reserve a physical VR headset, an AR-capable device, the Linux reference machine, a domain reviewer and a lab or rights-cleared measured dataset for final qualification. Name a person and a fallback for each.

## Sources to reuse

- Forge developer entry point — Discover supported setup and check commands. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/scripts/forge_dev.py
- Mechanical PR 19 — Identify reusable parts and joint work before scheduling it. https://github.com/Enigmaticzain/szm_forge/pull/19
- Desktop folder PR 22 — Resolve source paths against the branch actually selected. https://github.com/Enigmaticzain/szm_forge/pull/22

## Return to the release owner

- Machine-readable baseline and branch ownership manifest
- Clean-profile smoke log and pinned run instructions

## Independent acceptance checks

1. A second checkout resolves the identical tree and starts the same interface.
2. A moved UI path or missing optional CAD kernel produces an explicit entry in the manifest.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 001` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 001. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
