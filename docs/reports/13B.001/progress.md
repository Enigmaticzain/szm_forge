# 13B.001 integration progress

## Follow-up review of aa32f33e · 2026-12-30

The [submitted return](evidence/return-aa32f33e.json) and earlier independent C2 evidence remain historical. CodeRabbit added five inline comments on the submitted revision. Four described functional issues and one concerned test selectors. The integrator reproduced the duplicate losses in the visible React controls and extracted the existing Three.js calculations to exercise them with deterministic meshes. The first run failed six cases. A separate motor test exposed a seventh failure. The old visible-density test passed even though it bypassed most label associations.

The fixes end at `402de148d54cf2f8dbf17ef67478ae0d9efc8a3f`. All 40 targeted tests passed and TypeScript exited zero. See the [five reproductions](review-candidate.md#follow-up-review-of-aa32f33e). Repeat combined and final-head acceptance. A passed C2 on a superseded SHA grants no approval here.


## Inherited material properties and estimated BOM · 2026-12-30

On `354ae5f8` independent AI review passed the 13.003 C2 payload controls but withheld combined acceptance. A changed catalogue row left two solves current even though one mass changed. The reviewer also measured 0 and −0.000001 kg after loading invalid densities. A 10 mm cube and a 20 × 10 × 10 mm box were counted as two equal cubes. The estimated total was 0.01574 kg instead of 0.02361 kg. The material list displayed steel for an explicit aluminium override and for an unassigned occurrence.

The integrator reproduced these failures against the same product at `818d66eb`. The added three-study case first returned [true, true, true] after changing just the first inherited density. Both invalid catalogue rows opened. After correcting grouping, the separate display assertion still read AISI 1020 Steel. Commit `5b6bbaa002c7b2ffdf61d4f4632a9f7cf14aa929` fixes these cases. All 94 focused tests passed. See the replay procedure for the new expected values. The earlier Chromium run was stopped for this repair. Repeat the complete suite on the new candidate.

The independent reviewer must repeat both the accepted and rejected cases on the exact submission. The historical notes below refer to their own checkpoints.


## Combined replay after the catalogue repair · 2026-12-30

The implementation ends at `7c42a43585892b59c0de0b39197fb768106c4d5c`. Draft `354ae5f8` records the catalogue repair. Independent review found an outdated product comparison in the checklist. Use the anchor above and read the current tested and submitted revisions separately. Verify both against the worker ledger. The original `0c7e77e8` control predates the family and catalogue changes.

The receiving checkout verified [#191](https://github.com/Enigmaticzain/szm_forge/pull/191) byte-for-byte, verified both worker receipts and refused `947f2248` as unfinished. The PR whitespace check against receiving main passed. Comparing the historical issued base with the combined revision also includes seven whitespace findings from main. The complete output matched the issued-base-to-main comparison byte-for-byte. The existing speaker notes, #191 evidence and historical proposed diffs remain unchanged.


## Material-only recovery · 2026-12-30

An independent AI reviewer found a fourth single-section case at `9b545ecc`. On that revision I opened a v1 file containing just a custom alloy (5,900 kg/m³), reloaded and chose Open example. Chromium showed Save disabled. The recovery copy went from one custom alloy to no materials and two example bodies without prompting. The file on disk stayed intact. A separate new-material edit vanished after 500 ms and remount, and changing just a default density left Save disabled. Both new Vitest cases failed before the fix (24 passed).

The shared content check now compares the material rows with the Workshop defaults by value. An untouched mount and a decoded copy of the defaults stay empty. A new material or a change to an existing ID activates autosave, Save and the replacement prompt. Repeating the same probe showed Save enabled, the confirmation visible, the alloy still present and zero bodies. All 26 persistence tests passed. The preceding return is preserved on the [draft checkpoint](https://github.com/Enigmaticzain/szm_forge/blob/9b545eccaf2286acd080bb583d9e8f5877098c94/docs/reports/13B.001/return.json). Repeat the combined checks and independent review on the new revision.

## Recovery and material review of 538da86c · 2026-12-30

The independent AI reviewer withheld approval. In the packaged Workshop, opening the example without confirmation replaced the stored reference-only document with two example bodies. Reload kept the replacement. No external project file was overwritten. Save was disabled for reference-only, family-only and populated part-contract-only documents. The browser control timed out on disabled Save. The Workshop now shares one content check for export, example confirmation and autosave. Intentional deletion can still persist an empty state.

An explicit override marked non-inherited followed a change of recipe density from 7,870 to 7,999 kg/m³. Four initial assertions failed in each codec. The extended controls also change the parent after reopening. The first TypeScript test used the decode result wrapper instead of its document. After correcting that harness, all 17 TypeScript and 22 Python family checks passed. Both implementations require positive finite values and keep density absent when the override supplies none.

See the [replay checklist](review-candidate.md) and [superseded return](evidence/return-538da86c.json). Older checkpoints below are historical.

## Review repair on 0694217b · 2026-12-29

The historical return is preserved in [evidence](evidence/return-0694217b.json). Reproduced false-positive historical solves, lookups on rejected envelopes, repeated SDF script failures and unlisted origin access. The [replay checklist](review-candidate.md) maps the fourteen findings to tests, impact and expected observations. Review the current [return](return.json) for measured results. Keep the independent C2 record separate from the author's checks. Use `python3 -B scripts/plan.py --resume 13B.001 --live` from clean current main.

The implementation ends at `0c7e77e8a5bdea3b06a38737d535f88fbd1e072f`. The changed paths and prior failures are preserved on #216. The independent reviewer should start from the submitted head, verify its report-only delta, run both workflow replays and repeat the full 13.003 [C2] control on that same head. The integration lead checks every thread and required job with `python3 -B scripts/finish.py 216` from clean main. Use the trusted review record and normal finish procedure only on that reviewed SHA. Check the merge on main and run `python3 -B scripts/plan.py --check` and `python3 -B scripts/plan.py --next --live`. Do not start batch 14 or annual execution here.

Independent review withheld acceptance of `c618f957` despite a successful C2. Two new regressions reproduced a lost 7,999 kg/m³ sibling override on redo and a changed legacy shape briefly verified with obsolete material. See the [follow-up procedures](review-candidate.md#follow-up-from-independent-review-of-c618f957). The reviewer and integrator each observed both failures. On the repaired implementation the two standalone reproductions and all 63 focused editor and persistence tests passed. An initial TypeScript test error from a form field union was corrected with a specific input selector. Recheck the current return for the resubmission state.

The first editor repair created an extra revision for ordinary, unbound parts. The unchanged two-box browser test expected material revision 1 and read 2. Keeping the legacy first materialization lazy restored revision 1. A separate browser test read the deliberately empty new project before its member autosave. It now waits for the authored ladder members before reload. An earlier local Playwright launch option was overridden in two specs. Set `SZM_CHROMIUM_PATH` when using system Chromium. A sparse AI checkout initially lacked training fixtures. Restoring those tracked inputs allowed all 201 tests to run. Native configuration initially lacked X11 linker paths, then ran all 13 cases with the system libraries.

## Recovered worker histories and joint replay · 2026-12-29

**Earlier checkpoint.** The combined product was `53ff83260eba509e84698eaa6aa8f28847a1c0e7` with tree `02395cc1189e35ea8aea3bcf8374070d806b13d9`. Receiving main `ff73ca64526cb29b796ae9584efe8f7393f80638` is an ancestor. At that replay, relative to the paused checkpoint `947f2248` only the original #190 and #193 report files changed. The application and test files match `2640a707`. See the [measurements and full Python version inventory](evidence/plate-retest.json), [replay commands](review-candidate.md) and [completed worker sequence](worker-recovery.md).

| Assignment | Tested worker revision | Submitted head | Verified state |
| --- | --- | --- | --- |
| [13.001](https://github.com/Enigmaticzain/szm_forge/pull/191) | `8408f2696ed2b1d947a5627ff32bf2e07c3f96f8` | `f546fbdd3800e09c1c524c06300bfb53a577d198` | Published return blob `3fdca93a7daca4e00628875fb28e945aebc03fb6` and independent review unchanged |
| [13.002](https://github.com/Enigmaticzain/szm_forge/pull/190) | `1c6595c9ca16fec671c3733aaf64ad22ee420059` | `595d22ec92157e129283091f9d31ee81db66f8b8` | Forge-Materials-13.002 submitted and released. Original branch and live receipt match |
| [13.003](https://github.com/Enigmaticzain/szm_forge/pull/193) | `d2b77084f3e12c5391f723b68d95f7f38f58a4ab` | `a7649f1029bb8448a7f245ea44f0390b9fed27fe` | Forge-Assets-13.003 submitted and released. Original branch and live receipt match. Independent C2 outstanding |

The integration claim was released before the designated workers acted in sequence in their own clones. The assets lease expired during an interruption. That worker confirmed no overlap, reacquired the same ID, tested and submitted. Both submissions are report-only commits. The live board returned both ready and routed to 13B.001. The integrator reclaimed #216, verified both ledger entries, then merged the exact submitted histories in order. No return was restamped by another role. No worker PR should land separately.

### What the replay established

- On CPython 3.12.14 the expanded CAD suite passed 356 tests and 336 subtests on OpenCascade, with one mesh-only skip. Mesh passed 312 tests and 331 subtests with 31 exact-only skips. These totals include the plate file, which separately passed 40 on exact and 17 on mesh with nine exact-only skips. The original mesh run failed 14 times before reaching the missing extrusion and invalid edits. After the repair the missing extrusion blocked the datum and its dependent hole. Each of 13 invalid edits returned 422 and left the original document unchanged. The mesh host refused exact geometry. The history path reported no measured mass, volume or solid. The exact capability probe passed with CadQuery 2.8.0 and OCP 7.9.3.1.1.
- Chromium 156 passed 22 Workshop tests, including interrupted autosave and reopening. Three dashboard tests required a packaged build and skipped in that run. All three passed separately against the production build on mesh and again on exact. Browser runs used no retries. Physical hardware was outside this Linux replay.
- A directory comparison found that an earlier integration had normalized whitespace in two #191 UI logs and the proposed patch. Commit `e7fe9a801061dad7b246957d3afa51b4b9444b8b` restored these from main. The complete published report tree now matches main at `9049c46727d0d96bf61681e70af8aae1f80f1ddb`, including the previously unchanged return and independent review. No product code changed. The diff against receiving main passed the whitespace check. Against the audited PR head only those restored lines flag whitespace. The additional comparison against the earlier issued input flagged two inherited lines in `docs/presentations/SZM_Forge_Flagship_Speaker_Notes.md` at 82 and `docs/reports/14.002/proposed/attachment-panel-inspector.diff` at 47. Both files match receiving main byte for byte.

- The earlier merge tree `c72d95a2` reproduced all five independent failures with four passes. The current two files passed 19/19. The wider selection passed 564 with 78 subtests and four optional Gazebo skips. The server retained parent restrictions, restored the authorized digest, excluded unknown payloads, and refused a changed source and duplicate identities. A real local Node/FastAPI exchange accepted two placements sharing one receipt. Duplicate asset, duplicate occurrence, bad receipt and future version returned 422. The valid retry matched exactly. The storage overlay passed 34 checks plus separate write/read processes.
- `mixedUnitBaseline.test.ts` reproduced both TS2322 errors on `2e6c9e3a`. On the current product the STEP adapter and its tests match #234 exactly. Both frontends typed and built. Workshop passed 553 with two expected failures in scene synchronization and one skip. Dashboard catalogue passed 9/9 and backend Jest 13/13. The autosave regression failed with two writes instead of one on `a580ee2b`. All 17 persistence tests passed on the repair. The application rejected unsupported versions and unsafe revision increments and retained distinct sibling overrides.
- The native family test passed 41 checks and the mechanical library passed 425. Default native CTest passed 13/13. The pinned AI service imported 111 routes. The AI tests passed 185 with 16 optional skips, then 201 with Gmsh and datasets available offline. All four Python environments passed dependency checks. The initial missing MuJoCo adapter, sparse fixture and missing header setup errors were corrected before counting results.
- The mesh and exact cube both retained 1,000 mm³. Mass was 0.00785 kg at 7,850 kg/m³ and 0.0027 kg at 2,700 kg/m³, within 1e-6 kg mesh and 1e-9 kg exact. Missing density left mass unavailable. Negative density returned 422 and a valid retry recovered. The Workshop conversion replay confirmed equivalence to 7.85 g/cm³ and withheld extrapolated values.
- The source trace went from `new ui/src/main.tsx` and `ModernApp.tsx` through the actual shelf, transfer preview, ProjectContext, projectPersistence and partContract. Node forwards to FastAPI asset routes and registry. CAD uses the document routes in `cad_service/main.py` and DocumentStore in `cad_service/documents.py`. Source and caller searches substituted for the unavailable graph. The fix reuses the existing validator and history flag. REA 7.1.0 read both owned native test executables. It rejected HTML as an unsupported binary format, so the UI uses the build manifest, file digests and Chromium. No third-party binaries or source payloads were added.

### Receiving decision

Receiving adoption is complete on main 56e54fc0 through #236, #235 and #247. The current control verified all three worker inputs, both ledger receipts and the original published #191 bytes. The earlier wrong-input failures on ff73ca64 and the detached trial remain in the archived returns.

GitHub used historical base `7eba4da4` for the direct [#190 check](https://github.com/Enigmaticzain/szm_forge/actions/runs/52330426591/job/161847784877) and [#193 check](https://github.com/Enigmaticzain/szm_forge/actions/runs/52421172518/job/162157235577). Both workers reported failures of required-return and repository-guard. Their current-main local checks passed. Keep the hosted failures visible. The [paused #216 desktop build](https://github.com/Enigmaticzain/szm_forge/actions/runs/52328513695/job/161841405508) passed on the prior checkpoint only. Evaluate the latest #216 checks independently.

**Next owner actions.** Resume the same #216 branch with the current main control. The integration lead owns the repairs. A separate reviewer must repeat the final head including 13.003 C2, substitution and all negative controls. Check required CI and unresolved threads with `python3 -B scripts/finish.py 216` before integration.

**Historical record only.** The remaining checkpoints preserve earlier failures and superseded instructions. Use the current replay checklist above.

## Authorized sequential recovery · 2026-12-28

The repository owner designated Forge-Materials-13.002 on #190 followed by Forge-Assets-13.003 on #193. The integrator must release before either claims. See [original branch instructions](worker-recovery.md). Check the live ledger, prior head and issued product at every transition. Authorization alone is not a receipt. Neither worker may be stamped by the lead.

Product 2640a707 passed the identical full selection on exact (356 passed, one mesh-only skip, 336 subtests) and mesh (312 passed, 31 exact skips, 331 subtests). Browser replay on Chromium 156 with the mesh sidecar passed 22 with three packaged-dashboard skips. Those three passed separately against the production dashboard on mesh. AI with optional Gmsh and datasets passed 201. The complete service application, two frontend builds, type checks, 553 Workshop passes with two expected failures and one skip, nine dashboard cases and thirteen backend tests were exercised. The original asset failure reproduced 5 failures and 4 passes at 2e6c9e3a. The repair passed all 19. The a580ee2b autosave implementation wrote twice under interruption with the regression test from 2640a707. All 17 persistence tests passed after the repair. Revalidate after authenticated worker histories are combined.

## Plate fixture repair · 2026-12-28 · PR #216

Product `2640a7074234a2143b89106f2df12637a23f9a79` is a test-only change over `c89d4d75`. Main `ff73ca645` is an ancestor. The live dispatcher returned #216 and the integrator reserved the original branch. No active plate reservation was present. #37 is the historical source already adapted in 3.001 (`e18eb523`). No files on #37 or #234 were changed.

The original mesh failure was a setup error. On the unmodified PR, POST /cad/documents returned 422 geometry_build_failed at the first expected 201, before the datum or edit checks. The mesh file had 14 failures, 3 passes and 9 skips. The existing supplementary replay independently reached the blocked datum and 13 rejected edits. The regular suite now uses the supported history flag on both POST and PUT. The same tests additionally run with default geometry checks on exact hosts. A kernel refusal cannot satisfy the edit assertion. A failed solid creation must leave the list empty. Failed exports and measurements must preserve the entire unmeasured document.

With CPython 3.12.14, the plate file passed 17 with 9 metrology skips on mesh and all 40 on exact. The full CAD selection from review-candidate.md passed 312 on mesh with 31 skips and 331 subtests. The exact probe built and reread STEP. These are separate capabilities. The service and pinned requirements are unchanged.

The current main still rejects the published 13.001 input in the receiver. The updated report replay also supports #236 by naming each worker and checking actual committed rows against ancestry. Its disposable trial verified all three input histories and rejected the publication for 13.002 and 13B. Neither this check nor a clean merge grants review or a receipt. Hold this draft for the original worker recoveries, adopted controls and independent replay. Earlier failures below remain historical.

## Receiving revision repair · PR #216

**Draft for independent verification.** The integration product is `f0cb4272b4c2e10eeb9d3a1442282790afc8f034`. The tested commit in the return includes the replay instructions and evidence. Earlier checkpoints below are historical. The [independent procedures](review-candidate.md) and [measured output](evidence/receiver-retest.json) supersede earlier directions to land the product or issue new assignments.

| Area | Current result |
| --- | --- |
| Original nine tests | On the reviewer's exact main-plus-#216 tree, five failed and four passed. All nine passed after the repair. The expanded two-file run passed 19 tests. |
| Real local transfer | The FastAPI app and Node proxy staged an approved synthetic SDF with two blobs and one receipt. A second placement reused it. Direct and proxied previews matched. Duplicate asset, duplicate occurrence, malformed receipt and version 2 each returned HTTP 422. The valid retry was identical. A new registry instance read the persisted record and rebuilt the ZIP, restoring the authorized digest without the unknown mesh. |
| Permissions and security | 564 passed across asset, adapter, family, traceability and security tests. Four optional provider tests skipped because no reviewed gazebo_models payload was installed. No browser credit or rights grant was used. Operator-approved declarations are explicit and local to the registry. Unconfigured installations receive no default grants. |
| Family and recovery | The two fixture keys regenerated byte-identically. Native family 41/41 and mechanical 425/425. Combined overlay 34 passes plus separate-process write and read. A deterministic autosave failure first showed 2 storage writes instead of 1. The repaired store passed all 17 persistence tests and allows the next deliberate edit. |
| Materials | Both kernels measured 1,000 mm³ and 0.00785 kg at 7850 kg/m³ and the equivalent 7.85 g/cm³. 2700 kg/m³ gave 0.0027 kg. Missing density preserved volume and left mass unavailable. Negative density gave 422, then a valid retry restored the expected result. The mass limits were 1e-9 kg exact and 1e-6 kg mesh. Pint conversion and the independent catalogue replay retained provenance and rejected extrapolation. |
| CAD | CPython 3.12.14. Exact shape and STEP probe passed. Expanded exact selection 342 passed with one mesh-only skip. Mesh workflow selection plus mass and kernel-absence controls 227 passed, 9 conditional skips, 331 subtests. See the separate broader mesh diagnosis below. |
| Frontend and proxy | Workshop TypeScript and production build passed. Workshop suite across 65 files recorded 553 passed, 2 expected fail, 1 skipped. Dashboard catalogue 9/9 with TypeScript and build passed. Node Jest proxy suite 13/13. Chromium with the real manifold sidecar recorded 22 passed, 3 skipped. |
| Architecture | The disposable #234 merge produced tree `b8faa2b78096217c36764ab9aba6a8c8facde891` with no conflicts. Both imports, checked revisions, material provenance and geometry fingerprinting are present. Combined TypeScript passed, 169 focused tests passed, and two pre-existing mixed-unit expected failures remained. The STEP implementation and test files are byte-identical to #234. |
| Engineering | The disposable combination passed 586 exact tests with one conditional skip, 575 mesh tests with 12 conditional skips, and 364 solver, engineering and service-boundary tests. Both assembly probes returned 72,000 mm³ and 0.54 kg. Center, mass and volume corruptions each returned 422. |
| Research | All 108 experiments passed on both #158 heads, with 0 carried and 89 recorded negative passes. The 113 input hashes and observations agreed, and 46 package manifests matched. The updated library passed 26 more checks. No research approval or registration was written. |
| Control plane | 115 control tests passed. The plan check verified 252 workers, 57 worker batches and 48 integration handoffs. An isolated simulation selected stage 14 only for a matching fixture. Actual dispatch remains blocked. |

### Measurement boundaries

The kernel suites and native checks were run during integration. The CAD, solver and native implementation files did not change afterward. The original combined kernel runs used the disposable combination of `162ff3d96` and #234. The last product changes touched staged receipt reuse, UI recovery, fixture tests and reports. The live proxy, updated assets and security selection ran after receipt reuse. Browser and Workshop tests ran again after autosave repair. The last #234 trial repeated TypeScript, UI and full research verification on the final product. Test counts overlap.

An exploratory run of the **entire** exact selection on mesh reported 298 passes, 31 skips and 14 failures. Those 14 tests in `tests/test_cad_plate_hole.py` require creating a datum plate with geometry validation, which correctly returns 422 without OpenCascade. They pass unchanged on exact. The additional mesh history replay required that refusal, then created a history-only record and verified missing-input propagation and all 13 rejected edits without data loss. It does not qualify a mesh solid or change the original tests. The CAD test owner should separate the exact solid setup from the history-only fixture in that suite.

The first exact drawing and mesh drawing attempts lacked networkx and ezdxf, respectively. Both were supplied in isolated environments. The original material replay asserts a mesh-specific watertight field, so the exact check uses the dedicated representation-aware replay. The first browser run discovered the recovery defect and lacked a Chromium executable for four starter tests. The rerun used system Chromium for both the base configuration and starter launches. Full desktop CMake/CTest and hardware qualification were unavailable. No supplier qualification is implied.

### Review, ownership and rollback

The previously reconciled worker returns remain available at `162ff3d96`, along with the original reports in this folder. The authoritative inputs here are the unchanged #191 report from main and the exact worker submissions from #190 and #193. The latter are blocked. Their earlier combined ready copies lacked ledger receipts. The 13B owner cannot mint worker receipts or alter an already published return. No protected review file was changed.

Codex 1 has the [receiving defect and reproduction](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8145539114). The issued base and #191 base differ only by `docs/reports/12B.001/return.json`. The final batch validator rejects that difference even though discovery accepts it. Reproduce with `PYTHONPATH=. python3 -B docs/reports/13B.001/replay_receiver.py`. Until a reviewed receiving path exists and the independent reviewer replays the exact candidate, hold the draft. To resume from clean main use `python3 -B scripts/plan.py --resume 13B.001 --live`, reserve the existing branch, and follow the same PR. For rollback retain all parents and revert the scoped correction commits through review. Never reset the published branch or remove worker evidence.

## Earlier checkpoint history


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
