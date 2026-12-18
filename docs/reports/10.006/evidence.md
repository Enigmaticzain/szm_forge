# 10.006 — raw evidence

Environment: sandbox runner, Python 3.11.2, project venv `.venv`
(fastapi 0.165.2, trimesh 5.2.2, numpy 2.4.6, shapely 2.2.0, uvicorn 0.55.0,
manifold3d 3.5.5, httpx, pytest). `KERNEL=manifold`, `STEP_CAPABLE=False`.
Node v22.22.3; `new ui/node_modules` 264 packages; Playwright chromium from
`@sparticuz/chromium@123` (+ NSS libs) because `cdn.playwright.dev` is not
reachable from this sandbox.

Base `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (= `origin/main`, this branch's
base).

**First return** delivered the four scope files but left `cad_service/main.py`
and `webui` untouched, so the defect was still live (section 1, "before"). On the
owner's instruction the two registrations were then **applied on this branch**
and `webui/dist` was rebuilt; section 1 "after" and sections 2–3 are the final
state of this branch, not a proposal.

---

## 1. Required replay commands

```sh
$ cd /home/user/szm_forge
$ .venv/bin/python -B -m pytest -q tests/test_finite_placements.py
19 passed, 5 warnings in 0.63s

$ .venv/bin/python -B -m pytest -q tests/
31 passed, 5 warnings in 2.22s
```

(The plan writes `python3`; the runner's system `python3` has no fastapi/trimesh,
so the project venv is used — same pin set as `cad_service/requirements.txt`.
The 5 warnings are numpy `RuntimeWarning: overflow/invalid value encountered in
multiply` from the deliberate `1e308` overflow fixture; the rejection still
happens, and `cad_service/bounds.transform_points` suppresses them with
`np.errstate`.)

Browser replay, **before** the two proposed patches are registered (the state of
`origin/main`):

```sh
$ cd "new ui" && LD_LIBRARY_PATH=/tmp/chromelibs/lib \
    node_modules/.bin/playwright test tests/e2e/world-bounds.spec.ts --project chromium
Running 4 tests using 1 worker
  -  1 installed CAD service reports the 110 mm world envelope in both insertion orders
  -  2 installed CAD service refuses a non-finite placement with 422
  -  3 installed dashboard displays world bounds after a move
  ✓  4 isolated overlay labels local and world values and follows a move (768ms)
  3 skipped
  1 passed (8.9s)
```

Skip reasons (verbatim from the JSON reporter annotations):

```
1: installed CAD service is the pre-F22 build; register cad_service/assembly_report.py
   (docs/reports/10.006/proposed_main_py.patch): /cad/assembly-report returned
   system={"center_of_mass_mm":[50,0,0],"bbox_min_mm":[-5,-5,-5],"bbox_max_mm":[5,5,5],
   "bbox_size_mm":[10,10,10]} instead of a world-frame bounds envelope
2: installed CAD service is the pre-F22 build; register cad_service/assembly_report.py
   (docs/reports/10.006/proposed_main_py.patch): a non-finite placement returned HTTP 500
3: old bundled dashboard detected: the assembly report has no world-bounds marker;
   register the CadWorkbench world-bounds display (docs/reports/10.006/proposed_cad_workbench.patch)
```

Browser replay, **after** — final state of this branch, with
`proposed_main_py.patch` and `proposed_cad_workbench.patch` applied and
`webui/dist/index.html` rebuilt from the patched `CadWorkbench.tsx`
(both patches `git apply --check` clean on the base):

```sh
$ cd "new ui" && LD_LIBRARY_PATH=/tmp/chromelibs/lib \
    SZM_PYTHON=.venv/bin/python \
    SZM_CAD_SERVICE_URL=http://127.0.0.1:8012 \
    SZM_DASHBOARD_URL=http://127.0.0.1:8000 \
    node_modules/.bin/playwright test tests/e2e/world-bounds.spec.ts --project chromium
Running 4 tests using 1 worker
  ✓  1 installed CAD service reports the 110 mm world envelope in both insertion orders
  ✓  2 installed CAD service refuses a non-finite placement with 422
  ✓  3 installed dashboard displays world bounds after a move
  ✓  4 isolated overlay labels local and world values and follows a move
  4 passed (12.5s)
```

---

## 2. Before / after — `POST /cad/assembly-report`

### Before (base `1f637b3bc`, unmodified `cad_service/main.py`, port 8010)

Two 10 mm cubes centred at x = 0 and x = 100:

```json
{"bbox_max_mm": [5.0, 5.0, 5.0], "bbox_min_mm": [-5.0, -5.0, -5.0],
 "bbox_size_mm": [10.0, 10.0, 10.0], "center_of_mass_mm": [50.0, 0.0, 0.0]}
```

NaN placement (`{"x": NaN}`):

```
HTTP 500
Internal Server Error
```

Quarter-turn witness, 20 × 10 × 5 mm block at `rz = 90`:

```
bbox_size_mm [20.0, 10.0, 5.0]  item bbox_size_mm [20.0, 10.0, 5.0]  vol 1000.0
```

`POST /cad/assembly-bounds`: `HTTP 404` (route absent).

### After (this branch — `main.py` registration applied, port 8010)

Two cubes, forward order:

```
frame assembly_world | system {"center_mm":[50.0,0.0,0.0],"diagonal_mm":110.9054,
"max_mm":[105.0,5.0,5.0],"min_mm":[-5.0,-5.0,-5.0],"size_mm":[110.0,10.0,10.0]}
| legacy bbox_size_mm [110.0, 10.0, 10.0]
```

Two cubes, reversed order: identical envelope
`{"min_mm":[-5.0,-5.0,-5.0],"max_mm":[105.0,5.0,5.0],"size_mm":[110.0,10.0,10.0], ...}`.

Per item: `local_size_mm [10.0,10.0,10.0]`,
`world_bounds {"min_mm":[95.0,-5.0,-5.0],"max_mm":[105.0,5.0,5.0],"size_mm":[10.0,10.0,10.0]}`,
`placement.x 100.0`.

Quarter-turn witness:

```
world [10.0, 20.0, 5.0]  local [20.0, 10.0, 5.0]  vol 1000.0
```

Rejections:

```
NaN     -> HTTP 422 {"detail":"item 0 (cube-a): placement x must be a finite millimetre value, got nan"}
1e999   -> HTTP 422 {"detail":"item 0 (cube-a): placement x must be a finite millimetre value, got inf"}
1e308 mm box at x=1.5e308 -> HTTP 422 {"detail":"item 0 (big): transformed coordinate overflowed to a non-finite millimetre value"}
```

`POST /cad/assembly-bounds` (new route):

```
HTTP 200 success assembly_world transformed_vertices
{"min_mm":[-5.0,-5.0,-5.0],"max_mm":[105.0,5.0,5.0],"size_mm":[110.0,10.0,10.0], ...}
```

`/cad/assembly-bounds` with the NaN placement: `HTTP 422` with the same detail.

Linear pattern `count 3, dx 50` on a 10 mm cube → three occurrences with world
min-x `[-5.0, 45.0, 95.0]`, envelope `[110.0, 10.0, 10.0]`.

---

## 3. Before / after — installed dashboard (browser, real bundle)

`webui` bundle served by `webui/backend/server.js`; CAD workbench → *Std library*
→ *M10 bolted joint* → *BOM & mass*.

Before (committed `webui/dist/index.html`, 5,581,049 B): the assembly report
panel shows the BOM table and `COM [0.0, 0.0, -5.3] mm` only. There is **no**
assembly bounds line at all — `grep -c "world bounds"` on the bundle = 0. The
e2e detects this and skips.

After (this branch: `proposed_cad_workbench.patch` applied + `npm run build`,
5,583,187 B):

```
world before: world bounds [60.0, 40.0, 46.4] mm · assembly_world
local before: local item size [60.0, 40.0, 8.0] mm
moved item count: 4; last item x: 0
world after:  world bounds [138.0, 40.0, 46.4] mm · assembly_world
local after:  local item size [60.0, 40.0, 8.0] mm
```

The world envelope follows the 100 mm move of the last placed item; the
authored local size of the source geometry does not change. The e2e asserts
both, and also that reversing nothing else moves the numbers.

---

## 4. Failing control

`tests/test_finite_placements.py::test_control_local_only_aggregation_would_underreport_110mm`
reproduces F05 against the real `_build_mesh` / `_expand_items`: merging each
mesh's **local** `mesh.bounds` yields `[10, 10, 10]` and asserts it is *not*
`[110, 10, 10]`. It passes on the repaired code and would fail if the report
regressed to local-bounds aggregation.

A second control is the pre-fix service itself: on base `1f637b3bc` the same
two-cube request returns `[10, 10, 10]` and a NaN placement returns HTTP 500
(section 2). Both are recorded as the "before" column.

---

## 5. Resource costs

- `.venv` (PyPI only): ≈ 380 MiB, install ≈ 25 s, `pytest tests/` 2.2 s.
- `new ui` `npm ci` with `PUPPETEER_SKIP_DOWNLOAD=1`: 264 packages, ≈ 8 s;
  the single spec 9–13 s.
- `webui` `npm ci --ignore-scripts`: 109 packages, ≈ 3 s; `vite build` 4.5 s.
- Chromium: `@sparticuz/chromium@123` + brotli-extracted `al2023.tar.br` NSS
  libs (outside the repo, `/tmp`).
- No model or dataset downloads. Disk after setup ≈ 13 GiB free.
