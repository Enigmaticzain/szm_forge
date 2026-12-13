# SZM Forge · Assignment 137 · Define and exercise a portable extension contract

Day 69 · 17 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Platform engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 137`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 040 · Install and roll back verified library packs
- 061 · Freeze the input snapshot for each experiment
- 088 · Publish reusable engineering result evidence for the AI
- 134 · Ship a scalable rights-cleared catalogue pack

## User outcome

Let another engineer add one parts family or solver reader without editing Forge core.

## Start in these repository paths

- src/Scene/ComponentCatalog.cpp
- ai_service/external_engine_bridge.py
- agent_plans/roadmap_2026-12-06

## Implementation

1. Document one versioned manifest with identifiers, units, inputs, outputs, compatibility and source notices. Expose the smallest data or subprocess extension point the existing pack/runner supports.
2. Build a sample read-only result reader or a new parts family in a separate directory. Load through the normal extension UI or documented command, export its result and reopen a project that references it.
3. Exercise missing assets, unsupported version and a failed upgrade. Preserve prior working registry state and show which projects depend on the extension.

## Sources to reuse

- Forge architecture contracts — Preserve identity, units and ownership across application, solver and extension boundaries. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md
- SPDX license list — Normalize declared license identifiers and keep the original notices with the shipped files. https://github.com/spdx/license-list-data/tree/cc4fe1ac462bd3ad3c81a07234baf7d9541ee871

## Return to the release owner

- Extension contract and independent sample pack.
- Installation, rollback, and exact compatibility-test output.

## Independent acceptance checks

1. A clean checkout installs the sample through the documented entry point without edits to core.
2. A rejected update leaves prior projects usable. Unavailable extensions produce a named missing dependency.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 137` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 137. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
