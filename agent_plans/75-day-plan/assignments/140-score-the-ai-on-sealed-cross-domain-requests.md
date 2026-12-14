# SZM Forge · Assignment 140 · Score the AI on sealed cross-domain requests

Day 70 · 18 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Independent AI evaluator

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 140`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 093 · Build a blind engineering evaluation set
- 115 · Promote a tuned adapter only when it beats the baseline
- 119 · Rebuild two AI-generated alternatives from independent evidence
- 132 · Compare suspension and duct design alternatives
- 133 · Correlate bracket modes with a physical reference

## User outcome

Measure whether the assistant can safely translate unfamiliar engineering requirements into evidence-backed project edits.

## Start in these repository paths

- ai_service/solvers/benchmarks/fixtures.py
- training/DATASET_SOURCE_STATUS.md
- ai_service/engines/optimization_engine.py

## Implementation

1. A reviewer seals at least 12 previously unseen cases spanning edits, units, material limits, solver choice, ambiguous requirements and infeasible constraints. Keep prompts and answers out of model-visible retrieval and tuning.
2. Run the released local model configuration with frozen tools and a clean project per case. Record exact proposed actions, citations, human approval event, resulting revision and actual solver outputs.
3. Score per class against an independent oracle. Mark empty evidence, stale results, wrong units and fabricated tool completion explicitly. Keep model runs and deterministic engineering checks separately identifiable.

## Sources to reuse

- Hugging Face Datasets — Load local or pinned test fixtures, record split hashes and keep evaluation prompts sealed. https://github.com/huggingface/datasets/tree/47755a1fb06c03c385e97484f0cc32faeeb8a483
- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md

## Return to the release owner

- Sealed split manifest, raw tool logs and per-case score sheet.
- An error analysis and a list of actions to disable or correct.

## Independent acceptance checks

1. Every accepted edit reproduces on a fresh checkout, has matching revision evidence and passes the engineering oracle.
2. Any unauthorized edit or unflagged critical wrong-unit action blocks that action class regardless of aggregate performance.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 140` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 140. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
