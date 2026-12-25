# 11.005 · Replay mixed units and USD export — replay record

**Status: replay complete; independent-reviewer acceptance (check C2) not run.** This file is the
execution record for `return.json`. It supersedes the earlier blocked checkpoint in PR #123
(head `b67b346130e13e50185b1fea537e7637dff97aee`, still open/draft and preserved as history),
which recorded that no product SHA had been issued in the then-shallow preview checkout.
The issued brief for this batch explicitly supersedes the "wait for a 10B receipt" instruction,
so this replay was run on the issued development source instead of waiting.

## Revisions (kept distinct, per brief)

| Identity | SHA | Role |
|---|---|---|
| Issued Set 11 product source | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` | Product worktree used for every browser/unit run below (`git worktree add --detach /tmp/product-11005 6515c4fb…`) |
| Prior Linux package build | `b820db30d80e690c9a2c93386ebfff835a00dc05` | Historical package only; not used for this replay, not conflated with the product SHA |
| Report PR base (current `main` when this branch was cut) | `d460619d3b59452c34334a6e7846a3cb313b80fb` | Branch point of this report PR |
| `new ui` tree at product SHA | `a244f8256477658c577244c7508f7f169d6235e9` | `git rev-parse 6515c4fb…:"new ui"` |
| `new ui` tree at report base | `a244f8256477658c577244c7508f7f169d6235e9` | Identical tree (`git diff 6515c4fb… d460619… -- "new ui"` is empty). The browser replay therefore tested byte-identical UI code to this PR's base; all report changes are confined to `docs/reports/11.005/`. |

Dispatcher resolution (after `git fetch --unshallow`):

```sh
python3 -B scripts/plan.py --check        # exit 0: 252 workers / 105 sets verified
python3 -B scripts/plan.py --context 11.005
# product_sha = 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd, replay_only = false,
# note: "Start now on the issued development source … Never wait for a separate receipt."
python3 -B scripts/plan.py --prompt 11.005   # exit 0, embeds this brief
```

## Environment and browser substitution (recorded, not hidden)

This sandbox has no preinstalled browser and egress is restricted to
`github.com`, `codeload.github.com`, `api.github.com`, `registry.npmjs.org`, `pypi.org`,
`files.pythonhosted.org`. Consequences measured during setup:

- `curl -I https://cdn.playwright.dev/…` → `curl: (35) OpenSSL SSL_connect: SSL_ERROR_SYSCALL`
  (the stock Playwright browser CDN is unreachable), and
  `curl -I https://storage.googleapis.com/…` → same SSL reset.
- `deb.debian.org` is also unreachable (`apt-get update` failed to fetch indexes), so the
  system `libnss3`/`libnspr4` needed by an npm-bundled Chromium could not be apt-installed.

The live-browser replay therefore used, transparently:

- Chromium `158.0.8127.0` from the npm-registry package `@sparticuz/chromium@158.0.1`
  (installed under `/tmp`, never in the product tree) as Playwright's `executablePath`,
  driven by the **product's own** Playwright (`playwright --version` → `1.62.1`;
  `playwright-core` package in the locked tree → `1.52.0`). A throwaway probe confirmed
  `chromium.launch({executablePath})` + role locators work with this binary.
- Minimal locally compiled stub shared libraries for the only three unresolved sonames
  (`libnspr4.so`, `libnss3.so`, `libnssutil3.so`). `nm -D` on the Chromium binary shows it
  imports only ~37 NSS/NSPR symbols (certificate-store functions). The stubs return
  `NULL`/failure for certificate APIs and implement `PR_Init`/`PR_Now` trivially. The app
  under test is served over plain `http://localhost:3000`, so no TLS path is exercised;
  the stubs never touch geometry, units, or file formats.
- The stock `playwright.config.ts` was not edited. A disposable config
  (`replay-playwright.config.ts` in this folder) only adds `launchOptions.executablePath`
  and `--no-sandbox`; everything else matches the product config.
- `npm ci` was run with `PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1`
  (264 packages, exit 0). The CAD backend at `127.0.0.1:8010` was not running, so Vite
  logged `ECONNREFUSED … /cad/mass-properties` proxy errors during page load; the offline
  geometry/import/export path exercised by this task does not depend on that service and
  both specs passed regardless. This is an environment limit, recorded here rather than
  silently omitted.

Exact browser commands (in the disposable product worktree at `6515c4fb…`, under `new ui/`):

```sh
PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm ci --no-audit --no-fund   # exit 0, 264 pkgs

LD_LIBRARY_PATH=/tmp/nssstub CHROMIUM_EXECUTABLE_PATH=/tmp/chromium \
REPLAY_11005_OUT=/tmp/replay11005-out \
node_modules/.bin/playwright test tests/e2e/replay-11.005.spec.ts --project chromium --config=playwright.11005.config.ts
# exit 0 — 1 passed (20.9s). Script preserved as replay-11.005.spec.ts in this folder.

LD_LIBRARY_PATH=/tmp/nssstub CHROMIUM_EXECUTABLE_PATH=/tmp/chromium \
node_modules/.bin/playwright test tests/e2e/cad-units-usd.spec.ts --project chromium --config=playwright.11005.config.ts
# exit 0 — 1 passed (19.8s), the issued product spec, unmodified.
```

The USDA downloaded by the issued spec is **byte-identical** to the USDA from the extended
replay (`sha256 417e93875e9c686bd4499ab6191da85d464cc7f06a6bfdaaf61205f97ae2c346` for both),
so the extended spec (which adds the negative controls) did not alter the export.

## Live-browser flow and measured values

Extended replay (`replay-11.005.spec.ts`), run 2026-12-24 (sandbox clock), Node v22.22.3:

1. Geometry workspace → MESH → Block → SPAWN creates `Box 1` (default 100×100×100).
2. Inspector POS X (always presented in mm) set to `50`, Tab → input shows `50.0`.
3. Import `node_modules/occt-import-js/test/testfiles/cube-10x10mm/Cube 10x10.stp`
   (occt-import-js 0.0.23) via IMPORT/ADD → ADD TO SCENE → toast `Imported STEP: 1 solid…`.
4. Save project file → parsed JSON (`artifacts/project-saved.szm-project.json`,
   sha256 `8aa6421bb4a5ba535ed00ed94edbc5bcf94240ca4ab2bdfd3a9598465df30d7d`) contains:
   - `Box 1`, id `obj_1798133914454`, `lengthUnit: "mm"`, size `{100,100,100}`,
     position `{x:50,y:0,z:0}` — **100 mm remains 100 mm in storage**.
   - `Cube 10x10`, id `import_1798133916138`, `lengthUnit: "m"`,
     size `{0.009999999776482582 ×3}` (≈0.01 m; float32 residue 2.3e-10), position 0 — **10 mm stored as metres**.
5. Negative controls (below) — re-saved semantics deep-equal to step 4.
6. Page closed; fresh browser page/context reopened the saved project file.
   Both parts visible by name; re-saved semantics deep-equal, **same stable IDs**
   (`obj_1798133914454`, `import_1798133916138`).
7. EXPORT USD → downloaded USDA (`artifacts/export-11.005-browser.usda`, 3.1 KiB,
   sha256 `417e93875e9c686bd4499ab6191da85d464cc7f06a6bfdaaf61205f97ae2c346`).

Raw browser observations: `artifacts/replay-observations.json`.
One failed attempt is preserved in the run history: the first extended run failed only on
expecting the POS X input to read `"50"`; the inspector renders `"50.0"`. Fixed in the
replay spec (not in product code) and re-ran green; the product was never edited.

## Negative controls (invalid inputs leave prior content unchanged)

All four ran in the live browser against the saved two-part project; after them, a fresh
"Save project file" download was parsed and deep-compared (ids, names, types, lengthUnit,
size, position) with the pre-control semantics — exact equality held
(`artifacts/replay-observations.json`: `beforeNegativeControls` == `afterNegativeControls`).

| Control | Action | Observed rejection | State after |
|---|---|---|---|
| A. Cleared/invalid edit | POS X filled with `""`, Tab | Inspector reverts to `50.0` (NaN edits are ignored in `handlePositionInput`) | position x remains 50 mm |
| B. Corrupt project open | Project-file input set to `{"bodyParts": 123, not json` | Alert: *"Could not open project file: Saved project was corrupted. Select a valid project JSON file. The active project remains unchanged; the previous recovery snapshot was preserved."* | both parts unchanged |
| C. Corrupt STEP import | `corrupt.stp` (garbage bytes) → ADD TO SCENE | Toast: *'Import failed: "corrupt.stp" is not a valid STEP file (missing ISO-10303-21 header).'* | no part added; prior parts unchanged |
| D. Cancelled STEP import | Valid `Cube 10x10.stp` selected, then dialog **CANCEL** (no ADD TO SCENE) | Dialog closes, nothing imported | prior parts unchanged |

A "stale edit" beyond control A (e.g. submitting a superseded revision) has no distinct
user gesture in this build's inspector; control A is the invalid-edit path the product
actually exposes, and is recorded as such rather than claimed more broadly.

## Independent USDA inspection (no product code)

`parse_usda_11_005.py` (this folder, Python stdlib only) parses the downloaded USDA text,
converts stage values by `metersPerUnit`, derives per-prim sizes from both `extent` and
`point3f[] points` bounds, and cross-checks the stored project values after applying each
part's `lengthUnit`. Output: `artifacts/parsed-values.json`.

```sh
python3 docs/reports/11.005/parse_usda_11_005.py \
  docs/reports/11.005/artifacts/export-11.005-browser.usda \
  docs/reports/11.005/artifacts/project-saved.szm-project.json \
  --out docs/reports/11.005/artifacts/parsed-values.json
# exit 0 — OVERALL PASS (11/11 checks)
```

Measured (tolerance 1e-6 m unless stated; USDA numbers are written at 6 significant digits):

| Check | Observed | Expected |
|---|---|---|
| `metersPerUnit` | `1` (exact) | `1` — metre stage |
| `Box_1` size from extent | `[0.1, 0.1, 0.1]` m | `[0.1, 0.1, 0.1]` m (100 mm) |
| `Box_1` size from points bounds | `[0.1, 0.1, 0.1]` m | `[0.1, 0.1, 0.1]` m |
| `Box_1` translate | `[0.05, 0, 0]` m | `[0.05, 0, 0]` m (50 mm move) |
| `Cube_10x10` size from extent | `[0.01, 0.01, 0.01]` m | `[0.01, 0.01, 0.01]` m (10 mm) |
| `Cube_10x10` size from points bounds | `[0.01, 0.01, 0.01]` m | `[0.01, 0.01, 0.01]` m |
| `Cube_10x10` translate | `[0, 0, 0]` m | `[0, 0, 0]` m |
| Stored↔USDA cross-checks (×4) | manual 100 mm×0.001 / 50 mm×0.001; imported 0.009999999776 m | agree within 1e-6 m |

Deliberately failing control for the parser: a mutated USDA copy with the
`Cube_10x10` extent scaled ×1000 (`(±5, 0…10, ±5)`) makes the parser exit **1** with
`FAIL … observed=[10.0, 10.0, 10.0] expected=[0.01, 0.01, 0.01]` and `OVERALL FAIL`,
while all other checks still pass — the parser is not a rubber stamp.

Regression (offline unit suites at the issued product, `new ui/`):

```sh
node_modules/.bin/vitest run \
  src/offline/usdExport.test.ts src/offline/mixedUnitExample.test.ts \
  src/offline/projectPersistence.test.ts src/offline/viewportUnits.test.ts \
  src/components/BodyDesign/ComponentDesignView.units.test.tsx \
  src/components/BodyDesign/ComponentDesignView.units.retained48.test.tsx \
  --pool=forks --maxWorkers=1 --no-file-parallelism
# exit 0 — 6 files, 89/89 tests passed (7.5s)
```

## Scope and remaining limits

- Report-only: this PR touches only `docs/reports/11.005/`. No product code, tests,
  fixtures, registries, or shared files were edited (the disposable product worktree's
  temporary spec/config/build outputs were never committed; per-run part IDs are
  timestamp-derived, so a re-run will mint different IDs but the same units/geometry —
  the USDA itself was byte-identical across the two browser runs in this session).
- Not run: (i) independent-reviewer acceptance (C2) — no separate reviewer identity is
  available in this session and the author must not self-approve; the Python parser above
  is same-agent independent-tool evidence, explicitly not a substitute reviewer.
  (ii) The CAD backend service (`127.0.0.1:8010`) was down (proxy ECONNREFUSED noted
  above); the offline path under test does not use it, but a backend-backed run remains
  for the reviewer/CI. (iii) No physical/USD-viewer rendering check was made; USDA was
  verified by text parsing, not by opening it in usdview/Blender.
- Previous blocked evidence (PR #123) is preserved by link and summarised above; nothing
  from it is marked passed retroactively — every row in `return.json` was re-measured.

## Handoff

- Export bytes: `artifacts/export-11.005-browser.usda` (sha256 above).
- Parsed values: `artifacts/parsed-values.json`; parser: `parse_usda_11_005.py`.
- Browser observations: `artifacts/replay-observations.json`; saved project:
  `artifacts/project-saved.szm-project.json`.
- Next owner: independent reviewer (replay the two Playwright commands and the parser on
  the stamped head, confirm C2), then the delegated integrator via
  `python3 -B "$CONTROL/scripts/finish.py" <PR>` — see `return.json` `next_owner`/`resume`.
