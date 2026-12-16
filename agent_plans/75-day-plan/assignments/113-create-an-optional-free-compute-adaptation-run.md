# SZM Forge · Assignment 113 · Create an optional free-compute adaptation run

Day 57 · 05 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  ML systems engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 113`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 093 · Build a blind engineering evaluation set
- 098 · Choose the initial inference and retrieval configuration

## User outcome

Prepare a reproducible dataset and small adaptation experiment without making hosted compute a product dependency.

## Start in these repository paths

- training/colab_finetune_workflow.py
- training/colab_config.py
- notebooks/agent_compute_smoke.ipynb
- machine_data

## Implementation

1. Curate consented or redistributable development examples with tool traces, correct refusals and evidence links. Check for near duplicates of the sealed family split.
2. Extend the existing Colab workflow with pinned model/dataset revisions, bounded adapter training, a short checkpoint interval and resume support. Keep local inference and a tiny local smoke path available.
3. Record hardware, token count, elapsed time and artifact hash. If Colab has no free accelerator, return the tested notebook plus a CPU smoke result and keep the frozen model in service.

## Sources to reuse

- Google Colab FAQ — Check actual availability, runtime limits and persistence behavior before scheduling optional compute. https://research.google.com/colaboratory/faq.html
- Hugging Face PEFT — Train a bounded adapter with explicit base-model provenance. https://huggingface.co/docs/peft/index

## Return to the release owner

- A reproducible opt-in notebook/CLI pair and licensed dataset manifest.
- A checkpoint/resume smoke report with a model-free local fallback.

## Independent acceptance checks

1. Removing one example’s provenance quarantines it from the train split, and sealed case hashes are absent.
2. A simulated runtime interruption resumes from a saved checkpoint without publishing project data or starting a paid job.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 113` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 113. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
