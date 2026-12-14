# SZM Forge · Assignment 105 · Recover incomplete assistant actions without stale results

Day 53 · 01 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Reliability engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 105`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 101 · Commit and undo confirmed assistant edits
- 103 · Let the AI launch a real solver job

## User outcome

Keep an interrupted tool-and-solver sequence recoverable and understandable.

## Start in these repository paths

- ai_service/agentic_system.py
- ai_service/solvers/jobs.py
- ai_service/evidence/evidence_store.py

## Implementation

1. Track proposal, confirmation, queued job, result acceptance and cancellation with durable state transitions and one correlation ID.
2. Inject controlled interruption after confirming an edit and again after a job completes but before result attachment. Resume from the last committed event.
3. Provide a recovery panel listing pending work, matching project revision and the next permissible action.

## Sources to reuse

- ai_service/solvers/jobs.py — Reuse job identity and terminal-state behavior. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/jobs.py
- SQLite transactions — Review transaction and rollback guarantees for durable local state. https://www.sqlite.org/lang_transaction.html

## Return to the release owner

- A restart-safe action journal and recovery UI.
- Repeatable tests at two interruption points.

## Independent acceptance checks

1. After restart each logical edit and completed job appears once; an unchanged project can resume the pending result attachment.
2. After intervening edits, the old result is historical and the UI identifies the revision mismatch.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 105` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 105. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
