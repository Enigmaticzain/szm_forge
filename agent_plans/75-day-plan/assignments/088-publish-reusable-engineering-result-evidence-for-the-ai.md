# SZM Forge · Assignment 088 · Publish reusable engineering result evidence for the AI

Day 44 · 23 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  AI data-contract agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 088`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Record a physical reference, dimensions and tolerances before running a solver. Report convergence and unsupported cases.

## Required inputs

- 061 · Freeze the input snapshot for each experiment
- 083 · Inspect governed results across workspaces
- 085 · Expose uncertainty and local design sensitivity
- 087 · Replay measured or openly sourced response data

## User outcome

Give downstream AI agents typed, revision-bound facts that they can cite and retrieve locally.

## Start in these repository paths

- ai_service/solvers/contracts.py
- ai_service/solvers/jobs.py
- ai_service/solvers/registry.py
- new ui/src/store/ProjectContext.tsx

## Implementation

1. Project immutable results into a read-only record of entity IDs, method/version, key values, units, uncertainty, assumptions, source links and exact comparison window.
2. Add queries by project, revision, domain and validity. Require historical, synthetic or stale records to carry their explicit labels.
3. Export a small local JSONL evaluation set from the two release fixtures and write a dataset card documenting origin, rights, intended use and fixed held-out IDs.

## Sources to reuse

- Hugging Face dataset cards — Use dataset-card metadata and provenance conventions for an offline-first local artifact. https://huggingface.co/docs/hub/datasets-cards
- Pinned Forge implementation — Reuse the current result provenance schema and hash. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/solvers/contracts.py

## Return to the release owner

- Read-only evidence API and local export schema
- Two-machine JSONL evidence pack and dataset card

## Independent acceptance checks

1. Query the fan study at its saved revision and recover Q and units matching the stored solver output. Repeating the query must preserve the same evidence ID.
2. A stale query cannot return a prior answer as current. Rows lacking units, source rights or revision fail the evidence export.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 088` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 088. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
