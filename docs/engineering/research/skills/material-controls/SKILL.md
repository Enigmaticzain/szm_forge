---
name: material-controls
description: Check whether a directional elastic property and a propagated mass uncertainty have the intended physical meaning.
---

# SKL-0022 · Direction and uncertainty

Use [SRC-1240](../../knowledge/rehearsal/W03-10.json) and [SRC-1241](../../knowledge/rehearsal/W03-16.json) to challenge a material import before offering it to the material owner. Preserve grade, lot, treatment, specimen orientation, frame, method and calibration status. Use synthetic coupons only for this exercise.

Run from the repository root.

~~~sh
python3.12 -Bm docs.engineering.research.knowledge.controls
python3.12 -Bm unittest docs.engineering.research.knowledge.checks
~~~

1. Rotate a single orthotropic ply with E1 = 120 GPa, E2 = 10 GPa by +90° around Z. The local basis vectors are (0,1) and (−1,0). Under free lateral contraction project a global uniaxial stress, transform the strain back and divide stress by strain. Expect 10 GPa within 0.01. With ν12 = 0.3, the constrained stiffness entry gives 10.07557 GPa. If that value appears, inspect lateral boundary conditions and the inverse compliance before changing the tolerance.
2. Use a normalized but skew pair (0,1), (−0.8,0.6). Reject before rotation. A reflected or nonfinite basis must also fail.
3. For a separate mass calculation take 100 ± 2 cm³ and 8 ± 0.1 g/cm³ as nominal values with small standard uncertainties. First-order contributions are 16 and 10 g. At zero correlation compare 800 g nominal and √356 g uncertainty with the independent sign-pair calculation in the review. Require agreement within 0.01 g. Record the assumption explicitly. At correlation −1 and +1 expect 6 and 26 g. Withhold uncertainty if correlation is unknown.

Save inputs, frame, units, reference, control refusals and revision. These comparisons provide no allowable stress, calibrated uncertainty or approval to load a supplier model.
