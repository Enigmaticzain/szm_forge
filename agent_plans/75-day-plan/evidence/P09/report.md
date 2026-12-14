# P09 · Mixed-unit booleans — independent evidence and a proposed diff

**Job** P09, parent 007 · review input **#49** · **PASS on the fixture / RETURN on
the product** (one boolean-clause defect, one pre-existing product defect).

| Item | Value |
| --- | --- |
| Coordination plan | `docs/parallel-review-2026-12-14` @ `6cc26c449ba58fa3313b8d367e790d21e7272c4b` |
| Approved product | `86967f4b900bfefca1635a841a4810d6dd13e23f` (#48) |
| Review input | `90cefe8c4efdf56005e0a13f707a79502b4985d6` (#49) |
| Toolchain | Node v22.22.3, npm 10.9.8, vitest 4.1.10, three 0.185.1, three-bvh-csg 0.0.18, @testing-library/react 16.3.2, jsdom 30 |
| Environment | Linux x64, 2 vCPU, 3 GB RAM. `npm ci` with browser downloads skipped (Puppeteer/Playwright CDN is not on the allowed host list); no WebGL |
| Return files | `boolean.test.tsx`, `reference-model.ts`, `apply-p09-fix.mjs`, `proposal.patch`, this report |

## What was asked

> Construct known mm/m operands and a legacy pair with one missing tag. Verify a
> valid cut in physical units and an explicit refusal with byte-identical sources
> for the legacy case. Include persistence after failure.

007's own wording is the authority for both halves: *"For booleans, transform
operands into one frame or disable unsupported mixed-unit operations
explicitly"* and *"a failed mixed-unit operation preserves both sources."*

## Result

| Clause | Verdict | Where |
| --- | --- | --- |
| Valid cut in physical units (mm/m pair) | **PASS on #49** | `P09 shipped hook frame arithmetic` + real handler |
| Refusal of an untagged operand, sources byte-identical | **PASS on #49** | `explicit refusal, byte-identical sources` |
| Persistence after a failed boolean | **PASS on #49** | `persistence after a failure` |
| Stored result keeps the target's physical place | **FAIL on #48 and #49** | `off-origin target` test; `proposal.patch` |
| #48 (approved product) | **12 pass / 3 different failures** | refusal clause absent, no `viewportUnits` |

The fixture is 15/15 green on #49 and deliberately **fails differently on the
approved product**, so a green run cannot come from a no-op:

```sh
# in an isolated checkout of #49 (or #48), with "new ui/node_modules" installed
cd "new ui"
PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm ci --no-audit --no-fund
mkdir -p src/offline/p09 && cp <return>/boolean.test.tsx <return>/reference-model.ts src/offline/p09/
npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism src/offline/p09/boolean.test.tsx
```

| Tree | Exit | Result |
| --- | --- | --- |
| #49 `90cefe8` | 0 | **15 passed** |
| #48 `86967f4` | 1 | 12 passed, **3 failed** — `Unable to find an accessible element with the role "alert"` (×3). The refusal clause does not exist on the product. A skip is logged: `viewportUnits absent: frame cross-check not run on this tree` |
| #49 + `proposal.patch` | 0 | **17 passed** (`boolean.test.tsx` + `verify-fix.test.tsx`), `tsc --noEmit` clean for the edited file |
| #49 + patch, wider suite | 0 | `viewportUnits.test.ts` + `ComponentDesignView.units.test.tsx` + P09 = **45 passed** |

## The numbers (analytical, before any assertion)

Operands: manual cube `100 × 100 × 100 mm` at `x = 50 mm` (tag `mm`), tool
`20 × 20 × 20 mm` authored in metres at `x = 0.09 m` (tag `m`) — the mixed pair.
The tool is wholly inside the target.

```
removed   = 20 × 20 × 20          =      8 000 mm³
remainder = 1 000 000 − 8 000     =    992 000 mm³
stored geometry is target-local:  centre = (0, 0, 0), extents = 100 mm
```

Observed on #49 through the shipped sequence: `992 000.007 mm³`, extents
`100 mm`, **centre x = −50.00 mm**. The volume and extents are right; the part is
stored one full placement too far left, so it renders at the world origin.

Symmetric case (target tagged `m`, tool tagged `mm`): `9.92e-4 m³`, extent
`0.1 m`, stored on the `m` target — verified on #49.

## Defect 1 · the boolean hook stores the result in the wrong frame

`_performCSG` (`InteractivePartEditor.tsx` @ 90cefe8, lines 995–1011):

```ts
const result = evaluator.evaluate(brush1, brush2, csgOp);
const finalGeo = displayToLocal(result.geometry.clone(), targetMesh); // ← world⁻¹
return toAuthoredGeometry(finalGeo, targetObj);                       // ← unit only
```

`three-bvh-csg` builds its output in **brush A's local frame** and also copies A's
world matrix onto the returned brush (`Evaluator.js` lines 144–147). The result is
therefore already target-local; `displayToLocal()` subtracts the placement a second
time. The bug is invisible while the target sits at the origin — which is why the
in-repo unit tests pass — and it moves the part by `−position` otherwise.

It is **pre-existing on the approved product**: #48 has the identical
`inverseMatrix` block (lines 997–1001), so this is not a #49 regression. The only
frame handling on #48 was the in-component window hook, which the P09 sequence
reproduces exactly.

## Defect 2 · brushes never carry their world matrix

Both hooks do `brush.matrix.copy(mesh.matrixWorld)` and never touch
`matrixWorld`. `Evaluator` composes `b.matrixWorld * a.matrixWorld⁻¹`
(`operations.js` lines 94–96 and 427–429), so with both brushes at identity the
composed matrix is `I` and only the *geometry* offsets place the operands. That is
correct today only because every operand geometry is unit-scaled into the shared
metre frame and the meshes are direct children of the scene. Any hierarchy, or a
rotation on an operand, silently changes the result. The P09 `intersect` probe
shows the same class of fault: an intersection of a 100 mm cube with a 200 mm cube
offset 60 mm returns the *tool's* full 100 × 100 × 100 mm bbox because the
orientation/placement composition collapses.

## Proposal (for the 007 author; nothing was pushed to a shared branch)

`apply-p09-fix.mjs` applies it mechanically to a disposable copy; `proposal.patch`
is the result against `90cefe8` (one file, +21 / −12 lines after the helper
removal).

```diff
-      const brush1 = new Brush(targetMesh.geometry, targetMesh.material as THREE.Material);
-      brush1.matrix.copy(targetMesh.matrixWorld);
-      const brush2 = new Brush(toolMesh.geometry, toolMesh.material as THREE.Material);
-      brush2.matrix.copy(toolMesh.matrixWorld);
+      const brush1 = armBrush(targetMesh);
+      const brush2 = armBrush(toolMesh);
...
       const result = evaluator.evaluate(brush1, brush2, csgOp);
-      const finalGeo = displayToLocal(result.geometry.clone(), targetMesh);
-      // Storage keeps authored numbers: undo the display scale of the target.
-      return toAuthoredGeometry(finalGeo, targetObj);
+      // The result is already target-local; only the unit is re-authored.
+      return toAuthoredGeometry(result.geometry.clone(), targetObj);
```

with

```ts
const armBrush = (mesh: THREE.Mesh): Brush => {
  const brush = new Brush(mesh.geometry, mesh.material as THREE.Material);
  brush.matrixAutoUpdate = false;
  brush.matrix.copy(mesh.matrixWorld);
  brush.matrixWorld.copy(mesh.matrixWorld);
  brush.matrixWorldNeedsUpdate = false;
  return brush;
};
```

The same two edits go into `_performSnip`, which has the identical fault. After the
patch `displayToLocal` has no callers and is removed so `noUnusedLocals` stays
clean. Verified: off-origin cut now stores `centre x = 0`, volume `992 000 mm³`,
extents `100 mm`; the origin-target control is unchanged.

## Refusal and persistence — accepted on #49

`ComponentDesignView.handlePerformCut` gates on `mixedUnitBooleanGate` before the
viewport hook is called. Observed in the real component (only the canvas is
stubbed):

| Check | Expected | Observed |
| --- | --- | --- |
| Untagged tool (legacy row) | named refusal, nothing computed | `alert` = *Boolean cancelled: "Legacy cube" has no recorded length unit … Both parts were left unchanged.* |
| Viewport hook reached | never | `_performCSG` mock called **0** times |
| Stored rows after refusal | byte-identical | `stored` output identical before/after |
| Project payload after refusal | byte-identical | `encodeProjectFile(...)` identical before/after |
| Operands swapped | same refusal | yes (`CUT 1 BY 0`) |
| `localStorage` after refusal | untouched | saved bytes identical to the pre-failure save |
| Reopen | both rows, tool still untagged | `['manual','legacy']`, `lengthUnit` `undefined`, `size {0.5,0.5,0.5}` |
| Successful cut, then save/reopen | volume survives | `customGeometry.volume = 992 000 mm³`, `lengthUnit 'mm'` |

The untagged row is never "blessed" with a guessed unit tag — the 005 contract
(`LEGACY_PERSISTED_UNIT`) is respected.

## Deliberately failing cases in the fixture

1. A valid cut must **not** leave `1 000 000 mm³` (asserts the distinguishing value).
2. The wrong-frame result must show `centre x = −0.05 m` but the same size — proof
   the shift, not the geometry, is wrong.
3. A legacy operand must throw through the reference evaluator, never return a shape.

## Limitations

* No WebGL in this sandbox: the real hook runs inside a canvas. Its frame
  arithmetic is proven by a **verbatim transcription** of the shipped sequence
  (lines 968–1011), and the handler clauses by the real component. A browser run of
  the actual canvas hook is still required before 007 acceptance — that is the
  viewport owner's P05/P06 evidence, not this job.
* `boolean.test.tsx`, not `boolean.test.ts`: the fixture mounts React components, and
  the repository's esbuild config rejects JSX in `.ts` (the existing
  `ComponentDesignView.units.test.tsx` sets the same precedent).
* Puppeteer/Playwright browser downloads were skipped; no E2E claim is made.
* The repo-wide vitest run (32 files) is red in this environment for reasons
  unrelated to P09: 5 Playwright specs run under vitest and `src/offline/knowledge.ts`
  needs `@kb/*.json` outside the sparse checkout. Isolated `src/offline` suite:
  **10 files / 97 tests pass**.
* This review did not re-verify the 10.62 projection ratio or USD world bounds
  (P06/P08) and makes no statement about them.

**Verdict: PASS** for the fixture and the refusal/persistence clauses on #49;
**RETURN** to the 007 author for the wrong-frame storage defect, which also affects
the approved product and therefore pre-dates #49.
