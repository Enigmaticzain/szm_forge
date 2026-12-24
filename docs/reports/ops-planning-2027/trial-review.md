# Independent review of the 2027 joint trials

I compared all 520 [joint trials](../../../agent_plans/annual/interactions.txt) in W01–52 with both partners’ titles and target outcomes in [first](../../../agent_plans/annual/first.txt), [middle](../../../agent_plans/annual/middle.txt) and [last](../../../agent_plans/annual/last.txt). I checked the full methods and counterexamples where the connection needed clarification. The two original controls stay independent. A joint example may change dimensions, inputs or geometry if it declares the new assumptions.

## Phase replay

With Python 3.12 I parsed the four source files separately, keyed each partner by week and position, then compared the results with [annual.generate and annual.worker](../../../scripts/annual.py). All 10,400 core records retained their source method, target and adverse case. Phases 1–2 contained no joint trial text. Each trial appeared for both partners in all eight later phases, giving 8,320 prompts. Each used the prior gate and the two preceding worker records. All 1,040 phase-ten workers had report-only scope.

The first replay exposed an action string compared with a two-field stage record. This appended the old track procedure to 8,315 ordinary paired instructions. After the comparison used the action field, 70.001 handled input transformation and 70.011 handled boundary validation. All 8,315 matched their [phase roles](../../../scripts/annual_semantics.py). The five intentional paired overrides remained at 246.001, 350.007, 381.014, 520.012 and 533.017. In separate in-memory edits to 70.001, `check_graph` rejected a concurrent peer (70.011), stale peer (68.011), swapped witness and obsolete role. The correct peer is 69.011.

## Engineering checks after revision

I reread the 30 changed trial lines and repeated the phase checks. The SHA-256 prefixes for `interactions.txt` were `7757b644ae50` before review and `5f09f2a5a36a` on replay. The table groups all 30 revisions by week and feature position.

| Week and partner positions | Independent check |
|---|---|
| W05 06/12 · W08 12/14 | A signed sweep can cross 180°. Antiparallel directions fail the normal test. Switching projection convention changes sheet placement while preserving coordinates in fixed view axes. |
| W05 10/11 · W08 04/09 · W13 11/13 | Check the reflected midpoint (−2,6) mm independently of operation order. A 0.02 mm per-side tolerance allows 0.04 mm width loss. Gear frequency is 300 Hz and the separately supplied power ledger leaves 5 W. |
| W11 11/15 · W14 13/14 | Rotation alone preserves the 0.25 mm gap. A 0.05 mm/mm ramp consumes it in 5 mm, or 2.5 turns. Swapping tetrahedral vertices reverses signed volume and preserves unsigned face quality. |
| W16 06/07 and 13/15 | Preserve a subthreshold fracture prediction without claiming safety. An isothermal kinetic fraction and equilibrium phase fractions have different denominators. Both are computed. |
| W18 03/04 and 07/08 | Use Darcy 64/Re for laminar flow. At 80% speed only the pump curve scales. Solving 19.2−2Q² = 3+Q² gives 2.32379 L/s and 8.4 m. |
| W20 03/12 and 08/09 · W21 07/09 | Valid turbulence inputs leave the Mach 0.4 refusal intact. Circular and planar peak-to-mean ratios are 2 and 1.5. Heat capacity alone cannot establish saturation pressure. |
| W29 10/13 · W31 12/18 | Preserve the unspecified thread class. Two rank-16 updates to 1024-square matrices require 65,536 trainable parameters. The time budget allows (90−15)/5 = 15 batches. |
| W32 11/12 · W33 16/18 | Keep both zero minima. With costs (10,10,20), mean plus twice population SD equals 17, 20 and 22.165 at hot probabilities 0.1, 0.2 and 0.3. The comparator for a tie at 0.2 must be 20. |
| W35 08/09 · W37 04/14 | Centered differences of wheel force 50s(ds/dz) at 20 mm with a 0.001 mm step give 36.92000000018 N/mm. A singular instantaneous sensor matrix alone cannot determine dynamic observability. |
| W41 05/06 · W46 19/20 · W47 13/19 | Compare 5 and 7 µm standard deviations with a statistical limit. Require a projection for vertical error in an axial budget. A passing stress margin can coexist with a failed vibration exclusion band. |
| W42 14/15 · W46 09/10 | At 450 mm/min, cutting takes 80 s with 18 s overhead. Moving the vertical load across guides leaves 200 N divided by 20 N/µm unchanged along the independent screw axis. |
| W47 14/16 · W48 06/07 | A ±1 mrad rotation shifts the detector image by about ±0.5 mm. A 50 W sink for 1 s accepts only 50 J despite 60 J of headroom. The supply rating alone gives no sink capacity. |
| W48 08/09 · W49 06/16 · W50 08/09 | Fouling gives √(27/4) L/s and a 0.03849 K rise at 420 W, 1 kg/L and 4200 J/(kg·K). The beam slope is 1/3 mm/N. Downgrade protection needs the older reader opening a newer project. |

These checks cover planned interactions and generated instructions. Numerical examples above are independent fixture calculations. Application behavior, staff time, installed replay and specialist qualification remain untested here.
