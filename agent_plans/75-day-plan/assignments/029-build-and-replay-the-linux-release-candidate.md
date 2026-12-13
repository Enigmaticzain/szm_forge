# SZM Forge · Assignment 029 · Build and replay the Linux release candidate

Day 15 · 25 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Release engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 029`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Use the actual combined package. Repeat F13 with the checkout unavailable, including rollback and startup from an unrelated directory.

## Required inputs

- 009 · Route standard-part exports to their real geometry representation
- 022 · Distinguish clearance, contact and interference
- 023 · Round-trip exact parts through STEP
- 024 · Expose an assembly inspector in the desktop UI
- 026 · Generate a dimensioned plate drawing
- 027 · Measure the free offline desktop profile
- 028 · Test undo, interruption and project restoration

**Mistakes register**  F02, F04, F10, F13. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Verify the distributed artifact contains the repaired frontend, real routes and correct CAD capabilities.

## Start in these repository paths

- .github/workflows/full-build-release.yml
- scripts/smoke_desktop_linux.sh
- scripts/test_cad_ui_headless.sh
- new ui/tests/e2e/project-file.spec.ts

## Implementation

1. Build the package from the exact integrated SHA with the existing release workflow. Record artifact digest, bundled UI digest and kernel configuration.
2. Install or launch the built artifact under a clean profile and replay M8, mixed-unit export and malformed-storage workflows.
3. Report pass, fail and skip by route/platform. Link exported files and distinguish supported mesh exports from exact-kernel exchange.

## Sources to reuse

- Forge packaging workflow — Use the packaged app the release owner will actually distribute. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/.github/workflows/full-build-release.yml

## Return to the release owner

- Immutable package digest and build evidence
- Packaged-app smoke matrix and exported metrology fixtures

## Independent acceptance checks

1. The packaged interface exports both M8 hands and a 100 mm block measuring 0.1 m in OpenUSD.
2. Malformed saved JSON gives a UI recovery warning. A missing optional kernel cannot turn into a passing exact-geometry gate.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 029` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 029. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
