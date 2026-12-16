# SZM Forge · Assignment 094 · Integrate an optional local model runtime

Day 47 · 26 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Inference engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 094`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 090 · Accept the gearbox and fan reference experiments

## User outcome

Let the existing assistant call a pinned text model locally and remain useful on a machine with no weights.

## Start in these repository paths

- ai_service/ai/llm_provider.py
- ai_service/ai/szm_adapter_chat.py
- new ui/src/ai/localLanguageModel.ts

## Implementation

1. Select a small instruction-tuned weight candidate after reading its model card and exact license. Record revision, GGUF conversion/quantization provenance, file hash, download size and runtime version.
2. Connect llama.cpp through the existing provider boundary. Add explicit capability detection, output/time budgets, cancellation, and an offline tool/search path.
3. Provide a reproducible tiny smoke prompt and record actual peak memory, first-token latency, decode throughput and host details. Keep downloads opt-in.

## Sources to reuse

- llama.cpp — Use the documented local inference/server interface and supported GGUF conversion. https://github.com/ggml-org/llama.cpp
- Qwen2.5 1.5B Instruct — Evaluate a specific small candidate; verify its pinned terms, GGUF artifact and usefulness before adoption. https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct

## Return to the release owner

- A working optional provider with pinned runtime/weights manifest.
- CPU smoke measurements and a tested no-model local path.

## Independent acceptance checks

1. A machine with no model file can still query the catalogue and open projects without a network request.
2. A malformed file and an interrupted stream return an explicit status and release the inference job.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 094` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 094. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
