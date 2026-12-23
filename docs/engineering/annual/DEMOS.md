# Reference machine acceptance book

These are prospective software tests. All numerical inputs below are synthetic assumptions in SI or the stated units. They establish no measured performance or authorization to fabricate, energize, drive or fly equipment. Each link locates a relevant week of requirements. Use the canonical dispatcher for actual work. Preserve existing qualification fixtures separately.

## Common replay contract

1. Build each numbered fixture in the installed application. Use its number and revision for the saved project folder. Record the complete build, solver and input identities, source licenses, coordinate conventions (+Z up unless overridden), tolerances, material conditions and operating range. Use rigid bodies, ideal joints, steady conditions and zero initial motion unless the case specifies otherwise. Leave unsupported properties unknown. Show the active model and its limits beside each result.
2. Export the editable project, geometry with scale witness, parts list, named manufacturing view, numeric trace with units and independent oracle, negative result, inspection or maintenance note and versioned digest manifest. For an optimization compare at least two feasible variants under identical requirements. Show why a failed candidate was excluded. Persist the selected design and one rejected change without overwriting the original.
3. A different reviewer opens the package offline in a clean profile, identifies the named features, independently computes the checks below and repeats the edit, refusal, undo and reopen in the UI. Use exact counts and states. Accept continuous controls within 0.1% of the analytic value unless overridden. Log absolute error and raw values. For numerical cases halve the step or mesh twice, show convergence against a separately derived solution and bound sensitivity to ±1% of the principal input. Record unsupported fidelity or missing device evidence as open.
4. Recheck affected machines after changes to shared geometry, interfaces or solvers. Block release claims on failed identity, omitted evidence or unconverged calculations. Hardware performance, life and safety require physical evidence and qualified independent human review.

## 01 · Fastener and nut — [W02](../../../agent_plans/annual/first.txt#L22)

Choose the shortest steel M8 RH shank retaining 7 mm of full engagement. Section the concentric single-start pair. Lock nut rotation and drive four relative turns at 1.25 mm pitch for 5 mm travel, then edit both to 1 mm for 4 mm. Mismatched pitch must suspend motion. Export thread hand, root, crest and tolerance callouts. Record wear inspection and exclude preload inference.

## 02 · Bolted plate — [W01](../../../agent_plans/annual/first.txt#L1) and [W29](../../../agent_plans/annual/middle.txt#L232)

Minimize stock of a 100 × 60 × 10 mm aluminum plate with four Ø9 holes on an 80 × 40 mm rectangle and four concentric M8 steel bolts. Verify plate volume 60000−810π mm³ and blue clearance overlay of 0.5 mm radial per hole. Reject a Ø7 substitution. Export hole coordinates and 10 mm witness. Inspect edge breakout and loosening separately from geometric fit.

## 03 · Bearing-supported shaft — [W09](../../../agent_plans/annual/first.txt#L169)

Reduce peak bearing load on a steel Ø20 shaft with one axial locator and one floating support 300 mm apart. Plot simple reactions of 600 and 300 N under 900 N at 100 mm. Centering gives 450 N each. Removing the locator must warn of free axial motion. Dimension shoulders and reliefs. Monitor seal wear and exclude bearing-life claims without duty evidence.

## 04 · Two-stage gearbox — [W10](../../../agent_plans/annual/first.txt#L190) through [W13](../../../agent_plans/annual/first.txt#L253)

Minimize ratio error using steel external gears 20:60 then 18:72 at module 2 mm. Fix parallel axes at 80 and 90 mm centers with rigid intermediate pair. Animate +1200, −400 and +100 rpm. Disconnect the middle pair and require downstream speed unknown. Export tooth schedule and exploded assembly. Inspect play and oil access. Ideal ratios exclude efficiency and tooth durability.

## 05 · Motor and transmission — [W22](../../../agent_plans/annual/middle.txt#L85)

Select minimum electrical input for 900 W output. Couple a copper-wound idealized motor at 1500 rpm to a steel 5:1 reducer. At assumed efficiencies 0.8 and 0.9 show 1250 W input and 300 rpm output on a power diagram. Reject efficiency above one. Detail concentric flange and key. Inspect insulation temperature separately. No starting-current model.

## 06 · Motor-driven fan and duct — [W20](../../../agent_plans/annual/middle.txt#L43)

Size a guarded 200 mm aluminum fan in a coaxial 220 mm steel duct for minimum speed delivering 0.3 m³/s. Given baseline 0.2 m³/s at 1000 rpm, affinity scaling predicts 1500 rpm and 2.25 times pressure at constant density and similar operation. Plot both operating points. Block extrapolation past supplied curve. Export guard spacing and blade inspection note. Exclude stall.

## 07 · Pump and piping — [W18](../../../agent_plans/annual/middle.txt#L1)

Reduce steady water pressure loss in fixed steel pipe 10 m long, bore 20 mm. For density 1000 kg/m³, speed 2 m/s and assumed Darcy factor 0.02 show 20 kPa friction drop on elevation-neutral profile. Reject broken inlet connectivity. Export cut lengths and joints. Inspect leaks and withhold cavitation margin absent suction data.

## 08 · Hydraulic actuator — [W18](../../../agent_plans/annual/middle.txt#L1)

Minimize stroke time at fixed flow and required 5 kN push. Constrain steel Ø40 mm piston to 100 mm linear travel with 5 MPa gauge cap pressure, vented return and 6 L/min flow. Verify ideal 6283 N and 1.257 s extension. Plot position and end stop. Refuse excess stroke. Export bore finish and seal inspection. Ignore leakage and compliance explicitly.

## 09 · Robotic arm — [W12](../../../agent_plans/annual/first.txt#L232)

Choose the shortest joint move for two planar 100 mm aluminum links with parallel revolutes reaching (100,100) mm from origin. Display both (0,90) and (90,−90) degree solutions and swept links. Reject radius 201 mm. Export pivot spacing and check backlash periodically. Kinematics only, no robot commands.

## 10 · Industrial conveyor — [W43](../../../agent_plans/annual/last.txt#L148)

Limit queue growth on a 3 m polymer belt guided by parallel steel rollers. At 0.5 m/s and 0.25 m pitch predict 6 s transit and steady capacity 120 items/min. Animate queue buildup at 150/min demand. Stop simulated admission on full buffer. Issue roller layout and belt wear points. No slip or physical control assumed.

## 11 · EV subsystem — [W26](../../../agent_plans/annual/middle.txt#L169)

Minimize energy per fixed duty with battery, copper-wound motor and geared steel axle. At ideal 400 V and 25 A for 60 s, verify 600 kJ drawn, 480 kJ shaft work for aggregate efficiency 0.8 and 120 kJ losses. Show energy waterfall. Reject contradictory current sign. Draw mounting envelope and inspect thermal history. Exclude cell safety or range certification.

## 12 · Motorsport suspension corner — [W35](../../../agent_plans/annual/middle.txt#L358)

Minimize camber change on a simulated civil test rig. Pin equal parallel 300 mm steel links between chassis and upright with 200 mm vertical pivot separation. From horizontal, +30 mm wheel travel gives 1.504 mm inward shift and camber drift below 0.01°. Overlay tire paths. Reject travel beyond link length. Export hard-point jig and inspect rod ends. Exclude tire forces and handling predictions.

## 13 · Vehicle cooling — [W21](../../../agent_plans/annual/middle.txt#L64)

Limit outlet temperature in a steady aluminum radiator loop. Drive water through constrained ports at 0.2 kg/s with assumed heat capacity 4200 J/kg/K and input 8400 W. Verify 10 K rise and 20 K at half flow on temperature plot. Reject stagnant steady solution. Export hose routing and fouling checks. No boiling model.

## 14 · Aerodynamic duct — [W20](../../../agent_plans/annual/middle.txt#L43)

Reduce ideal speed increase in a smooth horizontal aluminum contraction. Fix inlet area 0.04 m², outlet 0.02 m² and air flow 0.4 m³/s. Show 10 and 20 m/s arrows with 180 Pa ideal static drop at 1.2 kg/m³ by Bernoulli. Reject blocked exit. Export throat section and inspect deformation. No viscous or compressible correction.

## 15 · Precision linear stage — [W46](../../../agent_plans/annual/last.txt#L211)

Limit reversal error on a 100 mm guided aluminum carriage with steel 5 mm lead screw. At 200 full steps per turn command 400 steps for ideal 10 mm. Plot return with assigned 0.05 mm lost travel and flag a 0.02 mm budget breach. Reject overtravel. Export guide alignment datums and calibration schedule. Command resolution cannot establish accuracy.

## 16 · Isolated scientific instrument — [W17](../../../agent_plans/annual/first.txt#L337)

Minimize harmonic transmission to rigid 10 kg optical instrument on four symmetric elastomer pads each 1000 N/m, vertical translation only. At total damping 40 N·s/m verify natural frequency 20 rad/s and absolute transmissibility 0.14537 at 60 rad/s. Plot resonance and reject negative damping. Export pad layout and aging inspection. Limit to linear small motion.

## 17 · Civil aerospace instrument mount — [W47](../../../agent_plans/annual/last.txt#L232)

Compare displacement of aluminum bench brackets supporting a civil data logger. Model one slender clamped 200 mm beam with EI=200 N·m² under static 10 N transverse tip load. Plot deflected centerline and verify 0.13333 mm tip displacement and 2 N·m reaction. Reject missing clamp. Dimension attachment pattern and inspect cracking. No flight use or airworthiness inference.

## 18 · Thermal management assembly — [W19](../../../agent_plans/annual/middle.txt#L22)

Minimize steady heater temperature through bonded 0.01 m² layers. Use 10 mm aluminum at 200 W/m/K and 1 mm interface at 2 W/m/K with fixed 25°C sink and 100 W heating. Plot series drops 0.5 and 5 K. Reject missing conductivity. Export layer thicknesses and inspect debonding. Assume adiabatic sides and perfect contact.

## 19 · Sensor-equipped rotor twin — [W36](../../../agent_plans/annual/last.txt#L1) and [W37](../../../agent_plans/annual/last.txt#L22)

Reduce false alerts on the supported steel shaft from case 03. Bind a fixed housing accelerometer to one bearing and replay synthetic 1024 Hz samples of a 50 Hz sine at 2 m/s² peak for one second. Show spectral peak at 50 Hz and RMS √2 m/s². Drop one packet and mark incomplete. Export orientation sketch and calibration history. No hardware write or diagnosis from spectrum alone.

## 20 · Integrated inspection cell — [W48](../../../agent_plans/annual/last.txt#L253)

Maximize accepted throughput by coupling conveyor 10, indexing stage 15, instrument 16 and cold plate 18 on one rigid steel frame. At 120 arrivals/min and a single 0.6 s inspection station, expect capacity 100/min and 20 queued per steady minute before buffer saturation. Show queue, stage error and heat tiles with common timestamps. Remove cooling evidence and block thermal acceptance. Export mounting interfaces, service access and inspection log. Reuse component checks unchanged. Assume ideal transfers and fixed service time. No production authorization.
