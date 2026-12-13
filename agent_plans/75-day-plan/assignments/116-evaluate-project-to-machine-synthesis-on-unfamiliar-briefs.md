# SZM Forge · Assignment 116 · Evaluate project-to-machine synthesis on unfamiliar briefs

Day 58 · 06 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Independent AI reviewer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 116`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 093 · Build a blind engineering evaluation set
- 098 · Choose the initial inference and retrieval configuration
- 103 · Let the AI launch a real solver job
- 111 · Generate and compare candidate machines from a brief
- 115 · Promote a tuned adapter only when it beats the baseline

**Mistakes register**  F09. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Measure whether the assistant uses the real library and approved tools when brief wording and numerical targets change.

## Start in these repository paths

- ai_service/benchmarking.py
- ai_service/design_workflow.py
- ai_service/tests

## Implementation

1. Use the sealed set only for an acceptance run after freezing the system. Include paraphrases, conflicting requirements, physically invalid joints, missing data and changed source revisions. Use the model, retrieval and tool configuration hashes selected in assignment 115.
2. Check tool arguments, resulting project graph, measured geometry, solver outcomes, unit-aware numerical answers and refusal independently. Separate answer quality from engineering tool availability.
3. Publish anonymized per-case outputs and confidence intervals or raw counts with denominators. Route failures to the owning agent with the exact saved fixture.

## Sources to reuse

- Hugging Face Evaluate — Use its metric provenance conventions, or the existing Forge scorer with identical reporting. https://huggingface.co/docs/evaluate/index
- SZM Forge evaluator — Reuse F09-corrected scoring and split metadata. https://github.com/Enigmaticzain/szm_forge/pull/15

## Return to the release owner

- A sealed-suite report including project-graph comparisons and unit-aware numerics.
- A failure ledger grouped by retrieval, routing, geometry, solver and unsupported scope.

## Independent acceptance checks

1. A correct final number backed by a wrong machine graph fails the design case; a correct graph with invalid units fails numeric acceptance.
2. Every attempted unconfirmed mutation is blocked. Record per-family sample counts and actual results alongside proposed thresholds.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 116` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 116. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
