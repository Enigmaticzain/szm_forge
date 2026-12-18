# 10.007 · Connect tree selection to live assembly results — handoff evidence

**Owner** Desktop state engineer · **Set** 10 · **Job** 10.007 · **Defect** F25 (plus 7.001 invalidation semantics)
**Working branch** `arena/0122b0e6-szm-forge`
**Base commit** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (main, "Publish the engineering review, Set 10 repairs and verified machine lifecycle plan (#86)")
**Head commit** branch head of `arena/0122b0e6-szm-forge` (exact SHA recorded in the PR)
**Inputs verified** 6.002 = [#79](https://github.com/Enigmaticzain/szm_forge/pull/79) `20f9a07a9f7e6b5b9074b3983d10f84d7ffddbbf` (fetched, report + diff read, ported) · 7.001 = [#80](https://github.com/Enigmaticzain/szm_forge/pull/80) `c0249c22b60f6b292aba4c67010310bb50fcb498` (fetched, report + `cad_service/documents.py`/`main.py` read; its dependency-invalidation semantics mirrored client-side; its derived-result endpoints are NOT in this base — recorded below).

> This document is evidence only. It does not update `record.json` or any review entry. **No self-approval is claimed.**

---

## 1. Base decision and the Set 9 handoff gap

The brief says to start from "the owner's single Set 9 handoff" and to reproduce the closest working path on the issued SHA. Verified facts on 18 December 2026:

- `git diff 1210168c9 1f637b3bc -- 'new ui/src' 'cad_service'` is **empty** — the issued base's product tree is identical to the Sets 2–5 review control tree. The record (`agent_plans/record.json`) still names `999b7a9db…` (Set 2) as the product.
- No combined Set 9 product commit exists on `origin` (PR #87 `9.001` is still OPEN; no integrator handoff SHA is recorded). Per the plan ("If an unrelated prerequisite is absent, identify that gap before building on it. No worker waits for a same-set output."), **the gap is recorded here and the work proceeds on the issued SHA** `1f637b3bc` per brief step 1.

## 2. Outcome delivered

Tree selection and live assembly results are connected, exactly as the outcome requires:

1. **Revision-matched bounds and BOM data feed the inspector.** `inspect()` serves `report.live` only when an accepted `POST /cad/assembly-report` response matches the current assembly revision. The block carries the service's per-item bounds (`bbox_size_mm`), world `center_of_mass_mm`, mass, density and the matched BOM row.
2. **Service-state transitions come from real requests.** `idle → pending → available | unavailable | failed` is driven exclusively by request outcomes (success / network failure / rejected or malformed response). 6.002's simulated `setCadServiceStatus` toggle is **rejected** and removed; the UI's DISCONNECT button runs the real discard path (epoch guard).
3. **Estimates are distinctly labeled.** Every report carries `valueSources: { local, world, mass, bom: 'estimate' | 'service' }`; the panel headings read "· ESTIMATE" and "LIVE (SERVICE) · REVISION-MATCHED". World bounds stay `estimate` on this base because the endpoint's world aggregation is F05-broken (see §7).
4. **Pending responses are discarded after edits or disconnects; only recomputed values become current.** Every authored edit bumps `assemblyRevision` synchronously (wrapped `setBodyParts`/`setBodyJoints` + member mutators + open/new project) and drops accepted values (7.001 semantics: a changed input invalidates dependent results). `disconnectAssemblyService` bumps `disconnectEpoch`. Every response is validated against the `(revision, epoch)` captured at issue: late values after edits or across disconnect/reconnect are dropped silently and can never become current.
5. **Selection resolves by occurrence ID in both directions.** `useTreeSelectionLink` (used by `ModernApp`, passed to `ProjectHierarchy` as `setSelectedNode`): tree/viewport node id → inspected occurrence; `selectOccurrence(id)` → mirrored back to the tree leaf. A non-occurrence tree node clears the inspector **without hijacking the tree selection** (the #79 forcing revert is rejected — F25 requires navigation to survive).

## 3. Scope (exclusive paths) and preserved behavior

| File | Change |
|---|---|
| `new ui/src/store/ProjectContext.tsx` | Inspector domain (occurrence model, estimate resolvers, live wire types, request builder, response parser), revision/epoch invalidation pipeline, `refreshAssemblyReport`/`disconnectAssemblyService`, `useTreeSelectionLink`. |
| `new ui/src/components/ProjectHierarchy.tsx` | "Assembly occurrences" group; leaf `id` = `occurrenceId`; warning dot flags the offline AABB overlap **estimate**. |
| `new ui/src/ModernApp.tsx` | `AssemblyInspector` panel (estimate + live blocks, service chip, REFRESH/DISCONNECT) and the selection-link wiring. |
| `new ui/src/store/ProjectContext.inspection.test.tsx` | NEW reserved tests (contract-faithful fetch double + prove + visible live probe). |

No files outside scope were touched; **no registration diff is required** (`ProjectProvider` and `main.tsx` are unchanged — the context value grew additively; existing consumers compile unchanged).

Preserved per the integration line (verified in the diff — the only removed lines are one import and one `setSelectedNode` wiring line): the combined File action (`PROJECT AND COMPONENT FILES` dialog, `openProject`/`saveProject`/import drop-zone), build identity (`getEngineInfo` / `OFFLINE_ENGINE_NAME` + `OFFLINE_ENGINE_VERSION` path), unit tags (all inspector dimensions print explicit `mm`/`kg`/`m³` tags), and history (TimelineBar and session events untouched).

## 4. Before and after evidence

**Before (base `1f637b3bc`)** — the working path is absent (missing behavior, saved before editing):

```sh
git grep -c "occurrence\|inspect\|assemblyLive\|AssemblyInspector" 1f637b3bc -- \
  "new ui/src/ModernApp.tsx" "new ui/src/store/ProjectContext.tsx" "new ui/src/components/ProjectHierarchy.tsx"
# 0 matches — no occurrence model, no inspector, no live request path.
```

**After** — reproduction command (product root, project environment):

```sh
cd "new ui"
node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/store/ProjectContext.inspection.test.tsx
# → 12 tests · 11 passed · 1 skipped (live probe, visibly skipped)
# With the real service (see §6): SZM_CAD_SERVICE_URL=http://127.0.0.1:8123 …
# → 12 tests · 12 passed · 0 skipped
```

Combined replay including the existing surrounding suite and the normal user action (tree click → inspector, File save/open — both exercised inside the reserved tests through the real `useTreeSelectionLink` hook and `exportProjectFile`/`openProjectFile`):

```sh
cd "new ui"
node_modules/.bin/tsc --noEmit                       # clean
node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism \
  src/store/ProjectContext.inspection.test.tsx src/store/ProjectContext.persistence.test.tsx
# → 2 files · 19 tests · 18 passed · 1 skipped
node_modules/.bin/vitest run                          # full regression sweep
# → 23 files · 152 tests · 151 passed · 1 skipped · 0 failed
```

**Test counts including skips:** reserved standalone 12 (11 pass / 1 skip); reserved + surrounding 19 (18 pass / 1 skip); full UI suite 152 (151 pass / 1 skip). The single skip is the live-service probe without `SZM_CAD_SERVICE_URL` — a visible, counted skip naming the unavailable dependency, never a silent one.

## 5. Prove — actual values (the exact scenario in the brief)

Fixture: two rotated members via the normal user actions (add member → edit placement): `member:0` "beam-1" 400 × 20 × 50 mm, rotY 30°, x = −0.25 m; `member:1` "beam-2" 300 × 20 × 50 mm, rotY 60°, x = +0.35 m; both `MAT-STEEL-STRUCT` (7850 kg/m³ from `@kb/materials.json`). **Only** the second rotated occurrence is chosen (`handleSelectNode('member:1')`).

| Check | Expected | Actual (fake + real service) |
|---|---|---|
| ID | `member:1` ↔ response item `index 1`, label `beam-2` | ✔ equal |
| Material | 7850 kg/m³ | `density_kg_m3: 7850.0` ✔ |
| Mass | 300·20·50 mm³ · 7850 kg/m³ = 2.355 kg | `mass_kg: 2.355` ✔ (fake rounds like the endpoint: 4 dp) |
| World extents ↔ live response | live COM (mm) = world AABB centre; `bbox_size_mm` = local size | COM `[350, 0, 0]` mm vs estimate centre (0.35, 0, 0) m ✔ (1e-6); bbox `[300, 20, 50]` ✔ |
| World extents, independent rotation math (60° about Y, translate ∘ Rz ∘ Ry ∘ Rx) | min (0.2533493649053890, −0.01, −0.1424038105676658), max (0.4466506350946110, 0.01, 0.1424038105676658) m | matched to 1e-9 (`toBeCloseTo(…, 9)`) ✔ |
| BOM row | `beam-2`, qty 1, unit = total = 2.355 kg | ✔ reconciled (`valueSources.bom === 'service'`) |
| Kill → move → restart → stale delivery | pending pre-move response delivered late is discarded; status stays `unavailable`; selection survives | ✔ `inspect().live === null`, `selectedOccurrenceId === 'member:1'`, tree node `member:1`, occurrences intact |
| Only recomputed values become current | new request after the move: COM `[550, 0, 0]` mm (x = 0.55 m), `live.revision === assemblyRevision` | ✔ |

Failing controls (must not corrupt prior work): network failure → `unavailable`; HTTP 422 → `failed`; malformed JSON shape → `failed` with estimates and selection intact; `inspect({occurrenceId, revision: 9999})` → `null` (rejected input); unknown occurrence id → `null`; pending response delivered after an edit (no disconnect) → discarded. All asserted in the reserved file.

## 6. Live probe against the real endpoint

The endpoint was traced on this base before any client code: `POST /cad/assembly-report` → `assembly_report(req: AssemblyReportRequest)` (`cad_service/main.py:702-781`); request `AssemblySpec{kind:'assembly', items:[AssemblyItem{label, spec, x,y,z mm, rx,ry,rz deg}]}` + `item_densities[{index, density_kg_m3}]`; response `{status, items[{index,label,volume_mm3,density_kg_m3,mass_kg,center_of_mass_mm,bbox_size_mm,triangles}], bom[…], system[…], total[…], note}`. Browser path `POST /api/cad/assembly-report` (node proxy strips `/api`, `webui/backend/server.js:2637`; vite dev proxy `/api` → :8000). The client requests `VITE_CAD_SERVICE_URL + /cad/assembly-report` when set, else the `/api/cad/…` convention.

Real service run (dependency note: the system Python is PEP-668 managed, so a venv was used; `fastapi`, `pydantic 2.14.4`, `uvicorn`, `trimesh`, `numpy`, `shapely`, `manifold3d`):

```sh
/tmp/szm-venv/bin/python -m uvicorn cad_service.main:app --host 127.0.0.1 --port 8123
curl -s -X POST http://127.0.0.1:8123/cad/assembly-report -d '{"spec":{"kind":"assembly","items":[{"label":"beam-2","spec":{"kind":"box","length":300,"width":20,"height":50},"x":350,"y":0,"z":0,"rx":0,"ry":60,"rz":0}]},"item_densities":[{"index":0,"density_kg_m3":7850}]}'
# → volume_mm3 300000.0 · mass_kg 2.355 · center_of_mass_mm [350,0,0] · bbox_size_mm [300,20,50]
#   system.bbox_min_mm [-150,-10,-25]  ← F05 reproduced live: untransformed local bounds
SZM_CAD_SERVICE_URL=http://127.0.0.1:8123 node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism \
  src/store/ProjectContext.inspection.test.tsx
# → 12/12 passed, including the live probe (ID, material, mass, world extents, BOM row)
```

The fetch double in the reserved file mirrors `assembly_report`'s aggregation exactly — including the F05 behaviour and the `translate ∘ Rz ∘ Ry ∘ Rx` COM transform — and the real-service run proves the double and the endpoint agree.

## 7. Source decision, skill action and reuse

**Skill** `szm-feature-reconstruction` + `refactor-safely`: traced production callers first (`ModernApp → useProject/ForgeStore.selectedNode → ProjectHierarchy → PropertyInspector`; webui `CadWorkbench` report calls), characterized the base behavior (§4 "before"), ported #79 **by function** on the issued SHA (never from the PR alone: `20f9a07a9` was compared against the base tree first and the previous contract replayed as regression tests), and kept the working paths (File action, persistence, solver) untouched. Full ledger in [REUSE.md](REUSE.md).

Notable decisions:

- **Three.js `Object3D.updateWorldMatrix(updateParents, …)`** (pinned, MIT) is the world-pose authority. Euler order `'ZYX'` was chosen after reading the pinned `codes/three.js-dev/src/math/Matrix4.js`: its `'ZYX'` branch composes `Rz·Ry·Rx`, exactly matching `_item_placement` in `cad_service/main.py` — so service COM values and Three.js AABBs share one pose by construction. The pinned `Raycaster.setFromCamera` was inspected but is **not needed** for this job (no picking in scope) — named here as a rejected pin.
- **Degrees** are the canonical rotation unit (`placement.rotationDeg`), matching the traced wire contract (`AssemblyItem.rx/ry/rz` are degrees). The authored `StructuralMember.rotY` has no pinned unit in this tree (no production writer sets it non-zero); it is mapped to `ry` degrees. #79's implicit radians reading is rejected in favor of the service contract. Documented in code and here.
- **FreeCAD `PropertyLinkSub` semantics** (LGPL-2.1, design evidence only — no code copied) remain the model for the ported `definitionId + instanceIndex → occurrenceId` mapping, as in 6.002's REUSE note.
- **7.001 (#80) semantics**: "a changed input invalidates dependent results" and stale publications are rejected (its service answers 409 on stale publish). Mirrored client-side by the revision/epoch guards. Its `derived/recompute` endpoints do not exist on this base — the client therefore targets the assembly-report route that does.

## 8. Remaining defects and limits (open — no approval implied)

- **F05 (owner: shared CAD route / bounds writers, 10.001–10.006)** — `POST /cad/assembly-report` reports untransformed bounds (`bbox_size_mm` per item and `system` bbox; reproduced live above). Until it is repaired, the inspector feeds the service's bounds block as-is and keeps world extents distinctly labeled **estimate**. Mass/COM/ID/material reconciliation is unaffected (COM is transformed correctly).
- **F25 remains open for review** — this return supplies the evidence; closing requires the independent reviewer's repeat of §5 on the combined SHA from clean state. Never self-approved.
- Cylinder/rod live mapping caveat: the service builds Z-axis cylinders (`trimesh.creation.cylinder`) while the occurrence frame keeps height on Y; radius/height/mass/COM reconcile, but the live cylinder `bbox_size_mm` axis order follows the service convention. Body `custom` geometry is estimate-only (never sent, never fabricated).
- The clash matrix route (`/cad/assembly-clash`) is not wired (10.013 owns contact); the tree warning dot is the offline AABB overlap **estimate** only.
- The un-flushed-render window: `refreshAssemblyReport` guards stale closures by occurrence-identity (see code comment). React's render model keeps application callers on the latest callback; the reserved tests exercise the guard.
- `ProjectContext.inspection.test.tsx` exercises the hook in an isolated overlay (per the brief); a Playwright walk of the rendered panel is a release check outside this job's scope.

## 9. Exact integration steps for the reviewer / integrator

1. Combine on top of the Set 10 base. Changed paths are exactly the four scoped files (§3). No other file registers anything; no replay command is needed for shared files.
2. `cd "new ui" && npm ci && node_modules/.bin/tsc --noEmit` (clean on this SHA).
3. Run the reserved replay (§4), then the surrounding suite, then the full sweep. Expected: 12 (11/1 skip), 19 (18/1), 152 (151/1), zero failures.
4. Optional live probe: launch `uvicorn cad_service.main:app` (any port) and re-run the reserved file with `SZM_CAD_SERVICE_URL=http://127.0.0.1:<port>` — expect 12/12 with the live probe executing. Without the env var the probe is a **visible skip**.
5. To repeat the prove by hand in the UI: add two members in KIT, edit placements (rotate both), click the second "Assembly occurrences" leaf, compare the LIVE block to the ESTIMATE blocks, press DISCONNECT, move the part, press REFRESH — stale values never reappear; only recomputed values are shown.
