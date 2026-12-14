# SZM Forge · Assignment 146 · Rehearse recovery and release rollback

Day 73 · 21 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Reliability engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 146`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 138 · Handoff a machine project between two engineers
- 141 · Prove the free offline install and optional packs
- 143 · Freeze the release notices and provenance manifest

## User outcome

Recover saved projects and a working desktop build after a failed update.

## Start in these repository paths

- scripts/package_appimage.sh
- new ui/src/offline/projectPersistence.ts
- .github/workflows/full-build-release.yml

## Implementation

1. Install the previous accepted build, create a machine with results and export a recovery copy. Upgrade with representative old projects, including a versioned library pack and optional solver.
2. Interrupt a save and a pack update in isolated test profiles. Verify transactional restoration, checksums, earlier revisions and clear mismatch diagnostics.
3. Reinstall or roll back to the previous software with its compatible project copy. Distinguish forward-only schema changes and provide an explicit recovery route before migration.

## Sources to reuse

- Forge Linux packaging — Build from the existing package script and record every change to the runtime payload. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/scripts/package_appimage.sh
- Forge architecture contracts — Preserve identity, units and ownership across application, solver and extension boundaries. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md

## Return to the release owner

- Tested upgrade/rollback playbook, compatibility table and before/after checksums.
- Saved recovery fixtures and observed behavior after each interruption.

## Independent acceptance checks

1. The last valid machine remains recoverable with the same occurrence IDs, dimensions and revision references.
2. Rollback instructions work on a clean test profile and do not overwrite the user's newer original project.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 146` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 146. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
