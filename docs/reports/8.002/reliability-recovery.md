# Plan 8.002 · Recovery and interruption verification

**Status:** implementation and scoped regression evidence are published with this branch; this report is not an acceptance-record update.

**Run date:** 2026-12-17 (UTC)
**Branch:** `arena/890195ad-szm-forge`
**Checkout base:** `1210168c92e41c690a2d3568bb72335bcbf074e5`
**Scope:** project-file import/autosave, scene undo/redo, CAD document persistence, and derived-result invalidation.

## Changes and observed behavior

- CAD documents are staged to a same-directory temporary file, flushed and fsynced before atomic replacement. Write failures are surfaced as `DocumentStorageError`; an interrupted replacement leaves the last complete file and revision readable. Reads reject malformed and unsupported records without rewriting them. Legacy schema-0 records migrate to schema 1 with derived meshes invalidated.
- Project-file decoding and validation complete before replacing in-memory project state or the browser recovery snapshot. Invalid/corrupt files, dangling joint references, serialization failures, and interrupted storage writes leave the active project and prior recovery bytes intact. Geometry-stripped retry is limited to recognized quota failures; a generic interrupted write is not retried as a lossy save.
- Scene history now records placement, dimensional/position edits, and CSG as snapshots. A project imported by the surrounding context becomes a fresh history baseline instead of allowing undo into the previous project. History updates no longer call React state setters from inside another state updater. The regression checks preserve scene IDs through undo/redo.
- Structural solver rows are cleared when inputs change; only the newest solve can republish a result. A semantic undo is a new input revision and triggers a new solve. Cached legacy rows are not restored as current after reopening.

### Representative values

The editor regression starts with a `Box 1` at `100 × 100 × 100` in the UI's `DIMENSIONS (mm)` section. It edits X to `120.0` and position X to `50.0`, undoes position and size to `0.0` and `100.0`, then redoes both. The E2E file round trip retains the object ID, size `{x: 120, y: 100, z: 100}`, position `{x: 50, y: 0, z: 0}`, and selected material. A CSG cut removes the tool object; undo restores both original IDs, and redo restores the cut result.

The direct `DocumentStore` regression marks source revision 1 current, edits to revision 2 (mesh invalidated), performs semantic undo as revision 3 (still invalidated), reopens revision 3, and permits a mesh to become current only when rebuilt against revision 3. An injected `os.replace` failure preserves the original bytes, revision 1 and spec, and cleans the temporary file.

## Checks run

| Command / fixture | Result |
| --- | --- |
| `cd 'new ui' && npm test` | **147 passed** across 23 files. Existing jsdom canvas warnings were non-fatal. |
| `cd 'new ui' && npx tsc --noEmit` | **Passed.** |
| `cd 'new ui' && npm run build` | **Passed**, 2,630 modules. Vite reported the existing unresolved `/grid-pattern.svg` reference and browser externalization warnings for `path`/`crypto` in `occt-import-js`; output was produced. |
| `python -m unittest discover -s tests -p 'test_cad_document_recovery.py' -v` | **4 passed**: legacy migration, corrupt/future-schema rejection, interrupted atomic write, and derived-mesh invalidation. These tests import `DocumentStore` directly and do not require FastAPI. |
| `cd 'new ui' && LD_LIBRARY_PATH=/tmp/al2023/lib npx playwright test --config=.tmp-playwright-chromium.config.ts tests/e2e/project-file.spec.ts` | **4 passed**: save/reopen and undo/redo, historical v1 normalization, orphan-joint rejection, and interrupted autosave recovery. Executed using a temporary `@sparticuz/chromium@137.0.1` package/config with its single-process/no-zygote flags removed; temporary test-only files were deleted after the run. |
| `git diff --check` | **Passed.** |

A broader all-file Playwright attempt was not clean (4/8 passed). It included an API-dependent test while no service was listening on `127.0.0.1:8000`, and the temporary single-process Chromium configuration closed browser contexts. After correcting that temporary launch configuration, all four Plan 8.002 project-file cases passed. The remaining unrelated E2E files were not re-run under the corrected configuration; the complete browser suite is therefore **not claimed as green**.

## Limits and follow-up

- `tests/test_cad_service_contract.py` was not run: FastAPI is not installed in this checkout (`ModuleNotFoundError`). The direct `DocumentStore` tests do not validate HTTP routing/status mapping.
- The Plan 3.002 STEP example referenced for replay (`tests/fixtures/metrology/cube_10mm.step`) and the corresponding public example are absent from this checkout. The tested dimensions above are the live editor's numeric values and saved JSON; this run does not claim an independent metrology comparison or a replay of that fixture.
- Plan 8.002 lists `5.002` and `7.001` as inputs, but neither appears in `agent_plans/record.json`'s accepted records in this checkout. The acceptance record was left unchanged. The specified separate reviewer/replay was not available in this run.
- Browser API/service integration, external solver backends, and the full E2E suite remain unverified.

This is scoped regression evidence only; it does not mark Plan 8.002 accepted.
