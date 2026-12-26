# 13B.001 integration progress

## Status and revision

- Issued input/base: `0ce7052bbedc9631c40f22b3e83373360ef70af0`.
- Current main/control at reconciliation: `7cf412734db4bcd447fbc44e3ae3239b4c5f598e`; its `12B.001` report stamp is preserved.
- Sole hosted integration branch/PR: `arena/491067c5-szm-forge` / PR #216, **draft and blocked** pending genuinely independent review; the scoped live integration is verified.
- Current product checkpoint: `f7a465eb40999f49bbabb1d38fdc0a6663d806de` (`[13B.001] Wire receipt-bound project transfer preview`). It descends from the prior combined product `b5165254bb307fe4eff4f5517e931f7ffc3f2b05`, which descends from `c3ca335fa7fa1170ad948b36b08cbddeaf7328ce` and report reconciliation `0fd9ca1c8`.
- Original worker JSON reports are preserved under `docs/reports/13B.001/evidence/worker-return-*.original.json`; the original integration checkpoint is `integration-return.original.json`.

## Worker reconciliation

| ID | Worker PR / original tested head | Combined disposition |
|---|---|---|
| 13.001 | #191 / `8408f2696ed2b1d947a5627ff32bf2e07c3f96f8` | Family/occurrence product and evidence merged. The proposed store hunk was applied once with the 13.003 assetRefs hooks. Original patch SHA-256 `a1507f227ebf11b14f18f208977e2a8e71985064446090b6b8fac1950419fca2`; whitespace-only normalized patch SHA-256 `c31bb7b7bac1aee3c38a60878075f158eb18f93272f5662fcfafb84a71435fc6`. The normalized patch was applied to the original base and produced byte-identical `ProjectContext.tsx` output. A later preset-reset regression was fixed separately in `b5165254b`. |
| 13.002 | #190 / `487254b06bfa3a30feda7e7677664bd51693069f` | Workshop binding patch applied once. Mesh and exact CAD cube replays, full Workshop/webui builds, and CAD-backed Chromium workflow passed on the final product. The original worker `[integration]` row is preserved in the original report and is not falsely marked complete; combined review/merge remains in this B report. |
| 13.003 | #193 / `d46bdcf592e8108e1fc5d46979e19fd3fcdd2e6d` | Asset bundle/reference product and evidence merged. The unchanged `registration.patch` was checked and applied on its issued base `7eba4da4d17e317cf725381fb25022b128dc5ca4`; it was not reapplied to the combined tree. The manual port has the same assetRefs encode/decode hooks and coexists with families. Combined storage and separate-process replay passed. |

All three reconciled worker reports use the issued input as `base`, retain their original tested heads for ancestry, and contain passing combined rows for the scoped library/codec work. The original reports and worker branches remain available for provenance and rollback.

## Measured combined results

Commands were run from the repository root with isolated pinned mesh/exact environments; raw logs are outside the source tree. Final product checks below ran on `f7a465eb4`; the unchanged earlier CAD/native measurements are retained with their product identity in `return.json`. Subsequent report-only edits do not alter product code.

- **13.001:** final focused family/asset/persistence/material replay 68 passed; family/document/asset Python selection 75 passed plus 5 subtests; C++ family 41 checks and mechanical library 425 checks, zero failures. Fixture regeneration was identical (`fk1-90d37695a73b19ed`, `fk1-786b53ee1ff607f7`).
- **13.002:** real mesh route returned 1000 mm³ and 0.00785 kg at 7,850 kg/m³ or 7.85 g/cm³, 0.0027 kg at 2,700 kg/m³, and unavailable mass with 1,000 mm³ retained when density was missing. Exact CadQuery/OCP returned `exact_brep`, 1000.0 mm³ and 0.00785 kg. Negative density returned HTTP 422 and a valid retry returned 0.00785 kg.
- **13.003:** combined clean-copy replay passed 34 storage tests plus separate-process write/read on the earlier product. The final `f7a465eb4` asset/adapters selection passed **125 tests with 13 existing optional skips**. It now includes the registered transfer-preview route, receipt/hash-bound staging, denial/substitution/route regressions, strict assetRefs occurrence persistence, visible preview, shelf insertion/undo, and mocked backend proxy forwarding. An invalid receipt returns 422 without exposed bytes and an immediate valid retry returns the identical good preview. The earlier restricted-byte ZIP behavior remains recorded in `evidence/integration-audit-2026-12-26.txt`; canonical digest: `8475173037b3231834eb0db3615a7a20eb09e87b6a5ce74567603ab6e5ec94fc`.
- **Workshop/dashboard:** final `new ui` full suite **61 files, 523 passed, 1 skipped**; TypeScript and production build passed. The separately measured dashboard catalogue remains **9 passed**, with typecheck and production build passed.
- **CAD workflows:** exact pinned CadQuery/OCP suite 232 passed plus 327 subtests; separate mesh suite 224 passed, 8 exact-only skips, plus 327 subtests. The exact capability probe passed shape creation and STEP round-trip. The exact runtime used the documented headless GL stub; visualization was not claimed.
- **Browser:** final real Chromium with WebGL2 and the real manifold CAD sidecar: **22 passed, 3 existing skips across 25 tests**. This includes asset insertion/undo/save/reopen `assetRefs`, denied insertion, failed-refresh retention, project persistence, material/BOM workflows, and the intentional hidden-action red control.
- **Backend/repository/native:** final mocked backend proxy suite **13 passed**; `git diff --check` clean; repository unittest suite **56 tests OK**; TypeScript checking and focused native family/mechanical checks passed.

## Negative controls and retention

- The new preset regression failed before the fix: after loading a structural preset, exported `families` was still defined. `b5165254b` clears family and asset sections on preset load; the focused test and full Workshop suite now pass.
- Future `assetRefs.contractVersion=2` is rejected as unsupported; the previous recovery snapshot and live families/assets remain unchanged. New Project and preset replacement clear both optional sections.
- Invalid family revisions retain the original file and name affected occurrence IDs.
- Negative density returns HTTP 422; the last valid mass result remains available.
- A hidden Save action produces the intended red engineering-starter gate without changing project state.

## Resolved handoff and remaining limitations

- `f7a465eb4` completes the scoped user-facing transfer-preview integration: the normal application exposes a visible preview, persistent asset occurrences and transactional insertion/undo; `/api/assets/transfer-preview` resolves staged receipt bytes by verified digest, and the Node backend forwards the request. Malformed preview responses and partial receipt/record insertions fail closed.
- **Live integration passed.** After installing the isolated environment's missing `requests` dependency, real `ai_service.main` mounted the route and returned the expected 422 for an invalid payload. A temporary owned SDF receipt staged through Node returned 200; direct and Node-proxied previews both returned identical 200 JSON; invalid `contractVersion=2` returned 422; valid retry returned the identical preview. The undeclared mesh remained permission `unknown` and no payload bytes were disclosed. Receipt `f8660755bcd44760a55f50d3b7c2c2b0` and temporary source `/tmp/szm-live-preview-g3yhgey1` are recorded in `evidence/safe-preview-final-2026-12-26.txt`.
- Build Full App, tooling, verify-group2 and verify-stack hosted checks passed on report head `b6275002c`. The integration return stays **blocked** pending genuinely independent review; the PR has no reviews and remains draft.
- The sandbox provides CPython 3.11.2, while the pinned CAD requirements declare Python 3.12 qualification. Isolated pinned mesh/exact environments passed on 3.11.2; an attempted Python 3.12 download was blocked by the release-asset host. Repository Python 3.12 CI must confirm the declared runtime.
- Full desktop `cmake`/`ctest` and physical-device trials were not available (`cmake` is absent); focused native, exact/mesh CAD and real browser checks were run instead. Supplier-data and physical qualification are not claimed.
- Next safe action: obtain an independent reviewer for the exact PR head and address any findings. Keep PR #216 draft until review is complete; after any approved merge, verify `plan.py --next` issues execution batch 14.
