# SZM Forge · Assignment 091 · Repair the numeric answer scorer

Day 46 · 25 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  AI evaluation engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 091`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 090 · Accept the gearbox and fan reference experiments

**Mistakes register**  F09. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Make engineering scores depend on the declared final quantity, including its unit.

## Start in these repository paths

- ai_service/tests
- ai_service/benchmarking.py
- machine_data

## Implementation

1. Recover the evaluator from PR 15 on its actual revision and run its smoke set with the frozen baseline model. Record question, returned text, converted quantity and score.
2. Parse a structured final value/unit when available. For text, isolate the final answer and flag contradictory or ambiguous conclusions. Keep quoted material and intermediate values available for debugging.
3. Re-score the original fixtures plus adversarial grading examples. Produce before/after counts by answer kind and classify each changed decision.

## Sources to reuse

- SZM Forge PR 15 — Reuse the evaluator, split manifests and disabled-capability tests; compare its head to the current baseline. https://github.com/Enigmaticzain/szm_forge/pull/15
- Pint quantities — Use dimension-aware normalization or verify the existing converter against identical cases. https://pint.readthedocs.io/en/stable/

## Return to the release owner

- A tested scorer and versioned scoring policy.
- A per-case report linking changed verdicts to examples.

## Independent acceptance checks

1. For 100 mm in metres, “0.1 m is wrong; final 2 m” fails, “0.1 m” passes, and “100 mm” passes when equivalent units are permitted.
2. A correct intermediate number followed by a different final number fails. A bare number where a unit is mandatory cannot pass.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 091` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 091. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
