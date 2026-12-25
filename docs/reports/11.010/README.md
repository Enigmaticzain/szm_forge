# 11.010 · Replay exact STEP readback — evidence index

Report-only STEP replay assignment (`docs/reports/11.010` scope). No product
files changed. The one non-report change in this continuation PR is the
tooling-test fix described under "Continuation" below; see `return.json`.

## Continuation (2026-12-24 session, branch `arena/d05866d7-szm-forge`)

This PR supersedes PR #148 (`arena/feb4a416-szm-forge` @ `4db77820…`), which
had reached `ready` with the measurements below but failed CI `tooling`: once
a ready Set-11 return exists, `plan.py` substitutes a published-return note
for that worker's prompt, so `scripts/test_set_cycle.py` asserting exactly
24 `working commit 6515c4fb…` prompts fails 23 != 24. PR #148 saved the
verified fix unapplied (`proposed-test-set-cycle-fix.diff`, sha256
`d8eb565a…59c3`, for the integrator under the report-only scope). This
continuation reproduces the failure (23 != 24), **applies that patch
directly** to `scripts/test_set_cycle.py` (dynamic count
`24 - published_ready`), and re-verifies: `scripts.test_set_cycle` 6/6 and
the full CI tooling unit set (63 tests) pass with this ready return present.

All STEP measurements were re-derived fresh in this session (not copied):
`replay_step.py` exit 0 twice on main `d460619d…` (identical JSON) and once in
an isolated worktree at the issued source `6515c4fb…` (all Part-21 fields
match; OCCT unavailable there without `node_modules`, recorded explicitly);
pytest 24 passed / 1 skipped (CadQuery, after `npm ci`; 20/5 before it);
vitest `stepImport.test.ts` 22 passed; `src/offline/` 17 files / 202 passed.
STEP-scope git blobs re-verified identical at `6515c4fb…`, `b820db30…` and
`d460619d…`. Fresh outputs are in `evidence.json` under
`continuation_2026-12-24_*` alongside the original runs, which are preserved.

## What ran

| Check | Command | Result |
|---|---|---|
| Exact fixture, pass 1 + export-again pass 2 (byte-identical), truncated → valid | `.venv/bin/python -B docs/reports/11.010/replay_step.py <ROOT>` (fresh process, per root) | exit 0 on isolated `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` twice and on main `d460619d3b59452c34334a6e7846a3cb313b80fb` |
| Python two-pass suite incl. all 7 negative fixtures | `.venv/bin/python -B -m pytest -q -rs tests/test_step_two_pass.py` | 24 passed, 1 skipped (CadQuery unavailable) |
| Browser-side importer (real OCCT WASM) | `(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/stepImport.test.ts)` | 22 passed |
| Offline regression neighbourhood | `(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/)` | 17 files, 202 passed |

Install that was needed in this sandbox: `python3 -m venv .venv` + `pip install pytest`;
`PUPPETEER_SKIP_DOWNLOAD=1 npm ci` in `new ui` (browser-binary download is blocked here).

## Measurements (both independent readers, both passes)

- Part 21 analytic reader: unit mm; extents **100 × 60 × 6 mm**; one through hole
  **Ø9.0 mm** at (50, 30) mm, axis (0,0,1), span 6 mm; 1 solid, 8 faces
  (6 planar + 2 cylindrical), manifold; volume **35618.29649258883 mm³**
  (Δ vs `100*60*6 − π·4.5²·6 = 35618.29649258884` is −7.3e-12 mm³;
  Δ vs brief `35618.296493` is −4.1e-07 mm³ — both ≪ 0.01).
- Export-again (pass 2) is **byte-identical** to the fixture
  (`3f04745a86fff677b6ab900d5ca47b0f7a918cfd9f6a79323fc5e6541ab09fd8`) and re-reads identically.
- OCCT WASM second reader (occt-import-js@0.0.23): bounds (0,0,0)..(100,60,6) mm,
  Kasa bore fit radius 4.5 mm (1012 points, max residual 1.24e-14 mm), 1024 triangles.
  Its display-mesh volume 35618.33604018183 mm³ is a tessellation result, **not** the exact claim.
- Truncated input: isolated subprocess exits normally with
  `{ok:false, code:"missing_exchange_footer"}`; the next valid import in a fresh
  process and in the same vitest module instance succeeds. Same for all 7 negative
  fixtures (empty, syntax_garbage, duplicate_id, nonfinite_coord, missing/ambiguous
  length unit); fixture SHA-256s unchanged after the runs (see `evidence.json`).

## Identity notes

- Issued Set 11 source `6515c4fb…` was checked out in an isolated worktree and replayed
  there directly. The prior Linux package build `b820db30…` is a distinct identity.
- For every STEP-scope path (`plate_100x60x6_h9.step`, `manifest.json`,
  `tests/test_step_two_pass.py`, `new ui/src/offline/stepImport.ts(.test.ts)`) the
  git blobs are **identical** at `6515c4fb…`, `b820db30…` and current main `d460619d…`;
  main-side reruns therefore measure the same product bytes.
- Prior blocked attempt: PR #126 at `b8a568d2…` (its measurements agree with the values
  above). This folder supersedes its wait-for-receipt blockers per the 11.010 resume
  prompt; the earlier evidence is preserved by reference, not rewritten.

## Not run here (for the integrator / laptop reviewer)

- Full Chromium file-picker flow (`new ui/tests/e2e/cad-units-usd.spec.ts` style):
  Playwright/Puppeteer browser downloads fail in this sandbox (TLS reset to the
  browser CDN). The app path itself was traced instead:
  `ModernApp.tsx` file input (accept `.step,.stp,.stl,.dxf`) → `parseStepBytes`
  → try/catch with `Import failed:` toast, `setBodyParts` only on success.
- CadQuery exact-kernel round trip: unavailable (the 1 skipped pytest case).
- `docs/reports/10.011/return.json` does not exist on main; the 10.011 input is
  satisfied in-tree by its fixture manifest + `tests/test_step_two_pass.py`.

Files: `return.json` (submission record), `evidence.json` (full reader outputs),
`replay_step.py` (rerunnable replay command above). The applied tooling fix is
in `scripts/test_set_cycle.py` (was `proposed-test-set-cycle-fix.diff` on
PR #148; applied here, so the stale patch file is not carried forward).
