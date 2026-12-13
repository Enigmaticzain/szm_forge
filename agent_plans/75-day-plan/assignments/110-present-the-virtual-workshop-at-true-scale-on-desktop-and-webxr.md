# SZM Forge · Assignment 110 · Present the virtual workshop at true scale on desktop and WebXR

Day 55 · 03 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  XR integration engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 110`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 030 · Accept the bolted plate from a fresh installation
- 060 · Accept the editable functional gearbox
- 092 · Expose immutable engineering evidence to the assistant

## User outcome

Open the same authored assembly in the workshop and measure a known distance across display modes.

## Start in these repository paths

- new ui/src/components/VirtualWorkshop.tsx
- new ui/src/components/VirtualWorkshopViewport.tsx
- new ui/src/workshop/virtualWorkshop/xr.ts

## Implementation

1. Resolve scene placements from stable part IDs and explicit project units, converting once into the XR reference space in metres.
2. Display the calibrated 100 mm plate on screen with a measurement ruler. Implement capability detection, session start/end handling and a desktop fallback with the same project revision.
3. Use a headset emulator for automated session and controller flows; reserve a real device run for hardware tracking and scale claims.

## Sources to reuse

- WebXR Device API — Implement meter-based reference spaces, session lifecycle and device capability checks. https://www.w3.org/TR/webxr/
- Immersive Web samples — Reuse documented session patterns and verify browser support before selecting an AR feature. https://immersive-web.github.io/webxr-samples/

## Return to the release owner

- A revision-linked workshop scene with a calibrated measurement tool.
- Unit/scale tests, desktop replay and an emulator session log.

## Independent acceptance checks

1. The plate spans 0.100 m in the scene and the ruler reports 100 mm, after saving and reopening.
2. Denied XR permission, unsupported hardware and a lost XR session return to the same desktop project without data loss.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 110` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 110. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
