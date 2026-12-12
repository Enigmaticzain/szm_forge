# Baseline capture — F05, assembly bounds ignore part placement

**Captured on** base commit `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`
(the planning baseline for assignment 018), unmodified `cad_service/`.
**Environment:** Python 3.11.2, trimesh 5.2.2, manifold3d 3.5.5, NumPy 2.4.6,
Linux x86_64, in-process FastAPI TestClient, kernel = `manifold` (mesh-only
fallback; OpenCascade unavailable in this container).

The service under test was imported from a copy of the base revision
(`cad_service_base`) so the branch code could not influence the baseline.

## Observed before the fix

Repeated request: `POST /cad/assembly-report`

| Fixture | Expected world envelope | Reported by base `system.bbox_*` | Verdict |
|---|---|---|---|
| Two 10 mm cubes at x = 0 and x = 100 mm | x = −5…105 mm, width **110 mm** | x = −5…5 mm, width **10 mm** | **wrong** |
| 20 × 10 × 5 mm block rotated 90° about Z | 10 × 20 × 5 mm | 20 × 10 × 5 mm (local box) | **wrong** |
| 4 × ⌀4 × 6 mm cylinders on a 50 mm bolt circle | 104 × 104 × 6 mm | 4 × 4 × 6 mm (one part at the origin) | **wrong** |
| Linear pattern, 3 × 10 mm cubes, dx = 50 mm | x = −5…105 mm, width 110 mm | x = −5…5 mm, width 10 mm | **wrong** |
| `POST /cad/assembly-bounds` | exists | **404** | missing |

Raw baseline JSON (captured before any edit):

```json
{
  "pair":    {"bbox_min_mm": [-5, -5, -5],  "bbox_max_mm": [5, 5, 5],   "bbox_size_mm": [10, 10, 10]},
  "rotated": {"bbox_min_mm": [-10, -5, -2.5], "bbox_max_mm": [10, 5, 2.5], "bbox_size_mm": [20, 10, 5]},
  "polar":   {"bbox_min_mm": [-2, -2, -3],  "bbox_max_mm": [2, 2, 3],   "bbox_size_mm": [4, 4, 6]},
  "linear":  {"bbox_min_mm": [-5, -5, -5],  "bbox_max_mm": [5, 5, 5],   "bbox_size_mm": [10, 10, 10]}
}
```

Root cause: the report transformed the centre of mass and then aggregated each
mesh's *local* `mesh.bounds`, so the envelope of the first part (or of the
origin) was reported for the whole assembly.

## Observed after the fix

Same fixtures on the branch head:

```json
{
  "pair":    {"min_mm": [-5,-5,-5],       "max_mm": [105,5,5],   "size_mm": [110,10,10]},
  "rotated": {"min_mm": [-5,-10,-2.5],    "max_mm": [5,10,2.5],  "size_mm": [10,20,5]},
  "polar":   {"min_mm": [-52,-52,-3],     "max_mm": [52,52,3],   "size_mm": [104,104,6]},
  "linear":  {"min_mm": [-5,-5,-5],       "max_mm": [105,5,5],   "size_mm": [110,10,10]}
}
```

Machine-readable post-fix evidence: [`assembly-bounds-post-fix.json`](assembly-bounds-post-fix.json)
(dates from the branch head; regenerate with the verification script)
(28/28 independent checks, live service on port 8010).

## Closure per the mistakes register

F05 closes when each transformed part lies inside the reported world-space
bounds, and the two cubes, a rotated non-cubic part, a repeated pattern and a
single part at the origin are covered. All four fixtures are regression tests in
`tests/test_cad_service_contract.py` and in
`scripts/verify_assembly_bounds_018.py`; the containment property is asserted
directly.
