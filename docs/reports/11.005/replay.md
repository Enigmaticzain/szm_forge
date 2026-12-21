# 11.005 · Replay mixed units and USD export

**Status: blocked — module-level replay complete and verified; live-browser DOM replay and
independent-reviewer acceptance not run (see “Not run” below).** This file is the execution
record for `return.json`. It supersedes the blocked checkpoint in PR #123
(`return.prior-pr123.json` / `replay.prior-pr123.md`, preserved in this directory), whose blocker
(“batch 11 has no issued product SHA”) is now resolved: the issued Set 11 source is
`6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`.

## Revisions (kept distinct)

| Identity | SHA | Role |
|---|---|---|
| Issued Set 11 product (`base`/`tested`) | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` | Product worktree used for every run below |
| Prior Linux package build | `b820db30d80e690c9a2c93386ebfff835a00dc05` | Not executed; app-tree identity checked only |
| Control / report branch base | `d460619d3b59452c34334a6e7846a3cb313b80fb` (`origin/main` at start) | Report commits land here; supersedes PR #123’s branch |

App-tree identity (empty diffs, recorded 2026-12-21):

```sh
git diff --stat 6515c4fb… HEAD -- src webui tests cad_service ai_service "new ui/src" "new ui/tests" "new ui/package.json" "new ui/package-lock.json"   # empty
git diff --stat 6515c4fb… b820db30… -- src webui tests cad_service ai_service "new ui/src" "new ui/tests"                                                  # empty
```

Only planning/`scripts/` files differ between these revisions; no application source does.

## Product path exercised

The brief asks for the live browser project path. In this sandbox no browser engine could be
obtained (see “Not run”), so the replay drove — in Node via Vitest, at the issued revision — the
exact product modules the browser UI calls, at the same call sites:

- File → Open example: `ModernApp.tsx:173` → `mixedUnitExample.buildMixedUnitExample`
  (`buildManualBlock`, `stepBytesToCubePart` → `stepImport.parseStepBytes`, OCCT WASM).
- Save project file: `ProjectContext.tsx:1287` / `ModernApp.tsx:806` → `projectPersistence.encodeProjectFile`.
- Reopen: `projectPersistence.decodeProjectFile` (strict, validates before any state replacement).
- EXPORT USD: `TopCommandBar.tsx:143-145` → `usdExport.sceneToUsda(bodyParts, …)` + `downloadUsda`.

Scenario numbers are the product’s own e2e numbers (`cad-units-usd.spec.ts`,
`open-example.spec.ts`): manual block POS X edited to 50 (mm frame); imported STEP cube moved
+50 mm (display POS X 100 → 150, stored 0.100 → 0.150 m). Driver: `replay11005.test.ts`
(archived here; copy into `new ui/src/offline/` in a product worktree at `6515c4fb…` and run).

## Measured results (export bytes)

Artifacts: `export.usda` (3187 bytes, SHA-256
`3e5537bc6381b5f73cab43f1dcf5edc56bee77848b14fd356b7ef95528365806`),
`project.szm-project.json` (2947 bytes, SHA-256
`d3585216c7afc93be3154f4c4363850b705a8c2eafa2a640e99fe5a337d0f5f8` — contains fresh occurrence
IDs and `savedAt`, so this digest changes per run; the USDA prim names/values do not),
`summary.json`, `parsed-values.json`, `openusd-oracle.json`.

| Observation | Expected | Observed |
|---|---|---|
| STEP fixture digest | owned 10 mm cube | `469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a` (5868 B) = `EXAMPLE_STEP_SHA256` |
| Manual block stored | 100 mm, unit `mm` | size `{100,100,100}`, `lengthUnit:"mm"`, position.x `50` (mm) |
| Imported cube stored | 10 mm = 0.01 m, unit `m` | size `0.009999999776482582`³ (float32), `lengthUnit:"m"`, position.x `0.15` m |
| IDs save → reopen | unchanged | `occ_5cc4973f-a217-450d-b5d1-6a4e7f3ac26d`, `occ_872e95d7-efc2-464c-b2bf-824d7d9f3b90` identical before/after |
| USD `metersPerUnit` | 1 (metres) | `1` (text parse and OpenUSD `GetStageMetersPerUnit` both 1.0) |
| Manual prim `/Scene/Manual_Block_100_mm` | 100 mm → 0.1 m; 50 mm edit → 0.05 m | extent size `[0.1,0.1,0.1]` m, points bounds `[0.1,0.1,0.1]` m, translate `(0.05,0,0)` m |
| Imported prim `/Scene/Imported_Cube_10_mm` | 10 mm → 0.01 m; +50 mm move | extent/points `[0.01,0.01,0.01]` m, translate `(0.15,0,0)` m = 0.10 + 0.05 |
| OpenUSD world bounds (`usd-core 26.11`, `BBoxCache.ComputeWorldBound`) | same metres | manual size `0.10000000149011612` m @ translate `0.0500000007` m; imported `0.009999999776482582` m @ `0.150000006` m (float32 epsilons ≤ 7.5e-9 m) |
| Deliberately failing control | wrong expectation must fail | “imported extent == 0.1 m” correctly **failed** against the parsed 0.01 m |

Tolerance: 1e-4 m (0.1 mm) in `parse_usda.py`; observed errors are ≤ 7.5e-9 m.

Negative controls (each rejected; decoded prior-content hash unchanged after every one):

| Case | Result |
|---|---|
| Junk STEP bytes → `stepBytesToCubePart` | rejected: “STEP file is truncated (missing END-ISO-10303-21 footer).” |
| Corrupt packaged sample (junk fetch) → `buildMixedUnitExample` | rejected: “not a valid ISO-10303-21 file” |
| Failed/cancelled sample fetch (HTTP 404) | rejected: “Example STEP unavailable (HTTP 404).” — at module level the build throws before the caller replaces anything |
| Corrupt project JSON → `decodeProjectFile` | rejected: “Saved project was corrupted…” |
| Future schema v999 | rejected: “schema v999 unsupported” |
| Duplicate part ID (tampered/stale edit) | rejected: “Missing or duplicate ID at bodyParts[1].” |

Regressions at `6515c4fb…` (Node 22, `npm ci`, Vitest): `mixedUnitExample` (13) +
`usdExport` (15) + `viewportUnits` (24) + `projectPersistence` (27) + `stepImport` (22) =
**101 passed**, including the product’s own “keeps a real 10 mm STEP control at 0.010 m through
project save/reopen and USD export”. Vite dev server at the issued revision also serves
`HTTP 200` on `/` (493 ms ready) — serving only, no DOM interaction.

## Replay commands

```sh
# issued product worktree
git worktree add --detach /tmp/szm-11005-product 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd
cd "/tmp/szm-11005-product/new ui" && npm ci
cp docs/reports/11.005/replay11005.test.ts src/offline/replay11005.test.ts   # from a report checkout
REPLAY_OUT=/tmp/replay11005-out ./node_modules/.bin/vitest run src/offline/replay11005.test.ts --pool=forks --maxWorkers=1 --no-file-parallelism
./node_modules/.bin/vitest run src/offline/mixedUnitExample.test.ts src/offline/usdExport.test.ts src/offline/viewportUnits.test.ts src/offline/projectPersistence.test.ts src/offline/stepImport.test.ts --pool=forks --maxWorkers=1 --no-file-parallelism
python3 -B docs/reports/11.005/parse_usda.py docs/reports/11.005/export.usda
python3 -m pip install --target /tmp/usdcore usd-core   # independent OpenUSD reader (PyPI)
USDCORE_PATH=/tmp/usdcore python3 -B docs/reports/11.005/read_usd_oracle.py docs/reports/11.005/export.usda
```

Skills: `szm-feature-reconstruction` (traced UI → store → codec → export at the issued revision,
reused the shipped example/STEP/USDA paths unchanged) and `review-changes` (graph tooling named
there is unavailable in this environment; impact was traced with `git grep` at `6515c4fb…`
instead — call sites listed above). Pinned Playwright sources in the brief were treated as
references only; nothing was fetched or incorporated. No third-party code or assets are included;
the STEP fixture and USDA are owned/generated by the product’s own tests and exporter.
`usd-core` was installed from PyPI solely as a reading oracle, not vendored.

## Not run (blockers, next owner)

1. **Live-browser DOM replay** (`cad-units-usd.spec.ts`, `open-example.spec.ts` incl. the
   unsaved-changes cancel dialog): not run. `playwright install chromium` fails in this sandbox
   (`ECONNRESET` to `cdn.playwright.dev`, see `browser-attempt.log`); the npm-bundled
   `@sparticuz/chromium` cannot start (`libnspr4.so`/`libnss3.so` missing) and apt repositories
   are unreachable. Recovery: a reviewer in a browser-capable environment runs, at `6515c4fb…`:
   `cd "new ui" && npm ci && ./node_modules/.bin/playwright install chromium && ./node_modules/.bin/playwright test tests/e2e/cad-units-usd.spec.ts tests/e2e/open-example.spec.ts --project=chromium`
   and compares the downloaded USDA values (prim values above; occurrence IDs are fresh per run).
2. **Independent acceptance (criteria C2):** a separate reviewer must compare all exported units
   and stored values on this head. The author of this replay cannot self-approve.

## Scope

Only `docs/reports/11.005/` is changed. No product files, tests, fixtures, registries or shared
records were edited; the product worktree driver lived outside the repository and its copy here
is evidence, not a product change. Rollback: remove `docs/reports/11.005/` (prior PR #123
checkpoint remains in that PR’s history).
