# SZM Forge · Assignment 092 · Expose immutable engineering evidence to the assistant

Day 46 · 25 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Project data engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 092`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 090 · Accept the gearbox and fan reference experiments

## User outcome

Give every assistant response a resolvable reference to the inputs and solver results it uses.

## Start in these repository paths

- ai_service/evidence/evidence_store.py
- ai_service/evidence/adapter.py
- ai_service/solvers

## Implementation

1. Trace how the last gearbox run and fan run are persisted. Define a compact evidence view containing project, part and run IDs, revision, units, method, assumptions, result state and reference hashes.
2. Extend the existing adapter and evidence store with read-only lookups for those views. Carry a reason for missing or expired evidence.
3. Show a human-readable model/run citation that opens the matching record after a fresh project reopen.

## Sources to reuse

- ai_service/evidence/evidence_store.py — Reuse existing record persistence and model identity. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/evidence/evidence_store.py
- W3C PROV overview — Map entity, activity and derivation semantics to the existing schema without introducing a second backing store. https://www.w3.org/TR/prov-overview/

## Return to the release owner

- A versioned evidence-view contract and two real run records.
- A working evidence-link resolver with reload tests.

## Independent acceptance checks

1. Both reference runs resolve to the same inputs, units and revisions after restart.
2. Editing gear tooth count marks the prior current-result lookup stale and preserves the prior result as history.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 092` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 092. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
