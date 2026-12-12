# SZM Forge · Assignment 013 · Constrain the plate sketch in real units

Day 7 · 17 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Parametric CAD engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 004 · Qualify the exact CAD kernel runtime
- 006 · Repair physical dimensions on DXF import

## User outcome

Allow an ordinary user to create a closed, dimension-driven plate sketch and understand constraint failures.

## Start in these repository paths

- new ui/src/components/geometry/SketchEditor.tsx
- new ui/src/offline/profileLoops.ts
- cad_service/main.py
- webui/src/components/CadWorkbench.tsx

## Implementation

1. Reuse the tested CAD branch’s sketch/document solver where compatible. Implement the rectangle, width, height, origin and centerline constraints needed for the plate.
2. Show remaining free degrees of freedom and conflicting dimensions with stable element references.
3. Feed solved geometry to the existing extrusion path and preserve the sketch in project storage across reload.

## Sources to reuse

- Exact CAD branch — Inspect and port the constraint solver and negative fixtures. https://github.com/Enigmaticzain/szm_forge/tree/b823e123b423079952a4eb6fae13742354306248
- Forge sketch editor — Wire dimensional input and status into the current editor. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/geometry/SketchEditor.tsx

## Return to the release owner

- Editable 100 × 60 mm constrained sketch
- Under-, fully- and over-constrained fixtures

## Independent acceptance checks

1. Editing width from 100 to 120 mm keeps height 60 mm and updates the measured profile. Reopening reproduces both dimensions.
2. A second incompatible width is identified and the original valid sketch remains usable.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 013` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
