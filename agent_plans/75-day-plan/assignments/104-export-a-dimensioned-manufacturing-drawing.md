# SZM Forge · Assignment 104 · Export a dimensioned manufacturing drawing

Day 52 · 31 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Drawing and exchange engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 104`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 060 · Accept the editable functional gearbox
- 100 · Define measured manufacturing profiles

## User outcome

Share a plate drawing whose callouts and BOM refer to the same revision as the solid.

## Start in these repository paths

- cad_service/main.py
- webui/src/components/CadWorkbench.tsx
- new ui/src/components/ManufacturingDashboard.tsx

## Implementation

1. Project the mounting plate into two orthographic views and a bolt-hole section from actual feature definitions. Separate the view scale from physical measurements.
2. Add the real hole pitch/dimensions, thread designation, material, revision and a tolerance note sourced from the project; identify absent tolerances as unspecified.
3. Export an exchange drawing such as DXF plus a human-readable PDF from the same dimension model. Link a BOM extract by part revision.

## Sources to reuse

- ezdxf documentation — Use native drawing entities, units and dimension features. https://ezdxf.readthedocs.io/en/stable/
- FreeCAD TechDraw — Inspect TechDraw interchange concepts and validate the exported representation in an independent viewer. https://github.com/FreeCAD/FreeCAD

## Return to the release owner

- Two-view drawing with section callout and traceable BOM extract.
- Measured round-trip DXF fixture and a printable reference page.

## Independent acceptance checks

1. Independent drawing measurement reads the authored 100 mm reference within the exchange tolerance; display zoom and paper scale do not change it.
2. Changing one hole spacing updates the drawing and revision; a missing tolerance is visibly unspecified.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 104` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 104. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
