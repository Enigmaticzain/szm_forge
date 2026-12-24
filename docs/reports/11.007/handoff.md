# 11.007 · Replay finite placements and world bounds — handoff

**Owner** Assembly bounds reviewer (repository agent)
**Scope** `docs/reports/11.007/` only — report-only job. No product, test, fixture, registry or shared file was edited.
**Base / tested** `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (branch `arena/84297932-szm-forge`)
**Kernel under test** `manifold` (mesh fallback; `cadquery` unavailable — `STEP_CAPABLE=false`; no B-Rep/STEP claim)
**Status** `blocked` — all owner-run checks below passed against the base revision; blocked only on `[C2]` independent reviewer repeat (the owner must not self-approve). Aligned to main's criteria policy (PR #145, `d460619d3`) on 2026-12-21.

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

# 4. Existing browser spec (dashboard channel, live local dashboard + CAD service)
SZM_DASHBOARD_URL=http://127.0.0.1:8000 SZM_CAD_SERVICE_URL=http://127.0.0.1:8010 \
  (cd "new ui" && node_modules/.bin/playwright test tests/e2e/world-bounds.spec.ts --project chromium --reporter=list)
#    -> 1 passed (request-only case: rz=90 -> world [10,30,5], local [30,10,5]; x=1e999 -> 422 on both routes)
#       2 page-driven cases fail at browserType.launch (no Chromium executable; CDN unreachable; no libnss3)
#       With SZM_DASHBOARD_URL unset: 3 skipped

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

## Criteria map (returns.py criteria 11.007)

| Criterion | Owner evidence | Result |
|---|---|---|
| `[C1]` Nonfinite placement returns explicit rejection; two boxes 100 mm apart span 110 mm. | replay.py 49/49, live uvicorn wire trace, node proxy | pass |
| `[C2]` A separate reviewer repeats the analytical bounds. | not run — needs distinct reviewer identity (no self-approval) | not-run |
| `[C3]` Invalid placement does not write stale or corrupt project state. | rejected create/PUT leave no file / identical sha256; rev stays 1; stale rev 409; second-process reopen rev 2 `[50,10,10]` | pass |
| `[negative]` Reject a deliberately invalid case and retain the last good state or result | NaN/Inf/1e999/overflow/-5 length -> 422; stale -> 409; last good state retained; failing control local-only = `[10,10,10]` | pass |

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
- The browser e2e spec `new ui/tests/e2e/world-bounds.spec.ts`: with a live
  local dashboard (`webui/backend/server.js` on `:8000`, proxying the CAD
  service on `:8010`) the request-only case **passed** (`rz=90` 30x10x5 box ->
  local `[30,10,5]`, world `[10,30,5]`; raw `x=1e999` -> 422 on both routes).
  The two page-driven cases fail at `browserType.launch`: the
  `chromium_headless_shell-1234` executable is absent, `cdn.playwright.dev` and
  `storage.googleapis.com` are unreachable from this sandbox, and there is no
  system `libnss3`/`libnspr4`. With `SZM_DASHBOARD_URL` unset all 3 skip. The
  spec was not modified (report-only). The browser *component* path was
  exercised via the live vitest probe (13 passed) instead.
- The checked-in dashboard bundle `webui/dist/index.html` at the base revision
  predates the `assembly-world-bounds` marker in `webui/src/components/CadWorkbench.tsx`
  (a fresh `vite build` of the same source contains the marker; the committed
  bundle does not). That is a stale-bundle observation, not a bounds-logic
  defect; recorded here for the integrator.
- `plan.py --context 11.007` on main `d460619d3` issues `product_sha =
  6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (the base used here);
  `approved_product_sha = 999b7a9db195b078de492828cf5419fbb72f895f` remains
  upstream-only. Product trees are unchanged between `6515c4fb1` and current
  main `d460619d3` (`git diff` over `cad_service src webui "new ui" tests` is
  empty), so the measurements carry over to main unchanged.

## Next owner

Independent reviewer (distinct from the Assembly bounds reviewer) for `[C2]`
on this PR head, then the delegated integrator:
`python3 -B "$CONTROL/scripts/finish.py" 136 --integrate REVIEWED_HEAD --watch`
(shared login: add `--replay /absolute/path/review.json` from the independent
reviewer). This report is a submission, not an acceptance; the owner keeps
PR #136 through review and never self-approves or merges.
