# PR #158 expansion review · 24 December 2026

Use the [expanded manifest](https://github.com/Enigmaticzain/szm_forge/blob/8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e/docs/engineering/research/planning-interface/EXPANDED_RESEARCH_MANIFEST.json) to find candidate methods. Keep the worker’s own inputs, proof and rejection case. **No complete annual case or target device is verified by this research.** The earlier [direct recommendations](README.md#selection-and-exclusions) remain a separate selection.

The upstream inputs were planning `38058b2bacb742c168c82451e27aac60804d7cbd` and architecture `0b025df5bba1f5231579585f610ba5debab4b39b`. I checked the [case matrix](coverage.csv) against the [annual registry](../../../../agent_plans/annual/registry.jsonl) on the planning branch. For every row the two endpoints, constant worker suffix, ten distinct IDs, phases 1–10, requirement and ordered planning pins agreed. Architecture, capability and implementation IDs resolved in the [local directory](research-links.json) of 14 boundaries, 21 capabilities and 47 sources. This accounts for 10,400 workers. The 532 gates and 48 migration rows remain separate.

| Upstream evidence per case | Cases |
| --- | ---: |
| Both an implementation reference and an experiment | 245 |
| Implementation reference only | 205 |
| Experiment only | 81 |
| Neither | 509 |

These are upstream counts before exclusions. The 531 partial rows include **W37-11**, where the proposed thermal comparison does not apply to a rotor. Exclude it throughout 436.011–445.011. With torque 2 N·m and inertia 0.5 kg·m², acceleration is 4 rad/s². From rest, 3 s gives 12 rad/s and 18 rad. Reject zero inertia. Also treat EXP-0211 in W24 as background only. Integrating along a steady fin cannot demonstrate a transient restart, stiff decay fallback or history management.

## What the replay changes for workers

| Workers and experiment | Observed control and required follow-up |
| --- | --- |
| [119.003](../../../../agent_plans/annual/library/119.md) · EXP-0201, EXP-0243 | The Ø9 mm bore in a 6 mm plate gave 35,618.296493 mm³ by STEP and 35,618.9094 mm³ by the mesh service. The slot trial gave 28,800 and 69,120 mm³. Reusing a 7 mm cutter in the 12 mm plate left 1,200 mm³ extra despite a watertight mesh. For the annual Ø6 mm bore see the separate check below. Verify both openings after the edit. |
| 160.016 and 170.009 · EXP-0231 | Across 64 phases the 20/60 pair at 2 mm module and zero backlash reached 15.977104 mm² overlap despite 80 mm center distance. Moving the driven center back onto the intended axis reduced the peak to 0.016138 mm². The 20/59 control peaked at 0.015995 mm². The rotation in `build_gear_pair` also rotates the displacement. Check signed motion, both axis coordinates and profile refinement separately. Small residual overlap still precludes a clearance claim. |
| [211.005 and 211.006](../../../../agent_plans/annual/library/211.md) · EXP-0241 | All five cantilever meshes passed equilibrium with tip displacement 0.703125 mm. Recovered stress rose from 9.375 to 11.242676 MPa against 11.25 MPa. Doubling elements from 1 to 16 reduced error fourfold each time. Only 16 met 0.1%. Recheck the annual simply supported beam at 600 N per support and 300 N·m peak, then the pure moment case at ±37.5 MPa with zero neutral stress. |
| [242.004](../../../../agent_plans/annual/library/242.md) · EXP-0242 | At Re 100,000 and ε/D 0.002, bisection and Newton agreed on Darcy factor 0.025106646, loss 15,063.99 Pa and power 59.156 W. Blasius raised `OUT_OF_RANGE`. The annual roughness is different. See the boundary check below. |
| 109.019 and 170.012 · EXP-0232 | Duplicating a 10 mm constraint left zero degrees of freedom and **zero reported redundancies**. Adding 12 mm produced a 4/3 mm peak residual. Require a duplicate diagnostic and identification of the minimal conflicting set separately. |
| 221.013 and 231.013 · EXP-0234, EXP-0235 | The synthetic tie line yielded a 0.25 second-phase fraction and 0.35 bulk composition. Outside and degenerate intervals were rejected. Complex modal scores were 1 and 0 with null mode rejection. Recheck the actual sensor ordering. |
| 426.005, 436.005 and 446.019 · EXP-0236 | Separate serial clocks and bias fits gave 0.15 K mean absolute error on held-out samples. Using the old sensor bias gave 0.5 K error on the replacement check. Keep the serial boundary and evaluation partition. |
| 446.014 · EXP-0233 | Treating censored observations as failures changed final survival from 1/3 to zero. The annual three-observation fixture instead requires 2/3 after the first failure and zero after the second. Test the event timeline per asset. A regression model cannot establish this estimate. |

## Two additional checks on annual inputs

* With Manifold, subtract a centered 14 mm long cylinder of radius 3 mm from a centered 100 × 60 × 12 mm box. Compare removed volume against 108π mm³. For 64, 256, 512 and 1,024 circular segments, absolute errors were 0.544770, 0.034063, 0.008516 and 0.002129 mm³. The last two met 0.01 mm³ on this fixture. Editable feature history and opening topology remain untested.
* Repeat EXP-0242 with roughness 0.00005 m at diameter 0.05 m. Bisection gave 0.022174535944515072 with absolute Colebrook residual 8.88 × 10⁻¹⁶. Forge returned 0.0221745359445151. At 0.016 m/s, Re 800, the trial’s turbulent reference refused the input. Calling `solve_pipe_pressure_loss` with `turbulent_correlation="colebrook"` returned `hagen_poiseuille_exact` and 0.08. Distinguish automatic regime selection from a forced turbulent request and test that the latter cannot be presented as valid.

## Reproduce offline

The review skill’s graph tools were unavailable. I inspected the pinned runner, callers and fixtures directly, then ran them outside the planning checkout. Use a disposable export of the research revision below and an isolated interpreter prepared with the [research requirements](https://github.com/Enigmaticzain/szm_forge/blob/8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e/docs/engineering/research/requirements.txt). Set `PY` to its absolute Python path. Review the local code before replay. Run from the planning repository with the research object present.

```sh
set -eu
rev=8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e
work=$(mktemp -d)
git archive "$rev" docs/engineering/research ai_service cad_kernel cad_service src/DigitalTwin src/Physics tests | tar -xf - -C "$work"
cd "$work"
export HOME="$work" TMPDIR="$work" SZM_CAD_DOCUMENT_DIR="$work/cad-documents"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$PY" -I -B docs/engineering/research/trials/environment.py --check
"$PY" -B -m docs.engineering.research.trials.run --check
"$PY" -B -m docs.engineering.research.trials.run EXP-0242
```

On Linux x86-64, Python 3.12.14, the existing research environment lacked FastAPI and the supplemental environment referenced packages outside its prefix. I copied the installed packages into a fresh scratch environment without the external path hook. All 46 package manifests and 42 trial input hashes matched. The complete runner reproduced **16 controls**, exit 0. Individual replays of EXP-0201–0202, EXP-0231–0236 and EXP-0241–0243 also exited 0. Starlette warned that its use of httpx is deprecated. No external service or supplier payload was needed.

## Rights and scope

The manifest marks 27 sources conditional and 20 for review. The matrix flags 142 cases for rights review and 63 with special terms. Check dependencies beyond the row. For example, EXP-0241 links MFEM while the row selects scikit-fem. Neither was run by the stress comparison. The slot check used Manifold, with build123d as a reference. Review OCCT’s LGPL exception and notices separately from the CAD wrapper. Keep sdynpy’s GPL terms and NASA ProgPy’s algorithm-specific agreement under review. EXP-0221 covers an owned fixture with unknown registry transfer permission. It supplies no supplier license, bearing properties or redistribution permission. No adoption, security assessment, product change or dispatch follows from these checks.
