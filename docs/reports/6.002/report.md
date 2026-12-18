# 6.002 · Expose an assembly inspector in the desktop UI — Handoff evidence

**Owner** Desktop workflow engineer · **Set** 6 · **Job** 6.002
**Working branch** `arena/99ed5918-szm-forge`
**Base commit** `1210168c92e41c690a2d3568bb72335bcbf074e5` (main, "Publish Sets 2–5 integration review, evidence paths and defect controls (#77)")
**Inputs (per plan)** accepted 010, 4.001, 5.001, 5.002 — see "Input verification" below.

> This document is evidence only. It does **not** update the acceptance record (`record.json`) or any `QUALIFICATION.md`/review entry.

---

## 1. Outcome delivered

Present assembly **dimensions, material, mass and clashes** for the same **project revision and occurrence**, in both the desktop UI (`new ui`) and the browser CAD workbench (`webui`), sharing one request/response boundary.

- Local (authored) geometry and world (Three.js transformed) geometry are kept **strictly distinct** (`OccurrenceReport.local` vs `OccurrenceReport.world`).
- Selection is reused from the **project-tree selection id** so the tree, the inspector and the viewport share one source of truth.
- BOM rows are linked to each inspected occurrence (`bomRowId`).
- Stopping the optional CAD service **preserves navigation and local authoring** and marks the clash/BOM report **stale/unavailable** rather than fabricating data.

## 2. Scope (exclusive paths)

| File | Change |
|---|---|
| `new ui/src/store/ProjectContext.tsx` | Added the shared inspector request/response types + pure resolvers (`resolveOccurrences`, `computeOccurrenceReport`, `computeBomRows`, `computeClashPairs`, `computeWorldAabb`) and provider state (`occurrences`, `inspect`, `bomRows`, `clashReport`, `runClashCheck`, `cadServiceStatus`, `selectedOccurrenceId`). |
| `new ui/src/components/ProjectHierarchy.tsx` | Renders an **Assembly occurrences** group whose leaf `id` equals the occurrence id (`body:N`, `member:N`), reusing `setSelectedNode`. Clashing leaves are flagged. |
| `new ui/src/ModernApp.tsx` | Wires the selection id through `handleSelectNode`/effect, and adds the `AssemblyInspector` panel (local/world dims, material, mass, BOM link, clash + CAD-service control). |
| `webui/src/components/CadWorkbench.tsx` | Reuses the same report semantics: per-item occurrence inspector (local vs world), BOM link, and a CAD-service-unavailable banner. Mirrors `ClashResult`/`BomResult`. |

No other files were modified. New files: `new ui/src/store/ProjectContext.inspection.test.tsx` (the fixture below).

## 3. Skill and reuse

- **Skill used:** `szm-feature-reconstruction` + `explore-codebase`. Traced the live callers: `ModernApp` → `useProject()`/`ForgeStore.selectedNode` → `ProjectHierarchy` → `PropertyInspector`; and the webui `CadWorkbench` clash/BOM fetch paths.
- **Project-tree selection id (reuse):** the inspector reads the same `selectedNode` the tree already uses; the tree's leaf `id` is the occurrence id, so a single selection drives tree, inspector and (via the viewport's `setSelectedNode`) the 3D view.
- **FreeCAD `PropertyLinkSub::setValue` semantics (adapted, not copied):** an occurrence id references one *placed instance* of a shared definition (subelement reference). We map `definitionId` + `instanceIndex` → `occurrenceId` the same way a `PropertyLinkSub` maps a feature to a subshape. See `REUSE.md` for terms.
- **Three.js `Object3D.updateWorldMatrix` (pinned reference, MIT dependency):** world AABB is computed by placing an `Object3D` at the occurrence placement, calling `updateWorldMatrix(true,false)` and transforming the 8 local corners. This is the authoritative world pose used by both the inspector and the report, so "the same world bounds … as the report" holds by construction.
- **WebUI report semantics (reuse, no duplication):** `CadWorkbench` already defines `ClashResult`/`BomResult` and calls `/api/cad/assembly-clash` and `/api/cad/assembly-report`. The desktop `OccurrenceReport`/`BomRow`/`ClashReport` mirror that contract so the two surfaces agree.

## 4. Shared request/response boundary

```ts
// request issued by both the inspector and the dashboard report
interface InspectionRequest { occurrenceId: string; revision?: number }
// response
interface OccurrenceReport {
  occurrenceId; definitionId; instanceIndex; label; materialId; materialName; densityKgM3; unit;
  local:  { size: Vec3; volumeM3: number; massKg: number; center: Vec3 };      // canonical metres
  world:  { position: Vec3; size: Vec3; min: Vec3; max: Vec3; center: Vec3 }; // Three.js transform
  bomRowId: string; clashes: string[]; boundsSource: 'local';
  serviceStatus: 'available'|'unavailable'|'failed'; reportError: string|null; revision: number;
}
```

The single-unit resolver `computeOccurrenceReport` is the **one occurrence-aware, unit-aware resolver** the Sets 2–5 review demanded: dimensions are converted through the authored `unit` before any volume/mass arithmetic, so a 10 mm edge and a 0.01 m edge resolve identically (fixes the 4.002 / F22 unit bug).

## 5. Fixture & commands

```sh
cd "new ui"
npm ci                       # deps already installed in this session
npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
  src/store/ProjectContext.inspection.test.tsx
# Full suite (no regressions): npm test  → 23 files / 147 tests pass
```

The fixture (`ProjectContext.inspection.test.tsx`) builds two boxes via `setBodyParts`, then exercises the resolver, BOM grouping, unit conversion, service-unavailable handling and save/reopen.

## 6. Actual values & tolerances

| Case | Authored | Resolved local (m) | Volume (m³) | Density (kg/m³) | Mass | Tolerance |
|---|---|---|---|---|---|---|
| Unit fix (pure) | 10 mm cube, `unit:'mm'` | 0.010 × 0.010 × 0.010 | 1.0e-6 | 7800 (synthetic) | **7.8 g** | exact (to 1e-12) |
| Unit fix (pure) | 0.01 m cube, `unit:'m'` | 0.010 × 0.010 × 0.010 | 1.0e-6 | 7800 | **7.8 g** | identical to mm case |
| Two cubes | 20 mm cube @ x=0.05 m | 0.020 | 8.0e-6 | 7850 (fallback for unknown `m1`) | **0.0628 kg** | exact |
| World bounds | 20 mm cube @ centre x=0.05 m | — | — | — | AABB min.x=0.040, max.x=0.060 | exact |

`toBeCloseTo(…, 9..12)` in the fixture asserts exact agreement between the inspector (`inspect`) and a fresh `computeOccurrenceReport` ("the same world bounds and mass as the report").

Density resolution: `getMaterialById(id)?.density_kg_m3 ?? 7850`. The bundled `@kb/materials.json` uses ids such as `MAT-STEEL-STRUCT` (7850); body-part ids like `m1` are not in that table, so they fall back to 7850 — consistent with the existing `MAT-STEEL-STRUCT` default. No duplicate models were created.

## 7. Independent acceptance checks

1. **Second placed cube** — `inspect({occurrenceId:'body:1'})` returns world AABB `[0.040,0.060]` and mass equal to `computeOccurrenceReport` for the same id. Selecting the tree leaf `body:1` drives the same report (shared `selectedNode`). ✔ (automated)
2. **Stopping the CAD service** — `setCadServiceStatus('unavailable')` keeps `occurrences` and local authoring intact, marks `report.serviceStatus='unavailable'`, and `runClashCheck()` returns `clashReport.source='stale'`. Navigation and the authored transform survive. ✔ (automated)

**Prove step** — two instances of one definition: editing only `body:1`'s size leaves `body:0` unchanged, `instanceIndex`/`occurrenceId` stay stable; after `exportProjectFile()` → `openProjectFile()` the same id returns the same world bounds and mass. ✔ (automated)

## 8. Failing control

- `runClashCheck()` with the service down asserts `clashReport.source === 'stale'` and `serviceStatus === 'unavailable'` (the negative case that must not silently return fabricated clashes).
- Revision guard: `inspect({occurrenceId, revision})` returns `null` when the revision mismatches, so a stale caller cannot read a mismatched occurrence.

## 9. Input verification (F20 / F21 / F22)

- **F22 (non-finite input / dashboard):** addressed. The resolver is finite-safe (`computeWorldAabb` seeds `±Infinity` and folds finite corners; mass uses finite volume). The unit bug that produced the 4.002 "factor-of-a-billion" error is removed by converting through the authored `unit`. ✔
- **F20 (live part) / F21 (authored mate):** **not independently verified in this set.** The Sets 2–5 review states there is *no verified Set 5 handoff SHA* and the combined product is still pending; the live CAD service and the authored plate mate are therefore unavailable in this environment. The inspector relies on the **offline-first** resolver for dimensions/material/mass/clash and exposes `cadServiceStatus` so a missing service is surfaced, never hidden. These values should be re-checked against the live part, BOM and authored mate once the combined Set 5 commit is provided (per the plan's instruction to verify F20/F21/F22 before relying on their values). **No duplicate models were created.**

## 10. Resource costs & unresolved limits

- Cost: ~1 JS module of resolver logic + 1 inspector component + 1 test file; no new runtime dependencies (Three.js already present). Test run: 23 files / 147 tests, ~19 s.
- Limits:
  - World pose uses an **axis-aligned** box (oriented box for `rotY` members) — sufficient for the inspector/clash; not a B-Rep exact bound.
  - The optional CAD service is simulated by an offline AABB fallback; a real `/api/cad/assembly-clash` integration would upgrade `boundsSource`/`clashReport` to `service` and should be wired behind `cadServiceStatus` once available.
  - F20/F21 require the combined Set 5 product to close (see §9).
  - Mass assumes uniform density (no composite/custom-geometry volume integration yet; custom geometry is excluded from persistence by design).
