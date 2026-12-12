# SZM Forge · Assignment 117 · Inspect a machine and its evidence in the workshop

Day 59 · 07 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Spatial interaction engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 108 · Replay recorded machine telemetry against model predictions
- 110 · Present the virtual workshop at true scale on desktop and WebXR
- 111 · Generate and compare candidate machines from a brief

## User outcome

Let users inspect an assembled gearbox or fan and follow a selection to the exact engineering record.

## Start in these repository paths

- new ui/src/components/VirtualWorkshop.tsx
- new ui/src/workshop/virtualWorkshop/xr.ts
- new ui/src/workshop/virtualWorkshop/session.ts

## Implementation

1. Implement selection, isolation, a section plane and a distance measurement on the canonical assembly revision. Use common actions for a mouse and WebXR controller.
2. Link each selected part to its BOM row, material source and latest valid solver evidence. Visually differentiate predicted and recorded overlays.
3. Persist view and selection independently from engineering dimensions. Validate return from immersive mode and retain accessible controls on the desktop.

## Sources to reuse

- WebXR Device API — Bind pose/select events and reference spaces through the existing workshop adapter. https://www.w3.org/TR/webxr/
- Three.js WebXRManager — Reuse rendering and session integration if compatible with the pinned Three.js version. https://threejs.org/docs/#api/en/renderers/webxr/WebXRManager

## Return to the release owner

- Inspectable reference scenes and shared desktop/controller actions.
- A desktop replay plus an emulator or physical-device session record with device type.

## Independent acceptance checks

1. Selecting the same bearing on screen and in the XR interaction test resolves the same part ID, BOM row and revision.
2. Moving the section plane changes the view only. Loss of tracking hides the live pose and preserves the saved project.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 117` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
