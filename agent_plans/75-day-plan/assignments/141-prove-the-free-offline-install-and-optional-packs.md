# SZM Forge · Assignment 141 · Prove the free offline install and optional packs

Day 71 · 19 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Release engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 141`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 029 · Build and replay the Linux release candidate
- 118 · Profile the complete free local engineering loop
- 134 · Ship a scalable rights-cleared catalogue pack
- 137 · Define and exercise a portable extension contract
- 139 · Measure interactive performance on a large project

## User outcome

Install the core app on a clean Linux machine and complete the documented free workflow with the network disconnected.

## Start in these repository paths

- scripts/package_appimage.sh
- .github/workflows/full-build-release.yml
- new ui/src/offline/projectPersistence.ts

## Implementation

1. Declare the supported Linux image and actual hardware. Build the installer and optional CAD/solver/model packs with licenses, checksums, disk estimates and a documented offline transfer path.
2. On an empty profile install only the promised core, then install the optional local reference stack from removable or local storage. Exercise design, solver and assistant paths at the corresponding capability level.
3. Disable network access, simulate a missing pack and an interrupted pack upgrade, then restore. Audit logs for implicit remote calls, credential prompts and misleading success.

## Sources to reuse

- Forge Linux packaging — Build from the existing package script and record every change to the runtime payload. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/scripts/package_appimage.sh
- Forge resource budgets — Set separate budgets for CPU-only editing, optional physics and optional inference. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md

## Return to the release owner

- Release candidate hashes, bill of installed files, peak resources and clean-install transcript.
- A core/optional matrix with observed offline features, disk use and setup time.

## Independent acceptance checks

1. A fresh machine reproduces the documented offline reference project using only listed artifacts and no paid account.
2. Missing or corrupt packs show an actionable status and preserve unrelated local edit/save capabilities.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 141` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 141. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
