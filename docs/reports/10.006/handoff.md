# 10.006 handoff — reject non-finite placements and verify installed world bounds

**Job:** 10.006 · Geometry API reviewer · Set 10
**Date:** 2026-12-18 (UTC)
**Dispatch:** `python3 -B scripts/plan.py --prompt 10.006` (no `--base`; see *Base*)
**Plan inputs verified on the working commit:** `agent_plans/sets/4/4.001.md`,
`agent_plans/sets/6/6.002.md` present; `docs/engineering/reviews/SET_7.md` and
`docs/engineering/DEFECTS.md` (F05, F22) read.
**Approved product pin referenced by the plan (unmodified):**
`86967f4b900bfefca1635a841a4810d6dd13e23f`.
**Working branch:** `arena/9ef52284-szm-forge` — the session branch. No other
branch was created, switched or pushed.
**Reviewer:** not assigned. A reviewer other than the author must replay the
commands below on the combined SHA. This handoff does not self-approve and does
not touch `agent_plans/record.json` or any acceptance record.

## Status: F22 closed on this branch

The defect was **not** solved by the first return: the two `cad_service` modules
were delivered but `cad_service/main.py` was not wired, so the live service still
returned the local-bounds envelope and **HTTP 500** on a non-finite placement.
On the owner's instruction ("check it, if not solved then solve it") the two
out-of-scope registrations were **applied on this branch** and the bundle was
rebuilt. The installed product now meets F22's close condition:

| F22 close condition | State on this branch |
|---|---|
| non-finite placement refused with **HTTP 422 before serialization** | ✅ live, both routes |
| installed workbench displays the service's **world bounds** for translated instances | ✅ rebuilt `webui/dist` |
| **110 mm** envelope in either insertion order | ✅ forward and reversed |
| rotated witness interchange | ✅ world `[10,20,5]` vs local `[20,10,5]` |
| local vs world values labelled | ✅ service JSON + dashboard line |

Browser proof: **4 passed, 0 skipped**. Service proof: **19 passed** new +
**31 passed** full `tests/`.

## Base

| | |
|---|---|
| Branch base / `origin/main` | `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` |
| Plan default `product_sha` | `999b7a9db195b078de492828cf5419fbb72f895f` (Set 2 combined, `record.json` `closed["2"].sha`) |

**Delta, reported before proceeding (plan rule: "If the plan or review head
changes, report the delta before proceeding").** The plan's default
`product_sha` `999b7a9db` is the **Set 2** combined handoff. It is not an
ancestor of `origin/main` and it **predates Set 9**: it contains
`cad_service/bounds.py` + `cad_service/assembly_report.py` (191 / 245 lines, the
pre-F22 versions with no placement validation) and a `main.py` that already
registers both routes, but it has no `/cad/drawing/export` and no
`new ui/src/offline/dxfImport.ts`. The Set 9 handoff is `9.001` at
`5b1f7992c0324054ddebbedf292a5506ab6217ec` (submission
`e8295b09536359d1bafb0557c05da4d0f2a19005`), which has the drawing work but
**not** the two `cad_service` modules. Neither tree is a superset, so the plan's
own warning applies: *"Check that this default commit contains the actual Set 9
drawing and combined product. If it predates them, obtain the handoff and
reissue this brief with `--base` before editing."*

No combined Set 9 + Sets 2–5 commit exists on `origin`. This is reported by
another agent as issue **#91** ("10.003 blocked: owner-reviewed Set 9 combined
handoff not available on main"). PR #84 `arena/12d05e70-szm-forge` head
`6c89ea7b` is the open "Sets 2–5 combined candidate"; PR #87
`arena/3d4ec5e2-szm-forge` head `5b1f7992` is the open 9.001 candidate. Because
this session is pinned to branch `arena/9ef52284-szm-forge` at `1f637b3bc`, the
work is delivered **on that base**. See
[Integration steps](#exact-integration-steps) for the reconciliation the owner
must perform.

## Scope

Declared scope (all four delivered):

- `cad_service/bounds.py` **(new)** — the world-frame transform authority and the
  finite-placement contract. `WORLD_FRAME` (`assembly_world`, mm, deg,
  `world = T(x,y,z) @ Rz(rz) @ Ry(ry) @ Rx(rx) @ local`), `MM_DECIMALS = 4`,
  `NonFinitePlacementError`, `validate_placement`, `placement_matrix`,
  `transform_points`, `box_corners`, `aabb_of_points`,
  `aabb_of_transformed_points`, `aabb_of_transformed_box`, `merge_boxes`,
  `round_mm`, `envelope`, `pattern_placements`.
- `cad_service/assembly_report.py` **(new)** — `measure_occurrences` (one mesh
  build per occurrence; local bounds *untransformed* + world bounds from the
  transformed vertices; `SZM_CAD_BOUNDS_MAX_VERTICES` budget, default 2,000,000),
  `build_assembly_bounds`, `build_assembly_report` (mass / COM / BOM from the
  same measurement), and the HTTP boundaries `assembly_report_response` /
  `assembly_bounds_response` that map `NonFinitePlacementError` → 422.
- `tests/test_finite_placements.py` **(new)** — 19 tests.
- `new ui/tests/e2e/world-bounds.spec.ts` **(new)** — 4 browser tests.

Applied on this branch to actually close F22 (out of the declared scope; both
were first returned as `git apply --check`-clean patches):

- `cad_service/main.py` — imports, `_validated_item_placement`,
  `AssemblyBoundsRequest`, `POST /cad/assembly-bounds`, and `/cad/assembly-report`
  delegated to `assembly_report_response` (was
  [`proposed_main_py.patch`](./proposed_main_py.patch)).
- `webui/src/components/CadWorkbench.tsx` + rebuilt `webui/dist/index.html` —
  `BomResult.system.bounds` / `BomResult.items`, a labelled
  `world bounds […] mm · assembly_world` line beside
  `local item size […] mm`, and a "move items · x (mm)" placement control (was
  [`proposed_cad_workbench.patch`](./proposed_cad_workbench.patch)).

Both patches are retained in this directory for review; on this branch they are
**applied**, not proposed.

## Reproduction

```sh
cd /home/user/szm_forge
.venv/bin/python -B -m pytest -q tests/test_finite_placements.py
(cd "new ui" && node_modules/.bin/playwright test tests/e2e/world-bounds.spec.ts --project chromium)
```

The browser replay needs a CAD service and the dashboard backend; the spec starts
both itself when they are not already listening (`.venv/bin/python -m uvicorn
cad_service.main:app --port 8010` and `node webui/backend/server.js`), and skips
with the exact reason when it cannot.

## Test counts (including skips)

| Command | Result |
|---|---|
| `.venv/bin/python -B -m pytest -q tests/test_finite_placements.py` | **19 passed**, 5 warnings |
| `.venv/bin/python -B -m pytest -q tests/test_finite_placements.py tests/test_cad_service_contract.py` | **27 passed** |
| `.venv/bin/python -B -m pytest -q tests/` | **31 passed** |
| Playwright, base `1f637b3bc` with the modules present but **not registered** | **1 passed, 3 skipped**, 0 failed |
| Playwright, **this branch** (registration + rebuilt bundle applied) | **4 passed, 0 skipped**, 0 failed |

The 5 warnings are numpy `RuntimeWarning: overflow/invalid value encountered in
multiply` from the deliberate `1e308` fixture; the request is still refused with
422 and `transform_points` wraps the arithmetic in `np.errstate`.

The 3 skips on the unregistered base are the *designed* detection, not a gap —
the spec reads the installed service and the installed bundle and names what it
found:

```
1: installed CAD service is the pre-F22 build; register cad_service/assembly_report.py
   (docs/reports/10.006/proposed_main_py.patch): /cad/assembly-report returned
   system={"center_of_mass_mm":[50,0,0],"bbox_min_mm":[-5,-5,-5],"bbox_max_mm":[5,5,5],
   "bbox_size_mm":[10,10,10]} instead of a world-frame bounds envelope
2: installed CAD service is the pre-F22 build; ... a non-finite placement returned HTTP 500
3: old bundled dashboard detected: the assembly report has no world-bounds marker;
   register the CadWorkbench world-bounds display (docs/reports/10.006/proposed_cad_workbench.patch)
```

Full raw output: [`evidence.md`](./evidence.md).

## Before / after evidence

### Service — `POST /cad/assembly-report`

| Quantity | Before (`1f637b3bc`, unregistered) | After (this branch) |
|---|---|---|
| two 10 mm cubes at x = 0 / 100, `system.bbox_size_mm` | `[10, 10, 10]` (F05 trap) | `[110, 10, 10]` |
| same, reversed insertion order | `[10, 10, 10]` | `[110, 10, 10]` (identical) |
| `system.bounds` (world) | *absent* | `min [-5,-5,-5]`, `max [105,5,5]`, `size [110,10,10]`, `center [50,0,0]`, `diagonal 110.9054` |
| item local vs world | `bbox_size_mm [10,10,10]` only | `local_size_mm [10,10,10]` **and** `world_bounds min [95,-5,-5] max [105,5,5]` |
| 20 × 10 × 5 block, `rz = 90` | `[20, 10, 5]` (rotation ignored) | world `[10, 20, 5]`, local `[20, 10, 5]`, volume `1000.0` |
| `{"x": NaN}` | **HTTP 500** `Internal Server Error` | **HTTP 422** `item 0 (cube-a): placement x must be a finite millimetre value, got nan` |
| `{"x": 1e999}` (valid JSON, decodes to `inf`) | unhandled | **HTTP 422** `... got inf` |
| 1e308 mm box at `x = 1.5e308` (finite inputs, overflow in transform) | unhandled | **HTTP 422** `item 0 (big): transformed coordinate overflowed to a non-finite millimetre value` |
| `POST /cad/assembly-bounds` | **HTTP 404** | **HTTP 200**, `assembly_world`, `transformed_vertices`, same envelope |
| `/cad/assembly-bounds` with NaN | route absent | **HTTP 422**, same detail |
| linear pattern `count 3, dx 50` | local-only | world min-x `[-5, 45, 95]`, envelope `[110, 10, 10]` |

Live capture on this branch (port 8010):

```
two cubes  -> frame assembly_world
             system {"min_mm":[-5,-5,-5],"max_mm":[105,5,5],"size_mm":[110,10,10],
                     "center_mm":[50,0,0],"diagonal_mm":110.9054}
             legacy bbox_size_mm [110,10,10]
             item 1 local [10,10,10] world {"min_mm":[95,-5,-5],"max_mm":[105,5,5],"size_mm":[10,10,10]}
reversed   -> identical envelope
quarter    -> world [10,20,5] local [20,10,5] vol 1000.0
NaN        -> HTTP 422 item 0 (cube-a): placement x must be a finite millimetre value, got nan
1e999      -> HTTP 422 item 0 (cube-a): placement x must be a finite millimetre value, got inf
1e308 box  -> HTTP 422 item 0 (big): transformed coordinate overflowed to a non-finite millimetre value
```

### Installed dashboard (real browser, real bundle)

Before — the committed `webui/dist/index.html` at `1f637b3bc` (5,581,049 B) has
**no** assembly bounds line (`grep -c "world bounds"` = 0); the report panel shows
the BOM table and `COM [0.0, 0.0, -5.3] mm` only.

After — this branch, `webui/dist/index.html` rebuilt (5,583,187 B), M10 bolted
joint preset, *BOM & mass*, then move the last placed item +100 mm:

```
world before: world bounds [60.0, 40.0, 46.4] mm · assembly_world
local before: local item size [60.0, 40.0, 8.0] mm
move inputs: 4; last item x: 0
world after:  world bounds [138.0, 40.0, 46.4] mm · assembly_world
local after:  local item size [60.0, 40.0, 8.0] mm
```

The world envelope follows the move; the authored local size does not. The spec
asserts both.

### Independent reference

`cad_service/bounds.box_corners` + `aabb_of_transformed_box` are the analytic
8-corner oracle for `world = T @ Rz @ Ry @ Rx @ local`, matching the 1.021
verifier's pure-Python reference. `test_analytic_box_reference_matches_the_eight_corner_transform`
checks a quarter turn of a 20 × 10 × 5 block at the origin → `[10, 20, 5]`.

### Failing control

`test_control_local_only_aggregation_would_underreport_110mm` reproduces F05
against the real `_build_mesh` / `_expand_items`: merging each mesh's **local**
`mesh.bounds` gives `[10, 10, 10]` and asserts it is not `[110, 10, 10]`. The
unregistered base is the second control (section above).

### No-write check

`test_rejected_request_writes_no_document_and_composes_nothing` patches
`cad_service.assembly_report.build_assembly_report` and `main.DOCUMENT_STORE` and
asserts neither is touched on the 422 path.

## Skill action

- **szm-feature-reconstruction** — read from the control checkout
  (`1f637b3bc`). Reproduced the closest working path first: `POST
  /cad/assembly-report` on the base returns the local-bounds envelope and HTTP
  500 on NaN (section *Before*). Traced command → handler → store:
  `CadWorkbench.runAsmBom` → `/api/cad/assembly-report` → `webui/backend`
  proxy → `cad_service.main.assembly_report` → `_expand_items` /
  `_item_placement` / `_build_mesh`. Compared the cited older work with that
  tree before porting: `handoff/1.021/bounds.py` @ `f8a694ae` (8-corner oracle,
  F05 trap control), `cad_service/bounds.py` + `assembly_report.py` @
  `999b7a9db` and @ PR #84 head `6c89ea7b` (both the pre-repair 191/245-line
  versions, already wired in `main.py` at `999b7a9db`). Preserved the smallest
  red case (`test_two_translated_cubes_span_110mm_in_the_world_frame` and the
  NaN 422 case) and replayed it after the repair.
- **Second pass (owner instruction).** Re-checked the installed product: the
  modules were present but unregistered, so the defect was still live. Applied
  the two registrations, rebuilt the bundle, and re-ran the whole proof. First
  diverging value after the repair: none — `system.bounds.size_mm` is `[110,10,10]`
  and the NaN request is 422.
- **debug-issue** — the code-review-graph MCP tools are not available in this
  session; per the skill's fallback, callers were traced with
  `git grep -n -F '<symbol>'` (e.g. `git grep -n 'assembly-report' -- cad_service
  webui/src webui/backend new ui/src`). First diverging value: `system.bbox_size_mm
  [10,10,10]` instead of `[110,10,10]`, and HTTP 500 instead of 422.
- Graph absence is a tooling limit, not a completion claim; every reuse point
  below was verified by reading the file at the stated revision.

## Reuse — pinned sources inspected, decision, terms

| Source at pinned revision | Blob inspected | Terms | Decision |
|---|---|---|---|
| Three.js [`Box3.expandByObject`](https://github.com/Enigmaticzain/szm_forge/blob/86967f4b900bfefca1635a841a4810d6dd13e23f/codes/three.js-dev/src/math/Box3.js#L298) | `a5fba35e5898b042ad6027b3283c3aa690bf430c` — **re-verified with `git hash-object` on this checkout** | MIT | **Behavioural reference only, no code copied.** The precise path expands from *transformed vertices*, never from the untransformed local box — exactly the F05 trap. `aabb_of_transformed_points` implements that discipline in this repo's own NumPy. |
| Three.js [`Object3D.updateWorldMatrix`](https://github.com/Enigmaticzain/szm_forge/blob/86967f4b900bfefca1635a841a4810d6dd13e23f/codes/three.js-dev/src/core/Object3D.js#L1212) | `6499505ac5e579540ed9f814ccaba75851b0fb4a` — **re-verified** | MIT | **Behavioural reference only.** `world = parent world @ local` with the local matrix composed translate ∘ Rz ∘ Ry ∘ Rx, matching the convention `cad_service/main.py::_item_placement` already used for COM and clash. `placement_matrix` is this repository's own implementation; NumPy is the only dependency. |
| `handoff/1.021/bounds.py` @ `f8a694aed1f47b10a6e0c3a9b30d33b3b16cdbbb` | fetched, 8-corner oracle + F05 harness | repo license | **Compared, not copied.** Confirms the reference transform order and the failure controls (local-bounds trap, wrong Euler order, wrong T/R order). |
| `cad_service/bounds.py`, `cad_service/assembly_report.py` @ `999b7a9db` and @ PR #84 head `6c89ea7b` | `git show <sha>:…` (191 / 245 lines) | repo license | **Ported and repaired.** Same `WORLD_FRAME`, `MM_DECIMALS`, `placement_matrix`, `transform_points`, `box_corners`, `aabb_of_*`, `merge_boxes`, `round_mm`, `envelope`, `pattern_placements`. **Rejected:** their lack of any placement validation — a NaN/inf placement flows into `model_dump` and the report (the reported HTTP 500). Added `NonFinitePlacementError`, `validate_placement`, post-composition and post-transform finiteness checks, and the 422 HTTP boundary. |

Licensing decision: no third-party code is vendored, linked or adapted. The two
Three.js files are MIT and were read as a behavioural spec only; the arithmetic
is this repository's own. NumPy/trimesh/manifold3d remain the existing service
dependencies with their current notices.

## Remaining defects / open limits

1. **Base still predates Set 9 (issue #91).** `origin/main` is `1f637b3bc`; no
   owner-reviewed combined Set 9 handoff exists. This branch is therefore a
   candidate on an older base and must be reconciled with PR #84 (Sets 2–5
   combined, which carries the same two `cad_service` paths in their pre-repair
   form) and PR #87 (9.001). Not fixable by this job.
2. **Parallel ownership of `cad_service/main.py` and
   `webui/src/components/CadWorkbench.tsx`.** PR #88 (10.001, "shared CAD
   integration", +939/-49 on `main.py`, +154/-12 on `CadWorkbench.tsx`) and PR
   #87 (+50 on `CadWorkbench.tsx`) touch the same files. This branch's
   registration is a precise, additive diff; the integrator must merge, not
   duplicate. F22 is assigned to both 10.001 and 10.006, so 10.001 must not
   re-introduce a local-bounds aggregation.
3. **Exact kernel unavailable here** (`STEP_CAPABLE=False`, no `libGL.so.1`): all
   evidence is on the mesh fallback path, the same condition as
   `tests/test_cad_service_contract.py`. No B-Rep/STEP claim is made.
4. **Adjacent defect F06 (BOM depends on insertion order)** is untouched: the
   grouped BOM still keys on `it.spec.model_dump_json()` and multiplies the first
   rounded unit mass by quantity. It has its own receiving job.
5. **`/cad/assembly-clash` still uses the unvalidated `_item_placement`.** A NaN
   placement there is caught by the route's own `except Exception` → 422, but the
   message is generic. Flagged for 10.001.
6. **Reviewer/acceptance:** a second reviewer must replay both commands on the
   combined SHA. Acceptance is recorded only by the release owner
   (`scripts/plan.py --accept`), never by this handoff.

## Exact integration steps

1. **Owner:** publish the combined Set 9 handoff SHA (issue #91). Until then,
   Set 10 branches are candidates on `1f637b3bc`.
2. **Integrator:** merge this branch's `cad_service/bounds.py` and
   `cad_service/assembly_report.py` with PR #84's copies — take **this** version
   (the pre-repair 191/245-line files must not survive). Then merge the
   `main.py` registration; if PR #88's `main.py` has already grown its own
   assembly report, keep exactly one world-frame implementation and delete the
   other.
3. **Integrator:** merge the `CadWorkbench.tsx` change with PR #88 / PR #87 and
   rebuild `webui/dist/index.html` (`cd webui && npm ci --ignore-scripts && npm run
   build`); the bundle is tracked, so it must be committed.
4. **Replay on the combined SHA:**
   ```sh
   .venv/bin/python -B -m pytest -q tests/test_finite_placements.py   # 19 passed
   (cd "new ui" && node_modules/.bin/playwright test tests/e2e/world-bounds.spec.ts --project chromium)  # 4 passed, 0 skipped
   ```
   and the live checks:
   ```sh
   .venv/bin/python -m uvicorn cad_service.main:app --port 8010 &
   curl -s localhost:8010/cad/assembly-report -H 'content-type: application/json' \
     -d '{"spec":{"kind":"assembly","items":[{"label":"cube-a","x":0,"spec":{"kind":"box","length":10,"width":10,"height":10}},{"label":"cube-b","x":100,"spec":{"kind":"box","length":10,"width":10,"height":10}}]}}'
   # -> system.bounds.size_mm [110, 10, 10]
   curl -s -o /dev/null -w '%{http_code}\n' localhost:8010/cad/assembly-report \
     -H 'content-type: application/json' \
     -d '{"spec":{"kind":"assembly","items":[{"label":"cube-a","x":1e999,"spec":{"kind":"box","length":10,"width":10,"height":10}}]}}'
   # -> 422
   curl -s localhost:8010/cad/assembly-bounds -H 'content-type: application/json' \
     -d '{"spec":{"kind":"assembly","items":[{"label":"cube-a","x":0,"spec":{"kind":"box","length":10,"width":10,"height":10}}]}}'
   # -> 200, system.bounds.size_mm [10, 10, 10]
   ```

   (`AssemblySpec.items` is `min_length=1`, so an empty `items` list is a
   pre-existing 422 from request-model validation, not from this change.)
5. **Record** the combined result in `docs/reports/10.006/` and let the release
   owner accept.
