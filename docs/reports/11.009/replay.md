# 11.009 · Replay persistence recovery and stale jobs

**Assignment** 11.009 (batch 11) · **Origin** PERSISTENCE-RECOVERY · **Inputs** 10.009
**Role** Persistence recovery reviewer (report-only: no product files edited)
**Date** 2026-12-20 UTC (original replay) · continued and independently re-run 2026-12-24 UTC · **Report** `docs/reports/11.009/`

## Exact revision under test

| Item | Value |
|---|---|
| Issued product (batch 11) | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` — `python3 -B scripts/plan.py --context 11.009` returns `product_sha` = this SHA (after full-history fetch; `approved_product_sha` `999b7a9d…` was **not** substituted) |
| Original replay | 2026-12-20 on `6515c4fb…`, branch `arena/71126157-szm-forge`, PR #138 head `fa1fd7674c22b99311c21f42dea0142ee6351744` (preserved; its "PREVIEW ONLY" caveat was a shallow-clone artifact — the dispatcher withholds the SHA until history is fetched) |
| Continuation replay | 2026-12-24 on branch `arena/f45801bd-szm-forge` from current `main` `d460619d3b59452c34334a6e7846a3cb313b80fb`; every exercised product/test path is **blob-identical** between `6515c4fb…` and `d460619…` (`git diff` empty), so the issued-product evidence carries over verbatim and was re-measured in full |

Blob identity proof (same blob at issued `6515c4fb…` and at continuation base `d460619…`):

| Path | Blob |
|---|---|
| `cad_service/documents.py` | `d3ce1bc26c3f3296b9d5679416f987b71693d703` |
| `new ui/src/offline/projectPersistence.ts` | `63f3d6655a3a7a95b52665b12b326819f26f4ccd` |
| `new ui/src/offline/partContract.ts` | `f78f635a735c37529b4529e247ffe151c536ba27` |
| `tests/test_cad_document_recovery.py` | `341c078426e54c4e926bfa600b7b143951417b4f` |
| `tests/test_cad_document_persistence.py` | `e72c0ca896ee86b421ba0d171d7b1294ef2caca2` |

**Per-run hash note.** Absolute sha256 values differ between runs because backend saves embed
random document UUIDs and the frontend snapshot embeds `savedAt`. The protocol invariant —
*hash before injection equals hash after injection within the same run, and the reopened
document is the prior revision* — is what is proved. Tables below give the continuation run
(2026-12-24); the original run's values are quoted in `traces.md`.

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

### Hash table (sha256, continuation run 2026-12-24, from the committed harness outputs)

Backend real saves (`store-replay.json`):

| Case | Prior hash | Injected fault | After hash | Preserved | Reopened |
|---|---|---|---|---|---|
| quota_exhaustion | `15708e5d…50f85` | `os.fsync → OSError(28 ENOSPC)` | `15708e5d…50f85` | yes | id match, revision 1, spec 100×60×6, `MAT-STEEL-STRUCT` |
| interrupted_write | `da9b38e9…be5f1` | `os.replace → OSError` before rename | `da9b38e9…be5f1` | yes | id match, revision 1, spec 100×60×6 |
| malformed_storage | `0c4cead9…eff83` | `b"{not json"` then schema 4 JSON | bytes left exactly as injected | n/a (never rewritten) | read refused with visible error; `document schema 4 is newer than supported schema 3` |
| stale_solver_completion | `4f940430…9670` (pre-edit) | `mark_mesh_current(expected_revision=1)` after edit to revision 2 | `6a36fa6f…2466d84` (== committed edit) | yes | id match, revision 2, `derived_mesh.state=invalidated_by_source_revision`, `source_revision=null` |

Original run (2026-12-20) for comparison: quota `f3bbb87c…ab6b725` preserved, interrupt
`4ca4e1fe…4f029ec` preserved, stale committed `29e9bac1…38ff87a` — same outcomes, different
per-run UUIDs.

Frontend real save (`snapshot-replay.json`, continuation baseline hash
`8d9b94242776dfd7da7b517659be53b97b9a898f449dee044fcbf6b8cedbc629`; original run baseline
`5749d71b…9a550`):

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

`traces.md` captures full output of the replay commands for both runs:

| Trace | Command | Result (original 2026-12-20 → continuation 2026-12-24) |
|---|---|---|
| T1 | `pytest -q tests/test_cad_document_recovery.py` (official replay command) | **7 passed → 7 passed** |
| T2 | `python3 -m unittest tests.test_cad_document_recovery -v` (independent runner, no pytest) | **7 OK → 7 OK** |
| T3 | `pytest -q tests/test_cad_document_persistence.py` (surrounding FastAPI suite) | **22 passed → 22 passed** |
| T4 | `vitest run … src/offline/projectPersistence.test.ts src/store/ProjectContext.persistence.test.tsx` (official 10.009 replay command) | **41 passed (2 files) → 41 passed (2 files)** |
| T5 | `replay_store.py`, `replay_snapshot.mjs` (this folder) | exit 0, all cases pass → exit 0, all cases pass |

The continuation session (`arena/f45801bd-szm-forge`, distinct from the original author
session behind PR #138) repeated the corruption and interruption cases from scratch —
acceptance check 1 — on the blob-identical product tree, with identical counts and outcomes.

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

- **Product binding** (resolved): `plan.py --context 11.009` now issues
  `product_sha = 6515c4fb…` (the earlier `null` was the shallow-clone gate). The continuation
  re-ran every command on a tree whose exercised paths are blob-identical to that SHA.
- **Independent acceptance check 1** (done by continuation): a separate session
  (`arena/f45801bd-szm-forge`, not the PR #138 author session) repeated the corruption and
  interruption cases (T1, T2, T5a) on 2026-12-24 with identical results. Final merge still
  requires the delegated integrator's `finish.py` step with an independent reviewer record
  on the shared-login path — never self-approval (see `return.json: remaining`).
- **Independent acceptance check 2** (proved and re-proved): recovery warnings visible and
  prior valid revision never silently discarded — see case tables.
- **CI tooling defect (shared tooling, not product)**: on this ready PR the `tooling` check
  fails in `test_dispatch_is_separate_from_review` (23 != 24 working-commit prompts).
  Root cause: `scripts/plan.py` prompt generation treats a ready return found in the
  *local checkout* as "Published return on main", and `dispatch.snapshot` does the same for
  `--next`; any ready set-11 worker PR therefore fails its own tooling CI (`required-return`
  and `repository-guard` pass). Reproduced locally on this head and on a simulated PR tree;
  baseline `main` passes. Proposed fix (shared paths, for integrator/ops — not applied here
  per report-only scope): `proposed-plan-published-fix.patch` in this folder, verified in a
  disposable worktree with this ready return present (63/63 tooling tests pass). Recovery
  owner: tooling maintainer via a linked ops PR, applied before `finish.py` integration.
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
its base (`6515c4fb…` for PR #138; current `main` for the continuation PR) exactly, with no
product change to undo.
