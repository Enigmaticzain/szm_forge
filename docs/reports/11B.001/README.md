# 11B.001 · Batch 11 combined product and review packet

[Brief](../../../agent_plans/sets/11B/11B.001.md) · [Return](return.json) · [Progress and repairs](progress.md) · [Replay driver](replay.sh) · [Evidence](evidence/) · [Set 11 recovery map](../../engineering/reviews/SET_11.md)

**Status:** working · **Issued input:** `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` · **Tested revision:** `074d4221d86760e81a090548dc579f2dd58d30d5` · **Controls:** current main `d460619d3b59452c34334a6e7846a3cb313b80fb` · **Branch:** `arena/df4fd913-szm-forge` (the integration branch for this session)

Six checks stay unrun because this host has no frozen Linux archive, no installed executable and no downloadable Playwright browser. They are named row by row in `return.json` with an owner and the exact command. Everything else was re-measured on the combined revision.

## What was combined

All 24 worker submissions were read at their PR heads, merged by their own commits (24 merge commits on top of current main), and re-checked. Adding the worker reports changes dispatch behaviour — `scripts/plan.py` short-circuits any worker whose ready return is already in the tree — so the tree is a real integration, not a file copy.

| Brief | PR | Reported base | Worker tested | Worker status | Scope | Superseded candidates |
|---|---|---|---|---|---|---|
| [11.001](../11/11.001.md) | [#180](https://github.com/Enigmaticzain/szm_forge/pull/180) | `6515c4fb1ff9` | `912bcdfc701e` | ready | report + product | - |
| [11.002](../11/11.002.md) | [#150](https://github.com/Enigmaticzain/szm_forge/pull/150) | `6515c4fb1ff9` | `96c253def386` | working | report + product | - |
| [11.003](../11/11.003.md) | [#134](https://github.com/Enigmaticzain/szm_forge/pull/134) | `6515c4fb1ff9` | `caccda595141` | ready | report + product | - |
| [11.004](../11/11.004.md) | [#173](https://github.com/Enigmaticzain/szm_forge/pull/173) | `6515c4fb1ff9` | `c618c10482ae` | working | report-only | #149, #121 |
| [11.005](../11/11.005.md) | [#165](https://github.com/Enigmaticzain/szm_forge/pull/165) | `6515c4fb1ff9` | `5540ee500fb7` | working | report-only | #147, #123 |
| [11.006](../11/11.006.md) | [#169](https://github.com/Enigmaticzain/szm_forge/pull/169) | `d460619d3b59` | `d90a639f6188` | ready | report-only | #146, #122 |
| [11.007](../11/11.007.md) | [#178](https://github.com/Enigmaticzain/szm_forge/pull/178) | `6515c4fb1ff9` | `8783c5ebc700` | blocked | report-only | - |
| [11.008](../11/11.008.md) | [#179](https://github.com/Enigmaticzain/szm_forge/pull/179) | `6515c4fb1ff9` | `6515c4fb1ff9` | blocked | report-only | #124 |
| [11.009](../11/11.009.md) | [#161](https://github.com/Enigmaticzain/szm_forge/pull/161) | `6515c4fb1ff9` | `af1058d252e2` | ready | report-only | - |
| [11.010](../11/11.010.md) | [#166](https://github.com/Enigmaticzain/szm_forge/pull/166) | `6515c4fb1ff9` | `a68ed4bd8b25` | ready | report + product | - |
| [11.011](../11/11.011.md) | [#172](https://github.com/Enigmaticzain/szm_forge/pull/172) | `d460619d3b59` | `4ec39ac349cb` | ready | report-only | - |
| [11.012](../11/11.012.md) | [#164](https://github.com/Enigmaticzain/szm_forge/pull/164) | `6515c4fb1ff9` | `3c51408a6ca9` | ready | report-only | - |
| [11.013](../11/11.013.md) | [#174](https://github.com/Enigmaticzain/szm_forge/pull/174) | `6515c4fb1ff9` | `6515c4fb1ff9` | blocked | report-only | #132 |
| [11.014](../11/11.014.md) | [#163](https://github.com/Enigmaticzain/szm_forge/pull/163) | `d460619d3b59` | `7378d3314609` | working | report-only | - |
| [11.015](../11/11.015.md) | [#167](https://github.com/Enigmaticzain/szm_forge/pull/167) | `d460619d3b59` | `ce8838f2fad1` | ready | report-only | - |
| [11.016](../11/11.016.md) | [#168](https://github.com/Enigmaticzain/szm_forge/pull/168) | `6515c4fb1ff9` | `c9e90fa69f22` | ready | report-only | - |
| [11.017](../11/11.017.md) | [#170](https://github.com/Enigmaticzain/szm_forge/pull/170) | `6515c4fb1ff9` | `fd8e5db9c583` | working | report-only | #129 |
| [11.018](../11/11.018.md) | [#162](https://github.com/Enigmaticzain/szm_forge/pull/162) | `d460619d3b59` | `ba2deb6b5e72` | ready | report-only | - |
| [11.019](../11/11.019.md) | [#171](https://github.com/Enigmaticzain/szm_forge/pull/171) | `6515c4fb1ff9` | `116a861c4f12` | blocked | report-only | #131 |
| [11.020](../11/11.020.md) | [#177](https://github.com/Enigmaticzain/szm_forge/pull/177) | `6515c4fb1ff9` | `4cf8ac79db2f` | ready | report-only | - |
| [11.021](../11/11.021.md) | [#176](https://github.com/Enigmaticzain/szm_forge/pull/176) | `6515c4fb1ff9` | `e2dfd2542eef` | working | report-only | - |
| [11.022](../11/11.022.md) | [#175](https://github.com/Enigmaticzain/szm_forge/pull/175) | `6515c4fb1ff9` | `a03bea53fabd` | blocked | report-only | #133 |
| [11.023](../11/11.023.md) | [#137](https://github.com/Enigmaticzain/szm_forge/pull/137) | `6515c4fb1ff9` | `ed7aa796084a` | blocked | report-only | - |
| [11.024](../11/11.024.md) | [#128](https://github.com/Enigmaticzain/szm_forge/pull/128) | `6515c4fb1ff9` | `61e63fbd4b5e` | blocked | report-only | - |

Duplicate-ID candidates were reconciled by supersession recorded in the newer report itself (`return.prior-pr*.json`, or the PR description): 11.004 #173 over #149 and #121, 11.005 #165 over #147 and #123, 11.006 #169 over #146 and #122, 11.008 #179 over #124, 11.013 #174 over #132, 11.017 #170 over #129, 11.019 #171 over #131, 11.022 #175 over #133. The older heads are left untouched: nothing is closed or deleted from here, and their evidence remains reachable.

Two workers reported a base that is not the issued Set 11 input: 11.006, 11.011, 11.014, 11.015 and 11.018 started from current main `d460619d3`, and 11.001 started from `912bcdfc7` (its report said `6515c4fb`, which is not an ancestor of its branch — the reason its own `required-return` check failed). The real values are recorded above; 11.001's report is corrected in this PR.

## Product changes in this PR

Four paths outside `docs/reports/`, all in commit `074d4221d`:

| Path | Why |
|---|---|
| `ai_service/main.py` | Applies `docs/reports/11.002/registration.patch`. Without it the merged `assets/registry.py` and `assets/routes.py` are dead code: the entry point now reports 109 routes, 6 of them `/api/assets/{inspect,providers,query,receipts,stage,store}`. |
| `ai_service/assets/permissions.py`, `ai_service/assets/__init__.py`, `tests/test_asset_permissions.py` | Applies `docs/reports/11.019/proposed-fix.patch`. A cached approval is now bound to a dependency-tree digest, so a dependency-only change, a nested addition or a replacement invalidates it; legacy caches fail closed when dependencies exist. This is the defect that kept 11.019 blocked. |
| `tests/test_cad_service_contract.py` | The two exact-kernel acceptance tests that 11.001 added failed `503 Datum-referenced plates require the OpenCascade backend` in a mesh-only runtime. Both now carry the same `STEP_CAPABLE` skip guard the file already uses. Exact-runtime coverage is unchanged (43 passed); the mesh runtime reports 39 passed / 4 skipped instead of 2 failures. |
| `scripts/test_set_cycle.py` | `test_dispatch_is_separate_from_review` assumed a pristine tree. It now counts ready returns exactly as `plan.py` validates them, asserts the paired verification notes for `--set 11`, and resumes a still-pending worker. This ports the four equivalent proposals (11.010, 11.011, 11.016, 11.020) in their validated form. 11.009's alternative `plan.py` patch was **not** taken: it changes dispatch semantics rather than the test that mis-stated them. |

Repairs to merged worker evidence, because they broke gates:

- `docs/reports/11.001/return.json` — `defects` was empty, which makes `returns.validate` raise and `scripts.test_set_cycle` fail; `base` reset to the real branch point `912bcdfc701e4faa98054b5a3a1eec0977e51265`. The claim itself (43 contract tests) reproduces.
- `docs/reports/11.023/controls/gate-run.txt` — trailing blank line at EOF, which made `git diff --check` fail.
- `docs/reports/11.001/return.json` also had its four rows relabelled to the brief's own `[C1]`/`[C2]`/`[C3]`/`[negative]` sentences so `returns.coverage()` can match them; the commands, measurements and the worker's extra STEP row are untouched.

No other worker byte was edited. The evidence files that the replay harnesses rewrite (`11.006/reopened-project.v1.json`, `11.015/reader_output.json`, `11.022/evidence/`) are restored at the end of `replay.sh`.

## Environment for this run

| Item | Value |
|---|---|
| Host | Linux 6.1.158+ x86_64, 2 cores, 4 GB RAM, 14 GB free before setup |
| Python / Node | CPython 3.11.2 / Node 22.22.3, npm 10.9.8 |
| Exact kernel | `.venv-cad`: CadQuery 2.8.0 with OCP over OCCT 7.9.3, load-time `libGL` stub from `scripts/build_libgl_stub.sh` (headless kernel paths only) |
| Mesh runtime | `.venv`: FastAPI 0.104.0, pydantic 2.5.0, trimesh, manifold3d, shapely, numpy, scipy, pandas |
| USD / MuJoCo | usd-core 26.11 (`pxr`), MuJoCo 3.17.0 installed for the live layers |
| Workshop | `npm ci` in `new ui` (264 packages), vitest 4.1.10, vite 7.3.2 |
| Not available | cmake/ctest, Qt, a Playwright/Chromium browser, a frozen AppImage, NVIDIA Hub access |

## Combined result

`bash docs/reports/11B.001/replay.sh` runs 37 steps and all of them matched their expectation on `074d4221d`. The per-step log is `evidence/summary.txt` and one file per step.

| Group | Measured on this revision |
|---|---|
| Brief baseline | `git diff --check` clean for product paths; 61 whitespace hits remain only inside `docs/reports` (patch context lines and STEP/text byte captures); `scripts` suite 50 tests OK; `forge_dev.py doctor` exit 0; `plan.py --check` verified 252 worker assignments; `returns.py board 11` from a clean `origin/main` worktree |
| CAD contract | exact runtime 43 passed; mesh-only runtime 39 passed, 4 skipped |
| Assets and documents | registry + permissions 41 passed; scene/document suite 138 passed, 13 skipped (after MuJoCo was installed); section/contact/starter/metrology 89 passed, 3 skipped; bench + recovery 34 passed |
| Worker harnesses | 11.004 26/26, 11.005 PASS, 11.007 49/49, 11.009 exit 0, 11.010 ok, 11.011 21/21, 11.012 OK, 11.015 all PASS, 11.016 44/44, 11.017 PASS, 11.019 38/38, 11.021 6/6, 11.022 40/40 |
| Workshop | `npm test` 484 passed / 1 skipped in 56 files, `tsc --noEmit` clean, `vite build` ok, glTF suite 24 passed twice, mate replay 3 files / 15 tests |
| Negative controls | mutated USDA rejected, wrong BOM total rejected, dependency-only cache change invalidated, blank ready-return field rejected |

## Residual checks and who owns them

| Group | Rows | Owner and first command |
|---|---|---|
| Frozen package: identity, install, run, export, rollback, cold/warm budgets | 11.003 (downloaded artifact), 11.011 none, 11.022 (installed binary), 11.023, 11.024, 10.002, 10.010, 10.023 | Independent package verifier on a supported Linux host: `ARCHIVE=... TESTED_SHA=... bash scripts/smoke_downloaded_release.sh` then `scripts/verify_workshop_identity.py` |
| Browser/WebViewer: inspector freshness, editable example, assistant citation, tree selection, 11.020 screenshots, 11.019 browser pass | 11.008, 10.003, 10.004, 10.007 | Desktop inspector reviewer with Playwright installed: `bash docs/reports/11.008/replay/run-replay.sh` |
| Live provider access | 11.014, 10.015, the live-input half of 11.021 | Provider access reviewer with Hub credentials and a permitted asset |
| Historical gap | 11.024's "published 10B handoff" row | Batch lead: `docs/reports/10B.001` holds `draft.json` only; no 10B handoff was ever published |

## Rollback

`git reset --hard d460619d3b59452c34334a6e7846a3cb313b80fb` returns the integration branch to current main. Reverting `074d4221d` alone removes the four product paths above and leaves every worker report in place; no worker PR is merged by this one, so each stays reviewable on its own branch.
