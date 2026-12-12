# SZM Forge · Assignment 106 · Simulate a plate toolpath against stock and fixtures

Day 53 · 01 Feb 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  CAM verification engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 100 · Define measured manufacturing profiles
- 102 · Evaluate geometric design-for-manufacture rules

## User outcome

Preview a bounded plate machining operation and its collisions in the virtual workspace.

## Start in these repository paths

- ai_service/manufacturing_pipeline.py
- webui/src/components/ManufacturingView.tsx
- ai_service/tests/test_group11_manufacturing.py

## Implementation

1. Generate a simple plate contour or drilling preview from the registered tool/profile, with explicit work offset, axis frame and units.
2. Pass the toolpath to an offline simulator or a validated bounded stock-removal routine. Compute travel overruns and fixture intersections along swept tool motions.
3. Present a material-removal preview, setup data, and a machine-readable verification report. Keep output within the virtual job; no hardware dispatch is needed.

## Sources to reuse

- CAMotics — Evaluate the open-source three-axis simulator for bounded offline previews and pin the chosen release. https://camotics.org/
- LinuxCNC G-code reference — Interpret supported G-code units, positioning modes and work offsets explicitly. https://linuxcnc.org/docs/stable/html/gcode/g-code.html

## Return to the release owner

- A virtual CAM job with synchronized tool/stock playback.
- Nominal, collision and out-of-travel fixtures with report artifacts.

## Independent acceptance checks

1. A known pocket removes the expected volume within a tolerance declared from the simulator resolution; repeated simulation gives the same result.
2. A translated fixture in the sweep produces a collision, and an unsupported command stops the preview with the command identified.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 106` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
