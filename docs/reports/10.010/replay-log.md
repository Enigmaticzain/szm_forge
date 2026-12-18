# 10.010 · Replay log — Independent desktop tester (engineering starter)

Job: `agent_plans/sets/10/10.010.md` · Branch: `arena/1bf771ac-szm-forge`
Base: **`1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`** (#86 merge, = `origin/main` at start)
Head (artifacts under test): **`07f8e9b888307002c3dbf1e341585701e4ebeaa7`** (spec + support + walkthrough + evidence; this log follows in the next commit)
Spec: `new ui/tests/e2e/engineering-starter.spec.ts` · Support: `new ui/tests/e2e/support/starterMeasurements.ts`
Walkthrough: [`docs/development/ENGINEERING_STARTER.md`](../../development/ENGINEERING_STARTER.md)
Date: 2026-12-18 (UTC)

**Status: open — for the Set integrator. This tester does not approve its own work.**

## Environment

| Piece | Value |
|---|---|
| Checkout | main control checkout on `arena/1bf771ac-szm-forge` (shallow clone, base #86); no separate issued-product worktree — the brief directs work on this branch and no combined SHA was supplied (see "Set 9 comparison") |
| UI runs | dev server: Playwright's `webServer` (`npm run dev`, port 3000, `reuseExistingServer` outside CI); packaged: committed `new ui/dist/index.html` (12,337,277 B singlefile, last touched at the base commit — provenance matches the tested src) via `npx vite preview --port 3000 --strictPort` |
| CAD service | root `.venv` (Python 3.11) + fastapi/uvicorn/numpy/trimesh/shapely/manifold3d; **no cadquery** (apt/CDN unreachable) → `uvicorn cad_service.main:app --host 127.0.0.1 --port 8010`; `/cad/health` → `kernel=manifold`, `step_capable=false`, `units=mm`, `standard_parts=15` |
| Kernel state | `measurement_method=mesh_integration`, `exact_brep=false` — the honest target here; CI also runs cadquery-less |
| Browser | Playwright 1.52.0 driving `@sparticuz/chromium@137.0.1` → `/tmp/chromium` (Chromium 137.0.7151.0) with NSS/NSPR libs extracted to `/tmp/nss-libs/lib`; runs export `LD_LIBRARY_PATH=/tmp/nss-libs/lib SZM_CHROMIUM_PATH=/tmp/chromium`. The 5 pre-existing specs don't read `SZM_CHROMIUM_PATH`, so the same binary is symlinked into `~/.cache/ms-playwright/chromium_headless_shell-1234/…/chrome-headless-shell` (environment fix only — no product change) |
| Plan tooling | `python3 -B scripts/plan.py --check` → `Verified 231 jobs in 67 sequential sets` (exit 0) |
| Review skill | `.claude/skills/review-changes` graph tools (`get_minimal_context`, `detect_changes`, `get_affected_flows`, `query_graph`, `get_impact_radius`) are **not available** in this session — used the documented `szm-feature-reconstruction` fallback (`git grep` at the base ref + the existing e2e suites) and the full surrounding suite as the impact check. Qualification: interface checks are grep-based, not graph-based |

## Reproduction (the brief's required command)

```bash
cd "new ui"
export LD_LIBRARY_PATH=/tmp/nss-libs/lib SZM_CHROMIUM_PATH=/tmp/chromium   # sandbox browser
export SZM_STARTER_REVISION=$(git rev-parse HEAD)
export SZM_STARTER_EVIDENCE_DIR="$PWD/../../docs/reports/10.010/evidence/strict"

SZM_STARTER_STRICT=1 node_modules/.bin/playwright test \
  tests/e2e/engineering-starter.spec.ts --project chromium
```

Service prerequisite: `.venv/bin/uvicorn cad_service.main:app --host 127.0.0.1 --port 8010 &`
(`curl -s localhost:8010/cad/health` must answer `healthy`). Degradation and packaged variants
are in [`docs/development/ENGINEERING_STARTER.md` §2](../../development/ENGINEERING_STARTER.md).

## Runs and test counts (final spec, all five modes)

Passes / failures / skips are counted **separately** in every mode; the step ledger inside each
test additionally counts pass/fail/blocked outcomes so a skip can never hide a failure.

| # | Mode | Service | Playwright result | Step ledger |
|---|---|---|---|---|
| 1 | required command, **strict**, connected | ON (manifold) | **3 passed, 1 skipped, 1 failed** (6.1 m) — T1 fails by design (release verdict), T3 = counted env-split skip, T2/T4/T5 pass | T1: **9 passed, 5 failed, 0 blocked**; first failed step **S3** (fails S3, S5, S6, S9, S10); T3: 1 blocked (annotated `degradation-not-selected`) |
| 2 | combined suite, **strict** (all 10 e2e tests) | ON | **8 passed, 1 skipped, 1 failed** (7.1 m) — the 5 surrounding specs (furniture, gearbox-study, observation-system, project-file, simulation-optimizer) all pass | as run 1 |
| 3 | combined suite, default (all 10 e2e tests) | ON | **8 passed, 2 skipped, 0 failed** (6.8 m) | T1: **9 passed, 0 failed, 5 blocked**; first blocked step S3; T3 counted + annotated |
| 4 | **service off** — `SZM_STARTER_SERVICE_OFF=1`, uvicorn SIGTERM'd, dev server restarted with `VITE_ENABLE_BACKEND=true`, `-g "degradation"` | OFF (port dead) | **1 passed** (37 s) | F0–F3 **4 passed**: probe `fetch failed`, bridge `UNREACHABLE · Backend answered HTTP 500 Internal Server Error`, edit **42 mm** saved, local assistant reply |
| 5 | **packaged** — committed `dist` via `vite preview`, `SZM_PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000`, strict | ON | **3 passed, 1 skipped, 1 failed** (5.7 m) | T1: **9 passed, 5 failed, 0 blocked**, first failed step **S3** — identical verdict on the shipped artifact; served digest `36f8190d107f5435…` = sha256 of `dist/index.html` |

Strict-mode failure (verbatim, the release verdict's first failed step):

```
first failed step: S3 — open the example from the File dialog · missing control on this build;
input 3.002 is not integrated · owner: Desktop onboarding engineer ·
CAD service: reachable at http://127.0.0.1:8010 (backend=manifold, exact_brep=false) ·
tested revision: 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5
```

Negative control (hidden *Save project file* action) — the gate must turn red, and does:

```
RED-CONTROL first failed step: N1 — save the project from the File dialog · missing control on
this build; input negative-control (action hidden on purpose) is not integrated ·
owner: independent desktop tester · CAD service: reachable at http://127.0.0.1:8010
(backend=manifold, exact_brep=false) · tested revision: 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5
```

Every run also attaches `blocked-outbound-origins`: `https://fonts.googleapis.com` is the only
outbound origin the app attempted; all cloud calls were aborted by the context route while
`http://127.0.0.1:*` (app origin, CAD service) stayed allowed.

**Proven values (rendered by the product, no store injection):** 100.0 / 10.0 mm → **10.0000 :1**;
edit 10 → 20 mm → **5.0000 :1** (release test edits 100 → 200 mm); materials **AISI 1020 Steel
7870 kg/m³** (`m1`) and **Al 7075-T6 2810 kg/m³** (`m2`) with card+BOM count 2 before save and
after reopen; save/reopen **200 / 10 mm** and **100 / 20 mm** in a cookie-free fresh profile;
gear G4 48 → 32 T: **240 → 360 RPM** (6:1 → 4:1), survives reload; direct service check
**10 mm @ 7800 kg/m³ → 0.0078 kg = 7.8 g** (doubled 10×10×20 → **0.0156 kg**, rel. err ≤ 1e-3,
`mesh_integration`/manifold) plus the UI-chain cross-check **10 mm @ 7870 → 7.87 g**.
Thread pitch **1.2500 mm** is *expected, not measured* — S10 is gated [6.003].

## Evidence index (`docs/reports/10.010/evidence/`)

| Path | Contents |
|---|---|
| `strict/*.json`, `strict/*.png` | Run 1 (required command, strict): T1 verdict 9/5/0 first-failed S3, T2 8/8, T4 7.8 g, T5 N1 red, T3 env-split annotated; screenshots `02/06/08/11/12/30` |
| `default/*.json` | Run 3 (combined default): T1 9 passed / 0 failed / 5 blocked, first blocked S3; degradation JSON (`serviceOff: true`) as executed in run 4 |
| `packaged/*.json`, `packaged/*.png` | Run 5 (committed dist, strict): same verdicts as run 1 + packaged digest |
| `*.json`, `*.png` (root) | Latest default-mode snapshots + shared screenshots (`02-backend-live`, `06-assistant-local-reply`, `08-reopened-edited-values`, `11/12`, `20-service-off-unreachable`, `21-service-off-assistant`, `30-hidden-action-red-control`) |
| `trace-*.zip` (15 files, 118 MB) | Playwright traces for every test of runs 1/4/5 — **local only, `*.zip` is gitignored**; re-run any mode to regenerate |

Each JSON carries `strict`, `serviceOff`, `revision`, the pass/fail/blocked tally, every step
outcome with gate context, and every measured value with its source locator or endpoint.

## Before / after evidence

The measured before/after table (15 rows) is in
[`docs/development/ENGINEERING_STARTER.md` §4](../../development/ENGINEERING_STARTER.md):
**before** = issued product `1f637b3bc` as measured above; **after** = expected once inputs
3.002 / 3.003 / 4.002 / 5.003 / 6.003 are integrated (from the input plans, not claimed as run).
What this run proves on the working path: reachable controls (10:1, material edit, save/reopen,
240/360 RPM), the explicit 7.8 g service result, real service-off degradation, and a load-bearing
red control. What it refuses to fake: example, inspector mass, assistant part answer, gear
compare, thread pitch — each fails the strict release result instead.

## Source decision

- **Test target:** the main control checkout at base `1f637b3bc` (#86), per the branch directive.
  No previous PR was used as a starting point: #81 (`8f6c59f988a247f5302d0b6c721dfca06803c200`)
  supplied its spec, support ledger, walkthrough and replay log **as design references only**
  (fetched, read, adapted — never run verbatim: that tree's `/cad/capabilities`, `units.mass`,
  and control map don't exist here). The current working path is exercised directly, so a
  regression on it would suffice as evidence even without comparing other PRs.
- **Packaged provenance:** `git log` shows `new ui/dist/index.html` and `new ui/src` both last
  touched at `1f637b3bc`; the packaged run's entry digest (`36f8190d…`) equals the committed
  file's sha256, so the shipped artifact is the tested source's build.
- **Set 9 comparison (no combined SHA was supplied):** the only Set 9 PR is
  [#87](https://github.com/Enigmaticzain/szm_forge/pull/87) (drawing only, head
  `5b1f7992c0324054ddebbedf292a5506ab6217ec`, tested revision `e8295b095…`, branched from
  `1210168c9`) — it predates #86 and does not contain the integrated product, so it cannot be
  the combined baseline. This report's comparison is therefore against `1f637b3bc` on the main
  control checkout, as instructed.

## Skill action

- **`.agents/skills/szm-feature-reconstruction/SKILL.md`** — applied. Start-from-user-action
  (example → material → mass → edit → reopen → gear → thread), traced command → handler → store →
  save/reopen with `git grep` (code graph unavailable), checked earlier PRs before adapting #81,
  and returned proof in this handoff: runnable fixture (spec + support), exact commands, expected
  vs observed values with units/tolerances, and a failing control (N1).
- **Pinned reuse (verified this run):** playwright `locator(selector:` —
  `packages/playwright-core/src/client/page.ts` L770 at `bc164873ac80976fdef1f27fa9ca05a376ab712b`,
  blob `a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01` — fetched via `gh api` and `git hash-object`
  → **MATCH** against `docs/engineering/REUSE.md`; playwright `start(` — `tracing.ts` L48 at the
  same ref, blob `f4152f85eacf68f6f983959e10ed1553f24a55e0` → **MATCH**. License:
  **Apache-2.0** (installed `playwright-core@1.52.0` package license + upstream `LICENSE` link in
  REUSE.md). Decision: the spec calls the installed public API only — no source is copied into
  this repository; attribution and pins stay in REUSE.md. No other external source was imported;
  #81's files are same-project references (adapted, headers say so).
- **`.claude/skills/review-changes/skill.md`** — applied as far as the session allows: graph
  tools unavailable, so the review ran as (1) grep-based change/impact inspection at the base ref,
  (2) `playwright --list` parse check, (3) the full surrounding suite as the coverage/blast-radius
  check (8 passed, 0 unexpected failures). Findings are grouped below; qualification stated above.

## Review findings (risk-ordered)

- **High — five gated inputs keep F27 open:** S3 example [3.002], S5 inspector mass [3.003],
  S6 assistant part answer [4.002], S9 gear compare [5.003], S10 thread pitch [6.003]. On this
  build the strict release result fails at S3; nothing downstream can pass until they land.
  Test coverage: covered by T1's gate chain (each has a distinct step + owner in the message).
- **High — remote-status routing is undecided:** the UI's bridge probes `${API_BASE}/api/status`
  (dev → vite proxy → `127.0.0.1:8000`, where nothing serves it → `UNREACHABLE`/HTTP 500), while
  `cad_service` listens on `:8010/cad/*` and this UI never calls it. The bridge can only show
  LIVE when something answers `/api/status` behind the proxy. Integrator decision: proxy
  `/api/status` to a real backend or point the probe at the cad service.
- **Medium — status chip semantics:** `BackendContext` hardcodes `connected = true`
  (`engineAvailable = true`, "in-browser engine always qualifies"), so the chip always reads
  `BACKEND LIVE`; the honest remote state is the bridge row only. The degradation test documents
  this instead of asserting `DEMO MODE`.
- **Medium — `ui-build-identity` chip is not displayed on this build** (`data-testid` found no
  element). Provenance falls back to served-entry sha256 + `SZM_STARTER_REVISION`, both recorded.
- **Low — `fonts.googleapis.com` is an outbound runtime dependency** (blocked by the test
  route; loads in normal use).
- **Low — packaged degradation differs from dev:** `vite preview` doesn't proxy `/api`, and in a
  production build `CAN_USE_BACKEND` is false, so the packaged bridge reads `OFFLINE MODE`
  rather than `UNREACHABLE`. Service-off checks are therefore run on the dev server by design.
- **Low — committed `dist` must be rebuilt** whenever src changes before a packaged replay
  (F28 context); this run's dist matches the base commit.
- **Environment (not a product defect):** Playwright's default browser path needed a symlink to
  the sandbox chromium; before that, the 5 pre-existing specs failed with
  `Executable doesn't exist … chromium_headless_shell-1234` (fixed, then all passed).

## Exact integration steps (F27 close path)

1. Integrate inputs **3.002** (example from File dialog; also fixes F23's units — the combined
   product reportedly has the action but fails F23), **3.003** (inspector Part evidence +
   Material), **4.002** (assistant part picker + recalculate), **5.003** (gear *Compare ratio*
   baseline/preview), **6.003** (thread section `measured-pitch`) into the product at a declared
   SHA. Owners are in each gate message.
2. Decide the `/api/status` routing (finding 2) if the connected release should also show the
   bridge LIVE; rebuild `new ui/dist` if the packaged artifact is part of the release.
3. At that SHA, with the real service up, run the required command above (run 1). Expected:
   **0 failed**, T1 ledger all pass (S1–S10), first-failed-step empty; combined strict (run 2)
   **0 failed**; combined default (run 3) **0 failed, only the counted env-split skip**;
   degradation (run 4) F0–F3 pass; packaged strict (run 5) **0 failed** after rebuilding dist.
4. Re-run the hidden-action negative control: the gate must still turn red at N1 — if it does
   not, the control check has regressed and F27 stays open.
5. Attach the new evidence JSONs (tally + outcomes + measurements) to the F27 close record.
   **Zero unexpected skips; never suppress a test to force green** (F27/F28 both say so).

## What is deliberately not claimed

No self-approval: this log records observations and a decision recommendation only — accepting
the failure report and closing F27 belong to the Set integrator/reviewer. The "after" column of
the walkthrough table is expectation, not measurement. Thread pitch 1.2500 mm, the example toast,
inspector/assistant mass equality and the gear compare baseline were **not observed** on this
build and are recorded as gated, not passed.
