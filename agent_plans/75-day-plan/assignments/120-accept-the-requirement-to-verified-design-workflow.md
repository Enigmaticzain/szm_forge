# SZM Forge · Assignment 120 · Accept the requirement-to-verified-design workflow

Day 60 · 08 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Release integrator and independent domain reviewer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 120`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Use a withheld requirement and test ambiguity, permission to edit, numerical correctness, stale inputs and recovery from a wrong suggestion.

## Required inputs

- 118 · Profile the complete free local engineering loop
- 119 · Rebuild two AI-generated alternatives from independent evidence

## User outcome

Demonstrate a user changing a real machine through the assistant, measuring the result and preparing a manufacturing handoff.

## Start in these repository paths

- new ui/src/components/AIChatBot.tsx
- new ui/src/components/ManufacturingDashboard.tsx
- ai_service/evidence/tests/test_integrated_workflow.py
- tests

## Implementation

1. On the candidate build, start from the saved engineering brief and ask for a gearbox revision that meets a changed output-speed target. Inspect two alternatives, confirm the physical parameter change and run the supported solver.
2. Open the regenerated geometry, numerical result, drawing, DFM finding and virtual machining report. Save, reopen on a clean profile and verify source IDs and revisions. Exercise the fan’s distinct target/telemetry workflow as a second machine.
3. Have an independent reviewer replay missing input, stale revision, unavailable solver and withheld confirmation. Publish only the verified scope and carry unresolved device or physics checks into the release wave.

## Sources to reuse

- SZM Forge validation framework — Use the project’s verification tiers and tolerance policy. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md
- new ui/src/store/ProjectContext.persistence.test.tsx — Reuse recovery fixtures and preserve project identities. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/store/ProjectContext.persistence.test.tsx

## Return to the release owner

- A signed-off acceptance matrix, two saved machine variants and tool-call evidence.
- A replayable dossier containing source versions, build SHA, project revisions, measured results, time/memory and unresolved gates.

## Independent acceptance checks

1. With 1,440 RPM input and confirmed 4:1 design, independently verify 360 RPM ideal output, machine graph and current solver/DFM revisions after reopen.
2. A stale or unconfirmed proposal changes zero engineering parameters; the operating-point or safety claim stays unresolved when its required evidence is unavailable.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 120` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 120. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
