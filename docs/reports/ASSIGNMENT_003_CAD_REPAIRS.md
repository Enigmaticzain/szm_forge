# Assignment 003 — Reviewed USD and thread repairs

**Verification date:** 2026-12-12 (UTC)
**Branch:** `arena/223c5171-szm-forge`
**Base:** `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (`origin/main`)
**Exact verified code-and-test candidate:** `7e13a2189eed2382f431918e9077756256d62c09`
**Scope:** F02 project-unit persistence/USD export; F04 left-hand M8 threaded-rod mesh; regression evidence.

This report records the source candidate above. The feature-registry/report commit which follows it changes documentation only; use the final PR head for repository review and the candidate SHA here for the exact code-and-test verification point.

## Integration and equivalence evidence

- Reviewed mailbox: `/tmp/SZM-Forge-reviewed-CAD.mbox`; SHA-256 `a96d8411da4090671b86966a8f76c0c627839f50030edb9348bb921922d93416` (matched the required kit hash).
- Stable patch IDs were compared with the base and no equivalents were present on `origin/main`; all three reviewed patches were applied without conflicts:
  - F04 winding fix: `9072edbc7f463a76326847d5666fd5d2a1371e80` → commit `8faac0ce594afb05f0f7b1c34869ac0fbbdff9d2`.
  - F02 project recovery/USD units: `660b28d0da045f56b505ee3fe22e4947d67a1747` → commit `ac040049aaceff9f334ccd3f4c2ec69478f22d5b`.
  - TypeScript cleanup: `416008652592dabc57afb244b7376adc98aff19c` → commit `6412a726d591067252a2874abcad21d7aa21f786`.
- Follow-on evidence commits: USD codec regression `8e987becf0db8b1dcc1a5a62b53f982f8fdde134`; Chromium E2E and independent inspection tools `7e13a2189eed2382f431918e9077756256d62c09`.
- The active UI path on this main-based branch is still `new ui/`; no path remap was needed. PR #22 proposes a migration against a different integration branch and was not mixed into this candidate.
- `git diff --check` passed. The tracked Vite `dist/index.html` output was restored after the build; generated build files are not part of the change.

## Baseline captured before the reviewed repairs

A temporary Vitest probe and CAD-service mesh export were run on the pinned base before applying the mailbox; the temporary probe file was removed afterward.

- Before F02, the metre-stage USDA declared `metersPerUnit = 1` but emitted the manual 100 mm block with ±50 stage-unit extents and +50 translation. The imported 10 mm control's raw local mesh extents were ±0.005, but project save/reopen dropped both unit tags and the exporter emitted no warning.
- Before F04, the 20 mm right-hand M8 fallback mesh had 8 mm extents and 8,724 triangles. The left-hand mesh had only about 6.4465 mm transverse width and 256 triangles, consistent with its thread ridge being trimmed away. Both meshes were reported watertight; the geometry-based cross-section check, not watertightness or metadata, distinguished the defect.

## F02 — browser save/reopen and independent OpenUSD inspection

**Workflow replayed:** the E2E test creates a manual 100 × 100 × 100 mm `Box 1`, types a +50 mm X position, imports the actual 10 mm STEP control, saves the project file, opens that file in a new Chromium context, then exports USDA. It also opens a historical project with the block's `lengthUnit` field removed and checks the user-visible named warning.

**Browser/project-file observations:**

- Saved block: `lengthUnit=mm`, size `(100,100,100)` mm, position `(50,0,0)` mm.
- Saved/reopened STEP control: `lengthUnit=m`, size `(0.009999999776482582, 0.009999999776482582, 0.009999999776482582)` m.
- Historical untagged-part warning: `"Box 1" has no recorded length unit`.
- USDA exported after reopening: SHA-256 `417e93875e9c686bd4499ab6191da85d464cc7f06a6bfdaaf61205f97ae2c346`.

The generated USDA was then opened independently with `usd-core==26.11` using `scripts/verify_assignment_003_usd.py`. OpenUSD reported `metersPerUnit = 1.0` and world-space results:

| Prim | Expected | Independently measured | Center (m) |
|---|---:|---:|---:|
| `Box_1` | 0.100 m per axis; X center +0.050 m | `(0.10000000149, 0.10000000149, 0.10000000149)` m | `(0.05000000075, 0, 0)` |
| `Cube_10x10` | 0.010 m per axis after reopen | `(0.00999999978, 0.00999999978, 0.00999999978)` m | `(0, 0.00499999989, 0)` |

The small numerical differences are float mesh precision; both are within the verifier's `1e-7 m` tolerance. **OpenUSD result: PASS.** The STEP control is not centered at the origin in its source mesh, hence its Y center of +0.005 m; its physical span remains 0.010 m.

Commands/results:

```sh
cd "new ui"
./node_modules/.bin/tsc --noEmit
LD_LIBRARY_PATH="/tmp/al2023/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
  ./node_modules/.bin/playwright test \
  --config=playwright.assignment-003.config.ts \
  --project=chromium-serverless \
  cad-units-usd.spec.ts project-file.spec.ts
```

TypeScript passed; Chromium Playwright passed **2/2** tests, including the new mixed-unit fresh-context workflow and existing project-file regression. The temporary Playwright config is not committed: it pointed at a headless `@sparticuz/chromium@138.0.2` binary and Vite at `127.0.0.1:3000`. Its Amazon Linux 2023 shared libraries were extracted under `/tmp/al2023` and supplied through `LD_LIBRARY_PATH` because the binary's libraries were not installed on Debian. The reusable E2E spec is committed at `new ui/tests/e2e/cad-units-usd.spec.ts`. On a normal Playwright browser installation, run it with the repository's existing `playwright.config.ts` and `--project=chromium`.

Independent OpenUSD command:

```sh
.venv/bin/python scripts/verify_assignment_003_usd.py \
  'new ui/test-results/cad-units-usd-preserves-ma-31d21--save-reopen-and-USD-export-chromium-serverless/assignment-003-browser.usda'
```

## F04 — both-hand M8 mesh measurements

The committed verifier `scripts/verify_assignment_003_m8_mesh.py` requests each 20 mm M8 rod through `/cad/standard-part`, exports it through `/cad/export` as PLY, reloads the bytes with trimesh, and fits crest phase over **137 horizontal sections** from z=1.5 to 18.5 mm. The fitted phase slope and pitch are geometry measurements; metadata and triangle count are not used as substitutes.

Command:

```sh
PYTHONPATH=.:ai_service .venv/bin/python scripts/verify_assignment_003_m8_mesh.py
```

| Hand | Bounds / extents (mm) | Measured crest diameter (mm) | Fitted pitch (mm) | Signed phase slope (rad/mm) | Fit R² | Triangles | Watertight |
|---|---|---:|---:|---:|---:|---:|---|
| Right | `[-4,-4,0]..[4,4,20]` / `(8,8,20)` | `7.99999986..8.00000000` | `1.249822` | `+5.027266` | `0.999966` | 8,724 | yes |
| Left | `[-4,-4,0]..[4,4,20]` / `(8,8,20)` | `7.99999986..8.00000000` | `1.250076` | `−5.026241` | `0.999965` | 8,704 | yes |

The measured pitches are within 0.0002 mm of 1.25 mm and the signs are opposite. Fitted full-rod turns are 16.0023 and 15.9990 respectively. **Independent mesh report: PASS.** The CAD contract suite also passed **9 tests, 2 subtests**.

## Other checks

- `cd "new ui" && ./node_modules/.bin/tsc --noEmit` — passed.
- `cd "new ui" && npm test` — **23 files, 147 tests passed**.
- `cd "new ui" && npm run build` — production Vite build passed (2,630 modules; `dist/index.html` 12,405.32 kB, gzip 4,713.23 kB). Non-blocking existing build notices: `/grid-pattern.svg` is unresolved at build time; `occt-import-js` imports `path` and `crypto`, which Vite externalizes for browser compatibility.
- `PYTHONPATH=.:ai_service .venv/bin/python -m pytest tests/test_cad_service_contract.py -q --tb=short` — **9 passed, 2 subtests passed**; one Starlette/httpx deprecation warning.
- `python3 -m py_compile scripts/verify_assignment_003_m8_mesh.py scripts/verify_assignment_003_usd.py` — passed.

Vitest emitted existing jsdom canvas `getContext()` notices and a React state-update warning in the units test; the tests still passed. The production build output was restored from Git after verification.

## Remaining limitations and reviewer actions

1. **A second assigned agent/release reviewer has not rerun this candidate.** The mesh and USD measurements use separate readers/geometry tools, but the required second-agent review decision remains pending.
2. **The M8 mesh measurement used the existing `manifold3d`/trimesh fallback.** CadQuery/OCP was unavailable, so this does not establish exact B-rep/OCCT behavior, standard-part STEP routing, or packaged application acceptance.
3. **Chromium verification exercised the Vite-hosted UI in a fresh browser context, not a packaged desktop distribution.** The temporary Chromium binary was external to the repo and is not a project dependency.
4. **No performance or memory benchmark was run.** The environment was Linux x86_64 with Python 3.11.2 and Node 22.22.3; repository guidance asks for Python 3.12. CMake/CTest were unavailable in the sandbox and are outside this web/Python repair slice.
5. The prerequisite PRs are not accepted on GitHub: PR #24 (Assignment 001, head `84a01c3931a14ebda2350f53c0293147799cd27d`) and PR #27 (Assignment 002, head `ff5dd6d7b5e7f56ec916f2a96e6ac400d9591dca`) are both open drafts with no review decision. PR #24 labels its baseline a candidate, not a qualified freeze, and lists second-agent checkout/qualification plus full Linux build/package as outstanding. PR #27 provides fixtures and an oracle, but says the reference assembly was not created/saved/reopened/measured in the application and that browser/full desktop acceptance is still absent. Assignment 003 was run on the explicitly pinned main baseline; this PR does not promote or claim acceptance of PR #24 or #27. The release owner still needs to review those prerequisites and decide whether the downstream schedule can advance.
