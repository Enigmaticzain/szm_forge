---
name: constraint-rank
description: Compare sketch degrees of freedom, duplicate equations and conflicting driving lengths with a hand-derived Jacobian and the CAD service.
---

# SKL-0012 · Sketch constraint rank

Use before diagnosing free motion or contradictory dimensions in a planar sketch. Use the isolated [research environment](../../requirements.txt) and FastAPI test client. No external service is required. This example has one fixed datum and a nonzero line. For an assembly mate, derive a new relative-pose Jacobian with rotation scaling and gauge freedoms.

1. Record the product revision, coordinates, unit, fixed parameters and driving dimensions. Construct the 10 mm line on +X in [the fixture](../../trials/mechanics/run.py). Inspect the [constraint implementation](../../../../../cad_kernel/constraints.py) and the two sketch route aliases in cad_service/main.py.
2. From the checkout root run `python -B -m docs.engineering.research.trials.run EXP-0232`. The fixed origin leaves two endpoint variables. Horizontal alignment removes one and the length removes the other. Repeat the length. Require degrees of freedom 1, 0, 0. The repeated gradient adds no rank even if the service reports no redundant ID.
3. Add a contradictory 12 mm length. The route may still return HTTP 200. Require solved false and nonempty conflict IDs. Compare the maximum residual with 4/3 mm within 10⁻⁶ mm for this duplicated driving length.
4. On mismatch retain the original sketch, rank, dimensions, response and diagnostics. Restore the last consistent revision and isolate the smallest conflicting subset. Do not relax tolerances or discard a user constraint automatically. Reject unknown scale and zero-length lines before interpreting derivatives.

Attach ALG-0232, EXP-0232 and PRT-0232 with the exact SHA and solver settings to the owner's evidence. Local rank cannot establish a unique global configuration or a working assembly.
