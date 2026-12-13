# SZM Forge · Assignment 023 · Round-trip exact parts through STEP

Day 12 · 22 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  CAD exchange engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 023`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  This can precede 020 if all four listed prerequisites are accepted. Verify the hole and material-independent volume after import with an independent reader.

## Required inputs

- 004 · Qualify the exact CAD kernel runtime
- 014 · Create an editable plate extrusion on the exact kernel
- 015 · Drill a datum-referenced clearance hole
- 016 · Verify mass properties and units against analytic shapes

## User outcome

Exchange the drilled plate with another CAD reader while preserving dimensions and placement.

## Start in these repository paths

- cad_service/main.py
- src/CAD/CADImporter.cpp
- new ui/src/offline/stepImport.ts
- new ui/src/offline/stepImport.test.ts

## Implementation

1. Port tested STEP/XCAF fixtures from candidate b823e123b and compare their units to the desktop import convention.
2. Export the drilled plate and read it in an independent reader. Compare topology, exact properties and physical extents.
3. Show a transfer report identifying flattened feature history, preserved occurrence labels/transforms and unsupported properties.

## Sources to reuse

- OCCT STEP guide — Check exchange-unit and product/occurrence conventions. https://dev.opencascade.org/doc/overview/html/occt_user_guides__step.html

## Return to the release owner

- STEP transfer report visible in the editor
- Independent STEP-reader measurements and comparison log

## Independent acceptance checks

1. Width, 6 mm thickness and 9 mm hole agree within declared exact-exchange tolerances.
2. A malformed STEP file yields a diagnostic. Export flattening is disclosed and the original editable project survives.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 023` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 023. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
