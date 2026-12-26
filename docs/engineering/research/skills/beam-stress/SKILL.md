---
name: beam-stress
description: Check whether recovered beam stress converges independently of nodal deflection, reactions and the linear solver flag.
---

# SKL-0013 · Check beam stress under distributed loading

Use [EXP-0241](../../trials/verification/cases.json) for a prismatic cantilever. Inspect [the recovery routine](../../../../../ai_service/solvers/beam.py) and preserve the original load signs and section orientation. From the repository root in the [research environment](../../README.md#reproduce-the-comparisons) run

```sh
python -B -m docs.engineering.research.trials.run EXP-0241
python -B docs/engineering/research/library.py packet W15-05
```

1. Clamp a 1 m beam of width 20 mm and bending depth 40 mm. Set E = 200 GPa and q = 120 N/m. Hand equilibrium requires −120 N and −60 N·m at the root. Compute I = bh³/12, σ = 6M/(bh²) = 11.25 MPa in magnitude and tip deflection qL⁴/(8EI) = 0.703125 mm.
2. Solve with 1, 2, 4, 8 and 16 Hermite elements. For each mesh record both reaction residuals, tip discrepancy and absolute recovered-stress error divided by 11.25 MPa. Retain the status of every conservation check.
3. Require a passing nodal control even for the coarse mesh. Its recovered value of 9.375 MPa must fail the 0.1% stress budget. Expect the relative error to fall from 1/6 to 1/1536, with a factor of four per doubling within 1e−7 relative. If the trend disappears, check thickness cubing, consistent nodal moments, sign and location of stress recovery before changing tolerance.

Do not transfer this rate to a point load, shear-flexible section or a clamped 3D corner. Check model assumptions before using the result in design.
