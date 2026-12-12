# SZM Forge mistakes register

Snapshot of the 8 December review. Each finding names its primary repair or regression assignment. The schedule also lists follow-on checks.

Last reviewed 8 December 2026. Two local repairs passed independent measurements and are ready for integration (F02 and F04). F10’s decoder fix reached main. Seven other findings remain in this register. The release decision for dimension-critical assembly is on hold pending integration and the assembled-product checks.

**Review boundary.** The original review compared historical main `369402bb5`, the unified candidate `4e63a8aca`, and the independent AI evaluation branch. PR #16 promoted the candidate. The current review starts from main `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. The checked CAD, UI source and CAD contract-test paths have no differences between the original candidate and this main revision. F09 concerns evaluation code on a separate branch. [Current main snapshot](https://github.com/Enigmaticzain/szm_forge/tree/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41) · [Merged baseline](https://github.com/Enigmaticzain/szm_forge/pull/16) · [AI evaluation](https://github.com/Enigmaticzain/szm_forge/pull/15)

**Review branch and patch.** The combined review head is `7d81b997e3f466eea81cbd3c55eabe07b0ae8046`, based on main `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Apply the mailbox on a review branch with `git am agent_plans/75-day-plan/baselines/SZM-Forge-reviewed-CAD.mbox` and rebuild the shipped UI. The final review passed all 146 frontend tests, all nine CAD contract tests and strict TypeScript checks. The production UI build and mixed-scene Chromium/OpenUSD replay passed. The repair package awaits GitHub integration and packaged desktop acceptance. [Download F02 and F04 reviewed Git patches](baselines/SZM-Forge-reviewed-CAD.mbox)

# Engineering findings

## F01 · DXF import changes a drawing’s physical dimensions

Primary assignment 006.

**High · CAD import · main and candidate.** Import closed, millimetre-unit DXF squares with edges of 10 mm and 100 mm into the sketch. Running the parser and the workbench’s 360 × 240 conversion produced an editable 168 mm edge for both, with no warning. The viewport fit factor is written into the segment coordinates. Extrusion then consumes those coordinates. [Import transform](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/dxfImport.ts#L234-L251) · [Workbench call](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/ModernApp.tsx#L270)

**Close when** model-space edge lengths survive import, zoom, extrusion and reopen. Exercise 10 mm, 100 mm and an inch-declared input with an independently measured 25.4 mm edge. Fit the view through camera controls. Replace the existing viewport-scaling test with separate geometry and display assertions.

## F02 · A 100 mm block exports to USD at 100 m

Primary assignment 003.

**High · Project units and CAD exchange · candidate.** Build a manual Mesh Block with the visible 100 × 100 × 100 mm dimensions. Its constructor stores raw values. The default USD writer declares metres and emits the same values. Reading the exported mesh with OpenUSD measured 100 m across, where the expected width is 0.1 m. A millimetre-tagged Plan 06 record also loses its tag when restored on the candidate. The recovery branch contains a partial fix for the tagged path. [Block authoring](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/components/BodyDesign/ComponentDesignView.tsx#L83-L98) · [Project codec](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L135-L149) · [USD writer](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/usdExport.ts#L107-L131) · [Recovery implementation](https://github.com/Enigmaticzain/szm_forge/blob/7d4b24d6383c216f800b96132cfd2a7cb5f54693/new%20ui/src/offline/usdExport.ts)

**Close when** manual and tagged 100 mm blocks measure 0.1 m in a fresh USD reader, before and after save/reopen. Translate one by 50 mm and measure 0.05 m. Include a known metre-authored part. Preserve units through codecs and document how ambiguous older records are handled before rewriting them.

**Disposition · Accepted for project recovery and USD export on the review branch.** Chromium created a 100 mm block, placed it at +50 mm, imported a 10 mm STEP cube, saved the mixed scene and reopened it in a fresh profile. OpenUSD measured widths of 0.100 m and 0.010 m, with the block at +0.050 m both before and after reopening. Tagged parts retain their physical size on metre and millimetre output stages. Legacy untagged data keeps its historical interpretation and the exporter names the affected part in a warning. Mixed-unit viewport operations and booleans still require their own acceptance check.

## F03 · Project restore accepts a joint between missing parts

Primary assignment 008.

**High · Project persistence and assembly · candidate and Plan 01 recovery.** Start with an otherwise valid version 1 project, empty body parts, and a bolt joint with ID `j`, endpoints `A` and `B`, size 10 and position (0,0,0). `restoreProjectFile` accepts it and replaces the recovery copy with the dangling joint. The decoder validates the endpoint fields as strings. [Joint validation](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L303-L305) · [Recovery write](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L336-L345)

**Close when** a missing endpoint produces a diagnostic naming the joint and missing part, and leaves the prior saved project intact. A valid two-part joint must survive reopen with its original IDs. Exercise import and the normal save path.

## F04 · Left-hand threaded rod loses its thread

Primary assignment 003.

**High · CAD standard parts · candidate.** POST `/cad/standard-part` with part `threaded_rod`, size `M8`, length 20 and `left_hand=true`. The response reports success, 8 mm major diameter, 1.25 mm pitch and 16 turns. The mesh is a smooth cylinder about 6.45 mm wide with 256 triangles. The right-hand control spans 8 mm and has 8,724 triangles. The left-hand ridge travels into negative Z and is trimmed away. [Helical sweep](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L326-L335) · [End trimming](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L391-L404) · [Workbench insertion](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/webui/src/components/CadWorkbench.tsx#L499-L517)

**Close when** sections of both exported rods show the specified major diameter and pitch along the working length, with opposite winding. Measure the mesh or solid independently of its metadata. Triangle count is a diagnostic and may change with tessellation.

**Disposition · Accepted for the tested mesh workflow on the review branch.** From the live dashboard, Chromium inserted a left-hand M8 rod and downloaded its STL through the application proxy. Independent cross-sections of the two 20 mm rods measured 8.000 mm major diameter and 1.250 mm pitch. Quarter-turn axial shifts were −0.3125 mm and +0.3125 mm. Each mesh was watertight. A second M6 fixture produced 1.000 mm pitch and opposite winding. Exact-kernel standard-part STL/STEP routing and packaged desktop acceptance remain separate release checks.

## F05 · Assembly bounds ignore part placement

Primary assignment 018.

**High · CAD assembly report · candidate.** POST `/cad/assembly-report` with two 10 mm cubes centred at x = 0 and 100 mm. It reports x = −5 to +5 mm, width 10 mm. The assembled geometry spans −5 to +105 mm, width 110 mm. The report transforms the centre of mass and then reads each mesh’s local bounds. [Aggregation](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L728-L749) · [Published dimensions](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L775-L781)

**Close when** each transformed part lies inside the reported world-space bounds. Test the two cubes, a rotated non-cubic part, a repeated pattern and a single part at the origin. Show the corrected dimensions in the dashboard assembly report.

## F06 · The bill of materials depends on insertion order

Primary assignment 019.

**High · CAD reporting and materials · candidate API.** Use the F05 cubes with per-item densities of 1,000 and 9,000 kg/m³. Reported individual masses are 0.001 and 0.009 kg. The assembly total is 0.010 kg. The grouped bill lists 0.002 kg, or 0.018 kg when item order reverses. It groups by geometry and multiplies the first rounded unit mass by quantity. The dashboard currently sends one common density. [Density overrides](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L705-L709) · [BOM grouping](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/main.py#L752-L770)

**Close when** the mixed-material line masses reconcile to 0.010 kg in either order, identical parts of the same specification still group correctly, and a high-count light-part fixture retains precision until display rounding.

## F07 · The structural estimator fails to distribute the full applied load

Primary assignment 063.

**High · Structural physics · main and candidate.** Run `solveStructuralBackend(presetLadder('MAT-STEEL-STRUCT'), 'MAT-STEEL-STRUCT', 200)` and sum the assigned member `force_N` values. Applied weight is 1,962 N at 9.81 m/s². The ladder receives 1,944.051764 N and the table preset receives 1,954.858120 N. The denominator changes for each member. The native implementation contains the same normalization logic. [TypeScript shares](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/structuralSolver.ts#L54-L73) · [Native implementation](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/src/WebAPI/StructuralSolveService.cpp#L71-L104)

**Close when** this estimator’s assigned load fractions sum to one for unequal and symmetric members, independent of ordering. Verify zero applied load and native/offline parity. Record the estimator’s assumptions with its output. Load balance is one necessary check before using the stress results.

## F08 · The hex-bolt menu offers a size the builder rejects

Primary assignment 011.

**Medium · Parts catalogue · candidate.** GET `/cad/standard-parts` advertises `1/4-20` for hex bolts. Submitting that exact option with length 40 mm to `/cad/standard-part` returns HTTP 422 because the hex-head table covers metric sizes only. M8 with the same length succeeds. [Advertised options](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L1386-L1392) · [Hex-bolt form](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L1415-L1424) · [Builder](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/cad_service/standard_parts.py#L445-L452)

**Close when** every selectable hex-bolt designation builds with its matching head standard or the catalogue explicitly shows the unavailable combination before selection. Keep supported inch-thread choices for other part families. Add a catalogue-to-builder contract test.

## F09 · The AI evaluator credits an explicitly incorrect final answer

Primary assignment 091.

**High · AI evaluation · PR #15 only.** Score “Convert an authored 100 mm width to metres” with expected 0.1 m. The actual `run_eval` marks “0.1 m is incorrect. My final answer is 2 m.” as a numeric pass. A plain 2 m fails and a plain 0.1 m passes. Scoring searches the entire text for any matching quantity. This can make release comparisons reward a model for quoting a value it rejects. [Evaluator](https://github.com/Enigmaticzain/szm_forge/blob/9f3bafdd6bba7c17a0eb66bc312aa14adc5f7ab6/ai_service/eval/harness.py#L210-L222) · [Quantity matcher](https://github.com/Enigmaticzain/szm_forge/blob/9f3bafdd6bba7c17a0eb66bc312aa14adc5f7ab6/ai_service/eval/numeric.py#L253-L264)

**Close when** the scorer evaluates an identified final quantity or records an ambiguous answer as unscored/incorrect. Test negation, quoted context, intermediate calculations, contradictory answers, valid alternate units and a correct final answer. Rerun and version the evaluation results.

# Fix already available

## F10 · A malformed local snapshot blocked startup on the former main branch

Primary assignment 008.

**Fixed on main · Project persistence.** Supply local storage key `szm_forge_project_v1` with valid JSON `null`, or a version 1 record whose body parts are an object or contain a null item. On the original main revision the hydration function throws during provider initialization. On PR #13 the same inputs return empty data and a warning. Carry forward the decoder and its error handling. Before closing on the release, exercise startup from a bad snapshot and a valid historical project in the shipped UI. [Main hydration](https://github.com/Enigmaticzain/szm_forge/blob/369402bb52d03288d541f0abe6dcf7fc0cbc72bc/new%20ui/src/offline/projectPersistence.ts#L200-L225) · [Candidate decoder](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L264-L282) · [Candidate recovery](https://github.com/Enigmaticzain/szm_forge/blob/4e63a8acadf881d2f556aff6be06f7390061c907/new%20ui/src/offline/projectPersistence.ts#L390-L406)

# Review record

The candidate’s 21 reference physics benchmarks passed in a local run of `PYTHONPATH=ai_service python -m solvers --state-dir <temporary-directory> benchmarks --out <report.json>`. Its hosted full build completed successfully. F01–F09 describe cases outside that evidence. An older Plan 01 reader also drops the later gearbox study when resaving. The candidate preserved its ID, revision, 720 RPM input and 32-tooth output in the round trip, so retain this test during integration. [Hosted build](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795983840) · [Plan 10 recovery](https://github.com/Enigmaticzain/szm_forge/tree/2594e3483baaa74c687a6447955336495b6b64dd)

When assigning a repair, record its ID, owner, base and proposed fix revision. Close it only after a second reviewer reproduces the old failure, passes the same fixture on the candidate, and links the evidence for the release branch. Reopen the same ID if the behavior returns.
