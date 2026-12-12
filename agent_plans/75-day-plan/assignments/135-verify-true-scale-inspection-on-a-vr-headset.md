# SZM Forge · Assignment 135 · Verify true-scale inspection on a VR headset

Day 68 · 16 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  XR engineer and headset operator

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 110 · Present the virtual workshop at true scale on desktop and WebXR
- 117 · Inspect a machine and its evidence in the workshop
- 124 · Build a parametric brake cooling duct

## User outcome

Open the saved gearbox or duct at physical scale, inspect a part and return to the same desktop project.

## Start in these repository paths

- new ui/src/workshop/virtualWorkshop/xr.ts
- new ui/src/workshop/virtualWorkshop/sceneBuilder.ts
- new ui/src/components/VirtualWorkshop.tsx

## Implementation

1. On one available physical headset, record model, browser/runtime, input type and refresh setting. Enter immersive VR from the desktop workshop with the same project revision.
2. Use a real 100 mm reference and a calibrated comparison or controller placement method. Freeze the allowed scale error from the measurement resolution. Implement select, inspect and recenter using supported inputs.
3. Test session exit, controller loss and resume. Profile frame time against the displayed refresh interval on the reference assembly and flag missed frames.

## Sources to reuse

- WebXR samples — Reuse the capability detection and session/input lifecycle for a device-supported mode. https://github.com/immersive-web/webxr-samples/tree/6d548461574f733e2d0578deb32b6f0387735dab
- OpenUSD — Independently inspect scene transforms, physical scale and exchanged geometry. https://github.com/PixarAnimationStudios/OpenUSD/tree/002504b4341baec8941d6dd83f6e3c9804f7ed28

## Return to the release owner

- Hardware session log with scale and frame-time measurements.
- Saved selection/revision before entry and after exit plus a tracking-loss record.

## Independent acceptance checks

1. The measured reference length agrees within the preregistered tolerance and the inspector resolves the selected occurrence ID.
2. Returning to desktop preserves the project and results. Without a physical device, record simulator-only coverage and leave VR device acceptance open.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 135` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
