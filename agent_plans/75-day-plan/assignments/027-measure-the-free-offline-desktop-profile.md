# SZM Forge · Assignment 027 · Measure the free offline desktop profile

Day 14 · 24 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Performance engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 027`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Report authored units, model units and measured dimensions after save and reopen where applicable.

## Required inputs

- 003 · Integrate the reviewed USD and thread repairs
- 007 · Normalize mixed-unit viewport operations
- 024 · Expose an assembly inspector in the desktop UI

## User outcome

Provide an observed local editing profile with no paid service, headset or mandatory solver downloads.

## Start in these repository paths

- scripts/smoke_desktop_linux.sh
- .github/workflows/full-build-release.yml
- scripts/forge_dev.py
- agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md

## Implementation

1. Measure startup, idle/peak RAM, project reopen and frame times on a declared reference machine with a clean profile.
2. Run a plate, repeated mounting pattern and unavailable optional engine. Use measured costs to choose default display detail and opt-in detailed thread mode.
3. Record machine configuration, artifact revision, fixture size, network use and cold/warm measurements. Set feature budgets from observations.

## Sources to reuse

- Forge local-resource policy — Compare standard and heavyweight operating profiles. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md

## Return to the release owner

- Repeatable CPU-first benchmark
- Measured local resource table with regression thresholds

## Independent acceptance checks

1. The installed application opens and saves the fixture while network access is disabled.
2. Core editing remains usable without an optional solver. Peak memory and cancellation latency are recorded against the declared budget.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 027` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 027. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
