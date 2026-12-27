# Combined engineering repair review · 27 December 2026

[Draft PR 234](https://github.com/Enigmaticzain/szm_forge/pull/234) stages [157](https://github.com/Enigmaticzain/szm_forge/pull/157) then [160](https://github.com/Enigmaticzain/szm_forge/pull/160) on main for independent review. **The three contradictory component observations now fail before reuse in both kernels.** The candidate also closes four newly reproduced classification errors. One external research selector and four planner pins still need their owners' review. No merge, release, device authority or migration is authorized.

[Replay and rollback](CONTINUE.md) · [Manifest and 38 deliverables](integration-manifest.json) · [Research results](research-replay.json) · [Edit comparisons](edit-replay.json) · [Return](return.json)

## Revision boundaries

| Input or result | Git revision |
|---|---|
| Current main and parent of the staged changes | `ff73ca64526cb29b796ae9584efe8f7393f80638` |
| Original architecture PR 157 | `0b025df5bba1f5231579585f610ba5debab4b39b` |
| Prior repair evaluated independently | `a32664bf323eac3d0cce969742111b00a366c751` |
| PR 160 repair code | `028f6e9a56e09f881c6d30779ce98f011f2200ac` |
| PR 160 including evidence and return | `18867c4aeb29e6c5cf91f1c3c017e1b2154c5723` |
| Combined runtime, native, CAD, solver and editing checks | `bc6b5ab7b9920fed0c1f848dcc03069bee7acf5a` |
| Same runtime with UI test cleanup, final architecture and research replays | `2bf76cf45a88a84121f5037edaf091d72e1ad95f` |

Review `6b3d339f0` for the architecture, `78514e0ec` for the original repair reconciliation, `0b1f85e52` for component checks and `424bcad5c..54c1ca722` for the new classification correction. The four overlapping sections in `cad_service/main.py` needed imports from both branches, the resolved mate references on the validated report, the allowed pairs in classification and both diagnostic and publication handling. The committed resolution preserves main's limits, origin handling, rights metadata, document safeguards and partial results. It leaves workflows, the planner, asset permissions and the service input guard unchanged. The two upstream histories remain separately reviewable. Do not apply the parents again on this tree.

The [verification script](verify.py) checks the recorded paths and blobs, parent evidence, research inputs, edit digests and the test-only change after the product pin. Subsequent changes are confined to this report directory. The return records the evidence commit. The last commit changes its receipt only.

## Reproduction and correction

The independent two-plate probe uses 100 × 60 × 6 mm per box and 7,500 kg/m³. Two volumes of 36,000 mm³ at 0.27 kg each give 72,000 mm³ and 0.54 kg. Both representations retained the zero center, diagonal inertia (0.00016362, 0.00239562, 0.002556) kg m² and six zero off-diagonal terms. The contradictory cases previously returned those same plausible totals on mesh.

| Fault and origin | Before | After and negative control |
|---|---|---|
| Supplied center [1100, 0, 0] mm, previously identified | Mesh 200, exact 422 | Both 422. Mesh identifies item 0 and inconsistent center. |
| Supplied volume 1 mm³, previously identified | Mesh 200, exact 422 | Both 422. No second occurrence consumes the failed observation. |
| Supplied mass 80 kg, previously identified | Mesh 200, exact 422 | Both 422. A failed recomputation preserves prior document bytes. |
| Swapped method or representation in a mixed assembly, newly reproduced in `1f21d73d8` | Incorrect producer evidence or a digestless read could appear current | Validate item and summary together. Refuse publication and retain invalid history as stale. |
| Clash revision changed during final checks, new combined test | 200 after a concurrent edit | 409 after the last check. The report route also returns 409. |
| Clash response from the wrong revision or document, two new cases | Each returned 200 | Both return 422 with `INVALID_ENGINEERING_RESULT`. |
| Fabricated mate exemption, new combined test | A touching pair could be hidden without an authored rule | 422. A resolved or legacy-valid pair remains eligible. Pair errors retain the mate diagnostics with `complete=false` and the registry refuses publication. |
| Inspection test lifetime, observed on combined UI run | Three window errors after shutdown despite passing assertions | Unmount hooks before disposing the doubles. Zero unhandled errors on the complete live rerun. |

The original [measurement test](../../../tests/test_measurement_integrity.py) remains intact. The repair compares each local observation to the selected representation **before** inserting a geometry, surface and density entry into the request cache. Mesh comparison uses the actual local solid, allowing 0.501 display increments and a 10⁻¹² relative tolerance. This checks rounding without assuming an analytic cylinder or assigning a manufacturing tolerance. Full precision drives aggregation. The [repair record](../ops-core-repairs-2027/README.md) gives per-unit resolutions, the independent kernel challenge and detailed before-and-after evidence for NAT-01 through NAT-07 including all three telemetry cases, JOB-01/02 and UI-01 through UI-07. See also [raw probe responses](../../engineering/core-architecture/repair-manifest.json) under `meshFollowUp`.

The directly reproduced PR 160 selection contained six suites. Mesh went from 127 passed, one failed and one conditional skip to 152 passed and one skip. Exact went from 129 to 153 passed. Both selections also had 29 passing subtests. This selection differs from the original reviewer's counts. [Six combined controls](../../../tests/test_assembly_integration_integrity.py) gave four failures and two passes in **each** runtime at `424bcad5c`, then six passes in each. Changes to result handling preserve project formats. Consumers should handle structured 422 errors, stale history, 409 on intervening edits and incomplete diagnostics separately.

## Application and regression evidence

The following runs overlap. Conditional CAD exclusions ran with the opposite backend. Exit status was zero except for deliberately challenged baselines.

| Check | Observed on the combined source |
|---|---|
| Mesh requirements, no CadQuery or OCP | 575 passed, 302 subtests, 12 exact-only skips |
| CadQuery 2.8.0 with exact required | 586 passed, 307 subtests, one no-kernel skip. Includes main's mate-reference suite, classification, CAD storage, rights and permissions. |
| Additional integrity runners | 399 CAD plus 358 subtests and one conditional skip, 163 workers and one additional case. Service boundaries passed 16 plus 10 subtests. |
| Core runner and interoperability | 683 Python tests, 77 subtests, five Node tests, TypeScript, prior patch replays, process restarts, project and gearbox demonstrations. Includes 48 migration tests. |
| Workshop, telemetry and STEP | All nine native expectations and extended checks passed. Three process sessions preserved identities and constraints. The STEP bore fixture reached the headless viewport with 520 triangles and 7,374 ImGui vertices. All 13 CTests passed after building the three extra main targets. |
| UI and real services | Type check and live probes passed. Vitest passed 545 with two inherited expected failures across 62 files. Vite built the application. Two isolated offline Chromium cycles preserved V1 definitions, occurrences and results, selected the right occurrence and read 566.64 g and X minimum 110 mm. |
| Job and CAD recovery | Valid beam displacement near 10⁻⁵ m survived restart. Corrupt worker output returned 500 with `OUTPUT_VALIDATION_FAILED`. Null CAD evidence stayed stale after a fresh 20,000 mm³ result. BOM recovered 36,000 mm³ and 0.27 kg with history intact. |
| Physics and solver coverage | 99 solver, 19 gear and sketch, 17 mesh and deck tests. The wider service run passed 285 with four optional dataset skips. Plan 04 passed 21 references, four CLI rejections, 156 Python, 118 C++ and 130 legacy checks. Both intentionally broken variants failed as required. |
| Separate issued-product trial | On `0ce7052bbedc9631c40f22b3e83373360ef70af0` plus both changes through the repair code, mesh passed 157 with four conditional skips, exact passed 161, each with 29 subtests. Core passed 394 plus 77 subtests and five Node tests. The manifest pins the disposable tree. |

The two inherited assignment 007 expected failures compare simulated mixed-unit viewport synchronization. They are excluded from passes and require separate mounted viewport evidence. Local Plan 04 lacked the Gmsh, CalculiX and ngspice executables. The mesh API used a temporary Gmsh wheel. Check the strict Ubuntu jobs on the [actual PR head](https://github.com/Enigmaticzain/szm_forge/pull/234/checks) for binary coverage. The optional training and dataset dependencies were absent. No training, installer or physical-device qualification was performed.

## Indexed edits and remaining authority

The [multi-session regression](../../../tests/core_engineering/test_edit_transactions.py) compares a 48-occurrence indexed project with the full writer. Each of 24 commands is cancelled first and then committed. Each step checks snapshots and all bounds and inertias, including repeated moves, rotation, units, multi-edit fallback, undo and redo. Three save and cold reopen cycles compare against a newly constructed reference graph. Paired benchmark digests agreed at 100, 1,000, 10,000 and 100,000 occurrences. At 100,000 the two full and indexed move pairs took 22,850.03 / 425.42 ms and 19,654.19 / 8.10 ms on a shared host. Treat these as individual observations. They do not establish a production latency budget.

The [38-row inventory](integration-manifest.json) carries forward the [engineering review](../ops-core-repairs-2027/engineering-integrity.md). Existing CAD, workshop, worker, telemetry and project readers exercise the corrections in this candidate. The general project writer, indexed editing, one-box permission-checked AI edit, plugin views, synthetic installation history and [reversible migration](../ops-core-repairs-2027/migration-rehearsal.md) remain prototypes. Adoption requires decisions on project authority, frame and identity mapping, job retention, confirmation, recovery and performance budgets. Leave the four migrations disabled. Independent maintainers should challenge the controls before any authorized integration.

## Research and planning handoff

* [Research PR 158](https://github.com/Enigmaticzain/szm_forge/pull/158) at `d5606278c452f451328a0df5cd17a0c2a23e83b8` marked 84 old observations outdated and 16 valid. The [full replay](research-replay.json) records ten changed dependencies. Both runs recomputed all 100 using 46 matched package manifests. Stock failed only EXP-0231. Main's catalogue rights additions changed the source fingerprint and selected a scalar center check. Reversing just those additions on a disposable copy restores the reviewed gear source byte for byte. The [one-fingerprint proposal](selector.patch) selects the existing repaired comparator. All 100 passed, with the other 99 values unchanged. Both 20/60 and 20/59 pairs had zero sampled overlap at 128 phases. The prior shifted center gave over 10 mm². This sampling cannot certify clearance. The research owner must review the pin and rerun the entire suite on any adopted revision.
* [Planning PR 156](https://github.com/Enigmaticzain/szm_forge/pull/156) at `d396f27d51d3c5d6165ee61451f1bbeca435b36c` passed its live check before PR 160 advanced and correctly refused the new head afterward. The [four updated values](planning-pins.patch) passed the live check in isolation. The owner retains slots 70–73 and all adoption decisions. Neither proposal modifies the owner's branch.
* Keep main intact while review is pending. Preserve the original PRs, use disposable project copies and follow the [recovery procedure](CONTINUE.md#recovery) for rollback. Recheck current main, all pins, both kernels, the owner replays and CI after any change in the reviewed trees.
