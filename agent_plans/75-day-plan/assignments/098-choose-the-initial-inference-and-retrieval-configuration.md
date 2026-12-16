# SZM Forge · Assignment 098 · Choose the initial inference and retrieval configuration

Day 49 · 28 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Model evaluation lead

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 098`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 091 · Repair the numeric answer scorer
- 093 · Build a blind engineering evaluation set
- 094 · Integrate an optional local model runtime
- 095 · Retrieve evidence with source and revision filters

## User outcome

Choose a free local configuration using evidence from the engineering workflows.

## Start in these repository paths

- ai_service/ai/llm_provider.py
- ai_service/benchmarking.py
- machine_data

## Implementation

1. Run the deterministic baseline, the small local model and the same model with retrieval on a fixed development set, seed and decoding policy.
2. Measure unit-correct answers, grounded citations, honest unknowns, peak RSS and cold/warm timings. Separate templates, retrieval and generated responses in the report.
3. Select and freeze the cheapest configuration meeting the project thresholds; provide a model card with revision, prompt version, hardware, corpus hash and known failure families.

## Sources to reuse

- Hugging Face model cards — Document model configuration, licensing, evaluation and intended scope. https://huggingface.co/docs/hub/model-cards
- llama.cpp — Pin the inference build and collect runtime measurements. https://github.com/ggml-org/llama.cpp

## Return to the release owner

- A reproducible three-way comparison and baseline report.
- A selected default plus the model-free fallback configuration.

## Independent acceptance checks

1. A second run uses identical fixture hashes and versions and reproduces deterministic tool/grounding scores.
2. A configuration that cannot resolve a required citation reports unknown; register at least one measured case where retrieval improves or harms the outcome.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 098` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 098. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
