# 11.007 · Replay finite placements and world bounds — handoff

**Owner** Assembly bounds reviewer (repository agent)
**Scope** `docs/reports/11.007/` only — report-only job. No product, test, fixture, registry or shared file was edited.
**Base / tested** `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (branch `arena/84297932-szm-forge`)
**Kernel under test** `manifold` (mesh fallback; `cadquery` unavailable — `STEP_CAPABLE=false`; no B-Rep/STEP claim)
**Status** `ready` — all checks below ran and passed against the base revision.

## What was verified

| Brief requirement | Result |
|---|---|
| Two 10 mm boxes 100 mm apart span 110 mm | `size_mm = [110.0, 10.0, 10.0]`, `min [-5,-5,-5]`, `max [105,5,5]`; identical for reversed insertion order; `assembly-bounds` route matches the report |
| Local and world bounds distinct after transform | Per-item `local_size_mm = [10,10,10]`; `cube-b` world box `95..105`; frame `assembly_world` |
| Quarter-turn dimensions | 20×10×5 block: `rz=90` → `[10,20,5]`, `ry=90` → `[5,10,20]`, `rx=90` → `[20,5,10]`; local size stays `[20,10,5]`; volume 1000 mm³ preserved |
| Nonfinite rejection | `x = NaN`, `Infinity`, `-Infinity`, `1e999` → **HTTP 422** with explicit `placement x must be a finite millimetre value` on both `/cad/assembly-report` and `/cad/assembly-bounds` |
| Finite inputs that overflow during transform | 1e308 mm box at `x = 1.5e308` → **HTTP 422** `transformed coordinate overflowed to a non-finite millimetre value` |
| Invalid placement does not write stale or corrupt state | Rejected `POST /cad/documents` writes no file; rejected `PUT` (NaN or negative length) leaves the stored document bytes byte-identical (`sha256` unchanged), revision remains 1; stale `expected_revision` → 409 |
| Save/reopen and independent bounds | Saved edit to `x = 40` → rev 2; a **second OS process** reopens the document and its `/cad/assembly-report` bounds `[50,10,10]` equal an independent plain-Python 8-corner envelope computed from the stored JSON alone |
| Failing control | Aggregating *local* mesh bounds only (the pre-fix F05 path) reports `[10,10,10]`, not `[110,10,10]` |

All 49 replay checks passed (see `evidence.json`), plus the repository's own
`tests/test_finite_placements.py` (20 passed) and the C++ header test.

## Commands and observed output

Run from the product root. The replay script uses a temporary document
directory (`tempfile.mkdtemp`); no user CAD document is touched.

```sh
# 1. Full replay (49 checks, incl. second-process reopen)
python3 -B docs/reports/11.007/replay.py --json docs/reports/11.007/evidence.json
#    -> 49/49 checks passed

# 2. Repository unit/contract suite for F22
python3 -B -m pytest -q tests/test_finite_placements.py
#    -> 20 passed

# 3. Native assembly header parity (g++ 12.2, C++20)
g++ -std=c++20 -I src tests/test_assembly_world_bounds.cpp -o /tmp/worldbounds_test && /tmp/worldbounds_test
#    -> [018] all world-frame bounds checks passed

# 4. Existing browser spec (dashboard channel)
(cd "new ui" && node_modules/.bin/playwright test tests/e2e/world-bounds.spec.ts --project chromium)
#    -> 3 skipped (SZM_DASHBOARD_URL not set; no Chromium binary in this sandbox)

# 5. Browser-component live probe against a running service
SZM_CAD_SERVICE_URL=http://127.0.0.1:8010 (cd "new ui" && node_modules/.bin/vitest run \
  --pool=forks --maxWorkers=1 --no-file-parallelism src/store/ProjectContext.inspection.test.tsx)
#    -> 13 passed (12 without the live URL + 1 live probe skipped)
```

`evidence.json` carries the full request/response trace for every call
(`trace`, 24 entries) and full bodies for the headline cases (`key_trace`, 8
entries). `live-http-trace.json` is a real unauthenticated HTTP replay against a
`uvicorn cad_service.main:app` process on `127.0.0.1:8010` (loopback), showing
the same numbers and the same 422 bodies over the wire.

## Independent acceptance checks

1. **Separate reviewer repeats the analytical bounds.** Every measured envelope
   in `replay.py` is compared against `ref_aabb` — a plain-Python 8-corner
   rotation written inside the report folder with no `cad_service` imports. A
   fresh reviewer can run `python3 -B docs/reports/11.007/replay.py` on a clean
   clone of the base revision and compare the printed `observed`/`expected`
   rows to the table above. No value is read back from the service to build its
   own expectation.
2. **Invalid placement does not write stale or corrupt project state.** Checked
   by hashing the document JSON on disk before and after a rejected `PUT`
   (`sha256` identical), confirming no file appears after a rejected
   `POST /cad/documents`, and reopening the document in a **second Python
   process** to confirm revision and bounds are intact.

## Reuse and source notes

Pinned implements inspected for design only (no code copied):

| Source → revision → file → symbol | Terms | Reuse decision |
|---|---|---|
| `microsoft/playwright` @ `bc164873ac80976fdef1f27fa9ca05a376ab712b` — `packages/playwright-core/src/client/page.ts` → `Page.locator` (git blob `a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01`) | Apache-2.0 | Read for the browser-side `getByTestId('assembly-world-bounds')` selectors used by the existing 10.006 e2e spec; not copied into Forge. |
| `microsoft/playwright` @ `bc164873…` — `packages/playwright-core/src/client/tracing.ts` → `Tracing.start` (git blob `f4152f85eacf68f6f983959e10ed1553f24a55e0`) | Apache-2.0 | Read to confirm trace capture semantics; the replay uses plain request/response JSON, not Playwright traces. |

The existing `scripts/verify_assembly_bounds_018.py` independent check was also
reused as a pattern for the plain-Python reference; the replay script here is a
fresh implementation of that idea scoped to the 11.007 brief.

## Known limits

- The exact B-Rep/OpenCascade kernel (`cadquery`) is not installed in this
  sandbox, so every number is from the `manifold3d`+`trimesh` mesh fallback.
  B-Rep/STEP bounds are not claimed here.
- The browser e2e spec `new ui/tests/e2e/world-bounds.spec.ts` skipped because
  `SZM_DASHBOARD_URL` is unset and no Chromium binary is available in this
  environment (`@sparticuz/chromium` downloaded but cannot start — missing
  system `libnss3`/`libnspr4`). The browser *component* path was exercised via
  the live vitest probe (13 passed) instead.
- The checked-in dashboard bundle `webui/dist/index.html` at the base revision
  predates the `assembly-world-bounds` marker in `webui/src/components/CadWorkbench.tsx`
  (a fresh `vite build` of the same source contains the marker; the committed
  bundle does not). That is a stale-bundle observation, not a bounds-logic
  defect; recorded here for the integrator.
- The plan reports `product_sha = null` / `approved_product_sha = 999b7a9…`
  with a `PREVIEW ONLY` note because 10B.001 has no published handoff. This
  replay ran on the assigned base revision `6515c4fb…` exactly as the branch
  was issued; a later issued product SHA should be preferred if the dispatcher
  provides one.

## Next owner

Integrator for `11B.001` once all Set 11 workers have returned. This report is
a submission, not an acceptance; an independent reviewer must repeat the
replay on the combined product.
