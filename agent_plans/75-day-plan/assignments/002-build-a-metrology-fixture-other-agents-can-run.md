# SZM Forge · Assignment 002 · Build a metrology fixture other agents can run

Day 1 · 11 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  Independent verification engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

This packet can start at kickoff.

## User outcome

Give the bolted plate an external measurement oracle and common inputs before implementation starts.

## Start in these repository paths

- tests/test_cad_service_contract.py
- new ui/tests/e2e/project-file.spec.ts
- new ui/src/offline/usdExport.ts

## Implementation

1. Create rights-clear synthetic geometry inputs for 10 and 100 mm DXF squares, an inch-declared 1-inch square and a 10 mm STEP cube. Record generator, units and hashes.
2. Define a plate 100 × 60 × 6 mm with one central 9 mm clearance hole. Fix a second identical plate and a right-hand M8 hardware set as the first assembly fixture.
3. Write checks outside the generating functions for world bounds, placement, analytical volume and expected item count. Use absolute tolerances appropriate to exact geometry, UI and tessellation.

## Sources to reuse

- OpenUSD — Read exported stage units and world-space bounds. https://openusd.org/release/api/usd_geom_page_front.html
- ezdxf — Generate DXF fixtures with explicit units and independent size measurements. https://ezdxf.readthedocs.io/

## Return to the release owner

- Versioned fixture pack and expected measurements
- Independent checker with machine-readable discrepancies

## Independent acceptance checks

1. The control plate before drilling has volume 36,000 mm³; the drilled reference is 36,000 − π × 4.5² × 6 mm³.
2. Deliberately label a 100 mm asset as metres and show the oracle fails.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 002` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
