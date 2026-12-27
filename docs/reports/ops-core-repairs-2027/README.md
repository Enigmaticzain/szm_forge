# Core engineering repairs · PR 160

## Mesh component evidence · 27 December 2026

**Current repair code** `028f6e9a56e09f881c6d30779ce98f011f2200ac` on the PR 157 stack. [Combined integration candidate](https://github.com/Enigmaticzain/szm_forge/pull/234) tests the same changes with current mate references, permission and service safeguards. The separate candidate needs independent review. Original architecture evidence, former test pins and undo paths remain available below.

| Assembly input | Mesh before | CadQuery 2.8 before | Both after |
|---|---|---|---|
| Two valid 100 × 60 × 6 mm plates at 7,500 kg/m³ | 200 | 200 | 200, 72,000 mm³ and 0.54 kg |
| Center [1100, 0, 0] mm | 200 | 422 | Structured 422 |
| Volume 1 mm³ | 200 | 422 | Structured 422 |
| Mass 80 kg | 200 | 422 | Structured 422 |

**Cause and fix.** At `a32664bf3` the report checked only exact observations. Reintegrating the occurrence mesh masked all three contradictions. At `33c8e2e0a` the extended measurement file failed 23 mesh and 22 exact-environment checks. These counts include diagnostic shape and item context. Standard hardware uses mesh integration even on exact installations. `713536de7` checks the selected kernel and observation before inserting a request-local entry keyed by geometry, density and source mesh. Copies can share it across grades with equal density. Material grades still own separate BOM rows. Failed recomputations leave the last valid document byte-identical.

**Precision.** Compare mesh against the local triangulation, never an ideal cylinder or an exact solid with a different topology. Check positive solid volume, area, centroid, extents, density, triangle count, watertightness, central tensor and redundant inertia fields. Use 0.501 of each display increment with the existing 10⁻¹² relative comparison for arithmetic noise. Mesh geometry has four decimal places in each reported unit, kg six, kg m² twelve, mm⁵ two and kg mm² three. The working mass and tensor retain positive values below display resolution. No discretization accuracy or physical uncertainty is inferred from display precision. The thousand-washer test still checks the unrounded 64-sided annulus. Exact B-Rep continues to use its own measurements.

**Additional finding.** A mixed assembly could publish incorrect method labels and appear current on a digestless read. `1f21d73d8` reproduced this. `028f6e9a5` checks the pair on each item and the report summary. Stale evidence stays available. No schema or reader migration is required.

**Reproduction.** The [guide](CONTINUE.md#mesh-and-exact-challenge) uses the six-suite selection and the independent PR 158 probe. Mesh went from 127 passed, one failure and one exact-only skip to 152 passed and the same skip. Exact went from 129 to 153 passed. Each selection also passed 29 subtests. The larger CAD selection passed 391 with 358 subtests and one conditional skip, which passed in the no-kernel process. The separate worker run passed 163. The [manifest](../../engineering/core-architecture/repair-manifest.json) records probe responses and the four source and test changes under `meshFollowUp`. These suites overlap.

---

## Historical engineering integrity update · 27 December 2026

**Ready for independent replay. Production migration is disabled.** The new [defect register and review of deliverables 1–38](engineering-integrity.md) extends the first repair record below. Start with the [replay guide](CONTINUE.md), [machine-readable contribution](../../engineering/core-architecture/repair-manifest.json) and [tested evidence revision](return.json). [The previous PR 160 handoff](https://github.com/Enigmaticzain/szm_forge/tree/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8/docs/reports/ops-core-repairs-2027) preserves its original counts and conclusions.

| Finding | Current result and scope |
|---|---|
| [BOM failures](bom-baseline.json) | Both 1 mm³ and 80 kg totals used to receive 201. They now receive 422 without changing the last valid document. Cold recovery retains stale evidence and restores 36,000 mm³ and 0.27 kg. |
| [Registered solvers](solver-integrity.md) | Twelve built-ins receive physical and provenance checks. The 16.67% coarse-beam error remains a rejection. Sixteen elements gave 0.065104% error. |
| [Gears and sketches](gear-sketch.md) | Two gear defects corrected. Zero sampled 20/60 overlap does not qualify clearance. Contradictions preserve authored points and block solids. Duplicate IDs are visible. |
| [CORE-03 and PERF-01](edit-integrity.md) | Opt-in reviewed edit and indexed single-pose prototype. Paired 100,000-occurrence commit times were 8,996.762 and 5.358 ms. Bulk changes and persistence retain separate costs. |
| [Reversible migration](migration-rehearsal.md) | Six fixture originals restored byte-for-byte. Production startup and writer selection unchanged. |

**Revision boundary.** The tested product is `19cd30637e7d2979ef071a75e4e3aeeaf98b75bf`. The detailed integrity supplement captured the first complete engineering pass at `6aed197de`. Subsequent fixes cover the validation runner, reader compatibility, the static-only migration prototype and STEP mesh import. The first report under the divider remains historical.

**Stacked replay on 27 December.** The clean control checkout at `87d74bdfa2f33cd3582ba32a1b3a93b7569efb97` issued `0ce7052bbedc9631c40f22b3e83373360ef70af0` for Set 13. The operations assignment is still stacked on PR 157. The [continuation guide](CONTINUE.md) reproduces both staged trees without changing any branch. The first scratch export omitted the tracked telemetry sample. Including `.data` fixed the fixture failure. The branch, issued product and main contain different existing test inventories.

| Source plus candidate | Architecture Python | Subtests | Additional focused CAD checks |
|---|---:|---:|---|
| PR 160 candidate | 382 | 77 | Separate extended suite below |
| Set 13 issued product | 394 | 77 | 159 passed, 29 subtests |
| Main at `87d74bdfa` | 682 | 77 | 175 passed, 29 subtests including family occurrences |
| Main at `5cc2c222d` after manual trial resolution | 682 | 77 | 186 passed, 29 subtests including mate references |

Each row also passed five Node tests, both TypeScript checks, the production patch cases, three HTTP restart scenarios and the demos. The last row includes a disposable resolution of the later 17.001 changes to `cad_service/main.py`. Simply choosing either side would drop validation or mate handling. The [exact trial](CONTINUE.md#additional-integration-trial-for-the-17001-mate-references) preserves reference resolution, allowed exclusions and diagnostic details alongside revision checks, validated measurements and partial contact status. This conflict still requires integration review if moving to that base.

The first main replay conflicted where the newer family metadata migration met the revision check. `12d2940e1` shares the strict reader and result revision check without displacing that migration. Both patches then applied cleanly. Two history and audit tests failed because the optional trial rejected static definitions with the newer unit provenance. `214e4e074` captures the two failures in isolation. `3609bc627` admits only schema 3, null family and exactly recognized mm metadata. Both records now round trip and retain their original bytes. Active families, unrecognized sources, metres and unknown keys still fail closed. The migration suite now has 48 passing cases. No other agent's branch was changed.

**New STEP finding.** On unmodified `87d74bdfa` and the earlier stacked candidate, the mixed-unit fixture failed to compile at lines 20–21. The converter narrowed Three.js numeric buffers. On the repair branch, seven new expectations failed at `ced57e061` because conversion also allowed malformed triangles, float overflow or partial body loss. A further sparse-array check failed during repair. `19cd30637` accepts native numeric views, checks every supplied vertex, normal and index before conversion, computes missing normals with the correct topology, and refuses partial imports. All 55 focused tests now pass. Two pre-existing expected failures on the newer main mirror mixed-unit scene synchronization. They are outside this branch and still require the assigned mounted-view tests.

**Candidate application checks.** Additional runs passed 367 CAD tests with 358 subtests, 163 bridge, solver and telemetry tests, 38 CAD profile tests with seven subtests, 17 mesh, deck, unavailable-solver and material tests, all nine native expectations, ten CTests and 507 UI tests across 56 files. The exact-kernel configuration skipped its mutually exclusive diagnostic, which passed separately without CadQuery. Chromium preserved both V1 exports. Native STEP readback retained the bore in 520 triangles and the viewport produced 7,374 ImGui vertices. The broader service run passed 285 tests with four optional dataset integrations skipped. These suites overlap.

**Additional runner defect.** At `4b1c89a10` the legacy native stage failed to link four AttachmentManager calls. The same test and verification script were present at the parent. The verification owner should retain the source list correction in `441754fc3`. The first isolated export also lacked the tracked Code 8 examples, causing six fixture failures. Including that directory recovered all 130 legacy checks. No legacy assertion was changed. The full six-stage replay also covered 21 reference benchmarks, four negative CLI controls, 156 Python tests, 118 physics checks and two rejected mutations.

**Latest independent research challenge.** [PR 158 at `a3ea30104`](https://github.com/Enigmaticzain/szm_forge/blob/a3ea301045a4481003437538c64ecf5142b87d3e/docs/engineering/research/trials/products/README.md) found 43 passes and 34 failures on the interim `0b1521e7c` solver suites. A producer could publish 8,000 N for a 1,000 N/m spring stretched 0.02 m. The correct force is 20 N. The same 77 tests from that exact revision, exported over the new product, passed. The expanded three suites passed 99. Checks include signed output, physical consistency, missing evidence, negative absolute temperature and recomputed digests on inconsistent results. The [solver register](solver-integrity.md) explains what each check can establish.

**Integration gate.** The independent core-repairs integrator must review this exact head, integrate PR 157 first and repeat the stacked checks against the resulting target before considering PR 160. The disposable replay leaves the GitHub base unchanged and supplies no approval. The owner recorded two failing workflow families on the old draft at `0b1521e7c`. Compare the new [head checks](https://github.com/Enigmaticzain/szm_forge/pull/160/checks) with the local runs. Production migration and release decisions remain separate.

**Coordination.** The four original slots remain reserved. Codex 1 should review the new PR head, product, tested report and manifest digest together. The new 100-case research inventory has 42 direct file overlaps since `a65c9ab12`. With indirect dependencies, its offline selector flags 79 outdated receipts against that revision and 76 against `0b1521e7c`. The manifest lists exact IDs and source paths for both. Codex 2 should retain old observations, check indirect imports such as the new validators and capture new evidence before transferring any result. This selector performed no new research experiments. The planning and research branches and PR 157 remain unchanged.

---

## First repair record · historical evidence through a65c9ab12

The rest of this file preserves the previous observations, including their then-open issues. Use the update above for current status.

24 December 2026 · Codex 3 · [Draft PR 160](https://github.com/Enigmaticzain/szm_forge/pull/160) from `repair/core-engineering-2027` into `work`. Ready for independent replay. No approval, merge or migration is implied.

**Nine native failures reproduced, nine corrected.** The same controlled inputs now resolve two constrained occurrences after restart, refresh both meshes, reject unsupported materials and withdraw superseded results. Both invalid HTTP responses and the seven recorded UI cases have regression checks. The production entry points below ran in Linux test processes with synthetic engineering data.

| Record | Revision or evidence |
|---|---|
| First audit of production behavior | `d460619d3b59452c34334a6e7846a3cb313b80fb` in the [architecture report](../ops-core-architecture-2027/README.md). Introduction dates unknown. |
| Reproduction and parent PR 157 | `0b025df5bba1f5231579585f610ba5debab4b39b` · [baseline evidence](baseline.json) captured before product edits in `6de89d968` |
| Tested product and regression sources | [02370ffb4fc3a880b08400abec9a2974ce17e9a8](https://github.com/Enigmaticzain/szm_forge/tree/02370ffb4fc3a880b08400abec9a2974ce17e9a8) |
| Verification and handoff | [Commands and rollback](CONTINUE.md) · [return and tested evidence revision](return.json) · [repair manifest](../../engineering/core-architecture/repair-manifest.json) · [PR checks](https://github.com/Enigmaticzain/szm_forge/pull/160/checks) |

The parent's native script exited 1 with all nine failed expectations. Its three existing native checks and disk exchange passed. Its HTTP reproducer exited 0 while demonstrating two invalid successes. Five baseline Node tests also passed because they recorded observed behavior, including wrong answers. The current checks compare against the engineering expectations. The parent reports, probes at the original revision and proposed patch files remain available. The prior management run of 99 selected tests and 27 subtests covered the prototype. Independent acceptance of this repair branch is still open.

## Native results

See the [original diagnostics](../../engineering/core-architecture/native.md), [same nine assertions](../../../tests/core_engineering/native/probe.cpp), [additional controls](../../../tests/core_engineering/native/physics.hpp) and [three-process workshop test](../../../tests/core_engineering/native/workshop.cpp). NAT-02 is critical. The other eight are high severity.

| ID and owner | Before | After and negative control | Commits |
|---|---|---|---|
| NAT-02 · Workshop persistence | A warm library reopened two instances. A cold reader replaced UUIDs, skipped both endpoints and reported success with zero instances and one joint. Mesh data and selection could disappear. | Restore the part and assembly UUIDs, two distinct instance IDs pointing to the same definition and one fixed joint. Save, cold reopen, save again and challenge in a third process. Verify selection, hidden state, scale, 0.123456789012345 m position, mass, density, material, triangles, normals and bounds. Deleted IDs stay retired. Duplicate UUIDs, partial records, missing parts, invalid selection and orphan edges reject the entire load without replacing the live scene. Invalid indices block saving and preserve the previous files. | `72ea24f8b`, `02370ffb4` |
| NAT-06 · Simulation and materials | The explicit material setter refused an unknown ID, but component creation silently kept structural steel. Workshop and furniture callers also needed to handle failure. | The explicit overload returns 0 before publishing any component or entity. Catalog 6061-T6 resolves to 2700 kg/m³ and 276 MPa yield strength. Unknown grades, invalid geometry and incomplete catalog data fail. An invalid table request leaves the previous project intact. The copper table uses C110. The legacy overload without a material retains its existing default. | `dbd0912e2`, `9a71bc9cd` |
| NAT-05 · Tet4 solver | Moving the loaded node from x = 1 to 2 m left the first result available until Tick. The two solved displacements were 2.22857×10⁻⁸ and 4.45714×10⁻⁸ m. | The accepted remesh clears availability, mesh fields and ECS output immediately. Publish only the current worker generation. The same two displacements return after their respective solves. Doubling load doubles displacement within 10⁻⁵ of the expected ratio. A changed support, material edit and edit followed by reversal invalidate old output. A rejected mesh leaves the last valid solve intact. | `a928e95d9` |
| NAT-07 · Scene | Child Y rotation of 90° followed by parent X rotation of 90° produced the isolated child tip near (0,0,−1) m. | Compose parent and child bases. +X maps to −Z then +Y, giving (0,1,0) m to 10⁻¹² m. Single rotation still maps to −Z. With parent scale (2,3,4) and translation (10,20,30), vertex (1,1,0) maps to (10,24,33). Use the affine basis for points through nonuniform scale. | `d652fc9ad` |
| NAT-01 · Workshop scene | Editing one shared vertex from 0.01 to 0.02 m left both entities at 0.01 m. The part pointer had not changed. | Both instances now show 0.02 m, then 0.03 m through a retained vector reference. The first refresh preserves entity handles, recomputes bounds and propagates index and normal edits. Clear and rebuild still works. Buffer comparison is linear until the application owns all writes. | `c0ff12f74` |
| NAT-03 · Assembly | Deleting B cleared the assembly edge but left A pointing to B locally. | Assembly owns the mutation. Both views lose the edge, unrelated edges remain, and missing endpoints, self-links and duplicate directed links fail. Reopen checks endpoint identity. This validates references, without claiming general kinematic solvability. | `b7e6a49fb` |
| NAT-04a · Digital twin | (20 s, 300) followed by (10 s, 290) returned 290 and could suppress an alarm. | Latest stays 300. A five-second window contains one point. A later arrival at 20 s with value 292 wins the tie. Plots are stably sorted by event time, raw history keeps arrival order and nonfinite samples are ignored. Empty streams do not create threshold events. | `2653dfda9` |
| NAT-04b · Exchange | The disk codec retained two observations. Panel export wrote `dataPoints`, import expected `data` and succeeded with zero. | Both points survive the panel round trip. Version 1 records count and seconds. Both historical spellings are handled. Wrong units, bad counts and malformed batches fail. A quoted Unicode stream, 310.1234567890123 K and time 1800000000.123 s survive the disk and panel tests. | `232658dd1` |
| NAT-04c · Asset binding | A sample for asset-2 was appended to stream s on asset-1. | Reject conflicting stream bindings before appending or notifying. The original case retains zero foreign samples. A mixed invalid batch preserves the previous valid history and callback count. A valid event is visible when its callback runs. | `232658dd1` |

## Result validation

Both high-severity failures were reproduced through real handlers and replayed through [fresh Uvicorn processes](../../../tests/core_engineering/http_restart.py). The [worker tests](../../../ai_service/tests/test_plan04_jobs.py), [CAD tests](../../../tests/test_result_validity.py) and [delivery controls](../../../tests/core_engineering/test_jobs.py) also exercise cancellation, failure and stale delivery.

| ID and owner | Before | After and negative control | Commits |
|---|---|---|---|
| JOB-01 · Plan 04 | Empty outputs and `converged=false` on a completed beam job still returned HTTP 200 with `ok=true`. | Validate the raw result, quality, solver, units and input provenance. Bind the terminal record to both request and output digests. After restart, the unmodified 100 × 20 × 10 mm cantilever with 10 N tip force and E = 200 GPa returns 1.0000000000004417×10⁻⁵ m. Euler–Bernoulli PL³/(3EI) gives 10⁻⁵ m, error about 4.42×10⁻¹⁸ m within max(10⁻¹⁵ m, 10⁻⁹ relative). Wrong revision returns 409. Corrupted output returns 500, `OUTPUT_VALIDATION_FAILED`, no outputs. Historic unsealed jobs require a fresh solve. | `d92a6ae3f`, `b388be34a` |
| JOB-02 · CAD | After replacing a 20,000 mm³ box volume with null, GET returned valid and suppressed recomputation. | A malformed computed volume returns 422 at publication and leaves the file unchanged. A null historic value is stale on reopen. Recompute restores 100 × 20 × 10 = 20,000 mm³ within 10⁻⁶ mm³ under a new request ID, retaining both records. Mass, bounds, envelope and BOM now have kind-specific checks. A BOM with unknown mass remains explicitly incomplete. | `5d50460f5`, `b388be34a` |

These digests detect inconsistent local records. They do not authenticate an external worker or establish numerical accuracy for other physics.

## UI results

[Mounted application and persistence tests](../../../tests/core_engineering/ui/application.test.mjs), [fresh provider process](../../../tests/core_engineering/ui/restart.mjs), [built browser workflow](../../../tests/core_engineering/ui/browser.mjs), [inspector checks](../../../new%20ui/src/store/ProjectContext.inspection.test.tsx) and [cross-language checks](../../../tests/core_engineering/ui/test_interop.py) cover the [original UI observations](../../engineering/core-architecture/ui.md). UI-01 through UI-06 are high severity, UI-07 medium.

| ID and owner | Before | After and negative control | Commits |
|---|---|---|---|
| UI-01 · Project edits | A 150 mm translation was saved as 150 m in a metre-tagged legacy row. | The mounted store saves 0.15 m. The sibling stays at zero, revisions are 2 and 1 and the contract survives two opens. Invalid files leave recovery storage intact. This exercises the transform command directly. | `c8d5a2eaf` |
| UI-02 · Material inspection | Missing material became structural steel and absent density became 7850 kg/m³. | Unknown material and density stay unknown. Mass is null, and quantitative report requests require an assigned material with valid density. Test synthetic density and missing lookup separately. | `4cdacfeba`, `d13d7255e` |
| UI-03 · Bill of materials | Two different boxes of the same kind were counted as two copies of the smaller one, totaling 0.314 kg. | Group by definition identity. At 7850 kg/m³ the two volumes of 20,000 and 40,000 mm³ give 0.157 + 0.314 = 0.471 kg. Two occurrences of the same definition still group at quantity two. | `4cdacfeba` |
| UI-04 · Geometry and cache | Changing a STEP mesh vertex without changing bounding size left the old result key current. | Attribute and index changes, including interleaved buffers, advance shape revision before autosave. The old result becomes stale. An unchanged repeat does not advance the revision. | `d7b3a64b1` |
| UI-05 · V1 interchange | Python accepted revision 9007199254740993. TypeScript dropped string density. | Both boundaries require integer revisions from 1 through 9007199254740991 and reject overflow, string, null, boolean, zero and negative density. An absent density is allowed. Large external identities remain strings. | `68652c87a`, `b0c417349` |
| UI-06 · Plate joints | A 6 m plate was accepted as 6 mm and a valid 0.006 m plate failed. | Normalize a copy for comparison. Reject 6 m, accept 0.006 m. Preserve authored units, joint IDs and endpoints. Invalid committed poses still fail. | `c8d5a2eaf` |
| UI-07 · CAD inspection | The 005 fixture saved two occurrences but exposed zero to the inspector. | Resolve two occurrences without duplicate editable bodies. Selecting the right plate gives world X bounds 110–170 mm and 0.56664 kg per plate, 1.13328 kg for the pair. The inspector supports boxes and principal-axis rotations. Unsupported projections report a limitation. | `ffd590525`, `183900fd9` |

## Findings beyond the original eighteen

* **Names and identity.** At `63d3c14f9`, creating two parts named “same” removed the first. Two assemblies with that label saved successfully but the staged reader rejected them. The latter was a regression in the repair. At `02370ffb4`, UUID lookup preserves both and name-only lookup returns null on ambiguity. Renaming restores unambiguous lookup. A conflicting object with a reused UUID is refused.
* **Native STEP bridge.** Launching the parent bridge from the repository root selected the wrong `cad_kernel` module and returned 500 for a valid STEP. Commit `1f5178cd9` resolves the intended kernel. The CAD and ImGui paths both reached HTTP 200 and rasterized a real drilled part.
* **Browser workflow.** The newly visible CAD-only project exposed a disabled Save control and example values such as 2.34 kg. Commit `183900fd9` enables export and suppresses sample properties. The built app opened, inspected and downloaded twice in separate Chromium contexts with backends blocked. The second input was the first download. Definitions, occurrences and results matched the original V1 data exactly.
* **Other previously documented cases.** CORE-01 now has an opt-in adjacent projection (`63d3c14f9`). A density change advances shape/material from 1/1 to 1/2, then a resize to 2/2. A skipped revision is refused. CORE-02 now checks the authored length unit in the experimental verifier (`b0c417349`). [Geometry controls](../../../tests/core_engineering/test_geometry.py) cover both. No automatic project conversion runs.

## Verification on the tested product

All final commands below exited 0. Suites overlap, so counts are listed individually. The architecture runner includes the CAD service contract tests. Four CTests also run inside the native replay.

| Check | Observed |
|---|---|
| Architecture runner | 324 pytest tests and 77 subtests, 5 Node tests, TypeScript compilation, both original patch scenarios on the live sources, HTTP refusal and restart tests, both demos. Six existing Pydantic deprecation warnings. |
| Native runner with STEP and ImGui enabled | 9/9 original cases, additional controls, WorkshopManager save/reopen/challenge, scene synchronization and Python ↔ C++ exchange passed. A 10 mm cube with a 4 mm bore produced 520 triangles with the through-hole visible. The ImGui import button and viewport draw emitted 7374 vertices. |
| Lightweight native build | All 10 registered CTests passed, including ECS API, bridge, assembly world bounds, simulation, kinematics, FEA, shared simulation and AI preview. |
| UI with local CAD service | Full type check and 491 tests across 56 files passed. jsdom lacks canvas rendering. The separate Vite build and Chromium file workflow passed with no page errors. |
| CAD profile | 38 tests and 7 subtests passed. |
| Additional CAD and bridge tests | Initially 62 passed and five drawing cases failed because trimesh could not import NetworkX. Added the existing AI requirements pin 3.2 to a temporary directory. All five passed in isolation, then 67 tests and 320 subtests passed together. 81 Shapely deprecation warnings. No dependency change in the repository. |

The local browser build's index.html SHA-256 was `2cecb7b9265e41a183754dcbc0ba567ac78544962525bea4b1e339920ecd5a78`. The generated STEP input was `1fe7fe4f0bb1919ce9e773fa0ed3c92b417edac3e631941cbba996717b475a87`. Build metadata and STEP timestamps can vary. Regenerate and compare the measured outcomes. The optional PyTorch fallback and unavailable ezdxf home cache did not prevent these tests. No learned result, packaged desktop installation, hardware reading or engineering certification was tested.

## Coordination and migration

[Planning PR 156](https://github.com/Enigmaticzain/szm_forge/pull/156) at `38058b2bacb742c168c82451e27aac60804d7cbd` still points to the PR 157 architecture and [research PR 158](https://github.com/Enigmaticzain/szm_forge/pull/158) at `21107cdfdc828a4e18b827585cb2d56a4f19cf17`. The planner reserves the following paths conditionally. We checked the four mappings, including the research manifest's digest of the original architecture manifest. The companion manifest supplies new evidence without altering any original pin, scheduling a migration or adopting external data.

| Slot and path | Evidence available | Remaining owner decision |
|---|---|---|
| 70 · `cad_service/part_contract.py` | CORE-01/02, UI-02/03/05, independent shape and material revisions and explicit units. | Shadow the optional adjacent projection on owner-approved data. Preserve local mm and world m. Approve the material snapshot, any legacy name aliases and identity sidecar. |
| 71 · `cad_service/result_validity.py` | JOB-02, late publication refusal and dependency tests. | Compare approved and existing propagation on a common snapshot. Keep intrinsic mass independent of pose and require pose for world inertia. No production world tensor is authorized by a local mass key. |
| 72 · `ai_service/solvers/jobs.py` | JOB-01 and NAT-05 protect the existing workers. The prototype tests stale 72,000 → 60,000 mm³ delivery, cancellation and restart. | Decide shared job retention and snapshot ownership. Keep cycle and life references offline. Graphite heat capacity supplies neither stiffness nor Poisson ratio. |
| 73 · `new ui/src/offline/projectPersistence.ts` | NAT-02/03, UI-01/06/07, two opens and recovery preservation. | Test copies and backup recovery on representative archives before opt-in writes. Require recognized required fields. STEP alone loses project identity. Keep revision and digest evidence with the original. |

**Rollout limits.** Rebuild native consumers together. The staged workshop save validates the complete set and backs up files before replacement. It attempts rollback on an ordinary write failure. Power loss during a multi-file swap still needs recovery testing. A metadata-only legacy TSV cannot reconstruct unsaved triangles. Keep such rows and retrieve verified geometry separately. Do not let older writers overwrite extended records. Recompute old solver evidence when terminal digests are absent. Old CAD records may still express units in typed field names. Unsupported or invalid results must stay historical.

**Open issues outside the eighteen cases.** CORE-03 still needs a host-approved editable design target. PERF-01 still concerns large-project edit cost. Display-name lookup and direct mutable mesh comparisons now scan the relevant data. Production device identity, replacement, calibration, clock correction and expiry policies remain owner decisions. No physical source was connected. No annual plan, research library, security workflow, repository protection or acceptance record changed.
