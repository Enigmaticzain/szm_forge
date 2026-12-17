# Assembly bounds in the world frame (assignment 018)

**Scope.** `/cad/assembly-report` and the new `/cad/assembly-bounds` measure each
expanded occurrence (item, patterned copy) **after** its placement transform.
They no longer read the untransformed local mesh bounds, which is mistake-register
defect **F05** ("assembly bounds ignore part placement").

**Status:** implemented and verified on the branch head named in the PR. This is a
capability record, not a release certification.

## Frame and units

| Property | Value |
|---|---|
| Frame | `assembly_world` — origin at the assembly root, +X/+Y/+Z right-handed, no implicit scale |
| Lengths | millimetres |
| Angles | degrees |
| Placement | `world = T(x,y,z) @ Rz(rz) @ Ry(ry) @ Rx(rx) @ local` |

The placement convention is unchanged from the one the service already used for
the assembly centre of mass and `/cad/assembly-clash`; it now has a single
implementation in `cad_service/bounds.py` (Python) and
`src/Assembly/WorldBounds.hpp` (C++), so mass, bounds and interference cannot
drift apart.

## Measurement

Two exact paths, both reported per occurrence and both labelled:

* `transformed_vertices` — the exact world AABB of the placed **mesh vertices**.
  Used by default; this is the real envelope of the geometry that was placed.
* `transformed_local_boxes` — the world AABB of the 8 transformed corners of the
  local box. A conservative upper bound (it contains the mesh), used when the
  vertex scan is explicitly disabled or a request exceeds
  `SZM_CAD_BOUNDS_MAX_VERTICES` (default 2,000,000 transformed vertices).

Local (authored) sizes are kept separately as `local_size_mm` per item, so a
rotated part reports its placed extents **and** its untransformed size.

## Report fields

`/cad/assembly-report` (additive; existing keys are preserved and corrected):

```jsonc
{
  "status": "success",
  "frame": {"name": "assembly_world", "units": "mm", "angles": "deg", "...": "..."},
  "items": [{
    "index": 1, "label": "B",
    "volume_mm3": 1000.0, "mass_kg": 0.0079,
    "center_of_mass_mm": [100.0, 0.0, 0.0],
    "world_bounds": {"min_mm": [95,-5,-5], "max_mm": [105,5,5],
                     "size_mm": [10,10,10], "center_mm": [100,0,0], "diagonal_mm": 17.3205},
    "bbox_size_mm": [10, 10, 10],            // now world, was local
    "local_size_mm": [10, 10, 10],           // authored size
    "local_bounds": {"size_mm": [10, 10, 10]},
    "placement": {"x": 100.0, "y": 0.0, "z": 0.0, "rx": 0, "ry": 0, "rz": 0,
                  "pattern_index": null},
    "pattern_index": null,
    "triangles": 12
  }],
  "system": {
    "center_of_mass_mm": [50.0, 0.0, 0.0],
    "bounds": {"min_mm": [-5,-5,-5], "max_mm": [105,5,5], "size_mm": [110,10,10],
               "center_mm": [50,0,0], "diagonal_mm": 110.9054},
    "bbox_min_mm": [-5,-5,-5], "bbox_max_mm": [105,5,5], "bbox_size_mm": [110,10,10]
  },
  "bounds_note": "..."
}
```

`system.bbox_min_mm` / `bbox_max_mm` / `bbox_size_mm` are the legacy keys the
dashboard already read; they are now filled from the corrected world envelope.

## Dedicated route

`POST /cad/assembly-bounds` takes `{"spec": <AssemblySpec>, "include_vertices": true}`
and returns the same per-occurrence `world_bounds`, `local_size_mm`,
`measurement` and system envelope, without mass properties. It is what the
workbench and the independent verification script use.

## Workbench

`webui/src/components/CadWorkbench.tsx` renders, in the assembly report panel:

* `world bounds assembly_world mm · <size>` with the min/max corners,
* a collapsible **placed occurrences** table with each item's world extent and
  its authored local extent side by side.

## Verification

| Check | Command | Result |
|---|---|---|
| Python contract suite | `python3 -m pytest tests/test_cad_service_contract.py -q` | 13 passed |
| Independent acceptance script (in-process) | `python3 scripts/verify_assembly_bounds_018.py` | 28/28 passed |
| Same script against a live service | `python3 scripts/verify_assembly_bounds_018.py --url http://127.0.0.1:8010` | 28/28 passed |
| Native header test | `cmake -S tests/assembly_bounds -B build && cmake --build build && ctest --test-dir build` | passed |
| Dashboard production build | `npm --prefix webui run build` | passed |
| Dashboard backend routes | `npm --prefix webui/backend test` | 8 passed |
| `ai_service` suite | `python3 -m pytest ai_service/tests -q` (httpx 0.27) | 179 passed, 17 skipped |
| CI (PR #36, head `01eb35ca`) | Build C++ Engine, Build Full App (incl. CTest + desktop smoke), Build React Frontend, Test Python AI Engine, verify-stack, verify-group2 | all **pass** |

The independent script does **not** import the service's bounds helper: it
recomputes the envelope from corner rotation in plain Python and separately
parses the service's exported binary STL and compares its measured vertex
extents with the reported bounds (float32 tolerance 1e-3 mm).

## Evidence fixtures

1. Two 10 mm cubes at x = 0 and 100 mm → x = −5…105 mm, width 110 mm; reversing
   insertion order gives identical bounds.
2. A 20 × 10 × 5 mm block rotated 90° about Z → X/Y extents exchanged
   (10 × 20 × 5), volume 1000 mm³ unchanged.
3. Linear pattern of three cubes (dx = 50 mm) → occurrence minima at −5/45/95 mm,
   envelope 110 mm.
4. Polar pattern of four ⌀4 × 6 mm cylinders on a 50 mm bolt circle → 104 × 104 × 6 mm.

## Limits and open items

* The mesh-only fallback kernel was used for the recorded evidence. Exact B-Rep
  (OpenCascade) vertices are not exercised here; the same measurement code path
  applies, but a packaged desktop run remains a separate gate.
* Bounds are AABB only (no oriented bounding boxes, no convex hulls).
* Distances/clearances between parts are still `/cad/assembly-clash`; that route
  already places parts before measurement and is untouched.
* The BOM grouping defect (F06, assignment 019) is untouched; grouped masses
  still come from the first matching row.
* No browser e2e run: Playwright Chromium could not be downloaded in the build
  sandbox (network-restricted). The change introduces no new strict TypeScript
  error in `CadWorkbench.tsx` and is included in the passing production build;
  a browser run is the reviewer's remaining step.

## Sources reused

* SZM Forge CAD service `cad_service/main.py` (existing transform + report path) —
  extended in place, no second store.
* trimesh 5.2.2 (MIT) — mesh construction and existing render/export boundary.
* Only these; `cad_service/bounds.py` and `WorldBounds.hpp` are original code.
