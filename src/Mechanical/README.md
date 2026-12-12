# Mechanical core (ported from PR 19, plan 03B)

This directory holds the compiled, tested mechanical port used by Assignment 020
(two-plate bolted joint). Everything here is ported from PR 19 (audited against
main at `369402bb5`); nothing was invented.

## Files (vendored, re-stamped copyright header)

- `Ports.hpp/.cpp` — vec3/frame, 15 port kinds, per-kind validation, size limits.
- `Compatibility.hpp/.cpp` — fit classes, port-kind compatibility rules.
- `Snap.hpp/.cpp` — rotation/translation solver, anti-parallel hole-axis default,
  marginal-is-not-committable, 180-degree flip refusal, honest residuals.
- `PortMates.hpp/.cpp` — `AxialMate` (4 rows + twist/axial locks) and
  `PlanarMate` (3 rows), with anti-parallel NOT applied (recorded defect).
- `Joints.hpp/.cpp` — `JointType`/`JointSpec`, `MakeJointMates` (Revolute/Gear/etc.),
  `DiagnoseJoints` (JacobiSVD).
- `PlacementHistory.hpp/.cpp` — `PLACE-N` ids, commit gating, undo/redo.

## Canonical entry points used by Assignment 020

- `PreviewJoint`/`CommitJoint`/`SaveJointFile`/`LoadJointFile`/`VerifyJointOnReopen`
  in `src/Assembly/TwoPlateJoint.hpp`.

## Known defects (do NOT silently fix)

- `PlanarMate` does not apply anti-parallel axes (recorded in PR 19).
- The legacy 5-dof kinematic solver under-reports DOF; SVD-based diagnosis is
  used instead.
- Port catalogue (`FindPart` / `Library.cpp`) is NOT ported; tests use inline
  fixtures.

## Dedicated joint module (this task)

`src/Assembly/TwoPlateJoint.hpp` / `.cpp` own the two-plate joint:

- `PreviewJoint(base, moving, hardware, toleranceMm)` — hard/easy diagnostics,
  direction-consistency, snap, face+hardware compatibility, Revolute diagnosis.
- `CommitJoint(...)` — preview -> gate -> doc. Stable occurrence IDs
  (`occ-plate-<id>` / `occ-<hardware>-plate-<id>`) derived only from specs.
- `SaveJointFile` / `LoadJointFile` / `VerifyJointOnReopen` — JSON v1 with
  byte-deterministic save, structural/re-derived verification on reopen
  (guards the F03-style dangling-joint failure mode).
- `JointIdFor` — FNV-1a over (plate specs, hardware spec); never across poses.
