# SZM Forge · Assignment 142 · Run a supervised first-use workshop

Day 71 · 19 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Product QA and engineering pilot

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 142`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 135 · Verify true-scale inspection on a VR headset
- 136 · Measure anchored AR placement and recovery
- 138 · Handoff a machine project between two engineers

## User outcome

Find workflow failures that automated tests miss when a new engineer builds and checks a machine.

## Start in these repository paths

- new ui/src/components/VirtualWorkshop.tsx
- new ui/src/offline/projectPersistence.ts
- agent_plans/roadmap_2026-12-06

## Implementation

1. Give two people unfamiliar with the fixture a clean profile, a drawing with dimensions and a short design-change task. Observe one desktop route and, where available, a physical XR inspection route.
2. Predeclare the finish conditions, time budget and permitted hints. Record where users lose unit context, confuse status or cannot recover. Store observations with consent and avoid collecting personal project data.
3. Convert each blocking issue into a minimal repeatable project or input sequence. Prioritize by impact, attach the responsible card and retest the fixed workflow with a fresh participant or independent tester.

## Sources to reuse

- Forge architecture contracts — Preserve identity, units and ownership across application, solver and extension boundaries. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md
- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md

## Return to the release owner

- An anonymized task/outcome table and ranked reproducible defects.
- Updated help text or fixes for the highest-impact blockers plus retest results.

## Independent acceptance checks

1. An independent tester can complete the design edit, inspect evidence and restore the project using only shipped guidance.
2. A blocked XR session or missing participant is recorded as untested for that route. A desktop pass cannot populate those device results.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 142` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 142. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
