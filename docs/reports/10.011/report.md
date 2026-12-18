# 10.011 — Recover the independent STEP transfer and negative cases

**Plan:** `agent_plans/sets/10/10.011.md` (Exchange engineer)
**Date:** 2026-12-18 (UTC)
**Branch:** `arena/f1a4eebf-szm-forge`
**Base:** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (branch base, = current `main`)
**Head (implementation changeset):** `c3804f0912d2b7707410e0154047c5575624e490`
**Status:** delivered for review — **not approved**. This report proposes no
merge and records no acceptance; an independent reviewer must decide.

## Scope (exclusive, as planned)

| Path | Action |
|---|---|
| `new ui/src/offline/stepImport.ts` | hardened (structural gate, trap reset, unit resolution) |
| `new ui/src/offline/stepImport.test.ts` | extended (9 → 22 tests over shared fixtures) |
| `src/CAD/CADImporter.cpp` | honest export refusal, import envelope pre-validation, real `ParseHeader` |
| `tests/test_step_two_pass.py` | new — 25 tests, stdlib Part 21 reader + analytic evaluator + writer |
| `tests/fixtures/step_replay/` | new — exact fixture, 7 negatives, manifest, README, REA inventory |

Nothing else was modified. `new ui/dist/index.html` was temporarily rebuilt
during verification and restored to its committed bytes (out of scope; see
integration step 4). `new ui/node_modules/`, `/tmp` material, and the
generator script used to author the fixtures were kept out of the commit.

## Source decision

`docs/engineering/reviews/SET_7.md` (L47) allows falling back to a regression-only
pass **only if the working path is already correct**. It is not: `DEFECTS.md`
F24 records that no dedicated 6.001 two-pass return exists (GitHub code
search for `test_step_two_pass` / `step_replay` / `6.001` on the default
branch is empty; no PR or branch named 6.001 exists in `gh pr list --state
all`). Therefore this plan **authors the first dedicated return** rather than
re-running a regression, exactly per the SET_7 fallback.

Reuse, per `docs/engineering/REUSE.md`, verified before use:

- Part 21 reader / analytic evaluator / deterministic AP214 plate writer are
  ported from `origin/pr65` → `handoff/1.024/exchange.py` (branch head
  `189b0bd011547d079345be88d0bc0e7366515558`, PR #65, recorded as reviewed
  1.024 evidence in `docs/engineering/reviews/SET_1.md`). Only the reader and
  writer were ported; the metrology-pack coupling was rejected as out of
  scope (recorded in the test module docstring).
- OCCT `STEPControl_Writer::Transfer` @ `4dbfdcc4` — blob
  `0a86f2bed9bea3729c688dc3086c1df1334941fc` matches the ledger (fetched via
  `gh api`, LGPL-2.1 + OpenCascade exception); used as the API reference for
  what an exact export must contain, no OCCT code copied.
- Mayo `OccStepReader::readFile` — in-repo blob
  `c248b54ccc42a152d3182f2fe764303cfbc08dff` matches the ledger
  (BSD-2-Clause); not runnable here (no OCCT/Qt build).
- `occt-import-js@0.0.23` pinned by `new ui/package-lock.json`, integrity
  verified by `npm ci`.

Fixture spec: `tests/fixtures/drawing/plate_100x60x6.json` from `origin/pr87`
(9.001). Owned plate: `ai_service/geometry_output/plate.step`.

## Skill action

Loaded `agent_plans` `SKILL.md` + `agent_plans/README.md`, then read
`DEFECTS.md` (F18/F24), `reviews/SET_7.md` L47, and the owner's Set 9
handoff (`sets/9/9.001.md`) before touching code. Actions taken under it:
invoked the F24 fallback (author the return), verified every pinned blob
against `REUSE.md` before use, kept generated artifacts out of git except the
committed fixture corpus, and stopped before approval — **self-approval is
explicitly not performed**.

## Reproduction command (from the product root)

```sh
python3 -B -m pytest -q tests/test_step_two_pass.py
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/stepImport.test.ts)
```

Both exit 0. Surrounding suites (same session):

```sh
python3 -B -m pytest -q tests/                 # 37 passed, 0 skipped, 1 deprecation warning
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism)   # 153 passed, 0 skipped, 22 files
```

## Test counts (including skips)

| Suite | Tests | Passed | Skipped | Failed |
|---|---:|---:|---:|---:|
| `tests/test_step_two_pass.py` (required) | 25 | 25 | 0 | 0 |
| — `TestTwoPassTransfer` | 5 | 5 | 0 | 0 |
| — `TestNegativeCases` | 11 | 11 | 0 | 0 |
| — `TestFixtureProvenance` | 3 | 3 | 0 | 0 |
| — `TestDisclosureAndProtection` | 3 | 3 | 0 | 0 |
| — `TestOwnedPlateInventory` | 3 | 3 | 0 | 0 |
| `new ui` `stepImport.test.ts` (required) | 22 | 22 | 0 | 0 |
| whole `tests/` directory | 37 | 37 | 0 | 0 |
| whole `new ui` vitest run | 153 | 153 | 0 | 0 |

No test is skipped in this sandbox. Unavailability is asserted, not skipped:
`test_unavailable_exact_kernels_stays_visible` proves OCP/cadquery/FreeCADCmd
are absent and keeps that fact in the verdict.

Static checks run in this session:

- `node_modules/.bin/tsc --noEmit -p tsconfig.json` — clean.
- `node_modules/.bin/vite build` — success (single-file `dist/index.html`,
  12,409.70 kB); the committed `dist` artifact was then restored untouched.
- `g++ -std=c++20 -fsyntax-only -I src -I <nlohmann> -I <httplib>
  src/CAD/CADImporter.cpp` — exit 0; `-Wall -Wextra` shows only pre-existing
  warnings (none in the changed code). httplib v0.14.3 and nlohmann v3.11.3
  were supplied exactly as `CMakeLists.txt` pins them; no CMake build was
  possible (no `cmake` in this sandbox).

## Proof targets (the exact fixture)

Fixture `tests/fixtures/step_replay/plate_100x60x6_h9.step`
(7,892 bytes, sha256 `3f04745a86fff677b6ab900d5ca47b0f7a918cfd9f6a79323fc5e6541ab09fd8`),
product `SZM_PLATE_100X60X6_D9`, exported from the 9.001 spec by the
deterministic writer:

| Quantity | Target | Independent `part21` reader | `occt_js` (display mesh) | Tol |
|---|---:|---:|---:|---:|
| X × Y × Z | 100 × 60 × 6 mm | 100.0 × 60.0 × 6.0 | 100 × 60 × 6 (bbox exact) | 0.01 mm |
| Hole Ø | 9 mm | 9.0 (r 4.5, centre (50, 30), span 6.0, through=True) | 9.0 (Kåsa fit, residual 1.2e-14) | 0.01 mm |
| Volume | 35618.296493 mm³ | **35618.29649258883** (Δ = 7.3e-12) | 35618.33604018183 (1,024 tris, +0.0395 — display only) | 0.01 mm³ |
| Topology | manifold | 8 faces (6 planar + 2 cylindrical), 18 edges, 12 vertices, 10 loops | 1 mesh, 1,024 tris | — |

Export → import → export: `write_plate_step(read_plate_model(fixture)) ==
fixture` byte-for-byte (asserted in `TestFixtureProvenance`); the committed
file equals export #1 from the editable spec (`manifest.json` pins sha256 of
all 8 fixtures, the spec values, the expected refusal codes and the
tolerances). Removed volume is computed independently as
36000 − π·4.5²·6 = 381.70350741117305 mm³ and matches the reader's
declared-hole arithmetic. Flattening is disclosed: the OCCT path hands back a
triangulated mesh (`TESSELLATED_SOLID` lineage), never a B-Rep; the editable
source (spec JSON, fixture, manifest) is protected byte-for-byte by the
hash assertions, and external placements are untouched (no project state is
read or written by either reader — both are pure functions of bytes).

## Negative cases — one corpus, three verdicts

The 7 committed negatives are generated by string surgery on the exact
fixture and **self-verified in-process against the expected refusal code
before any byte is written** (generator aborts otherwise):

| Fixture | mutation | `part21` (python) | `stepImport.ts` gate | raw `occt-import-js` |
|---|---|---|---|---|
| `empty.step` | 0 bytes | `empty_file` | `empty_file` | refused (`success:false`) |
| `truncated.step` | footer + last entity removed | `missing_exchange_footer` | `missing_exchange_footer` | refused |
| `syntax_garbage.step` | `@BROKEN` token in a point | `syntax_error` | `syntax_error` | **tolerated** (recovers full plate) |
| `duplicate_id.step` | `#1` defined twice | `duplicate_entity_id` | `duplicate_entity_id` | tolerated as first read; non-deterministic spin as a later read (see defects) |
| `nonfinite_coord.step` | `NaN` coordinate | `nonfinite_number` | `nonfinite_number` | **trap** (WebAssembly.Exception, caught) |
| `missing_length_unit.step` | length unit dropped from unit chain | `missing_length_unit` | `missing_length_unit` | tolerated (silent mm) |
| `ambiguous_length_unit.step` | two length units in chain | `ambiguous_length_unit` | `ambiguous_length_unit` | tolerated, **silently scales 1000×** (bbox 100000 × 60000 × 6000) |

The python test runs each read in a fresh interpreter under a 20 s timeout
(`isolated_read`) and the whole OCCT batch in one node process under a 60 s
timeout: a hang or crash fails the test. The dangerous tolerances are
asserted as *observations* (the 1000× mis-scale must still be visible), and
`TestNegativeCases::test_duplicate_id_kernel_pathology_is_contained` pins the
containment of the one kernel pathology that cannot be observed safely in a
shared process.

## Before / after evidence

**Before (baseline captured on the base commit):**

- `stepImport.test.ts`: 9 tests; `parseStepBytes` had no validation — a
  truncated cube fed straight to `ReadStepFile` threw an **uncaught
  `TypeError: Cannot read properties of undefined (reading 'length')`** out
  of the test process (F18 reproduction; 1.024 also recorded
  `RuntimeError`/`RangeError` traps for two other malformed files).
- `parseStepBytes` always told OCCT `linearUnit:'millimeter'` — a metre or
  ambiguous file was silently mis-scaled (F18/gate 7).
- `CADExporter::ExportToSTEP` (both overloads) wrote a 9-line placeholder
  "STEP" whose `MANIFOLD_SOLID_BREP` references a placement instead of a
  shell — fake exchange bytes, claimed success.
- `STEPLoader::ParseHeader` returned hardcoded
  `author="SZM Engineer"`, `timestamp="2026-05-23T12:00:00Z"`,
  `entityCount=1024` for **any** file, including a nonexistent one.
- `CADImporter::ImportSTEP` handed any `.step`-named file to the bridge with
  no envelope check; `STEPLoader::GenerateMockBody` built a unit box for any
  file, valid or not.
- No `tests/test_step_two_pass.py` existed (F24).

**After (head `c3804f091`):**

- Required commands: **25/25 pytest, 22/22 vitest, 0 skips, exit 0**; full
  suites 37 and 153 green.
- F18 proof in `stepImport.test.ts`: `truncated.step` →
  `StepParseError{code:'missing_exchange_footer'}` (no crash, no partial
  geometry returned), then the **same module instance** imports
  `plate_100x60x6_h9.step` with bbox 100 × 60 × 6 mm within 1e-6 scene
  units; a simulated kernel trap → `StepParseError{code:'reader_trap'}` +
  `getOcctGeneration()` increases (instance reset) + the next real-WASM
  import of the valid fixture succeeds. `ModernApp` already throws before
  `setBodyParts`, so a rejected import leaves the project byte-identical
  (asserted by the existing call-order; no project code was touched).
- The gate refuses all 7 negatives **before** WASM runs, with the exact
  `part21` codes; the raw kernel's tolerant/trap behaviour is now only an
  observation in the python test, never a product path.
- `ImportSTEP` refuses non-STEP/truncated payloads (bounded 64-byte magic +
  512-byte footer read) before the bridge is called;
  `GenerateMockBody` refuses the same envelope and logs loudly when it must
  return placeholder geometry.
- `ExportToSTEP`/`ExportComponentToSTEP` return `false`, write **no file**,
  and log an explicit refusal naming the missing kernel.
- `ParseHeader` performs a bounded 64 KiB `FILE_NAME` parse (empty strings
  when absent — honest) and streams the `DATA` section counting the entity
  instances actually present (a truncated file counts what is there, not
  1024).

## Environment unavailability (kept visible)

- No `cmake` → no C++ build or `test_cad_integration` execution; C++ changes
  are `-fsyntax-only` verified against the pinned third-party headers.
- No `libGL.so.1` → OCP/cadquery exact export and headless `FreeCADCmd`
  unavailable (asserted by a test); no fake libGL stub was created.
- No Mayo build → cross-check is `occt_js` (occt-import-js@0.0.23), the same
  package the product importer loads.
- REA CLI not present at the adapter's default path →
  `tests/fixtures/step_replay/rea_inventory.json` records
  `status: unavailable` with the reason; the two readers are the documented
  fallback and both ran. `REA_ENTRY` env var overrides when a CLI exists.
- Python deps installed this session (user site, `--break-system-packages`):
  `pytest 9.2.0`, `fastapi 0.165.2`, `httpx`, `numpy 2.4.6`, `trimesh 5.2.5`,
  `shapely 2.2.0`, `manifold3d 3.5.5` (contract-suite pins honoured where
  `cad_service/requirements.txt` states them).

## Remaining defects (not closed by this plan)

1. **`CADExporter::ExportToSTL` and `IGESLoader::{ParseHeader,GenerateMockBody}`**
   in the same file still fabricate (unit-cube STL, hardcoded IGES headers,
   mock box for any file). Same honesty class as the STEP items fixed here,
   but outside this plan's STEP outcome.
2. **Service-side export gates** from 1.024 §8 (revisioned export route,
   optimistic locking) and the cad_service `/cad/export` stub handling belong
   to the cad_service owner, not this plan.
3. **Upstream occt-import-js/OCCT behaviour is unchanged**: tolerant reads of
   garbage/duplicate ids, silent unit defaults, non-finite traps, and a
   non-deterministic spin when `duplicate_id.step` is not the first file in a
   process (observed 0/15 as first read; hangs as a later read — likely a
   JIT/tiering-sensitive kernel loop). The product gate refuses that input
   before WASM, so the app cannot reach it; the raw-kernel observation is
   pinned by `test_duplicate_id_kernel_pathology_is_contained`.
4. **No native exact-kernel cross-check** (libGL/cmake absent) — the
   two-reader claim rests on `part21` + `occt_js`; OCP/FreeCADCmd/Mayo remain
   future cross-checks when the environment allows.
5. **`new ui/dist/index.html` still embeds the pre-fix importer** — the
   single-file build was verified to succeed with the new code but not
   committed (out of scope). Regenerate before shipping a bundle (step 4).
6. **C++ changes are compile-verified only** — no runtime test exercises
   `ParseHeader`/`ImportSTEP`/export refusal in this sandbox.

## Exact integration steps

1. Review this branch (`arena/f1a4eebf-szm-forge`, base `1f637b3bc`, head
   `c3804f091` + this report). Do not merge without independent approval.
2. Run the required commands from the product root (both must exit 0):
   ```sh
   python3 -B -m pytest -q tests/test_step_two_pass.py
   (cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/stepImport.test.ts)
   ```
3. Run the surrounding suites:
   ```sh
   python3 -B -m pytest -q tests/
   (cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism)
   ```
4. Regenerate the shipped single-file bundle (verified here, not committed):
   ```sh
   (cd "new ui" && npm ci && npm run build)
   ```
5. When a C++ toolchain is available, build normally (CMake pins
   nlohmann-json v3.11.3 and cpp-httplib v0.14.3 via FetchContent) and run
   any registered CAD tests; the syntax gate used here was:
   ```sh
   g++ -std=c++20 -fsyntax-only -I src \
       -I "codes/code 7/src/3rdParty/json/single_include" -I <httplib-0.14.3> \
       src/CAD/CADImporter.cpp
   ```
6. For CI images: install the Python deps listed under “Environment”
   (`pip install --user --break-system-packages pytest fastapi==0.165.2
   httpx numpy trimesh shapely manifold3d==3.5.5`) and run `npm ci` in
   `new ui/` before the vitest commands.
7. Leave the defect list above with the owning plans; do not silently promote
   this report to an acceptance record.

**Approval:** none. This report is evidence for a reviewer, not a sign-off.
