# 11.011 — Replay mesh fallback and exact reader selection

**Plan:** `agent_plans/sets/11/11.011.md` (CAD fallback reviewer) · **Inputs:** 10.011
**Date:** 2026-12-24 (UTC) · **Branch:** `arena/faaa015e-szm-forge`
**Base / replayed revision:** `d460619d3b59452c34334a6e7846a3cb313b80fb` (current `main` snapshot this branch was issued from)
**Status:** report-only — **ready** for independent GitHub review (not approval, not merged). No product
file, test, fixture or registry was edited; only `docs/reports/11.011/**` is added.

## History preserved (do not erase)

- **Run A — PR #139 (blocked checkpoint).** The previous agent ran this same protocol on
  `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (2026-12-20) and filed draft PR #139, head
  `252e5a0b590f1fdf9d07988227360100d4102096`, status `blocked` solely because the dispatcher issued no
  working product SHA (`product_sha: null`, PREVIEW ONLY) and the 10B handoff was unpublished. Its
  evidence (18/18, `failures=0`) is preserved in PR #139 and was **not** copied forward as this run's
  evidence; the logs under `evidence/` here are from Run B.
- The current brief supersedes the old "wait for a 10B receipt" instruction
  ("Supersede old instructions to wait for a 10B receipt. Keep the previous evidence and never mark an
  unrun check passed."). This continuation therefore re-ran the unchanged harness on the current main
  revision instead of restating Run A.
- **Run B — this continuation (2026-12-24, this branch).** A separate session from the PR #139 author
  rebuilt both environments from the pinned requirements and re-ran `replay.sh` unchanged on
  `d460619d3b59452c34334a6e7846a3cb313b80fb`: **18/18 PASS, `failures=0`**, case-by-case identical
  verdicts to Run A. Product identity was checked directly: the Git tree objects for `cad_service`,
  `tests/test_cad_capability_probe.py`, `tests/test_cad_service_contract.py` and
  `scripts/with_cad_service.sh` are identical between `6515c4fb…` and `d460619…`, which is why the same
  matrix is meaningful on both revisions; the two revisions remain distinct and are never conflated.
  `scripts/plan.py --context/--prompt 11.011` in this root-snapshot checkout reports that the plan is
  withheld ("Plan differs from origin/main. Fetch and use the current control checkout") because this
  checkout's history is a single root snapshot; that tooling state is recorded, not used as a verdict.

## Environment

| Item | Observed |
|---|---|
| Host | Linux x86_64 sandbox container (same class as Run A) |
| Python (system) | CPython 3.11.2 — `cad_service/requirements.txt` qualifies **3.12.x** (deviation, recorded in `remaining`) |
| Exact config | `.venv-cad`: cadquery 2.8.0, cadquery-ocp 7.9.3.1.1, fastapi 0.165.2, uvicorn 0.55.0, trimesh 5.2.2, manifold3d 3.5.5, numpy 2.4.6, shapely 2.2.0, mapbox-earcut 2.1.0, pytest 9.2.0, httpx 0.27.2 — installed from `cad_service/requirements.txt` |
| Exact native lib | No system `libGL.so.1`. `.glstub/libGL.so.1` built by `scripts/build_libgl_stub.sh` — 119 no-op symbols harvested from `libTKOpenGl-b84f115f.so.7.9.3` (headless paths only, per script limits) |
| Mesh config | `.venv`: `requirements-mesh.txt` (identical pins minus CadQuery/OCP) + pytest + httpx + **scipy 1.17.1** — `requirements-mesh-test.txt` pins scipy==1.18.1 which requires Python ≥3.12, so the closest 3.11-compatible release was substituted (environment deviation, not a product change). `import cadquery` → `ModuleNotFoundError` (verified) |
| Ports | 18010 exact service · 18011 mesh service · 18012 absent-service probe · 8010 product-fixed port (occupied + gates) |
| Network | pypi.org / files.pythonhosted.org reachable (pip). Playwright/Chromium download hosts are not reachable in this sandbox and `new ui/node_modules` is absent → no browser UI replay (see Remaining) |
| Leftovers | No replay processes or listeners left behind after runs; transient `service-*.log` / dummy logs are not committed |
| Evidence hygiene | No absolute workspace paths or secrets in committed evidence (grepped) |

## Replay matrix and output (all 18 cases, `failures=0`)

Command: `bash docs/reports/11.011/replay.sh` → exit **0** on `d460619d3b59452c34334a6e7846a3cb313b80fb`,
branch `arena/faaa015e-szm-forge` (see `evidence/summary.txt`). Protocol step numbers map to the brief's
Replay protocol: step 1 = start exact and mesh configurations independently (E/M/X cases), step 2 =
occupied-port and absent-service cases (O1/A1, plus the G gates), step 3 = record capability, fallback
and test verdict (all rows).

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
| E5 | Test verdict, exact env: `test_cad_capability_probe.py` + `test_cad_service_contract.py` | exit 0 | **48 passed, 0 skipped, 7 subtests passed**, 1 warning, 5.73 s | PASS |
| M6 | Test verdict, same suites, mesh env | exit 0; exact-only cases visible as skipped | **41 passed, 7 skipped**, 7 subtests passed, 3.51 s — the 7 skips are `ExactProbeFaultInjectionTests` (`skipIf cq is None`), i.e. unavailability is asserted in the verdict, not hidden | PASS |
| **O1** | **Occupied port** — stale listener on 127.0.0.1:8010 answering `/cad/health` with a *fake* `step_capable:true` claim; run `scripts/with_cad_service.sh` | product refuses before any probe reaches the occupant | exit 1, `Cannot start isolated CAD reader on 8010: [Errno 98] Address already in use`; dummy logged **exactly 1** health GET (this replay's own capture of the stale answer, saved in `O1-stale-answer.body`) — the readiness probe never hit it | PASS |
| A1 | Absent service probe (nothing on 18012) | connection-level error, no capability answer possible | `URLError: Connection refused`, status `ERR`, no `step_capable` field exists to return | PASS |
| G1 | `SZM_REQUIRE_MESH=1` gate in mesh env | readiness accepts honest fallback | exit 0; `CAD reader manifold manifold3d + trimesh 5.2.2 (headless; cadquery unavailable: ModuleNotFoundError)` | PASS |
| **G2** | **`SZM_REQUIRE_EXACT=1` gate in mesh env** | readiness **refuses** — missing kernel cannot satisfy the exact gate | exit 1; `AssertionError` with payload `'step_capable': False, 'kernel': 'manifold'` (`G2-require-exact-mesh.out`) | PASS |
| G3 | `SZM_REQUIRE_EXACT=1` gate in exact env | readiness accepts exact kernel | exit 0; `CAD reader opencascade OpenCascade (OCP) via cadquery 2.8.0` | PASS |

### Mapping to the brief's proof obligations

- **"[C1] A missing kernel cannot produce an exact-geometry pass; occupied ports cannot answer stale
  CAD probes."** — X1 (native lib missing → import fails, capability exits 2 and reports manifold),
  M1/M2 (kernel absent → `step_capable=false` everywhere), M3 (STEP refused 501
  `exact_kernel_unavailable`, never a mesh file pretending to be STEP), M4 (mass properties carry
  `mesh_integration` + `exact=false`), G2 (the product's own exact gate fails closed with the honest
  payload), M6 (exact-only tests are *skipped*, never passed, in the mesh env). O1: the stale occupant
  could produce a healthy-looking exact-kernel JSON, but `with_cad_service.sh`'s pre-bind guard
  ("Never let a previous build on this port answer the readiness probe") refused with `EADDRINUSE`
  **before** any readiness request was sent (occupant health-GET count stayed at 1 = this replay's own
  capture). A1: with the service absent, probes end at connection refusal — there is no payload that
  could be mistaken for current capability.
- **"[C2] A separate reviewer repeats exact/fallback selection."** — Run B is a separate session from
  the PR #139 author: it rebuilt both venvs from the pinned requirements, re-ran the unchanged harness
  on a different revision (`d460619…` vs `6515c4fb…`), and matched all 18 verdicts case-by-case
  (including the deliberately failing controls X1/G2/O1). This is session independence, **not** a
  GitHub approval: a distinct GitHub reviewer must still approve the exact PR head before merge, and
  that approval is not self-claimed here.
- **"[C3] Every fallback is visible and never presented as exact topology."** — M2/M4/M5 labels,
  E4 vs M5 header contrast (`tessellated_from_exact_brep` vs `triangulated_solid_fallback`), M6's 7
  visible skips, and G1's readiness line naming the fallback reason.
- **"[negative] Reject a deliberately invalid case and retain the last good state or result"** — X1
  (missing-kernel import rejected), G2 (exact gate in mesh env rejected, exit 1), O1 (fake stale
  occupant rejected before probing), M3 (STEP export without kernel rejected, 501). In the same run
  the last good state is retained and re-proven: E1–E4 and G3 pass in the exact configuration before
  and after the mesh/occupied-port rejections, and no listener or document state from a rejected case
  leaks into a later case.

## What feeds the Command Center CAD kernel row

`new ui/src/services/forgeApi.ts · checkCadKernelCapabilities` probes `/cad/capabilities` then
`/cad/health` and derives EXACT / mesh-fallback / UNREACHABLE from those payloads
(`CommandCenterWorkspace.tsx` renders CHECKING → `UNREACHABLE` (`CAD kernel service not reachable`,
`answered HTTP n`, `invalid JSON`, `timed out`) → EXACT (`exact_brep`, cadquery/OCP versions) → mesh
fallback (`triangulated_solid` + import error)). This replay exercised **both endpoints directly** in
all three states (exact E2, fallback M2, unreachable A1), which is the data source of that row. The
browser-level row rendering itself was not replayed (see Remaining).

## Skill action and reuse decisions

- **szm-feature-reconstruction** (read from this checkout): required reproducing current behavior on an
  identified revision and tracing the probe path before making any claim. Followed: traced
  `forgeApi.checkCadKernelCapabilities → /cad/capabilities|health → cad_service.capability.collect_capabilities →
  probes (exact_shape_creation, step_round_trip, mesh_fallback)` with `git grep` (no graph tool),
  reproduced both configurations from the pinned requirements, and used the differential matrix above
  as the replay. Check earlier PRs before reimplementing anything: PR #139's harness was reused
  unchanged rather than rewritten. No external code copied; fixtures are live service responses
  captured under `evidence/`.
- **review-changes**: its knowledge-graph tools (`detect_changes`, `get_affected_flows`,
  `query_graph`, `get_impact_radius`) are not available in this environment; there is also no product
  diff to review (report-only). Substituted plain `git status`/`git diff` inspection of the assigned
  scope plus `repo_guard.py`/`agent_handoff.py` at handoff (results recorded in `return.json`).
- **Pinned references in the brief** — playwright `page.ts · locator` and `tracing.ts · start` at
  `bc164873ac80976fdef1f27fa9ca05a376ab712b` (terms linked in the brief): **not fetched and not used**;
  a browser tracing replay is not possible in this sandbox (browser CDN unreachable,
  `new ui/node_modules` absent). No Playwright code entered the repository.
- **In-repo reuse (this repository's own files):** `scripts/with_cad_service.sh` (pre-bind guard,
  `SZM_REQUIRE_EXACT`/`SZM_REQUIRE_MESH` readiness gates), `scripts/build_libgl_stub.sh`,
  `cad_service/capability.py` probe CLI, `tests/test_cad_capability_probe.py`,
  `tests/test_cad_service_contract.py`. All run unmodified; no root `LICENSE` file exists in the
  repository, so no third-party terms were triggered by this report-only work.

## Decisions

1. Report-only scope honored: the only added paths are under `docs/reports/11.011/` (verified by
   `git status`; re-verified by the scope guard at handoff).
2. Supersede PR #139's blocked checkpoint with a fresh Run B on the current main revision
   `d460619…`, per the brief's instruction to supersede the wait-for-10B gate. Run A's evidence stays
   in PR #139; this report never presents Run A numbers as Run B measurements (the two runs agree, and
   both are labelled).
3. Did **not** substitute `approved_product_sha 999b7a9db…` or the Set 11 source
   `6515c4fb…` for the session base; the replayed revision is the branch's actual base `d460619…`, and
   CAD-path tree identity between the two revisions was verified explicitly instead of assumed.
4. Two separate venvs (exact vs mesh) rather than one toggled environment, matching the pinned
   `requirements.txt` vs `requirements-mesh.txt` separation ("Keep this environment separate").
5. scipy pin relaxed only inside the local mesh venv (1.17.1 for 1.18.1) to fit Python 3.11.2;
   recorded as an environment deviation, product files untouched.
6. Status `ready` (not accepted/merged): every check row passes on Run B evidence, including [C2] as a
   separate-session repeat. Distinct GitHub approval on the exact head and the delegated integrator's
   guarded merge remain required and are not claimed.
7. Evidence is text plus one small exact STEP artifact; transient service/dummy logs and document-store
   scratch dirs are not committed.

## Defects

None observed in Run B: all 18 cases matched their expectations and both test verdicts exited 0, so no
product behavior defect is asserted. Two environment/tooling limitations are recorded rather than
hidden: (a) Python 3.11.2 host vs the pinned 3.12 qualification — re-confirm on 3.12; (b) the
browser-level Command Center CAD kernel row was not replayed (no reachable browser tooling in this
sandbox) — its data endpoints were exercised directly instead. (Run A recorded the same defects field;
no failed attempt is hidden: the only blocked state was the superseded no-issued-product gate in PR #139,
preserved above.)

## Remaining / not-run (explicit exclusions, not claimed as passed)

- **Distinct GitHub reviewer approval + guarded integration** — required before merge
  (`scripts/finish.py`); this session does not self-approve.
- **Browser/Playwright Command Center row** (pinned playwright refs) — no browser tooling reachable in
  this sandbox; the underlying endpoints were exercised instead.
- **Real `libgl1` / visualization and packaged-desktop acceptance** — the stub covers headless kernel
  paths only (documented limit of `build_libgl_stub.sh`).
- **Python 3.12 qualification** — this host has 3.11.2; the qualified runtime should be re-confirmed on
  3.12 by the reviewer/integrator.

## Resume (first safe commands)

```sh
git fetch origin main && git checkout arena/faaa015e-szm-forge
python3 -m venv .venv-cad && .venv-cad/bin/pip install -r cad_service/requirements.txt pytest 'httpx>=0.27,<0.28'
bash scripts/build_libgl_stub.sh
python3 -m venv .venv && .venv/bin/pip install -r cad_service/requirements-mesh.txt pytest 'httpx>=0.27,<0.28' 'scipy==1.17.1'  # py3.11; on py3.12 use requirements-mesh-test.txt
bash docs/reports/11.011/replay.sh    # must print failures=0 with all 18 cases PASS
python3 -B scripts/repo_guard.py --base d460619d3b59452c34334a6e7846a3cb313b80fb --head HEAD --scope docs/reports/11.011
python3 -B scripts/returns.py check 11.011
```

Rollback: this task adds only report files; revert the `docs/reports/11.011` commits to restore the
prior state (PR #139 remains as the historical checkpoint). Local venvs (`.venv-cad`, `.venv`) and
`.glstub` are gitignored and can be deleted at will.

## CI tooling defect found on this PR (shared-file proposal, not applied here)

The `tooling` check on PR #172 failed. Reproduced locally on the PR merge tree
(`pull/172/merge`, base `d460619…` + this head): `scripts.test_set_cycle.CycleTests.test_dispatch_is_separate_from_review`
asserts the set-11 dispatch text contains `"working commit " + SOURCE` exactly 24 times, but gets 23.
Root cause: `scripts/plan.py` prompt generation short-circuits any worker whose `return.json` in the
tree already says `ready` ("Published return on main…", no working-commit phrase). A ready worker PR
therefore drops its own count by one — inherent to any ready return, not to this task's evidence
(the same defect is recorded by the 11.016 continuation).

Fix (proposed, **not applied** — `scripts/` is a shared file outside this report-only scope):
`docs/reports/11.011/proposed-tooling-fix.patch` makes the test count only unpublished workers
(`24 - published`). Verified in a disposable worktree at the PR merge commit with only that patch
applied: `test_set_cycle` 6/6 OK (single test OK); full tooling unittest run 62/63 OK locally, the
sole remaining error being `test_plan`'s history anchor (`Cannot verify the Set 11 source`) caused by
this clone's shallow/grafted history — CI checks out with `fetch-depth: 0`, where sibling PRs on the
same ancestry pass `tooling`. The delegated integrator applies the patch (or an equivalent fix) when
integrating, per the shared-path proposal procedure; this PR does not edit `scripts/`.
