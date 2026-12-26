# 13B.001 integration progress

## Status and revision

- Issued input/base: `0ce7052bbedc9631c40f22b3e83373360ef70af0`.
- Current main/control at reconciliation: `7cf412734db4bcd447fbc44e3ae3239b4c5f598e`; its `12B.001` report stamp is preserved.
- Sole hosted integration branch/PR: `arena/491067c5-szm-forge` / PR #216, still draft while checks and independent review are pending.
- Product checkpoint: `c3ca335fa7fa1170ad948b36b08cbddeaf7328ce` (`[13B.001] Reconcile combined batch product`). Worker-report reconciliation is the next report-only commit; the final tested SHA will be stamped in `return.json` after the final run.
- Original worker JSON reports are preserved under `docs/reports/13B.001/evidence/worker-return-*.original.json`; the original integration checkpoint is `integration-return.original.json`.

## Worker reconciliation

| ID | Worker PR / original tested head | Combined disposition |
|---|---|---|
| 13.001 | #191 / `8408f2696ed2b1d947a5627ff32bf2e07c3f96f8` | Family/occurrence product and evidence merged. The proposed store hunk was applied once with the 13.003 assetRefs hooks. Original patch SHA-256 `a1507f227ebf11b14f18f208977e2a8e71985064446090b6b8fac1950419fca2`; whitespace-only normalized patch SHA-256 `c31bb7b7bac1aee3c38a60878075f158eb18f93272f5662fcfafb84a71435fc6`. The normalized patch was applied to the original base and produced byte-identical `ProjectContext.tsx` output. |
| 13.002 | #190 / `487254b06bfa3a30feda7e7677664bd51693069f` | Workshop binding patch applied once. Mesh and exact CAD cube replays, full Workshop/webui builds, and CAD-backed Chromium workflow passed. The original worker `[integration]` row is preserved in the original report and is not falsely marked complete; combined review/merge remains in this B report. |
| 13.003 | #193 / `d46bdcf592e8108e1fc5d46979e19fd3fcdd2e6d` | Asset bundle/reference product and evidence merged. The unchanged `registration.patch` was checked and applied on its issued base `7eba4da4d17e317cf725381fb25022b128dc5ca4`; it was not reapplied to the combined tree. The manual port has the same assetRefs encode/decode hooks and coexists with families. Combined storage and separate-process replay passed. |

All three reconciled worker reports use the issued input as `base`, retain their original tested heads for ancestry, and contain passing combined rows. The original reports and worker branches remain available for provenance and rollback.

## Measured combined results

Commands were run from the repository root with isolated pinned mesh/exact environments; raw logs are outside the source tree.

- **13.001:** focused TypeScript replay 64 passed; family/document/asset Python selection 75 passed plus 5 subtests; exact CAD/document/family selection 115 passed plus 12 subtests; C++ family 41 checks and mechanical library 425 checks, zero failures. Fixture regeneration was identical (`fk1-90d37695a73b19ed`, `fk1-786b53ee1ff607f7`).
- **13.002:** real mesh route returned 1000 mm³ and 0.00785 kg at 7,850 kg/m³ or 7.85 g/cm³, 0.0027 kg at 2,700 kg/m³, and unavailable mass with 1,000 mm³ retained when density was missing. Exact CadQuery/OCP returned `exact_brep`, 1000.0 mm³ and 0.00785 kg. Negative density returned HTTP 422 and a valid retry returned 0.00785 kg.
- **13.003:** combined clean-copy replay passed 34 storage tests plus separate-process write/read. Surrounding asset suite: 122 passed, 13 existing optional skips. Restricted nested texture bytes/marker were absent from the ZIP; allowed bytes restored by hash; substituted bytes invalidated both solves while the occurrence pose stayed `[0.1, 0, 0]` m with identity rotation and unit scale. Independent canonical digest: `8475173037b3231834eb0db3615a7a20eb09e87b6a5ce74567603ab6e5ec94fc`.
- **Workshop/dashboard:** `new ui` full suite 60 files, 516 passed, 1 skipped; TypeScript and production build passed. `webui` catalogue 9 passed, typecheck and production build passed.
- **CAD workflows:** exact pinned CadQuery/OCP suite 232 passed plus 327 subtests; separate mesh suite 224 passed, 8 exact-only skips, plus 327 subtests. The exact capability probe passed shape creation and STEP round-trip. The exact runtime used the documented headless GL stub; visualization was not claimed.
- **Browser:** real Chromium with WebGL2 and the real manifold CAD sidecar: 21 passed, 3 existing skips across 24 tests. This includes asset insertion/save/reopen, denied insertion, project persistence, material/BOM workflows, and the intentional hidden-action red control.
- **Repository/native:** `git diff --check origin/main...HEAD` clean; repository unittest suite 56 tests OK; TypeScript checking clean; focused native family/mechanical checks passed.

## Negative controls and retention

- Future `assetRefs.contractVersion=2` is rejected as unsupported; the previous recovery snapshot and live families/assets remain unchanged. New Project clears both optional sections.
- Invalid family revisions retain the original file and name affected occurrence IDs.
- Negative density returns HTTP 422; the last valid mass result remains available.
- A hidden Save action produces the intended red engineering-starter gate without changing project state.

## Limitations and next safe action

- The sandbox provides CPython 3.11.2, while the pinned CAD requirements declare Python 3.12 qualification. Isolated pinned mesh/exact environments passed on 3.11.2; an attempted Python 3.12 download was blocked by the release-asset host. The repository Python 3.12 CI must confirm the declared runtime.
- Full desktop `cmake`/`ctest` and physical-device trials were not available (`cmake` is absent); focused native, exact/mesh CAD and real browser checks were run instead. Supplier-data and physical qualification are not claimed.
- Next: commit the worker-report reconciliation, rerun the final combined checks on that exact head, stamp `13B.001`, push PR #216, obtain a genuinely independent review, watch CI, and only then use the delegated merge procedure. After merge verify `plan.py --next` issues execution batch 14.
