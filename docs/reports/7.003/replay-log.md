# 7.003 · Replay log — Desktop workflow tester (engineering starter)

Job: `agent_plans/sets/7/7.003.md` · Branch: `arena/54a58250-szm-forge` (base `1210168c9`)
Issued product under test: **`86967f4b900bfefca1635a841a4810d6dd13e23f`** (dispatcher instruction: "Fetch and verify working commit 86967f4b… in an isolated worktree. Keep the current main checkout for plan commands.")
Spec: `new ui/tests/e2e/engineering-starter.spec.ts` · Support: `new ui/tests/e2e/support/starterMeasurements.ts`
Date: 2026-12-17 (UTC)

## Environment

| Piece | Value |
|---|---|
| Product worktree | `.wt-86967/` — sparse (`--no-checkout` + cone: `new ui`, `cad_service`, `data`, `scripts`, `tests`, `docs/engineering`), `git status` clean at `86967f4b` |
| UI build | `npm run build` in `.wt-86967/new ui` → `dist/index.html` 12,458,712 B (vite:singlefile) + `build-info.json`; served by `npx vite preview --port 3000 --strictPort` (preview does **not** proxy `/api`; the UI probes CAD directly at `127.0.0.1:8010`) |
| CAD service | `.venv` (Python 3.11) + core deps + **cadquery 2.8.0 / cadquery-ocp 7.9.3.1.1**; `uvicorn cad_service.main:app --host 127.0.0.1 --port 8010` started with `LD_LIBRARY_PATH=/tmp` (see libGL note) |
| CAD kernel state | `kernel=opencascade`, `exact_brep_available=true`, `measurement_method=OpenCascade_GProp`, `import_error=null` |
| Browser | Playwright 1.52.0 driving `@sparticuz/chromium@138.0.0` → `/tmp/chromium` (Chromium 138.0.7204.0), always launched with `LD_LIBRARY_PATH=$HOME/.cache/szm-chromium/lib/lib` and `SZM_CHROMIUM_PATH=/tmp/chromium` |
| Plan tooling | `python3 -B scripts/plan.py --prompt 7.003` exit 0; `plan.py --check` → 169 jobs / 67 sets verified |
| Review skill | `.claude/skills/review-changes` graph tools (`detect_changes`, `query_graph`, …) are **not available** in this session — used the documented `szm-feature-reconstruction` fallback (git grep at the issued ref + existing e2e suites). Qualification: interface checks are grep-based, not graph-based. |

### libGL note (honesty for the exact kernel)

The OCP wheels ship `libTKOpenGl…so`, which has `DT_NEEDED libGL.so.1` and undefined `gl*` symbols; this machine has no system `libGL`. A **load-time no-op stub** (`/tmp/libGL.so.1`, gcc `-shared`, symbols harvested from `cadquery_ocp.libs/*.so` undefined `gl*`/`GLX*` entries) satisfies the dynamic loader only — it renders nothing. The mass path (`OpenCascade_GProp`) runs headless and does not touch it; the Command Center row therefore truthfully reads **EXACT B-REP**. On hosts with a native libGL the stub is unnecessary. If the stub is absent, the service degrades to `mesh_integration` (`MESH FALLBACK`), which the UI also reports honestly.

## Runs (final spec — all four modes)

Common env for product runs:
`SZM_PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 SZM_CHROMIUM_PATH=/tmp/chromium LD_LIBRARY_PATH=$HOME/.cache/szm-chromium/lib/lib SZM_STARTER_REVISION=86967f4b900bfefca1635a841a4810d6dd13e23f npx playwright test engineering-starter --output=/tmp/szm-… --reporter=line`
(evidence dir `SZM_STARTER_EVIDENCE_DIR=.wt-86967/docs/reports/7.003/evidence` for product runs)

| # | Mode | Service | Result |
|---|---|---|---|
| 1 | **default** (gates record, don't fail) | ON (exact) | **1 skipped, 3 passed** (1.9 m) — T1 blocked at S3 with annotation; T2/T3/T4 pass |
| 2 | **strict** (`SZM_STARTER_STRICT=1`) | ON (exact) | **1 failed, 3 passed** (1.9 m) — T1 hard-fails at the first blocked step (below); T2/T3/T4 pass |
| 3 | **default**, real service-off (uvicorn SIGTERM'd, port dead) | OFF | **2 skipped, 2 passed** (1.9 m) — T1 records first failed step with `service: unreachable … (fetch failed)`; T2/T3 pass (editing intact, UNREACHABLE surface, local assistant); T4 skips |
| 4 | **CI parity** — my branch tree, `npm ci` + `npm run build`, Playwright `webServer` dev server, no backend (mirrors `.github/workflows/szm_forge_pipeline.yml`) | OFF | **2 skipped, 2 passed** (2.3 m) — same shape as run 3 on `1210168c9` |

Strict-mode failure (verbatim, the gate chain's first failed step):

```
first failed step: S3 — open the example from the File dialog · missing control on this build;
input 3.002 is not integrated · owner: Desktop onboarding engineer ·
CAD service: reachable at http://127.0.0.1:8010 (backend=opencascade, exact_brep=true) ·
tested revision: 86967f4b900bfefca1635a841a4810d6dd13e23f
```

Default-mode annotation (same text, non-fatal) plus `blocked-outbound-origins` attachment listing
`https://fonts.googleapis.com` — the only outbound origin the app attempted; all cloud calls were
aborted by the context route while `http://127.0.0.1:*` (CAD service, app origin) stayed allowed.

Mock-only replay: **fails by construction** — T4 posts directly to the real
`/cad/mass-properties` (no store injection, no stubbed solver), and the T1/T2/T3 flows read every
value from rendered UI. With the service off, T4 skips (or hard-fails in strict) instead of
inventing numbers.

## Evidence index (`docs/reports/7.003/evidence/`)

| Path | Contents |
|---|---|
| `service-on/*.json` | Measurement logs from run 1 (default, service on): S1–S9 values incl. `UI 86967f4b9 · 2026-12-17`, `EXACT B-REP`, 10.0000:1 → 5.0000:1, saved/reopened 100 / 20 mm, 240 → 360 RPM, 0.0078 / 0.0156 kg |
| `service-off/*.json` | Measurement logs from run 3 (real service off): F1 `UNREACHABLE` + detail `CAD kernel service not reachable`, F2 width 42 mm edited **and** saved, F3 local assistant reply |
| `ci-parity/*.json` + PNGs | Run 4 (my branch, CI-like): kernel row recorded as absent on that build, editing/gear/assistant still pass |
| `*.png` (root) | `01-build-identity`, `02-cad-kernel-live`, `02-cad-kernel-unreachable`, `11-reopened-reachable-values`, `12-gear-study-reachable`, `20-service-off-unreachable`, `21-service-off-assistant` |
| `ci-parity/*.png` | `02-command-center`, `20-service-off-command-center`, … (builds without the CAD-kernel row) |

## Interface observations for the Set integrator

1. **Input branches POST relative `/api/cad/*`** (`partEvidence` → `/api/cad/mass-properties`,
   `ThreadSection` → `/api/cad/standard-part`) while the issued UI probes `127.0.0.1:8010/cad/*`
   directly. Vite's dev proxy sends `/api` → `127.0.0.1:8000`, where nothing serves `/api/cad`.
   Routing decision belongs to the integrator (proxy to 8010, or align the UI on `cadServiceBase()`).
2. **Input branches' `vite.config.ts` diffs remove** the `szmBuildIdentity` plugin and the
   `/api/sketch` proxy (they were based on a pre-`86967` tree) — merge hazard; keep the issued
   plugin when combining.
3. **Tab semantics on the issued product** (walkthrough detail): geometry → MESH hosts
   `BodyDesignLayout`; **COMPONENT DESIGN** (default tab) = scene objects + inspector WIDTH
   inputs; **FULL BODY & MATERIALS** = material BOM + catalogue (no size inputs).
4. Surfaces gated as missing on the issued product (first = S3): example project (3.002),
   inspector `Part evidence` + `Material` (3.003), assistant part picker/recalculate (4.002),
   gear `Compare ratio` (5.003), thread section `measured-pitch` (6.003). Reachable and measured:
   identity, backend status, 10:1 ratio, material select, save/reopen, 240/360, EXACT/MESH vs
   UNREACHABLE, service-off behavior, direct solver.
