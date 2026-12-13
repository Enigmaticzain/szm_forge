# SZM Forge · Assignment 035 · Build a versioned family generator

Day 18 · 28 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Parametric CAD engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 035`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 033 · Version family definitions and individual occurrences

**Mistakes register**  F08. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Generate repeatable catalogue variants without checking a mesh into Git for each size.

## Start in these repository paths

- cad_service/standard_parts.py
- cad_service/documents.py
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Ingest fastener and washer recipes by typed dimension names, units, allowed ranges and standard revision. Encode a deterministic variant key.
2. Add a keyed shape-cache lookup that includes geometry kernel version and representation mode. Preserve authored parameters independently from cached geometry.
3. Expose two families through the existing catalogue endpoint and workbench form. Increase coverage by adding data rows to the same generator.

## Sources to reuse

- SZM Forge · standard_parts.py — Reuse the registered builders and schema-driven menu. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/standard_parts.py
- SZM Forge · PARAMETRIC_COMPONENTS.md — Map existing editable presets to typed recipes. https://github.com/Enigmaticzain/szm_forge/blob/598fcab80079d59fec0410769a9c38b3c7173da1/docs/development/PARAMETRIC_COMPONENTS.md

## Return to the release owner

- Two generated families with persistent IDs and deterministic recipe hashes.
- A regeneration job and tests for unit conversion, deduplication and cache invalidation.

## Independent acceptance checks

1. Generate the same supported variants twice and compare sorted recipe hashes and physical bounds.
2. A pitch edit changes the shape cache key; an out-of-range length or unsupported size yields a visible validation error before insertion.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 035` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 035. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
