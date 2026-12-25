# Engineering implementation reviews for the early annual cases

[Source records](src.json) pin seven independent repositories. [Feature studies](features.json)
describe two CAD application workflows. FreeCAD already appears in earlier feature studies.
Count it once per application and keep its transaction study separate from its CAM and hole studies.
The other five sources are libraries. All seven stay at **R2**. The values below are independent
engineering targets for future tests. No upstream executable, test or example ran in this review.

## Evidence and reuse boundary

Each record identifies a public GitHub repository by numeric ID, commit and tree. The reviewed
source, test, documentation, terms and dependency files have immutable URLs and Git blob IDs.
The review compared the Git object IDs of the downloaded bytes with the GitHub contents listing
at that commit. The blob IDs establish file identity only. Dependency declarations describe
the review boundary. An executable closure, platform lock, artifact verification, license review
and measured hardware results remain pending.

Check one reviewed file offline from the repository root with a local copy of the indicated bytes.
The comparison uses Git's object format without filters or repository writes.

```sh
git hash-object --no-filters -- /path/to/reviewed/Document.cpp
python3 -c 'import json; print(json.load(open("docs/engineering/research/trials/discovery/src.json"))[0]["blob"])'
```

Stop on a mismatch. Compare the same commit's tests and terms before reusing a result.
Use synthetic local fixtures and record the input revision, units, residuals, failure state,
software versions and device when a reviewed execution becomes available.

## CAD application studies

**SRC-1221 · FreeCAD · FEA-0004 · W01-10.** In `Document.cpp`, opening an edit clears
redo at line 414. Commit at 592 moves the active transaction to bounded undo history.
Abort at 656 applies the inverse. The upstream abort test saves a file but leaves the reopened
contents unchecked. For one Forge document, stage the complete specification before calling
`DocumentStore.update` once with expected revision 7 and conflict mode `fail`. Verify both
values, the audit increment and stale derived results after reopening. Inject a missing family
between staging and publication. This path gives no evidence for W01-11 branch retention or
atomic changes spanning multiple documents.

**SRC-1222 · SolveSpace · FEA-0005.** The following line numbers refer to the pinned
`src/constrainteq.cpp`. The upstream sketch round trips establish what their fixtures
check. Independent numerical tests must still establish rank, drift and conflict handling.
Use the equations as a behavioral reference under GPL review. Forge already has a separate
constraint implementation in `cad_kernel/constraints.py`.

| Annual case | Evidence | Independent check and remaining work |
| --- | --- | --- |
| W05-03 | Coincidence at 695 | Two independent coordinate differences leave two free coordinates. Require a gap below 0.001 mm and reject distinct fixed endpoints. |
| W05-04 | Horizontal and vertical at 911 | Anchor an 80 × 40 mm rectangle, enforce dimensions and check area 3200 mm² and zero free coordinates. An incompatible diagonal must fail. |
| W05-05 | Parallel at 1118 | A vanishing planar determinant alone allows either side. Add an 8 mm signed offset and rotate the reference 30°. Reject a collapsed reference before normalization. |
| W05-06 | Perpendicular at 962 | Unit directions (3,4)/5 and (−4,3)/5 have zero dot product. Check for collapsed edges independently because a Forge residual can return zero for that input. |
| W05-07 | Equal radii at 644 | A 4 mm driving radius gives four 8 mm diameters. Include a conflicting locked child. |
| W05-08 | Arc and line at 1010 | Radius orthogonality needs endpoint incidence and quadrant checks. For radius 5 mm require center (5,5) and contacts (0,5) and (5,0) mm. |
| W05-09 | Coincidence at 695 applied to centers | Separately preserve 7 and 12 mm radii and check the 5 mm radial gap after dragging. |
| W05-10 | Symmetry at 878 | Opposite signed distances and a normal connector imply midpoint incidence. Reflect (8,3) about x = 2 to get (−4,3) mm. Reject a collapsed axis. |
| W05-11 | Midpoint at 766 | Average (2,4) and (10,8) to get (6,6) mm. A missing endpoint after trimming needs an identity diagnostic. |

The cosine residual near line 962 cannot distinguish 170° from 190°. Keep W05-12 continuity
open until a signed, unwrapped angle test exists.

## Independent comparison fixtures for the libraries

- **SRC-1223 · geomdl · W07-14.** Use a cubic with clamped knots, control points
  (0,0), (25,40), (75,40), (100,0) mm and weights (1,2,2,1). Insert 0.4 on a copy.
  The first blended homogeneous control is (20,32,1.4), giving (100/7,160/7) mm.
  A direct Euclidean blend gives (10,16) mm and exposes the weight error. Compare both
  spans against the original at identical parameters, including 0.4. Require drift below
  0.000001 mm and reject a fourth occurrence.
- **SRC-1224 · Drake · W12-10 and W24-10.** For s = t/2, the joint angle in degrees is
  90(3s² − 2s³). At 1 s it reaches 45° with a peak rate of 67.5°/s, exceeding 60°/s.
  Independently reconstruct t³ on [0,2] from values (0,8) and slopes (0,12).
  At 0.5 s require 0.125 within 1e−10. Reject interpolation across a discrete reset.
- **SRC-1225 · Robotics Toolbox for Python.** W12-01 uses 0.3 and 0.2 m links at
  (90°,−90°) to reach (0.2,0.3) m. W12-05 rotates a 50 mm flange offset by 90°
  before adding (200,100) mm, yielding (200,150) mm. For W12-06 the translational
  Jacobian at (0°,90°) maps (1,0) rad/s to (−0.2,0.3) m/s. In full extension its
  rows are (0,0) and (0.5,0.2). W12-07 still needs rank thresholding. W12-09 still
  needs a frame-consistent wrench and capacity check. A downward 20 N force gives
  external torques (−10,−4) N·m, so the shoulder exceeds an 8 N·m holding limit.
- **SRC-1226 · SymPy · W15-05.** For a simply supported span L = 2 m and line load
  w = 600 N/m, reactions are wL/2 = 600 N each. Peak moment is wL²/8 = 300 N·m.
  A 1200 N point load at midspan preserves both reactions but doubles the peak moment.
  This control distinguishes load shape even if a force balance passes.
- **SRC-1227 · FiPy · W20-10.** Use 64 periodic cells of width 1 m, initial unit
  values in cells 56 through 63 and zero elsewhere. At 1 m/s with a 0.5 s step,
  cell i averages its old value and its left neighbor. After 20 steps compare to the
  initial vector shifted right by k cells modulo 64, summed with weights
  binomial(20,k)/2²⁰ for k = 0…20. Require integral 8 m within 1e−9 and values
  in [0,1]. A Courant number of 1.5 gives −0.5 and 1.5 at the two fronts in one
  step. The upstream constrained-end example does not exercise periodic wraparound.

## Supplemental SciPy comparisons

[Case evidence](science.json) records 23 scoped checks for linear algebra, interpolation, optimization, sampling, filtering, reliability and diagnostics. [The runner](compare.py) verifies the installed environment and matches the selected Python files to their Git blobs before importing SciPy. It also compares against the reviewed observations and exercises counterexamples. Run from the root with the isolated replay Python.

```sh
OPENBLAS_NUM_THREADS=1 python -B -m docs.engineering.research.trials.discovery.compare
```

The batch used 3.805 s including scientific imports and 55,228,858 peak traced Python bytes. Environment and blob checks ran before timing. Native allocations, the CPU's sustained throughput and hardware-specific scaling remain unknown. These are additional R3 comparisons within SRC-0202. They add no repository, prototype or registered experiment IDs. The existing R4 decision applies to the separate Forge fin demonstration.

- W14-03 uses a sparse direct solve as a reference for conjugate gradients. W14-06 uses QUADPACK as an independent comparator for Simpson integration. Neither exercises the requested iterative algorithm itself.
- W14-08 reached 1/121, approximately 0.00826446 away from the analytical decay at 0.2 s. A stable solution can badly miss the time scale. W14-09 and W32-02 compare both endpoints explicitly.
- W33-12 measured first-order indices below 0.00014 and total indices within 0.00028 of one. A screening rule based on main effects would incorrectly discard both variables.
- W36-12 preserved the 10 Hz amplitude at 0.999958 while reducing the folded 40 Hz component to 0.0000881. The filter uses future samples. Validate a causal filter separately before live use.
- W38-14 retained the subject censored at hour three in the initial risk set. W38-15 gave a 10% failure percentile of 324.593 h under assumed parameters. No maintenance decision follows without a suitable field population.
