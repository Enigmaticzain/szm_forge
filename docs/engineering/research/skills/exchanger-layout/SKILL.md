---
name: exchanger-layout
description: Check a cooling-loop exchanger by discretizing enthalpy balances and challenging flow and mixing assumptions.
---

# SKL-0023 · Verify exchanger flow arrangement

Use [SRC-1242](../../knowledge/references.json) with steady single-phase streams, constant positive capacity rates, no ambient losses and uniform conductance. Start from inlet temperatures, composition, mass rate, specific heat, arrangement and UA. Record rates and conductance in W/K before calculating NTU = UA/Cmin.

~~~sh
python3.12 -Bm docs.engineering.research.knowledge.controls
python3.12 -B docs/engineering/research/library.py packet W21-03
~~~

For equal rates, parallel flow and NTU = 1, normalize the incoming hot and cold temperatures to one and zero. In each of n equal cells solve the midpoint balance. Subtract (hot − cold)/(n + 1) from the hot stream and add it to the cold one. Check the sum against one to 1e−12. Repeat at 64 and 128 cells. The finer result must approach (1 − exp(−2))/2 and lie within 0.0001 of 0.43233. A value of 0.5 indicates the balanced counterflow law.

For balanced counterflow at 2 kW/K per stream, use effectiveness 0.75. Expect NTU 3 and UA 6 kW/K. Reject a target of one at finite area. For crossflow with NTU 1 and ratio 0.5, require the mixed side. Mixing Cmax gives 0.541969 and mixing Cmin gives 0.544764. A tolerance of 0.001 separates the two.

Keep the layout, enthalpy residual, refinement history and negative result with the operating point. Investigate a mismatch before fitting a correction. Return phase change, property variation or unverified fouling assumptions to the thermal owner.
