# SZM Forge · Assignment 150 · Decide release and hand over the engineering workbench

Day 75 · 23 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Release owner and independent engineering reviewer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 150`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Report verified, limited, unavailable and failed capabilities separately. Preserve evidence from a new installation and unrehearsed requirement change. Only the release owner promotes.

## Required inputs

- 149 · Freeze and independently reproduce the release candidate

## User outcome

Give the owner an explicit release decision and a tested route to the next engineering domain.

## Start in these repository paths

- agent_plans/roadmap_2026-12-06
- .github/workflows/full-build-release.yml

## Implementation

1. Review the candidate ledger for the plate, gearbox, motor-driven fan, suspension, cooling duct, civil instrument mount and digital workshop. Check baseline library coverage, model evaluations, physical device trials, resource budgets, missing evidence and costs.
2. Record an overall decision and a result for each mandatory and optional outcome. On a mandatory failure keep the last accepted release, reopen the named card with a failing fixture and give its owner the rerun path. Label a partial release by its actual supported scope.
3. Hand over the offline installer, examples, manifests, source revisions, review evidence and restore instructions. Use the evidence matrix to prioritize one next validated subsystem for a whole car and one for a civil spacecraft engineering programme, with owners and advancement criteria.

## Sources to reuse

- Forge engineering validation framework — Map each published engineering claim to a test case, units, observation and applicability limit. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md
- Forge architecture contracts — Preserve identity, units and ownership across application, solver and extension boundaries. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md
- Forge resource budgets — Set separate budgets for CPU-only editing, optional physics and optional inference. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md

## Return to the release owner

- Signed release or hold record with scope, remaining defects, supporting tests and owners.
- Usable product handover for the passing scope and a prioritized next-domain programme linked to its benchmarks.

## Independent acceptance checks

1. A clean-machine reviewer reproduces a machine design edit, physical validation comparison and saved result solely from the candidate kit.
2. Full-target acceptance requires all mandatory scorecard rows, the 1,000-choice/eight-family catalogue gate, device trials for both XR modes and the sealed design challenge. A partial release explicitly names unmet targets and planned reruns.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 150` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 150. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
