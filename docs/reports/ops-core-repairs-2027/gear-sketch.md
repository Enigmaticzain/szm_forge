# Gear placement, tooth roots and sketch diagnostics

## Scope and evidence

The product baseline is `a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8`. The research inputs are the mechanics trials in PR #158 at `8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e`. The corrected source and tests were checked in a clean archive of `d71d61f4e8672f485709a71d89dcc5897ecccdd1`. These are local engineering replays with synthetic inputs.

| Research observation | Before | After |
|---|---|---|
| 1. Installed 20/60 pair | Peak projected overlap 15.9771039597 mm² despite a pitch distance of 80 mm | Measured center (80, 0) mm within 1e-9 mm. Peak 0 mm² in each of three sampled sweeps |
| 2. Residual at the intended center | Moving only the center left 0.0161377748 mm². The odd 20/59 control also had 0.0159948007 mm² | Radial roots removed the measured overlap in these two fixtures. A low tooth count control still interferes |
| 3. Contradictory dimensions | The diagnostic request completed with HTTP 200, `solved=false`. The kernel published its failed iterate into the sketch | Same transport and solve status, original authored coordinates preserved. The solid workflow rejects the unresolved model |
| 4. Duplicate dimensions | Two equal lengths with distinct IDs produced zero redundant IDs | The second ID is reported once. Rank and least-squares weights are preserved. A different target remains a conflict |

The initial failing probes are in `f49718c95`. With the old gear and kernel implementations, 8 of 12 Python cases failed. Three of seven offline sketch tests failed. The geometry-key changes were already present in the test workspace for that first run. Subsequent probes exposed separate editor-envelope and mount defects. The reproduction numbers below use the actual baseline product sources. No historical research fixtures were changed.

## EXP-0231 · Installed gear sweep

The fixture uses module 2 mm, 20° pressure angle, 10 mm face, zero bores and zero backlash unless stated. Split the production mesh, union upward cap triangles projected onto XY and measure both shaft positions. At sample i of N phases rotate the driver by +2πi/(N z₁) and the driven gear by −2πi/(N z₂) about their installed axes. Intersect the two sections. Record the maximum area over one pitch. The original 32-to-64 sample increase changed that measured maximum by 0.0001594442 mm².

**Placement.** With column vectors the old `R @ T` rotated the installed wheel center by its 3° phase. Its measured coordinates were (79.8903627804, 4.1868764994) mm. A distance-only check cannot detect this rotation. `T @ R` applies the phase at the shaft before installation. The existing pair backlash allocation and tooth-count phase convention are preserved.

**Root profile.** With the center corrected, phase 52 of 64 placed the overlap centroid 18.412773 mm from the pinion axis and 61.872151 mm from the wheel axis. This is inside the pinion base circle of radius 18.793852 mm and near the 62 mm driven tip. The original angular padding of the tooth root widened the transition below the base circle. Independent changes to the baseline polygon function at the intended center separate the effects.

| Centered polygon control, 64 phases | Peak area (mm²) |
|---|---:|
| Historical 12-point flank, padded root and 1.0005 radial start factor | 0.0161377748 |
| Only increase flank sampling to 48 | 0.0164114681 |
| Only set the radial start factor to 1 | 0.0150276859 |
| Only set angular root padding to zero | 0 |
| Start at max(base radius, root radius), no angular padding, 12, 24 and 48 flank samples | 0 at all three resolutions |

The production change in `62ea0caa0` joins the root radially to the exact start of the sampled involute. The production mesh sweeps gave these measurements.

| Pair | Backlash (mm) | 64 phases (mm²) | 128 phases (mm²) | 256 phases (mm²) |
|---|---:|---:|---:|---:|
| 20/60 | 0 | 0 | 0 | 0 |
| 20/59 | 0 | 0 | 0 | 0 |
| 20/60 | 0.1 | 0 | 0 | 0 |
| 20/12, undercut risk | 0 | 0.0001643821 | 0.0001643821 | 0.0001643821 |

Reintroducing the old placement on the revised 20/60 profiles yielded 15.8884679024 mm² at 64 samples. The regression requires this control to exceed 10 mm² and the 20/12 control to exceed 1e-5 mm² at 128 samples. For the three target fixtures it checks each center coordinate to 1e-9 mm and every sampled peak below 1e-10 mm². The latter allows small floating-point area noise at an 80 mm scale and remains over six orders of magnitude below the smallest positive control. These are fixture tolerances.

**Limits and migration.** The difference between successive sampled peaks is zero on the target fixtures. This supplies no upper bound between phases. The `undercut_risk` flag uses z sin²α < 2 for a standard unshifted rack of unit addendum. Cutter-generated fillets, undercut geometry, tolerances and loaded contact remain outside the model. The nominal `theoretical_clearance_mm` of 0.5 mm is 0.25 times the module. The pair reports `clearance_verified=false`. Manufacturing acceptance needs an appropriate generated tooth model and separate qualification. The geometry fingerprint includes `involute-radial-root-v2` for gears and gear pairs, including nested assemblies. The regression exercises historical keys and an unchanged box control. Recompute affected derived values from the original specifications. No saved specification schema changes.

## EXP-0232 · Constraint rank and consistency

The anchored bar starts at A = (0, 0) and B = (10, 0) mm. Horizontal alignment leaves one degree of freedom. A 10 mm dimension locks the remaining degree. Repeating it leaves the local Jacobian rank at two and the free count at zero. Adding 12 mm yields the objective 2(d − 10)² + (d − 12)². Its minimizer is 32/3 mm with a largest residual of 4/3 mm. The measured maximum was 1.3333333333334068 mm before and after repair, within 1e-6 mm of the analytic result. A rejected solve now returns B = (10, 0) mm.

**Diagnosis.** The old duplicate detector keyed equation labels containing the constraint IDs. Separately authored copies had different labels. The new key uses constraint kind, references with symmetric pairs normalized and the applicable dimension target. Later copies keep their own IDs and residuals. Reversed distance references also match. Duplicate IDs are malformed input. The kernel checks fixed-coordinate residuals even with no remaining free parameters. Invalid dimensions and duplicate IDs return HTTP 422. This identifies exact copies. The Jacobian reports local freedom and cannot establish global solvability or enumerate all dependent constraints.

**Service contract.** HTTP 200 with `ok=true` from either sketch solve URL means the diagnostic operation completed. Require `solved=true` before consuming a solution. An inconsistent model reports `status=over_constrained`, residuals and implicated IDs for the rejected trial. The kernel commits parameter changes only on convergence. The existing CAD extrusion refusal for an unresolved constrained profile stays HTTP 422.

**Additional defects exposed during replay.** A top-level editor `model` could be discarded in favor of a successful flat echo. The actual solve request now accepts both `model` and `sketch.model` with matching millimetre units. A malformed authoritative envelope is rejected. Offline extrusion and revolution solve the nested model before consuming geometry. Failed dimension edits preserve the original state. Loading a saved conflicting plate, solving it and saving again preserves its authored coordinates and dimension records. The mounted editor displays duplicate IDs even alongside a conflicting dimension. The valid 100 × 60 × 6 mm plate still yields 36,000 mm³, and the saved scene geometry reopens in metres. The legacy unconstrained flat echo remains available for freehand drawings.

**Interoperability limit.** The TypeScript plate was submitted directly to the Python HTTP routes. The original model and the reversed 100 mm duplicate both produced 0.000036 m³. Adding a 120 mm conflict blocked extrusion. Both solvers preserved the coordinates, reported the same duplicate and identified all three implicated width dimensions. Their largest residuals were 13.333333333346218 and 13.333333333333385 mm. On the rejected plate Python also reported the two horizontal symmetry constraints with normalized residuals around ±2.33e-9. TypeScript did not flag them. Both retained the 1e-9 convergence threshold. Exact equality of the two conflict lists failed this additional comparison. Residual IDs describe each numerical iterate and can include secondary effects. They are unsuitable as a minimal conflict set.

## Reproduction and handoff

The focused archive run used Python 3.12 and Node 24.22.3. It passed 149 Python tests with six Shapely deprecation warnings, 37 Vitest cases in seven files and the TypeScript check. The mounted editor tests use jsdom. Run from a checkout with CAD and UI dependencies installed.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv-cad/bin/python -B -m pytest -q --tb=short -rs \
  tests/test_gear_sketch_integrity.py tests/test_sketch_plate_013.py tests/test_open_sketch_mass.py
(
  cd 'new ui' || exit
  npm test -- src/offline/sketchModel.test.ts src/offline/geometry.test.ts \
    src/offline/profileLoops.test.ts src/components/geometry/SketchEditor.workflow.test.tsx \
    src/services/forgeApi.sketch.test.ts src/offline/sketchPersistence.test.ts \
    src/store/ProjectContext.sketch.test.tsx
  node_modules/.bin/tsc --noEmit -p tsconfig.json
)
```

The following additional comparison prints both conflict lists and preserves the observed difference for review.

```bash
.venv-cad/bin/python -B - <<'PY'
import json, subprocess
from fastapi.testclient import TestClient
from cad_service.main import app
source = """
import { createPlateSketch, addConstraint, solveSketchModel } from './new ui/src/offline/sketchModel.ts'
const plate = createPlateSketch()
function run() {
  const model = structuredClone(plate)
  return { model, result: solveSketchModel(model) }
}
const cases = [run()]
addConstraint(plate, 'distance', ['p2','p1'], {value:100,id:'duplicate'})
cases.push(run())
addConstraint(plate, 'distance', ['p1','p2'], {value:120,id:'conflict'})
cases.push(run())
console.log(JSON.stringify(cases))
"""
args = ["node", "--experimental-strip-types", "--input-type=module", "-e", source]
with TestClient(app) as client:
    for case in json.loads(subprocess.check_output(args)):
        model, ts = case["model"], case["result"]
        dto = {"model": model, "units": "mm", "entities": []}
        py = client.post("/api/sketch/solve", json=dto).raise_for_status().json()
        solid = client.post("/cad/sketch/extrude", json={
            "sketch": dto, "distance": 6, "distance_unit": "mm"})
        print(solid.status_code, solid.json().get("volume_m3"))
        for key in ("status", "dof", "redundant_constraints", "max_residual", "conflicting_constraints"):
            print(key, py[key], ts[key])
        print("preserved", py["sketch"]["parameters"] == model["parameters"])
PY
```

Codex 2 should retain the PR #158 run against the baseline source. To reproduce those numbers, extract `docs/engineering/research/trials/mechanics/run.py` from the research pin, load it in the baseline product environment and call `gears()` and `rank()`. For the repaired branch, keep the old anchors versioned separately.

| Dependencies | Production changes | Research impact |
|---|---|---|
| EXP-0231, ALG-0231, PRT-0231, ARC-ASSEMBLY-001 | `cad_service/standard_parts.py` and the geometry projection in `cad_service/result_validity.py` | The original trial requires an installed peak above 10 mm². Its historical counterexample is expected to fail on the repaired product. Reuse the misplaced-center control and retain the low-tooth-count case |
| EXP-0232, ALG-0232, PRT-0232, ARC-GEOMETRY-001 | `cad_kernel/constraints.py`, `cad_service/main.py`, UI `offline/sketchModel.ts`, `offline/geometry.ts`, `components/geometry/SketchEditor.tsx` and `services/forgeApi.ts` | Expect one reported redundant ID on the corrected bar. Retain the free counts, maximum residual and HTTP contract. Check failed-coordinate preservation separately |

Use `tests/test_gear_sketch_integrity.py` for the revised product regressions. The related implementation commits are `853ce6092`, `62ea0caa0`, `d78bcbad7`, `fdf7ffda7`, `00e7dc5ec`, `462241f4d` and `d71d61f4e`. Planning and research branches remain untouched.
