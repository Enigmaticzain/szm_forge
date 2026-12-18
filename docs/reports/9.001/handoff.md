# 9.001 handoff — dimensioned plate drawing (top + side, DXF)

**Job:** 9.001 · CAD drawing engineer · Set 9 (only job in the set)
**Date:** 2026-12-18 (UTC)
**Dispatch:** `python3 -B scripts/plan.py --prompt 9.001` from a control checkout of `origin/main` at `1210168c92e41c690a2d3568bb72335bcbf074e5` (fetched; equals this branch's base and current `origin/main`).
**Plan inputs verified on the working commit:** `agent_plans/sets/1/1.006.md` (accepted), `agent_plans/sets/3/3.001.md`, `agent_plans/sets/6/6.001.md` are present. Origin 026 is historical evidence only.
**Approved product pin referenced by the plan (unmodified):** `86967f4b900bfefca1635a841a4810d6dd13e23f`.
**Working branch:** `arena/3d4ec5e2-szm-forge` — one isolated checkout for this session; no other branch was created, switched or pushed.
**Submission commit (product + tests + fixtures):** `e8295b09536359d1bafb0557c05da4d0f2a19005`. This report follows in a second commit on the same branch; both are in the PR.
**Reviewer:** not assigned. A reviewer other than the author must check this revision before acceptance. This handoff does not self-approve and does not touch `agent_plans/record.json` or any acceptance record.

## Outcome

`POST /cad/drawing/export` now generates — and via `document_id` + `expected_revision` regenerates — a dimensioned DXF sheet with a top view (XY section) and side view (projected XZ silhouette with hidden bore edges) of the same editable spec, at a declared scale, carrying width, height, thickness and central-hole diameter/location dimensions placed from persisted authored references, drawing units, part ID and revision. When a referenced feature disappears the dimension is reported `stale` (JSON + `STALE …` note on the sheet) instead of being silently re-pointed at a different edge. The `webui` workbench gets a `⬇ drawing DXF` button; the `new ui` offline reader reopens such sheets and reports dimension measurements, circles and units.

## Skill actions

- **szm-feature-reconstruction** — read from the control checkout. Reproduced the nearest existing path first (`POST /cad/dxf/export` section-only DXF, no dimensions, no units header, no regeneration). Traced command → handler → store: `CadWorkbench.downloadSectionDxf` → `/api/cad/dxf/export` → `_slice_rings` → `ezdxf`; document path `saveDocument` → `POST/PUT /cad/documents` → `DocumentStore` → `/cad/documents/{id}/mesh` revision guard. Data owner for specs and (now) drawing metadata: `cad_service/documents.py` `DocumentStore`. Existing tests: `tests/test_cad_service_contract.py` (8 tests, all still pass).
- **explore-codebase** — the code-review-graph MCP tools are not available in this session; per the skill's fallback, callers were traced with `git grep -n -F '<symbol>' HEAD -- '<path>'` (e.g. `git grep -n 'dxf/export' HEAD -- webui cad_service`).
- Graph absence noted as a tooling limit, not a completion claim; every reuse point below was verified by reading the file at the stated revision.

## Reuse — pinned sources inspected, decision, terms

| Source at pinned revision | Blob / version inspected | Terms | Decision |
|---|---|---|---|
| FreeCAD TechDraw [`DrawViewDimension::execute`](https://github.com/Enigmaticzain/szm_forge/blob/86967f4b900bfefca1635a841a4810d6dd13e23f/codes/code%207/src/Mod/TechDraw/App/DrawViewDimension.cpp#L478) (local copy at `codes/code 7/…`, read at lines 478–560 and the `Geometry for dimension reference is null` / `Missing geometry` throws at 835–1373) | git blob `b570bbd4ef27760ab4b017462338761af9c4d544` (REUSE.md) | LGPL-2.1, file header | **Spec followed, no code copied.** The discipline "re-resolve model references on every recompute; error/report when a reference cannot be matched, never guess adjacent geometry" was reimplemented independently as `_resolve_drawing_dimensions()` (Python, this repo's own types). |
| ezdxf [`LinearDimension`](https://github.com/mozman/ezdxf/blob/aa64a27b38efce32af0a696d817efce61eb3e516/src/ezdxf/render/dim_linear.py#L23) + installed API | git blob `d52b671b34b87c1a71b6af1b1e7429906032b771` (REUSE.md); installed **ezdxf 1.4.5** (MIT) — `Dimension.get_measurement`, `DimStyleOverride.render`, `Dimension.dxf.actual_measurement` (DXF group 42), `Modelspace.add_linear_dim/add_diameter_dim`, `doc.audit()`, `$INSUNITS` | MIT | **Library used as installed** (MIT, no notice obligations beyond license retention). Dimension rendering, audit and the independent readback all go through the public ezdxf API; no ezdxf source was vendored. |
| Forge section path `_slice_rings` / `mesh.section` (`cad_service/main.py`) | this repo, HEAD `1210168c9` | repo license | **Reused** the `mesh.section` + planar-projection machinery for view geometry. **Bypassed (named):** `planar.polygons_full` inside `_slice_rings` requires `rtree`, which is not in the service CI dependency set; `_canonical_section_rings` reads closed paths via `planar.discrete` (networkx, present in CI) and maps vertices back through the `to_3D` transform into the authored model frame. `_slice_rings` itself and `/cad/section` + `/cad/dxf/export` behaviour are unchanged. |
| Forge document revision guard (`document_mesh_route`, `documents.py`) | this repo, HEAD `1210168c9` | repo license | **Reused** the `expected_revision` → 409 `RevisionConflict` pattern for drawing regeneration, and the derived-state invalidation on spec change. |

Licensing decision: all reuse is either this repository's own code, MIT (ezdxf), or a behavioral spec read from LGPL-2.1 TechDraw source without copying — no LGPL/GPL code is linked, vendored or adapted. Notices to ship: ezdxf MIT license text with the distributed dependency set (standard practice, unchanged from the existing DXF routes which already depend on ezdxf).

## Changed paths (scope)

Scoped product paths (all four touched, nothing else in the product):

- `cad_service/main.py` — drawing models (`DrawingDimensionRef`, `DrawingMeta`, `DrawingExportRequest`), authored-reference resolvers, `_canonical_section_rings`, `_generate_dimensioned_dxf`, `POST /cad/drawing/export`, `drawing` wiring on create/update document routes.
- `cad_service/documents.py` — optional `drawing` metadata on create/update, explicit `null` for pre-existing documents, revision bump when drawing metadata changes.
- `webui/src/components/CadWorkbench.tsx` — `downloadDrawingDxf()` + `⬇ drawing DXF` button (saved document regeneration or one-off spec sheet, stale warning).
- `new ui/src/offline/dxfImport.ts` — DIMENSION (group 42/1/70/8) and CIRCLE (10/20/40) parsing into `dimensions[]` / `circles[]`, `$INSUNITS`-scaled to mm.

Declared test/fixture paths (rule 3: fixtures beside the approved tests):

- `tests/test_cad_drawing_9001.py` (new, next to `tests/test_cad_service_contract.py`)
- `tests/fixtures/drawing/plate_100x60x6.json`, `plate_100x60x6.dxf`, `plate_100x60x6_hole10.dxf`
- `new ui/src/offline/dxfImport.test.ts` (the approved test file for the in-scope reader)

Out-of-scope product files: **not modified**. One proposed diff for the integrator: [`proposed_cad_service_requirements.patch`](./proposed_cad_service_requirements.patch) (adds `ezdxf==1.4.5`, `networkx==3.6.1`, `scipy==1.17.1` to `cad_service/requirements.txt`; verified `git apply --check` clean). These dependencies are already required by the pre-existing `/cad/section` and `/cad/dxf/*` routes (`scipy`/`networkx` via trimesh, `ezdxf` by the DXF routes); 9.001 adds no new dependency class. `rtree` is deliberately **not** required (see bypass above).

## Fixture

`tests/fixtures/drawing/plate_100x60x6.json` — plate `100 × 60 × 6 mm`, central bore `⌀9` (`radius 4.5` at `(50, 30)`), authored as a `sketch` spec; drawing metadata part `PLATE-001` rev `A`, units `mm`, scale `1.0`, six dimension references with tolerances `width ±0.1`, `hole_diameter ±0.05`. `edited_spec` changes only the bore radius to `5.0` (`⌀10`); `removed_hole_spec` empties `holes`. The two `.dxf` files are sheets exported by the endpoint under the pinned runtime (regeneration command below).

## Commands and observed results (exit 0 unless noted)

Environment: runner Python 3.11.2 (the repo pin set documents 3.11 for `cad_service/requirements.txt`; the plan's "Python 3.12" note applies to tooling CI). Venv at `/tmp/venv-9001` (moved out of the repo after use).

- `git fetch origin main` → `1210168c92e41c690a2d3568bb72335bcbf074e5`; `python3 -B scripts/plan.py --prompt 9.001` → exit 0.
- `python3 -m venv … && pip install fastapi==0.165.2 uvicorn==0.55.0 manifold3d==3.5.5 trimesh==5.2.2 numpy==2.4.6 shapely==2.2.0 ezdxf==1.4.5 scipy==1.17.1 networkx==3.6.1 httpx pytest` — actual runtime: fastapi 0.165.2, trimesh 5.2.2, manifold3d 3.5.5, numpy 2.4.6, shapely 2.2.0, uvicorn 0.55.0 (exactly the `cad_service/requirements.txt` pins) plus ezdxf 1.4.5, scipy 1.17.1, networkx 3.6.1, pytest 9.2.0. `KERNEL=manifold`, `STEP_CAPABLE=False` (no system `libGL.so.1`) — same mesh-only condition as the existing contract tests; no exact-kernel claim is made.
- `python -m pytest tests/test_cad_drawing_9001.py tests/test_cad_service_contract.py -q` → **13 passed** (5 new + 8 pre-existing).
- `python -m pytest tests/ -q` → **17 passed**.
- `python -m py_compile cad_service/main.py cad_service/documents.py` → exit 0; `git diff --check` → clean.
- `cd "new ui" && npx vitest run src/offline/dxfImport.test.ts` → **15 passed** (11 pre-existing + 4 new).
- `cd "new ui" && npm test` (full suite) → **22 files, 144 passed** in 14.4 s.
- `cd "new ui" && npx tsc --noEmit` → 0 errors.
- `cd webui && npm run build` → built in 3.99 s (74 modules); `webui/dist` restored to the committed bytes afterwards (build output is not part of this diff).
- Sheet regeneration (fixtures): `POST /cad/drawing/export` with the fixture spec + drawing → `plate_100x60x6.dxf`; with `edited_spec` → `plate_100x60x6_hole10.dxf` (both `status: success`).

Return items for the release owner:

- **Generation command** (one-off): `curl -s localhost:8010/cad/drawing/export -H 'content-type: application/json' -d '{"spec": <spec>, "drawing": {"part_id":"PLATE-001","revision":"A","units":"mm","scale":1.0}}'` → JSON with `dxf` text, `dimensions[]`, `stale[]`, `views`, `audit`.
- **Regeneration command** (same editable model): `… -d '{"document_id":"<uuid>","expected_revision":2}'` → sheet rebuilt from the saved spec at that revision; stale `expected_revision` → HTTP 409.
- **Independent measurements and schema checks:** `tests/test_cad_drawing_9001.py` (ezdxf readback, never the generator's own values) and `new ui/src/offline/dxfImport.test.ts` (offline reader on the exported sheets).

## Actual vs expected values (independent ezdxf readback)

Acceptance check 1 — scale 1:1, spec-only export:

| Check | Expected | Actual |
|---|---|---|
| `$INSUNITS` | 4 (mm) | 4 |
| `doc.audit()` errors | 0 | 0 |
| DIMENSION actual measurements (group 42, model mm) | 100, 60, 6, 9, 50, 30 | `[6, 9, 30, 50, 60, 100]` |
| Top view outline (model space) | 100 × 60 mm | 100 × 60 mm |
| Side view silhouette (model space) | 100 × 6 mm | 100 × 6 mm |
| Hole circle | centre (50, 30), ⌀9 | (50, 30, r 4.5) |
| Extension/dimension-line geometry | ≥ 1 LINE per dimension | 17 LINEs across 6 dimensions |
| Drawn distances at 1:1 | equal real measurements | equal |
| Title block | part ID, rev, units, scale | `PART PLATE-001   REV A`, `UNITS: mm (authored = model)   SCALE 1:1 …` |
| Authored vs model units | both mm | `units: mm`, `model_units: mm` |
| Authored vs section-measured cross-check | consistent | `width/height/thickness consistent: true` |

Two-scale comparison (plan "Prove"): same spec at scale 1.0 vs 0.5 —

| Quantity | 1:1 | 1:2 | Relation |
|---|---|---|---|
| Top outline | 100 × 60 | 50 × 30 | ×0.5 |
| Side silhouette | 100 × 6 | 50 × 3 | ×0.5 |
| Hole circle r | 4.5 | 2.25 | ×0.5 |
| Actual measurements (group 42) | 6, 9, 30, 50, 60, 100 | 6, 9, 30, 50, 60, 100 | unchanged (real model size) |
| Drawn distances (`get_measurement`) | 6, 9, 30, 50, 60, 100 | 3, 4.5, 15, 25, 30, 50 | ×0.5 |

Acceptance check 2 — edit, save, reopen, regenerate (document flow):

| Step | Result |
|---|---|
| Create document (fixture spec + drawing meta) | revision 1 |
| Export `expected_revision=1` | header `X-SZM-Source-Revision: 1`; measurements include **9**, not 10 |
| `PUT` spec with bore radius 5.0 | revision 2 |
| Reopen `GET` document | `drawing.units: mm`, `part_id: PLATE-001`, tolerances `width 0.1`, `hole_diameter 0.05` intact (authored units, model units and references survive save/reopen) |
| Export `expected_revision=2` | header `…: 2`; measurements `[6, 10, 30, 50, 60, 100]`, circle r 5.0 (⌀9 gone, ⌀10 present); rendered texts still `100 ±0.1`, `%%c10 ±0.05` (tolerances retained) |
| Export with stale `expected_revision=1` | HTTP 409 `drawing source revision 1 is stale; current revision is 2` |
| Remove the hole, export `expected_revision=3` | `status: success_with_stale`, `stale: [hole_diameter, hole_location_x, hole_location_y]`, measurements **`[6, 60, 100]` only** (3 DIMENSION entities), sheet carries `STALE hole_diameter: referenced hole[0] not found — spec has 0 hole(s)` ×3; width/height/thickness still `ok` |

Tolerances used: user-provided `±0.1` (width) and `±0.05` (⌀) are carried into `Dimension.dxf.text` and persisted in document drawing metadata; measurement values stay exact (tolerance is annotation, not a measurement bias). Readback tolerance for consistency checks: `max(0.01 mm, 1e-4 × value)`.

## Failing control

`test_failing_control_naive_replacement_would_be_detected` (in `tests/test_cad_drawing_9001.py`): after the bore is removed, a naive implementation that re-points the vanished `hole[0]` reference at the nearest remaining edge would emit a phantom dimension (9/10 mm bore, 4.5/5 mm radius, or 45/55 mm edge-to-centre values). The control asserts **none** of those values appear and that `stale` is non-empty; it fails with `AssertionError: stale hole reference was silently re-pointed at different geometry` against such an implementation, and passes against the reference-based implementation. Non-vacuity is asserted in the same test (the detector does see real sheet values 6/60/100 it could flag). Control status: **passes on `e8295b095`**.

## Resource costs

- Python venv (all installs from PyPI): 373 MiB at `/tmp/venv-9001` (outside the repo); install ≈ 20 s, full `pytest tests/` run 2.9 s, targeted run 1.4 s.
- `new ui` `npm ci --ignore-scripts`: 329 MiB `node_modules`, ≈ 8 s; full vitest suite 14.4 s; `webui` `npm ci --ignore-scripts`: 154 MiB, ≈ 8 s; `vite build` 4.0 s.
- Fixtures: 103 KB total (two ~51 KB DXF sheets + 1.5 KB JSON).
- No model/dataset downloads, no container or toolchain builds; disk after setup 13 GiB free. `--ignore-scripts` was used so no package postinstall (e.g. browser binaries) ran.

## Unresolved limits (open, not claimed)

1. **Exact kernel unavailable here** (`STEP_CAPABLE=False`, missing `libGL.so.1`): all evidence is on the mesh fallback path, exactly like the existing `test_cad_service_contract.py`. No B-Rep/STEP claim is made for the drawing path; the drawing derives from spec + section of the display mesh, which is also what `/cad/section` and `/cad/dxf/export` already use.
2. **Boolean results:** outline references resolve for fuse/intersect/containment-cut via exact bbox math, but `thickness` and `holes` of boolean specs are not authored → those dimensions report `stale` with the spec-kind reason (honest, but a boolean plate is not fully dimensionable yet).
3. **Hidden-line semantics:** the side view draws the projected silhouette plus interior mid-plane section edges as `HIDDEN`. For non-convex side silhouettes some of those edges are actually visible; the limit is recorded in `views.side.drawn_as` and here.
4. **`cad_service/requirements.txt` drift:** pre-existing gap (ezdxf/scipy/networkx already needed by `/cad/section` + `/cad/dxf/*` but unpinned there); proposed diff attached, integrator decides.
5. **Reviewer/acceptance:** a second reviewer must replay the commands above on this branch; acceptance is recorded only by the release owner (`scripts/plan.py --accept`), never by this handoff.
6. **Plan tooling CI note:** `szm_forge_pipeline.yml` installs a smaller dependency set than the CAD routes need (pre-existing); the CAD tests need the requirements from the proposed diff plus httpx/pytest.
