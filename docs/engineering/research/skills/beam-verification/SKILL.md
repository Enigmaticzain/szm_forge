---
name: beam-verification
description: Check cantilever force, displacement, stress and mesh evidence against an independent linear elastic calculation before accepting a Forge result.
---

# SKL-0004 · Verify a cantilever

## Purpose and limits

Use this procedure to isolate a section-axis error, incorrect clamp, load sign or displacement scaling in a static beam comparison. It applies to a straight, uniform, slender rectangular cantilever under small elastic deflection. Do not use it to qualify a weld, fastener, local stress concentration, plastic section, instability or service load.

## Prerequisites and sources

Run from the repository root with Git and the isolated Python 3.12 environment from the [replay guide](../../README.md), including pytest. Review [Forge beam functions](../../../../../ai_service/solvers/beam.py) and [EXP-0010](../../registry/experiments.json). [SRC-0201](../../registry/numerics.json) describes a possible separate 3D check using scikit-fem. Its [weak form](https://github.com/kinnala/scikit-fem/blob/be3e812158102e4cbcbdcd9e66e242a260bdcd58/skfem/models/elasticity.py#L59) needs material constants and constrained vector degrees of freedom. The pilot uses Forge alone.

## Workflow

1. Freeze the definition revision, local axes, cross-section orientation, material source and load case. Set the clamp at x = 0 and apply the positive transverse tip force at x = L. Use L = 0.5 m, width b = 0.02 m, bending height h = 0.03 m, E = 200 GPa, ν = 0.3, P = 20 N and zero distributed load. The elastic constants are fixture assumptions.
2. Compute the expected result before opening the solver output. The area moment I = bh³/12 is 4.5 × 10⁻⁸ m⁴. The moment field is M(x) = P(L−x). Differentiate the strain energy ∫ M²/(2EI) dx over the span with respect to P to get tip displacement PL³/(3EI). The outer-fiber stress magnitude at the clamp is |PL|h/(2I).
3. Run the pilot and both integration tests. The separate Hermite element test uses a different load and geometry. Preserve its own inputs when comparing reactions.

```sh
python -B -m docs.engineering.research.pilots EXP-0010
PYTHONPATH=ai_service python -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_solvers.py::test_cantilever_analytic_point_udl_and_deep_beam_guard ai_service/tests/test_plan04_solvers.py::test_cantilever_fe_static_reactions_and_superconvergence
```

4. In a candidate integration, compare the unscaled `beam.cantilever.fe_static` field to the analytical result and check support equilibrium. A constant tip load requires reaction −P and support moment −PL under the corresponding sign convention. Preserve displacement units and keep display scale in presentation metadata. Treat the agreement of nodal tip values on coarse meshes as insufficient evidence of stress convergence.

## Acceptance and negative tests

Expect `tip_m` = 9.259259259259259 × 10⁻⁵ m and `root_Pa` = 3,333,333.3333333335 Pa, each within 10⁻⁸ absolute in its stated unit for this arithmetic check. Require `negative_passed` for an unsupported theory and two pytest passes. For the FE test require reactions and deflections within the existing 10⁻⁹ relative bounds on 1, 4 and 16 elements. These tolerances concern implementation error only.

## Common mistakes and recovery

Swapping b and h changes I by a factor of 4/9 here. Using GPa as Pa inflates deflection by 10⁹. A surface point force in a solid model can generate mesh-dependent peak stress. Restore the original inputs in a fresh comparison, check EI and applied resultant first, then refine and compare a section away from the load or clamp. Escalate a changed physical regime to the solver owner.

## Required evidence

Record the Git revision, experiment hashes, input and frame, hand calculation, raw displacement, stress, reaction table by mesh, test counts, rejected theory and any unresolved model differences. Distinguish the analytical fixture from a measured specimen.
