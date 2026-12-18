# 10.014 · Replay the edited BOM and gear train after reopening

## Status and scope

- **Branch:** `arena/d82a8fe2-szm-forge` (active).
- **Base / current Git HEAD:** `3cf23cb9059df6066145b50d64f2f23224df7cdf`. The working patch is not committed.
- **Reserved scope implemented:**
  - `new ui/tests/e2e/assembly-accounting.spec.ts`
  - `new ui/tests/e2e/support/assemblyAccounting.ts`
  - `tests/test_bom_density_replay.py`
- **Evidence:** `docs/reports/10.014/report.md`.
- No application source was changed. The unrelated UI-to-CAD proxy mismatch found during replay is left for the integrator, with an exact diff below. A separate independent reviewer rerun is still required before external acceptance/sign-off.

## Before-edit reproduction

The three reserved test paths did not exist on the issued tree, so there was no combined browser replay for edited material density, persisted material revision, gear Cancel/Apply, and a fresh-profile reopen.

The actual UI's Component Design inspector sends `POST /api/cad/mass-properties`. On the issued Vite config the generic `/api` proxy forwards that path unchanged to FastAPI, whose route is `/cad/mass-properties`. The prefixed request returned **404**, so the inspector showed unavailable mass instead of the expected 7.8 g. A 30-second browser wait for the 7.8 g evidence timed out. Posting directly to `/cad/mass-properties` returned 200. This is a routing integration defect, not a CAD calculation failure.

The issued CAD assembly-report route did calculate the expected independent baseline values: two exact 10 × 10 × 10 mm boxes at 7800 kg/m³ measured 1000 mm³ each and totaled 0.015600000000000003 kg. A mixed 7800/2700 kg/m³ report returned 0.010500000000000002 kg; omitting density made `mass_complete=false` and `mass_kg=null` while retaining known mass 0.0078 kg.

## Implementation and integrated replay

The Playwright scenario creates and material-tags both boxes through the desktop, saves the baseline project, opens it in a separate browser profile (which establishes contract revision 1), performs Cancel and Apply on the gearbox comparison, edits only the second material, saves, and opens the final file in a third isolated profile. It calls the actual `/cad/assembly-report` endpoint using the saved project inputs; it does not fabricate an inspector success or use the front-end calculator as the BOM oracle.

| Check | Measured result | Expected / independent reference |
| --- | --- | --- |
| Two 10 mm boxes, both 7800 kg/m³ | Exact B-rep; 1000 mm³ each; one BOM row, quantity 2; total `0.015600000000000003 kg` | 7.8 g + 7.8 g = **15.6 g** |
| Change only the second box to 2700 kg/m³ | 2 rows, quantity 1 each; total `0.010500000000000002 kg` | 7.8 g + 2.7 g = **10.5 g** |
| Untouched steel row identity | `8d535a45543fa3d38c3ff54175bffe76920dbfd03d5c011c11b506d323de0780` before and after | Stable across sibling material edit |
| Edited aluminum row identity | `bf26bd36a23548a2542227eabe56bc2f855b23f9a2d65b697b2b43884484407e` | Different row, linked to edited occurrence |
| Per-occurrence masses and links | Steel `0.007800000000000001 kg` → row above; aluminum `0.0027000000000000006 kg` → aluminum row. Report index links and row `item_indices`/`item_labels` agree. | IDs and quantities checked from the opened project rows |
| Persistent material revisions | Untouched / edited = **1 / 2** before final reopen; still **1 / 2** after fresh-profile reopen and re-export | Only edited material revision increments |
| Missing-density negative control | `mass_complete=false`, `mass_kg=null`, `known_mass_kg=0.007800000000000001`, unknown item index `[1]` | No guessed zero or steel density |
| Gear Cancel | Study `042f2bda-c1cd-4780-82e3-d8b8e4ad5820`, revision 1, G4=48, **240 RPM**; same after Cancel snapshot and reopen | `1440 × (20/40) × (16/48) = 240 RPM` |
| Gear Apply | Same study ID, revision 2, G4=32, **360 RPM**; persisted after fresh-profile reopen | `1440 × (20/40) × (16/32) = 360 RPM` |

The comparison is independent of the product code: `mass_g = x_mm × y_mm × z_mm × density_kg_m3 × 1e-6`; the gear reference is the product of the two external tooth ratios. The Python tests call the real endpoint through FastAPI's test client with the OpenCascade-enabled project environment and assert `exact_brep` / `OpenCascade_GProp` for each box.

### Isolated UI proxy overlay

Without modifying tracked product code, I ran a temporary Vite overlay with a focused `/api/cad` rewrite. The real Component Design inspector then displayed **7.8 g** at 7800 kg/m³ and **2.7 g** at 2700 kg/m³; its `/api/cad/mass-properties` requests returned HTTP 200. This demonstrates the isolated routing fix, but it does not make the issued Vite config pass. `MaterialSelectionView` also still has no assembly mass/BOM total UI; the replay obtains that report from the real backend route.

Exact proposed integrator change in `new ui/vite.config.ts` (insert before the generic `"/api"` entry):

```diff
       "/api/sketch": {
         target: "http://127.0.0.1:8010",
         changeOrigin: true,
       },
+      "/api/cad": {
+        target: "http://127.0.0.1:8000",
+        changeOrigin: true,
+        rewrite: (path) => path.replace(/^\/api\/cad/, "/cad"),
+      },
       "/api": {
         target: "http://127.0.0.1:8000",
         changeOrigin: true,
       },
```

Replay the component inspector with the CAD service on port 8000 after applying the overlay. The standard acceptance command from the plan is:

```sh
(cd "new ui" && node_modules/.bin/playwright test tests/e2e/assembly-accounting.spec.ts --project chromium)
```

The current sandbox has no system Chromium, so the passing browser run used a temporary Playwright config pointing to `@sparticuz/chromium@137.0.1`; no config or browser artifact was added to the repository.

## Test evidence

Commands and results on the issued base plus working patch:

```sh
LD_LIBRARY_PATH="$PWD/.glstub:${LD_LIBRARY_PATH:-}" \
  .venv-cad/bin/python -B -m pytest -q \
  tests/test_bom_density_replay.py tests/test_traceable_materials.py \
  tests/test_cad_service_contract.py --tb=short
# 42 passed, 4 subtests passed, 1 Starlette/httpx deprecation warning
```

```sh
(cd "new ui" && npm test -- --reporter=dot)
# 50 files passed, 379 tests passed

(cd "new ui" && npx tsc --noEmit)
# exit 0
```

Chromium replay (using the temporary local browser config and CAD service on port 8000): `assembly-accounting.spec.ts`, `gearbox-study.spec.ts`, and `project-file.spec.ts` → **5 passed** in 1.3 minutes. This includes the historical-v1 file control, dangling-joint rejection/recovery-snapshot control, and existing fresh-browser part-file workflow. The new test emitted the measured totals, row IDs, revision values and gear ID/output listed above. The UI regression baseline before this work remains 50 files / 379 tests; no tests were skipped in the new replay.

The first test-harness draft failed because the initial-size selector matched both the creation form and selected-part inspector. It now scopes to the `SET INITIAL SIZE (mm)` form; the final suite passes. This was a harness locator issue, not a product behavior change.

## Reuse, source and skill action

- Followed `szm-feature-reconstruction` to trace the normal Body Design / project-file / Mechanical workspace paths and the active CAD route. Followed `review-changes` by computing mass and gear references independently and keeping Cancel plus unknown density as negative controls.
- Reused the issued `build_assembly_report` implementation at `cad_service/main.py` `/cad/assembly-report` and the existing project persistence/part-contract APIs; no alternate BOM implementation or copied upstream source was added.
- Compared prior returns against the issued Set 9 handoff. PR #84 head `6c89ea7b9f2013a88797ccb5a8ef85075208d378` is an ancestor and its relevant implementation is already in this tree; PR #83 is an older open comparison only and was not ported.
- Verified the named upstream source revisions against the reuse ledger: Chrono `ChShaftsGear::Initialize` at `70b583c698292a446f291f2e7d26dc0e83e04a61` (BSD-3-Clause) and OCCT `BRepGProp::VolumeProperties` at `4dbfdcc448c0b3e565488afcd626c84483172db9` (LGPL-2.1). The gear relationship was used only as an independent reference; OCCT measurement remains the existing repository path. No external code was copied.

## Remaining work / handoff

1. Integrator should apply the focused `/api/cad` proxy rewrite above if the live per-part inspector is part of acceptance, then rerun the full test and replay commands on the combined SHA. The Vite config and MaterialSelection assembly-total UI remain outside this scope.
2. A different reviewer must repeat the proof from clean state on the combined SHA. This report is evidence from the implementation run, not independent approval.