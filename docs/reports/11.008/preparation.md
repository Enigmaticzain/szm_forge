> Historical record from PR #124 at ad55d5ce4879c4e8b447121504c78521207298f8. The 10B waiting instructions below are superseded: batch 11 is now issued on 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd; the package build is b820db30d80e690c9a2c93386ebfff835a00dc05. See return.json for current status.

# 11.008 · Preparation and blocked replay record

**Status:** Blocked (preparation only — report-only scope, no product files edited)
**Branch / Base / Inspected HEAD:** `arena/1d7c0941-szm-forge` at `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (`main`)
**Required input:** `10.007` (see `docs/engineering/reviews/SET_10.md`, PR #94 / integrated in #111)
**Dispatcher state:** `python3 -B scripts/plan.py --context 11.008` returns `product_sha: null` (`PREVIEW ONLY`); `python3 -B scripts/plan.py --next` returns `10B.001` (0 published handoffs). `docs/reports/10B.001/handoff.json` does not exist; `docs/reports/10B.001/draft.json` has `checks_passed: false` and marks `10.007` as `passed: false` ("Live CAD inspector status was observed, but service-off stale-result replay was not independently recorded.").

## Why replay did not run

1. **No issued batch-11 working SHA:** Per `AGENTS.md`, a preview or missing `product_sha` permits preparation only and forbids substituting `approved_product_sha` (`999b7a9db195b078de492828cf5419fbb72f895f`).
2. **Required input `10.007` is not yet accepted in a published 10B handoff:** `10B.001` remains open on `main`.
3. **Live runtime prerequisites absent in this sandbox:** Python 3.11.2 without `fastapi`, `trimesh`, `OCP`, or `playwright`; Node v22.22.3 without `new ui/node_modules` or a Playwright Chromium binary.

## Pinned sources verified locally (no code copied)

| Source | Revision & symbol | Git blob (`docs/engineering/REUSE.md`) | Terms | Status |
|---|---|---|---|---|
| `microsoft/playwright` | `bc164873ac80976fdef1f27fa9ca05a376ab712b` · `packages/playwright-core/src/client/page.ts#L770` (`locator`) | `a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01` | Apache-2.0 | Ledger-verified; not fetched or copied (no outbound access outside allowlist; report-only task) |
| `microsoft/playwright` | `bc164873ac80976fdef1f27fa9ca05a376ab712b` · `packages/playwright-core/src/client/tracing.ts#L48` (`start`) | `f4152f85eacf68f6f983959e10ed1553f24a55e0` | Apache-2.0 | Ledger-verified; not fetched or copied |

## Read-only static trace on `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`

Code graph tools (`detect_changes`, `get_affected_flows`, `query_graph`) are unavailable in this sandbox; callers were traced with `git grep` per the fallback rule in `AGENTS.md`.

### Active path

1. **Tree selection link:** `new ui/src/ModernApp.tsx:256` calls `useTreeSelectionLink(store.selectedNode, store.setSelectedNode)` (`new ui/src/store/ProjectContext.tsx:1753`).
   - Bidirectional selection sync uses `prevTreeRef` / `prevOccRef` change detection.
   - Auto-requests `POST /cad/assembly-report` **only while `liveStatusRef.current === 'idle'`** (`ProjectContext.tsx:1798-1804`). After an edit or disconnect, the user must press `REFRESH`.
2. **State, revision, and disconnect guards:** `new ui/src/store/ProjectContext.tsx:950-1122`.
   - `bumpAssemblyRevision` (`:966-976`) increments `assemblyRevisionRef`, aborts `pendingRequestRef`, clears `response`/`revision`, and keeps `status` unless it was `'pending'` (reset to `'idle'`).
   - `disconnectAssemblyService` (`:1026-1038`) increments `disconnectEpochRef`, aborts `pendingRequestRef`, sets `status: 'unavailable'`, clears `response`/`revision`, and preserves `lastSyncedRevision`.
   - `refreshAssemblyReport` (`:1040-1122`) rejects responses when `pendingRequestRef.current?.controller !== controller`, `epoch !== disconnectEpochRef.current`, or `revision !== assemblyRevisionRef.current`; validates `occurrence_id`, `material_id`, and `bom_row_id` on every item.
3. **Inspector UI rendering:** `new ui/src/ModernApp.tsx:994-1155`.
   - `serviceChip` (`:994-1013`) maps `'unavailable'` → `CAD OFFLINE`, `'available' && !hasCurrentLive` → `CAD LIVE · VALUES STALE`, `'available' && hasCurrentLive` → `CAD LIVE · REV <n>`, `'failed'` → `REPORT FAILED`, `'pending'` → `SYNCING…`, default → `NO LIVE DATA`.
   - Estimate sections are explicitly labeled `· ESTIMATE`; live section is labeled `LIVE (SERVICE) · REVISION-MATCHED`.
4. **Live backend endpoint:** `cad_service/main.py:1615-1629` (`@app.post("/cad/assembly-report")`) calls `build_assembly_report` in `cad_service/assembly_report.py:13`.
   - Returns `occurrence_id`, `material_id`, `bom_row_id`, `row_id`, `volume_mm3`, `density_kg_m3`, `mass_kg`, `center_of_mass_mm`, `bbox_size_mm`, `world_bounds`, `local_bounds`, `local_size_mm`, `triangles`, plus top-level `revision` and `document_id`.

### Static findings for the 10B integrator / 11.008 live reviewer (no edits made)

1. **Selected `document_id` is not sent or checked by the Workshop inspector:** `git grep -n "document_id" -- "new ui/src/"` returns zero matches. The backend (`cad_service/main.py:1629`) echoes `document_id` and `revision`, whereas `ProjectContext.tsx` sends `spec` directly and `parseAssemblyReportResponse` (`ProjectContext.tsx:621`) validates per-item `occurrence_id`/`material_id`/`bom_row_id` but not `document_id` or top-level `revision`. Verify document identity expectations during the 11.008 live replay.
2. **Disconnect fallback text says "edited" even without an edit:** When `disconnectAssemblyService()` runs while `lastSyncedRevision !== null` and before any edit, `serviceChip` shows `CAD OFFLINE` and the alert shows `CAD service disconnected — live values discarded; estimates remain available.`, **but** the paragraph at `ModernApp.tsx:1142-1143` renders `"Live values discarded (edited at rev X after rev X) — press REFRESH to recompute."` (severity: low, UX clarity).
3. **Stale line/contract comments in source and unit test:** `ProjectContext.tsx:52,150` and `ProjectContext.inspection.test.tsx:9,41` still cite `cad_service/main.py:702` and untransformed F05 bounds. The current handler is at `cad_service/main.py:1615-1616` and `cad_service/assembly_report.py:151` computes transformed world `bbox_size_mm` and `world_bounds`.
4. **No live Playwright trace covers 11.008 yet:** `new ui/tests/e2e/` contains no spec specifically replaying the rotated second occurrence + real CAD service kill/move/restart/stale delivery sequence with Playwright `page.locator` + `tracing.start`.

## Replay protocol when 10B publishes the issued product SHA

1. Confirm `python3 -B scripts/plan.py --context 11.008` returns a non-null `product_sha` and `10B.001/handoff.json` is merged on `main`.
2. On a Linux host with Node 22 (`npm ci` in `new ui`), Playwright Chromium, and Python 3.12 with `cad_service/requirements-test.txt` (exact kernel + isolated port, never reusing a stale listener on port 8010):
   - Run the `10.007` unit suite: `(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/store/ProjectContext.inspection.test.tsx)` both offline and with `SZM_CAD_SERVICE_URL` pointing at the live `uvicorn cad_service.main:app` process.
   - Launch the issued app against the live CAD service, record a Playwright trace (`tracing.start` / `stop`), select only the rotated second occurrence (`member:1` / `beam-2`), and capture live ID, material, density, mass, and world extents vs. the raw HTTP response JSON.
   - Kill the real CAD service process, move the second occurrence, verify the UI shows `CAD OFFLINE` and never displays pre-move/stale live values as current, restart the CAD service, deliver/replay a stale response if intercepted, and trigger `REFRESH` to prove only recomputed values become current.
   - Reopen navigation and reload the saved project; verify selection, estimates, and absence of unverified live values survive reopen.
3. Have a separate reviewer repeat selection and service recovery on the exact same SHA and commit sanitized traces, JSON state, and exact revision under `docs/reports/11.008/`.
