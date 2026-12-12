# SZM Forge · Assignment 124 · Build a parametric brake cooling duct

Day 62 · 10 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  CAD and fluid integration agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 060 · Accept the editable functional gearbox
- 090 · Accept the gearbox and fan reference experiments

## User outcome

Let a designer change a duct section and inspect its effect on the airflow job.

## Start in these repository paths

- cad_service/documents.py
- ai_service/solvers/fluids.py
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Construct an inlet, constant-area segment, transition and outlet with unit-bearing parameters in the active CAD document.
2. Name inlet, outlet and wall regions independently of tessellation indices. Map them through mesh export and record reattachment after section edits.
3. Expose length, minimum passage and outlet area in the editor. Save the duct as a reusable variant of the fan air-path project.

## Sources to reuse

- Gmsh meshing API — Use physical groups to transfer named inlet, outlet and wall regions into the volume mesh. https://gmsh.info/doc/texinfo/gmsh.html

## Return to the release owner

- Editable duct and named-boundary mesh fixture.
- UI edit/reopen and region-mapping regression.

## Independent acceptance checks

1. Check inlet and outlet areas against closed-form section dimensions before and after an edit.
2. A zero-area throat or lost boundary region blocks the solve and identifies the feature.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 124` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
