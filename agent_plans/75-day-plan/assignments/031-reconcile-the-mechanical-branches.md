# SZM Forge · Assignment 031 · Reconcile the mechanical branches

Day 16 · 26 Dec 2026 · Wave 2 · Part families, assembly and the gearbox

**Implementation owner**  Integration engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 030 · Accept the bolted plate from a fresh installation

## User outcome

Make the strongest existing library and gearbox implementation available to normal project builds.

## Start in these repository paths

- src/Assembly/AssemblyGraph.cpp
- new ui/src/components/MechanicalWorkspace.tsx
- tests/test_cad_service_contract.py

## Implementation

1. Compare main, PR #19 and the editable-component branch by symbol and file. Trace a catalogue selection from React to stored project and generated solid.
2. Bring in the independently testable part/port and catalogue-parity subset in an isolated branch. Adapt its persisted IDs to the project contract agreed on day 15.
3. Map the editable recipe UI and KiCad assets separately. Preserve the existing catalogue/workbench adapters and retain a compatibility test for old projects.

## Sources to reuse

- SZM Forge · PART_PORT_CONTRACT.md — Use the documented SI, identity and compatibility interfaces. https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/docs/mechanical/PART_PORT_CONTRACT.md
- SZM Forge · PARAMETRIC_COMPONENTS.md — Reuse the existing editable recipes and distinguish mechanical geometry from electronics assets. https://github.com/Enigmaticzain/szm_forge/blob/598fcab80079d59fec0410769a9c38b3c7173da1/docs/development/PARAMETRIC_COMPONENTS.md

## Return to the release owner

- One buildable integration increment with the existing mechanical parity tests reachable in CI.
- A symbol-to-owner map of adopted, superseded and still-isolated components.

## Independent acceptance checks

1. Open the day-15 project and insert one catalogue bearing through the app; its part ID and units survive reopen.
2. The integration test intentionally passes two incompatible ports and checks the existing reason code. An absent optional electronics asset does not block a mechanical project.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 031` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
