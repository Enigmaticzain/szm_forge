# 11.009 replay traces

Recorded 2026-12-20 (UTC) against the exact product revision named in replay.md.
Environment: Linux x86_64, CPython 3.11.2, Node v22.22.3, vitest 4.1.10 (resolved by new ui npm install).
Python replay venv /tmp/szm-replay-venv: pytest 9.2.0; fastapi 0.165.2 (pinned to cad_service/requirements.txt); numpy/trimesh/shapely/mapbox-earcut/manifold3d wheels from PyPI.

## T1 — recovery suite, official replay command (pytest)
```
$ /tmp/szm-replay-venv/bin/python -B -m pytest -q tests/test_cad_document_recovery.py -p no:cacheprovider
.......                                                                  [100%]
7 passed in 0.05s
exit=0
```

## T2 — same recovery suite, independent second runner (stdlib unittest, no pytest)
```
$ python3 -B -m unittest tests.test_cad_document_recovery -v
test_corrupt_and_future_schema_documents_are_rejected_without_rewrite (tests.test_cad_document_recovery.CadDocumentRecoveryTests.test_corrupt_and_future_schema_documents_are_rejected_without_rewrite) ... ok
test_derived_mesh_stays_stale_after_edit_semantic_undo_and_reopen (tests.test_cad_document_recovery.CadDocumentRecoveryTests.test_derived_mesh_stays_stale_after_edit_semantic_undo_and_reopen) ... ok
test_interrupted_atomic_write_preserves_previous_bytes_and_revision (tests.test_cad_document_recovery.CadDocumentRecoveryTests.test_interrupted_atomic_write_preserves_previous_bytes_and_revision) ... ok
test_legacy_schema_migrates_and_invalidates_derived_mesh (tests.test_cad_document_recovery.CadDocumentRecoveryTests.test_legacy_schema_migrates_and_invalidates_derived_mesh) ... ok
test_delayed_stale_mesh_job_cannot_stamp_an_edited_revision_current (tests.test_cad_document_recovery.InterruptedWriteTests.test_delayed_stale_mesh_job_cannot_stamp_an_edited_revision_current) ... ok
test_quota_and_non_finite_encoding_failures_keep_last_complete_document (tests.test_cad_document_recovery.InterruptedWriteTests.test_quota_and_non_finite_encoding_failures_keep_last_complete_document) ... ok
test_write_interruption_before_replace_preserves_previous_bytes_and_reopens (tests.test_cad_document_recovery.InterruptedWriteTests.test_write_interruption_before_replace_preserves_previous_bytes_and_reopens) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.028s

OK
exit=0
```

## T3 — surrounding persistence suite (FastAPI document API, real temp-file saves)
```
$ /tmp/szm-replay-venv/bin/python -B -m pytest -q tests/test_cad_document_persistence.py -p no:cacheprovider
......................                                                   [100%]
=============================== warnings summary ===============================
../../../tmp/szm-replay-venv/lib/python3.11/site-packages/fastapi/testclient.py:1
  /tmp/szm-replay-venv/lib/python3.11/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
22 passed, 1 warning in 1.57s
exit=0
```

## T4 — frontend persistence replay (real localStorage saves in jsdom; official 10.009 replay command)
```
$ cd "new ui" && node_modules/.bin/vitest run --pool=forks --maxWorkers=1 --no-file-parallelism src/offline/projectPersistence.test.ts src/store/ProjectContext.persistence.test.tsx

 RUN  v4.1.10 /home/user/szm_forge/new ui

 ✓ src/store/ProjectContext.persistence.test.tsx (14 tests) 113ms
 ✓ src/offline/projectPersistence.test.ts (27 tests) 33ms

 Test Files  2 passed (2)
      Tests  41 passed (41)
   Start at  11:11:37
   Duration  2.33s (transform 350ms, setup 0ms, import 599ms, tests 146ms, environment 1.31s)

exit=0
```

## T5 — 11.009 injection harnesses (protocol: hash prior save -> inject one case -> compare reopened units/IDs/revisions)
```
$ python3 -B docs/reports/11.009/replay_store.py > docs/reports/11.009/store-replay.json
exit=0
$ node docs/reports/11.009/replay_snapshot.mjs > docs/reports/11.009/snapshot-replay.json
exit=0
```

Full per-case hashes and reopened values: store-replay.json, snapshot-replay.json.

---

## Continuation re-run — 2026-12-24 (independent repetition, acceptance check 1)

Run by the continuation session on branch `arena/f45801bd-szm-forge` (base `main`
`d460619d…`); all exercised product/test paths blob-identical to issued `6515c4fb…` (see
replay.md). Environment: Linux x86_64, CPython 3.11.2, Node v22.22.3, vitest 4.1.10;
fresh venv `/tmp/szm-replay-venv` (pytest 9.2.0, fastapi 0.165.2, httpx, numpy, trimesh,
shapely, mapbox-earcut, manifold3d); `new ui` npm install `--ignore-scripts`.

```
$ /tmp/szm-replay-venv/bin/python -B -m pytest -q tests/test_cad_document_recovery.py -p no:cacheprovider
.......                                                                  [100%]
7 passed in 0.07s
exit=0

$ python3 -B -m unittest tests.test_cad_document_recovery -v
Ran 7 tests in 0.032s
OK
exit=0

$ /tmp/szm-replay-venv/bin/python -B -m pytest -q tests/test_cad_document_persistence.py -p no:cacheprovider
22 passed, 1 warning in 1.86s   (same StarletteDeprecationWarning as T3 above)
exit=0

$ cd "new ui" && node_modules/.bin/vitest run --pool=forks --maxWorkers=1 --no-file-parallelism src/offline/projectPersistence.test.ts src/store/ProjectContext.persistence.test.tsx
 ✓ src/offline/projectPersistence.test.ts (27 tests)
 ✓ src/store/ProjectContext.persistence.test.tsx (14 tests)
 Test Files  2 passed (2)
      Tests  41 passed (41)
exit=0

$ python3 -B docs/reports/11.009/replay_store.py > docs/reports/11.009/store-replay.json
exit=0   (all_hashes_preserved=true; stale error: "mesh source revision is stale: expected revision 1; current revision is 2")
$ node docs/reports/11.009/replay_snapshot.mjs > docs/reports/11.009/snapshot-replay.json
exit=0   (all_cases_pass=true)

$ gh api "repos/microsoft/playwright/contents/packages/playwright-core/src/client/page.ts?ref=bc164873ac80976fdef1f27fa9ca05a376ab712b" --jq .sha
a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01
$ gh api "repos/microsoft/playwright/contents/packages/playwright-core/src/client/tracing.ts?ref=bc164873ac80976fdef1f27fa9ca05a376ab712b" --jq .sha
f4152f85eacf68f6f983959e10ed1553f24a55e0
(both exactly the blobs recorded in docs/engineering/REUSE.md; Apache-2.0; inspected only)

$ python3 -B scripts/plan.py --context 11.009   (after git fetch --unshallow)
product_sha = 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd   (issued batch-11 product; approved_product_sha 999b7a9d… not substituted)
```

Per-run hashes differ from the original run (random document UUIDs; snapshot `savedAt`);
within-run before/after equality and all reopened units/IDs/revisions match. Committed
`store-replay.json`/`snapshot-replay.json` are this run's outputs.
