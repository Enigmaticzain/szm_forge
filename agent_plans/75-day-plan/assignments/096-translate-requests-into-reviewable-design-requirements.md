# SZM Forge · Assignment 096 · Translate requests into reviewable design requirements

Day 48 · 27 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  AI workflow engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 096`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 092 · Expose immutable engineering evidence to the assistant
- 094 · Integrate an optional local model runtime

## User outcome

Convert a request such as a reduction gearbox for a specified motor into a typed engineering brief.

## Start in these repository paths

- ai_service/design_workflow.py
- ai_service/evidence/spec_models.py
- new ui/src/components/AIChatBot.tsx

## Implementation

1. Define fields for intended machine, measurable target/range, unit, constraint, fixed design choices, missing data, assumptions and source of each condition.
2. Extend the existing workflow to extract a draft and let the user accept or edit individual conditions. Leave unknown values absent and request only inputs needed for the next solver or design decision.
3. Attach the confirmed brief to the project revision and make it reopenable in both the assistant and engineering workspace.

## Sources to reuse

- ai_service/evidence/spec_models.py — Extend validated project specification models instead of keeping a second free-text requirements list. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/evidence/spec_models.py
- JSON Schema — Validate ranges, enumerations and explicit units at the request boundary. https://json-schema.org/understanding-json-schema/

## Return to the release owner

- A requirements record and review UI.
- Three runnable examples covering gearbox, fan and an incomplete request.

## Independent acceptance checks

1. A request for 240 RPM output and 10 N·m input preserves both numbers and dimensions after reopening.
2. A missing motor input speed triggers a clarification or an explicit assumption; the system cannot claim it has computed the ratio.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 096` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 096. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
