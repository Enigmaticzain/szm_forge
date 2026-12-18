# 10.007 · Source and reuse ledger

Skill actions: `szm-feature-reconstruction` (trace callers → characterize base behavior → port by function → replay previous and current contract) and `refactor-safely` (working paths — File action, persistence, solver, TimelineBar — left untouched; changes additive).

## Pinned sources (verified against docs/engineering/REUSE.md pins)

| Source | Revision / file / symbol | Terms | Use here | Decision |
|---|---|---|---|---|
| Three.js · `Object3D.updateWorldMatrix( updateParents, updateMatrixWorld )` | `86967f4b900bfefca1635a841a4810d6dd13e23f` · `codes/three.js-dev/src/core/Object3D.js` L1196–1230 | MIT (`codes/three.js-dev/LICENSE`) | World AABB of every occurrence (`computeWorldAabb`): `obj.updateWorldMatrix(true, false)` then transform the 8 local corners by `matrixWorld`. Called from the estimator and the tree clash estimate. | **Reused API (pinned)** — the authoritative world pose for both the inspector and the report. |
| Three.js · `Matrix4.makeRotationFromEuler` `'ZYX'` branch | same revision · `codes/three.js-dev/src/math/Matrix4.js` L395–411 | MIT | Composition check: `'ZYX'` composes `Rz·Ry·Rx`, matching `cad_service/main.py::_item_placement` (`translate ∘ Rz ∘ Ry ∘ Rx`, degrees). Euler order `'ZYX'` is set explicitly before `updateWorldMatrix`. | **Independent comparison** — read to choose the order string; no code copied. |
| Three.js · `Raycaster.setFromCamera( coords, camera )` | `86967f4b9…` · `codes/three.js-dev/src/core/Raycaster.js` L119 | MIT | — | **Rejected option** — viewport picking is not in this job's scope (named per the brief). |
| FreeCAD `PropertyLinkSub::setValue` (occurrence = placed instance of a shared definition) | design reference as cited in 6.002's ledger | LGPL-2.1 (file headers govern) | Design model for `definitionId + instanceIndex → occurrenceId` mapping (ported from #79). | **Adapted semantics only** — no FreeCAD code copied or linked. |

## Repository code ported by function

| Source | Symbols | Decision |
|---|---|---|
| 6.002 · #79 `20f9a07a9f7e6b5b9074b3983d10f84d7ffddbbf` (`new ui/src/store/ProjectContext.tsx`, `ProjectHierarchy.tsx`, `ModernApp.tsx`) | `resolveOccurrences`, `computeOccurrenceReport`, `computeBomRows`, `computeClashPairs`, `computeWorldAabb` (world AABB now rotation-complete via Euler `'ZYX'`), occurrence tree group, inspector panel structure | **Ported by function onto the issued SHA** after diffing #79 against the base tree. Previous contract replayed as regression tests (unit fix F22/4.002, BOM grouping, stable occurrence ids). |
| 6.002 rejected behaviors | simulated `setCadServiceStatus` toggle; the selection effect that FORCED `store.selectedNode` back to the occurrence (hijacks navigation); radians reading of `StructuralMember.rotY` | **Rejected and documented** — replaced by real request outcomes, non-hijacking two-way link, and wire-contract degrees respectively. |
| 7.001 · #80 `c0249c22b60f6b292aba4c67010310bb50fcb498` (`docs/reports/7.001/report.md`, `cad_service/documents.py`) | dependency-scoped invalidation semantics: a changed input invalidates dependent results; stale derived results are rejected | **Behavior mirrored client-side** (revision + epoch guards, values discarded on edits/disconnects). Its HTTP endpoints are absent on this base; the client targets the traced `/cad/assembly-report`. |

## Traced contract on this base (no external source)

- `POST /cad/assembly-report` — `cad_service/main.py:702` `assembly_report(req: AssemblyReportRequest)`; models `AssemblyReportRequest`, `_ItemDensity`, `AssemblySpec`, `AssemblyItem` (`cad_service/main.py:207–330`); placement `_item_placement` (`cad_service/main.py:251`); mesh facts `_build_mesh` (`cad_service/main.py:447`, `trimesh.creation.box(extents=(length, width, height))`).
- Browser route `/api/cad/assembly-report` → node proxy strips `/api` (`webui/backend/server.js:2637`); vite dev proxy `/api` → `:8000` (`new ui/vite.config.ts`). Client URL resolution: `VITE_CAD_SERVICE_URL` direct, else the `/api` convention — same pattern as `AI_WORKFLOW_BASE` in `new ui/src/services/forgeApi.ts`.
- Material densities: `getMaterialById` (`new ui/src/offline/materials.ts`) over `@kb/materials.json` (owned data). `MAT-STEEL-STRUCT` = 7850 kg/m³.

## Licenses of linked dependencies (unchanged by this job)

`three` (MIT) is already a dependency of `new ui`. No new runtime dependency, no new package, no external asset. Test-only tooling (`vitest`, `@testing-library/react`, `jsdom`) already pinned in `new ui/package.json`.
