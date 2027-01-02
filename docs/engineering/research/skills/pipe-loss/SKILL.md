---
name: pipe-loss
description: Compare turbulent Darcy loss with a bracketed Colebrook root, pressure units, shaft power limits and a smooth-wall refusal.
---

# SKL-0014 · Independent pressure loss

Use a steady, incompressible, fully developed circular pipe. Start from the [fixture](../../trials/verification/run.py) and [existing solver](../../../../../ai_service/solvers/fluids.py). In the [research environment](../../README.md#reproduce-the-comparisons) run

```sh
python -B -m docs.engineering.research.trials.run EXP-0242
python -B docs/engineering/research/library.py packet W18-04
```

1. For 15 m length, diameter 50 mm, roughness 0.1 mm, density 1000 kg/m³, viscosity 0.001 Pa·s and velocity 2 m/s, verify Re = 100000 and ε/D = 0.002. Confirm positive flow and absence of fitting losses. Compute Q = πD²v/4.
2. Require opposite signs of the Colebrook residual in Darcy factor f at 0.001 and 0.2. Bisect for 60 steps. Compare f = 0.0251066459 and Δp = f(L/D)ρv²/2 = 15063.987533 Pa with Forge within 1e−9 relative. Verify ρg times head equals Δp and dissipation ΔpQ = 59.156141 W. Motor input also needs efficiency.
3. Request Blasius with this same roughness. Require an explicit smooth-wall refusal. For a factor-of-four discrepancy inspect Darcy versus Fanning convention. If the bracket fails, stop and revisit the regime and roughness. Never silently select an interpolation.

For an incompressible CFD comparison, establish the pressure datum and multiply a kinematic pressure difference in m²/s² by density before comparing with Pa. Use separate checks for entrance effects and separation.
