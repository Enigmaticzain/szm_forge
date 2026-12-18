# 10.004 · Make the assistant cite the live part measurement

**Owner** Assistant integration engineer
**Base** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (`main`, “Publish the engineering review, Set 10 repairs and verified machine lifecycle plan (#86)”)
**Code head tested** `5378dbe8d5d419d4e56769b89eb19f063e1e24bf`
**Report commit** this directory only; the tested product revision is the code head above.
**Inputs** 3.003, 4.002 · **Origin** ANSWER-UNITS · **Defect** F20
**Self-approval** none. A reviewer other than the author must replay this.

## Outcome

A part-mass question in the assistant is answered from the live project with the
occurrence, evidence revision, authored length unit, density source and method all
quoted, and the answer disappears when its request is superseded.

- `0.01 m` and `10 mm` cubes at 7800 kg/m³ both return **7.8 g**.
- One side edited to `20 mm` returns **15.6 g** with a new revision.
- Unknown units and custom meshes return **unavailable**, never a guessed mass.
- No project write, no model call, no network request.

## Scope and change set

| Path | Change |
|---|---|
| `new ui/src/ai/partAnswer.ts` | new. Unit-aware local answer, evidence identity, detail follow-up parsing, cancellation. |
| `new ui/src/ai/partAnswer.test.ts` | new. 12 tests (reserved). |
| `new ui/src/components/AIChatBot.tsx` | occurrence picker, evidence card, one density follow-up, historical/recalculate, late-reply drop. |
| `new ui/src/components/AIChatBot.part.test.tsx` | new. 9 tests (reserved). |
| `new ui/src/components/BodyDesign/partEvidence.ts` | **shared file outside the 10.004 scope**: the accepted 3.003 resolver, reproduced unchanged. See the prerequisite gap and registration diff below. |

Measured numbers and units: mass `g`, volume `mm³`, dimensions `mm`, density `kg/m³`,
authored unit `mm`/`m` as recorded on the occurrence.

## Prerequisite gap (checked on the issued base)

The brief routes the local question through the existing `partEvidence` resolver,
but `new ui/src/components/BodyDesign/partEvidence.ts` **does not exist** on
`1f637b3bc`. `git log --all -- "new ui/src/ai/partAnswer.ts"` and
`new ui/src/components/BodyDesign/partEvidence.ts` are empty; 3.003 was accepted on
`67ee5ea330d31e039a39e8d4cd0b0843d4e227ee` (see `docs/engineering/reviews/SET_7.md`)
but that commit is not an ancestor of the base. The README permits a repair owner to
reproduce a missing function on the combined base; a second unit calculation inside
`partAnswer` would be exactly the duplicate that F20 asks to remove. The accepted file
was therefore taken **verbatim** from the 3.003 commit:

```sh
sha256sum "new ui/src/components/BodyDesign/partEvidence.ts"
# 62b4244660966f0f7e7756ca912ba7b4a62024e80b40b05f3a69c834cd58bdf9
git diff --quiet 67ee5ea33 HEAD -- "new ui/src/components/BodyDesign/partEvidence.ts"   # identical
```

That file is the 3.003 owner's product and needs registration (see below). Nothing in
`partAnswer` re-implements its unit, shape, density, revision or fingerprint logic.

## Reproduction

```sh
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism \
  src/ai/partAnswer.test.ts src/components/AIChatBot.part.test.tsx)
```

The test author reproduced F20 first on the rejected 4.002 head `fef4d6d60` with a
throw-away test importing that head's `answerPartMass` (both files removed afterwards):

```
REJECTED_HEAD_RESULT {"status":"resolved","partId":"cube","partName":"Cube",
 "projectFingerprint":"75530d1b","method":"Analytic box volume × explicit density",
 "volumeMm3":0.0000010000000000000002,"massGrams":7.800000000000002e-9,
 "densityKgM3":7800,"densitySource":"Project material catalogue: Test steel (steel)",
 "inputFingerprint":"66e11e2f","evidenceRevision":"part-75530d1b"}
```

First diverging value: the volume of the metre-authored cube. The rejected rule
multiplied raw coordinates `0.01 × 0.01 × 0.01` as if millimetres, giving
`1.0000000000000002e-6 mm³`; the authored solid is `1000 mm³`. That is the same
`7.800000000000002e-9 g` recorded in `docs/engineering/DEFECTS.md` (F20).

The smallest red case is preserved inside the reserved suite as
`F20 control: the removed raw-coordinate rule gives 7.8e-9 g where the repaired
answer gives 7.8 g`, and is replayed after the repair in the same test.

## Before and after

| Case | Before (4.002 head `fef4d6d60`) | After (code head) |
|---|---|---|
| 0.01 m cube, 7800 kg/m³ | `7.800000000000002e-9 g`, `1.0e-6 mm³`, unit not consulted | `7.8 g`, `1000 mm³`, `authored m`, `part-<fp>` |
| 10 mm cube, 7800 kg/m³ | `7.8 g` (coincidence of the raw rule) | `7.8 g`, `1000 mm³`, `authored mm`, different revision |
| one side 20 mm | `15.6 g` | `15.6 g`, `2000 mm³`, new `part-<fp>` |
| metre cube with no unit tag | accepted, answered | `unavailable · unknown-units` |
| conflicting tags `mm`/`m`, tag `in` | accepted | `unavailable · unknown-units` |
| custom mesh, bend, sheet, mismatched cylinder | `unavailable` (bounding box never used) | `unavailable · unsupported / invalid-geometry` |
| no stored density | `needs-density` | `needs-density` + `explicit-assumption` after one follow-up |
| superseded request delivered last | appended as a second answer | dropped before the card is rendered |
| project data after asking | unchanged | unchanged (`localStorage` snapshot byte-identical) |

UI replay (reserved component tests, `DEFAULT_MATERIALS.m1` = 7870 kg/m³):

- `Cube — cube-m` (0.01 m) and `Cube — cube-mm` (10 mm) each show
  `“Cube” weighs 7.87 g. Volume: 1000 mm³. Density: 7870 kg/m³.`, with distinct
  evidence revisions for the two authored units.
- Editing the metre cube to 0.02 m marks the first card `HISTORICAL`; “Recalculate
  with current inputs” produces `15.74 g`, `2000 mm³`, `CURRENT`.
- Removing the occurrence marks the card historical; recalculation shows
  `LOCAL RESULT · UNAVAILABLE` / “No part is available…”.
- Missing density shows `LOCAL LOOKUP · DENSITY NEEDED`; the follow-up
  `7800 kg/m³` answers `7.8 g (stated density, not stored in the project)` with
  `EXPLICIT ASSUMPTION — not stored`, and the saved project string is unchanged.
- An injected measurement that resolves the previous occurrence last produces no
  second card; only the current occurrence’s `OpenCascade GProp B-Rep measurement`
  remains.

## Source decision

| Source | Revision | Use |
|---|---|---|
| Repository 3.003 `partEvidence.ts` | `67ee5ea330d31e039a39e8d4cd0b0843d4e227ee` | Reproduced byte-identical. Sole authority for authored unit, solid spec, density evidence, revision and fingerprint. |
| [pint `UnitRegistry`](https://github.com/hgrecco/pint/blob/bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703/pint/registry.py#L509) · [MIT](https://github.com/hgrecco/pint/blob/bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703/LICENSE) | pinned | Reference for explicit-unit conversion semantics only; no code copied. Conversion is the adapter’s `toMillimetres` (mm/m, exactly once). |
| [trimesh `mass_properties`](https://github.com/mikedh/trimesh/blob/b185452cfbb1059bb17349df0f5f41c30d44d582/trimesh/triangles.py#L217) · [MIT](https://github.com/mikedh/trimesh/blob/b185452cfbb1059bb17349df0f5f41c30d44d582/LICENSE.md) | pinned | **Rejected** for this answer: no mesh mass is computed, so a custom mesh stays unavailable. |
| 3.003 CAD measurement (`OpenCascade_GProp`, `mesh_integration`) | accepted resolver | Optional live corroboration through the same resolver; cross-checked against the authored solid volume, never substituted for an unknown unit. |

Rejected behaviours: raw-coordinate multiplication; inferring mm for untagged
legacy occurrences; using a bounding box as a solid; accepting a measurement for a
different occurrence, revision or fingerprint; letting a late reply overwrite the
current answer; writing a stated density into the project.

## Skill action

`szm-feature-reconstruction` and `debug-issue`:

1. Traced `AIWorkspace → AIChatBot → handleSend`; there was no part route at all on
   the base, so the working path came from the rejected 4.002 head for comparison.
2. Reproduced the failure on that head with a throw-away regression
   (`7.800000000000002e-9 g`), which was deleted before the commit.
3. Identified the first diverging value (`volumeMm3 = 1.0e-6` instead of `1000`) and
   the owner of the correct value: the 3.003 adapter, whose committed head was
   fetched and diffed before porting.
4. Replayed the red case and the acceptance numbers after the repair in the reserved
   tests, then the whole UI suite.

## Commands and results

```sh
# reserved tests
cd 'new ui' && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism \
  src/ai/partAnswer.test.ts src/components/AIChatBot.part.test.tsx
# Test Files  2 passed (2) · Tests  21 passed (21) · skipped 0 · todo 0

# immediate caller and surrounding suite
node_modules/.bin/vitest run --pool=forks --maxWorkers=1 --no-file-parallelism
# Test Files  24 passed (24) · Tests 161 passed (161) · skipped 0

node_modules/.bin/tsc --noEmit                 # 0 errors
npm run build                                  # 2632 modules transformed, built in 9.26s
```

The production build rewrote the tracked `new ui/dist/index.html` (12,421.27 kB,
gzip 4,718.38 kB); the generated bundle was reverted and is **not** part of this
commit. The integrator rebuilds it from the merged SHA.

```sh
python3 -B scripts/repo_guard.py --base 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5 \
  --head HEAD \
  --scope "new ui/src/ai/partAnswer.ts" --scope "new ui/src/ai/partAnswer.test.ts" \
  --scope "new ui/src/components/AIChatBot.tsx" --scope "new ui/src/components/AIChatBot.part.test.tsx" \
  --scope docs/reports/10.004 --scope-only
# Repository guard: 1f637b3bcbd6..<report head>, 6 changed paths, 5 additions, 1 findings
# outside declared write scope: 'new ui/src/components/BodyDesign/partEvidence.ts'
```

The single guard finding is the deliberate 3.003 registration below, declared here
instead of being hidden by widening the scope.

## Remaining defects and limits

1. **Authored units are not yet recorded by the mesh editor.** Parts created in
   `ComponentDesignView` on this base carry no `lengthUnit`, so the assistant
   correctly refuses them (`UNIT NOT RECORDED`). The accepted 3.003 component delta
   adds the material and authored-unit pickers; until it is registered, only tagged
   occurrences (for example the 10.003 example and test fixtures) answer.
2. **The project codec drops the unit tag.** `serializeSceneObject` /
   `deserializeSceneObject` in `new ui/src/offline/projectPersistence.ts` copy only
   id/name/type/position/size/materialId/bend. A tagged occurrence answers before a
   reopen and is refused after one. Owner: 10.003/10.009 (project codec); exact
   suggested delta in step 3 below.
3. **No live CAD measurement is wired in the app.** `AIChatBot` accepts an optional
   `measurement` prop (the 3.003 resolver signature) and no caller passes it, so the
   answer is the local analytic solid. Wiring is step 4 below; the measured path
   already cross-checks the volume and refuses a mismatch.
4. **Only `mm` and `m` authored units are supported.** `in`, `cm` and free-text tags
   are refused, not converted. Adding a unit is a 3.003-side change so there stays
   one conversion authority.
5. **Cylinder answers rely on the adapter’s equal-diameter gate**; an elliptical
   occurrence stays unavailable. There is no service round-trip in the reserved
   tests: the measured path is exercised with the resolver’s own parser
   (`parsePartEvidenceResponse`) on the service’s published payload
   (`volume_mm3: 1000`, `mass_kg: 0.0078`, `OpenCascade_GProp`), not a live HTTP call.
   The live probe is recorded in `docs/engineering/reviews/SET_7.md` for 3.003.
6. **The `askPartMass` answer is asynchronous but local**, so a "typing" indicator is
   not shown for part questions; the answer appears in the same microtask.

## Exact integration steps

1. **Register the 3.003 resolver.** Keep
   `new ui/src/components/BodyDesign/partEvidence.ts` exactly as committed
   (`sha256 62b4244…`, identical to `67ee5ea33`). It replaces nothing on the base and
   is imported by `partAnswer.ts` and `AIChatBot.tsx`. If the integrator already has
   3.003's copy, keep one file with that hash.

2. **Do not apply the 4.002 head's `partAnswer.ts`.** It is superseded by this one
   (different API: `answerPartMass(part, { materials, density, signal, measure })`,
   returns a promise and a cited result). `AIChatBot.part.test.tsx` and
   `partAnswer.test.ts` belong to this revision only.

3. **Persist the authored unit (owner 10.003/10.009).** In
   `new ui/src/offline/projectPersistence.ts`:

   ```diff
   interface PersistedSceneObject {
     ...
     materialId?: string;
   + lengthUnit?: string;
   + unit?: string;
   }

   // serializeSceneObject
     if (obj.bendAngle !== undefined) out.bendAngle = obj.bendAngle;
   + if ((obj as SceneObject & { lengthUnit?: string }).lengthUnit) out.lengthUnit = ...;
   + if ((obj as SceneObject & { unit?: string }).unit) out.unit = ...;

   // deserializeSceneObject
   + const tagged = p as PersistedSceneObject & { lengthUnit?: string; unit?: string };
   + if (tagged.lengthUnit) (obj as SceneObject & { lengthUnit?: string }).lengthUnit = tagged.lengthUnit;
   + if (tagged.unit) (obj as SceneObject & { unit?: string }).unit = tagged.unit;
   ```

   Replay: ask for a tagged occurrence’s mass, reload the project in a second process,
   ask again; the mass, unit and evidence revision must match. This file is outside
   both scopes and must go through its owner.

4. **Wire the live measurement (owner 10.001/10.007).** Where `AIChatBot` is rendered
   (`AIWorkspace.tsx`), pass the accepted resolver:

   ```tsx
   import { createPartEvidenceResolver } from './BodyDesign/partEvidence';
   const resolver = useMemo(() => createPartEvidenceResolver(), []);
   <AIChatBot measurement={resolver.resolve} />
   ```

   Replay offline (service stopped): the answer falls back to the analytic solid with
   the note `Live measurement unavailable (offline)`; with the service up the card
   quotes `OpenCascade GProp B-Rep measurement`. Register the resolver so both the
   inspector and the assistant use one instance per workspace.

5. **Repeat the combined replay** with `new ui` dependencies installed
   (`PUPPETEER_SKIP_DOWNLOAD=true npm ci`) from the merged SHA:

   ```sh
   (cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism \
     src/ai/partAnswer.test.ts src/components/AIChatBot.part.test.tsx src/components/AIWorkspace.test.tsx)
   (cd "new ui" && node_modules/.bin/tsc --noEmit && npm run build)
   ```

6. **F20 close condition.** Both UIs must resolve the same occurrence, revision,
   units, density and geometry through the 3.003 resolver, and both unit
   representations must give 7.8 g. Point 1 plus step 3 satisfies the assistant side;
   the inspector side is 3.003/10.007. Until the inspector is registered on the same
   combined SHA this report closes only the assistant half of F20.
