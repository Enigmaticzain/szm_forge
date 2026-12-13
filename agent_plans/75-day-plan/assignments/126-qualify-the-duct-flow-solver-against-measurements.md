# SZM Forge · Assignment 126 · Qualify the duct flow solver against measurements

Day 63 · 11 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  CFD validation agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 126`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 122 · Lock reference measurements before tuning
- 124 · Build a parametric brake cooling duct

## User outcome

Measure what the selected turbulence model can reproduce before using it for duct design comparisons.

## Start in these repository paths

- ai_service/external_engine_bridge.py
- ai_service/solvers/fluids.py
- scripts/verify_plan04_physics.py

## Implementation

1. Reconstruct the published backward-facing-step case with the documented inlet, Reynolds number, wall treatment and normalisation. Run the same external solver build used by Forge.
2. Run at least three progressively refined meshes. Export the pressure coefficient or velocity profiles at the published stations and report discretisation trend, mass balance and measurement mismatch.
3. Run the cooling duct with the qualified adapter, naming the different geometry and operating envelope. Keep the reference-case correlation and the duct prediction separately labelled.

## Sources to reuse

- Turbulence Modeling Resource backward-facing step measurements — Compare only with the published experimental stations and definitions in the Backstep_validation directory. https://github.com/tmbwg/turbmodels/tree/20a39f549dbff988a6accc421ac84dafc4487695/Backstep_validation
- Gmsh meshing API — Generate and catalogue the mesh sequence while preserving named regions. https://gmsh.info/doc/texinfo/gmsh.html

## Return to the release owner

- Reference case and independent comparison plot.
- Duct pressure-drop result with solver configuration, mesh quality and validity range.

## Independent acceptance checks

1. The benchmark satisfies the pre-registered station error and conservation limits or enters the release register as failed.
2. Swapping inlet/outlet labels or omitting a wall boundary produces a detected failure rather than a plausible run.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 126` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 126. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
