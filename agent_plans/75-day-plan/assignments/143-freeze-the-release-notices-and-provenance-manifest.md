# SZM Forge · Assignment 143 · Freeze the release notices and provenance manifest

Day 72 · 20 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Distribution engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 143`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 032 · Record redistribution rights for each part source
- 122 · Lock reference measurements before tuning
- 134 · Ship a scalable rights-cleared catalogue pack
- 137 · Define and exercise a portable extension contract
- 141 · Prove the free offline install and optional packs

## User outcome

Let release users identify the origin and redistribution terms of each shipped component and optional pack.

## Start in these repository paths

- scripts/package_appimage.sh
- .github/workflows/full-build-release.yml
- training/DATASET_SOURCE_STATUS.md

## Implementation

1. Inventory the actual installer and download manifests. Separate code, numerical libraries, standards-derived data, CAD assets, examples, datasets and model weights. Match every shipped entry to an immutable digest, notice and upstream terms.
2. Run an SPDX-compatible SBOM generator on the package, then manually check copied data and weights missing from package-manager output. Resolve restricted assets through permitted distribution, independently authored substitutes or documented user-supplied inputs.
3. Build the effective distribution after decisions and compare its content to the manifest. Report which features remain available with each lawful subset.

## Sources to reuse

- SPDX license list — Normalize declared license identifiers and keep the original notices with the shipped files. https://github.com/spdx/license-list-data/tree/cc4fe1ac462bd3ad3c81a07234baf7d9541ee871
- Forge Linux packaging — Build from the existing package script and record every change to the runtime payload. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/scripts/package_appimage.sh

## Return to the release owner

- Machine-readable SBOM, human-readable notices and fetch/verify instructions.
- A payload-versus-manifest diff including unresolved excluded items.

## Independent acceptance checks

1. All shipped third-party files map to a reviewed record with any required attribution and redistribution materials.
2. Deliberately remove a source record on a scratch build and show the packaging check catches the unexplained asset.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 143` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 143. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
