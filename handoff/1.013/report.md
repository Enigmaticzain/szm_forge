# 1.013 — independent clearance-hole oracle

## Scope and revision

- Job: **1.013**, Independent metrology engineer; declared scope `handoff/1.013` only.
- Product under review: PR #48 pinned to `86967f4b900bfefca1635a841a4810d6dd13e23f`.
- Compared live PR with `gh pr view 48 --json headRefOid,files`, fetched `refs/pull/48/head`, and compared OIDs. Live head remains exactly `86967f4b900bfefca1635a841a4810d6dd13e23f`; **no drift and no changed paths**.
- Created isolated detached product worktree `.worktree-1013` at the exact pinned SHA and checked its HEAD/status. No product source was changed. Oracle is in `hole_oracle.py` and uses only Python standard-library `dataclasses` and `math`; it does not import/read product geometry or CAD output.

## Exact fixture and equations

Input values are millimetres: circular through hole Ø9 (radius 4.5) through axis-aligned rectangular plates. XY origin is the lower-left plate corner; Z spans 0 to thickness. The hole position is checked against the recomputed rectangle center `(origin_x + width/2, origin_y + height/2)`, independently of volume. The analytic volume is `width × height × thickness − π × (diameter/2)² × thickness`; suppressed volume is the full blank volume.

| Case | Width × height × thickness (mm) | Expected center XY (mm) | Expected volume (mm³) |
|---|---:|---:|---:|
| Baseline, hole active | 100 × 60 × 6 | (50, 30) | 35,618.296492588837 |
| Resized, hole active | 120 × 60 × 8 | (60, 30) | 57,091.061990118455 |
| Baseline, suppressed | 100 × 60 × 6 | (50, 30) | 36,000 |
| Negative, hole offset | 100 × 60 × 6 | (51, 30) | 35,618.296492588837 |

For the resized case, center is recomputed from the new width and thickness is 8 mm; the volume change is not treated as evidence of a fixed or baked center. Suppression removes the cut in this analytic oracle, restoring the original blank volume.

## Reproduction and results

From repository root at the pinned checkout or this evidence checkout:

```sh
python3 -B handoff/1.013/hole_oracle.py
```

Exit code: **0**. Observed output:

```text
baseline: center_xy_mm=(50.0, 30.0) volume_mm3=35618.296492588837
resized: center_xy_mm=(60.0, 30.0) volume_mm3=57091.061990118455
suppressed: center_xy_mm=(50.0, 30.0) volume_mm3=36000.000000000000
off_center: volume_check=PASS position_check=FAIL (expected)
```

The passing controls assert both volume and center for the baseline and resized plate; they also assert the suppressed full-blank volume. The meaningful negative deliberately gives the off-center bore the same diameter and thickness as the centered case, so its removed volume is exactly the same. Volume validation passes, but the 1 mm X position error violates the independent center check (absolute position tolerance 1e-9 mm). The script asserts this negative result and exits 0 only when the rejection is reproduced.

## Limits and conclusion

This is an independent mathematical reference and self-test, not a CAD execution or metrology of PR #48. It verifies the oracle's internally specified cases and demonstrates why volume alone cannot establish hole placement. No product API, B-rep, STEP/STL export, kernel, or physical measurement was available/used in this task, so there is no measured product result and no feature certification. Acceptance requires separately comparing actual CAD outputs (including bore center, diameter, axial extent, and volume) against these references and documenting the kernel/runtime used.
