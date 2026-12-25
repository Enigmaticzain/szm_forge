# 11.020 handoff — replay appearance and engineering material separation

**Job:** 11.020 · Material appearance reviewer · Set 11
**Date:** 2026-12-20 (UTC)
**Dispatch:** `python3 -B scripts/plan.py --context 11.020` → **PREVIEW ONLY**: `product_sha: null`,
`approved_product_sha: 999b7a9db195b078de492828cf5419fbb72f895f`, note "finish execution batch 10B and
publish its tested product, or supply the owner's working SHA". Batch 10B is unfinished, so no
batch-11 product SHA exists. Per this brief the assignment is **report-only** ("Do not edit product
files"), so the replay runs against the **input** 10.021 PR #92 in an isolated worktree and this
branch touches `docs/reports/11.020/` only. Nothing on this branch was dispatched as a product edit.
**Input 10.021:** PR **#92 OPEN**, head `539b05b6ab7a3e59204f9452fc6e296f16e80e62`, product commit
`6d9b5a7378cd2ad4e9dde07f5a7bd08e0e2fca68`, PR base `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`.
**Working branch:** `arena/5148c6de-szm-forge`, base `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`
(`origin/main` tip). One isolated checkout for this session; no other branch was created, switched
or pushed. The PR92 product is replayed in a **separate detached worktree**
(`/home/user/wt-11020` at `539b05b6`) — no PR92 commit is merged into this branch.
**Reviewer:** this job is the independent appearance/material reviewer for 10.021. It does not
self-approve and does not touch `agent_plans/record.json` or any acceptance record.

## Outcome

The 10.021 separation **replays clean** in the browser and in independent calculation:

- **Prove (brief):** steel-looking owned shader (metalness 1.0) on the aluminium `MAT-AL-6061-T6`
  10 mm cube → browser `cube-mass` = **2.7 g**, `mass-status` = `known`, `density` = `2700 kg/m³`;
  *remove engineering material* → `cube-mass` = **unknown** with reason
  `engineering material removed — density unknown` while the steel appearance stays selected and its
  texture keeps rendering. ✔ both proofs observed live.
- **Protocol 1 — appearance-only / engineering-only states:** state B (material removed) keeps every
  appearance value and drops every engineering value to `unknown`; state C (provider appearance with
  no payload: all shading `unknown`) keeps every engineering value at `2700 kg/m³` / `2.7 g`. Each
  side reproduces without the other. ✔
- **Protocol 2 — remove texture/map → visible fallback:** the owned sample's absent normal map shows
  the yellow `map-fallback-normal` badge; switching to the provider appearance removes all four maps
  and each renders a visible `map-fallback-*` badge with `missingReason` text — never silently
  substituted pixels. ✔
- **Protocol 3 — independent mass/density comparison:** pint 0.25.3 (isolated venv) and plain SI
  arithmetic both give 2.7000000000000006 g for 10 mm @ 2700 kg/m³; the UI, the TS `cubeMass` test
  and the 2.002 oracle convention all agree — see [`calc-evidence.md`](./calc-evidence.md). ✔
- **Acceptance 1 — separate reviewer repeats separation:** focused vitest replay **19 passed, 0
  failed, 0 skipped**; full suite **23 files / 159 passed / 0 skipped**; `tsc --noEmit` exit 0
  (registration applied); 22 browser assertions, 0 failed. ✔
- **Acceptance 2 — no inferred engineering property from visuals:** DOM negative assertions over the
  appearance panel text (states A and C) found **no** `density|mass|kg/m³|2700|7850|4140`, and over
  the engineering panel text found **no** `metalness|roughness|base color|normal convention|MIT-0|
  shader`. ✔

No product file was edited on this branch. The registration into `MaterialLibrary.tsx` was applied
**only inside the disposable worktree** for the browser replay and is not part of this PR.

## Replay environment

| Item | Value |
|---|---|
| Worktree | `/home/user/wt-11020`, detached at `539b05b6` (PR #92 head) |
| Registration | `git apply --check docs/reports/10.021/registration.patch` → exit 0; then applied in the worktree only |
| Node | v22.22.3, npm 10.9.8; `PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm ci` → 264 packages |
| Dev server | Vite 7.3.2 on `127.0.0.1:3000` (`npm run dev`, config already allows port 3000 / `.e2b.app` hosts) |
| Browser | Playwright **1.52.0** driving Chromium **138.0.7204.0** from npm `@sparticuz/chromium@138.0.2` (MIT) extracted to `/tmp/chromium`, AL2023 libs at `/tmp/al2023/lib` via `LD_LIBRARY_PATH` — the Playwright CDN (`cdn.playwright.dev`) is unreachable from this sandbox (same documented fallback as 10.002 / 2.001 / 7.003 / 8.002) |
| Python | 3.11.2; pint 0.25.3 (BSD) in isolated `/tmp/venv11020` — environment only, not a product dependency |
| Local clone | shallow (depth 1, `.git/shallow` present) — ancestry inside this branch verifies, cross-lineage checks (PR92 ↔ main) are not verifiable locally |

## Replay protocol — what ran (browser evidence)

Script: [`browser-evidence.mjs`](./browser-evidence.mjs) (committed as evidence of method; run
outside the repo from `new ui`). It drives the real user path — top bar → **TOOLS & AI →
KNOWLEDGE** → Knowledge workspace (MATERIALS tab) → Material Library detail pane → registered
`<SurfaceSample />` — with the brief's reuse pins: `page.locator(...)` (playwright `page.ts·locator`
@ `bc164873` L770, MIT) and `context.tracing.start/stop` (`tracing.ts·start` @ `bc164873` L48, MIT).

```sh
cd "<worktree>/new ui"   # registration applied; dev server on :3000
LD_LIBRARY_PATH=/tmp/al2023/lib SZM_CHROMIUM_PATH=/tmp/chromium \
  SZM_EVIDENCE_DIR=/tmp/evidence11020 node <this-report-dir>/browser-evidence.mjs
# → 22 assertions, 0 failed (exit 0)
```

| State | Action | Observed (from `browser-evidence.json`) | Screenshot |
|---|---|---|---|
| **A** default: steel shader on aluminium cube | navigate to sample | `appearance-id=surface-owned-steel-brushed`, `metalness=1`, `material-id=MAT-AL-6061-T6`, `density=2700 kg/m³`, `cube-edge=10 mm`, **`cube-mass=2.7 g`**, `mass-status=known`, steel `map-image-baseColor` present, `map-fallback-normal` visible, `binding: appearance surface-owned-steel-brushed + material MAT-AL-6061-T6@r1` | [`01a`](./01a-material-library-steel-on-aluminium-full.png) (full page), [`01b`](./01b-surface-sample-steel-on-aluminium-2p7g.png) |
| **B** appearance-only | click *remove engineering material* | `mass-status=unknown`, `cube-mass=unknown`, reason `engineering material removed — density unknown`, `density=unknown`, appearance still `surface-owned-steel-brushed` (`aria-selected=true`), steel texture still rendered | [`02`](./02-surface-sample-appearance-only-mass-unknown.png) |
| **C** engineering-only (appearance contributes nothing) | restore `MAT-AL-6061-T6`, select provider appearance | provider selected; `base color/roughness/metalness = unknown`; all four `map-fallback-*` badges with MIT-0 license + evidence lines; engineering unchanged: `2700 kg/m³` / **`2.7 g`** / `known` — byte-identical to state A for density and mass; binding updates only the appearance half | [`03`](./03-surface-sample-engineering-only-provider-fallbacks.png) |
| **D** round trip | reselect owned steel appearance | `surface-owned-steel-brushed` + `2.7 g` restored | (assertion in JSON) |

Full Playwright trace (screenshots + snapshots) was produced by the same run and kept at
`/tmp/evidence11020/trace.zip` (session-local): SHA-256
`a903f64fc674adead1161956c5c523d019fe39c3d95d8ac890dd8e34d97376c4`, open with
`npx playwright show-trace`. It is **not committed** — this repository's `.gitignore` has an
explicit `# Archives` policy (`*.zip`, `*.tar.gz`) with zero archives ever tracked, and this job
does not override repo policy. Regenerate it in ~3 minutes with the committed
[`browser-evidence.mjs`](./browser-evidence.mjs); the committed screenshots + JSON carry the same
observations. SHA-256 of every committed evidence file is listed in
[`calc-evidence.md`](./calc-evidence.md) §6.

**Console:** 0 page errors. 1 console message: `https://fonts.googleapis.com/css2?…` →
`net::ERR_CONNECTION_CLOSED` (Google Fonts is outside this sandbox's network allowlist; the UI falls
back to system fonts — visible in the screenshots). It does not touch the sample, the panels or any
assertion.

**Screenshot sanity check:** pixel scan of the engineering-panel region confirms 02 carries the
yellow `unknown` text and no green mass, while 01a/01b/03 carry the green `2.7 g` and no yellow —
the files match their filenames and the JSON records.

## Replay protocol — independent calculation

See [`calc-evidence.md`](./calc-evidence.md) for commands and raw output:

- pint: `10 mm`³ × `2700 kg/m³` = **2.7000000000000006 g** (0.0027 kg), assert within 1e-9 of 2.7 → pass.
- Plain SI: `0.010³ × 2700 = 0.0027000000000000006 kg` → 2.7 g at the product's 6-significant-digit
  `formatMass` convention.
- Density authority read read-only: `data/knowledge/materials.json` → `MAT-AL-6061-T6` →
  `density_kg_m3: 2700` (`6061-T6 Aluminum`, source `Machine Creation KB Part 1`).
- Convention cross-check: `python3 docs/reports/2.002/analytic_oracle.py` exit 0
  (`10_mm_cube_mass_kg=0.0078` at 7800 kg/m³) — same ρ·V SI convention as `cubeMass`.
- No-density case: `None × volume` raises `TypeError` — no number can be fabricated; the product
  returns `unknown` with a reason instead, which the browser shows in state B.

## Independent acceptance checks (brief § "Independent acceptance checks")

1. **A separate reviewer repeats appearance/material separation.** This report is that replay:
   focused suite 19/19, full suite 159/159, `tsc --noEmit` exit 0, browser states A–D (22/22
   assertions), plus the structural review below — all from a clean worktree at the PR head, not
   from the author's session.
2. **No inferred engineering property is shown from visuals.** DOM negative assertions (states A and
   C): appearance panel text contains no `density|mass|kg/m³|2700|7850|4140`; engineering panel text
   contains no `metalness|roughness|base color|normal convention|MIT-0|shader`. Screenshots 01b/03
   show the same visually: shader numbers live only in the purple APPEARANCE panel, mass numbers
   only in the cyan ENGINEERING panel, and switching appearances leaves the engineering numbers
   byte-identical.

## Skill actions

**szm-feature-reconstruction** (read from the control checkout):

1. Reproduced the nearest existing path first and saved the failing/passing measurements before
   conclusions: focused vitest at the PR head (19 pass) and the browser replay (22 pass).
2. Traced caller → store → output with `git grep -n -F` (graph MCP unavailable, per the skill's
   documented fallback): `ModernApp.tsx` (`case 'knowledge-base'`) → `KnowledgeWorkspace.tsx`
   (tab `materials`) → `MaterialLibrary.tsx` (detail pane; **registration patch** adds
   `<SurfaceSample />`) → `SurfaceSample.tsx` / `surfaceMetadata.ts` → `resolveEngineeringMaterial()`
   → `getMaterialById()` (`new ui/src/offline/materials.ts`) → `data/knowledge/materials.json`;
   mass output: `cubeMass()` → `formatMass()` → `cube-mass` DOM node.
3. Reused the single material authority (no second density store) and the existing offline fallback
   (`fetchMaterials()` → `getAllMaterials()` when `/api/materials` is absent — no backend needed).

**review-changes** (graph tools unavailable → `git grep`/`git diff` fallback), reviewing the product
diff `1f637b3b..6d9b5a737` (4 files, +1215: `surfaceMetadata.ts`, `SurfaceSample.tsx`,
`SurfaceSample.test.tsx`, `registration.patch`):

- `SurfaceAppearance` interface body: **no** `density|mass|youngs|poisson|yield|ultimate|strength`
  term (programmatic scan: NONE).
- `EngineeringMaterial` interface body: **no** `roughness|metalness|baseColor|shader|texture|
  colorSpace` term (NONE).
- Both shipped sample records (`OWNED_STEEL`, `NVIDIA_METAL_PROVIDER`): no engineering key (NONE).
- `cubeMass(edgeMm, density)` takes no appearance/shader/texture argument (grep: false).
- Density flows only through `getMaterialById → resolveEngineeringMaterial → {engineering panel,
  cubeMass}`; `bindSurface()` keeps `appearanceId` separate from `materialId` + `materialRevision`.
- Verdict: no coupling defect found; the 19-test separation suite asserts the same invariants
  (`keys` of an appearance sample must not contain `density_kg_m3`, JSON-stringified sample must not
  contain it either).

## Reuse — pins inspected, decisions, terms

| Source at pinned revision | Verification | Terms | Decision |
|---|---|---|---|
| playwright `page.ts · locator` @ `bc164873` L770 | pin from the brief; API used for every evidence selector | MIT (playwright LICENSE, pinned rev) | **Used** for browser evidence selectors |
| playwright `tracing.ts · start` @ `bc164873` L48 | pin from the brief; `context.tracing.start({screenshots,snapshots})` → `trace.zip` (hash recorded, kept outside the repo per `.gitignore` `# Archives` policy) | MIT | **Used** — trace produced; screenshots + JSON are the committed evidence |
| npm `@sparticuz/chromium@138.0.2` → Chromium 138.0.7204.0 | `browser.version()` in JSON evidence; same fallback as 10.002/2.001/7.003/8.002 | MIT | **Environment only** — binary stays in `/tmp`, never committed |
| pint 0.25.3 | isolated `/tmp/venv11020` | BSD | **Independent comparison only** — no product dependency |
| `docs/reports/10.021/registration.patch` | `git apply --check` exit 0; applied in disposable worktree only | repo | **Replayed, not committed** — integrator owns `MaterialLibrary.tsx` |
| `docs/reports/2.002/analytic_oracle.py` | exit 0, convention match | repo | **Convention cross-check** |
| `data/knowledge/materials.json` / `getMaterialById` | read-only read of `MAT-AL-6061-T6` | repo | **Reused as the density authority** (same as 10.021) |

No third-party payload or binary enters this branch; evidence consists of this repository's own
screenshots, JSON and text (the Playwright trace stays session-local with its hash recorded).

## Changed paths (scope)

Scoped to the brief, all new, nothing else touched:

- `docs/reports/11.020/report.md` — this handoff.
- `docs/reports/11.020/return.json` — the return record (report-only commit).
- `docs/reports/11.020/calc-evidence.md` — independent mass/density calculations and comparison.
- `docs/reports/11.020/browser-evidence.mjs` — the evidence script (method, not a product test).
- `docs/reports/11.020/browser-evidence.json` — 22 assertions, 4 states, versions, console log.
- `docs/reports/11.020/01a…01b…02…03….png` — the four state screenshots.

(Playwright `trace.zip` — hash above, regeneration command in this report — is intentionally not
committed: `.gitignore` `# Archives` policy.)

## Reproduction and test counts

| Check | Command | Exit | Result |
|---|---|---|---|
| Preview state | `python3 -B scripts/plan.py --context 11.020` | 0 | PREVIEW ONLY, `product_sha: null` (documented above) |
| Input PR | `gh pr view 92` | 0 | OPEN at `539b05b6` |
| Registration applies | `git apply --check docs/reports/10.021/registration.patch` (worktree) | 0 | clean |
| Focused vitest | `vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/SurfaceSample.test.tsx` | 0 | **19 passed, 0 failed, 0 skipped** |
| Types (registration applied) | `node_modules/.bin/tsc --noEmit` | 0 | no diagnostics |
| Full suite | `vitest run --pool=forks --maxWorkers=1 --no-file-parallelism` | 0 | **23 files, 159 passed, 0 failed, 0 skipped** |
| Browser replay | `node browser-evidence.mjs` (env above) | 0 | **22 assertions, 0 failed**; 4 screenshots + JSON committed; trace produced (hash above), kept local per archive policy |
| Independent calc (pint) | `/tmp/venv11020/bin/python` script in `calc-evidence.md` §1 | 0 | 2.7000000000000006 g, assert <1e-9 pass |
| Independent calc (SI) | `python3` script in `calc-evidence.md` §2 | 0 | 2.7 g @6 s.f.; no-density → TypeError |
| Oracle convention | `python3 docs/reports/2.002/analytic_oracle.py` | 0 | `10_mm_cube_mass_kg=0.0078`, `mass_kg=0.2826` |
| Scope guard | `git diff --check 6515c4fb… HEAD` + `python3 -B scripts/repo_guard.py --base 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd --head HEAD --scope "docs/reports/11.020"` + `python3 -B scripts/agent_handoff.py --task 11.020 --base 6515c4fb… --target main` (run on the task branch after the evidence commit) | 0 | only `docs/reports/11.020/**` changed; results recorded in `return.json` checks |

Skips: **0** in both suites; no `TODO` counted as a pass.

## Remaining defects and limits

- **PREVIEW ONLY stands:** batch 10B has no published product, so `product_sha` for 11.020 stays
  null. This report-only return does not unblock product dispatch; the owner/integrator must finish
  10B (or supply the working SHA) before any batch-11 product edit.
- The local clone is **shallow (depth 1)**; ancestry across the PR92 ↔ main boundary could not be
  verified locally. PR #92 is OPEN against `main` per `gh` (head `539b05b6`); its mergeability was
  reported `UNKNOWN` by the API at replay time.
- The provider payload is still unavailable (release-asset host outside the allowlist) — the NVIDIA
  sample stays `eligible.preview: false` with visible fallbacks; 10.015 owns ingestion. This replay
  does not change that.
- One benign console message (Google Fonts blocked, see above); 0 page errors.
- The registration into `MaterialLibrary.tsx` was **not** committed anywhere in this PR — replayed
  only inside the disposable worktree. The integrator still owns that shared file.
- No `DEFECTS.md` F-number is claimed closed. No acceptance or approval is written by this job —
  acceptance remains the owner's `scripts/plan.py --accept` flow after a further independent look
  if the owner requires one beyond this replay.

## Exact integration steps for the reviewer/integrator

1. Read [`browser-evidence.json`](./browser-evidence.json); the session-local Playwright trace
   (`/tmp/evidence11020/trace.zip`, hash in this report) opens with `npx playwright show-trace` —
   states A–D must match the table above.
2. Rerun the focused suite and `tsc --noEmit` on the combined SHA after 10.021 lands (expected:
   19 focused / 159 total / 0 skips at that base).
3. Apply `docs/reports/10.021/registration.patch` only when the combined review accepts it; until
   then the sample is unreachable in the shipped UI (this replay used the patch in a throwaway
   worktree).
4. Keep appearance and engineering records separate in any future merge: never move density onto
   `SurfaceAppearance` or shading parameters onto `EngineeringMaterial`.
5. When batch 10B publishes, re-dispatch real batch-11 product work with `--base <owner SHA>`;
   this return is the report-only replay for 11.020.

## Continuation replay — 2026-12-24 (second agent session)

The original handoff above is preserved as written on 2026-12-20. This section records the
continuation session's independent re-run and the deltas since then.

**Context delta.** `python3 -B scripts/plan.py --context 11.020` now issues
`product_sha: 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (batch 11 active, `set: 11`,
`scope: docs/reports/11.020`, `inputs: 10.021`). The **PREVIEW ONLY** state quoted in the
original Dispatch paragraph is historical and no longer applies; the replay target and the
report-only scope are unchanged.

**Branch and PR delta.** PR #140 (`arena/5148c6de-szm-forge`, head
`83b79673a92c0458195471cb1410e180e658617d`) remains the original submission; its eight evidence
files were preserved by cherry-pick as `0f049f680` on `arena/c15c8de0-szm-forge` (base
`d460619d3`, current `origin/main`). The continuation return lives in the same
`docs/reports/11.020/` scope on that branch; no product file is edited. The superseding PR
carries this head and links #140 so the ID keeps exactly one open PR.

**Independent re-run (fresh environment, rebuilt from scratch by the second session).**
The first session's worktree and `/tmp` artifacts no longer existed, so the whole replay
environment was rebuilt: detached worktree at PR #92 head `539b05b6`, `npm ci`
(264 packages, CDN browser downloads skipped), `docs/reports/10.021/registration.patch` applied
(`git apply --check` exit 0) only inside that disposable worktree, Chromium 138.0.7204.0 from
npm `@sparticuz/chromium@138.0.2` with its AL2023 libs decompressed to `/tmp/al2023/lib`,
Vite dev server on port 3000.

| Check | Command | Observed (2026-12-24) |
|---|---|---|
| Browser replay | `LD_LIBRARY_PATH=/tmp/al2023/lib SZM_CHROMIUM_PATH=/tmp/chromium SZM_EVIDENCE_DIR=/tmp/evidence11020-recheck node browser-evidence.mjs` (from the worktree `new ui`) | exit 0 — **22 assertions, 0 failed**; state A `2.7 g` / `known`; state B `unknown` + `engineering material removed — density unknown`, appearance intact; state C four `map-fallback-*` badges, engineering byte-identical `2700 kg/m³` / `2.7 g`; state D round trip restored; acceptance regexes clean in A and C; 0 page errors, 1 console message (Google Fonts `ERR_CONNECTION_CLOSED`, benign) |
| Focused suite | `vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/SurfaceSample.test.tsx` | exit 0 — **19 passed, 0 failed, 0 skipped** |
| Full suite | `vitest run --pool=forks --maxWorkers=1 --no-file-parallelism` | exit 0 — **23 files, 159 passed, 0 failed, 0 skipped** |
| Types | `node_modules/.bin/tsc --noEmit` (registration applied) | exit 0, no diagnostics |
| pint calculation | script in [`calc-evidence.md`](./calc-evidence.md) §1, pint 0.25.3 in a fresh `/tmp/venv11020` | exit 0 — `2.7000000000000006 gram`, assert `< 1e-9` passed |
| SI arithmetic | script in [`calc-evidence.md`](./calc-evidence.md) §2 | exit 0 — `0.0027000000000000006 kg` = `2.7000000000000006 g`, `2.7 g` at 6 s.f.; `None * volume` → `TypeError` (no number fabricable) |
| Oracle convention | `python3 docs/reports/2.002/analytic_oracle.py` | exit 0 — `10_mm_cube_mass_kg=0.0078`, `mass_kg=0.2826` |
| Density authority | read `data/knowledge/materials.json` in the worktree | `MAT-AL-6061-T6` → `density_kg_m3: 2700`, source `Machine Creation KB Part 1` |

**Deliberately failing controls (measurement power).**

- *Wrong-density control:* mass at 7850 kg/m³ for the 10 mm cube computes to `7.85 g`, and
  `assert abs(7.85 - 2.7) < 1e-9` **fails as expected** — the 2.7 g result is specific to
  2700 kg/m³, not a constant that always passes.
- *Negative-assertion power control:* the acceptance regexes fire (`true`) on injected leaking
  strings (`density 2700 kg/m³` in the appearance panel, `metalness 1` in the engineering panel)
  and stay clean on the real panel texts — both DOM negative assertions can actually detect a
  coupling leak.

**Recheck evidence.** [`browser-evidence-recheck-20261224.json`](./browser-evidence-recheck-20261224.json)
(SHA-256 `f1394c2fb28dfdecb117cf8f3d1ddab8365d2a063e6d3bb96aab59af404e70ea`) is this session's
raw run (started `2026-12-24T17:54:43.100Z`, Chromium 138.0.7204.0, 22/22). Its state
screenshots came out **byte-identical** to the committed originals —
`01b` `23d9e43f6141091ac56cff18fd42d362136afd94d71bffb81bd8b0ffb34916b8` and
`02` `acc9f153d250c7f0a762bba9fea523cc5ca96f1ec17a970c8b0391eafaba8534`, matching
[`calc-evidence.md`](./calc-evidence.md) §6 — so no duplicate PNGs were added. The recheck
Playwright trace stayed session-local per the `.gitignore` `# Archives` policy, SHA-256
`1e6ef4d0ef372aef2f37b47434e2c3543ad93ef31bf917fb77299677f4ea4ab5`, regenerable with the
committed script.

**Acceptance rows.** The four brief criteria — `[C1]` mass proof, `[C2]` separate reviewer
repeats the separation, `[C3]` no inferred engineering property from visuals, `[negative]`
invalid case rejected with the last good state retained — are recorded as passing rows in
[`return.json`](./return.json) with the commands and observations from this re-run.

## Shared-file defect found by CI — proposed patch, not applied here

**Observation (2026-12-24).** PR #177's `tooling` workflow fails at
`python -B -m unittest scripts.test_dispatch scripts.test_finish scripts.test_returns
scripts.test_plan scripts.test_set_cycle scripts.test_forge_dev scripts.test_agent_handoff`
(exit 1). Every other required check on that head passes (`required-return`,
`repository-guard`, `verify-stack`, C++/React/Python pipeline, full Linux build).

**Reproducer (local, exit 1):**

```sh
python3 -B -m unittest scripts.test_set_cycle.CycleTests.test_dispatch_is_separate_from_review
# FAIL: AssertionError: 23 != 24  (scripts/test_set_cycle.py:104)
```

**Root cause.** `scripts/test_set_cycle.py` (added in `32d0db03d`, 2026-12-18) hardcodes
`text.count("working commit " + SOURCE) == 24` for `--set 11` / `--next`. `scripts/plan.py`
(later, `73d4f0b07`, 2026-12-21) substitutes a worker's full prompt with a
`Published return on main …` note whenever a **ready** return exists in the checkout. The
test was never reconciled with that feature. Consequence: *any* worker branch that carries a
ready `return.json` — which the return procedure requires before marking a PR ready — fails
this test in CI, and `main` itself will start failing it as soon as the first ready batch-11
return merges. Not caused by any 11.020 content: the failure reproduces from the mere
presence of `docs/reports/11.020/return.json` with `status: ready`.

**Measured matrix (full 63-test suite):**

| Tree | Patch | Result |
|---|---|---|
| `origin/main` `d460619d3` | none | **OK** (63 tests) |
| PR head `893cf255a` | none | **1 failure** (`23 != 24`) — reproduces CI |
| `origin/main` `d460619d3` | applied | **OK** (63 tests) — no regression on clean main |
| PR head `893cf255a` | applied | **OK** (63 tests) — failure resolved with the ready return present |

**Proposed patch (saved, not applied — 11.020 is report-only):**
[`test-set-cycle-ready-return.patch`](./test-set-cycle-ready-return.patch),
SHA-256 `59bd43ddbb4892ce7557320050217c97353b677a0b0cf4d374020ee198b56576`
(a first draft `620d2c62…` differed only by one unified-diff blank-context space, stripped
so `git diff --check` stays clean; the applied output is byte-identical and was re-measured).
It makes the expected count `24 - <ready batch-11 returns present>` and additionally asserts
`text.count("Published return on main") == <ready count>` (a stricter regression guard than
the original line). Verified: `git apply --check` clean on `origin/main` and on `893cf255a`;
reverse-apply (rollback) clean; full 63-test suite green in both trees after application
(disposable worktrees, nothing committed outside this report folder); final re-measurement
with the sanitized patch: `Ran 63 tests … OK`, exit 0.

**Recovery owner and exact steps (shared file — integrator applies, per
[docs/reports/README.md](../README.md) shared-patch protocol):** the 11B integration lead
(or the next agent with shared-write access) runs, from a clean control checkout:

```sh
git apply docs/reports/11.020/test-set-cycle-ready-return.patch
python3 -B -m unittest scripts.test_dispatch scripts.test_finish scripts.test_returns \
  scripts.test_plan scripts.test_set_cycle scripts.test_forge_dev scripts.test_agent_handoff   # expect OK, 63 tests
# commit the shared fix on an approved integration path, then re-run PR #177's checks
python3 -B scripts/finish.py 177                                             # expect ELIGIBLE once tooling is green
```

Until that lands, `finish.py 177` truthfully returns `REPAIR · … rerun affected checks for
tooling`; no failed or unrun check is recorded as passed anywhere in this return.
