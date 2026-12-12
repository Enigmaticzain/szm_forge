# SZM Forge · Assignment 026 · Generate a dimensioned plate drawing

Day 13 · 23 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  CAD drawing engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Planning baseline**  `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Use the most recent accepted integration SHA for your actual work and record the difference.

## Required inputs

- 006 · Repair physical dimensions on DXF import
- 015 · Drill a datum-referenced clearance hole
- 023 · Round-trip exact parts through STEP

## User outcome

Export a dimensioned top and side view that can be verified against the same editable model.

## Start in these repository paths

- cad_service/main.py
- webui/src/components/CadWorkbench.tsx
- cad_service/documents.py
- new ui/src/offline/dxfImport.ts

## Implementation

1. Use the existing section/projection and DXF paths to generate top and side views at declared scale.
2. Place width, height, thickness and central hole diameter/location from authored references. Include drawing units, part ID and revision.
3. Regenerate on edits and retain user-provided tolerances. Identify stale dimensions when a referenced feature disappears.

## Sources to reuse

- ezdxf — Generate modelspace units, dimension entities and layers. https://ezdxf.readthedocs.io/

## Return to the release owner

- Dimensioned drawing generation and regeneration command
- Independent DXF measurements and schema checks

## Independent acceptance checks

1. Independent readback measures 100 × 60 × 6 mm and a 9 mm central hole.
2. Changing hole diameter to 10 mm updates the drawing. A missing reference is identified instead of silently dimensioning a different edge.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the checks below on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 026` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
