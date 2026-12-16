# SZM Forge · Assignment 136 · Measure anchored AR placement and recovery

Day 68 · 16 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Mobile AR engineer and device operator

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 136`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 110 · Present the virtual workshop at true scale on desktop and WebXR
- 117 · Inspect a machine and its evidence in the workshop
- 124 · Build a parametric brake cooling duct

## User outcome

Place the model on a real surface in supported AR and verify its scale and tracking recovery.

## Start in these repository paths

- new ui/src/workshop/virtualWorkshop/xr.ts
- new ui/src/workshop/virtualWorkshop/sceneBuilder.ts
- new ui/src/components/VirtualWorkshop.tsx

## Implementation

1. Detect immersive AR, hit testing and optional anchor support. Build a visible placement and reset flow with the actual supported APIs, and let users continue in desktop inspection if tracking is unavailable.
2. Place a known length beside a measured physical target in three attempts. Record distance, lighting, model/device, detection time, scale error and drift after walking away and returning.
3. Simulate tracking loss by briefly covering the sensor or leaving the tracked area. Make stale tracking visible and require deliberate repositioning when the anchor is lost.

## Sources to reuse

- WebXR samples — Reuse the capability detection and session/input lifecycle for a device-supported mode. https://github.com/immersive-web/webxr-samples/tree/6d548461574f733e2d0578deb32b6f0387735dab
- OpenUSD — Independently inspect scene transforms, physical scale and exchanged geometry. https://github.com/PixarAnimationStudios/OpenUSD/tree/002504b4341baec8941d6dd83f6e3c9804f7ed28

## Return to the release owner

- Device-specific support matrix and measured trial log.
- Reproducible placement fixture, permission-denied and tracking-loss recordings.

## Independent acceptance checks

1. All supported trials meet the predeclared scale and drift thresholds for the claimed setting, or that setting is reported as unsupported.
2. Denying camera access preserves the desktop project. Emulation alone leaves physical AR acceptance open.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 136` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 136. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
