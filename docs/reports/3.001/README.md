# 3.001 — Drill a datum-referenced clearance hole

**Status:** engineering candidate for the release owner. This is evidence, not an acceptance decision. The acceptance record is untouched. Authored by the coding agent in this session; an independent reviewer (different from the author) is required before integration, and the release owner decides on merge.

**Branch:** `arena/d8e1208b-szm-forge` (issued base) · **PR:** [#73](https://github.com/Enigmaticzain/szm_forge/pull/73) (draft, stacked on `arena/43769201-szm-forge` (#49 head `999b7a9db195b078de492828cf5419fbb72f895f`)) · **Report commit:** discoverable with `git log -1 --format=%H -- docs/reports/3.001/README.md`.

## Base, source and reuse

- Plan set 3.001, "Drill a datum-referenced clearance hole" (`agent_plans/sets/3/3.001.md`). Outcome: *Keep a centered 9 mm hole attached to a design datum when the plate dimensions change.*
- Receiver baseline: `999b7a9db195b078de492828cf5419fbb72f895f` (#49 head, `arena/43769201-szm-forge`). The issued branch starts at `142f8d83b02aeb0771fe35414c6c0992f0991a23` (main at issue time); main has since moved to `2bb0fecd9decb22cb71b92cb85730fd5831b569f` (#71, plan-gating files only, no CAD service files). The branch was **not rebased**.
- Source PR #37, head `a9474cdccfae583483ab2ee634cef691738fd8b6`, was used as a *source branch to adapt*, not replayed wholesale, per the plan. Its `PlateSpec`/`PlateHistory` idea was re-expressed against the receiver's `ExtrusionSpec` and its stable UUID `feature_id`; its route-injection of `derived_measurements`/`derived_mesh` was **not** copied — the receiver keeps measurements nested in the mass-properties response and derived results in `derived_results`, gated by `mark_results_current`.
- `cad_service/documents.py` was in scope but needed no changes: the single `DOCUMENT_STORE` and revision contract already support this; no second store was introduced. The plate history travels inside the one document spec, so revisions, conflict handling and `write_audit` apply unchanged.
- Exact-path specs grew `PlateSpec` (`_EXACT_BREP_SPEC_TYPES`, the shared `Spec` union, `_cq_build` dispatch, `_measure_spec`, `_build_mesh`) so exports and inter-operations see the same resolved cut as the interactive view. OpenCascade (via `cadquery_ocp`) is the only backend used for plates; without it the service answers 503 rather than fabricating a plate from a mesh.
- Document responses gain a computed `feature_report` **on read only** (`_document_response`); it is never persisted. Reports are a structural reading of the authored spec at read time.
- Mass-properties responses for plates nest `measurement` (OpenCascade `GProp`, `exact_brep`), add `feature_report` and, when the bore is measurable, `bore` (`feature_id`, `face_ref`, `diameter_mm`, `center_mm`, `z_range_mm`).
- Reviewed 016 geometry guard retained: open sketch perimeters are rejected before an extrusion/plate exists (`_require_closed_profile`), and a plate cannot be built from a pre-drilled sketch or a suppressed extrusion.
- CadQuery `hole` and FreeCAD `Hole::execute` were read as *references for the supported clearance subset* (datum-referenced, through-all, constant diameter). Nothing was vendored; the bore is cut with stock CadQuery primitives (`faces`, `workplane`, `hole`) inside `cad_service/plate.py`.
- UI: `CadWorkbench.tsx` gained a **DRILL PLATE + CENTER 9 MM HOLE** action on saved extrusions, a plate feature editor slot, a `RECOMPUTE PLATE` build-button label, a bore readout and a needs-repair banner, and schema label v3. `PlateFeatures.tsx` (new) is the datum/hole editor; IDs are scoped to the one document.

The plan asked for a sketch-editor geometry slice under `new ui/...`; none was required — the plate editor edits width/height/thickness on the extrusion's own profile (lower-left corner fixed, so offset sketches keep their origin), which covers the 9 mm centered-hole contract without a second editor.

## What changed (exclusive scope)

| File | Change |
|---|---|
| `cad_service/plate.py` | New. `PlateHistory`, `CenterDatum`, `ThroughHole`, stable `FeatureId`, `validate_profile`, `apply`, `report`, `active_hole`, `measure_bore`. |
| `cad_service/main.py` | `PlateSpec` (guard: undrilled sketch, unsuppressed extrusion, midplane datum, history rooted at the extrusion's `feature_id`); union, exact path, measurements, read-time `feature_report`, 422 `missing_feature_reference` bodies passed through un-wrapped. |
| `webui/src/components/PlateFeatures.tsx` | New. Datum/hole editor; save round-trips the whole spec through the existing document API. |
| `webui/src/components/CadWorkbench.tsx` | Wiring described above; `cadErrorMessage` renders structured 422 bodies (`code`) instead of `[object Object]`. |
| `tests/test_cad_plate_hole.py` | New. Receiver-contract adaptation of the source suite: 26 tests, UUID feature ids, nested-list sketch points, hole serialized after datum, `SZM_REQUIRE_EXACT=1` gate, STEP/STL metrology of the exported bore. |

Out of scope, untouched: `cad_service/documents.py`, release/acceptance records, catalog/material tables, `webui/dist/` (regenerated during verification and discarded).

## Fixture

One document chain, authored through the HTTP API, stored once in the document store:

1. sketch `100×60`, height `6`, closed, no holes, 4-point profile — revision 1
2. `POST /cad/documents/{id}/extrusion` → extrusion with stable UUID `feature_id` — revision 2 (exact B-Rep volume 36000 mm³)
3. **DRILL**: `PUT /cad/documents/{id}` with the plate spec (`extrusion` snapshot + `history`: `center_datum` + `hole` Ø9, `through_all`, both referencing the extrusion feature) — revision 3
4. width edit `100 → 120` — revision 4
5. suppress hole — revision 5
6. delete the datum — revision 6 (`needs_repair`)
7. re-add the datum (repair) — revision 7 (identical bore to revision 4)

The same chain exists twice in verification: once in `tests/test_cad_plate_hole.py` (in-process `TestClient`, `SZM_REQUIRE_EXACT=1`), once against a live `uvicorn` process on port 8011 with a disposable store under `/home/user/smoke3001` (outside the repository, deleted nothing).

## Commands and exact revisions

Environment: Linux x86_64, 2+ vCPU, Python **3.11.2** (venv `/home/user/venv3001`, OCCT via `cadquery_ocp`, OpenCascade 7.9.3), Node **22.22.3**, npm **10.9.8**. `libopencascade` was reached through `LD_LIBRARY_PATH=/home/user/glstub` (a no-op GL symbol stub for headless import; no GL rendering occurred). `OPENBLAS_NUM_THREADS` was not set; no cloud jobs were started.

```
git status; git rev-parse HEAD                      # 999b7a9d... (receiver; work uncommitted until this slice)
LD_LIBRARY_PATH=/home/user/glstub SZM_REQUIRE_EXACT=1 \
  /home/user/venv3001/bin/python -m pytest tests/test_cad_plate_hole.py -q        # 26 passed in ~5 s
LD_LIBRARY_PATH=/home/user/glstub SZM_REQUIRE_EXACT=1 \
  /home/user/venv3001/bin/python -m pytest tests/test_cad_plate_hole.py tests/test_plate_extrusion.py \
  tests/test_cad_mass_properties.py tests/test_cad_service_contract.py \
  tests/test_cad_document_persistence.py tests/test_cad_document_schema_migration.py -q   # 97 passed in ~10 s
LD_LIBRARY_PATH=/home/user/glstub /home/user/venv3001/bin/python -m pytest tests/test_metrology_oracle.py -q
                                                                        # 6 failed, 3 passed — pre-existing (see below)
cd webui && npm ci && npx tsc --noEmit && npm run build && npm run test:catalog && node --test tests/cadDocument.test.ts
                                                                        # build ok (78 modules, 4.9 s), catalog 9/9, doc-contract 7/7
# live smoke (uvicorn :8011): steps 1–7 above, values below
```

Revisions involved: base `142f8d83b02aeb0771fe35414c6c0992f0991a23`; receiver `999b7a9db195b078de492828cf5419fbb72f895f`; source PR #37 `a9474cdccfae583483ab2ee634cef691738fd8b6`; `main` at report time `2bb0fecd9decb22cb71b92cb85730fd5831b569f` (informational).

## Actual values

| Step / check | Expected | Measured | Assertion |
|---|---|---|---|
| Removed volume, Ø9 through 6 mm | π·4.5²·6 = **381.703507411 mm³** | 36000 − 35618.296493 = 381.7035074 mm³ | `pytest.approx(..., abs=1e-6)` |
| Drilled 100×60×6 volume | **35618.29649258884 mm³** | 35618.296493 | `abs=1e-6` |
| Bore after width → 120 mm | centre (60, 30, 3), Ø 9 | centre (60.0, 30.0, 3.0), Ø 9.0 | `abs=1e-6` |
| Drilled 120×60×6 volume | **42818.29649258884 mm³** | 42818.296493 | `abs=1e-6` |
| Suppressed | **43200.0 mm³** (exact solid) | 43200.0 | `abs=1e-6` |
| 120×60×8, Ø9 | **57091.061990118455 mm³** | covered by `test_..._changed` parameterisation (thickness/diameter edit case, Ø11: 56839.73457783127 mm³ measured) | `abs=1e-6` |
| Z-range after 8 mm thickness edit | [0, 8] mm | [0.0, 8.0] | `abs=1e-6` |
| Bore metadata | `feature_id` = hole id, `face_ref` = `<id>/wall` | `bore-A/wall` (smoke), `bore-A`/`mid-4` chain | exact strings |
| Deleted datum (step 6) | save ok, products refused | `needs_repair: true` on PUT **200**; `POST …/mesh` and `…/mass-properties` → **422** `missing_feature_reference` | asserted |
| Repair (step 7) | bore identical to revision 4 | `needs_repair: false`; centre (60.0, 30.0, 3.0), Ø 9.0 | asserted |

Mass measurement is `exact_brep` (OpenCascade `GProp`), reported with `X-SZM-Measurement-Authority` semantics per the receiver contract; mesh-derived fallbacks never answer plate queries.

## Tolerances and failing control

- Volume/bore tolerances are `abs=1e-6` (mm³ / mm). STL fits use least-squares against the exported mesh; STEP asserts the circle entity count/diameter. Export assertions live in `test_exported_bore_metrology` and are the tightest check performed.
- **First control (this work):** after the initial wiring, the full suite ran **24 failed / 2 passed**. Every failure traced to one boundary: the request-level `Spec` union in `cad_service/main.py` excluded `PlateSpec`, so every `PUT/POST …/documents` carrying a plate answered **422**. Fixed by adding `PlateSpec` to that union (the exact-path list had been updated; the validation union had not). After the fix: **26/26 pass**; no assertion was weakened to get there.
- **Independent control:** `tests/test_metrology_oracle.py` reports **6 failed / 3 passed** both *with* these changes and on the untouched receiver (`git stash`, same command). Cause is environmental (`pxr`/USD module absent; Node metrology runner). These 6 failures are pre-existing and are not claimed as fixed here.
- **Authored negative control (release-blocking semantics):** deleting the supporting datum does **not** remove the hole or pretend to succeed; the document saves with `needs_repair: true`, every product endpoint refuses with 422 `missing_feature_reference`, downstream measurements are invalidated, and the UI shows the needs-repair banner. Bad hole edits (12 parameterised invalid patches in the suite) never displace the stored valid definition; unsupported profiles and missing/extra datum inputs are rejected at the model boundary.

## Resource costs

- `tests/test_cad_plate_hole.py`: ~6.3 s wall, ~5.3 s user, peak RSS ~570 MB (OCCT load dominates).
- Six-file related suites: 97 passed in ~10 s. Seven-file broad run: 170 passed + the 6 pre-existing environmental failures in ~85 s.
- UI: `npm ci` ~5 s (cached), `tsc --noEmit` ~8 s, `vite build` ~4.9 s (78 modules, ~1.98 MB gzip single-file), `test:catalog` 0.07 s, `node --test tests/cadDocument.test.ts` 0.12 s.
- Live smoke: uvicorn startup < 2 s; each exact recompute is a full OCCT BREP rebuild (< 100 ms at these sizes). DXF/STDLIB paths were not exercised; no new dependency was added to the service or the lockfile.

## Unresolved limits

- **No browser verification was possible** in this environment (no Chromium). The plate editor is checked only by `tsc --noEmit`, `vite build`, and the Node-side catalog/doc-contract tests. The geometry and API contract are verified through the live uvicorn smoke and 26 pytest cases, but the DRILL button → editor → save UI path remains untested end-to-end. Release owner should run the manual script (drill → width edit → suppress → delete datum → repair) in the workbench before merge.
- One through hole per plate (by the receiver history contract); no hole patterns, no counterbore/countersink, no offset/angled bore. Changing the datum position is supported only as *midplanes/centre* — arbitrary datum placement is not authored yet.
- Repair of a deleted datum works by re-creating the datum (same or compatible id); there is no undo that resurrects the deleted record itself.
- `needs_repair` documents still save; only products are refused. This is deliberate but means a previously-valid revision can become a document that occupies a slot without being buildable — callers must check `feature_report.needs_repair`.
- Plate is exact-BREP only; there is no mesh fallback and no USD export path (the pre-existing metrology harness cannot read USD here).
- The reported mass for the Ø9 drilled plate at 7850 kg/m³ is ~**0.2796 kg**; no independent vendor material snapshot is bound to it.
- Acceptance is **not** granted and the acceptance record was not touched. This branch has not been reviewed; `handoff/3.001/` contains no proposed out-of-scope diff (none was needed). The stacked base (#49) should land first or be coordinated by the integrator; main has already advanced to `2bb0fecd9` (#71, non-CAD) and the release owner may prefer a rebase before merge.

## Return to the release owner

- [ ] Editable through-hole feature and its dependency record (`history`, stable `feature_id` chain) — in branch, untested in browser.
- [ ] Recompute/suppress tests with measured diameter and centering — green in pytest (26/26) and in the live smoke (values above); reviewer sign-off pending.
- [ ] Release owner: independent review, coordinate stacking on #49 or rebase, then decide on merge. Do not merge from this session.
