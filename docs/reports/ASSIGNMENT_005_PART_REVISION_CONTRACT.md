# Assignment 005 — Canonical part and revision contract

**Status: implemented, tested, independently re-runnable. Draft PR; release owner reviews.**
**Branch:** `arena/508cf493-szm-forge` · **Base:** `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`
**Planning baseline:** `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` — no difference; `git fetch origin`
found `origin/main` at the same SHA (verified in `forge_dev.py doctor`, exit 0).
**Repository map:** contract lives in `new ui/src/offline/partContract.ts` (project codec authority),
`cad_service/part_contract.py` + `cad_service/documents.py` (CAD authority), shared fixture at
`tests/fixtures/005-part-contract.v1.json`.

## Required-input status (honest)

- **001 (freeze integration base):** PR #24 is a draft docs-evidence PR, not merged. The approved
  integration SHA for this work is therefore current `origin/main` = `01ec46730…`, equal to the
  planning baseline.
- **003 (reviewed USD/thread repairs):** the reviewed mailbox
  (`agent_plans/75-day-plan/baselines/SZM-Forge-reviewed-CAD.mbox`, SHA-256
  `a96d8411…416`) is **not integrated into main** (verified: main's `SceneObject` has no
  `lengthUnit`). I did not apply it — that is assignment 003's own integration. Compatibility
  measures taken instead: the contract's `LengthUnit` is exactly `mm | m` (003's tag set), the
  legacy adapter honours a per-row `lengthUnit` tag when one is present, and my
  `projectPersistence.ts` edits occupy different hunks than the mailbox's (contract section vs
  per-row field) to minimise merge conflict.

## What was implemented

1. **Versioned contract** (`new ui/src/offline/partContract.ts`, `cad_service/part_contract.py`):
   - **Definition** = authored identity: `definitionId`, source identity (CAD document id+revision
     or legacy scene shape + fingerprint), `shapeRevision`, material reference with its own
     `revision`, unit and frame. **No transform.**
   - **Occurrence** = placement: stable `instanceId`, own `revision`, unit-bearing `placement`
     (frame/translation/rotation in `mm` or `m`). Two occurrences share one definition with
     **zero shared transform state** — `updateOccurrencePlacement` replaces exactly one occurrence
     (same object reference for siblings) and increments only its revision.
   - **Result key** = `{definitionId, shapeRevision, materialId, materialRevision, unit, frame}`;
     `isResultCurrent` reports staleness purely (never mutates).
   - Contract version checked independently of the project-file schema; versions newer than the
     build throw `… unsupported` **before any storage write** on both read and write paths.
2. **Project-file adapter** (`projectPersistence.ts`): optional `partContract` section on the v1
   payload. Files without it load byte-identically; `contractFromSceneShapes` interprets legacy
   rows in their previous SI interpretation (metres, per PROJ-01's asserted SI dimensions) without
   changing one authored number; `reconcileContractWithBodyShapes` (idempotent, reference-stable)
   re-derives legacy placements from rows and bumps `shapeRevision`/`material.revision` when the
   geometry fingerprint or material changes — which is what makes keyed results go stale.
3. **ProjectContext integration**: hydrates `partContract` (from file, else legacy synthesis),
   persists it through the existing debounced auto-persist and `exportProjectFile`, exposes
   `updateOccurrenceTransform` (also syncs the legacy row it projects, so reconcile cannot revert
   the move) and `isPartResultCurrent`. `newProject` clears it; `openProjectFile` rebuilds it.
4. **CAD records** (`documents.py`): `SCHEMA_VERSION` 1 → 2. `create` stamps `unit` (only `mm`
   accepted — the kernel authors specs in millimetres; accepting `m` would mis-report masses) and
   `coordinate_frame` (default `definition-local`). Migration chain v0→v1→v2 runs in place once,
   preserving spec numbers, revision, material and derived-mesh state. `update` intentionally has
   no unit/frame parameters (reinterpreting stored numbers in place would silently rescale the
   model). Unknown future schemas raise `UnsupportedSchema` **before any write**.
5. **Shared fixture** `tests/fixtures/005-part-contract.v1.json`: one CAD-sourced definition
   (120×60×10 mm box, material m1 @ 7870 kg/m³), **two unit-bearing occurrences** (mm placements,
   distinct translations/rotations), and **one mass result keyed to shape/material revision**
   (72 000 mm³ / 0.56664 kg exactly). Consumed by the TS adapter (static import in
   `partContract.test.ts`) and the Python adapter (`load_part_contract(FIXTURE_PATH)`).

## Independent acceptance checks (assignment section)

| # | Check | Evidence | Result |
|---|---|---|---|
| 1 | Changing an occurrence transform leaves the sibling unchanged and updates the relevant revision | `new ui/src/offline/partContract.test.ts` ("moving one occurrence…"), `tests/test_part_contract.py::test_moving_one_occurrence_leaves_the_sibling_untouched`, `ProjectContext.persistence.test.tsx` ("hydrates the part contract…") — sibling compared by **identity (`toBe`/`assertIs`)** and value, revision 1 → 2, definition/results identity preserved | PASS |
| 2a | Old project lacking optional unit metadata preserves its previous interpretation | `projectPersistence.test.ts` ("carries the part contract…"): legacy file decodes with the section absent; adapter records `m` and copies `{x:1,y:2,z:3}` verbatim; ProjectContext legacy test asserts `translation == position` | PASS |
| 2b | Unknown future schema refuses a destructive save | `projectPersistence.test.ts`: `restoreProjectFile` with project `version:999` and with `partContract.contractVersion:99` both throw and the stored snapshot is **byte-identical afterwards**; `ProjectContext` test proves hydration of a v99 contract warns and does not rewrite storage; `test_part_contract.py` proves document schema 99 leaves the file byte-identical | PASS |

CAD-side mirror of check 1: `test_moving_one_occurrence_leaves_the_sibling_untouched` (Python)
proves sibling dict **identity** and input immutability.

## Commands, exit codes, observed results

Environment: Linux x86_64 sandbox, 2 CPUs, ~3.8 GiB RAM, Node v22.22.3, npm 10.9.8,
Python 3.11.2 (repo `.venv`, gitignored). No browser, no CMake, no paid/cloud compute.

| # | Command (cwd) | Exit | Observed |
|---|---|---|---|
| 1 | `python3 scripts/forge_dev.py doctor` (repo root) | 0 | HEAD `01ec46730…`, branch `arena/508cf493-szm-forge`, tree clean pre-edit; cmake/code-review-graph/ccx/ngspice unavailable (explicit, not installed) |
| 2 | `PUPPETEER_SKIP_DOWNLOAD=1 npm ci --no-audit --no-fund` (`new ui/`) | 0 | ~9 s, no browser downloaded, no lockfile change |
| 3 | `python3 -m venv .venv && .venv/bin/pip install fastapi==0.165.2 pydantic numpy trimesh shapely manifold3d uvicorn pytest 'httpx>=0.27,<0.28'` | 0 | cadquery/OCP **not** installed (heavy; kernel guarded, tests handle fallback) |
| 4 | **Baseline** `npm test` (`new ui/`) | 0 | 22 files, **140 passed** |
| 5 | **Baseline** `PYTHONPATH=. .venv/bin/python -m pytest tests/test_cad_service_contract.py -q` | 0 | **8 passed** |
| 6 | `npx tsc --noEmit --pretty false` (`new ui/`) | 0 | no diagnostics |
| 7 | `npx vitest run src/offline/partContract.test.ts src/offline/projectPersistence.test.ts src/store/ProjectContext.persistence.test.tsx` | 0 | 3 files, **36 passed** (11 contract + 15 codec + 10 context) |
| 8 | `npm test` (`new ui/`) — full regression | 0 | 23 files, **157 passed** (140 baseline + 17 new) |
| 9 | `PYTHONPATH=. .venv/bin/python -m pytest tests/test_part_contract.py tests/test_cad_service_contract.py -q` | 0 | **20 passed** (12 new + 8 pre-existing, updated for schema v2) |
| 10 | `PYTHONPATH=. python3 -m unittest tests.test_part_contract` (system python3, **no venv**) | 0 | 12 passed — proves the contract suite is standard-library only |
| 11 | `npm run build` (`new ui/`) | 0 | single-file build OK; tracked `new ui/dist/index.html` restored to pre-build state (`git checkout --`), not staged |
| 12 | `python3 scripts/agent_handoff.py --task 005` (repo root) | 0 | template printed; filled in by this report |

Expected vs observed: every expectation above matched; the only mid-flight failure was my own
snake_case/camelCase slip in the Python rotation validator (`angle_deg` vs `fixture.angleDeg`),
found by test 9 and fixed — final runs are green.

## Design decisions

- **Project schema stays v1.** The contract rides as an optional, separately versioned section;
  this is what lets old files load unchanged while future versions are refused. Bumping the whole
  project schema would have invalidated every existing file for an optional feature.
- **CAD document schema 1 → 2** with in-place migration (repo precedent: v0→v1). Stamping the
  implicit `mm` interpretation explicitly is the CAD half of "units consistent across project
  state, CAD documents and future solver jobs".
- **Fixture keys are camelCase** (it is embedded inside the camelCase project-file format); the
  Python adapter performs the explicit camelCase↔snake_case mapping at the document boundary.
- **Legacy unit interpretation = metres** (the codec's documented SI behaviour — PROJ-01 asserts
  0.2×0.1×0.05 → 0.001 m³). No number is ever rescaled by this change.
- **Occurrence edits do not invalidate shape/material-keyed results** by design (placement is not
  in the key); assembly-level result invalidation belongs to a later batch.

## Reused sources (provenance)

- Existing project codec and revision validation: `new ui/src/offline/projectPersistence.ts`,
  `cad_service/documents.py` at base `01ec46730…` (extended in place, not duplicated).
- Immutable instance-action pattern modelled on `new ui/src/workshop/virtualWorkshop/session.ts`
  (`instanceId` naming, pure reducers) — inspected, not imported (different domain).
- Fixture placement follows the existing `mec-01-gearbox.v1.json` convention (that one stays
  UI-local; this fixture lives in root `tests/fixtures/` because two languages consume it).
- No new production dependency: `three`, `vitest`, `fastapi`, `trimesh` etc. already pinned by the
  repo; npm lockfile untouched.

## Remaining problems and limitations (report every gap)

1. **001/003 prerequisites are not merged into main.** This branch does not integrate the 003
   mailbox; it is forward-compatible with it (`lengthUnit` tags honoured when present) but a
   future 003 integration must reconcile its per-row hunk in `projectPersistence.ts` with the
   `partContract` hunk added here (small, adjacent-file conflict risk in `decodeProject`).
2. **No browser/e2e evidence.** Playwright Chromium was not installed (large download; no browser
   on PATH). `npm test`, `tsc` and `npm run build` are the UI gates run; a real browser workflow
   on an accepted SHA remains mandatory before release.
3. **Legacy shape fingerprint** covers the primitive descriptor (type/size/bend) plus custom-
   geometry *presence*, not every mesh vertex; a vertex-level edit that keeps the id and presence
   will not bump `shapeRevision`. A degraded (quota-stripped) save conservatively *does* bump it —
   the failure direction is stale results, never wrongly-current results.
4. **CAD HTTP routes do not yet expose `unit`/`coordinate_frame`** (defaults apply; `main.py` is
   shared route-ownership of plan 00/02 — deliberately untouched). `definition_from_document`
   maps a document's material revision as `1` because `DocumentStore` has no separate material
   revision counter; it conservatively mirrors the document revision into `shapeRevision` instead.
5. **Contract section is not yet rendered/edited by any viewport** — ProjectContext exposes the
   state and the mutation API; UI surfaces (inspector/gizmos) are downstream batches. Legacy rows
   remain the geometry-payload authority; the contract is the identity/units/revision authority,
   reconciled at persist time (documented, tested for idempotence).
6. **Suites not run:** C++/ctest (no CMake), `webui` CI script, `ai_service` pytest, Playwright
   e2e — none touched by this change; run by the release owner's broader gate if desired.
7. **`cadquery`/OCP not installed**; `tests/test_cad_service_contract.py` ran on the
   manifold3d/trimesh fallback path (`STEP_CAPABLE=False`), same as its baseline behaviour here.

## Next action

Release owner: re-run commands 7–10 on the pushed SHA, review the draft PR, then integrate.
Dependent work (007 mixed-unit baseline, 01B adapters) can key off
`new ui/src/offline/partContract.ts` + `tests/fixtures/005-part-contract.v1.json`.
