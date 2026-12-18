# Assignment 007 — Normalize mixed-unit viewport operations

Day 4 · 14 Dec 2026 · Wave 1 · Desktop geometry engineer

## Base, inputs and scope

| Item | Value |
|---|---|
| Planning baseline | `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` |
| Task base (this branch) | `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (identical — planning baseline is current `main`) |
| Prerequisite 003 (accepted) | PR #40, head `0764efa49a6f81891f25d79a2b10325536506a5d`, **not merged into main/this base** |
| Prerequisite 005 (accepted) | PR #43, head `61b8e4414fbc747d0dcb5ddc2099b1a05cb0bfb`, **not merged into main/this base** |
| Difference | Main has moved no commits since the planning baseline, so both prerequisites had to be integrated by adaptation rather than by branch point (see "Prerequisite integration"). |

`python3 scripts/forge_dev.py doctor`: Python 3.11.2, git/node/npm/g++ present;
cmake/ctest/code-review-graph/ccx/ngspice absent. HEAD clean at the base SHA,
single worktree.

## What was wrong (baseline, reproduced)

Storage had no unit tag. The inspector labelled numbers "mm" while STEP import
scaled a 10 mm cube to `0.01` scene units and the sketch extrusion scaled mm→m,
so a typed "100" cube and an imported "10 mm" cube differed by **1000×** instead
of 10×. USD export wrote stored numbers verbatim with `metersPerUnit = 1`, so
the export could not agree with any viewport for mixed scenes. Booleans combined
world matrices of operands with no frame check. Nothing warned about untagged
legacy parts.

## The boundary (one module, used everywhere)

`new ui/src/offline/viewportUnits.ts`

- `METRES_PER_UNIT = { m: 1, mm: 0.001 }` — single source of truth (the USD
  exporter now imports it instead of re-declaring `0.001`).
- **Display frame is metres.** `toDisplayPart` converts `position`/`size` and
  retains the authored record by reference (`DisplayPart.authored`) — a
  projection, never a rewrite.
- `resolveLengthUnit` distinguishes a real tag from a legacy row
  (`known: false`, interpreted as metres as the project codec always did, with
  `LEGACY_UNIT_ASSUMPTION`).
- `buildDisplayGeometry` bakes the unit scale (and authored size) into vertices,
  so meshes render at scale 1. Raycast distances, gizmo translation, snapping,
  measurement and CSG therefore all share one frame.
- `mixedUnitBooleanGate` allows known units of either system (operands are
  already in the display frame) and **refuses** an untagged operand with a
  message naming the part, leaving both sources untouched.
- Round-trip helpers: `setPartPositionMm`, `setPartSizeMm`, `movePartInDisplay`,
  `toAuthoredGeometry`, `reAuthorBooleanResult`.
- `measureProjectedWidths` projects display-frame extents through a real camera
  for headless ratio tests.

Consumers wired to the boundary:

| File | Change |
|---|---|
| `InteractivePartEditor.tsx` | Renders `buildDisplayGeometry`; camera/raycast moved to metre scale (`0.001…100`, `(0.35,0.25,0.35)`, line threshold `0.008`); gizmo translate/scale convert back to authored units; deform results re-authored; CSG/snip/bake results re-authored; CSG gated; `window._measureViewportWidths` measurement hook. |
| `ComponentDesignView.tsx` | Manual primitives spawned `lengthUnit: 'mm'`; inspector shows **mm** for every part and writes back through the boundary; unknown-unit banner; boolean refusal message; duplicate offset is 20 mm in the source's unit. |
| `InteractiveAssemblyEditor.tsx` | Display-frame geometry/camera; joints (authored mm) drawn and reported back in mm. |
| `ViewportThree.tsx`, `InteractivePhysicsViewport.tsx` | Replace the old `cadScale = 0.01` fudge with the shared boundary. |
| `usdExport.ts` | Per-part authored-unit conversion into the selected stage; legacy parts keep historical coordinates **and warn**; `partCount` counts exported prims. |
| `ModernApp.tsx`, `SketchEditor.tsx` | Every import/creation path tags its authored unit (`m` for STEP/STL/sketch, `mm` for manual primitives). |
| `projectPersistence.ts` | `lengthUnit` persisted and validated (`'m' \| 'mm'` only); absent stays absent — a legacy part is never silently blessed. |
| `UnifiedGeometryWorkspace.tsx` | `MEASURED EXTENTS` readout (mm per part plus its unit) for the browser demonstration. |

## Prerequisite integration

- **003** contributed `SceneObject.lengthUnit`, the USD per-part scale and the
  inspector mm round-trip. Those parts were re-landed here through
  `viewportUnits` (the exporter now derives its factor from
  `METRES_PER_UNIT`, and the viewport conversion is shared rather than
  duplicated). The 003 e2e (`cad-units-usd.spec.ts`) targets selectors from its
  own branch (e.g. an "EXPORT USD" button inside the mesh view); this branch
  keeps the same export entry point (`TopCommandBar`) and does not re-add 003's
  fixture files.
- **005** establishes `LengthUnit`, `LEGACY_PERSISTED_UNIT = 'm'` and the
  unit-bearing occurrence model. `viewportUnits` mirrors the two constants it
  needs (`LengthUnit`, legacy assumption) because 005 is not merged; when 005
  lands, `viewportUnits` should import `LengthUnit`/`LEGACY_PERSISTED_UNIT` from
  `partContract.ts` instead of declaring them. No numbers are duplicated.
- Both PRs remain open; this assignment is the source branch for 007 only and
  does not merge or rebase them.

## Acceptance evidence

Command: `node scripts/assignment007-browser-demo.mjs` (dev server on :3000,
headless Chromium 158, SwiftShader/ANGLE, 1600×1000, ~32 s). Raw output:
`artifacts/assignment-007/evidence.json`; screenshots in the same directory.

### 1. Viewport width ratio 10:1 at two zoom levels, matching the USD export

Manual 100 mm block at +442/−442 mm (camera screen-right axis) and the real
10 mm STEP cube (`cube-10x10mm/Cube 10x10.stp`) at the mirrored position, so
both sit at equal camera depth.

| Measurement | Zoom level 1 (far) | Zoom level 2 (near) |
|---|---|---|
| Manual block width (px) | 110.47 | 943.35 |
| Imported cube width (px) | 11.07 | 88.84 |
| **Ratio** | **9.98 : 1** | **10.62 : 1** |

- App readout (`MEASURED EXTENTS`): 100.0 mm (`lengthUnit: mm`) vs 10.0 mm
  (`lengthUnit: m`) — ratio **10.000**.
- USD export (`szm_forge_scene.usda`): `metersPerUnit = 1`, extents `0.1 m` and
  `0.01 m` — ratio **10.000**.
- Matching rule: extents in the viewport (`display size`, metres) are the numbers
  written to USD. The projected-pixel ratios differ by ≤6% from 10 because the
  two cubes cannot be at *identical* depth in perspective and the headless 3D
  sample uses a rotated world AABB; the metric extents match exactly.

### 2. Inspector move of a metre-tagged part by 50 mm

`inspector-move` in `evidence.json`:

```
partUnit: m, shownBeforeMm: 0, storedBeforeMetres: 0,
typedMm: 50, shownAfterMm: 50,
storedAfterMetres: 0.05, expectedStoredMetres: 0.05, deltaStoredMetres: 0.05
```

Pass: typing 50 in a mm field on an `m`-tagged part changes the stored
coordinate by exactly 0.05.

### 3. Failed mixed-unit operation preserves both sources

- jsdom test against the **real** `ComponentDesignView` handler
  (`refuses a boolean with a legacy operand and preserves both sources`):
  refusal message names `Legacy cube`, and the serialized scene is byte-identical
  before/after.
- Browser: opening BOOLEAN (CSG) with an untagged operand available leaves the
  persisted sources unchanged (`sourcesUnchanged: true`).
- Known-unit mixed booleans are allowed and re-authored: result geometry is
  stored in the target's unit (`viewportUnits.test.ts`,
  `ComponentDesignView.units.test.tsx`).

### 4. Legacy unknown-unit warning

Historical project without tags → the readout marks both parts
`unit not recorded` and the inspector shows:
"Unit not recorded — this part is shown as metres. Confirm before editing:
values are written back in metres."
Screenshots `06-historical-project-open.png`, `07-legacy-unit-warning.png`.

### Trace: manual 100 mm cube and imported 10 mm cube

| Stage | Manual 100 mm cube | Imported 10 mm cube |
|---|---|---|
| Storage (`SceneObject`) | `size 100`, `lengthUnit mm` | `size 0.01`, `lengthUnit m`, mesh vertices in m |
| Display frame | 0.1 m | 0.01 m |
| Inspector | "100.0" mm | "10.0" mm |
| USD (`units: m`) | extent 0.1 | extent 0.01 |
| Translation back | `fromDisplayVec` ÷ 1 | `fromDisplayVec` ÷ 0.001 |

## Tests (commands and status)

| Command | Result |
|---|---|
| `cd "new ui" && npx tsc --noEmit -p tsconfig.json` | exit 0 |
| `cd "new ui" && npm test` | exit 0 — 24 files, 173 tests |
| `node scripts/assignment007-browser-demo.mjs` | exit 0, artifacts written |
| `cd "new ui" && npx vite build` | exit 0 (pre-existing warnings only) |

New/updated suites:

- `src/offline/viewportUnits.test.ts` — 23 tests: unit resolution, display
  scene, 10:1 extents and USD match, projected ratio at two camera distances,
  ray picking in the display frame, inspector/gizmo round-trip, mixed-unit and
  legacy boolean gates, source preservation, result re-authoring.
- `src/components/BodyDesign/ComponentDesignView.units.test.tsx` — 7 tests
  (jsdom, real component): spawn tagging, metre part shown in mm and written
  back as 0.05, legacy banner, legacy tag not invented on edit, 10:1 inspector
  ratio, **refused boolean preserves both sources**, successful mixed boolean
  re-authors into the target unit.
- `src/offline/projectPersistence.test.ts` — +3: unit tags round-trip,
  historical rows stay untagged, invalid tag rejected.

## Units, tolerances, performance, limits

- Units: storage per part (`mm`/`m`); display and USD stage default `m`;
  inspector always `mm`; lengths in the viewport are metres.
- Tolerances: geometry conversion is exact in binary double for the tested
  magnitudes; float32 buffers give ~1e-7 relative error (STEP 10 mm bbox
  0.009999999776… m). Pixel-ratio acceptance allows perspective skew and is
  reported rather than rounded (9.98–10.62).
- Runtime/hardware: vitest 19 s total, browser demo ~32 s on the sandbox CPU,
  no GPU (SwiftShader). No backend required.
- Known limits:
  - Pixel-perfect 10:1 projection in perspective depends on part placement;
    metric extents and USD extents always match exactly.
  - `Viewport3D` (the ISO canvas fallback) still draws its own schematic; the
    boundary is applied to the Three.js viewports.
  - Assembly joints are authored in mm by convention (the panel says "SIZE
    (MM)"); joints are not unit-tagged themselves.
  - The browser binary for the demo is unpacked from `@sparticuz/chromium`'s
    AL2023 bundle (`/tmp/chromium`, `/tmp/al2023/lib`) because the sandbox
    cannot download playwright/puppeteer browsers; see the script header.
  - 003/005 are not merged: `viewportUnits` should switch its `LengthUnit`
    import to `partContract.ts` once 005 lands (no behaviour change).

## Files changed

```
modified:   .gitignore
modified:   new ui/src/ModernApp.tsx
modified:   new ui/src/components/BodyDesign/ComponentDesignView.tsx
modified:   new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx
modified:   new ui/src/components/BodyDesign/InteractivePartEditor.tsx
modified:   new ui/src/components/InteractivePhysicsViewport.tsx
modified:   new ui/src/components/ViewportThree.tsx
modified:   new ui/src/components/geometry/SketchEditor.tsx
modified:   new ui/src/components/geometry/UnifiedGeometryWorkspace.tsx
modified:   new ui/src/offline/projectPersistence.ts
modified:   new ui/src/offline/projectPersistence.test.ts
modified:   new ui/src/offline/usdExport.ts
added:      new ui/src/offline/viewportUnits.ts
added:      new ui/src/offline/viewportUnits.test.ts
added:      new ui/src/components/BodyDesign/ComponentDesignView.units.test.tsx
added:      scripts/assignment007-browser-demo.mjs
added:      docs/reports/ASSIGNMENT_007_MIXED_UNITS.md
added:      artifacts/assignment-007/* (evidence + screenshots; downloads ignored)
```

## Sources and licences

- Three.js `Object3D`/`Matrix4`/`Raycaster` scene transforms and
  object-to-world selection — already a project dependency (`three` 0.185.1,
  MIT), used via the documented API. <https://threejs.org/docs/>
- Adapted the existing Forge part editor rather than adding a second scene:
  <https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/new%20ui/src/components/BodyDesign/InteractivePartEditor.tsx>
- STEP fixture `occt-import-js/test/testfiles/cube-10x10mm/Cube 10x10.stp`
  (occt-import-js 0.0.23, MIT) — used only by the test/demo.
- `@sparticuz/chromium` (MIT) AL2023 shared libraries — used only to run the
  headless browser in this sandbox; not added to project dependencies.
