# SZM Forge · Assignment 093 · Build a blind engineering evaluation set

Day 47 · 26 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Evaluation data steward

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 093`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 091 · Repair the numeric answer scorer

## User outcome

Reserve independent examples for checking engineering reasoning and tool use.

## Start in these repository paths

- machine_data
- training/dataset_utility.py
- ai_service/tests

## Implementation

1. Construct test families for dimension conversion, assembly compatibility, force balance, circuit/thermal results, file export and unanswerable requests. Include disagreements between a preview and a measured artifact.
2. Group variants by source project and physical family before splitting. Hash cases and source artifacts, identify generator seeds and keep answer keys outside the model-input adapter.
3. Publish a repeatable scorer invocation and a dataset card explaining scope, rights, generation, expected tool evidence and error tolerances.

## Sources to reuse

- Hugging Face dataset cards — Use the dataset-card fields for provenance, intended use and limitations. https://huggingface.co/docs/hub/datasets-cards
- Group-based splits — Replicate group-based holdout behavior for related CAD variants. https://scikit-learn.org/stable/modules/cross_validation.html

## Return to the release owner

- At least 48 sealed cases across six or more engineering families, with separate development fixtures.
- A split-integrity report, per-family metrics specification and provenance manifest.

## Independent acceptance checks

1. The split checker finds zero shared family IDs and flags an intentionally duplicated held-out family.
2. Every target quantity names its dimension and tolerance; unsupported cases define the evidence that must be requested.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 093` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 093. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
