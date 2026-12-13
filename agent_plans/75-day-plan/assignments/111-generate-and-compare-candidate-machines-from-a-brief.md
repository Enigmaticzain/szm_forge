# SZM Forge · Assignment 111 · Generate and compare candidate machines from a brief

Day 56 · 04 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Engineering AI lead

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 111`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 096 · Translate requests into reviewable design requirements
- 097 · Expose read-only engineering tools with typed results
- 099 · Create revision-bound edit proposals
- 103 · Let the AI launch a real solver job
- 107 · Optimize a small gearbox design space with the real solver

## User outcome

Turn a performance requirement into two physically distinct, editable candidate assemblies.

## Start in these repository paths

- ai_service/design_workflow.py
- ai_service/text_to_cad.py
- ai_service/evidence/spec_builder.py

## Implementation

1. Build a component-selection tool over actual catalog IDs and feasible interfaces. Produce two alternatives from known compatible templates or patterns for the accepted gearbox or fan brief.
2. Create each alternative in a separate scratch revision and execute the same dimensional checks, interference test and operating-point solve.
3. Show both candidate BOMs, comparable results, assumptions and unmet constraints. Applying one design uses the reviewed proposal transaction.

## Sources to reuse

- ai_service/design_workflow.py — Extend the orchestration path that coordinates design and verification. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/design_workflow.py
- ai_service/evidence/spec_builder.py — Construct validated part specifications from tool results. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/evidence/spec_builder.py

## Return to the release owner

- Two editable scratch designs and an evidence-backed comparison view.
- A reproducible transcript and project delta for the selected candidate.

## Independent acceptance checks

1. Changing the requested ratio leads to a changed physical tooth selection or an explicit infeasibility result.
2. An unavailable bearing size cannot be invented; the assistant identifies the missing fit or offers a catalogued compatible design.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 111` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 111. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
