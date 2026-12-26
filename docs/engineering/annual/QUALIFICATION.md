# Evidence required for a 2027 engineering claim

These are engineering acceptance criteria for consumers of the [architect’s contracts](MIGRATION.md). They define no competing schema or authority over the machine model. Bring missing fields and migration questions to the manifest owner.

This is an acceptance specification for the annual assignments. No test result or hardware qualification follows from writing it. Read the numbered week row in [routes.txt](../../../agent_plans/annual/routes.txt) for the starting implementation, then apply [validation levels 1–7](../VALIDATION_FRAMEWORK.md), the [existing release criteria](../QUALIFICATION.md) and the applicable gates below. A fixture tolerance controls that fixture alone. If a brief lacks a necessary scale, condition or uncertainty bound, establish and independently review it **before** observing results. Keep an incomplete case open.

## Property contract for A, C and G

Extend the existing part record and material snapshot through versioned migrations. Keep the editable definition, occurrence transform, manufacturing lot and measured serial number distinct. One occurrence can refer to a newer material revision only through an explicit project edit.

| Record | Required content and check |
|---|---|
| Identity | Stable family, definition, revision, occurrence, parent, port IDs, coordinate basis, authored units and SI conversion. Reject duplicate IDs and ambiguous frames on import. |
| Property definition | Quantity kind, dimension, scalar/vector/tensor/table type, allowed domain, geometric reference, and operations requiring it. Distinguish absolute temperature from a difference and peak current from RMS. |
| Observation | Original value and units, normalized value, uncertainty model and coverage, source revision and locator, author or instrument, acquisition date, lot, specimen orientation, conditioning and use rights. Keep prior observations on correction. |
| Applicability | Temperature, pressure, speed, load history, direction, treatment and environment bounds as relevant. State interpolation rule, excluded phases and failure criteria. Missing bounds cannot establish unrestricted use. |
| Derivation | Expression or solver identity, input revision vector, dependencies, assumptions, output precision, validity status and reason. Hash the applicable inputs. Redo only affected work and refuse an obsolete asynchronous response. |

Use independent axes for requirement (required by operation, optional, inapplicable), origin (authored, catalogue, measured, derived, estimated, assumed) and validity (current, unavailable, stale, out of range, contradicted). Carry missing values as null with a reason. Never let an undeclared tolerance read as a zero-width acceptance band. A record may support rendering while a strength calculation remains unavailable.

### W01–03 bolt acceptance fixture

Start at [describe_threaded_part](../../../cad_service/thread_records.py) and [material_snapshot](../../../cad_service/material_trace.py). The current record distinguishes basic dimensions from display geometry and leaves diameter limits unresolved. The material register can return unverified typical density. Preserve these distinctions.

1. Author a right-hand, single-start external M8 × 1.25 thread and corresponding nut with axes aligned. Use the positive advance direction as the local axis for a positive right-hand relative turn. Record applicable thread length, actual overlap excluding runout, head and drive dimensions, plain shank length, shoulder and tip geometry. Keep root radius, crest truncation, surface finish, process tolerances and coating buildup explicit or unknown. Inspect both the exact section and the displayed proxy with separate labels.
2. For the ideal symmetric 60° basic profile, define pitch P in mm and fundamental triangle height H = √3 P/2. Nominal major diameter d = 8 mm. Basic pitch diameter d − 3H/4 = 7.188101 mm and basic minor diameter d − 5H/4 = 6.646835 mm within 0.000001 mm for arithmetic. These are basic references. Effective fit under pitch and flank errors and a manufactured external root require additional measurements. Require standard, edition, table reference and permitted use before deriving limits from a tolerance class.
3. Measure four turns over sufficient engagement. Lead equals pitch times starts. Expect +5.000 mm travel within 0.001 mm in the ideal kinematic model. Edit only the bolt to P = 1 mm. Four free turns now advance +4.000 mm, but the old nut must fail mating. Update the nut, then reverse its hand alone and require another incompatibility. Test insufficient usable overlap separately. Never turn nominal compatibility into proof of fit or pullout resistance.
4. Rebuild exact solid, section, mate checks, BOM designation, drawing, mass and dependent load results. Preserve unrelated part identities. Undo, redo, save, reopen and measure again from a separate reader. Test a delayed completion from the first revision. A density-only change must preserve geometry and invalidate mass. For an isolated solid volume control of 1000 mm³ with assumed uniform density 7850 kg/m³ expect 7.850 g within 0.001 g. Use the bolt's own integrated volume for its mass.
5. Require fastener grade, chemistry/heat treatment, coating, elastic constants, yield and ultimate tensile data, hardness method, fatigue curve and corrosion exposure for their respective decisions. For torque to preload require joint stiffness, bearing and thread friction intervals, lubrication, effective radii, tightening method and calibration. Keep torque scatter separate from preload uncertainty. Evaluate slip, yielding, thread stripping, loosening, fatigue and corrosion separately. Unknown friction blocks a deterministic tightening recommendation.

### Transfer to other families

| Week | Minimum extension and failure test |
|---|---|
| 09–11, 38 | Bearing seat limits, internal clearance, ratings, lubrication and speed envelope. Shaft shoulder fillet and keyway, seal lip interference, fluid compatibility and surface speed. Recheck assembled clearance after thermal growth. Block life estimates with missing duty. |
| 10–13 | Gear module, tooth count, pressure and helix angles, hand, profile shift, face width, backlash and heat-treated depth. Check conjugacy and rotation before rating teeth. Reject mismatched normal modules. |
| 14–17, 35 | Structural members need section orientation, end restraints, local reductions and allowable source. Springs need free and solid length, stiffness curve, preload and cycle limits. Block linear extrapolation through coil bind. |
| 18–21 | Pipes need actual bore, wall, roughness, joint type, temperature and pressure rating. Pumps need fluid-specific head, efficiency and suction limits. Refuse unsupported operating intersections. |
| 22–26 | Motors need winding connection, pole pairs, loss map, thermal duty and shaft datum. Electrical devices need polarity, voltage, insulation, current waveform and derating. Flag missing peak versus continuous limits. |

For the release catalogue target in the existing criteria, count independently buildable parameter combinations by normalized physical identity. Collapse alternate spellings and display modes. Publish family denominators, missing-field counts and a seeded stratified sample including minimum, maximum, interior and unsupported boundary cases. Have another reviewer measure dimensions from actual builds against independently sourced references. Quarantine an affected family claim on an unexplained mismatch.

## Materials, simulation and physical validation

**W03, 16, 19, 38, 41.** Bind alloy specification and edition to lot chemistry, processing route, heat-treatment schedule, phase evidence, specimen orientation and test method. Store elastic/plastic curves with engineering versus true strain, temperature, rate and strain origin. Derive offset yield only when the initial linear fit and offset convention are declared. Retain fatigue stress ratio, surface, censoring and cycles. Separate hardness scales. Never infer universal tensile strength from hardness. Interpolate inside a single qualified phase and condition. Reject extrapolation across transformation, unknown temper or reversed anisotropic axes. Withhold an entire lot during fitting and report deviations by lot.

**W14–26, 32–35, 46–48.** Record governing equations, symbol definitions, signs, frame, SI units, simplifications, material data, initial and boundary conditions, mesh type and quality, timestep, solver build and settings. Predeclare observables, comparison scales, residual and conservation limits, iteration cap, independent reference and tolerances. Preserve raw histories. Compare three successively refined discretizations while holding the physical case fixed. Vary spatial and temporal resolution separately. Report nonmonotone changes and unresolved singularities. Repeat with adverse inputs and uncertain property bounds. An unstable, divergent or unconverged run retains diagnostics and cannot supply an accepted design.

For example, W18 compares every junction's signed flux sum and loop pressure residual against a hand-balanced network. W23 integrates opposing port powers over matching time intervals. W26 reconciles pack energy with delivered work, heat rejected and storage changes. W35 tests suspension predictions on a held-out road profile. Two wrappers around one solver count as one implementation.

**W36–39, 41, 45–52.** Separate the following evidence steps in each release report.

1. Verify equations with exact controls and independent numerical replay. Save the project, installed build identity, input files and raw results. Repeat in the supported UI and test rollback.
2. For physical comparisons, obtain authorized equipment and qualified oversight. Record asset and sensor IDs, calibration certificates, uncertainty, frame alignment, sampling bandwidth, clock drift, ambient conditions and safety limits. Missing equipment leaves a named physical gate open. Synthetic traces exercise software only.
3. Freeze calibration and validation runs separately. Repeat across the proposed operating envelope. Compare signed residuals, peak error and repeatability against predeclared bounds, including instrument uncertainty. For a conservative absolute error limit L and expanded uncertainty U, accept when absolute error plus U is at most L, fail when absolute error minus U exceeds L and otherwise report indeterminate. Document correlations and coverage.
4. Require independent specialist review of safety-critical results and physical tests before use. Publish only the reviewed range, limitations, exclusions and withdrawal conditions. No simulated result authorizes machine control, flight use or safety certification.

## Engineering intelligence and data

**W27–29.** Resolve intent, project identity, selection, constraints, missing properties and permissions before proposing alternatives. Retrieve only permitted revision-specific passages. Cite the exact supporting region and expose conflicts. Use deterministic geometry, dimensional analysis, solver and material tools to test proposals. Show objective tradeoffs, residuals, limitations and uncertainty. A reviewer must see a preview before confirming the specific mutation. Recheck revision, apply atomically, retain receipt and undo. An expired approval, stale source or unsupported operation leaves the model unchanged.

**W30–31.** Trace every source through transformations, rights per use, hashes, split, model and adapter. Group related assemblies, revisions, geometry variants and paraphrases before splitting. Reserve untouched evaluation families and deduplicate across boundaries. Start with deterministic baselines and a small approved local model. Measure cold and warm latency, peak memory, throughput and cost on the declared host. Compare retrieval, routing, caches, quantization and adapters on identical held-out tasks. Restore interrupted training including optimizer, sampler and random state on a bounded local fixture. External compute requires applicable permission and available quota. Keep a CPU fallback.

**W32–35, 49–52.** Report per-family counts for valid CAD, dimension errors, preserved constraints, unit handling, correct tools and solver, supported citations, invented facts, missing-input detection, unsupported requests and feasible design quality. Include abstentions, failures and unrun cases. A critical wrong action blocks its action class. Compare latent encoders, rollout models, neural operators and surrogate predictions against named independent calculations or held-out solver fields. Report error by regime, uncertainty coverage, domain limits and fallback frequency. Route unsupported inputs to a qualified solver or abstain. A failed fallback stays failed.

Label each reported quantity **measured**, **analytically calculated**, **numerically simulated**, **empirically estimated**, **AI-predicted**, **assumed**, **unverified** or **unsupported** as applicable. Attach input, method, evidence and reviewer identity to each claim through export and reopen.
