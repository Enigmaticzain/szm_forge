# SZM Forge · Assignment 050 · Measure and constrain spur gear geometry

Day 25 · 04 Jan 2027 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Gear geometry engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 050`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Track part definitions separately from assembly occurrences. Include one changed input and the downstream results it invalidates.

## Required inputs

- 035 · Build a versioned family generator
- 038 · Classify shaft fits from signed tolerance limits
- 046 · Detect interference after moving and patterning parts

## User outcome

Build the demonstrator gears from editable module, tooth count, pressure angle, face width, bore and backlash.

## Start in these repository paths

- cad_service/standard_parts.py
- webui/src/components/CadWorkbench.tsx
- src/Assembly/AssemblyGraph.cpp

## Implementation

1. Reuse the existing involute/profile builder. Generate the four unique gear definitions (20, 50, 48 and spare 32 teeth) for the declared reference system, with real bore and keyway interfaces.
2. Compute theoretical pitch diameters and nominal center distances from the same reference parameters. Explicitly label approximated fillets and excluded tooth-contact behavior.
3. Attach a measurable gear section and orientation to the workbench so users can inspect tooth count and profile after export.

## Sources to reuse

- SZM Forge · standard_parts.py — Reuse the spur gear and gear-pair builders and expose the approximations. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/standard_parts.py
- SZM Forge · test_mechanical_gearbox_03d.cpp — Use the module-2 pitch diameter and center-distance expectations. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/tests/test_mechanical_gearbox_03d.cpp

## Return to the release owner

- Selectable parametric spur gears with versioned input parameters.
- Geometric tests for pitch diameter, bore, tooth count and one incompatible pair.

## Independent acceptance checks

1. For the unshifted module-2 fixture at zero helix, z20 and z48 reference diameters are 40 and 96 mm; nominal center distance is 68 mm.
2. Reject mismatched module or pressure angle even if two display meshes appear to touch. A pitch diameter is reported as reference geometry, not inferred from the outside diameter.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 050` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 050. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
