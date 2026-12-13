# SZM Forge · Assignment 014 · Create an editable plate extrusion on the exact kernel

Day 7 · 17 Dec 2026 · Wave 1 · Project foundations and the bolted plate

**Implementation owner**  CAD kernel integration engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 014`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Recovery record**  [PR #29](https://github.com/Enigmaticzain/szm_forge/pull/29) is already in the reviewed tree. Verify before editing. Keep transient preview units separate from persisted ExtrusionSpec thickness in mm. Check 6, 999, 1000 and 1001 mm, then edit, reopen and independently measure.

## Required inputs

- 004 · Qualify the exact CAD kernel runtime
- 010 · Persist CAD documents and expose revision conflicts
- 013 · Constrain the plate sketch in real units

**Mistakes register**  F11, F12. See [MISTAKES.md](../MISTAKES.md) for the reproduction and closure criteria.

## User outcome

Create a closed solid from the authored sketch with an editable plate thickness.

## Start in these repository paths

- cad_service/main.py
- cad_service/documents.py
- webui/src/components/CadWorkbench.tsx
- new ui/src/components/GeometryWorkspace.tsx

## Implementation

1. Connect the saved sketch reference to a parametric extrusion, with thickness and direction as typed inputs.
2. Use the validated kernel result for shape and exact properties. Store tessellation as disposable display geometry with its source revision.
3. Expose the feature in the workbench with edit, suppress and recompute. Surface open profiles, zero thickness and invalid directions without discarding the sketch.

## Sources to reuse

- OCCT modeling guide — Check extrusion and shape validity using the pinned implementation. https://dev.opencascade.org/doc/overview/html/occt_user_guides__modeling_algos.html
- Forge CAD document model — Persist feature input identity and revision. https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/cad_service/documents.py

## Return to the release owner

- Parametric extrusion command and workbench control
- Exact volume and invalid-profile integration tests

## Independent acceptance checks

1. A 100 × 60 × 6 mm plate has exact volume 36,000 mm³; setting thickness to 8 mm changes it to 48,000 mm³.
2. An open perimeter or zero thickness yields a descriptive error and never replaces the previously valid solid.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 014` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 014. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
