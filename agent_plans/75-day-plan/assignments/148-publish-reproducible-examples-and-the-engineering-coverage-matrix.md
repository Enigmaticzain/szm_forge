# SZM Forge · Assignment 148 · Publish reproducible examples and the engineering coverage matrix

Day 74 · 22 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Documentation engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 148`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 142 · Run a supervised first-use workshop
- 143 · Freeze the release notices and provenance manifest
- 144 · Replay domain evidence on the packaged application
- 146 · Rehearse recovery and release rollback

## User outcome

Allow a new user to select a supported engineering problem and reproduce it on their own hardware.

## Start in these repository paths

- agent_plans/roadmap_2026-12-06
- scripts/package_appimage.sh
- training/DATASET_SOURCE_STATUS.md

## Implementation

1. Write one short path per fixture from install and source acquisition through edit, solve, independent comparison and restore. Name units, version, hardware, time and expected numbers.
2. Build a lookup table by domain, experiment, model fidelity, input range, validation reference, optional runtime, hardware and known limitations. Split synthetic, independent-simulation and measured cases.
3. Let an independent operator follow one desktop tutorial and one optional-pack tutorial on clean profiles. Record missing steps and edit the final guides.

## Sources to reuse

- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md
- Forge resource budgets — Set separate budgets for CPU-only editing, optional physics and optional inference. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md

## Return to the release owner

- Versioned example set, tutorials and a claim-to-evidence table.
- User-facing costs, first-run requirements and independently observed reproduction times.

## Independent acceptance checks

1. A clean-profile reader matches documented outputs within the published tolerance using only the listed materials.
2. Every capability advertised for the release links to a passing evidence row, and each unverified item has an accurately scoped status.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 148` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 148. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
