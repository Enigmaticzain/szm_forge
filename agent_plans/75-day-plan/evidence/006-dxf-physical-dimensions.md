# Assignment 006 · Repair physical dimensions on DXF import

**Day 3 · Wave 1 · Mistakes register F01**

- **Implementation owner** Sketch and exchange engineer (agent)
- **Planning baseline** `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`
- **Base used for this work** `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (identical to the
  planning baseline; `origin/main` had not moved when this branch was cut)
- **Branch** `arena/10fd5beb-szm-forge`
- **Prerequisites** 001 (integration base) and 002 (metrology fixture pack) were not
  merged on `main` when this work started. Their intent is met here by the fixture pack
  in `new ui/tests/fixtures/dxf/` and the independent checker
  `scripts/measure_dxf_fixtures.py`. See "Remaining problems" for what is still missing.

## User outcome

Import a drawing at physical scale at every viewport size.

## The defect (F01)

`profileToSketchSegments(profile, 360, 240)` took the sketch viewport size and wrote a
fit-to-view multiplier **into the model coordinates**:

```
s = min((360 × 0.7) / w, (240 × 0.7) / h)
```

Both a 10 mm and a 100 mm square therefore arrived in the sketch as 168 mm edges, with
no warning. Extrusion consumed those coordinates, so the error propagated into the
solid. `scripts/measure_dxf_fixtures.py --legacy-fit` reproduces it:

| Drawing | Authored edge | Legacy model edge | Legacy fit scale |
| --- | --- | --- | --- |
| 10 mm square | 10.000 mm | **168.000 mm** | 16.8 |
| 100 mm square | 100.000 mm | **168.000 mm** | 1.68 |

`both_sizes_collapsed: true` — the two drawings are indistinguishable after import.

## The repair

1. **One unit boundary.** `new ui/src/offline/dxfImport.ts` converts drawing units to
   millimetres exactly once, from `$INSUNITS`, and returns a structured `unitInfo`
   record (`source: 'declared' | 'override' | 'assumed'`, `scaleToMm`, raw codes).
   The `$INSUNITS` table now covers the full ezdxf/AutoCAD range (1–24, including
   US-survey units) instead of five codes.
2. **No viewport in the model.** `profileToSketch(profile, { origin })` returns
   millimetres with no display inputs at all. `origin: 'authored'` (default) preserves
   the drawing's own coordinates; `origin: 'centroid'` recentres and returns an
   invertible `toAuthored` / `toSketch` transform for re-export.
3. **The camera fits, not the geometry.** New `new ui/src/components/geometry/sketchView.ts`
   is the only place display scale exists: `fitSketchView(extents, viewport)` returns a
   viewBox plus `modelToScreen` / `screenToModel` for any canvas size.
   `SketchEditor.tsx` now keeps 2 content pixels per millimetre, frames imports and a new
   **FIT VIEW** button through the viewBox, and never rescales entity coordinates.
4. **Units are decided before geometry exists.** `new ui/src/offline/dxfSketchImport.ts`
   returns `status: 'needs-unit'` for missing, unitless (`$INSUNITS=0`) or unsupported
   headers when no unit was supplied. `ModernApp.tsx` renders a unit-choice prompt inside
   the file dialog and creates nothing until the user picks (or explicitly accepts the
   millimetre assumption). The chosen unit, `$INSUNITS` code and the resulting physical
   size are shown in the toast, the session event log and — persistently — in the sketch
   status bar (`data-testid="sketch-import-record"`, marked "(unit assumed)" when
   applicable).
5. **Physical units stay auditable downstream.** `new ui/src/offline/sketchPhysical.ts`
   owns the sketch-millimetre → scene-metre conversion (used by the existing
   `geometry.scale(0.001, …)` calls in `SketchEditor`) and re-measures sketch bounds in
   millimetres.
6. **Round-trip support.** `exportDxfR12(profiles, unit)` writes a minimal R12 DXF so an
   import can be re-read and re-measured; the authored-frame transform is what a future
   DXF writer uses to echo the drawing back.

## Files changed

| Path | Change |
| --- | --- |
| `new ui/src/offline/dxfImport.ts` | Rewritten boundary: full `$INSUNITS` table, `unitInfo`, `profileToSketch` + invertible transform, `exportDxfR12`, bulge/unit warnings. Viewport parameters deleted. |
| `new ui/src/offline/dxfSketchImport.ts` | New UI boundary: unit prompt, `needs-unit` / `ready` / `error` states, payload builder. |
| `new ui/src/components/geometry/sketchView.ts` | New pure camera module (fit, screen ↔ model, snap). |
| `new ui/src/offline/sketchPhysical.ts` | New mm ↔ scene-metre helpers and physical bounds. |
| `new ui/src/components/geometry/SketchEditor.tsx` | Import draws at authored millimetres, camera fit + FIT VIEW, units/import record in the status bar. |
| `new ui/src/ModernApp.tsx` | DXF import goes through `applyDxfImport`; unit-choice prompt; corrected dialog copy. |
| `new ui/src/store/ProjectContext.tsx` | `SketchImportPayload` carries unit note, extents and origin offset. |
| `new ui/tests/fixtures/dxf/*` | New fixture pack + README with expected measurements (4 files). |
| `new ui/src/offline/dxfImport.test.ts` | Viewport-scaling test **replaced** by geometry/display assertions and unit-table tests. |
| `new ui/src/offline/dxfFixtures.test.ts` | Fixture pack regression (10 mm, 100 mm, 1 in, unitless). |
| `new ui/src/offline/dxfSketchWorkflow.test.ts` | Import → camera → extrude → save → reopen → re-measure. |
| `new ui/src/components/geometry/sketchView.test.ts` | Two viewport sizes, camera round-trip, aspect ratio, no mutation. |
| `new ui/src/components/geometry/SketchEditor.import.test.tsx` | UI path: 100 mm → 200 px edges, 10 mm → 20 px, unit record, camera frame. |
| `scripts/measure_dxf_fixtures.py` | Independent Python checker (no TS importer, no third-party deps). |
| `tests/test_dxf_fixtures.py` | Checker subprocess tests, including the legacy-defect and negative controls. |

## Acceptance checks — observed vs expected

All commands run from the repository root on the branch head unless noted.

### 1. 10 mm and 100 mm squares remain distinct at two viewport sizes; the inch fixture measures 25.4 mm within 0.01 mm

| Check | Expected | Observed | Command |
| --- | --- | --- | --- |
| 10 mm fixture edge | 10.000 mm | 10.000000 mm (Δ 0.00e+00, tol 1e-6) | `python3 scripts/measure_dxf_fixtures.py` |
| 100 mm fixture edge | 100.000 mm | 100.000000 mm (Δ 0.00e+00, tol 1e-6) | same |
| inch fixture edge | 25.4 mm ± 0.01 | 25.400000 mm (Δ 7.11e-15) | same |
| Legacy defect reproduced | both 168 mm | 168.000 mm / 168.000 mm | `python3 scripts/measure_dxf_fixtures.py --legacy-fit` |
| Distinct at 400×300 and 1600×1200 | 10 mm and 100 mm, ratio 10 | passes at both sizes (screen-measured through the camera) | `npx vitest run src/components/geometry/sketchView.test.ts` |
| Sketch UI draws 100 mm as 200 px / 10 mm as 20 px | 200 px, 20 px | 200 ± 0.1 px, 20 ± 0.001 px | `npx vitest run src/components/geometry/SketchEditor.import.test.tsx` |
| Extruded 100 mm square, 6 mm deep | 0.1 m × 0.1 m × 0.006 m, 60 000 mm³ | 0.100000 m, 0.006000 m, 6.0e-5 m³ (tol 1e-5, float32 mesh) | `npx vitest run src/offline/dxfSketchWorkflow.test.ts` |
| Save → reopen → re-measure | 0.1 m wide | 0.100000 m after project file round trip | same |

### 2. A drawing with absent units prompts for a unit or visibly records the assumption before creating geometry

| Check | Expected | Observed | Command |
| --- | --- | --- | --- |
| Unitless fixture through the UI boundary | `needs-unit`, no segments | `status: 'needs-unit'`, `prompt.reason: 'insunits-unitless'`, no `segments` key | `npx vitest run src/offline/dxfSketchWorkflow.test.ts` |
| Explicit assumption path | geometry + recorded warning | geometry produced, `assumedUnit: 'mm'`, warning "Assumption recorded…", sketch status bar shows "(unit assumed)" | same + `SketchEditor.import.test.tsx` |
| Dialog prompt present | role="alert" prompt with choices | rendered by `data-testid="dxf-unit-prompt"` in `ModernApp.tsx` (covered by type check and code review; see limitations — no browser was available) | — |

### Suites

| Suite | Command | Result |
| --- | --- | --- |
| TypeScript strict | `cd "new ui" && npx tsc --noEmit -p tsconfig.json` | exit 0, no diagnostics |
| Frontend unit/UI (whole suite) | `cd "new ui" && npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism` | 26 files, **192 passed** (baseline was 22 files / 140 tests) |
| Production bundle | `cd "new ui" && npm run build` | built in 12.7 s, `dist/index.html` 12.4 MB |
| Python checker tests | `python3 -m unittest tests.test_dxf_fixtures -v` | 7 passed |
| Repository doctor | `python3 scripts/forge_dev.py doctor` | recorded; cmake/ctest/ccx/ngspice/code-review-graph unavailable in this sandbox |

### Baseline (before the change, same sandbox)

- `npx tsc --noEmit` exit 0; `npx vitest run` 22 files / 140 tests passed.
- The old test `profileToSketchSegments … 168x168mm centred 0,0` encoded the defect and
  has been **removed**, together with the function's viewport parameters.

## Independent verification

`scripts/measure_dxf_fixtures.py` does not import or shell out to the TypeScript
importer. It re-reads `$INSUNITS` and the polyline vertices from the raw group-code
stream and measures edges itself, then compares against the expected table in
`new ui/tests/fixtures/dxf/README.md`. Controls:

- `--legacy-fit` reproduces the F01 failure (168 mm for both sizes).
- `--self-test` relabels the 100 mm fixture as metres (`$INSUNITS=6`) and confirms the
  checker rejects it (measures 100 000 mm).

## Reused components and provenance

| Component | Source | Use |
| --- | --- | --- |
| Forge DXF importer | this repository, `new ui/src/offline/dxfImport.ts` @ `01ec4673` | rewired, not replaced |
| ezdxf unit concepts | <https://ezdxf.readthedocs.io/en/stable/concepts/units.html> (documentation only) | `$INSUNITS` code table and unitless handling; no ezdxf code or data vendored |
| three.js `ExtrudeGeometry` | existing dependency (`three@0.185`) | unchanged extrusion path |
| NIST SP 811 survey-foot factor | public constant, 1200/3937 m | US-survey `$INSUNITS` codes |

No new npm or Python dependency was added. No model weights, datasets or third-party
fixtures were introduced; every fixture is generated in this repository.

## Remaining problems and limitations

1. **No browser verification.** The sandbox has no Chromium (both `npm ci`'s puppeteer
   download and `npx playwright install chromium` fail: outbound access is limited to a
   fixed host list). The user-visible flow is therefore verified with jsdom component
   tests and code review, **not** by driving the running app. The reviewer should run
   `npm run test:e2e` / a manual import of the fixtures on a machine with a browser.
   A Playwright spec for this flow is intentionally not added yet, because it could not
   be executed or debugged here.
2. **Re-export in authored coordinates is available as a function, not a menu item.**
   `exportDxfR12` plus `SketchImportTransform.toAuthored` implement it and are tested,
   but no UI action writes a DXF back out yet. The task's "documented origin transform
   for re-export" is satisfied; a user-facing export button is not.
3. **The sketch is not part of the project file.** Only the extruded solid persists
   (`ProjectContext`/`projectPersistence` store `bodyParts`). Reopening a project
   re-measures the persisted solid (verified), but the editable sketch entities and the
   import unit record are lost on reload. This is pre-existing behaviour outside this
   card's scope and needs its own assignment (see 010/013).
4. **Some DXF content is still not imported.** Splines, ellipses, arcs and bulged
   polyline segments are not flattened; they are reported (new bulge warning) but the
   imported profile can be an approximation. ARC/CIRCLE entities are not converted to
   sketches at all — this file format limitation predates the card.
5. **Viewport `PROJECTION`/INSUNITS of nested blocks and paperspace** are ignored; only
   model-space `ENTITIES` are read.
6. **Prerequisites 001/002 are unmerged.** No accepted integration SHA or baseline tag
   exists on `main`; the base is the planning baseline itself. The metrology intent of
   002 is partly covered here (four fixtures + independent checker), but this is not a
   substitute for the reviewed fixture pack (STEP cube, plate fixture, assembly) that
   002 specifies.
7. **`dist/index.html` is a build artifact** and is not committed.
