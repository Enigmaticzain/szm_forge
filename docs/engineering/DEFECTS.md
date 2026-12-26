# SZM Forge · Failure cases and regression criteria

Use [the single plan](../../agent_plans/README.md) for assignments. F-numbers are defect references only. Descriptions below reproduce dated findings. Check them on the current receiving SHA before closing a regression.

The approved Linux record includes the sketch repairs, unit, catalogue and metrology results within their tested scope. [PR 51](https://github.com/Enigmaticzain/szm_forge/pull/51) closed without direct merge. Its F15 repair is present in the [Set 2 candidate](https://github.com/Enigmaticzain/szm_forge/commit/8a43f4591851ccfb8272c0096625f5563aef1d23). See the subsequent Set 2 decision below. Its independent measurement checks belong to 1.016–1.020 and its product review to 2.002. The [off-origin boolean return](https://github.com/Enigmaticzain/szm_forge/blob/623bcdab886fb9c4bca51a7e27788ce8b2955ded/agent_plans/75-day-plan/evidence/P09/report.md) belongs to 1.009 and 2.001. Neither repair receives approval through this migration.

**18 December decision** · [Tests, exact heads and known limits](reviews/SET_7.md). F15, F16, F17 and F19 passed their Set 2 development review on `999b7a9db`. Repeat them on every new integration. Keep F18 open for the STEP reader. F20–F28 require a new product replay. A reference to a repair job is an assignment, never proof of a fix.

## F23 · Mixed-unit example loses its coordinate frame

**High · 3.002 → 10.003 and 10.010.** In [the sample producer](https://github.com/Enigmaticzain/szm_forge/blob/6c89ea7b9f2013a88797ccb5a8ef85075208d378/new%20ui/src/offline/mixedUnitExample.ts#L113-L168) both objects lack `lengthUnit`. The sample compares raw coordinates across different frames. In Chromium the block showed `DIMENSIONS (mm — unit not recorded)`. [The second test](https://github.com/Enigmaticzain/szm_forge/blob/6c89ea7b9f2013a88797ccb5a8ef85075208d378/new%20ui/tests/e2e/open-example.spec.ts#L227-L232) entered 100.05 in an mm editor and expected 100.05 stored, but received 0.10005. Do not patch only the selector or remove the warning from legacy files.

**Close when** new objects carry explicit units. Use centers −100 mm and +0.100 m. Display a 200 mm separation, enter +150 mm on the cube and measure +0.150 m after reopening. Compare mesh extents, physical size and persistent IDs. Cancel and corrupt input leave the previous document intact. Both example tests and the connected starter must pass.

## F24 · Exact STEP exchange lacks a traceable return

**Evidence gap · 6.001 → 10.011.** No dedicated 6.001 return found in the reviewed snapshot. Earlier fixtures alone cannot show a two-pass interchange of the newly drilled plate.

**Close when** identify the existing return or supply it, measure dimensions, axis and volume with an independent reader after two exports, and demonstrate a bounded refusal on malformed input without losing the editable project. Record flattening and distinguish exact from display meshes.

## F25 · Inspector can show a local estimate without live agreement

**High · 6.002 → 10.007 and 10.001.** [#79 limitations](https://github.com/Enigmaticzain/szm_forge/blob/20f9a07a9f7e6b5b9074b3983d10f84d7ffddbbf/docs/reports/6.002/report.md) describe an offline approximation. Hook tests exercise a simulated status. They cannot validate server bounds, contact or mass.

**Close when** select the second of two rotated occurrences. Reconcile its live ID, revision, world bounds and mass with its BOM row. Disconnect and edit. Preserve navigation, explicitly label estimates and discard late values on reconnect.

## F26 · Document contract diverges across the invalidation and recovery branches

**High · 7.001 and 8.002 → 10.001, 10.009 and 10.012.** `tests/test_cad_service_contract.py` on #80 adds a migration failure at line 158. The old test expects schema 1 and receives 2. [#84](https://github.com/Enigmaticzain/szm_forge/pull/84) already uses schema 3. #83 uses schema 1. All three versions change the same document path. Three other failures were already present on the parent.

**Close when** preserve the newest supported schema, migrate actual versioned fixtures, reject future versions safely, restore after interrupted writes and verify edit-specific invalidation. Deliver a delayed solve after undo and reopen. It must never replace the current result. Re-run the full service contract with the exact kernel.

## F27 · A passing check can skip the first complete engineering workflow

**High · 7.003 → 10.010 and 11.001.** [#81](https://github.com/Enigmaticzain/szm_forge/pull/81) stopped at the missing File action in strict mode. Its default mode skipped the same path. The combined product has the action but fails F23.

**Close when** `SZM_STARTER_STRICT=1` completes the full starter with a real service and the installed UI at the declared SHA, including measurement, local answer, pitch, gear edit and reopen. A hidden control must make the run fail. Service-off checks run separately. Zero unexpected skips.

## F28 · Integrated product differs from the worker checkouts

**Release blocker · 10.002, 10.023 and 10.024.** #84 has two failed jobs despite passing focused tests. #79, #80, #82, #83 and #85 diffs failed to apply cleanly to that product. [Comparison and CI evidence](reviews/SET_7.md#integration-evidence). The job logs did not establish a common cause.

**Close when** record one combined SHA, ancestry or tested replacement for every returned feature, actual pass/fail counts and the original errors. Rebuild both UIs, run the frontend and Linux jobs, match the installed build ID and package digest, then replay the starter, offline benchmark and rollback. Never force a green result by suppressing a test.

## F01 · DXF import changes a drawing’s physical dimensions

**High · CAD import · main and candidate.** Import closed, millimetre-unit DXF squares with edges of 10 mm and 100 mm into the sketch. Running the parser and the workbench’s 360 × 240 conversion produced an editable 168 mm edge for both, with no warning. The viewport fit factor is written into the segment coordinates. Extrusion then consumes those coordinates. [Import transform](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/dxfImport.ts#L234-L251) · [Workbench call](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/ModernApp.tsx#L270)

**Close when** model-space edge lengths survive import, zoom, extrusion and reopen. Exercise 10 mm, 100 mm and an inch-declared input with an independently measured 25.4 mm edge. Fit the view through camera controls. Replace the existing viewport-scaling test with separate geometry and display assertions.

## F02 · A 100 mm block exports to USD at 100 m

**High · Project units and CAD exchange · candidate.** Build a manual Mesh Block with the visible 100 × 100 × 100 mm dimensions. Its constructor stores raw values. The default USD writer declares metres and emits the same values. Reading the exported mesh with OpenUSD measured 100 m across, where the expected width is 0.1 m. A millimetre-tagged Plan 06 record also loses its tag when restored on the candidate. The recovery branch contains a partial fix for the tagged path. [Block authoring](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/components/BodyDesign/ComponentDesignView.tsx#L83-L98) · [Project codec](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L135-L149) · [USD writer](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/usdExport.ts#L107-L131) · [Recovery implementation](https://github.com/Enigmaticzain/szm_forge/blob/7d4b24d6383c216f800b96132cfd2a7cb5f54693/new%20ui/src/offline/usdExport.ts)

**Close when** manual and tagged 100 mm blocks measure 0.1 m in a fresh USD reader, before and after save/reopen. Translate one by 50 mm and measure 0.05 m. Include a known metre-authored part. Preserve units through codecs and document how ambiguous older records are handled before rewriting them.

**Disposition · Accepted for project recovery and USD export on the review branch.** Chromium created a 100 mm block, placed it at +50 mm, imported a 10 mm STEP cube, saved the mixed scene and reopened it in a fresh profile. OpenUSD measured widths of 0.100 m and 0.010 m, with the block at +0.050 m both before and after reopening. Tagged parts retain their physical size on metre and millimetre output stages. Legacy untagged data keeps its historical interpretation and the exporter names the affected part in a warning. Mixed-unit viewport operations and booleans still require their own acceptance check.

## F03 · Project restore accepts a joint between missing parts

**High · Project persistence and assembly · candidate and project recovery.** Start with an otherwise valid version 1 project, empty body parts, and a bolt joint with ID `j`, endpoints `A` and `B`, size 10 and position (0,0,0). `restoreProjectFile` accepts it and replaces the recovery copy with the dangling joint. The decoder validates the endpoint fields as strings. [Joint validation](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L303-L305) · [Recovery write](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L336-L345)

**Close when** a missing endpoint produces a diagnostic naming the joint and missing part, and leaves the prior saved project intact. A valid two-part joint must survive reopen with its original IDs. Exercise import and the normal save path.

## F04 · Left-hand threaded rod loses its thread

**High · CAD standard parts · candidate.** POST `/cad/standard-part` with part `threaded_rod`, size `M8`, length 20 and `left_hand=true`. The response reports success, 8 mm major diameter, 1.25 mm pitch and 16 turns. The mesh is a smooth cylinder about 6.45 mm wide with 256 triangles. The right-hand control spans 8 mm and has 8,724 triangles. The left-hand ridge travels into negative Z and is trimmed away. [Helical sweep](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L326-L335) · [End trimming](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L391-L404) · [Workbench insertion](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/webui/src/components/CadWorkbench.tsx#L499-L517)

**Close when** sections of both exported rods show the specified major diameter and pitch along the working length, with opposite winding. Measure the mesh or solid independently of its metadata. Triangle count is a diagnostic and may change with tessellation.

**Disposition · Accepted for the tested mesh workflow on the review branch.** From the live dashboard, Chromium inserted a left-hand M8 rod and downloaded its STL through the application proxy. Independent cross-sections of the two 20 mm rods measured 8.000 mm major diameter and 1.250 mm pitch. Quarter-turn axial shifts were −0.3125 mm and +0.3125 mm. Each mesh was watertight. A second M6 fixture produced 1.000 mm pitch and opposite winding. Exact-kernel standard-part STL/STEP routing and packaged desktop acceptance remain separate release checks.

## F05 · Assembly bounds ignore part placement

**High · CAD assembly report · candidate.** POST `/cad/assembly-report` with two 10 mm cubes centred at x = 0 and 100 mm. It reports x = −5 to +5 mm, width 10 mm. The assembled geometry spans −5 to +105 mm, width 110 mm. The report transforms the centre of mass and then reads each mesh’s local bounds. [Aggregation](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L728-L749) · [Published dimensions](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L775-L781)

**Close when** each transformed part lies inside the reported world-space bounds. Test the two cubes, a rotated non-cubic part, a repeated pattern and a single part at the origin. Show the corrected dimensions in the dashboard assembly report.

## F06 · The bill of materials depends on insertion order

**High · CAD reporting and materials · candidate API.** Use the F05 cubes with per-item densities of 1,000 and 9,000 kg/m³. Reported individual masses are 0.001 and 0.009 kg. The assembly total is 0.010 kg. The grouped bill lists 0.002 kg, or 0.018 kg when item order reverses. It groups by geometry and multiplies the first rounded unit mass by quantity. The dashboard currently sends one common density. [Density overrides](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L705-L709) · [BOM grouping](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L752-L770)

**Close when** the mixed-material line masses reconcile to 0.010 kg in either order, identical parts of the same specification still group correctly, and a high-count light-part fixture retains precision until display rounding.

## F07 · The structural estimator fails to distribute the full applied load

**High · Structural physics · main and candidate.** Run `solveStructuralBackend(presetLadder('MAT-STEEL-STRUCT'), 'MAT-STEEL-STRUCT', 200)` and sum the assigned member `force_N` values. Applied weight is 1,962 N at 9.81 m/s². The ladder receives 1,944.051764 N and the table preset receives 1,954.858120 N. The denominator changes for each member. The native implementation contains the same normalization logic. [TypeScript shares](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/structuralSolver.ts#L54-L73) · [Native implementation](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/src/WebAPI/StructuralSolveService.cpp#L71-L104)

**Close when** this estimator’s assigned load fractions sum to one for unequal and symmetric members, independent of ordering. Verify zero applied load and native/offline parity. Record the estimator’s assumptions with its output. Load balance is one necessary check before using the stress results.

## F08 · The hex-bolt menu offers a size the builder rejects

**Medium · Parts catalogue · candidate.** GET `/cad/standard-parts` advertises `1/4-20` for hex bolts. Submitting that exact option with length 40 mm to `/cad/standard-part` returns HTTP 422 because the hex-head table covers metric sizes only. M8 with the same length succeeds. [Advertised options](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L1386-L1392) · [Hex-bolt form](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L1415-L1424) · [Builder](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L445-L452)

**Close when** every selectable hex-bolt designation builds with its matching head standard or the catalogue explicitly shows the unavailable combination before selection. Keep supported inch-thread choices for other part families. Add a catalogue-to-builder contract test.

## F09 · The AI evaluator credits an explicitly incorrect final answer

**High · AI evaluation · PR #15 only.** Score “Convert an authored 100 mm width to metres” with expected 0.1 m. The actual `run_eval` marks “0.1 m is incorrect. My final answer is 2 m.” as a numeric pass. A plain 2 m fails and a plain 0.1 m passes. Scoring searches the entire text for any matching quantity. This can make release comparisons reward a model for quoting a value it rejects. [Evaluator](https://github.com/Enigmaticzain/szm_forge/blob/9f3bafdd6bba7c17a0eb66bc312aa14adc5f7ab6/ai_service/eval/harness.py#L210-L222) · [Quantity matcher](https://github.com/Enigmaticzain/szm_forge/blob/9f3bafdd6bba7c17a0eb66bc312aa14adc5f7ab6/ai_service/eval/numeric.py#L253-L264)

**Close when** the scorer evaluates an identified final quantity or records an ambiguous answer as unscored/incorrect. Test negation, quoted context, intermediate calculations, contradictory answers, valid alternate units and a correct final answer. Rerun and version the evaluation results.

## F10 · A malformed local snapshot blocked startup on the former main branch

**Fixed on main · Project persistence.** Supply local storage key `szm_forge_project_v1` with valid JSON `null`, or a version 1 record whose body parts are an object or contain a null item. On the original main revision the hydration function throws during provider initialization. On PR #13 the same inputs return empty data and a warning. Carry forward the decoder and its error handling. Before closing on the release, exercise startup from a bad snapshot and a valid historical project in the shipped UI. [Main hydration](https://github.com/Enigmaticzain/szm_forge/blob/369402bb52d03288d541f0abe6dcf7fc0cbc72bc/new%20ui/src/offline/projectPersistence.ts#L200-L225) · [Candidate decoder](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L264-L282) · [Candidate recovery](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L390-L406)

## F11 · Sketch coordinates silently change scale

**Original failure.** On `56e23a34b`, changing a 100 × 60 mm rectangle to 0.1 × 0.06 m while keeping a 6 mm depth returns 3.6 × 10⁻¹¹ m³ instead of 3.6 × 10⁻⁵ m³. Both Python extrusion aliases return 200. They also accept an unsupported sketch unit and string depth. This is distinct from the 999 to 1000 mm depth discontinuity, which #45 repaired. Inspect cad_service/main.py, forgeApi.ts and FastAPIBridge.cpp. Keep stored millimetre records unchanged.

**Close when** both CAD backends, both HTTP aliases and the actual editor agree on the reference volume and reject invalid units and types. Run `python3 agent_plans/75-day-plan/check_sketch.py --source` in each CAD environment. Test the installed Node routes with `--port 8000 --node`. The probe checks the transient editor payload. Test constrained geometry and the native bridge separately.

## F12 · Incomplete profiles produce solids

**Original failure.** Delete the fourth edge of the rectangle or add a disconnected line. Both requests returned a successful 36,000 mm³ solid. Validate closure, connectivity and complete consumption of profile edges before constructing geometry. Distinguish construction geometry from profile edges.

**Close when** these malformed cases return a structured 422 without a volume, the last valid project survives and a valid reversed or reordered loop still works. The F11 probe covers both basic failures. Add new adversarial cases independently.

**Additional reproduction on [PR #47](https://github.com/Enigmaticzain/szm_forge/pull/47) at `c4f1164e5`.** A 37 × 13 × 7 mm extrusion with its last endpoint at (0, 0.01) mm returned 3367 mm³. Translating it by 0.02 mm in Y gave 422. An internal gap from (36.98, −0.02) to (37.02, 0.02) mm passed despite measuring 0.05657 mm. Cyclic reordering changed the verdict. Adding a real circle silently kept the whole rectangle. A construction diagonal blocked it. A single zero-radius circle returned 500. The offline editor could also extrude only the largest contour. Keep these cases in `tests/test_sketch_plate_013.py` and `new ui/src/offline/profileLoops.test.ts`. Require one unambiguous contour and check every endpoint pair in millimetres. Recheck the actual editor before closing.

**Constrained and native follow-up on `bad1e5484`.** Using the assignment 013 plate, removing the last real edge returned the full 36,000 mm³ even when the solved profile was invalid. Two missing edges returned an invented 18,000 mm³ triangle. The constrained branch treated 0.1 × 0.06 m as mm. In the native bridge, the general profile builder implicitly closed open chains. The extrusion preview accepts a single line loop or circle. Route constrained models to the CAD service. Native preview accepts the flat representation only. Run `tests/test_sketch_plate_013.py` and `scripts/check_sketch_profiles.py` on the installed APIs. Keep F13 evidence tied to the fixed revision.

## F13 · Missing release evidence on the repaired revision

**Original release check.** The [exact plate check](https://github.com/Enigmaticzain/szm_forge/actions/runs/49123307386) passed. The full release workflow's push filters exclude fix branches. No full Actions release run was listed on the reviewed #45 head. The author's local evidence is useful but needs an independent installed replay. Do not reuse a run from the parent revision.

**Additional reproduction.** [Full build 49142674442](https://github.com/Enigmaticzain/szm_forge/actions/runs/49142674442) stopped before packaging on `c4f1164e5`. The mesh test environment lacked SciPy for `trimesh.body_count` in `test_mesh_hand_pitch_and_simplified_display`. Keep that dependency in the mesh test requirements. Re-run the full workflow and inspect the downloaded build, including the installer after moving the archive.

**Close when** an independent reviewer verifies the proposed commit, clean native/UI identity, moved archive, launcher, tarball web services, AppImage, first-attempt browser results and rollback. Record an actual workflow or equivalent reproducible build log plus artifact hashes.

## F14 · Exact result rejected by the metrology test

**Test corrected here · 002 accepted 14 December 2026.** The original tests/test_metrology_oracle.py read a mesh-only watertight field for an exact solid and labelled every result tessellated. Reproduced a KeyError in exact mode. The revised test checks one valid exact B-Rep or a watertight tessellated solid, the kernel identity and the relevant bounds and volume tolerances. It does not change application behavior. Drilled volume must match 36,000 − π × 4.5² × 6 mm³ within 0.00001 mm³ for exact or 3 mm³ for mesh.

## F15 · Open sketch profiles still produce solids through the measurement route

**Set 1 retest** · [1.016–1.020](reviews/SET_1.md) reproduced the defect on #48 and verified the proposed #51 correction on both kernels. The exact route matrix went from 12 failures to zero. The mesh route matrix went from nine to zero. Keep F15 open until the integrated product passes 2.002.

**Under review in 2.002.** Found 14 December 2026 on `86967f4b9` while reviewing 014.
`POST /cad/mass-properties` ignores `SketchSpec.closed`. A three-point profile
declared open and the same profile declared closed both return a successful
solid of 18,000 mm³, which is the triangle the open chain silently forms. The
editor extrusion route does reject the same input with
`open sketch perimeter: close the profile before extrusion`, so the two entry
points disagree.

This is F12's failure mode on the measurement path rather than the editor, and
it sits behind the same principle: never return a volume for a profile the
caller declared incomplete.

```python
{"spec":{"kind":"sketch","points":[[0,0],[100,0],[100,60]],"closed":False,"height":6}}
# -> 200 {"volume_mm3": 18000.0}
```

**Close when** `closed=false` on an unclosed chain is refused with a structured
422 and no volume, the extrusion route keeps its current refusal, a closed
identical chain still measures the same volume, and a saved document is left
untouched by the rejected measurement. Add the case to
`tests/test_sketch_plate_013.py` or a dedicated adjacent module and cover both
CAD environments.

## F16 · Inspector edits lose occurrence revision history

**Receiving job** [2.001](../../agent_plans/sets/2/2.001.md) · [Reproduction 1.007](reviews/SET_1.md)

On #48, two metre-tagged inspector edits preserve the final coordinate but leave the occurrence revision at 1 after both edits. The original #49 viewport input at `90cefe8c4` lost the occurrence contract. Recheck the combined head. Require revisions 1 → 2 → 3, net +0.025 m, stable IDs and an unchanged sibling after reopen.

## F17 · Off-origin cut moves the part

**Receiving job** [2.001](../../agent_plans/sets/2/2.001.md) · [Reproduction 1.009](reviews/SET_1.md)

A translated cut on the original #49 input at `90cefe8c4` moves minimum X from the expected 0 mm to −50 mm. The proposed correction passes in isolation. Require all 12 controls on the integrated product, including centroid and persistence.

## F18 · Malformed STEP inputs can terminate the JavaScript reader

**Receiving job** [6.001](../../agent_plans/sets/6/6.001.md) · [Reproduction 1.024](reviews/SET_1.md)

The reader raised WebAssembly runtime errors on three malformed fixtures. Run those cases in isolation. Require a bounded refusal, no partial geometry or project mutation and a successful valid import afterward. Retain the independent units and geometry checks.

## F19 · Set 2 package retrieval failed after upload

**Owner** Set 2 integrator for the combined review of [2.001](../../agent_plans/sets/2/2.001.md) and [2.002](../../agent_plans/sets/2/2.002.md). Cross-reference F13 and the later packaging replay in [10.002](../../agent_plans/sets/10/10.002.md).

**Observed** The [Linux job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49772377447/job/153334142978) for `8a43f4591851ccfb8272c0096625f5563aef1d23` passed the extracted tarball and AppImage smoke tests. It uploaded `szm-forge-linux-x86_64`. Step 23 then failed to retrieve that name. Step 24 skipped byte comparison, reinstall and rollback. The Actions run later listed [artifact 16988115151](https://github.com/Enigmaticzain/szm_forge/actions/runs/49772377447/artifacts/16988115151) at 101,999,223 bytes with ZIP SHA-256 `9102643ab52b335fcfb87c39bb3fecfd75eed8cf3f3d588076be601f8856ac0e`. This is the uploaded ZIP digest. Hash the enclosed tarball separately. The cause of the failed lookup remains unconfirmed.

**Reproduce and resolve** Review the [upload and download steps](https://github.com/Enigmaticzain/szm_forge/blob/8a43f4591851ccfb8272c0096625f5563aef1d23/.github/workflows/full-build-release.yml#L268-L292). Check the exact run ID, head SHA, artifact ID, expiry and digest before extracting. Distinguish a missing or expired artifact from a failed name lookup. If reproducible, test a scoped workflow repair using the upload step’s artifact ID and a bounded retry for availability. Retain failure on an absent, substituted or corrupt download. Keep the original package smoke checks intact.

**Close when** the integrator links a successful download for the final tested commit, verifies the ZIP digest, compares every extracted file with the producing build, and runs `scripts/smoke_downloaded_release.sh` on the retrieved tarball with that commit. Record installation, launch identity and rollback outcomes in the combined review. A local `dist/` smoke or a previous build is insufficient.

**Replay update, 17 December 2026** · [The later Linux job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49807079077/job/153453918618) on `999b7a9db` passed retrieval, comparison, reinstall and rollback. Keep the same checks on the combined product.

## F20 · Assistant uses raw coordinates as millimetres

**Current repair** 10.004. On #84 the same 0.01 m cube still returned 7.800000000000002e−9 g. An unknown unit was accepted.

**Receiving job** [4.002](../../agent_plans/sets/4/4.002.md) · [Measured comparison](reviews/SETS_2_5.md#reproduce-the-assistant-error)

On `fef4d6d60` the 0.01 m cube at 7800 kg/m³ returns 7.8 × 10⁻⁹ g in chat. The 3.003 inspector sends a 10 mm box to CAD, which returns 0.0078 kg. A missing length unit still produces an answer. The fingerprint omits the authored unit.

**Close when** both UIs resolve the same occurrence, revision, units, density and geometry through the 3.003 resolver. The two unit representations must each give 7.8 g. Reject unknown units, invalidate a unit-only edit, discard a late reply and verify that asking changes no project data.

## F21 · Two-plate preview creates a hole independently of CAD

**Current repair** 10.005. On #84 the default diameter and centered arc persist at lines 466–503.

**Receiving job** [5.002](../../agent_plans/sets/5/5.002.md) · [Source](https://github.com/Enigmaticzain/szm_forge/blob/a2c23509050f916f3a85850996aaecdc5d32c148/new%20ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx#L465-L502)

The preview draws a centered opening with a default 9 mm diameter independently of the drilled plate. Its local positioning calculation and the native mate probe run separately. This cannot establish that the displayed joint follows the authored hole after a datum edit.

**Close when** the same persistent hole and port references drive the preview, accepted constraint result and reopened assembly. Move the hole off center and verify alignment in world coordinates. Suppress the hole or select a wrong-hand nut and reject the commit atomically. Measure pose and DOF after undo and reopen.

## F22 · Invalid placement and stale world-bounds display

**Current repair** 10.001 and 10.006. #79 covers a different code path. Check the live HTTP response and installed dashboard.

**Receiving job** [4.001](../../agent_plans/sets/4/4.001.md) · [Independent controls](https://github.com/Enigmaticzain/szm_forge/blob/f8a694aed1f47b10a6e0c3a9b30d33b3b16cdbbb/handoff/1.021/bounds.py)

On `999b7a9db` the standard verifier passed 28/28, but the 1.021 audit reported HTTP 500 on a non-finite placement. It also found that the prebuilt dashboard lacked world-bounds markers and the C++ header had no production C++ callers. Browser display was not independently verified by this audit.

**Close when** a non-finite placement is refused with HTTP 422 before serialization and the installed workbench displays the service’s world bounds for translated and rotated instances. Confirm the 110 mm envelope in either insertion order. Distinguish the native header test from actual application integration.

## Integration note · 17 December 2026 · Sets 2–5 combined head

The Sets 2–5 integration branch combines the Set 2 candidate `999b7a9db`
(PR #49) with jobs 3.001, 3.002, 3.003, 4.002, 5.001, 5.002, 5.003 and the
2.001 evidence return (PR #70, `d2abab11f`). F16, F17, F20 and F21 now sit
on that combined head; their receiving-job evidence is carried in
`docs/reports/<job>/` on the same branch. F15 and F19 keep their existing
conditions against this head. **No defect is closed by the integration:**
each entry still requires the independent replay it names, and acceptance
remains with the release owner. The full CI script
(`scripts/run_ci_checks.sh`) and both application suites were run on the
combined head; the exact commands and results are in the pull request
description.

## Delivery audit · 22 December 2026 · main `d460619d3`

Evidence and PR dispositions are in the [delivery audit](../reports/ops-readiness-2027/INVENTORY.md).

## F29 · Tooling tests read live reports

**High · every batch from 11.** `test_set_cycle::test_dispatch_is_separate_from_review` expects 24 issued Set 11 prompts from the real `docs/reports`, so one published 11.x return fails it. `test_dispatch::test_board_works_when_github_is_unavailable` fails once 11B is published. PR #148 has a red `tooling` check for this reason.

**Close when** both tests use an isolated report tree and the suite passes with batches 11 and 12 simulated as published.

**In review** · [#152](https://github.com/Enigmaticzain/szm_forge/pull/152): both tests use an isolated report tree; the simulated batches pass.

## F30 · Cached asset approval ignores dependency changes

**High (rights) · 11.019.** `check_cached_approval` compares only the root SHA-256, package ID and revision. Changing `dependencies[0].sha256` in the approved fixture, or adding a nested dependency, keeps the approval valid. No service calls it yet.

**Close when** a changed, added, removed or re-rated dependency invalidates the cache, an unchanged asset stays valid, and 11.019 replays it.

**In review** · [#152](https://github.com/Enigmaticzain/szm_forge/pull/152): `approval_fingerprint` covers the dependency closure and rights. 11.019 still has to replay it.

## F31 · The reviewer's row blocks `ready`

**High (delivery) · Sets 11–67.** A ready return needs every brief row to pass, including `[C2] A separate reviewer repeats…`, but the procedure asks for that reviewer only after the PR is ready, and `finish.py` refuses drafts. #146 and #150 are held by the reviewer row alone; #130, #136, #147 and #149 also have other unrun or failed rows. #148 filled the row with a second method from its own session.

**Close when** a ready return can leave the reviewer row `not-run`, and merging still requires an independent replay that covers it on the exact head.

**In review** · [#152](https://github.com/Enigmaticzain/szm_forge/pull/152): implemented with tests; needs maintainer review as a policy change.

## F32 · Dispatch starts one Git process per published return

**Medium (scale).** `working_products` runs `git show` for every worker return. A synthetic 10,400-assignment plan takes 141 s in 11,639 processes; the dispatch job stops at 10 minutes. See [the benchmark](../reports/ops-readiness-2027/bench_scale.py).

**Close when** the same benchmark uses a few processes per batch and missing or altered returns are still refused.

**In review** · [#152](https://github.com/Enigmaticzain/szm_forge/pull/152): 12.5 s and 1,295 processes on the same benchmark.

## F33 · Malformed dependencies are dropped and the asset is allowed

**High (rights) · 10.020 and 11.019.** A dependency written as a path string, or `dependencies` written as an object, is skipped without a diagnostic. `evaluate_bundle(asset, "redistribute")` then returns `allowed`, against the contract that unknown dependencies cannot bundle.

**Close when** every unreadable entry makes all actions `unknown`, keeps a reference and records a diagnostic.

**In review** · [#152](https://github.com/Enigmaticzain/szm_forge/pull/152): unreadable entries block every action. 11.019 still has to replay it.

## F34 · Closing dev mode kills unrelated processes

**High (data loss on the user's machine) · desktop with `SZM_UI_DEV=1`.** `ReactUIManager::StopDevServer` ran `pkill -f 'vite'`, so exiting the app killed every process whose command line contained "vite": other dev servers, test runners, an editor open on `vite.config.ts`.

**Close when** only the server the app started is stopped, a decoy process with "vite" in its name survives, and Ctrl+C still stops the server.

**In review** · [#152](https://github.com/Enigmaticzain/szm_forge/pull/152): the app launches Vite directly and signals that PID; a `g++` harness shows the decoy surviving.

## F35 · A ready assignment passes without a claim

**High (delivery) · every numbered assignment.** `returns.py::require_owner` refused a stamp only when another session held the claim or this checkout had lost its own. With a ledger that held only 11.001, two fresh clones each stamped 11.002 `ready` without claiming it, and `check_pr` accepted both. `check_pr`, dispatch and `finish.py` never read ownership. The worker prompt also told agents to continue with open PRs as the record when ownership was not activated.

**Close when** a `ready` worker or integration return needs a live claim, its PR carries a receipt (assignment, branch, session, tested revision) that matches the shared ledger after release, transfer and expiry, a second separate submission is refused, no token is published, blocked reports and returns already on main stay valid, and no instruction offers a way around the claim.

**In review** · [#154](https://github.com/Enigmaticzain/szm_forge/pull/154): implemented with regressions in `scripts/test_submissions.py`. Production effect starts when the owner activates the ledger. Until then numbered `ready` PRs are refused.

## F36 · A copied submission starts the integration

**High (delivery) · every numbered assignment.** PR discovery did not read the PR's branch. When the tested commit and receipt of 11.002 were copied from `arena/owner` to `arena/sibling`, `returns.py pr` refused the sibling PR but dispatch counted it as `ready` and issued 11B.001.

**Close when** discovery carries branch, repository, target, draft state and title, the PR check, dispatch and `finish.py` give the same verdict, and a sibling PR keeps a 24-worker batch open and names the recorded branch.

**In review** · [#155](https://github.com/Enigmaticzain/szm_forge/pull/155), for #154: one rule, `returns.inspect_pr`, decides for all three. Regressions in `scripts/test_eligibility.py`.

## F37 · A change after testing starts the integration

**High (delivery) · every numbered assignment.** Dispatch and `finish.report` never compared the tested revision with the PR head. A product change pushed after `stamp` was refused by `returns.py pr`, counted as `ready` by dispatch, which issued 11B.001, and accepted by `finish.report`.

**Close when** only `return.json` may differ between the tested revision and the head, renames count as a removal and an addition, unreadable history stays `unverified`, and the finished work is named in the recovery brief.

**In review** · [#155](https://github.com/Enigmaticzain/szm_forge/pull/155), for #154: checked by the same rule as F36.

## F38 · Other gaps between the PR check, dispatch and completion

**Medium to high (delivery) · found in the F36 and F37 lifecycle audit.**

- A file moved onto `return.json` hid its removal from all three tools.
- PRs from a fork, or into another branch than main, could count. A fork's `blocked` return could close a batch.
- Dispatch counted drafts, invalid titles and PRs that edit another worker's return.
- Unreadable GitHub data or history could still lead to integration.
- An untracked local `return.json` counted as published work.
- An integration PR could contain a worker return without that worker's tested history.
- `returns.py check` did not notice a wrong branch before the push.
- The health dashboard showed zero duplicate PRs when GitHub was not read.

**Close when** each case has a regression that fails without its guard.

**In review** · [#155](https://github.com/Enigmaticzain/szm_forge/pull/155), for #154: 20 guards were removed in turn, and the tests failed every time.
