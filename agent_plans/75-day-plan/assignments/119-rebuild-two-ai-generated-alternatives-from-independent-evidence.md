# SZM Forge · Assignment 119 · Rebuild two AI-generated alternatives from independent evidence

Day 60 · 08 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Engineering acceptance reviewer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 119`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 109 · Compare Pareto alternatives under physical constraints
- 112 · Connect DFM findings to revisioned engineering changes
- 114 · Calibrate a twin against a separate trace
- 115 · Promote a tuned adapter only when it beats the baseline
- 116 · Evaluate project-to-machine synthesis on unfamiliar briefs
- 117 · Inspect a machine and its evidence in the workshop

## User outcome

Check that AI-selected designs survive an independent reconstruction and an actual project reopen.

## Start in these repository paths

- ai_service/design_workflow.py
- ai_service/evidence/tests/test_integrated_workflow.py
- new ui/src/store/ProjectContext.persistence.test.tsx

## Implementation

1. Give a fresh agent the frozen requirement brief, source library and allowed tools for a gearbox and a fan variant. Withhold the original generated answers.
2. Reopen or reconstruct each design using ordinary project actions. Independently measure critical dimensions and compare operating-point results and process findings against stored claims.
3. Test an incompatible replacement and a missing performance curve. Record what information each reviewer needs before approving a change.

## Sources to reuse

- ai_service/evidence/tests/test_integrated_workflow.py — Extend evidence-chain checks with independent machine projects. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/ai_service/evidence/tests/test_integrated_workflow.py
- OpenUSD — Measure exported geometry in an independent USD reader where applicable. https://openusd.org/release/

## Return to the release owner

- Two independently reviewed design packets with project/export hashes.
- A discrepancy report with entity IDs, measured values, units and severity.

## Independent acceptance checks

1. Reopened projects preserve accepted part IDs, constraint revisions, observed dimensions and model/run references.
2. The wrong mating component and unsupported performance claim each produce a specific diagnostic with no silent substitution.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 119` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 119. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
