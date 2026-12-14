# SZM Forge · Assignment 149 · Freeze and independently reproduce the release candidate

Day 75 · 23 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Integration and release lead

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 149`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 135 · Verify true-scale inspection on a VR headset
- 136 · Measure anchored AR placement and recovery
- 137 · Define and exercise a portable extension contract
- 139 · Measure interactive performance on a large project
- 143 · Freeze the release notices and provenance manifest
- 145 · Close the mistakes register on the candidate
- 146 · Rehearse recovery and release rollback
- 147 · Run the unannounced machine design challenge
- 148 · Publish reproducible examples and the engineering coverage matrix

## User outcome

Identify the exact software, assets and evidence a final release decision will cover.

## Start in these repository paths

- .github/workflows/full-build-release.yml
- scripts/package_appimage.sh
- agent_plans/roadmap_2026-12-06

## Implementation

1. Create a release candidate from accepted SHAs, with immutable lockfiles and checksummed packs, model configuration, measured datasets and examples. Use digests or fetch recipes for separately distributed content.
2. A second builder rebuilds from the candidate on a clean supported environment. Compare binary hashes when reproducible and investigate mismatches, including timestamps, signatures and toolchain differences.
3. Install the actual candidate artifact, rerun the five milestone rehearsals and link each to the build hash. Freeze a rollback candidate. Any change after evidence collection invalidates affected checks.

## Sources to reuse

- Forge Linux packaging — Build from the existing package script and record every change to the runtime payload. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/scripts/package_appimage.sh
- SPDX license list — Normalize declared license identifiers and keep the original notices with the shipped files. https://github.com/spdx/license-list-data/tree/cc4fe1ac462bd3ad3c81a07234baf7d9541ee871
- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md

## Return to the release owner

- Candidate revision and artifact digest manifest, build transcript, independent comparison and rollback target.
- One release evidence index with actual passed, failed, limited and untested capabilities.

## Independent acceptance checks

1. Every advertised capability has a passing result on this candidate or is explicitly excluded from the proposed release scope.
2. A changed binary, dataset, model config or pack digest triggers the appropriate rerun before approval.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 149` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 149. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
