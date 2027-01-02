# CAD and mechanical reuse decisions

[Ten source inspections](../registry/design.json) · [Gear checks](../skills/spur-gears/SKILL.md) · [STEP checks](../skills/step-reader/SKILL.md) · [Thread checks](../skills/thread-inspection/SKILL.md)

## What was checked

On 2026-12-23 the ten implementation files in SRC-0101 through SRC-0110 matched their Git blobs from [Forge's source ledger](../../REUSE.md). The register also records documentation, license and test or example file hashes. Each hash covers the original bytes at the same source commit. For a lawfully obtained local file, compare `git hash-object PATH` to the corresponding `blob`, `docs_blob`, `license_blob` or `tests_blob`. A line fragment in a URL is for navigation. Compare the entire file. Record changed upstream heads separately. Preserve the previous revision and its evidence if a file moves.

These are R2 implementation inspections. Reading examples does not establish that a given build passes them. The following diagnostic ran Forge's existing code on a synthetic geometry case. It did not execute cq_gears or grant distribution clearance.

## Gear placement counterexample

At Forge baseline `d460619d3b59452c34334a6e7846a3cb313b80fb`, [build_gear_pair](../../../../cad_service/standard_parts.py) applies rotation times translation. On column vectors this rotates the center displacement too. For an even driven tooth count z and zero backlash, the phase is π/z. If the nominal center distance is a, the driven center becomes (a cos(π/z), a sin(π/z)). The measured distance still equals a. A scalar distance check misses the effect.

Run from the repository root in the isolated [research environment](../requirements.txt). All dimensions below are in millimetres. This uses two solid, unbored, parallel extrusions at the same axial position. Their upward triangles cover their cross sections. A positive area intersection therefore detects overlap without a contact simulation. The diagnostic shifts only a temporary Shapely copy to compare an alternative placement.

```sh
python -B - <<'PY'
from cad_service.standard_parts import build_gear_pair
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

for z, backlash in [(59, 0), (60, 0), (60, 0.1)]:
    mesh, meta = build_gear_pair(2, 20, z, 20, 10, 0, 0, False, backlash)
    pinion, driven = sorted(mesh.split(), key=lambda p: p.center_mass[0])
    a, b = [
        unary_union([Polygon(t[:, :2]) for t in part.triangles[part.face_normals[:, 2] > 0.99]])
        for part in (pinion, driven)
    ]
    trial = affinity.translate(b, meta["center_distance_mm"] - b.centroid.x, -b.centroid.y)
    print(z, backlash, driven.center_mass[:2], a.intersection(b).area, a.intersection(trial).area)
PY
```

| Driven teeth | Backlash (mm) | Driven center (mm) | Overlap (mm²) | Temporary +X placement (mm²) |
|---:|---:|---:|---:|---:|
| 59 | 0 | (79, 0) | 0.011627 | 0.011627 |
| 60 | 0 | (79.890363, 4.186877) | 15.900008 | 0.011903 |
| 60 | 0.1 | (79.886846, 4.253450) | 15.294456 | 0.005628 |

Observed on Linux x86-64 using Python 3.12, trimesh 5.2.2, NumPy 2.3.5 and Shapely 2.2.0. Use 10⁻⁵ mm and 10⁻⁵ mm² to reproduce the rounded diagnostic values on this baseline. These tolerances describe the replay only. The current metadata claims zero interference. The actual overlap contradicts that claim for these meshes. Residual overlap persists after recentering. The test does not establish a unique cause for the residual or predict load, wear or fatigue.

For the [20.001 owner](../../../../agent_plans/sets/20/20.001.md), test local phase followed by independent placement and compare both even and odd pairs. Refine the flank and root sampling, compare interference at multiple mesh phases and report convergence before making a no-contact claim. Check the per-gear allowance convention. Forge divides pair backlash by two before generating each profile. The inspected cq_gears term reduces pitch thickness by module × backlash parameter × tan(pressure angle). Match the requested thickness reduction, with the angle in radians for numerical evaluation. Carry no new contract or implementation from this experiment into production without review.

## What to reuse and what to check first

| Research IDs | Boundary and decision | First failure control |
|---|---|---|
| SRC-0101, 0104 | Retain the existing solid builder. Compare a CadQuery workplane bore to analytic removed volume. Compare drawing coordinates independently of ezdxf display formatting. | Reverse the local bore axis or change only the printed dimension. Require the comparison to detect each discrepancy. |
| SRC-0102, 0103, 0105 | Use the profile equations for independent checks. Keep the requested designation separate from suggestions. Inspect approved tables independently before adopting catalog data. | Change pitch without changing a mate. Reverse the row order in an equal-distance size tie. |
| SRC-0106, 0107 | Keep Gmsh selection groups bound to the geometry revision. Compare MSH 4.1 cell sets with the generator's complete group map before exporting loads. | Give one face two memberships. Looking only at the first scalar physical tag loses one association. |
| SRC-0108, 0109, 0110 | Keep world-space bounds, sampled values and head poses derived from authored assets. Retain purpose, time, frame, scale and validity flags. | Change stage units, move one probe outside the mesh and clear one pose validity bit. Report each unavailable result explicitly. |

## Reuse and rollback

Prefer the existing public API in a separately reviewed environment. Keep original source, revision, method, test results, attribution, native dependencies and applicable distribution terms in the task return. A new binary, changed license or different copy of a table needs its own review. For Gmsh, inspect the narrow exception before contemplating distribution. For Fasteners Workbench, keep tables outside Forge until their provenance and permitted uses are confirmed. For OpenUSD, review the specific trademark clause. The record of an examined file supplies technical evidence only.

Use disposable fixtures for comparisons. Discard temporary geometry after recording hashes and measurements. If input revision, terms, units or test outcomes change, withhold the new result and preserve the last reproducible comparison. Product edits belong in the owning assignment.
