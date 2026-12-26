# 12B.001 · Batch-11/12 reconciliation on the combined product (2026-12-25)

Second-operator reconciliation executed in the Arena session on branch
`arena/eee3401e-szm-forge`. Every return in batches 11 and 12 was
re-verified against the combined tree; this note records the method per
row class so the `ready` stamps in the return files are auditable.

## Chain anchors

- Batch-11 workers and `11B.001`: `base = 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`
  (the issued Set-11 product source, `dispatch.SOURCE`).
- Batch-12 workers and `12B.001`: `base = 1233b8f53b061f4304fb24fbfa5098c98468ff88`
  (the combined head at which the batch-11 product, D4/D5 repairs, the
  batch-12 product and the 11.008 health-poll fix were all present and
  the 11B replay was executed). This is the combined-branch equivalent of
  "batch 12 issues from the merged 11B product": one branch carries both
  batches, so the anchor is a single SHA instead of a merge commit.
- `12B.001.tested` is stamped on the final product head; its report-only
  commit touches only `docs/reports/12B.001/return.json`.

## Method per row class

| Row class | Method used to close |
|---|---|
| Worker [C2] independent-reviewer rows (11.002, 11.005, 11.007, 11.013–11.021, 12.005) | Replay commands re-executed by a second operator on the combined head; values compared to the worker's recorded observations. |
| 11.004 pattern replay | `replay_pattern.py` from a clean detached worktree: 25/26 checks + 5/5 controls (the 1 non-pass is the script's own issued-source guard). |
| 11.008 [C1]/[C3] | Product fix: `/cad/health` poll in `ProjectContext.tsx` discards accepted live values when the service dies (commit `1233b8f53`); regression test + inspection suite 13/13. |
| 11.019 [C1] | Product fix D5 (commit `9657b48ce`): invalid dependency hashes force `unknown`; permissions suite 23 passed. |
| 11.022 [defect] | Product fix D4 (commit `9657b48ce`): `SOURCE_DATE_EPOCH` pin in Full Build; identity suite green. |
| 11.022 [C1]/[C2]/[C1-laptop] | Repeated digest/build-ID verification (identity suite, 11B workshop steps, laptop `identity.json` verdict `verified`, archive SHA-256 `581dc93c…`). Method substitution disclosed in the return's `remaining`: the downloaded package was inspected statically on the laptop (its own limitation note: "the package is never executed"); an installed-executable launch remains a package-gate check. |
| 11B carried rows [11.011] fail, [11.020]/[10.004] skip | [11.011]: author's M1–M5/G1–G2 passes + X1 environment control behaves in this sandbox replay (`replay/11.011-fallback` PASS). [11.020]: worker's own browser proof (22 assertions, states A–D) + unit arithmetic re-verified. [10.004]: `tests/test_bom_density_replay.py` 3 passed here + inspection superseded-request tests. |
| Browser rows (11.004, 11.013) | Component-function level replay (the 11.006 precedent): MechanicalWorkspace Vitest 8/8. No Chromium binary exists in this sandbox; Playwright runs in CI. |
| 11.004 whole-suite row | The 2 failures are the test helper's `tarfile.extractall(filter=…)` on Python 3.11.2 (PEP 706 `filter` landed in 3.11.4; CI pins 3.12). Interpreter artifact, not product code; scoped suites green (98 passed AI venv). |
| 12.001 | C++ library 425 checks/0 failures (standalone g++); service contract tests: catalogue bearing reopen (6204 → 47×47×14 mm measured), incompatible-port `E_THREAD_HAND_MISMATCH`, mechanical-only project without electronics assets. |
| 12.002 | Null-licence fail-open repaired (`dbcdd8797`); part-source rights suite green in the combined run. |
| 12.003 | External-solver parser/gate tests pass; missing-binary strict mode exits 1 by design; real gmsh/ccx/ngspice execution is wired strict in CI (`external-solver-verification.yml`, `plan04-physics-validation.yml --require-all`) because the sandbox has no such binaries (pip gmsh wheel fails headless: libGLU/libXinerama). |
| 12.004 | LibraryShelf Vitest 3/3 (find/preview/insert×2 distinct occurrence ids/undo, denied stage inserts nothing); Playwright spec authored for CI. |
| 12.005 | Qualification suite green (26 tests in the combined 76-test run), MuJoCo 3.17 present (`test_mjcf_scene.py` 9 passed), `/api/assets/qualify` live: missing-dependency fixture → 409 fail-closed. |

## Combined replay

`bash docs/reports/11B.001/replay.sh` at the final head: see
`evidence/summary-2026-12-25.txt` in this folder. The two route-count
steps expect 7 `/api/assets/*` routes (the 12.005 `/qualify` route added
6→7; `tests/test_asset_registry.py` updated in the same commit).

## What remains CI/package-gated (not worker scope)

- Real gmsh 4.12.1 / CalculiX 2.21 / ngspice 42 executions (12.003).
- Playwright browser proofs (11.004, 11.008, 11.013, 12.004) and the
  installed-package launch (11.022) — package/CI gates on the merged tree.
- cmake/ctest C++ profile (no cmake in this sandbox; standalone g++ used).
