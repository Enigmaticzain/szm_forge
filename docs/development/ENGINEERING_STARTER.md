# Engineering starter walkthrough (10.010)

A human-readable replay of the desktop engineering starter workflow against the **issued product**
(`1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` — the #86 merge commit this branch is based on) with
the **real local CAD service** — plus the measured before/after table for job 10.010. The
automated twin of this walkthrough is `new ui/tests/e2e/engineering-starter.spec.ts` (support:
`new ui/tests/e2e/support/starterMeasurements.ts`); run details, commands, counts and evidence
live in [`docs/reports/10.010/replay-log.md`](../reports/10.010/replay-log.md).

Design rules the replay follows: values are read from what the product **renders** (no store
injection), the successful solver is never stubbed, outbound cloud calls are blocked while the
local service stays reachable, every step that a missing control blocks is recorded as the
**first failed step** instead of being faked, passes / failures / skips are counted separately,
and the service-off case is split into its own explicitly selected run — never a silent skip.

## 1. One-time setup (this sandbox)

```bash
# 1) Branch under test (main control checkout, no separate worktree needed)
git checkout arena/1bf771ac-szm-forge          # base 1f637b3bc (#86)

# 2) UI deps (skip puppeteer's browser download — its CDN is unreachable here)
cd "new ui" && PUPPETEER_SKIP_DOWNLOAD=1 npm ci

# 3) CAD service (Python 3.11 venv; cadquery is not installable here — the
#    mesh kernel below is the honest target and matches CI, which also runs
#    cadquery-less)
cd .. && python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn numpy trimesh shapely manifold3d
.venv/bin/uvicorn cad_service.main:app --host 127.0.0.1 --port 8010 &
curl -s localhost:8010/cad/health   # {"status":"healthy","kernel":"manifold",…}

# 4) Serve the UI — Playwright's webServer starts `npm run dev` itself
#    (port 3000, reuseExistingServer outside CI). For the packaged run use
#    `npx vite preview --port 3000 --strictPort --host 127.0.0.1` instead.
```

Chromium for Playwright (the Playwright CDN is unreachable in this sandbox):
`npm install --no-save @sparticuz/chromium@137.0.1`, call its `executablePath()` → `/tmp/chromium`
(193 MB, Chromium 137.0.7151.0), extract `bin/al2023.tar.br` → `/tmp/nss-libs/lib` (NSS/NSPR
libs the binary needs), and — so the *existing* specs that don't read `SZM_CHROMIUM_PATH` also
launch — symlink it into Playwright's expected location:

```bash
mkdir -p ~/.cache/ms-playwright/chromium_headless_shell-1234/chrome-headless-shell-linux64
ln -sf /tmp/chromium ~/.cache/ms-playwright/chromium_headless_shell-1234/chrome-headless-shell-linux64/chrome-headless-shell
touch ~/.cache/ms-playwright/chromium_headless_shell-1234/INSTALLATION_COMPLETE
```

Always run the tests with:

```bash
export LD_LIBRARY_PATH=/tmp/nss-libs/lib SZM_CHROMIUM_PATH=/tmp/chromium
```

## 2. Run the replay

```bash
cd "new ui"
export LD_LIBRARY_PATH=/tmp/nss-libs/lib SZM_CHROMIUM_PATH=/tmp/chromium
export SZM_STARTER_REVISION=$(git rev-parse HEAD)
export SZM_STARTER_EVIDENCE_DIR="$PWD/../../docs/reports/10.010/evidence/strict"

# 1) required release command (connected; gates record in default mode,
#    hard-fail with SZM_STARTER_STRICT=1)
SZM_STARTER_STRICT=1 node_modules/.bin/playwright test \
  tests/e2e/engineering-starter.spec.ts --project chromium

# 2) combined replay with the surrounding suite (all e2e specs)
SZM_STARTER_STRICT=1 node_modules/.bin/playwright test --project chromium

# 3) service-off degradation — stop uvicorn, start the dev server with the
#    backend flag, then run only the degradation test:
#    pkill -f "uvicorn cad_service.main"
#    (restart) VITE_ENABLE_BACKEND=true npm run dev
SZM_STARTER_SERVICE_OFF=1 node_modules/.bin/playwright test \
  tests/e2e/engineering-starter.spec.ts --project chromium -g "degradation"

# 4) packaged build — serve the committed dist and point Playwright at it
npx vite preview --port 3000 --strictPort --host 127.0.0.1 &
SZM_PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 SZM_STARTER_STRICT=1 \
  node_modules/.bin/playwright test tests/e2e/engineering-starter.spec.ts --project chromium
```

Exit summaries from the recorded runs (all at `1f637b3bc`, evidence in
`docs/reports/10.010/evidence/`):

| # | Mode | Result |
|---|---|---|
| 1 | required command, **strict**, connected | **3 passed, 1 skipped, 1 failed** — T1 fails the release verdict at first failed step **S3** (9 passed / 5 failed / 0 blocked inside T1); T3 is the counted env-split skip |
| 2 | combined suite, **strict**, connected (10 tests) | **8 passed, 1 skipped, 1 failed** — the 5 surrounding specs pass; only T1's release verdict fails |
| 3 | combined suite, default (10 tests) | **8 passed, 2 skipped, 0 failed** — T1 records 9 passed / 0 failed / 5 blocked with the first blocked step S3 |
| 4 | **service off** (`SZM_STARTER_SERVICE_OFF=1`, uvicorn stopped, `VITE_ENABLE_BACKEND=true`) | **1 passed** — F0–F3 all pass: probe unreachable, bridge `UNREACHABLE`, edit 42 mm saved, local assistant reply |
| 5 | **packaged** (`dist/index.html` via `vite preview`), strict | **3 passed, 1 skipped, 1 failed** — same release verdict as run 1 (9/5/0, first failed S3); the controls exist in the shipped artifact too |

Strict-mode failure (verbatim, the gate chain's first failed step):

```
first failed step: S3 — open the example from the File dialog · missing control on this build;
input 3.002 is not integrated · owner: Desktop onboarding engineer ·
CAD service: reachable at http://127.0.0.1:8010 (backend=manifold, exact_brep=false) ·
tested revision: 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5
```

Default-mode annotation: the same text as a counted `blocked` outcome (plus the
`degradation-not-selected` annotation for T3), and a `blocked-outbound-origins` attachment
listing `https://fonts.googleapis.com` — the only outbound origin the app attempted; all cloud
calls were aborted by the context route while `http://127.0.0.1:*` (CAD service, app origin)
stayed allowed.

## 3. The walkthrough, step by step (normal controls)

Steps marked **gated** are blocked on the issued product: the control does not exist there yet
(the input that would provide it is named), so the replay records it as the first failed step.
Everything else was executed and measured — values in **bold** are from
`evidence/strict|default|packaged/`.

1. **Empty profile → app.** No cookies, no stored origins. Served entry digest recorded
   (dev `837ec2b6ad79ab66…`, packaged `36f8190d107f5435…` = sha256 of the committed
   `dist/index.html`); the `ui-build-identity` chip is **not displayed on this build**, so the
   tested-revision label (`1f637b3bc…`) + digest carry provenance instead. Status chip reads
   **`BACKEND LIVE`** — by design: `BackendContext` reports the always-ready in-browser engine
   (`engineAvailable = true`), not the remote service.
2. **Command Center (TOOLS & AI → CMD CENTER).** "Backend bridge" reads **`OFFLINE MODE`** in
   the default environment (the remote probe is only enabled by `VITE_ENABLE_BACKEND`); the
   test's direct probe of `127.0.0.1:8010/cad/health` answers **reachable
   (backend=manifold, exact_brep=false)**. Outbound `fonts.googleapis.com` is blocked by the
   test context; the local service stays allowed.
3. **Open the example project** (File → *Open example project*) — **gated** [3.002, Desktop
   onboarding engineer]. Strict mode stops here: *first failed step: S3* (above).
4. **Two blocks, physical 10:1 before any edit** (reachable path: CREATION MODULES → GEOMETRY →
   MESH → Block → SPAWN twice, second spawn's *SET INITIAL SIZE* WIDTH (X) = 10).
   COMPONENT DESIGN inspector: large = **100.0 mm**, primitive = **10.0 mm** → ratio
   **10.0000 :1**.
5. **Pick a material with a known density** (FULL BODY & MATERIALS → *Steels & Alloys* →
   BOM part → catalogue card): the 10 mm primitive gets **AISI 1020 Steel**
   (**7870 kg/m³**, card + BOM both show it, saved as `m1`); the reachable-controls test
   assigns **Al 7075-T6** (**2810 kg/m³**) to the large block (saved as `m2`). A fresh
   catalogue mount opens on the default category, so the replay clicks *Steels & Alloys*
   before counting.
6. **Inspector mass / assistant mass** — **gated** [3.003 Part evidence + Material combobox;
   4.002 part picker + *Recalculate with current inputs*]. Expected when integrated: mass =
   volume × density exactly as displayed, and the assistant answer equals the inspector value.
   As a stand-in proof the reachable path cross-checks the UI-entered numbers against the real
   service: **10 mm @ 7870 kg/m³ → 7.87 g (real kernel)**.
7. **Edit the primitive, expect the mass change, ask again** — supported edits are reachable:
   primitive 10 → **20 mm** → ratio **5.0000 :1**; the release test edits the large block
   100 → **200 mm** (persisted). The mass ×2 check and the updated assistant answer are
   **gated** with steps 5–6 [same inputs]; expected: volume ×2 → mass ×2, second answer matches.
8. **Save → reopen in a fresh profile.** Downloaded documents: release test
   **200 / 10 mm** + `m1`; reachable test **100 / 20 mm** + `m2`. Reopened inspector shows the
   same widths, and the assigned material card + BOM row both reappear (**AISI 1020 Steel ×2**
   after the category click) — values survive.
9. **Gear study** (CREATION MODULES → MECHANICAL): G4 = 48T → **240 RPM** (6:1); set
   *Output gear teeth (G4)* = 32 → **360 RPM** (4:1); reload → still **360 RPM**. The
   *Compare ratio* baseline/preview (240 vs 360 pinned) is **gated** [5.003].
10. **M8 thread section** — **gated** [6.003, *Inspect thread axial section* →
    `measured-pitch`]. Expected: **1.2500 mm** measured pitch.
11. **Failure case — service off** (uvicorn stopped; dev server restarted with
    `VITE_ENABLE_BACKEND=true`; own run with `SZM_STARTER_SERVICE_OFF=1`): the test's probe
    fails (`fetch failed`), the bridge row shows **`UNREACHABLE`** with detail
    *Backend answered HTTP 500 Internal Server Error* (vite's `/api` proxy has nothing behind
    it), and editing stays intact — spawn, WIDTH → **42 mm**, save yields **42 mm**; the
    assistant still replies locally. The chip keeps reading `BACKEND LIVE` (in-browser engine
    by design) — the bridge row is the remote truth on this build.
12. **Direct service check (anti-stub):** `POST :8010/cad/mass-properties` for a 10 mm cube at
    7800 kg/m³ → **0.0078 kg = 7.8 g** (expect 0.0078), doubled 10×10×20 → **0.0156 kg**,
    method **mesh_integration**, kernel **manifold**, rel. error ≤ 1e-3. This is the proof of
    the brief's *explicit 10 mm steel primitive → 7.8 g* (the UI catalogue has no 7800 kg/m³
    steel — its AISI 1020 is 7870 → 7.87 g, recorded separately at step 6).
13. **Negative control — hide one action.** The test removes the *Save project file* action and
    re-evaluates the gate: it turns **red** at **N1** — *first failed step: N1 — save the
    project from the File dialog … owner: independent desktop tester* — proving the gate is a
    real control check, not a formality.

## 4. Measured before/after table (10.010)

**Before** = issued product `1f637b3bc` (#86), executed 2026-12-18 (values from
`docs/reports/10.010/evidence/`). **After** = expected once inputs 3.002/3.003/4.002/5.003/6.003
are integrated by the Set integrator — expectations from the input plans, *not* claimed as run.

| # | Check | Before — issued product (measured) | After — inputs integrated (expected) |
|---|---|---|---|
| 1 | Open example from File dialog | **BLOCKED — first failed step S3**, control absent [3.002] | Example opens, toast *Mixed-unit example opened* |
| 2 | 10:1 width ratio before edit | **10.0000 :1** (100.0 / 10.0 mm, spawned blocks) | 10 :1 via example parts (100 mm block / 10 mm cube) |
| 3 | Material with known density | **AISI 1020 Steel** 7870 kg/m³ on the primitive (`m1`); **Al 7075-T6** 2810 kg/m³ on the large block (`m2`) | Same + inspector density shown |
| 4 | Inspector mass = volume × density | BLOCKED — Part evidence region absent [3.003]; stand-in real-kernel check **7.87 g** for 10 mm @ 7870 | Displayed mass equals mm³ × kg/m³ × 1e-6 (self-checked in spec) |
| 5 | Assistant answers the mass locally | BLOCKED — part picker / recalculate absent [4.002] | Answer equals inspector mass (± display rounding) |
| 6 | Edit → expected mass change → updated answer | Edits reachable: **10 → 20 mm → 5.0000 :1**, **100 → 200 mm** persisted; mass ×2 + updated answer BLOCKED [3.003/4.002] | Volume ×2 → mass ×2; second answer matches new mass |
| 7 | Save / reopen keeps values | **200 / 10 mm + m1** and **100 / 20 mm + m2** saved and reopened; material card + BOM reappear | Same, plus mass re-read after reopen |
| 8 | Gear outputs 240 vs 360 RPM | **240 RPM** (48T, 6:1) → **360 RPM** (32T, 4:1), survives reload; *Compare ratio* gated [5.003] | Same + compare baseline 240 / preview 360 |
| 9 | M8 section measured pitch | BLOCKED — section control absent [6.003] | `measured-pitch` = **1.2500 mm** |
| 10 | Build identity from empty profile | Identity chip **not displayed**; served digest **837ec2b6…** (dev) / **36f8190d…** (packaged) recorded instead | Identity chip appears (or digest remains the provenance) |
| 11 | Backend status capture | Chip **`BACKEND LIVE`** (always-ready engine); bridge **`OFFLINE MODE`** (default env); probe **reachable, manifold** | Bridge shows LIVE when a real backend answers `/api/status` |
| 12 | Service off → unavailable + editing intact | Probe **fetch failed**; bridge **`UNREACHABLE`** + *Backend answered HTTP 500*; edit **42 mm** saved; local assistant reply | Same |
| 13 | Real solver, no stubbing | **0.0078 / 0.0156 kg** (= **7.8 g** for the 10 mm steel primitive at 7800 kg/m³), `mesh_integration`, rel. err ≤ 1e-3 | Same (kernel upgrades to exact B-REP where cadquery exists) |
| 14 | Cloud blocked, local allowed | `fonts.googleapis.com` aborted; `127.0.0.1:8010` served | Same |
| 15 | Hidden action → red control | Gate **RED at N1** when *Save project file* is hidden | Same (control remains load-bearing) |

## 5. What "blocked" means here

`gateControl()` waits for the control; if it is missing it records `step / input / owner /
revision` and, in default mode, records a counted `blocked` outcome with that annotation and
skips the rest of the success path (the first blocked step is S3 — File → example — because
every later input-dependent step sits behind it). In `SZM_STARTER_STRICT=1` the same condition
fails the test with the identical message, so **missing controls can never pass a release run**,
and the service-off test is a separate, explicitly selected run — an unselected degradation run
is still counted and annotated, never silent. No store injection, no mocked solver, no silent
pass: T4 posts to the real service, T2/T3/T1 read rendered values only, and the negative control
(N1) fails on purpose to prove the gate can fail.
