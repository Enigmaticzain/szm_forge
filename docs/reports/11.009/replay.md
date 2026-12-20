# 11.009 · Replay persistence recovery and stale jobs

**Assignment** 11.009 (batch 11) · **Origin** PERSISTENCE-RECOVERY · **Inputs** 10.009
**Role** Persistence recovery reviewer (report-only: no product files edited)
**Date** 2026-12-20 UTC · **Report** `docs/reports/11.009/`

## Exact revision under test

| Item | Value |
|---|---|
| Product tree tested | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (current `origin/main`, "Add files via upload") |
| Tree state | clean worktree; replay run before any report-only commit |
| Branch / PR | `arena/71126157-szm-forge` → `main`, draft PR titled `[11.009] …` |
| Plan dispatch | `python3 -B scripts/plan.py --context 11.009` returns `product_sha: null` — **PREVIEW ONLY** |

**Product-SHA caveat (read first).** The live dispatcher issues no working product SHA for
batch 11 ("Finish execution batch 10B and publish its tested product, or supply the owner's
working SHA with --base"). No 10B handoff is published (`scripts/returns.py board`:
`Published handoffs: 0. Next: 10B.`). This replay therefore ran against the repository's
current product tree (`6515c4fb…`, the base of this branch) rather than an issued batch-11
product. The evidence below is bound to `6515c4fb…`. Per AGENTS.md this must be replayed
(cheap: the commands are in `traces.md`) on the issued product SHA when 10B publishes, or on
an owner-supplied `--base`, before this report can support acceptance. `approved_product_sha`
was **not** substituted (AGENTS.md: "Never substitute approved_product_sha").

## Outcome

All four brief cases were injected independently against **real saves** and pass:

1. **Malformed storage** — corrupt bytes and a future schema are refused with a visible
   error/warning and are never rewritten; the valid prior revision is never silently discarded.
2. **Interruption** — a failed atomic replace (backend) and a failed staged encode (frontend)
   leave the prior saved document byte-identical (sha256 unchanged) with no temp leftovers.
3. **Dangling references** — a mate pointing at a missing part is rejected by name before any
   storage write; the previous recovery snapshot is preserved.
4. **Stale solver completion** — a late mesh job for an edited revision is rejected
   (`RevisionConflict`), legacy solver rows are dropped on open, and a result keyed to a stale
   `shapeRevision` fails `isResultCurrent`. Late stale output is rejected; the latest valid
   state survives.

**Proved (brief's proof obligation):** *a valid prior revision is recoverable* — in every
non-malformed case the reopened document is exactly the prior revision (hash-identical bytes,
same ID, same revision, same units, same materials); *late stale output is rejected* — see
case 4. *Recovery warnings are visible* — every failure surfaces an explicit message
(`"…The previous recovery snapshot was preserved."`, `"Saved project was corrupted…"`,
`"Saved project schema v999 unsupported…"`); nothing is discarded silently.

## Replay protocol (as issued)

1. **Hash the prior saved document.** sha256 of the real saved bytes (backend JSON file;
   frontend localStorage snapshot) before each injection — recorded per case.
2. **Inject each recovery case independently.** One fresh real save per case, one fault each.
3. **Compare reopened units, IDs and revisions.** After recovery, reopen and compare.

Harnesses (report-only, in this folder; product code runs unmodified):

| Harness | Drives | Output |
|---|---|---|
| `replay_store.py` | real `cad_service/documents.py · DocumentStore` on temp files | `store-replay.json` |
| `replay_snapshot.mjs` | real `new ui/src/offline/projectPersistence.ts` + `partContract.ts`, bundled unmodified via the installed esbuild, real localStorage shim | `snapshot-replay.json` |

### Hash table (sha256, from the harness outputs)

Backend real saves (`store-replay.json`):

| Case | Prior hash | Injected fault | After hash | Preserved | Reopened |
|---|---|---|---|---|---|
| quota_exhaustion | `f3bbb87c…ab6b725` | `os.fsync → OSError(28 ENOSPC)` | `f3bbb87c…ab6b725` | yes | id match, revision 1, spec 100×60×6, `MAT-STEEL-STRUCT` |
| interrupted_write | `4ca4e1fe…4f029ec` | `os.replace → OSError` before rename | `4ca4e1fe…4f029ec` | yes | id match, revision 1, spec 100×60×6 |
| malformed_storage | `29dab628…f9bce0fc` | `b"{not json"` then schema 4 JSON | bytes left exactly as injected | n/a (never rewritten) | read refused with visible error; `document schema 4 is newer than supported schema 3` |
| stale_solver_completion | `cd08c1d6…3a9d49` (pre-edit) | `mark_mesh_current(expected_revision=1)` after edit to revision 2 | `29e9bac1…38ff87a` (== committed edit) | yes | id match, revision 2, `derived_mesh.state=invalidated_by_source_revision`, `source_revision=null` |

Frontend real save (`snapshot-replay.json`, baseline hash
`5749d71b1a1eefd69fcab42f256175471e5e7ab60d8f9a4998f04eb422f9a550`):

| Case | Injected fault | After hash | Preserved | Signal |
|---|---|---|---|---|
| baseline_real_save | — | `5749d71b…9a550` | — | reopened units `['mm','m']`, ids `['manual','imported']`, definition `shapeRevision=1`, occurrence `revision=1` |
| quota_exhaustion | `setItem → QuotaExceededError` | `5749d71b…9a550` | yes | `ok:false`, error names quota, prior snapshot loads intact |
| dangling_reference | mate `mate-1 → missing-part` | `5749d71b…9a550` | yes | error names `mate-1` and "missing part"; snapshot untouched |
| interrupted_serialization | geometry without positions fails staged encode | `5749d71b…9a550` | yes | no storage write occurred; reopened ids unchanged |
| malformed_storage | `restoreProjectFile('{not json')`, version-999 snapshot | `5749d71b…9a550` | yes | visible warnings "Saved project was corrupted…", "Saved project schema v999 unsupported…"; prior snapshot preserved |
| stale_solver_completion | legacy solver rows in portable file; result keyed to `shapeRevision 999`; late placement job | `5749d71b…9a550` | yes | `parts` dropped on open; stale result fails `isResultCurrent`, current passes; moved occurrence `revision=2`, sibling stays `revision=1`, definitions identity kept |

Units/IDs/revisions comparison (step 3 of the protocol) is recorded verbatim in
`snapshot-replay.json` (`reopened_units`, `reopened_ids`,
`reopened_definition_revisions`, `reopened_occurrence_revisions`) and in every backend case
(`reopened_id_matches`, `reopened_revision`, `reopened_material_id`).

## Independent product suites (traces)

`traces.md` captures full output of the replay commands:

| Trace | Command | Result |
|---|---|---|
| T1 | `pytest -q tests/test_cad_document_recovery.py` (official replay command) | **7 passed** |
| T2 | `python3 -m unittest tests.test_cad_document_recovery -v` (independent runner, no pytest) | **7 OK** |
| T3 | `pytest -q tests/test_cad_document_persistence.py` (surrounding FastAPI suite) | **22 passed** |
| T4 | `vitest run … src/offline/projectPersistence.test.ts src/store/ProjectContext.persistence.test.tsx` (official 10.009 replay command) | **41 passed (2 files)** |
| T5 | `replay_store.py`, `replay_snapshot.mjs` (this folder) | exit 0, all cases pass |

Negative controls (failing inputs that must be refused) are the injections themselves:
corrupt bytes, future schema, ENOSPC, failed rename, orphaned mate, non-finite/geometry-less
encode, stale mesh stamp, stale result key, invalid unit tag (`'inch'` rejected — T4 suite).

## Reuse and rights

Per the skill `szm-feature-reconstruction` the pinned implementations were fetched at the
pinned revision and verified with `git hash-object` against `docs/engineering/REUSE.md`:

| Pinned source | Blob (expected = REUSE.md) | Verified | Terms | Use here |
|---|---|---|---|---|
| playwright `page.ts · locator` @ `bc164873ac80…` | `a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01` | exact match | Apache-2.0 | inspected only: stable-locator pattern for replay drivers; **no code copied** (report-only task) |
| playwright `tracing.ts · start` @ `bc164873ac80…` | `f4152f85eacf68f6f983959e10ed1553f24a55e0` | exact match | Apache-2.0 | inspected only: start/stop trace discipline informs `traces.md` capture; **no code copied** |

Reused product implementations (owned, exercised read-only): `cad_service/documents.py`
(`DocumentStore.create/update/get/mark_mesh_current`), `new ui/src/offline/projectPersistence.ts`
(`persistProject/loadPersistedProject/restoreProjectFile/findDanglingJointEndpoint`),
`new ui/src/offline/partContract.ts` (`contractFromSceneShapes/resultKeyFor/isResultCurrent/
updateOccurrencePlacement`). No product file, test, fixture, registry or shared file was
modified — `git status` shows only `docs/reports/11.009/**`.

## Skills used

- **szm-feature-reconstruction** (`.agents/skills/szm-feature-reconstruction/SKILL.md`):
  traced the production save/reopen path (command → `DocumentStore`/`localStorage` snapshot →
  reopen), verified pinned blobs with `git hash-object`, exercised the smallest compatible
  product surface with differential injections (one fault at a time) and recorded the failing
  control in each case.
- **review-changes** (`.claude/skills/review-changes/skill.md`): risk-ordered review of the
  recovery paths (highest risk = the replacement boundary: `os.replace`, `localStorage.setItem`,
  `restoreProjectFile`'s staged encode). The optional knowledge graph is unavailable in this
  environment; callers were traced with `git grep` per AGENTS.md fallback.

## Limits and open items

- **Product binding** (blocking): evidence is bound to `6515c4fb…`; rerun `traces.md`
  commands on the issued batch-11 product SHA when 10B publishes (or on an owner-supplied
  `--base`). Field `tested` must be updated to that SHA at rerun.
- **Independent acceptance check 1** (not run, by design): "A separate reviewer repeats
  corruption and interruption cases" — send the exact tested revision to a separate reviewer
  (T1, T2 and T5a cover corruption and interruption).
- **Independent acceptance check 2** (proved here): recovery warnings visible and prior valid
  revision never silently discarded — see case tables.
- Backend `mark_mesh_current` staleness and frontend `isResultCurrent`/drop-on-open cover the
  two solver-delivery surfaces that exist at this revision; the in-flight job scheduler
  (out-of-order solve completion, reset discard) is covered by the T4 suite test
  "keeps the latest structural result when solves finish out of order and discards results
  after reset" (passed, not re-injected by the harnesses).
- 10.009's noted integration gap still applies upstream: the checkout has no owner-provided
  combined Set 9 handoff to compare against (PR #100 notes the same).

## Resume / rollback

Resume: `python3 -B docs/reports/11.009/replay_store.py` and
`node docs/reports/11.009/replay_snapshot.mjs` from the product root (deps: stdlib Python3,
`new ui` npm install with `--ignore-scripts` for the esbuild bundle; venv with pytest+fastapi
0.165.2+numpy+trimesh+shapely for T1/T3). Rollback: this PR adds only
`docs/reports/11.009/**` — closing the PR or reverting its commits returns the repository to
`6515c4fb…` exactly.
