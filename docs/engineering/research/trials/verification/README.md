# Cross-checks for stress, pressure and through cuts

[Fixtures and bounds](cases.json) · [Comparisons](run.py) · [Algorithms](algorithms.json) · [Recorded runs](../receipts.json)

Run from the checkout root after [isolated setup](../../README.md#reproduce-the-comparisons).

```sh
python -B -m docs.engineering.research.trials.run EXP-0241
python -B -m docs.engineering.research.trials.run EXP-0242
python -B -m docs.engineering.research.trials.run EXP-0243
```

- [Beam stress](../../skills/beam-stress/SKILL.md) exercises the existing banded finite element solver. Its conservation flag includes displacement and reactions. Under a uniform load this still allows a 16.67% relative stress error on one element. Report the field error alongside the nodal checks.
- [Pipe loss](../../skills/pipe-loss/SKILL.md) tests a different correlation and flow regime from the laminar pilot. A separate bisection in Darcy factor agrees with the Forge Newton iteration. The incompressible pressure and turbulence fields in the pitzDaily tutorial suggest useful unit checks for future CFD work.
- The through-slot check takes the two thicknesses from the [build123d test](https://github.com/gumyr/build123d/blob/a57e0e9de57b6760ffa71b47b57fbf4bb48a6002/tests/test_build_part.py#L596). Use a centered 100 × 60 mm plate and centered 30 × 8 mm rectangular cutter with axial span t + 2 mm. Changing thickness from 5 to 12 mm must change material volume from 28,800 to 69,120 mm³. The same mesh endpoint returns a watertight 70,320 mm³ when the cutter retains the old 7 mm span. The latter creates an enclosed cavity. Confirm both end openings separately for arbitrary shapes. Require the reviewed mesh-only environment for this trial.

These are isolated comparisons through the current application. MFEM, OpenFOAM, build123d and three-mesh-bvh received [source and test reviews](../../registry/expansion.json) only. None was installed or executed. Their numerical models, build closures and integration costs need separate evaluation.
