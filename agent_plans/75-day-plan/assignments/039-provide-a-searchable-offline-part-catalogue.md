# SZM Forge · Assignment 039 · Provide a searchable offline part catalogue

Day 20 · 30 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Library UI engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 039`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 032 · Record redistribution rights for each part source
- 035 · Build a versioned family generator

**Mistakes register**  F08. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Select precise, buildable variants quickly even when the machine has no network.

## Start in these repository paths

- webui/src/components/CadWorkbench.tsx
- cad_service/main.py
- new ui/src/components/MaterialLibrary.tsx

## Implementation

1. Index approved, locally installed family/variant records by designation, family, unit system, material and mating parameters.
2. Display supported size choices from the same data consumed by the builder; include revision, detail coverage and source in the detail panel.
3. Generate a synthetic 10,000-variant search fixture and page results. Record cold-index and warm-query latency on the stated local hardware.

## Sources to reuse

- SZM Forge · CadWorkbench.tsx — Use existing /cad/standard-parts fetching and insertion. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/webui/src/components/CadWorkbench.tsx
- SZM Forge · mechanical_library.py — Reuse current catalogue normalization and ID vocabulary. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/ai_service/mechanical_library.py

## Return to the release owner

- Offline catalogue picker with compatible-variant filters.
- Index benchmark and a builder-coverage test for selectable choices.

## Independent acceptance checks

1. A query for M8 × 1.25 filters out a same-diameter fine-pitch record, and its selected variant can be inserted offline.
2. For the synthetic 10,000-record fixture, cap visible rows at the chosen page size; proposed warm p95 target ≤250 ms over 100 queries, measured on recorded hardware.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 039` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 039. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
