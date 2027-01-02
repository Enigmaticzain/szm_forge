---
name: rigid-frame-chain
description: Verify the order, inverse and handedness of nested CAD placements in millimetres.
---

# SKL-0021 · Check parent and child frame composition

Use W01-05 when a correct local shape appears in the wrong assembly location. Capture the revision, frame names, axis convention and length unit first. Use a detached input and the isolated research interpreter P.

Set up the [research environment](../../README.md#reproduce-the-comparisons) first. Run from the repository root.

```sh
P=../szm-replay/bin/python
"$P" -B docs/engineering/research/library.py --json packet W01-05
"$P" -IB docs/engineering/research/trials/environment.py --check
"$P" -B -m docs.engineering.research.trials.early.references
```

1. Read the child-to-parent translation as (10, 0, 0) mm. With column vectors and the parent turned +90° about world Z, compute parent × child. The local origin must land at (0, 10, 0) mm. The reversed product lands at (10, 0, 0) mm. An inverse alone cannot detect this ordering error.
2. For the local landmark (2, 3, 4) mm, apply the translation then rotate (x, y, z) to (−y, x, z). Require (−3, 12, 4) mm, then map back. The maximum forward and inverse errors must both be at most 0.001 mm.
3. Before inversion, require a finite homogeneous matrix, orthonormal rotation and determinant +1. Zero one axis, then mirror it. Refuse both. Never repair a bad parent by silently resetting it to identity.

Save both frame IDs, matrices, forward and inverse errors and failed controls. If the inverse is good while the world point fails, inspect multiplication order and units before adjusting tolerance. Stop on a missing frame, scale, reflection or ambiguous convention. This procedure tests a rigid pair. It does not qualify a flexible joint, toleranced fit or nonuniform scale.
