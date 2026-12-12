# SZM Forge · Assignment 008 · Reject dangling project references and recover valid saves

Day 4 · 14 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Persistence engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 003 · Integrate the reviewed USD and thread repairs
- 005 · Define the canonical part and revision contract

**Mistakes register**  F03, F10. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Restore useful historical projects without introducing impossible joints or replacing a good recovery copy.

## Start in these repository paths

- new ui/src/offline/projectPersistence.ts
- new ui/src/offline/projectPersistence.test.ts
- new ui/tests/e2e/project-file.spec.ts
- new ui/src/store/ProjectContext.persistence.test.tsx

## Implementation

1. Validate both endpoints against the set of actual body-part IDs before any restore write. Validate unique joint IDs and finite positions.
2. Return a diagnostic with the joint ID and missing endpoint. Stage the validated snapshot before replacing existing local storage.
3. Retain the F10 decoder behavior for malformed autosaves and the recovered gearbox study. Replay the version-1 migration through the normal open dialog.

## Sources to reuse

- Forge file decoder — Reuse strict validation and its final atomic restore boundary. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/offline/projectPersistence.ts
- Project-file browser tests — Exercise the real file picker and recovery workflow. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/tests/e2e/project-file.spec.ts

## Return to the release owner

- Reference-integrity validation with identified failures
- Valid, orphaned and historical project round-trip fixtures

## Independent acceptance checks

1. A joint j joining A to B with zero body parts fails and leaves the previous recovery bytes unchanged.
2. A valid two-part joint keeps its IDs. Null and malformed snapshots open the app with a warning; the legacy gearbox study retains tooth count and revision.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 008` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
