# SZM Forge · Assignment 115 · Promote a tuned adapter only when it beats the baseline

Day 58 · 06 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Model release engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 115`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 098 · Choose the initial inference and retrieval configuration
- 111 · Generate and compare candidate machines from a brief
- 113 · Create an optional free-compute adaptation run

## User outcome

Choose an inference profile using a controlled offline comparison under identical tools and budgets.

## Start in these repository paths

- ai_service/ai/llm_provider.py
- training/colab_finetune_workflow.py
- ai_service/benchmarking.py

## Implementation

1. Compare the fixed baseline with the optional adapted model on a development selection set under identical prompts, retrieval, hardware and solver interfaces.
2. Select the winner using preregistered numeric, grounding, confirmation, error and runtime limits. Retain the existing model if the optional training run is unavailable or inconclusive.
3. Publish a versioned model card, reproducible install instructions, supported host class and rollback manifest. Keep the sealed acceptance set independent of selection.

## Sources to reuse

- Hugging Face model cards — Record model lineage, evaluation results and release scope. https://huggingface.co/docs/hub/model-cards
- llama.cpp — Measure the chosen quantized artifact on the intended CPU profile. https://github.com/ggml-org/llama.cpp

## Return to the release owner

- A baseline/challenger report or an explicit baseline-retention result.
- A selectable inference profile, integrity check and rollback proof.

## Independent acceptance checks

1. Corrupting the optional model hash disables that profile while the local baseline remains available.
2. Reject a challenger with worse measured mandatory grounding/refusal behavior even if its average language score improves.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 115` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 115. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
