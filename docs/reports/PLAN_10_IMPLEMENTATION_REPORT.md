# Plan 10 implementation report

## Recovered and integrated

The three existing gearbox commits through `e4a25aecf` were recovered from `codex/plan-10-gearbox`. The previous conversation identifies the implementation and the prior test results. Git inspection covered local and remote refs, commits, all visible worktrees, their tracked and untracked status and the stash list. No additional uncommitted gearbox implementation was found. The original benchmark and change history are in [the prior record](../architecture/plan-10-gearbox-demonstrator.md).

The recovery branch `recovery/plan-10-gearbox` integrates the Plan 01 recovery and Plan 00 at `7f0984bb`. The Mechanical workspace conflict was resolved by retaining Plan 00's Furniture Workshop and the existing gearbox study. Relevant published branches were inspected. The OCCT CAD, CalculiX and validation branches have independent functionality, with interfaces still to be reconciled for the gearbox.

## Project data and revisions

The active React project provider owns the gearbox case. Valid edits pass through the typed `updateGearboxStudy` command. The existing v1 project snapshot gains an optional case, carrying a stable UUID, positive revision, RPM, N·m, a fractional efficiency assumption and whole G4 tooth count. Older v1 files omit it. Invalid cases or revisions reject the import before storage is replaced. An invalid form draft hides results and keeps the last valid authored input in the project. Browser recovery and project-file save use the same codec. No formula results are persisted. The application derives them from current inputs after an edit or reopen.

The physical model is the existing serial two-mesh relation and schematic SVG viewer. Playback is a visualization at inspection speed. The study supplies no contact, stress, thermal, clearance or manufacturing result.

## Acceptance criteria

| Criterion | Status and evidence |
| --- | --- |
| Supported UI workflow with real computation | Tested at Creation Modules → Mechanical in the Vite application. Native packaged recovery build and hosted CI remain unverified. |
| Tooth count affects ratio and motion. Shaft edits change inertia and structural output. | The 48 → 32 tooth edit changes 6:1 to 4:1 and G4 pitch radius from 96 to 64 mm. Browser verifies the SVG tooth outline animates and operating speed follows edits. Shaft/housing CAD and engineering mass, inertia and stress depend on Plans 02–04. |
| Units, assumptions, solver provenance and explicit limits | The study exposes RPM, N·m, W, ratio and assumed efficiency. The model is analytical. Tool provenance and convergence for a physical solve remain unset until a validated adapter exists. |
| Save/reopen preserves parameters, connections, materials, cases and result provenance | Tested for authored operating-point case, stable ID, revision and recomputed result. Editable geometry, physical connections, part materials and solver artifacts are outside the implemented study. |
| BOM and CAD export use the authoritative project revision | Incomplete. Requires canonical CAD and assembly entities, material provenance and a tested export path. |
| Analytical or reference benchmark with tolerances | MEC-01 checks 1440 RPM, 10 N·m, 6:1 and 95% assumed efficiency against 240 RPM, 57 N·m and 1432.5662500369456 W at 1e-9 relative tolerance. |
| Fixture runs in CI | The ordinary frontend unit suite discovers it. Hosted execution of this recovery ref remains unverified. |
| UI coverage for assumptions, failures, reopen and geometry changes | Browser verifies input validation, keyboard inspection, schematic playback, edit/reopen and revision progression. Physical geometry and assembly acceptance remain open. |
| Shaft edit invalidates and recomputes dependent engineering output | Blocked by missing integrated shaft geometry and analysis contracts. The Plan 01 structural request guard is covered separately. Gearbox formula outputs are synchronous and recomputed from valid inputs. |

## Verification and integration handoff

Run `npx tsc --noEmit`, `npm test`, a Vite build to an external output directory, and Playwright `gearbox-study.spec.ts`. The browser run saved revision 2 with 32 G4 teeth and 720 RPM, reopened it in a fresh context, obtained 180 RPM, then edited the input and confirmed revision 3 with the same UUID and 360 RPM. The test captures the schematic and outputs as `gearbox-study.png`.

Integration reviewers can consume this recovery branch after Plan 01 review. Plan 02 should supply editable kernel references and units/frames. Plan 03 should supply stable assembly instances, ports and mesh relationships. Plan 04 should supply result provenance and benchmarked structural jobs keyed to those revisions. AI review and manufacturing workflows remain separate. No direct integration-agent session was visible here. This report is the branch handoff.
