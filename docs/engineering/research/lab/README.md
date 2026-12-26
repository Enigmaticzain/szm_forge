# Reference machine laboratory

[Research library](../README.md) · [Inputs and expectations](machines.json) · [Measured replay](receipts.json) · [Independent calculations](run.py) · [Regression checks](checks.py)

Use these 19 small experiments to check arithmetic, dimensions, limits and failure behavior before comparing a production solver. The ten machines are isolated controls. They share no project state and their parameters do not describe one buildable assembly.

## Reproduce

Run from the repository root with Python 3.12 and its standard library. No model download, network, physical device, CAD kernel or external solver is needed. The gearbox experiment calls the existing Python solver in this checkout.

```sh
python3 -B docs/engineering/research/lab/run.py EXP-0108
python3 -B docs/engineering/research/lab/run.py --check
python3 -B -m unittest docs.engineering.research.lab.checks
```

Omit the ID to emit all results as JSON. To compare a new baseline, write that output to a separate file, inspect the changes against the independent controls and preserve the old evidence until review. A changed digest means the inputs or implementation changed. A changed result with stable inputs needs a numerical or environmental explanation. Resolve a mismatch before refreshing the receipt. Never relax a tolerance to absorb a failure.

Each record pairs one ALG identifier with an EXP identifier. Its `objective` states the intended check. The hypothesis is agreement with the frozen `expected` values in the specified `units` and rejection of the `reject` input overlay for exactly the `negative` reason. Each named variant replaces only the indicated inputs. The `reference` describes the analytical or hand calculation. The corresponding function in `run.py` is named by `method`. The `forge` paths are related code, checks and assignment briefs, not proof of product integration.

Calculations use binary64 arithmetic. A value passes when the absolute difference is at most the larger of 10⁻¹² in the output unit and the record's relative tolerance times the larger magnitude. The numerical vibration and thermal transient controls allow 10⁻⁷ relative error. Other cases use 10⁻⁹. These thresholds apply to the listed fixtures only. Inputs and material properties are synthetic assumptions. Physical uncertainty is unknown. No result establishes calibration, safety, certification, service life or commercial fitness.

The per-case `duration_ns` includes variants and rejection checks with tracing enabled. `peak_bytes` measures traced Python allocations during that case. The gearbox case also imports Forge in a fresh CLI process. Neither metric measures a complete application or the target laptop. Timings and allocation noise are excluded from numerical replay comparisons.

## Find a reference

| Machine | Experiments | Check before reuse |
|---|---|---|
| Threaded fastener and mating nut | EXP-0101, 0102 | Confirm matched pitch and signed travel. Compare head and shank volumes separately. |
| Bolted plate | EXP-0103, 0104 | Test opening under axial load separately from nominal in-plane stresses. |
| Bearing-supported shaft | EXP-0105, 0106 | Balance support moments and reverse torque. Capacity indices use synthetic numbers only. |
| Two-stage gearbox | EXP-0107 to 0109 | Compare spur pitch geometry, signed speeds, power and constrained integer tooth counts. |
| Motor-driven fan | EXP-0110 | Bracket a single curve intersection, then check pressure times flow against input power. |
| Cooling duct | EXP-0111, 0112 | Check low-Reynolds pressure loss and wall heat balance independently. |
| Spring-damper suspension | EXP-0113, 0119 | Compare interpolated vibration period against the characteristic roots. Separately check zero force across a gap. |
| Precision linear positioning stage | EXP-0114, 0115 | Check beam quadrature refinement, root stress and reference expansion in mixed length units. |
| Sensor-equipped motor | EXP-0116, 0117 | Compare a lumped transient against the exponential solution. Reject duplicate sample times before computing residuals. |
| Robotic linkage | EXP-0118 | Rotate the base of a two-link arm and preserve tip radius. Reject travel beyond the synthetic elbow limit. |

## Bolt, nut and clamped plate

The first four cases isolate geometry, axial load sharing and nominal plate stresses. The dimensions in one case do not supply a missing property in another. In particular the 10 mm pin-load case uses its own pin diameter. Do not transfer its projected area to the M8 pair.

### Capture the component evidence

| Input group | Required information and failure boundary |
|---|---|
| Identity | Record the source part and occurrence IDs, revision, material lot where applicable, exact specification edition, source, permitted use and inspection status. Keep each nut, washer, plate and bolt traceable through replacement. |
| Thread | Declare internal or external, profile family, nominal major diameter, pitch, starts, hand, thread length, pitch diameter limits, crest and root limits, tolerance class, coating allowance and gage result. An absent tolerance is unknown. |
| Blank and seats | Record under-head length, across-flats size, head height, shank diameter, shoulder, fillet, runout and under-head bearing face. Measure hole location, alignment, grip stack, washer seats, tool access, clearance and edge distances. |
| Engagement | Compare complete load-bearing thread overlap after excluding chamfers, runout and incomplete turns. Bound protrusion, available hole depth, bottoming and nut position over the tolerance stack. Require separate stripping checks for both materials. |
| Material state | Bind grade, product class, processing history, temperature, environment, modulus, proof or yield data, tensile strength, coating and applicable test records. A class label alone cannot establish traceability or fatigue strength. |
| Assembly and duty | Record preload method and scatter, installation sequence, lubricant, thread and seat friction, relaxation, external load history, load introduction, temperature cycles, vibration, slip criteria and inspection schedule. Require review before any real assembly decision. |

Use [the thread record](../../../../cad_service/thread_records.py) for the current derived representation and [the part catalogue](../../../../cad_service/standard_parts.py) for builder assumptions. Check [the existing thread tests](../../../../tests/test_cad_thread_contract.py) when comparing an edited part. Keep editable geometry, display approximations, measured values and calculated properties distinguishable. Preserve explicit units at the CAD millimetre to SI metre boundary.

### Geometry and mating

Pitch is the axial distance between neighboring corresponding thread features. Lead is the travel per revolution on one helix. For a nominal 60° symmetric profile, the sharp fundamental triangle has height √3 P / 2. Actual crests and roots truncate or round that triangle. Major and minor diameters bound the profile. The pitch diameter describes the theoretical cylinder where thread and space widths match. Do not infer manufacturing limits or root stress from the display section.

For EXP-0101 both M8 members start coaxial with a common right-hand thread. Positive turns advance along +Z. Four revolutions of a single start at 1.25 mm pitch give 5 mm. Editing just one member to 1 mm must reject the mate. Editing both gives 4 mm. Two starts at 1.25 mm pitch and four reverse turns give −10 mm. The harness explicitly checks nominal pitch. Actual compatibility also requires matching profile, diameter, starts, hand, alignment, allowed dimensional fits and sufficient engagement. A left-hand pair needs a declared reversal of the signed convention.

EXP-0102 integrates two ideal blanks. A diameter of 8 mm over 30 mm gives 480π mm³ of cylinder. Six equal triangles define the hexagonal head area. Halving the shank length preserves the head. Thread cutting, rolling, coatings, chamfers and reliefs change the material geometry. Verify the finished part by a separate solid or measured volume and a traceable density before assigning mass.

### What the preload case establishes

EXP-0103 assumes an already installed preload of 5000 N. The bolt stiffness is 100 MN/m and the clamped stack stiffness is 400 MN/m. Before separation the incremental bolt share is C = kb / (kb + kp) = 0.2. Under an axial separating force F, bolt tension is Fi + C F and remaining clamp force is Fi − (1 − C) F. At 1000 N the interface unloads by 800 N and the bolt gains 200 N. Their new forces differ by the applied 1000 N. The computed opening increment is 2 µm. Clamp force reaches zero at 6250 N, where this linear model stops. It cannot predict the separated state.

Preload is an input. Thread friction and under-head friction consume different parts of installation torque. A torque coefficient would need calibration for the actual finish, lubrication, joint and tightening procedure. The case supplies no torque specification. For real checks, bound minimum retained clamp and maximum installation tension separately, including embedding, thermal mismatch and scatter. Compare tension using applicable tensile stress area, account for tightening torsion and bending, and verify bearing pressure, shear, slip and internal or external stripping independently. Unknown proof stress, engagement, friction or load history leaves the associated claim unresolved.

EXP-0104 divides a 600 N transverse pin load by 300 mm² of net plate section and 60 mm² of projected hole area. The results are 2 MPa nominal tension and 10 MPa nominal bearing stress. Neither predicts a local notch peak. Edge tear-out, local contact, eccentric loading and multi-bolt redistribution need additional geometry and independent validation.

Under repeated axial loading, the bolt sees only the linear share of a load change while the interface remains closed and stiffness is constant. Loss of clamp, prying or slip invalidates that estimate. Require measured duty cycles, applicable fatigue evidence, mean stress, root geometry and surface condition before assessing endurance. During inspection record corrosion, fretting, galling, loosening, cracked roots, damaged threads and retention of preload against a qualified procedure. Avoid arbitrary replacement or retorque intervals.

### Standards discovery

These are public catalogue pointers only. Verify the required edition, amendments, application limits and access rights with the responsible engineer. No standard tables, tolerance values or conformance claims are supplied.

- [ISO 68-1](https://www.iso.org/search.html?q=ISO%2068-1), [ISO 261](https://www.iso.org/search.html?q=ISO%20261) and [ISO 724](https://www.iso.org/search.html?q=ISO%20724) cover the basic metric profile, general plan and basic dimensions.
- [ISO 965](https://www.iso.org/search.html?q=ISO%20965) and [ISO 1502](https://www.iso.org/search.html?q=ISO%201502) address tolerances and gauging.
- [ISO 4014](https://www.iso.org/search.html?q=ISO%204014), [ISO 4017](https://www.iso.org/search.html?q=ISO%204017) and [ISO 4032](https://www.iso.org/search.html?q=ISO%204032) identify relevant hexagon-head and nut product families.
- [ISO 898-1](https://www.iso.org/search.html?q=ISO%20898-1) and [ISO 898-2](https://www.iso.org/search.html?q=ISO%20898-2) address mechanical properties within defined material and product scopes. [ISO 16047](https://www.iso.org/search.html?q=ISO%2016047) covers torque and clamp force testing.

## PRT-0108 · Gearbox solver comparison

The reference follows each external mesh separately. A 20-tooth pinion driving 60 teeth gives −400 rpm from +1200 rpm. That shaft carries the second 20-tooth pinion, which drives 80 teeth at +100 rpm. Ideal reduction is 12. Torque magnitude multiplies from 10 to 120 N·m. The signed speeds establish direction. Forward input power is 400π W, about 1256.64 W.

The independent calculation propagates power and derives torque from final speed. The [existing solver](../../../../ai_service/solvers/mechanics.py) multiplies torque by the reduction and overall efficiency. The adapter converts rpm to rad/s and labels any loss as assumed. It compares both outputs to frozen values and checks convergence and direction. The regression checks also exercise the public registry, reject a mislabeled efficiency and a zero tooth count, and confirm that a subsequent valid solve succeeds.

| Change from the ideal reference | Reduction | Output rpm | Torque magnitude N·m | Loss W |
|---|---:|---:|---:|---:|
| None | 12 | 100 | 120 | 0 |
| Efficiencies 0.95 and 0.90 | 12 | 100 | 102.6 | 182.2124 |
| Final wheel changed to 60 teeth | 9 | 133.3333 | 90 | 0 |
| Input torque raised to 15 N·m | 12 | 100 | 180 | 0 |

The [existing demonstrator](../../../architecture/gearbox-demonstrator.md) documents another 6:1 benchmark. Preserve its fixture. The variants here assume a matched resisting load in each steady state. A tooth-count edit requires a fresh spacing check. No contact stress, bearing drag, housing clearance, stall, transient, temperature rise or measured efficiency is established by this comparison.
