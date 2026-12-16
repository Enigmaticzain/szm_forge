# 3.002 · Open an editable mixed-unit example from File — handoff

**Job** 3.002 · **Owner** Desktop onboarding engineer · **Set** 3 (single set, no peer jobs run)
**Branch** `arena/0c719f9e-szm-forge` · **Base** `2bb0fecd9decb22cb71b92cb85730fd5831b569f` (current `origin/main`)
**Dispatcher** `python3 -B scripts/plan.py --context/--prompt 3.002` ran from the current main checkout before editing.

## Dispatch deltas reported before proceeding

1. **Issued product `86967f4b900bfefca1635a841a4810d6dd13e23f` is not in `main`'s history.**
   Verified it is exactly `refs/pull/48/head` (`git rev-parse origin/pr-48` = the full issued SHA,
   fetched from origin). `main` and the approved product are separate histories after the repository
   consolidation, so no worktree checkout of that SHA is possible on this line. Work proceeded on the
   issued working commit of current main (`2bb0fecd9`), as the branch note directs.
2. **Inputs 2.001 / 2.002 are not in the working tree** (Set 2 is pending review; the combined
   candidate is `refs/pull/49/head` = `999b7a9db…`). `SceneObject` on main has no `lengthUnit` tag
   and the v1 codec drops unknown fields, so this job was built self-contained against the code that
   is actually on main, and every mixed-unit claim below is stated in main's own terms (F02/F16
   register language). When 2.001 lands, the integrator can add `lengthUnit` tags to the example —
   see *Limits*.
3. **The owned fixture `tests/fixtures/metrology/cube_10mm.step` was missing from main** (it exists
   only in the pre-consolidation history, commit `ff5dd6d7b`). Restored byte-identically from the
   approved product — see *Source decision*.

## Outcome delivered

From the File dialog (`IMPORT / ADD` → *PROJECT AND COMPONENT FILES*) a first-time user can open a
mixed-unit example containing a real imported 10 mm STEP cube and a manually authored 100 mm block,
edit the pair in the MESH editor, and keep their own copy offline (save downloads a `.szm-project.json`;
the app also auto-persists). The sample is immutable; every open mints fresh occurrence IDs.

## Skill action

- **szm-feature-reconstruction** (`.agents/skills/szm-feature-reconstruction/SKILL.md`):
  - *Traced the live caller:* `ModernApp` File dialog → `openProjectFile` → `restoreProjectFile`
    (validates the complete payload before any state is written) → `ProjectContext` state swap →
    auto-persist. Reproduced the baseline gap: the dialog had no example entry and no unsaved-change
    prompt (nearest existing path: `openProject`/`saveProject`).
  - *Reuse decision:* called the product's own APIs only — `parseStepBytes` (existing STEP reader,
    occt-import-js WASM), `encodeProjectFile`/`decodeProjectFile` (existing v1 schema and store),
    `ComponentDesignView`'s primitive recipe (size `{100,100,100}`, `bendAngle: 0`), and the existing
    File-dialog UX. **No second file schema, no second project store, no disconnected reimplementation
    of import or persistence.** Bypassed deliberately: the legacy placeholder-box import path and any
    hand-rolled STEP parsing.
  - *explored codebase* (`.claude/skills/explore-codebase`): mapped `ViewportThree` (`cadScale = 0.01`),
    `InteractivePartEditor` (raw `size` scaling), `BodyDesignLayout` → `ComponentDesignView` inspector
    (`DIMENSIONS (mm)` panel, POS X/Y/Z inputs) to choose placement and edit interactions that hold
    under both render paths.

## Source decision (pinned implementations inspected)

| Source | Blob verified (`git hash-object`) | Terms | Decision |
|---|---|---|---|
| Three.js · `BoxGeometry` (`codes/three.js-dev/src/geometries/BoxGeometry.js` L20) | `72f72d506fc283bae1a03c15eaf8e96ddf72fa55` — matches `docs/engineering/REUSE.md` | MIT (LICENSE checked) | **Used as the independent dimension reference** in the unit test: `BoxGeometry(0.01,0.01,0.01)` extents vs the reader's measured cube; `three@0.185.1` is already a product dependency. |
| Mayo · `OccStepReader::readFile` (`codes/mayo-develop/src/io_occ/io_occ_step.cpp` L145) | `c248b54ccc42a152d3182f2fe764303cfbc08dff` — matches `REUSE.md` | BSD-2-Clause (LICENSE checked) | **Inspected as the independent STEP-reader reference** (OCCT `STEPCAFControl_Reader` with file-declared units). Not linked, not copied — the product's own reader (`occt-import-js@0.0.23`, already in `package.json`, ships `license.occt.txt`) serves the bytes. |
| Owned fixture `tests/fixtures/metrology/cube_10mm.step` | restored blob = approved-product blob `e3c9fdd9089fecbc3856e4b72fd3ed1c4f325bfe` (`refs/pull/48/head`), commit `ff5dd6d7b` | CC0-1.0 synthetic, authored by SZM Forge itself (`tests/fixtures/metrology/README.md` on the approved product) | **Restored byte-identically**; SHA-256 `469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a` matches the `REUSE.md` inspection record exactly. Packaged copy at `new ui/public/examples/szm-cube.step` is `cmp`-identical. |

No new runtime dependency was added. Nothing was copied from Mayo or Three.js beyond test-reference
usage; attribution and terms are recorded above.

## Changed paths

In scope (reserved for 3.002):

- `new ui/src/offline/mixedUnitExample.ts` — builder: fetch → `looksLikeStep` → existing STEP reader →
  10 mm measurement gate → primitive-recipe block → placement assertion → `encodeProjectFile`.
  Throws with human-readable reasons before any state is touched.
- `new ui/src/offline/mixedUnitExample.test.ts` — 12 tests (digest/byte-identity, source units,
  100 mm/10 mm measurement vs Three.js reference, fresh IDs, sample immutability, four failure modes).
- `new ui/src/ModernApp.tsx` — File dialog gains **Open example project**; unsaved-changes prompt
  (*Save a separate copy* / *Cancel* / *Open example*); `openExampleProject` builds the whole payload
  first and only then calls `openProjectFile`; failed builds surface `role="alert"` and leave the
  document untouched.
- `new ui/tests/e2e/open-example.spec.ts` — two flows (see *Prove*).
- `new ui/public/examples/szm-cube.step` — packaged byte-identical copy of the owned fixture.

Declared alongside (not in the five reserved paths, required by the job or repo convention):

- `tests/fixtures/metrology/cube_10mm.step` — restored owned input (digest test reads it; `REUSE.md`
  on main references this path). Removal would fail the digest test by design.
- `new ui/dist/index.html`, `new ui/dist/examples/szm-cube.step` — repository convention commits the
  rebuilt single-file bundle with feature changes (e.g. `e64cb77a5` "rebuild UI bundle"); the built
  app must ship the sample next to the bundle for `/examples/szm-cube.step` to resolve when served.

## Prove (commands, exit codes, actual values)

Run from the repository, node v22.22.3:

```sh
cd 'new ui'
PUPPETEER_SKIP_DOWNLOAD=1 npm ci          # exit 0 (264 packages; puppeteer browser download is blocked in this sandbox)
npx tsc --noEmit                          # exit 0 — same as the pre-change baseline
npm test                                  # exit 0 — 23 files, 152 tests passed (12 new)
npm run build                             # exit 0 — dist/index.html rebuilt, dist/examples/szm-cube.step emitted
npx playwright test --reporter=list       # exit 0 — 7 passed in 2.3m (2 new + 5 pre-existing)
```

**Success case (e2e, fresh profile)** — `open-example.spec.ts` test 1, passed (30.2–33.9 s):

- Served sample: HTTP 200, SHA-256 `469cef0c…f9bf7e8a`, `Buffer.equals` the owned fixture → true.
- File → *Open example project* on a fresh profile (no prompt) → dialog closes, toast
  `Mixed-unit example opened: 100 mm block + 10 mm STEP cube.`
- MESH editor lists `Manual Block 100 mm` and `Imported Cube 10 mm`; inspector shows
  `DIMENSIONS (mm)` with WIDTH (X) = `100.0`.
- Saved document measured: block `size {100,100,100}` → **100 mm** (mm recipe);
  cube `size {0.01,0.01,0.01}` → **10 mm**, and independently from stored mesh vertices
  (scene m → mm) **10.000 × 10.000 × 10.000 mm** — physical ratio 10:1.
- Placement: Δx = 200 stored units (> 50 required under both render paths), `y` and `z` equal
  (equal depth), no overlap.
- Move: cube POS X `100.0` → `100.05` (metre-frame storage: **+0.05 = 50 mm**) → saved
  `position.x = 100.05`.
- Save → reopen in a **fresh browser profile**: IDs identical, block 100 mm, cube 10 mm (size field
  and mesh extents), cube `x = 100.05`, sibling untouched, sample bytes still digest `469cef0c…`.

**Failure handling (e2e, test 2, passed 51.8–56.1 s)** — document content compared deep-equal
(excluding only `savedAt` and the codec's per-save `customGeometryJson.uuid` nonce; all IDs, names,
positions, sizes and vertices compared):

- Edited document hash `97903568…` (and deep content) unchanged after **Cancel** of the prompt →
  unchanged after a **corrupted sample** (`page.route` serves garbage → alert
  `…not a valid ISO-10303-21 file.` → hash unchanged).
- Opening the sample again: cube back at `x = 100` (original), **fresh occurrence IDs**
  (`occ_…` UUIDs differ from the edited copy), 100 mm/10 mm intact — "starts from the original".

**Unit-level controls** (12 tests, all passing) additionally record: builder refuses HTTP 404,
non-STEP bytes, a network-level fetch failure, and a valid STEP that is not the promised 10 mm
(the reader's own 100 mm corpus cube → `…expected 10 mm`); the packaged file never changes across
two builds (`stripVolatile(first.raw) == stripVolatile(second.raw)` — only occurrence IDs and
timestamps differ).

## Independent comparison

- Three.js `BoxGeometry(0.01,0.01,0.01)` extents vs `parseStepBytes` output: equal to 1e-8
  (`mixedUnitExample.test.ts`).
- Stored mesh vertices measured independently in the e2e: 10.000 mm per axis (float32 noise < 1e-4 mm).
- File-declared units parsed from the raw bytes: `SI_UNIT(.MILLI.,.METRE.)` present; matches the
  fixture manifest record on the approved product (`bounds_mm [0,0,0]–[10,10,10]`, `volume_mm3 1000`)
  and the `REUSE.md` inspection record (`bounds [0,0,0] to [10,10,10] mm`, volume
  `999.9999999999999 mm³` via `scripts/metrology_step_occt.cjs` on the approved product).
- Mayo `OccStepReader::readFile` inspected as the independent reader design reference (not executed).

## Replay for the reviewer (independent of the author)

```sh
git fetch origin
git worktree add --detach ../review-3.002 <this-branch-head>
cd ../review-3.002
python3 -B scripts/plan.py --context 3.002    # confirm scope
cd 'new ui'
PUPPETEER_SKIP_DOWNLOAD=1 npm ci
npx tsc --noEmit
npm test
npx playwright install chromium                # needs the Playwright CDN
npm run build
npx playwright test --reporter=list            # 7 expected passed
```

Then open the app → `IMPORT / ADD` → *Open example project* and repeat the measure/move/save/reopen
steps by hand. A reviewer other than the author must replay before acceptance; never self-approve.

## Failures, limits and skipped checks

- **Environment:** this sandbox blocks the Playwright/puppeteer browser CDNs, so
  `npx playwright install chromium` fails here. To execute the mandated e2e anyway, a Chromium 158
  binary was provisioned **outside the repository** from the npm registry
  (`@sparticuz/chromium@158.0.1`, its bundled AL2023 NSS libs, a wrapper script at
  `~/.cache/ms-playwright/chromium_headless_shell-1234/…`). Nothing of that scaffolding is committed;
  on a normal machine `npx playwright install chromium` reproduces the run. All 7 tests passed under
  that binary.
- **Inputs absent:** 2.001's `lengthUnit` tags and 2.002's mass-property oracle are not on main, so
  this job did not claim tagged-round-trip or mass evidence. Physical sizes here come from geometry,
  not mass.
- **Schema limit:** the v1 codec (`projectPersistence.ts`, out of scope) serialises only known
  `SceneObject` fields, so unit tags cannot survive save/reopen yet. Source units are therefore
  carried by the byte-identical STEP sample (digest-tested) and by the part names; adding
  `lengthUnit` when 2.001 merges is an integrator change.
- **Packaging limit:** the single-file `dist/index.html` fetches `/examples/szm-cube.step` over HTTP;
  opening the file directly via `file://` cannot fetch it and fails with the honest alert
  `Example STEP unavailable …` (document untouched). Serve `dist/` over any static server.
- **Occurrence revisions (F16)** belong to 2.001 and are not implemented here; this job proves ID
  stability across save/reopen and fresh IDs per open only.
- Pre-existing environment noise (not failures): `npm test` prints jsdom `getContext` notices;
  the e2e webServer logs an expected `/api` proxy ECONNREFUSED in the "backend unavailable" test.

## Resource use

One `npm ci` (264 packages), one vite build (12.4 MB single file), unit suite ≈ 18 s, e2e ≈ 2.3 min,
one 74 MB dev-only Chromium download outside the repo. No toolchains, datasets, models or paid APIs.
