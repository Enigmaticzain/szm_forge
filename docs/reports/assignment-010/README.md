# Assignment 010 — Persist CAD documents and expose revision conflicts

**Card:** 010 · Persist CAD documents and expose revision conflicts
**Implementation owner:** CAD persistence engineer (this agent)
**Base:** `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (`main`, the planning baseline — no newer accepted integration SHA exists yet; see *Prerequisites*)
**Branch:** `arena/298c2539-szm-forge`
**Date:** 12 December 2026
**Status returned to the release owner:** implementation complete and locally verified; **not accepted** — independent review, prerequisites 004/005/008 and a packaged/browser run remain open.

## Prerequisites and base difference

| Input | State at this commit | Effect on this card |
| --- | --- | --- |
| 001 · Integration baseline | Open (PR #24, candidate only) | No newer accepted integration SHA exists; work started from the planning baseline `01ec46730`. |
| 004 · Exact CAD kernel runtime | Not merged | The host has no OpenCascade/OCP (`libGL` absent), so **every** run here used the documented manifold3d + trimesh fallback. All persistence assertions are kernel-independent; the exact B-Rep measurement path was **not** exercised. |
| 005 · Canonical part and revision contract | Not merged | The document record was extended additively (new `derived_results` and `write_audit` fields, schema 1 → 2). No part/occurrence, unit or coordinate-frame contract was invented here; that remains 005's ownership. |
| 008 · Dangling project references | Not merged | Only the CAD document store was hardened. The project-file codec (`new ui/src/offline/projectPersistence.ts`) was **not** touched. |

Because 005 will also edit `cad_service/documents.py`, the change is deliberately
additive: no existing field was renamed or removed, and every existing caller
(`create`, `get`, `list`, `update`, `mark_mesh_current`) keeps its signature.

## Implemented functionality

### 1. Revision-aware store (`cad_service/documents.py`)

- **Schema 2** record: authored `spec`, `material_id`, `density_kg_m3`, `name`,
  monotonic `revision`, `created_at`/`updated_at`, bounded `write_audit`
  (last 20 writes with `base_revision`, `applied_revision`,
  `strategy` = `create`/`direct`/`reapply`, and `superseded_revision`), plus two
  derived stamps:
  - `derived_mesh` — display-triangulation state and `source_revision`;
  - `derived_results` — measurement state, `source_revision`, `measured_at` and
    a whitelisted `summary` (volume, area, mass, centre of mass, bounds, kernel,
    representation, method, units, FEA-mesh status).
- **Invalidation:** every accepted edit bumps the revision by one and sets both
  derived stamps to `invalidated_by_source_revision` / `source_revision: null`.
  Authored features and material identity are preserved (asserted by test).
- **Migrations:** schema 0 (prototype `{id, name, spec}`) and schema 1 records
  migrate in place to schema 2 with `invalidated_by_schema_migration` stamps for
  both derived caches. A read-only store still returns the migrated record. A
  record whose `schema_version` is newer than the supported schema is refused
  (HTTP 409) and **never rewritten** (byte hash asserted).
- **Structured conflicts:** `RevisionConflict` now carries `document_id`,
  `expected_revision`, `current_revision` and `current_updated_at`, and renders
  a `next_actions` map with the reload and explicit-reapply routes.
- **Explicit reapply:** `on_conflict="reapply"` (never the default) applies the
  editor's definition over the current revision and records the discarded
  revision in `write_audit`. Any other mode value raises.
- **Atomic, durable writes:** stage in the same directory (`.cad-doc-*.tmp`),
  `fsync` the file, `os.replace`, then best-effort `fsync` of the directory.
  Failures raise `DocumentStorageError`; the previous file is untouched.
- **Interrupted-write recovery:** staging debris older than 5 minutes is purged
  on the next save and never appears in `GET /cad/documents`.
- **Cross-process safety (new finding):** the previous design only held a
  per-process `threading.RLock`. Two service workers (or two processes on one
  document directory) could both accept a save based on the same revision. Each
  document's read-modify-write cycle now also takes a per-document OS lock
  (`.cad-doc-<id>.lock`, `fcntl.flock`; `msvcrt.locking` on Windows) and
  re-reads the record under that lock before applying `expected_revision`.

### 2. Service contract (`cad_service/main.py`)

- `PUT /cad/documents/{id}` accepts `expected_revision`, `on_conflict`
  (`fail`|`reapply`) and `validate_geometry`, and answers with
  `X-SZM-Document-Revision` and `X-SZM-Conflict-Override`.
- New `POST /cad/documents/{id}/mass-properties?expected_revision=N` measures the
  **stored** revision with its stored density and stamps `derived_results`
  (`X-SZM-Measurement-Authority: derived`). A stale revision is refused with the
  structured conflict body.
- New `GET /cad/documents/{id}/revision` probe for an open editor.
- **Geometry validated before any write:** create and edit run the same
  measurement pipeline as `/cad/mass-properties`; a definition that cannot
  produce a positive-volume solid is rejected with `422 geometry_build_failed`
  and the stored revision is left untouched. Validation is skipped when the
  submitted spec equals the stored one, and can be disabled per request.
- Structured JSON failure bodies for `revision_conflict` (409),
  `geometry_build_failed` (422) and `write_failed` (500, with
  `current_revision` read back from disk). `GET` exposes
  `X-SZM-Document-Revision`.
- `_measure_spec` was extracted so `/cad/mass-properties`, document measurement
  and write validation share one measurement path (no second implementation).

### 3. Editing surface (`webui/src/components/CadWorkbench.tsx` + `webui/src/utils/cadDocument.ts`)

- Selecting a saved document now **opens** it (fetch, apply the stored revision,
  rebuild geometry, stamp state) instead of only setting ids.
- Save always carries the revision the editor opened, and the button names it
  (`SAVE AS r3`). The panel shows `Editing revision N · rN: mesh … ·
  measurements …` with the derived staleness from the stored record.
- A stale save renders a **revision-conflict banner** naming both revisions and
  offering exactly two actions: `RELOAD rN (discard my edit)` and
  `REAPPLY MY EDIT → rN+1`. The reapply call sends `on_conflict: "reapply"` and
  reports the superseded revision recorded in the write audit.
- Building the preview now measures through the document route when an open
  document matches the editor, so the stored `derived_results` reflects a real
  measurement; a 409 during the build raises the same banner and detaches the
  document link so the next build uses the plain spec route.
- All parsing/naming rules live in a pure module `webui/src/utils/cadDocument.ts`
  (`parseCadError`, `conflictBanner`, `describeDerived`, `saveFailureHint`,
  `isCadApiError`) with no React or three.js dependency, so they are unit
  testable without a browser.

### 4. Verification assets

- `tests/test_cad_document_persistence.py` — 22 service- and store-level tests.
- `webui/tests/cadDocument.test.ts` — 7 unit tests for the UI rules
  (`node --test`, Node 22 type stripping).
- `scripts/verify_cad_document_persistence.py` — standalone three-phase live
  checker (`write`, `verify` after a restart, `reapply`) using only the standard
  library, so the reviewer can re-run the acceptance flow against a real service.
- `cad_service/README.md` — the endpoint, revision and failure-body contract.

## Independent acceptance checks

Both checks were run against a **real uvicorn service** on `127.0.0.1:8010` with
`SZM_CAD_DOCUMENT_DIR=/tmp/szm-doc-live`, restarted between phases so the state
had to come from disk. Full transcripts: `logs/live-*.txt`.

### Check 1 — a stale second editor gets a conflict while the first editor's 6 → 8 mm change persists after restart

*Expected:* editor A saves 6 → 8 mm; editor B, still on revision 1, is refused;
after a restart the stored document is revision 2 with an 8 mm plate thickness.

*Observed* (`logs/live-phase-write.txt`, `logs/live-phase-verify-after-restart.txt`):

```
PASS  create the 6 mm plate fixture
PASS  session A saves 6 -> 8 mm
PASS  session B gets HTTP 409
PASS  conflict names the expected revision
PASS  conflict names the current revision
PASS  conflict offers reload and reapply
PASS  stale write did not change the stored spec
PASS  stored revision is still 2
...  (service restarted)
PASS  saved document reopens after the restart
PASS  revision survived the restart as 2
PASS  plate height survived the restart as 8.0 mm
PASS  material identity survived the restart
PASS  recovered volume is 19200.0 mm^3
19/19 checks passed   (write phase)
8/8 checks passed     (verify phase)
```

The conflict body was
`{"error": "revision_conflict", "expected_revision": 1, "current_revision": 2,
"next_actions": {"reload": …, "reapply": …}}`. The reload path (GET revision 2,
rebuild, measure 19 200 mm³) is exercised in the same phase; the explicit
reapply path is covered by `logs/live-phase-reapply.txt` (save accepted,
`X-SZM-Conflict-Override: true`, audit `strategy=reapply`,
`superseded_revision` recorded) and by the restart check
`logs/live-phase-verify-after-second-restart.txt` (revision 3 survived).

### Check 2 — a failed write or failed geometry build preserves the last valid definition and exposes its revision

*Expected:* the rejection is explicit, the last valid definition stays readable
with its revision, and no staging debris survives.

*Observed* (`logs/live-failure-modes.txt`):

```
unbuildable boolean cut        → HTTP 422 {"error":"geometry_build_failed", …, "current_revision":4}
stored state after rejection   → revision 4 | height 10.0 | derived_results current
read-only document directory   → HTTP 500 {"error":"write_failed", …, "current_revision":4,
                                           "note":"… last valid definition is still on disk …"}
stored state after failed write→ revision 4 | height 10.0 | material MAT-STEEL-STRUCT
directory listing              → <id>.json + .cad-doc-<id>.lock only (no .tmp debris)
```

The in-process tests additionally patch `os.replace` to raise
`OSError(28, "No space left on device")`, assert the record file's SHA-256 is
byte-identical afterwards, and confirm a restarted store still reads revision 1
with the 6 mm spec.

## Commands and exit status

Environment: Python 3.11.2, Node 22.22.3, Linux x86-64 sandbox, no OpenCascade
runtime. Python environment created with
`python3 -m venv .venv && .venv/bin/pip install fastapi uvicorn pydantic numpy trimesh manifold3d shapely httpx pytest`.

| # | Command | Exit | Evidence |
| --- | --- | --- | --- |
| 1 | `python3 scripts/forge_dev.py doctor` | 0 | clean tree at `01ec46730` before work; `cmake`/`ctest` unavailable |
| 2 | `.venv/bin/python -m pytest tests/test_cad_service_contract.py -q` (baseline before changes) | 0 | 8 passed, mesh fallback |
| 2b | catalogue round trip: `POST /cad/standard-part` (hex bolt M8×40) → document create/edit/measure | 0 | covered by `StandardPartDocumentTests`; create validated in ~0.15 s, rename-only edit skips the rebuild (~0.01 s) |
| 3 | `.venv/bin/python -m pytest tests/ -q` | 0 | **34 passed** — `logs/pytest-all.txt` |
| 4 | `.venv/bin/python -m pytest tests/test_cad_document_persistence.py -q` | 0 | **22 passed** — `logs/pytest-persistence.txt` |
| 5 | `.venv/bin/python -m pytest tests/test_cad_service_contract.py -q` | 0 | **8 passed** (schema assertions updated to schema 2) — `logs/pytest-contract.txt` |
| 6 | `node --test webui/tests/cadDocument.test.ts` | 0 | **7 passed** — `logs/webui-unit.txt` |
| 7 | `./webui/node_modules/.bin/tsc -p webui/tsconfig.json --noEmit` | 2 | 14 errors, **identical to the pre-change baseline** (none in changed files) — `logs/tsc-webui.txt` |
| 8 | `npm --prefix webui run build` | 0 | single-file bundle built — `logs/webui-build.txt` |
| 9 | `.venv/bin/python scripts/verify_cad_document_persistence.py --phase write` | 0 | 19/19 — `logs/live-phase-write.txt` |
| 10 | *(restart service)* `… --phase verify --document-id … --expect-revision 2 --expect-height 8` | 0 | 8/8 — `logs/live-phase-verify-after-restart.txt` |
| 11 | `… --phase reapply --document-id …` | 0 | 8/8 — `logs/live-phase-reapply.txt` |
| 12 | *(restart service)* `… --phase verify --expect-revision 4 --expect-height 10` | 0 | 8/8 — `logs/live-phase-verify-after-second-restart.txt` |
| 13 | failure-mode curl transcript (`logs/live-failure-modes.txt`) | 0 | 422 + 500 as above |
| 14 | `.venv/bin/python -m pyflakes cad_service/documents.py cad_service/main.py tests/test_cad_document_persistence.py scripts/verify_cad_document_persistence.py` | 0 | no findings |
| 15 | `git diff --check` | 0 | no whitespace errors |

Exit status 2 for the TypeScript check is the repository's **pre-existing**
condition on `main` (14 errors in `AssemblyBomView`, `KnowledgeGraphExplorer`,
`MechanicalView`, `Viewport3D`); the changed files add none. It is a known
blocker for a full `ui` profile pass, not a result of this change.

## CI status at handoff (not awaited)

GitHub Actions on this branch (`gh run list --branch arena/298c2539-szm-forge`),
observed 12 December 2026 ~09:15 UTC while the repository queue was congested
with several parallel agent branches:

| Workflow | Commit | State |
| --- | --- | --- |
| Verify Engineering Stack | `894de0c85` | **success** |
| SZM Forge Integration Checks | `f58ac852f` | in progress, not awaited |
| Full App Build & Release | `f58ac852f` | in progress, not awaited (the earlier `894de0c85` run was cancelled by the newer push) |
| SZM Forge Pipeline | `f58ac852f` | queued, not awaited |

A green isolated workflow is not acceptance for this card; the reviewer must
rerun the local commands above on the branch head.

## Reused sources, licences and dependencies

- Reused the existing Forge `DocumentStore` on-disk format, revisions and atomic
  write as the assignment requires — no second store was created.
- Reused the existing FastAPI service, its spec models, `_cq_build`/`_build`
  measurement pipeline and export route; no new third-party package, dataset or
  model weight was added. `cad_service/requirements.txt` is unchanged.
- Python standard library additions only: `fcntl` (`msvcrt` fallback),
  `contextlib`. Node test runner only for the UI unit test (no new npm
  dependency; `webui/package.json` and its lockfile are unchanged).
- Upstream notices are unchanged: CadQuery Apache-2.0, OCCT notices,
  manifold3d/trimesh per `cad_service/requirements.txt` header.

## User-facing paths touched

- CAD workbench → parametric document panel (open/save/reopen, conflict banner,
  revision and derived-status line): `webui/src/components/CadWorkbench.tsx`.
- CAD service API: `/cad/documents`, `/cad/documents/{id}`,
  `/cad/documents/{id}/revision`, `/cad/documents/{id}/mesh`,
  `/cad/documents/{id}/mass-properties`.

## Remaining problems and limitations (honest list)

1. **No browser-level verification.** No Chromium/Chrome/Playwright browser is
   available in this sandbox (and the Playwright browser CDN is outside the
   allowed network), so the conflict banner, the auto-open dropdown and the
   reapply button were verified by TypeScript type-check, module unit tests and
   the production build — **not** by clicking through the running dashboard. The
   browser workflow (`new ui` Playwright suite, `webui` has no e2e suite at all)
   is unrun.
2. **Exact kernel path untested here.** OCP/CadQuery cannot import on this host,
   so every measurement above is `triangulated_solid` /
   `mesh_integration`. The B-Rep branch (`_mass_from_brep`, `_cq_build`) shares
   the same routes but was not executed in this session.
3. **The tracked dashboard bundle is not rebuilt.**
   `webui/dist/index.html` is tracked in the repository and was **already out of
   sync with `webui/src` on `main`** (a rebuild of unmodified `main` also changes
   it). Committing that drift would mix unrelated minified output into this
   card, so it was reverted. The release owner must run
   `npm --prefix webui ci && npm --prefix webui run build` when packaging.
4. **Prerequisites are not integrated.** 004, 005 and 008 are separate cards.
   This branch therefore builds on the planning baseline and does not contain
   their kernel qualification, canonical part/revision contract, or project-file
   reference validation. Schema 2 here is a local CAD-document schema, not the
   005 project contract.
5. **No merge semantics.** A stale editor can only reload or overwrite
   explicitly; there is no field-level merge, and `write_audit` keeps only the
   last 20 writes.
6. **Cross-process locking is proven on Linux only.** The `msvcrt` path for
   Windows is implemented but untested; the multiprocessing test is skipped when
   the `fork` start method is unavailable.
7. **Single-directory store.** No network filesystem guarantees, no quotas, no
   per-user isolation and no authentication in front of the CAD service (it
   remains a trusted local service).
8. **Measurement stamps record the source revision, not a content hash** of the
   derived output, and only the latest measurement at the current revision is
   retained.
9. **`list()` still fails as a whole if any record file in the directory is
   corrupt** (pre-existing behaviour, unchanged here). Corrupt staging debris is
   ignored and purged; a corrupt committed record is reported as an error rather
   than silently skipped.

## Reproduction

```bash
git checkout arena/298c2539-szm-forge
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn pydantic numpy trimesh manifold3d shapely httpx pytest
.venv/bin/python -m pytest tests/ -q                 # 34 passed
node --test webui/tests/cadDocument.test.ts          # 7 passed
npm --prefix webui ci && npm --prefix webui run build

# live acceptance flow (three phases, restart the service in between)
SZM_CAD_DOCUMENT_DIR=/tmp/szm-doc-live \
  .venv/bin/uvicorn cad_service.main:app --host 127.0.0.1 --port 8010 &
.venv/bin/python scripts/verify_cad_document_persistence.py --phase write
# stop and restart the service with the same document directory
.venv/bin/python scripts/verify_cad_document_persistence.py --phase verify \
  --document-id <id-from-phase-write> --expect-revision 2 --expect-height 8
.venv/bin/python scripts/verify_cad_document_persistence.py --phase reapply \
  --document-id <id-from-phase-write>
```

## Next owner

Independent reviewer for card 010: rerun commands 3–5 and 9–12 on the branch
head, then decide Accept/Return/Block. The release owner must integrate 004,
005 and 008 before dependent cards (011–016) treat the CAD document record as
the canonical part contract.
