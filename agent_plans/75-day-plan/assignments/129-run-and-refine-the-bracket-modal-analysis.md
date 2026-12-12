# SZM Forge · Assignment 129 · Run and refine the bracket modal analysis

Day 65 · 13 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Structural dynamics agent

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 127 · Build the civil instrument-mount fixture

## User outcome

Compute vibration modes of the instrument mount with traceable constraints and check convergence.

## Start in these repository paths

- src/FEA/CalculiXModalSolver.cpp
- src/UI/panels/ModalAnalysisPanel.cpp
- ai_service/external_engine_bridge.py

## Implementation

1. Use the actual CalculiX binary to solve the bracket with verified density, stiffness, payload and restraints. Record version and mesh hash with mode data.
2. Add a small analytical cantilever control and comparison of frequency and mode shapes. Run three successive mesh resolutions and pair modes by shape before comparing frequencies.
3. Display modes, normalisation convention and refinement history in the normal app. Recompute after a mass or support change.

## Sources to reuse

- CalculiX upstream manual and test examples — Use frequency extraction and element definitions from the selected release. https://www.calculix.de/
- Sandia SDynPy modal analysis library — Cross-check mode-shape matching and modal assurance criterion on exported vectors. https://github.com/sandialabs/sdynpy/tree/6239a0a541380df4074d2b715bf8a33516d6e1ce

## Return to the release owner

- Modal job adapter output and bracket viewer fixture.
- Convergence table with independent cantilever control.

## Independent acceptance checks

1. The control meets the justified frequency tolerance and the bracket's identified modes converge within the declared decision limit.
2. A released support changes the low modes or produces a rigid-body diagnostic. A stale mode overlay cannot remain current.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 129` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
