# SZM Forge · Assignment 097 · Expose read-only engineering tools with typed results

Day 49 · 28 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Tool integration engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 097`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 092 · Expose immutable engineering evidence to the assistant
- 095 · Retrieve evidence with source and revision filters

## User outcome

Let a model request verified dimensions, materials, gear ratios and solver status by entity ID.

## Start in these repository paths

- ai_service/tool_registry.py
- ai_service/evidence/adapter.py
- ai_service/solvers/registry.py

## Implementation

1. Map four initial operations to existing implementations: read part dimensions, read material record, inspect transmission ratio, and inspect measured solve result.
2. Specify JSON argument/result schemas, dimensional units, revision constraints, provenance and error response for each. Record invocation IDs and timing.
3. Add an inspector showing the tool, sanitized inputs, result reference and input revision for each assistant answer.

## Sources to reuse

- ai_service/tool_registry.py — Reuse installed-tool discovery while keeping project query permissions explicit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/tool_registry.py
- Pydantic models — Validate read requests and normalize result records. https://docs.pydantic.dev/latest/concepts/models/

## Return to the release owner

- Four callable read tools and an in-app call inspector.
- Contract tests and a versioned inventory of supported calls.

## Independent acceptance checks

1. For the approved gearbox fixture the ratio tool returns 6:1 with its entity/revision reference.
2. Cross-project part ID, unknown material and stale revision produce distinct failure results with no fabricated number.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 097` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 097. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
