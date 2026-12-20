# 11.011 — Replay mesh fallback and exact reader selection

**Plan:** `agent_plans/sets/11/11.011.md` (CAD fallback reviewer) · **Inputs:** 10.011 (PR #97, open)
**Date:** 2026-12-20 (UTC) · **Branch:** `arena/4156d4ef-szm-forge`
**Base / replayed revision:** `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (current `main`)
**Status:** report-only checkpoint — **blocked** for the issued-product verdict (see Blocker). This is a
baseline replay on the control checkout, not an acceptance. No product file, test, fixture or registry
was edited; only `docs/reports/11.011/**` is added.

## Blocker (why this return is `blocked`)

`python3 -B scripts/plan.py --context 11.011` reports `product_sha: null`,
`approved_product_sha: 999b7a9db195b078de492828cf5419fbb72f895f`, note **PREVIEW ONLY** — finish batch 10B
or supply the owner's working SHA with `--base` before editing. `--prompt 11.011` states "No working
commit issued. Read this brief for preparation only." `scripts/returns.py board 11 --github` reports
**0 published handoffs; next = 10B**, and no merged return for 11.011. The approved-product candidate
`999b7a9db…` is not an object in this checkout (`git cat-file -t` → fatal), so it cannot be replayed
either. Per the sibling decision on 11.004, that SHA is not substituted for an issued product.

The brief is report-only and its replay protocol targets service-level behavior that exists on the
control checkout, so the full matrix below was executed there as **preparatory baseline evidence** with
a reusable harness. It must be re-run unchanged on the issued product SHA before this ID can go `ready`.

## Environment

| Item | Observed |
|---|---|
| Host | Linux 6.1.158+ x86_64, glibc 2.36, sandbox container |
| Python (system) | CPython 3.11.2 — `cad_service/requirements.txt` qualifies **3.12.x** (deviation, recorded) |
| Exact config | `.venv-cad`: cadquery 2.8.0, cadquery-ocp 7.9.3.1.1, fastapi 0.165.2, uvicorn 0.55.0, trimesh 5.2.2, manifold3d 3.5.5, numpy 2.4.6, shapely 2.2.0, mapbox-earcut 2.1.0, pytest 9.2.0, httpx 0.27.2 — installed from `cad_service/requirements.txt` |
| Exact native lib | No system `libGL.so.1` (ldconfig: 0 matches). `.glstub/libGL.so.1` built by `scripts/build_libgl_stub.sh` — 119 no-op symbols harvested from `libTKOpenGl-b84f115f.so.7.9.3` (headless paths only, per script limits) |
| Mesh config | `.venv`: `requirements-mesh.txt` (identical pins minus CadQuery/OCP) + pytest + httpx + **scipy 1.17.1** — `requirements-mesh-test.txt` pins scipy==1.18.1 which requires Python ≥3.12, so the closest 3.11-compatible release was substituted (environment deviation, not a product change). `import cadquery` → `ModuleNotFoundError` (verified) |
| Ports | 18010 exact service · 18011 mesh service · 18012 absent-service probe · 8010 product-fixed port (occupied + gates) |
| Network | pypi.org / files.pythonhosted.org reachable (pip). Playwright/Chromium download hosts are not reachable in this sandbox and `new ui/node_modules` is absent → no browser UI replay (see Remaining) |
| Leftovers | No replay processes or listeners left behind after runs |
| Evidence hygiene | Absolute workspace prefixes in three logs normalized to `<repo-root>`; no secrets, tokens or private data present (grepped) |

## Replay matrix and output (all 18 cases, `failures=0`)

Command: `bash docs/reports/11.011/replay.sh` → exit **0**. Evidence: `evidence/summary.txt` plus one
log per case. Protocol step numbers map to the brief's Replay protocol.

| # | Case | Expected | Observed | Verdict |
|---|---|---|---|---|
| E1 | Exact config capability probe (`.venv-cad` + stub) | exit 0; `exact_brep=true`, `step_round_trip=true`, backend `opencascade`, representation `exact_brep` | exit 0; all four values as expected (`E1-capability-exact.json`) | PASS |
| E2 | Exact service `/cad/health` | 200, `kernel=opencascade`, `step_capable=true`, `representation=exact_brep` | 200 and all three fields exact (`E2-health-exact.body`) | PASS |
| E3a | Exact STEP export, 10 mm box | 200 + `ISO-10303-21` bytes | 200, 15,426 bytes, header verified, saved as `E3-box10-exact.step` (OCCT 7.9 writer) | PASS |
| E3b | Exact mass properties | `exact=true`, `measurement_method=OpenCascade_GProp`, `geometry_representation=exact_brep` | all three as expected | PASS |
| E4 | Exact runtime STL label | header `x-szm-geometry-representation=tessellated_from_exact_brep`, `x-szm-kernel=opencascade` | both headers exact (`E4-stl-export-exact.headers`) | PASS |
| **X1** | **Missing-kernel control** — pinned exact venv *without* libGL | `import cadquery` fails on `libGL.so.1`; capability probe exit **2**, `exact_brep=false`, backend `manifold` | `ImportError: libGL.so.1: cannot open shared object file`; exit 2; backend manifold | PASS |
| M1 | Mesh config capability probe (no CadQuery installed) | exit **2**; `exact_brep=false`, backend `manifold`, representation `triangulated_solid`, `mesh_fallback=true` | exit 2; all four as expected; `import_error: ModuleNotFoundError: No module named 'cadquery'` | PASS |
| M2 | Mesh service `/cad/health` | 200, `kernel=manifold`, `step_capable=false`, `representation=triangulated_solid` | 200 and all three fields exact | PASS |
| **M3** | **Mesh STEP export** | **501** `code=exact_kernel_unavailable`, `step_capable=false` | 501, code and flag exact, full capability envelope in body | PASS |
| M4 | Mesh mass properties | `exact=false`, `measurement_method=mesh_integration`, `geometry_representation=triangulated_solid` | all three as expected — fallback visible, never labelled exact | PASS |
| M5 | Mesh runtime STL label | `triangulated_solid_fallback` + `x-szm-kernel=manifold` | both headers exact | PASS |
| E5 | Test verdict, exact env: `test_cad_capability_probe.py` + `test_cad_service_contract.py` | exit 0 | **48 passed, 0 skipped, 7 subtests passed**, 1 warning, 4.24 s | PASS |
| M6 | Test verdict, same suites, mesh env | exit 0; exact-only cases visible as skipped | **41 passed, 7 skipped**, 7 subtests passed, 2.59 s — the 7 skips are `ExactProbeFaultInjectionTests` (`skipIf cq is None`), i.e. unavailability is asserted in the verdict, not hidden | PASS |
| **O1** | **Occupied port** — stale listener on 127.0.0.1:8010 answering `/cad/health` with a *fake* `step_capable:true` claim; run `scripts/with_cad_service.sh` | product refuses before any probe reaches the occupant | exit 1, `Cannot start isolated CAD reader on 8010: [Errno 98] Address already in use`; dummy logged **exactly 1** health GET (this replay's own capture of the stale answer, saved in `O1-stale-answer.body`) — the readiness probe never hit it | PASS |
| A1 | Absent service probe (nothing on 18012) | connection-level error, no capability answer possible | `URLError: Connection refused`, status `ERR`, no `step_capable` field exists to return | PASS |
| G1 | `SZM_REQUIRE_MESH=1` gate in mesh env | readiness accepts honest fallback | exit 0; `CAD reader manifold manifold3d + trimesh 5.2.2 (headless; cadquery unavailable: ModuleNotFoundError)` | PASS |
| **G2** | **`SZM_REQUIRE_EXACT=1` gate in mesh env** | readiness **refuses** — missing kernel cannot satisfy the exact gate | exit 1; `AssertionError` with payload `'step_capable': False, 'kernel': 'manifold'` (`G2-require-exact-mesh.out`) | PASS |
| G3 | `SZM_REQUIRE_EXACT=1` gate in exact env | readiness accepts exact kernel | exit 0; `CAD reader opencascade OpenCascade (OCP) via cadquery 2.8.0` | PASS |

### Mapping to the brief's proof obligations

- **"A missing kernel cannot produce an exact-geometry pass"** — X1 (native lib missing → import fails,
  capability exits 2 and reports manifold), M1/M2 (kernel absent → `step_capable=false` everywhere),
  M3 (STEP refused 501 `exact_kernel_unavailable`, never a mesh file pretending to be STEP), M4 (mass
  properties carry `mesh_integration` + `exact=false`), G2 (the product's own exact gate fails closed
  with the honest payload), M6 (exact-only tests are *skipped*, never passed, in the mesh env).
- **"Occupied ports cannot answer stale CAD probes"** — O1: the stale occupant could produce a
  healthy-looking exact-kernel JSON, but `with_cad_service.sh`'s pre-bind guard ("Never let a previous
  build on this port answer the readiness probe") refused with `EADDRINUSE` **before** any readiness
  request was sent (occupant health-GET count stayed at 1 = this replay's own capture). A1: with the
  service absent, probes end at connection refusal — there is no payload that could be mistaken for
  current capability.
- **"Every fallback is visible and never presented as exact topology"** — M2/M4/M5 labels, E4 vs M5
  header contrast (`tessellated_from_exact_brep` vs `triangulated_solid_fallback`), M6's 7 visible
  skips, and G1's readiness line naming the fallback reason.

## What feeds the Command Center CAD kernel row

`new ui/src/services/forgeApi.ts · checkCadKernelCapabilities` probes `/cad/capabilities` then
`/cad/health` and derives EXACT / mesh-fallback / UNREACHABLE from those payloads
(`CommandCenterWorkspace.tsx` renders CHECKING → `UNREACHABLE` (`CAD kernel service not reachable`,
`answered HTTP n`, `invalid JSON`, `timed out`) → EXACT (`exact_brep`, cadquery/OCP versions) → mesh
fallback (`triangulated_solid` + import error)). This replay exercised **both endpoints directly** in
all three states (exact E2, fallback M2, unreachable A1), which is the data source of that row. The
browser-level row rendering itself was not replayed (see Remaining).

## Skill action and reuse decisions

- **szm-feature-reconstruction** (read from control checkout): required an issued product before any
  implementation claim; for this verification job it prescribes "submit an independent replay and
  decision evidence". Followed: traced probe path `forgeApi.checkCadKernelCapabilities →
  /cad/capabilities|health → cad_service.capability.collect_capabilities → probes
  (exact_shape_creation, step_round_trip, mesh_fallback)` with `git grep` (no graph tool), reproduced
  both configurations from the pinned requirements, and built the differential matrix above as the
  replay. No external code copied; fixtures are live service responses captured under `evidence/`.
- **review-changes**: its knowledge-graph tools (`detect_changes`, `get_affected_flows`,
  `query_graph`, `get_impact_radius`) are not available in this environment; there is also no product
  diff to review (report-only). Substituted plain `git status`/`git diff` inspection of the assigned
  scope, to be repeated by `repo_guard.py --scope docs/reports/11.011` at handoff.
- **Pinned references in the brief** — playwright `page.ts · locator` and `tracing.ts · start` at
  `bc164873ac80976fdef1f27fa9ca05a376ab712b` (terms linked in the brief): **not fetched and not used**;
  a browser tracing replay is not possible in this sandbox (browser CDN unreachable, `new ui/node_modules`
  absent). No Playwright code entered the repository.
- **In-repo reuse (this repository's own files):** `scripts/with_cad_service.sh` (pre-bind guard,
  `SZM_REQUIRE_EXACT`/`SZM_REQUIRE_MESH` readiness gates), `scripts/build_libgl_stub.sh`,
  `cad_service/capability.py` probe CLI, `tests/test_cad_capability_probe.py`,
  `tests/test_cad_service_contract.py`. All run unmodified; no root `LICENSE` file exists in the
  repository, so no third-party terms were triggered by this report-only work.

## Decisions

1. Report-only scope honored: the only added paths are under `docs/reports/11.011/` (verified by
   `git status` → single untracked report dir; re-verified by the scope guard below).
2. Ran the baseline matrix on the control checkout instead of an empty blocked record, because the
   brief's protocol is entirely service-configuration-level and the harness must exist for the
   issued-product re-run; every claim above is labelled with the replayed SHA and the return status
   stays `blocked` — no issued-product verdict is claimed.
3. Did **not** substitute `approved_product_sha 999b7a9db…` (absent from this checkout, not released
   as a working product — same decision as 11.004/11.005/11.006).
4. Two separate venvs (exact vs mesh) rather than one toggled environment, matching the pinned
   `requirements.txt` vs `requirements-mesh.txt` separation ("Keep this environment separate").
5. scipy pin relaxed only inside the local mesh venv (1.17.1 for 1.18.1) to fit Python 3.11.2;
   recorded as an environment deviation, product files untouched.
6. Evidence is text plus one small exact STEP artifact; document-store scratch dirs were created under
   `/tmp` and removed, never inside the report folder.

## Defects

None observed in this baseline: all 18 cases matched their expectations and both test verdicts exited
0. No product behavior defect is asserted or denied for the not-yet-issued batch-11 product.

## Remaining / not-run

- **Issued-product replay** — blocked on 10B publication or an owner SHA; re-run `replay.sh` on that
  exact revision (all cases must reproduce).
- **Independent second-reviewer replay** (acceptance check 1) — the harness and this report are the
  reviewer's script; acceptance requires a different reviewer to repeat exact/fallback selection from
  a clean state and compare case-by-case.
- **Browser/Playwright Command Center row** (pinned playwright refs) — no browser tooling reachable in
  this sandbox; the underlying endpoints were exercised instead.
- **Real `libgl1` / visualization and packaged-desktop acceptance** — the stub covers headless kernel
  paths only (documented limit of `build_libgl_stub.sh`).
- **Python 3.12 qualification** — this host has 3.11.2; the qualified runtime should be re-confirmed on
  3.12 by the issued-product run.

## Resume (first safe commands)

```sh
git fetch origin main && git checkout arena/4156d4ef-szm-forge
# after 10B publishes (or the owner supplies --base SHA):
python3 -B scripts/plan.py --context 11.011     # must show a non-null product_sha
bash docs/reports/11.011/replay.sh              # all 18 cases must pass on the issued SHA
python3 -B "$CONTROL/scripts/returns.py" stamp 11.011
python3 -B "$CONTROL/scripts/returns.py" check 11.011
```

Prerequisites for the harness: `.venv-cad` (pinned exact requirements + pytest + httpx),
`scripts/build_libgl_stub.sh`, `.venv` (mesh requirements + pytest + httpx + scipy for py3.11).
Rollback: this checkpoint adds only report files; revert the report commit to restore the prior state.
