# 1.020 · Drilled plate precision and F15

Metrology reviewer · Set 1 · independent review pending. Only `handoff/1.020/precision.py` and `handoff/1.020/report.md`. No change to product, fixtures or decisions.

**Result:** #51 preserved the measured plate volumes on both kernels while refusing the open triangle that #48 silently closed. Evidence for review, not acceptance of 2.002.

## Inputs and measurements

Clean control `3d753bb174c902f7de9cc3dc02c317d8dab2e944` issued 1.020. Both latest PR heads matched the brief (zero changed paths relative to each pin):

- #48 `86967f4b900bfefca1635a841a4810d6dd13e23f`
- #51 `0b4b565dff9994015572c969d137a73005969695`

`git diff --stat 86967f4b 0b4b565d -- tests/fixtures/metrology scripts/check_metrology.py scripts/metrology_step_occt.cjs` returned 0 with no differences. Used SZM-MET-002-v1 CC0 synthetic cases verbatim via FastAPI TestClient POST `/cad/mass-properties`. Independent target: 100 × 60 × 6 = 36000 mm³; subtract π × 4.5² × 6 = 381.70350741116 mm³ for centered Ø9 through cut (8 mm cutter, center z=3 mm). Target 35618.29649258884 mm³. Signed error = response minus target, not internal kernel precision.

| Both revisions, HTTP 200 | Control mm³ | Drilled mm³ | Drilled error mm³ | Absolute limit mm³ | Max bound error / limit mm |
|---|---:|---:|---:|---:|---:|
| OpenCascade_GProp, valid single solid | 36000 | 35618.296493 | +0.000000411164 | 0.00001 | 0 / 0.000001 |
| mesh_integration, watertight | 36000 | 35618.9094 | +0.61290741116 | 3 | 0 / 0.25 |

Both controls had zero volume error. Both shapes measured [−50,−30,0] to [50,30,6] mm. Mesh would fail the exact threshold; its positive residual is consistent with subtracting an inscribed polygon. Backend selection checked before posting; no fallback credit.

## F15 checkpoint

Same points (0,0), (100,0), (100,60) mm, height 6 mm. Closed control expected and received HTTP 200, 18000 mm³ in all four runs. Explicit `closed=false` requires HTTP 422 without volume.

| Revision | Open result on each backend | precision.py mesh / exact exits |
|---|---|---|
| #48 | **Failure** HTTP 200, 18000 mm³ | 1 / 1 |
| #51 | HTTP 422, `open sketch perimeter: close the profile before extrusion`, no volume | 0 / 0 |

On #51 the existing adjacent regression suite also checked translated and assembled profiles, document extrusion and measurement refusals, and identical saved JSON bytes before and after each refusal. Initial partial checkout omitted `data/knowledge/materials.json` (5 passed, 1 failed per backend, exit 1); restored the pinned knowledge directory and reran: mesh 6 passed, exact 6 passed with 7 warnings, both exit 0. This is the candidate's own persistence test, not independent UI coverage.

## Independent unit negatives

#51 reader run: pristine pack including STEP cube via occt-import-js, DXF via ezdxf and USDA via OpenUSD passed with zero discrepancies. In separate temporary copies only the labels changed. Expected `ok=false` and both unit and bounds discrepancies; both observed. USD metersPerUnit 0.001 → 1 produced 100000 × 100000 mm instead of 100 × 100 mm. DXF $INSUNITS 4 → 1 produced 2540 × 2540 mm and 6451600 mm² instead of 10000 mm². DXF checksum also failed, but checksum alone cannot pass the negative test. Reader harness exit 0 means both rejections were detected. No pack reader missing; STEP was a clean control, not a second exact reader of exported drilled geometry. No assembly, installed UI, physical measurement or certification asserted.

## Replay from repository root (Bash)

```bash
git fetch origin main
git worktree add -q --detach /tmp/c20 origin/main
(cd /tmp/c20 && python3 -B scripts/plan.py --prompt 1.020)
for n in 51 48; do gh pr view $n --json headRefOid; done
git fetch --depth=1 origin refs/pull/51/head refs/pull/48/head
for pair in '51 0b4b565d' '48 86967f4b'; do
  set -- $pair
  git worktree add -q --detach --no-checkout /tmp/p$1 $2
  git -C /tmp/p$1 restore --source=HEAD --staged --worktree tests cad_service scripts
done
git -C /tmp/p51 restore --source=HEAD --staged --worktree data/knowledge
npm install --prefix '/tmp/p51/new ui' --ignore-scripts --no-audit --no-fund occt-import-js@0.0.23
p=$PWD/handoff/1.020/precision.py
for n in 48 51; do
  for m in mesh exact; do
    (cd /tmp/p$n; if [ "$m" = exact ]; then source /tmp/env20; fi; /tmp/v20/bin/python -B "$p" "$m"); echo exit=$?
  done
done
(cd /tmp/p51; /tmp/v20/bin/python -B "$p" readers)
for m in mesh exact; do
  (cd /tmp/p51; if [ "$m" = exact ]; then source /tmp/env20; fi; /tmp/v20/bin/python -B -m pytest -q -p no:cacheprovider tests/test_open_sketch_mass.py)
done
```

Setup commands in replay exit 0; use fresh paths and verify pins before running. Environment: Linux Python 3.11.2, not the pack's Python 3.12 lock. For a host with working libGL, equivalent isolated setup before running the probes:

```bash
python3 -m venv /tmp/v20
/tmp/v20/bin/pip install fastapi==0.165.2 httpx2==2.18.1 httpx==0.29.0 manifold3d==3.5.5 numpy==2.4.6 scipy==1.17.1 shapely==2.2.0 trimesh==5.2.2 mapbox-earcut==2.1.0 uvicorn==0.57.0 ezdxf==1.4.3 usd-core==26.11 pytest
/tmp/v20/bin/pip install --target /tmp/cq20 --no-deps cadquery==2.8.0 vtk==9.7.2 multimethod nlopt casadi pyparsing path typish trame trame-vtk trame-components trame-vuetify runtype
/tmp/v20/bin/pip install --target /tmp/ocp20 --no-deps cadquery-ocp==7.9.3.1.1
echo 'export LD_LIBRARY_PATH=/tmp/cq20/vtkmodules PYTHONPATH=/tmp/ocp20:/tmp/cq20' >/tmp/env20
```

Sandbox deviation: initial CadQuery import exited 1 (missing libGL.so.1). Built NVIDIA libglvnd v1.7.0 in /tmp with Meson (`meson setup b -Dglx=enabled`, `ninja -C b -j2`, exit 0), using X11/Xext runtime libraries directly and temporary headers instead of pkg-config. Actual `/tmp/env20` prepended `/tmp/libglvnd-1.7.0/b/src/GL:` to the library path above. Exact overlay also contained a lower-priority OCP 8 install; 7.9.3.1.1 loaded first. VTK differs from OCP's 9.6.2 pin; repeat on locked CI before relying on deployment compatibility. Mesh process did not load this overlay. No hosted CI run.
