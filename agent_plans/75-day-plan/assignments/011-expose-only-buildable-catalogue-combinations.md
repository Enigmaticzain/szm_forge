# SZM Forge · Assignment 011 · Expose only buildable catalogue combinations

Day 6 · 16 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Mechanical catalogue engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 011`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #42](https://github.com/Enigmaticzain/szm_forge/pull/42) is already in the reviewed tree. Verify before editing. Test the #42 catalogue against the actual builder. Count unsupported options separately and reject them before submission.

## Required inputs

- 003 · Integrate the reviewed USD and thread repairs
- 004 · Qualify the exact CAD kernel runtime

**Mistakes register**  F08. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Make every offered fastener designation and configuration buildable or visibly unavailable before insertion.

## Start in these repository paths

- cad_service/standard_parts.py
- cad_service/main.py
- webui/src/components/CadWorkbench.tsx
- tests/test_cad_service_contract.py

## Implementation

1. Enumerate the catalogue’s advertised sizes, thread systems and heads from the real schema and compare each with its builder and dimensional table.
2. Generate per-family choices once and expose the supported ranges through the existing catalogue API. Keep legitimate imperial threaded-rod sizes available.
3. Add a catalogue-to-build contract suite and actionable UI feedback for unsupported combinations or malformed direct API requests.

## Sources to reuse

- Forge standard-parts tables — Reuse implemented thread resolution and family-specific head tables. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/standard_parts.py
- Existing mechanical contracts — Compare branch catalogue identifiers and compatibility fixtures. https://github.com/Enigmaticzain/szm_forge/pull/19

## Return to the release owner

- Builder-backed catalogue option sets
- Generated family/size regression matrix

## Independent acceptance checks

1. Each advertised hex-bolt size builds with default valid parameters; 1/4-20 either builds with the correct head data or is excluded from the selectable hex-bolt set.
2. A valid 1/4-20 threaded rod and an M8 hex bolt both continue to build. An arbitrary invalid designation returns a useful error.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 011` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 011. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
