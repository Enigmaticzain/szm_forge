# SZM Forge · Assignment 003 · Integrate the reviewed USD and thread repairs

Day 2 · 12 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Release integrator

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 003`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #40](https://github.com/Enigmaticzain/szm_forge/pull/40) is already in the reviewed tree. Verify before editing. Review the integrated #40 changes. The original mailbox is provenance only. Never reapply it to a tree already containing the repairs.

## Required inputs

- 001 · Freeze the working integration base
- 002 · Build a metrology fixture other agents can run

The release owner supplies the reviewed F02/F04 patch with the kit at `baselines/SZM-Forge-reviewed-CAD.mbox`. Compare it with current upstream, apply any outstanding changes on the integration branch, and verify the original fixtures.

**Mistakes register**  F02, F04. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Bring the existing F02/F04 repairs onto the selected code line once and retain their evidence.

## Start in these repository paths

- cad_service/standard_parts.py
- new ui/src/offline/usdExport.ts
- new ui/src/offline/projectPersistence.ts
- tests/test_cad_service_contract.py

## Implementation

1. For provenance only, inspect the archived Git mailbox from [the kit baseline](../baselines/SZM-Forge-reviewed-CAD.mbox) and check SHA-256 a96d8411da4090671b86966a8f76c0c627839f50030edb9348bb921922d93416.
2. Compare patch IDs with the current base. If behavior is missing, isolate the regression and return it to the owner. Rebuild the current frontend.
3. Replay Chromium save/reopen, OpenUSD inspection and both hands of the M8 mesh regression. Attach the exact integrated commit to the capability register.

## Sources to reuse

- Reviewed register and repair download — Retrieve the existing reviewed patch and reproduction evidence. [Reviewed patch](../baselines/SZM-Forge-reviewed-CAD.mbox)
- CAD contract suite — Retain the established threaded-rod test path. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/tests/test_cad_service_contract.py

## Return to the release owner

- Integrated F02/F04 commits or evidence of equivalent existing code
- Independent post-integration unit and winding report

## Independent acceptance checks

1. 100 mm manual block exports as 0.100 m at a 0.050 m offset; imported 10 mm control stays 0.010 m after reopening.
2. Both M8 rods span 8 mm, have 1.25 mm pitch and opposite signed winding; an untagged historical part shows a named warning.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 003` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 003. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
