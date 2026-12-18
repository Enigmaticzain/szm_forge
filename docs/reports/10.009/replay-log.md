# 10.009 · Recovery replay

## Revision and scope

- GitHub tracking: [PR #100](https://github.com/Enigmaticzain/szm_forge/pull/100) · [issue #101](https://github.com/Enigmaticzain/szm_forge/issues/101).
- Issued base: `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (`main`); working branch: `arena/aa069599-szm-forge`.
- The changes in this report are an uncommitted worktree overlay on that base; there is not yet a commit SHA for the overlay.
- Changed production paths: `new ui/src/offline/projectPersistence.ts` and `cad_service/documents.py` (the latter is an out-of-scope proposed shared-writer patch).
- Regression paths: `new ui/src/offline/projectPersistence.test.ts`, `new ui/src/store/ProjectContext.persistence.test.tsx`, and `tests/test_cad_document_recovery.py`.

**Handoff gap:** the local Set 9 tree contains only `9.001.md`; no owner-provided combined Set 9 handoff SHA/report is present. The issued checkout is the stated base, not evidence that the Set 9 drawing work has been integrated. Set 10 integration must compare this overlay to the missing combined handoff before promotion.

## Reproduction and change

Before the change, autosave attempted a second, mesh-stripped write after the full write threw. That path could replace the last complete recovery snapshot with a degraded version. Project decoding validated record shapes and duplicate IDs, but did not reject dangling `bodyJoints` or structural-member attachment references. `DocumentStore._write` already used a temporary file and `os.replace`, but streamed JSON serialization into the temporary file and did not fsync the containing directory after rename.

The overlay now stages and strictly validates a complete UI snapshot before one `localStorage.setItem`. Quota/storage failure returns an error and leaves the previous snapshot intact; it does not retry with less authored geometry. Strict validation checks member attachment and mate endpoints by stable IDs. Portable export uses the same validation before returning bytes. Solver rows remain excluded from autosaves; no computed value is made current by copying a revision.

The CAD service writer now serializes the candidate in memory before creating a temporary file, flushes and fsyncs the file, atomically replaces the target, then fsyncs the containing directory. No new persistence API or schema was introduced.

## Evidence

Commands run from the product root (UI command runs from `new ui`):

```sh
.venv/bin/python -B -m pytest -q tests/test_cad_document_recovery.py
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/projectPersistence.test.ts src/store/ProjectContext.persistence.test.tsx)
(cd "new ui" && npm test)
(cd "new ui" && node_modules/.bin/tsc --noEmit)
(cd "new ui" && npm run build)
```

Results:

- Python recovery tests: **3 passed, 0 skipped**.
- Focused UI persistence and provider tests: **21 passed, 0 skipped** across 2 files.
- Full UI Vitest suite (`npm test`): **142 passed, 0 skipped** across 22 files.
- TypeScript: passed.
- Production build: passed (Vite emitted the existing unresolved `/grid-pattern.svg` and `occt-import-js` browser externalization warnings).
- `git diff --check`: passed.

Replayed behaviors and asserted values:

- **Interruption before replacement:** patched `os.replace` to fail. The prior CAD-document SHA-256 was unchanged; a fresh `DocumentStore` reopened revision 1 with dimensions 100 × 60 × 6 mm and the same material ID; no temp file remained.
- **Quota / serialization failure:** simulated `ENOSPC` at file fsync and non-finite JSON. Both left the prior CAD-document hash and revision 1 unchanged. In the browser, a rejected quota write kept the exact old localStorage snapshot string and old part ID.
- **Rejected input:** a mate to a missing part was refused before storage replacement; the React provider retained its prior live part and recovery snapshot. The codec also rejects malformed portable input.
- **Successful reopen:** the existing portable round-trip test checks SI-sized geometry, material, joint ID, and both persistent part references; the context test reopens the imported project.
- **Stale job:** an expected-revision-1 mesh job after an edit to revision 2 was rejected; reopening retained the revision-2 dimensions and invalidated mesh state. Existing provider coverage also delivers structural solves out of order and after reset; only the latest valid result survives.

No independent reviewer replay has been performed. The tests are local automated evidence, not a clean-state independent acceptance.

## Reuse decision and skill action

Used `szm-feature-reconstruction` to trace `ProjectProvider` hydration/autosave and project-file replacement through `persistProject`, `encodeProjectFile`, `restoreProjectFile`, and `DocumentStore._write`; captured the lossy retry, missing reference checks, and pre-rename failure boundary before editing. The production writer remains the existing `DocumentStore._write` API, and the UI remains on the existing browser storage API.

The plan cites FreeCAD `Document::undo` (LGPL-2.1 per the source ledger) and SQLite `sqlite3_backup` (SQLite public-domain notice). Neither implementation was copied or linked: these paths use a single staged snapshot and atomic replace rather than a document undo engine or SQLite backup. The pinned historical source revision is not present in this shallow product checkout for an independent blob recheck. No third-party source code or license obligations were added. Do not treat the existing test/codec as evidence of FreeCAD behavior.

## Remaining gaps and integration

- The issued tree's `SceneObject` does not declare a source-unit tag; its position and size are numeric values, and the UI project codec has no source-unit field. CAD document specs use millimetre-valued dimensions by contract. This overlay does not invent a unit tag or claim that a source-unit tag round-trips. The Set 9 combined handoff (or an owner-approved contract) is needed to identify the newer unit representation and add its exact regression.
- The tests prove stable mate-ID round-trip and reject dangling endpoints, but the issued editor's mate model is the existing `Joint` record. Compare its shape against the combined handoff before asserting parity with newer persistent mate IDs.
- `cad_service/documents.py` is outside 10.009's listed scope. The integrator should retain/replay the proposed atomic-write hunk only if it composes with the combined document schema; no endpoint registration is required. The UI codec and context are already wired through `ProjectProvider`; the new tests require no app registration.
- Required replay on the actual combined Set 9 SHA and independent clean-state acceptance remain open. Preserve the existing migration reader and run the combined recovery/UI suite after integration.
