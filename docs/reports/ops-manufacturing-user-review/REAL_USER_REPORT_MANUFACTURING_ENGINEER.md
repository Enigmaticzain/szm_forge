# SZM Forge user report: advanced machine manufacturing engineer

**26 December 2026 · AI-assisted hands-on evaluation using an engineering persona.** This report describes browser interactions and independent measurements. It is neither a customer testimonial nor machine qualification.

**Release decision: hold manufacturing use of Text → CAD exports.** A shaft requested at Ø50 × 200 mm produced two different diameters depending on the actions before export. Even the correctly sized mesh reopened at 1,000 times its intended linear size. An engineer checking a stock order, fixture envelope or mating part needs the downloaded shape and the reopened model to agree with the drawing.

## What was tested

- Round 2: Linux desktop launcher, isolated project storage, packaged `4b12002cac1ae90b4ac749099442df04b650744c` at `/workshop3d/`. Node, AI and CAD online. Served HTML SHA-256 `d5e46086cc30eaff0825cb6621991c7e0b69e9a2570abc6ddd4a1846ccd57a77` matched build metadata. Browser automation used Chrome with software rendering. All inputs below are synthetic or included examples.
- Round 1: previously installed `b820db30d` plus a separate static UI check of `4b12002ca`. Historical findings are retained below for regression testing. Their numbering is local to this report.
- Documentation base `46b2c62d5` includes later bearing-seat work. That revision was not the installed application tested. No machinery, controller, customer drawings, physical inspection or production tooling were involved.

## Reproduce the export and import failures

1. Open Tools & AI → Text → CAD. Choose the aluminum shaft example. Generate. Record the preview **before** running the engineering workflow. Export STL as A.
2. Without editing anything, run Engineering Workflow, wait for design success and export again as B. Use distinct filenames. Repeat from New Part. Do not send these files to a machine.
3. Independently measure the binary files. Each triangle follows the 84-byte header/count, with a 12-byte normal followed by three XYZ float32 vertices and two attribute bytes. Read little-endian. For each axis subtract the smallest coordinate from the largest across all vertices. Compare sorted extents if axes differ. STL carries no standard length unit. Compare raw coordinates to the UI's millimetre dimensions under an explicit 1 unit = 1 mm convention.
4. In Import / Add, load each STL separately and choose Add to Scene. Record Geometry → Measured Extents, the reported unit source and whether a unit choice appeared. Repeat with the built-in sphere to isolate import scale from shaft generation.

### Release blockers

**M01 — Export depends on action order.** `Aluminum cylinder shaft 25mm radius 200mm long` requires 50 × 200 × 50. Two initial exports were 400 × 200 × 400, both SHA-256 `2c262e66c0dccd80157b630f246e966db8a87cabe3cbd724579869d5b07eadd2`. After workflow the file was 50 × 200 × 50, SHA-256 `6da6ceb698dbea0f806eb6439627cd5b69bd40f5a7df313f36d5384ccde4b214`. An eightfold diameter error changes the section area by a factor of 64. Use one revision for preview, analysis and export. Show a pending state until it is available. Running analysis should never silently replace the released shape.

**M02 — Unknown units receive a definite millimetre readout.** File A reopened as 400,000 × 200,000 × 400,000 mm; B as 50,000 × 200,000 × 50,000 mm. `Titanium sphere 40mm radius` exported with 80-unit extents on all axes and reopened at 80,000 mm on each. The UI did warn “unit not recorded”. Require an import unit confirmation with bounding dimensions, preserve that choice through save/reopen and withhold physical mass until confirmed. For B at mm, require Ø50 × 200 mm within 0.01 mm on these axis-aligned fixtures.

**M03 — A through hole disappears.** `Aluminum box 100mm x 50mm x 10mm with a central 20mm diameter through hole` and `Steel box 100mm x 50mm x 10mm` produced byte-identical initial files: SHA-256 `54f70bfc1485673ad2688049ed87343f63e48591282cbf2ee7bf78e870f62944`. Both were 12 triangles, 100 × 15 × 100, enclosing 150,000 cubic units. Material is irrelevant to STL geometry. A through bore normal to the large face should leave 50,000 − π × 10² × 10 ≈ 46,858.41 mm³. A “Hole” badge and gross primitive volume do not establish that the bore exists. Verify the axial opening and section, or explicitly reject the feature.

**M04 — The pipe wall is unspecified or ignored.** `Hollow steel pipe 30mm radius 150mm tall` and the same prompt with `, wall thickness 5mm` both gave initial 300 × 100 × 300 files with SHA-256 `a0f96705540c5db3f1521162b89f9779010ffa471d69019a27b36008d14c6968`. The workflow's 424,115.008 mm³ is the full cylinder. For a confirmed 30 mm outside radius and 5 mm wall, require Ø60 outside, Ø50 inside, length 150 and net 129,590.70 mm³. Ask which radius and wall apply before accepting ambiguous text.

**M05 — Equivalent input units produce different solids.** `Steel box 2 inches x 1 inch x 0.5 inches` and `Steel box 50.8mm x 25.4mm x 12.7mm` display the same metric dimensions after workflow. Initial files measured 2 × 15 × 100 and 50.8 × 15 × 100 respectively. Convert once, keep all three dimensions and compare the two files against 16,387.064 mm³, with dimensions within 0.01 mm.

**M06 — The built-in torus becomes a cylinder.** `Copper torus ring 50mm major radius 10mm tube` initially showed Torus with both radii 10 mm and exported 40 × 40 × 20. Workflow changed the preview to Cylinder, Hollow and exported 20 × 10 × 20. Ask whether the tube dimension denotes radius or diameter. Neither interpretation supports a 20 mm outside diameter with a 50 mm major radius. Require confirmation before changing primitive type.

**M07 — Fillet request collapses to a box.** `Steel bracket 120mm × 60mm × 15mm with fillets` exported a 12-triangle 60 × 15 × 100 cuboid initially. The later result displayed Fillet and a nominal 108,000 mm³. Request the missing fillet radii and edge selection; show a section or edge list for verification. The later label alone does not establish a modeled fillet.

**M08 — No actionable design intent still produces success.** `xyzzy nonsense` exported a 60 × 15 × 100 cuboid, then yielded a 100 × 50 × 20 steel box and a successful design stage. The manufacturing stage correctly requested review. Reject the design first or require confirmation of every inferred parameter. This extends round 1 item 6 to the new package.

### Paired measurement record

The repeat allowed 4.5 seconds after Generate and 2.7 seconds after requesting the workflow. The preview switched from “SZM Offline CAD Parser” to “parametric fallback”. The files followed those different previews. This narrows the failure to inconsistent interpretations across the two actions; it does not establish an STL writer bug.

- Shaft: initial radius shown 200, then 25. Mesh volume changed from 24,971,561.913 to 390,180.655 cubic units. The latter is close to the analytic cylinder's 392,699.082 mm³ because the mesh approximates the curve.
- Hole: second mesh reached 100 × 10 × 50 but still contained just 12 triangles and the entire 50,000 cubic units. No material was removed.
- Pipe with wall: second mesh reached 60 × 150 × 60 but enclosed 421,395.103 cubic units, consistent with a faceted solid cylinder. Its section is unusable as a tube.
- Inch box: second mesh reached 50.8 × 12.7 × 25.4, 16,387.063 cubic units. This is a useful passing control for the workflow path.
- Ring: 1,536 triangles became 128. The second mesh enclosed 3,121.445 cubic units. Neither file met the specified major radius.

Volumes above use the absolute value of the sum of `dot(a, cross(b,c))/6` over consistently oriented triangles. A signed sum alone cannot qualify a mesh. Check closure, self-intersections, feature topology, units and tessellation error separately. The raw extents and hashes are sufficient to replay the primary discrepancies without running a solver.

## From material assignment to the shop floor

**M09 — Unassigned material acquires a live steel mass. High priority.** Geometry → Mesh → Block → Spawn. Part Evidence returned the correct 1,000,000 mm³ and withheld mass. Full Body & Materials showed Unassigned. Manufacturing → select Box 1 in the hierarchy. The inspector showed estimated AISI 1020 and a revision-matched live BOM mass of 7.850 kg, while Properties displayed 2.34 kg. An estimate can help budget a design, but a live response does not establish material selection. Block mass-dependent release calculations until the alloy is assigned or an assumption is explicitly accepted and recorded.

**Passing control:** select the actual Box 1 row in Material BOM, choose Al 7075-T6, return to Manufacturing and select Box 1. The inspector discarded stale revision 1 values. Refresh produced revision 2 with 2,810 kg/m³ × 0.001 m³ = 2.810 kg. Preserve this behavior and use the same revision check in Properties, exports and reports.

**M10 — Demo program offered for download beside real part data. High priority.** In Manufacturing with the cube selected, Generate CNC G-Code revealed Download .NC for “AI Hub Assembly”. The displayed program was identical before and after the aluminum assignment. The UI explicitly calls it a sample; the problem is the proximity of downloadable example code to live project data. Keep demo output in a separate read-only viewer and mark any educational file as an example inside the file. Require validated project, setup, stock, fixtures, machine and postprocessor before offering production output. Only preview text was compared. No machine operation or NC transfer was performed.

**M11 — Slicer failure exposes an HTML parser message.** Manufacturing → Generate 3D G-Code returned HTTP 404 at `/api/simulation/slicer/run`. The panel showed “Unexpected token '<' … is not valid JSON”. Show unavailable capability and next action; retain response details in diagnostics. Ensure the previous CNC success message cannot be read as slicer success.

**Connected regression checks:** the new package also returned 404 for the stress and thermal runs described in items 23–24, the pipeline in 25, simulation status polling in 8 and ray tracing in 10. Zero focal length still yielded NA 12.500. Manufacturing continued to display eight sample parts with a one-cube project. These checks separate actual package behavior from the earlier static-server limitations.

## Manufacturing improvements and acceptance tests

These are proposed requirements for an advanced manufacturing engineer. Absence across all Forge modules has not been established.

### Before quoting or releasing a design

1. **CAD and export owners:** show requested, interpreted and measured dimensions side by side. Flag missing parameters, defaults and unsupported cuts. Re-run M01–M08 with each action order and fail the export if a required feature disappears.
2. **Geometry validation:** attach a unit, coordinate frame, model revision, representation, tessellation tolerance and measured envelope to each export record. Reopen in an independent reader and in Forge. Compare dimensions, net volume, surface openings and part count. Preserve precise B-Rep where available.
3. **Engineering BOM:** separate purchased parts, machined parts and raw material. Record part number, revision, quantity, alloy, temper, stock specification, supplier reference and substitutions. Two instances should double procurement quantity without duplicating their shared definition.
4. **Stock and costing:** distinguish finished mass from blank mass, machining allowance, kerf and scrap. A bored plate should keep the same blank cost while net mass falls. Show the quote currency, rate source and date; report missing inputs instead of zero cost.

### Before process planning and inspection

5. **Drawing release:** issue dimensioned views with datum references, tolerances, thread depth, finish, heat treatment and revision history. A changed bore should mark dependent drawings and inspection characteristics stale.
6. **Fit and stack-up:** retain signed upper and lower deviations, temperature basis and clearance/interference range. Test a shaft spanning 19.990–20.000 mm against a 20.005–20.015 mm bore. Expect 0.005–0.025 mm diametral clearance. Test overlap and exact boundary cases separately. Replay on the newer bearing-seat revision before proposing duplicate work.
7. **Setup planning:** map each operation to stock orientation, work origin, clamping surfaces, tool access and machine travel. Changing stock or fixture revision should invalidate the setup review. Require independent collision and clearance checks before release.
8. **Inspection:** associate each critical dimension with a measurement method, resolution, uncertainty, sampling rule and result. For a 20.000 ± 0.010 mm dimension, test nominal, both limits and an out-of-limit value. Define the decision rule for uncertainty near either limit.
9. **Simulation:** require selected faces, coordinate system, material source, load units, constraints, mesh quality and convergence evidence. A 1,000 N uniform axial load over 0.01 m² gives 0.1 MPa nominal stress. Use this as a basic unit check only; it does not validate local stress or fatigue life.
10. **Production handoff:** create one revision-specific package containing drawing, model, BOM, operation plan, inspection plan and approval state. Changing geometry or material must invalidate dependent artifacts. Keep demo content, estimates and failed analyses out of the release package.

### Acceptance order

First verify geometry and units, then materials and revision propagation, then service availability and error handling. Only after those pass should a manufacturing reviewer compare a representative drawing, first article and inspection results. The report makes no claim of compliance, certification or shop-floor validation.

## Round 1 regression record

The entries below describe `b820db30d` unless explicitly marked “candidate”, which means the static frontend of `4b12002ca`. Recheck unconfirmed entries on a connected current build before assigning fixes. Original screenshots, logs and project files remain local. Reproduction instructions and measurements are included here so the review does not depend on those files.

### High priority — wrong engineering output or state

1. **Empty project has measurements.** From a fresh start choose Manufacturing handoff, Simulation or Digital Twin. Hierarchy shows 0 parts and the footer says NO MODEL. Properties reports 847.3 cm³, 1,247.8 cm², 2.34 kg, a center of mass and 142 × 38 × 12 mm bounds. Even the entire bounding box holds only 64.752 cm³. Hide these values until calculated from a known selection.
2. **Steel label with titanium values.** In the same panel Structural Steel shows 4430 kg/m³, 113.8 GPa and 880 MPa yield. In Knowledge those values match Ti-6Al-4V; Structural Steel reads 7850, 200 and 250 respectively. Resolve name and properties from the same material record and test selection changes. Solver use of the wrong values was not established.
3. **L-Bracket generates a solid slab.** Creation Modules → Components → L-Bracket, 80 × 40 × 5 mm → Generate 3D Part. Try two holes and six. No bend or visible holes; both report exactly 16.00 cm³, the full block volume. Model the requested features and derive volume from the result. If this is a simplified preview, label the approximation and disable unsupported parameters.
4. **Negative volume accepted.** In the same tool type −80 for length, then activate Generate. X bound becomes −80 mm and volume −16.00 cm³. Reject invalid dimensions before generation and mark previous results stale on edit.
5. **Invalid optical calculation.** Optics → type 0 into focal length (input minimum 5) → Run Ray Trace. The fallback accepts f=0 mm and displays NA 12.500 and Airy radius 0.00 µm. Validate all fields and the model’s physical limits before computing.
6. **Unrecognized text silently creates an exportable design.** Tools & AI → Text → CAD → enter `xyzzy nonsense` → Ctrl+Enter. Offline parser returns a steel box 100 × 60 × 15 mm, offers STL export and engineering workflow. Require clarification or explicit acceptance of defaults.
7. **Unassigned simulation inputs look configured.** With zero parts, Simulation lists a fixed hub, 3200 RPM, 142 kPa blade pressure, 1247°C inlet and ±50 kN cyclic load. Identify these as examples, separate them from applied conditions and require real face assignments before analysis.

### Integration and release quality

8. **Missing live data route.** While unified health is online, GET `/api/simulation/status` repeatedly returns HTML 404 “Cannot GET”. Digital Twin explicitly relies on this path. Distinguish an unsupported service from an empty run, fix the route and stop repeated failed polling.
9. **Additional missing endpoints.** GET `/api/scene.json` and `/api/status` also return 404 during the module walkthrough. Verify the packaged API mapping and show per-panel reachability. The exact requesting control was not isolated.
10. **Optics silently degrades at the service level.** Both ray traces returned 404 for `/api/optics/raytrace`. The result correctly says “Thin-lens fallback” but the footer stays BACKEND LIVE. Expose capability before running and wire up the advertised route.
11. **Launcher depends on current working directory.** Running the absolute script from `$HOME` fails in preflight with `ModuleNotFoundError: No module named 'ai_service.main'`. A separate local `ai_service/__init__.py` exists there. Using the shortcut’s app directory succeeds with the same installed environments. Pin the preflight working directory and verify the loaded module path. This did not prevent the correctly configured shortcut from starting.
12. **Slow launch under load.** With environments already installed, services came up after roughly 105 seconds against a 120-second launcher deadline. Show individual startup stages and allow a retry; measure again without the build running. First-time dependency installation was not timed to completion.
13. **Installed build identity mismatch.** The launcher uses `ui-override`. GET `/workshop3d/build-info.json` claims index SHA-256 `495b6fc0efecd57d643948ec800a6b70ace2e061c0e620f30642d40e19ef60de`; served HTML hashes to `f07710d77cfcdac5d62ecc149c899ad14838e1e3b4fc9efb8660628c0ebddecc`, matching the override. Record override provenance and actual digest so bug reports identify the UI correctly.
14. **Candidate offline status contradicts itself.** Standalone Command Center says OFFLINE MODE and CAD UNREACHABLE alongside BACKEND LIVE. Execute Pipeline is enabled and fails with developer advice `set VITE_ENABLE_BACKEND=true`. Gate it on connectivity and give users a reconnect action.
15. **Readiness language without evidence.** On a fresh Command Center the Execution Stream already says inspection checkpoints and tolerances are prepared and reports ready for handoff, even with NO MODEL. Label these as examples or populate them only after completed work.

### Workflow, usability and feature gaps

16. **Preview versus active project is unclear.** Components shows analysis and Text → CAD shows a sphere with export controls while the footer says NO MODEL. Distinguish preview from the active document, with an explicit add-to-project action. The sphere also shows irrelevant length, width, height and torus radii. Show only applicable parameters.
17. **Manufacturing handoff opens sample data.** The warning is useful, but BOM, readiness, pipeline and tolerances refer to eight sample parts. Make the demo explicit at entry and connect real project data before using it for release. No machine output was executed.
18. **Mixed instructions.** Electrical starts with resistors and capacitors but directs users to chain sprockets and displays Mechanical Assembly. Chemical says Shift+Click to connect and also “start wire”. Make the instructions specific to each active palette.
19. **Dense, faint text.** At the launcher’s 1440 × 900 size the Manufacturing DFM labels wrap tightly, units and status text are very small, and inactive navigation and event messages are difficult to read. Increase contrast, spacing and row height; test with scaling.
20. **VR Workshop responsiveness under load.** Entering the empty desktop VR session showed 2 FPS. Navigation clicks timed out even at 12 seconds; reload restored access. Recheck on hardware acceleration, profile idle rendering and keep navigation responsive. No physical headset tested.

### Additional findings from creating and testing parts

21. **High — contradictory values persist after selection.** Geometry → Mesh → Block → Spawn, then Simulation → select Box 1. The CAD service correctly reports a 100 mm cube, 1000 cm³, 7850 kg/m³ and 7.850 kg. The same screen’s Properties still reads 847.3 cm³ and 2.34 kg. Hierarchy shows one occurrence but PARTS 0. Use revision-matched data throughout and define what the counter counts.
22. **High — other component presets report unrelated dimensions.** In Components choose each preset and generate with defaults. Shaft Ø20 × 100 reports 100 × 40 × 5; flange Ø80 with Ø30 bore reports 80 × 40 × 10; housing 120 × 80 × 60 reports 120 × 80 × 5. Spur gear module 2, 20 teeth reports the same 80 × 40 × 10 and 32 cm³ as the flange. Mounting plate with 2 × 4 grid reports the entire uncut stock volume. Verify each preset’s geometry, bounds and removed features against its own inputs.
23. **High — stress and structural solve unavailable.** With Box 1 in Testing Lab enter 1000 N, 0.01 m² and 0.1 m. Run Stress fails with 404 on `/api/simulation/fea/run`; Simulation → Solve also fails. Missing area/thickness correctly triggered validation on the earlier attempt.
24. **High — thermal test unavailable.** With Box 1 selected and 80°C set, Run Thermal returns 404 on `/api/simulation/thermal/run`. The setup still asks to load/select a component when Box 1 is already selected. Wire the solver and make the instructions reflect actual selection.
25. **Connected automation fails.** Return to Command Center with MODEL LIVE and press Execute Pipeline. `/api/pipeline/run` returns 404. Show a capability check for this action independently of backend health.
26. **Renderer status overstates success.** Choose Raytraced in the connected Command Center. `/api/render/optix` returns 404 but the footer says RENDER: RAYTRACED. Its tooltip also describes Shaded. Show the actual fallback and fix the tooltip. Thermal, Stress and Electric modes could also be selected after unsuccessful solves; indicate whether a current field dataset exists.
27. **Session history is incomplete.** After spawning the block and attempting the failed tests, Simulation still shows zero events. Record creation and failed operations with timestamps and reasons, or explicitly narrow the log’s description.
28. **Candidate recovery test is timing-sensitive.** `project-file.spec.ts:257` injects a failure on the first write after adding Box 2. The first run found a newer two-box snapshot; on rerun the fresh context restored Box 2 when only Box 1 was expected. The test permits later writes. Trace retries and define when recovery should advance; test permanent storage failure separately. This is a reproducible test failure, with no demonstrated user data loss.

29. **Startup error dialog can lose the diagnostic.** During item 11, Zenity reported `Failed to set text` because GTK parsed Python’s `<module>` traceback text as markup. Display the log excerpt as plain text or escape it, and always keep the log location visible.

### Cross-checks, passing paths and limits

- **Candidate confirmation:** reproduced items 1, 2, 4 and 5 in the newer standalone UI. It confirmed “Successfully generated bracket!” with negative volume. Round 2 above covers the later connected solver retest.
- **24 automated cases:** initial run 17 passed, 4 failed, 3 skipped. Assembly accounting passed with CAD set to 8010, orphan-joint rejection passed with a longer timeout, and all three dashboard cases passed against the installed dashboard. **22 distinct cases passed across setups.** The two remaining cases are item 28 and the full starter workflow: the static server returned 501 for POST `/api/cad/mass-properties`. That server cannot proxy CAD; this is a test setup limitation. Installed Geometry returned exact volume on the box. No single release passed all 24 in one run.
- **Positive checks:** asset search/insert/undo and denied entry; gearbox tooth counts and RPM; ladder workflow; mixed-unit example, edits, file save/reopen, STEP scaling and USD export; legacy projects and bad joint rejection; CAD placement, bounds and occurrence persistence. The installed Text → CAD titanium sphere gave the correct nominal volume for radius 40 mm and an STL with bounds −40 to +40 on every axis. Its workflow correctly marked FEA as not run and DFM unassessed.
- **Coverage:** opened all seven Creation Modules, five Execution modules and six Tools & AI modules. Deeper paths are described above. Electrical, Chemical, SZM AI, Fleet, Node Logic and parts of Knowledge received navigation and interface checks only. Render mode selection was checked; visual and numerical accuracy across modes remains unverified. No physical VR, machine control, external MQTT, cloud/Nucleus sync, training, exhaustive file-format permutations or long-duration testing. Fleet labels its demo and Digital Twin explains its live simulation dependency. This is an observed issue log, not a certification of every combination.
