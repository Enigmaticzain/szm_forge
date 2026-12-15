# 1.009 · Off-origin boolean placement and persistence

**Owner** Geometry QA engineer · **Coverage** Off-origin cut · **Date** 2026-12-15

**Disposition** **FAIL on the pinned products; PASS for the submitted patch on the tested PR #49 CSG-cut path.** This is isolated QA evidence, not feature acceptance or engineering certification.

## 1. Result and review identity

- PR #49 at `90cefe8c4efdf56005e0a13f707a79502b4985d6` reproduces the off-origin displacement through the **real** `InteractivePartEditor._performCSG` and `ComponentDesignView` handler. A second defect, hidden by the original bbox-only check, puts the tool at the target origin and makes a centred cavity instead of the intended `+X` face notch.
- The submitted `proposal.patch` fixes both defects on #49. World bounds, volume centroid, sibling pose, refusal, one-step undo, and local/portable save/reopen all pass (**12/12**). The full UI suite (**185/185**), TypeScript, and production build also pass on that disposable patched tree.
- PR #48 at `86967f4b900bfefca1635a841a4810d6dd13e23f` fails earlier and differently through its real hook: box subtraction returns **0 triangles / 0 mm³**. Its untagged operand is evaluated and committed; local reopen drops the empty mesh with a warning and strict portable reopen rejects it.
- Actual WebGL/Chromium interaction remains **not run**. `_performSnip` also remains unaccepted: the submitted patch arms its slicing-box brush but leaves its target brush unarmed.

| Item | Exact revision / value |
| --- | --- |
| Plan/control `origin/main` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` |
| Brief | `agent_plans/sets/1/1.009.md`, SHA-256 `71c68e020718cd027497cb1557732061c6ba96a12bba77ab15ac6afe5d5eb7f0` |
| Review input, PR #49 pinned and latest API head | `90cefe8c4efdf56005e0a13f707a79502b4985d6` |
| Comparison product, PR #48 pinned and latest API head | `86967f4b900bfefca1635a841a4810d6dd13e23f` |
| Submitted P09 evidence | `623bcdab886fb9c4bca51a7e27788ce8b2955ded` |
| Returned fixture | `handoff/1.009/boolean.test.ts`, SHA-256 `b448f4d773fdcccd917ada2ceeaf020cf1cb1fe490a79bb3f5fc0ed00de581bd` |
| Evaluated patch | submitted `proposal.patch`, SHA-256 `5c12509eba7a42cb22366dca4a67a96e8c1333f55b7fa4c5adad63ffb47ce848` |
| Patched product file | `InteractivePartEditor.tsx`, SHA-256 `5f1e593a6796dc1c26e2c1b9ce3b1b4a2cd804ac7471cf50c638390acc8365c6`; one file, `+19/-17` |
| Delivered paths | only `handoff/1.009/boolean.test.ts` and this report |

**Head drift: none.** `gh pr view 49/48 --json headRefOid,...` and a final `git fetch origin main` on 2026-12-15 returned the pinned OIDs above; therefore the pinned-to-latest changed-path set is empty and no replacement-head rerun was needed.

The product branches are **not in an ancestor relationship**: their merge base is `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`, and `git rev-list --left-right --count 86967f4...90cefe8` returned `115  2`. Thus the shared inverse-transform source pattern is evidence of a common defect pattern, not proof that #49 regressed from or directly descends from #48.

## 2. Environment and isolation

- Linux x86-64 (`6.1.158+`), 2 vCPUs, 3.8 GiB RAM; Node `22.22.3`, npm `10.9.8`, Python `3.11.2`.
- Locked runtime: React `19.2.6`, three `0.185.1`, three-bvh-csg `0.0.18`, three-mesh-bvh `0.9.10`, Vitest `4.1.10`, Vite `7.3.2`, TypeScript `5.9.3`, jsdom `30.0.0`, `@testing-library/react` `16.3.2`. These existing geometry dependencies carry MIT licenses; no dependency was added or changed.
- `npm ci` installed 264 packages from lockfile blob `2fd02736bfdd62988818593a6401926d72e1814e`, identical on #48 and #49. Browser downloads were skipped. Tests used one Vitest worker per run and at most two concurrent bounded checks; no cloud/paid work was started. The #48 and patched #49 worktrees symlinked `new ui/node_modules` to that one immutable install; consequently #48 dependency stack frames can display the #49 install path, while Vitest's root and all tested source files were #48's.
- Experiments used detached sparse worktrees (`new ui`, `data/knowledge`):
  - `/tmp/szm-forge-1.009-pr48` at `86967f4b900bfefca1635a841a4810d6dd13e23f`;
  - `/tmp/szm-forge-1.009-pr49` at `90cefe8c4efdf56005e0a13f707a79502b4985d6`;
  - `/tmp/szm-forge-1.009-pr49-patched` at the same #49 OID plus `proposal.patch`.
- `forge_dev.py doctor` reported no `cmake`, `ctest`, or `code-review-graph`. No Chromium, Chrome, or Firefox executable/cache was present. The visualization skill was inspected but is not applicable to this numerical QA task; source inspection and analytic metrology were used.

## 3. What was reused, and why the original green run was insufficient

The submitted `boolean.test.tsx` (SHA-256 `885e5b375e7496832cf8841a4875cada337520eeff7f055e28db60e21bb8e41a`) and `reference-model.ts` (SHA-256 `f23fd5bfb00cdd5a756944bd2dc067b184582a14f36e28a676d060712e0c5285`) were first replayed unchanged in disposable copies:

| Tree | Exit | Submitted fixture result |
| --- | ---: | --- |
| #49 `90cefe8…` | 0 | 15 passed |
| #48 `86967f4…` | 1 | 12 passed, 3 failed (`role="alert"` absent); `viewportUnits` cross-check logged as skipped |

That 15/15 #49 result does **not** clear placement:

1. Its off-origin case asserts the defective local bbox centre `-50 mm`, so the defect is a passing expectation.
2. Its positive handler tests replace `window._performCSG` with the independent, already-correct reference evaluator.
3. Its `centre` is a **bounding-box midpoint**. A centred `20 mm` cavity and a `20 mm` `+X` face notch both have volume `992,000 mm³`, bounds `100 × 100 × 100 mm`, and the same bbox midpoint.
4. On #48, its off-origin arithmetic transcription uses #49's pre-scaled box construction rather than the actual #48 unit-box/mesh-scale scene path.

The returned self-contained `.ts` fixture uses `React.createElement` instead of JSX and addresses all four gaps. A thin prop adapter mounts the real `InteractivePartEditor`; added buttons only forward operand IDs to the real `ComponentDesignView` cut handler. Positive tests never replace `_performCSG`. Only `WebGLRenderer`, Orbit/Transform controls, the WebGL guard, `ResizeObserver`, and animation frames are stubbed. Real THREE geometry/matrices, `three-bvh-csg`, product scene synchronization, history, and project codecs execute.

## 4. Exact inputs and analytic expectation

### 4.1 Submitted failing input (mm target / m tool)

These are the exact logical `SceneObject` records used by the fixture (its adapter maps them to product `BodyPart.params`); `size` is the full side length, not a half extent.

```json
[
  {
    "id": "manual", "name": "Manual 100 mm cube", "type": "box",
    "lengthUnit": "mm",
    "position": { "x": 50, "y": 0, "z": 0 },
    "size": { "x": 100, "y": 100, "z": 100 }
  },
  {
    "id": "imported-tool", "name": "Imported 20 mm tool", "type": "box",
    "lengthUnit": "m",
    "position": { "x": 0.09, "y": 0, "z": 0 },
    "size": { "x": 0.02, "y": 0.02, "z": 0.02 }
  }
]
```

In world millimetres, the target spans `[0,-50,-50]` to `[100,50,50]`; the tool spans `[80,-10,-10]` to `[100,10,10]`. It removes a `20 × 20 × 20 mm` notch at the target's `+X` face:

```text
Vtarget   = 100³ = 1,000,000 mm³
Vremoved  = 20³  =     8,000 mm³
Vresult   =            992,000 mm³
target-local removed centroid = (40, 0, 0) mm
target-local result centroid  = (0 - 8,000×40 / 992,000, 0, 0)
                              = (-10/31, 0, 0) mm
                              = (-0.3225806451612903, 0, 0) mm
world result centroid         = target placement + local centroid
                              = (49.67741935483871, 0, 0) mm
```

The outer AABB remains `100 × 100 × 100 mm`, but its **volume centroid is not** the bbox midpoint.

### 4.2 Additional controls

- **All-axis lifecycle target/tool:** same sizes and tags; target placement `(50,-30,20) mm`, tool placement `(0.09,-0.03,0.02) m`. Expected world bounds `[0,-80,-30]` to `[100,20,70] mm`, bbox centre `(50,-30,20) mm`, centroid `(49.67741935483871,-30,20) mm`, volume `992,000 mm³`.
- **Legacy negative operand:** `{id:"legacy", name:"Legacy cube", type:"box", position:{x:1,y:0,z:0}, size:{x:0.5,y:0.5,z:0.5}}` with **no `lengthUnit`**. Tested as tool and as target, at handler and direct-hook levels.
- **Unrelated sibling:** `lengthUnit:"m"`, placement `(-0.12,0.075,-0.035) m`, size `(0.03,0.04,0.05) m`. Expected bounds `[-135,55,-60]` to `[-105,95,-10] mm`, centroid `(-120,75,-35) mm`, volume `60,000 mm³`.
- **Symmetric positive pair:** metre target at `(0.05,-0.03,0.02) m`, size `0.1 m`; millimetre tool at `(90,-30,20) mm`, size `20 mm`. It must produce the same all-axis world solid, stored as `0.000992 m³` with extent `0.1 m` on the metre target.
- **Origin control:** target placement `(0,0,0) mm`, tool at `(0.04,0,0) m`. Part bounds stay `[-50,50]³ mm`, but a correct face-notch centroid is `(-0.3225806451612903,0,0) mm`, not `(0,0,0)`.
- **Meaningful negative controls:** a no-op (`1,000,000 mm³`) and a centred cavity (tool at `(0.05,0,0) m`) must both be rejected. A missing viewport hook must fail closed without changing rows or saved bytes.

## 5. Independent metrology and tolerance

Three expectations are cross-checked:

1. **Closed form:** box volumes and first moments above; no geometry library is needed for the expected numbers.
2. **Independently transformed mesh control:** a separate frame wrapper arms brush world matrices and evaluates the cut, then maps target-local vertices into world mm by direct scalar arithmetic (`vertex × unit + placement`). This wrapper shares the same MIT CSG kernel, so the closed-form calculation—not a second kernel—is the fully independent authority.
3. **Product measurements:** every vertex is transformed to world mm. AABB is the exact min/max over transformed vertices. Signed tetrahedra give `V_i = det(a,b,c)/6`, `C_i = (a+b+c)/4`, `V = |ΣV_i|`, and `C = Σ(V_i C_i)/ΣV_i`. Both stored-geometry→world and PR #49 production `buildDisplayMeshes` world measurements are asserted.

For every floating quantity, the fixture uses the following tolerances, fixed before the final three-tree comparison:

```text
|actual - expected| ≤ max(absTolerance, 1e-7 × |expected|)
```

- Bounds, size, bbox centre, and centroid: absolute `0.002 mm` (2 µm).
- World volume: absolute `0.05 mm³` (therefore `0.0992 mm³` at `992,000 mm³`).
- Symmetric authored checks: `1e-10 m³` and `2e-6 m` absolute floors.

These bounds accommodate Float32 vertex/display conversion without admitting the observed `0.322 mm` cut-location error or `50 mm` pose error. Logs contain full finite double values; report tables round only for layout.

For cross-encode part-table comparisons only, the fixture omits `customGeometryJson.uuid`: each codec call constructs a new `BufferGeometry`, whose random UUID changes even on two consecutive encodes without a click. Vertex/index bytes are unchanged. The exact rendered project string and exact `localStorage["szm_forge_project_v1"]` bytes are separately compared without normalization.

## 6. Expected versus measured

### 6.1 Primary Off-origin cut on PR #49

| Quantity | Expected | #49 unpatched, stored→world | #49 + patch, stored→world | #49 + patch, display world |
| --- | --- | --- | --- | --- |
| Min `[mm]` | `(0,-50,-50)` | `(-50,-50,-50)` | `(0,-50,-50)` | `(-0.000000745,-50.000000745,-50.000000745)` |
| Max `[mm]` | `(100,50,50)` | `(50.000000745,50,50)` | `(100,50,50)` | `(100.000000745,50.000000745,50.000000745)` |
| Bbox centre `[mm]` | `(50,0,0)` | `(0.000000373,0,0)` | `(50,0,0)` | `(50,0,0)` |
| Volume centroid `[mm]` | `(49.67741935483871,0,0)` | `(0.000000376,0,0)` | `(49.67741935483868,0,0)` | `(49.67741936059527,~0,~0)` |
| Volume `[mm³]` | `992,000` | `992,000.0074505811` | `992,000.0000000006` | `992,000.0444948677` |

Unpatched production display agrees with the wrong stored→world pose: bbox centre `(-0.000000373,0,0) mm`, centroid `(-0.000000385,~0,~0) mm`, volume `992,000.0526905076 mm³`. The meaningful failure is:

```text
submitted off-origin cut stored->world min.x [mm]:
measured=-50, expected=0, tolerance=0.002
```

After the patch, the largest display-bound coordinate error is `7.45e-7 mm`; centroid x error is `5.76e-9 mm`; volume error is `0.044494868 mm³`. All are within their stated tolerances.

### 6.2 All-axis lifecycle: before → valid cut → failed cut → undo → reopen

Measurements below are production display-world values on #49; stored→world values were asserted independently as well.

| Stage | Expected | #49 unpatched | #49 + patch |
| --- | --- | --- | --- |
| Before | bounds `[0,-80,-30]..[100,20,70] mm`; centroid `(50,-30,20) mm`; `1,000,000 mm³` | bounds `[-0.000000745,-80.000000745,-30.000000745]..[100.000000745,20.000000745,70.000000745]`; centroid `(50,-30,20)`; `1,000,000.0447034842 mm³` — **PASS** | same within Float32 tolerance — **PASS** |
| After valid cut | bounds `[0,-80,-30]..[100,20,70] mm`; centroid `(49.67741935483871,-30,20) mm`; `992,000 mm³` | bounds approximately `[-50,-50,-50]..[50,50,50] mm`; centroid `(-0.000000385,-0.000001609,0.000000447) mm`; `992,000.0340640553 mm³` — **FAIL pose** | expected bounds within `7.45e-7 mm`; centroid `(49.67741936059529,-30,20) mm`; `992,000.0444948679 mm³` — **PASS** |
| After failed legacy cut | named refusal; hook calls `0`; exact geometry/rows/project/storage unchanged | same wrong geometry; alert names `Legacy cube`; calls `0`; all byte checks `true` — **PASS refusal** | same correct geometry; alert names `Legacy cube`; calls `0`; all byte checks `true` — **PASS** |
| Undo | exactly **1** click restores all four original rows and initial pose | `1` click; initial bounds/centroid/volume restored; canonical part table identical — **PASS** | `1` click; identical restoration — **PASS** |
| Save/reopen after undo | initial pose and IDs survive; legacy stays untagged; no warnings | IDs `manual, imported-tool, legacy, sibling`; initial pose; `legacyUnit=null`; warnings `[]` — **PASS** | same — **PASS** |

### 6.3 Cut → save/reopen and sibling invariance

- **Unpatched #49:** before save, localStorage reopen, and strict portable-file reopen all retain the identical wrong stored→world result (`min.x=-50 mm`, centroid `x≈0`, `992,000.0074505811 mm³`). Persistence is faithful; it does not cause or repair the displacement.
- **Patched #49:** before save and both reopen paths retain `[0,-50,-50]..[100,50,50] mm`, centroid `(49.67741935483868,0,0) mm`, and `992,000.0000000006 mm³` in stored coordinates. Rebuilt production display meshes also pass after each reopen. No geometry was dropped and no warning was emitted.
- **Sibling:** its object identity is unchanged by the handler, and its world bounds/centroid remain `[-135,55,-60]..[-105,95,-10] mm` and `(-120,75,-35) mm` through cut, refusal, undo, and both reopen paths. Measured display/stored volume is `59,999.998211860664 mm³` versus `60,000 mm³` (error `0.001788 mm³`, within `0.05 mm³`). The patch does **not** move a sibling.

### 6.4 Symmetric and origin cases on #49

- **Metre target / millimetre tool, patched:** stored position remains `(0.05,-0.03,0.02) m`; volume `0.0009920000444948681 m³` versus `0.000992 m³`; x extent `0.10000000149011612 m`; local centroid `(-0.00032258063940472745,~0,~0) m`; world result matches the all-axis control. Unpatched volume is also approximately correct, but local centroid is `(-0.050000000385,0.029999998391,-0.019999999553) m` and world pose collapses to the origin.
- **Origin target:** unpatched bounds and volume look correct, but centroid x is `0 mm` instead of `-0.3225806451612903 mm`—direct proof of the centred-cavity defect even when the target itself does not move. Patched stored centroid x is `-0.3225806451612902 mm`; display centroid x is `-0.3225806394047276 mm`.

### 6.5 PR #48 comparison product

| Check | Expected | Measured at `86967f4…` |
| --- | --- | --- |
| Submitted mm/m and origin cuts | non-empty `992,000 mm³` solid at controlled pose | `empty=true`, `0` triangles, `0 mm³`, bounds/centroid non-finite |
| All-axis valid cut | `992,000 mm³` at expected pose | empty solid |
| Following untagged cut | refusal, no hook call/history/write | no alert/exception; hook called once; rows and project changed; legacy operation committed (prior saved storage itself stayed untouched) |
| Undo/reopen recovery | one undo to initial pose | **2** undos recover initial pose because the invalid legacy operation added history; subsequent save/reopen restores all four original rows without warnings |
| Cut save/reopen | custom cut survives | local reopen warns `Geometry of "Manual 100 mm cube" could not be restored; primitive shape was kept.` and returns the `1,000,000.0000000001 mm³` primitive; strict portable reopen throws the same diagnostic |
| Missing viewport hook | visible refusal and unchanged rows/storage | no alert is shown; source performs no row write and only clears boolean mode. The test stops at the missing alert before its later byte assertions — **FAIL user-visible fail-closed behavior** |
| `viewportUnits` display cross-check | run where module exists | **Unavailable:** module absent on #48; logged explicitly, not counted as a pass |

#48 also emitted React's `Cannot update a component (ComponentDesignView) while rendering a different component (Harness)` warning during the empty-cut lifecycle. Source inspection traced this to #48's own `handleSetObjects`: its `setObjects` updater calls `setHistory` and `setHistoryIndex`; the fixture does not call a state setter while rendering. This warning did not occur on either #49 tree.

Thus the submitted statement “position error on both #48 and #49” needs qualification: #48 contains the inverse-transform block, but its actual box CSG path returns an empty mesh before a meaningful post-cut pose can be measured.

## 7. Root cause and patch assessment

### Defect A · brushes evaluate at identity transforms

At #49 lines 997–1001, the hook copies `mesh.matrixWorld` only into `brush.matrix`. In locked `three-bvh-csg@0.0.18`:

- `Evaluator.evaluate()` prepares geometry but does not call `updateMatrixWorld()` (`Evaluator.js` 77–108).
- CSG composes `b.matrixWorld⁻¹ × a.matrixWorld` (`operations/operations.js` 94–97 and 427–430).
- A new `Brush.matrixWorld` is identity. Copying `.matrix` alone therefore supplies identity transforms to evaluation.

Because #49 bakes physical size into centred geometries, both boxes are evaluated at the same local origin. The tool makes a centred void rather than the world-space `+X` notch.

### Defect B · target inverse is applied twice

`Evaluator.js` 143–146 constructs output geometry in brush A's local frame and copies A's world matrix to the result brush. The shipped hook nevertheless calls `displayToLocal()` (`targetMesh.matrixWorld⁻¹`) and then stores the unchanged target placement. The placement is subtracted in storage and added again for display, moving the part by `-placement` in world space.

### Evaluated diff

The submitted patch adds `armBrush()` (`matrixAutoUpdate=false`, copies both `matrix` and `matrixWorld`) for `_performCSG` operands and returns the already-target-local CSG geometry with only unit re-authoring:

```diff
-      const brush1 = new Brush(targetMesh.geometry, targetMesh.material as THREE.Material);
-      brush1.matrix.copy(targetMesh.matrixWorld);
-      const brush2 = new Brush(toolMesh.geometry, toolMesh.material as THREE.Material);
-      brush2.matrix.copy(toolMesh.matrixWorld);
+      const brush1 = armBrush(targetMesh);
+      const brush2 = armBrush(toolMesh);
...
-      const finalGeo = displayToLocal(result.geometry.clone(), targetMesh);
-      return toAuthoredGeometry(finalGeo, targetObj);
+      return toAuthoredGeometry(result.geometry.clone(), targetObj);
```

`git apply --check` and `git apply` both exited `0`; `git diff --check` exited `0`. **For the tested #49 `_performCSG` subtraction path, the patch is effective and safe for the tested sibling/history/persistence contracts.**

This does not accept #48 or the whole boolean feature. In particular, patched `_performSnip` lines 1022–1023 still construct `brush1` and copy only `.matrix`; only `brush2` uses `armBrush`. The submitted report's claim that both edits were applied to snip is not borne out by the patch. No snip pass is claimed, and no unreviewed downstream repair was started here.

## 8. Commands and exit codes

### 8.1 Authorization, setup, and original checkpoint

```sh
cd /home/user/szm_forge
git fetch origin main
python3 -B scripts/plan.py --prompt 1.009
python3 scripts/forge_dev.py doctor

git fetch origin refs/pull/48/head:refs/remotes/origin/pr/48 \
  refs/pull/49/head:refs/remotes/origin/pr/49
git fetch origin 623bcdab886fb9c4bca51a7e27788ce8b2955ded
mkdir -p /tmp/szm-forge-1.009-submitted
git archive 623bcdab886fb9c4bca51a7e27788ce8b2955ded \
  agent_plans/75-day-plan/evidence/P09 | \
  tar -x -C /tmp/szm-forge-1.009-submitted --strip-components=4

git worktree add --detach --no-checkout /tmp/szm-forge-1.009-pr49 90cefe8c4efdf56005e0a13f707a79502b4985d6
git -C /tmp/szm-forge-1.009-pr49 sparse-checkout init --cone
git -C /tmp/szm-forge-1.009-pr49 sparse-checkout set 'new ui' 'data/knowledge'
git -C /tmp/szm-forge-1.009-pr49 checkout

cd '/tmp/szm-forge-1.009-pr49/new ui'
PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 \
  npm ci --no-audit --no-fund
mkdir -p src/offline/p09-submitted
cp /tmp/szm-forge-1.009-submitted/{boolean.test.tsx,reference-model.ts} src/offline/p09-submitted/
npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
  src/offline/p09-submitted/boolean.test.tsx
```

The #48 worktree was created identically at `86967f4b900bfefca1635a841a4810d6dd13e23f` and reused the identical installed lockfile dependencies. Fetch/plan/doctor/setup/install exits were `0`; original fixture exits are in §3.

### 8.2 Returned fixture and patch verification

The following are the exact test/build invocations (only log redirection and ANSI stripping are omitted):

```sh
# Unpatched PR #49
mkdir -p '/tmp/szm-forge-1.009-pr49/new ui/src/offline/p09'
cp /home/user/szm_forge/handoff/1.009/boolean.test.ts \
  '/tmp/szm-forge-1.009-pr49/new ui/src/offline/p09/boolean.test.ts'
cd '/tmp/szm-forge-1.009-pr49/new ui'
npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
  --testTimeout=30000 src/offline/p09/boolean.test.ts

# Disposable patched PR #49 (created with the same sparse-worktree steps at the pinned OID)
cd /tmp/szm-forge-1.009-pr49-patched
git apply --check /tmp/szm-forge-1.009-submitted/proposal.patch
git apply /tmp/szm-forge-1.009-submitted/proposal.patch
git diff --check
mkdir -p 'new ui/src/offline/p09'
cp /home/user/szm_forge/handoff/1.009/boolean.test.ts 'new ui/src/offline/p09/boolean.test.ts'
cd 'new ui'
npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
  --testTimeout=30000 src/offline/p09/boolean.test.ts
npx tsc --noEmit
npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
  --testTimeout=30000 src/offline/p09/boolean.test.ts \
  src/offline/viewportUnits.test.ts src/offline/projectPersistence.test.ts \
  src/components/BodyDesign/ComponentDesignView.units.test.tsx
npm test
npm run build

# Comparison PR #48
mkdir -p '/tmp/szm-forge-1.009-pr48/new ui/src/offline/p09'
cp /home/user/szm_forge/handoff/1.009/boolean.test.ts \
  '/tmp/szm-forge-1.009-pr48/new ui/src/offline/p09/boolean.test.ts'
cd '/tmp/szm-forge-1.009-pr48/new ui'
npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
  --testTimeout=30000 src/offline/p09/boolean.test.ts
```

| Command / tree | Exit | Result |
| --- | ---: | --- |
| Returned fixture, #49 `90cefe8…` | **1** | **7 passed / 5 failed**, 3.18 s; all five are real pose or cut-centroid checks |
| Returned fixture, #49 + `proposal.patch` | **0** | **12 passed / 12**, 3.03 s |
| Returned fixture, #48 `86967f4…` | **1** | **3 passed / 9 failed**, 42.89 s; empty-CSG/refusal/persistence/fail-closed failures |
| Patched `npx tsc --noEmit` | **0** | clean |
| Patched four-file scoped suite | **0** | **4 files / 57 tests passed**, 6.74 s |
| Patched `npm test` | **0** | **25 files / 185 tests passed**, 24.13 s |
| Patched `npm run build` | **0** | 2,631 modules, 16.04 s; `dist/index.html` 12,410.07 kB (gzip 4,715.15 kB) |

The build retained pre-existing warnings for unresolved runtime `/grid-pattern.svg` and browser-externalized Node `path`/`crypto` imports from `occt-import-js`; they did not fail the build and are outside 1.009. Vitest also emits `THREE.WARNING: Multiple instances of Three.js being imported.` The longer `--testTimeout=30000` is needed only because #48's real `64³`-subdivided unit-box CSG exceeds Vitest's default 5 s test timeout.

## 9. Unavailable checks, limits, and next owner

- **Not run — real browser/WebGL/E2E:** no browser binary/cache was available and browser downloads were skipped. jsdom executed the real hook, handler, CSG, and codecs with rendering stubs, not GPU rendering or pointer interaction. Before 2.001 feature acceptance, an independent reviewer should replay the primary input in Chromium on the integrated candidate, perform the actual select/cut/undo/save/reopen workflow, and measure scene world geometry in that browser.
- **Not certified:** `_performSnip` (target brush still unarmed); union/intersection; rotated or hierarchical operands; cylinders/bent/deformed/open/degenerate meshes; negative scale; CAD B-rep/STEP/USD/native-document exchange. This check covers tagged/untagged axis-aligned box subtraction only.
- **Not run:** native CMake/CTest (`cmake` and `ctest` unavailable; no native path changed), packaged desktop/AppImage smoke, physical metrology, or engineering signoff.
- **PR #48:** remains a failing comparison product. The #49 patch was not claimed or tested as a #48 repair because #48 uses a different unit-box/mesh-scale storage convention and lacks the #49 unit boundary/gate.
- **Set gate:** 1.009 does not unlock or start 2.001. The release owner and an independent reviewer must review this return with the rest of Set 1 and test the actual integrated SHA.

**Next safe action:** hand `boolean.test.ts` and the evaluated patch evidence to the release integrator / 2.001 owner for an independent browser replay on the integrated candidate; route the incomplete `_performSnip` change back to the viewport/boolean owner as a separate reviewed diff and test. No cloud jobs, quota use, owner-record edits, self-acceptance, or downstream implementation were performed.
