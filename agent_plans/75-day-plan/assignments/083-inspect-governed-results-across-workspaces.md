# SZM Forge · Assignment 083 · Inspect governed results across workspaces

Day 42 · 21 Jan 2027 · Wave 3 · Validated solvers and the motor-driven fan

**Implementation owner**  Scientific UX agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 071 · Return CalculiX displacement, stress and reactions
- 072 · Validate steady heat transfer and heat balance
- 075 · Display fields on the geometry that generated them
- 079 · Solve a gearbox mounting load case

## User outcome

Let the user select an experiment, see its decision-relevant result and identify stale data.

## Start in these repository paths

- new ui/src/components/SimulationWorkspace.tsx
- new ui/src/store/ProjectContext.tsx
- ai_service/solvers/contracts.py

## Implementation

1. Add a study list keyed by immutable result ID and source revision. Include solver, units, quality state, uncertainty if present and benchmark classification.
2. Link field probes, result summaries and saved reports to the same record. Provide the exact source input details behind each number.
3. Bind edit events to a visible stale state and offer rerun using the changed snapshot. Keep historical results retrievable by revision.

## Sources to reuse

- Playwright assertions — Exercise controls, stale notices and persistence through the normal UI. https://playwright.dev/docs/test-assertions

## Return to the release owner

- Revision-aware study inspector and report export
- Browser evidence for fresh, stale and failed studies

## Independent acceptance checks

1. On the bracket fixture, a probe value and its report entry agree within shown precision. Editing the material marks that result stale.
2. Reopen the original revision and retrieve its result; loading a project with an absent solver may show saved history but must not label it a fresh solve.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 083` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
