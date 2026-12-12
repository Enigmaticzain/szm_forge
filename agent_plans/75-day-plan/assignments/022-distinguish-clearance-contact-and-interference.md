# SZM Forge · Assignment 022 · Distinguish clearance, contact and interference

Day 11 · 21 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Geometry verification engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 015 · Drill a datum-referenced clearance hole
- 018 · Compute assembly bounds in the world frame
- 020 · Assemble the first two-plate joint

## User outcome

Let a designer tell whether the bolt passes cleanly through its clearance hole and where incompatible parts overlap.

## Start in these repository paths

- cad_service/main.py
- src/Assembly/InterferenceCheck.cpp
- webui/src/components/CadWorkbench.tsx
- tests/test_cad_service_contract.py

## Implementation

1. Extend the clash service to classify separated, touching and intersecting solids with a stated representation and numerical tolerance.
2. Carry both occurrence IDs, transforms and revision into each result. Use broad-phase pruning before narrow-phase testing.
3. Show affected pairs and a clearance or penetration quantity. Exclude intended contacts only through an explicit mate rule.

## Sources to reuse

- OCCT modeling algorithms — Select supported distance and intersection routines for exact solids. https://dev.opencascade.org/doc/overview/html/occt_user_guides__modeling_algos.html

## Return to the release owner

- Placement-aware clearance and interference results
- Three contact-state fixtures and visual pair inspector

## Independent acceptance checks

1. A nominal 8 mm cylinder centered in a 9 mm hole has 0.5 mm nominal radial clearance. Offsetting its axis 1 mm creates interference.
2. Two plates sharing a face report contact. Moving one into the other yields a positive interference indication for the correct pair.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 022` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
