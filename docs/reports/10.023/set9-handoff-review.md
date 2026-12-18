# Set 9 combined handoff — independent review and publication (issue #91)

- **Date:** 2026-12-18 (UTC)
- **Reviewer:** arena/624c6428-szm-forge session (plan 10.023 owner), independent of
  both return authors (PR #84 = arena/12d05e70, PR #87 = arena/3d4ec5e2)
- **Issue:** #91 — *10.003 blocked: owner-reviewed Set 9 combined handoff not available on main*
- **Published handoff SHA (on `main`):** `3cf23cb9059df6066145b50d64f2f23224df7cdf`
- **Parents:** `fb0344f4cbdf774cdefd8be4f6c416659cc95107` (main + PR #84, merged via
  `gh pr merge84 --merge`) + `5b1f7992c0324054ddebbedf292a5506ab6217ec` (PR #87 head)

## 1. Why this was needed

Issue #91 required one fetched, combined commit containing **the integrated product
(Sets 2–5, PR #84)** *and* **the Set 9 drawing (PR #87)**, independently reviewed and
published on `main`, before any Set 10 worker edits product code. Neither
`main` (control checkout), nor PR #87 alone, nor PR #84 alone contained both inputs.

The owner's first attempt, **PR #103** ("10.017 · … combine Set 9 handoff", head
`683ed1b709bc`, product head `eaac015076bf`), combined `main` + PR #87 only. That is a
valid drawing base but it does **not** carry the integrated product
(`new ui/src/offline/mixedUnitExample.ts`, the F23 `open-example.spec.ts`, unit-aware
viewport helpers and the File action are all absent from `main` and from a
`main`+`#87` combination), so issue #91 was still unsolved: 10.003's 3.002/F23 inputs
would be missing. This report records the full solve.

## 2. Independent review of the two returns

### 2.1 PR #87 — Set 9 drawing (`5b1f7992c032`, 11 files, +20 908)

- All 7 checks **SUCCESS** (Full App Build, Pipeline/React, C++, Python AI, hygiene,
  verify-stack ×2) at review time; 0 prior reviews.
- `tests/test_cad_drawing_9001.py` — **5/5 passed** on the PR head. The tests read the
  exported DXF back with **ezdxf** (a separate reader from the generator), never the
  generator's own JSON, and cover exactly plan 9.001's acceptance:
  - `test_independent_readback_measures_plate_and_central_hole` (100 × 60 × 6 mm, Ø9 mm),
  - `test_hole_edit_regenerates_drawing_after_save_and_reopen` (Ø9 → Ø10 edit),
  - `test_missing_reference_is_identified_not_replaced`,
  - `test_model_space_values_at_two_scales`,
  - `test_failing_control_naive_replacement_would_be_detected`.
- Broader selection `-k "drawing or dxf or cad"`: **13 passed**.
- Design note: fixtures are committed (`tests/fixtures/drawing/plate_100x60x6*.dxf|json`),
  and the handoff report `docs/reports/9.001/handoff.md` ships in the PR.

### 2.2 PR #84 — integrated Sets 2–5 product (`6c89ea7b9f20`, 304 files, +50 073)

- 0 prior reviews. Check profile matches `SET_7.md`'s documented state exactly:
  **SUCCESS** — tooling, exact-plate, zero-dependency Python benchmarks, repository-guard,
  verify-stack ×2, Build C++ Engine, verify-group2 ×2, Python + C++ validation, Test
  Python AI Engine; **FAILURE** — Build React Frontend and Build Full App (Linux),
  both the documented **F23** e2e failure (receiving job 10.003). No new failures.
- SET_7.md already records the deep line-level review of this return; this review
  re-verified identity, ancestry (`1210168c9` review base contained), and test behaviour
  (below) rather than re-reading all 50 k lines.

### 2.3 Local baseline comparison (environment honesty)

Local venv has **no OpenCascade/cadquery kernel**, so the full `tests/` suite was run
twice and diffed instead of trusted in absolute terms:

| tree | result |
|---|---|
| PR #84 head alone | 22 failed, 266 passed, 21 skipped, 328 subtests |
| combined handoff | 22 failed, 271 passed, 21 skipped, 328 subtests |

`diff` of the two FAILED lists: **identical** (14 × `test_cad_plate_hole` — "Datum-
referenced plates require the OpenCascade backend"; 6 × `test_metrology_oracle`;
2 × `test_install_desktop_linux` — all kernel/system-dependency, present on the
baseline too). The combined tree adds exactly **+5 passes** = the new drawing tests.
**Zero regressions attributable to the combination.** In CI, where the kernel deps are
installed, PR #84's "Test Python AI Engine" is SUCCESS.

## 3. The combination (three-way merge, main + #84 + #87)

Both merge orders conflict in exactly three files (verified in a scratch worktree
before touching `main`). Resolutions follow `SET_7.md` / plan README guidance —
*preserve newer work, union shared edits, never copy an older file over a newer one*:

| file | conflict blocks | resolution |
|---|---|---|
| `cad_service/documents.py` | 4 | keep #84's rewritten `DocumentStore` (atomic writes, revision conflicts, derived caches); re-apply #87's `drawing` key plumbing (setdefault, v0 migration, `create()`, `update()` params/body) |
| `cad_service/main.py` | 5 | #84's import set + endpoint set; add #87's `DrawingExportRequest`, `drawing:` fields on create/update requests, `drawing=` argument on the PUT update route (git had mispaired #87's update body against #84's mass-properties body — kept #84's mass-properties body, re-added `drawing=` at the real call site); keep #87's `POST /cad/drawing/export` (auto-merged) |
| `new ui/src/offline/dxfImport.ts` | 4 | #84's physical-scale unit contract (`unitInfo`, `$INSUNITS` table) + #87's `DIMENSION`/`CIRCLE` parsing; result carries `unitInfo`, `dimensions` **and** `circles` |

`new ui/src/offline/dxfImport.test.ts` auto-merged (both suites' imports exist in the
merged module). One missing `}` from the first `dxfImport.ts` resolution attempt was
caught by `tsc` before landing and amended into the merge — the verification step did
its job; no broken file ever reached `main`.

## 4. Verification of the combined tree (all before publishing)

- `from cad_service.main import app` → OK, 36 routes.
- Drawing tests: **5/5 passed**.
- Full `tests/`: failure set byte-identical to the #84 baseline (§2.3).
- `new ui`: `npm ci` (puppeteer download skipped — network policy), `tsc --noEmit`
  **clean**, `npm test` (vitest) → **50 files / 379 tests, all passed** (includes both
  dxfImport suites, drawing fixtures, unit-viewport and F23-adjacent unit tests).
- `webui`: `npm ci` + `npm run build` → success (`dist/index.html` 5 615 kB), covering
  the `CadWorkbench.tsx` changes.
- On the 10.023 branch merged with this handoff: `scripts/test_workshop_identity.py`
  **24 passed**, full `scripts/` suite **67 passed + 23 subtests**, `scripts/plan.py --check`
  → "Verified 231 jobs in 67 sequential sets".

## 5. Publication

1. `gh pr merge84 --merge` → `main` = `fb0344f4cbdf774cdefd8be4f6c416659cc95107`
   (2026-12-18T08:12:25Z). GitHub's merge tree (`2542b49ed4…`) verified **byte-identical**
   to the locally tested `main`+`#84` tree.
2. PR #87 could not be merged with `gh pr merge` afterwards — both PRs conflict in the
   three files above, and updating either PR's branch would mean pushing to another
   session's branch (forbidden). Instead the **exact tested merge tree**
   (`78e3531b60…`, the tree verified in §4) was committed with `git commit-tree` against
   parents (`fb0344f4c`, `5b1f7992c0`) and fast-forward pushed:
   `git push origin 3cf23cb90…:main` — no force, no history rewrite.
3. Result: `main` = **`3cf23cb9059df6066145b50d64f2f23224df7cdf`**; both PR heads are
   ancestors of `main`; **PR #84 MERGED** (08:12:25Z), **PR #87 MERGED** (08:13:59Z,
   GitHub's containment detection). Spot-check on `main`: `open-example.spec.ts` ✓,
   `tests/fixtures/drawing/plate_100x60x6.dxf` ✓, `tests/test_cad_drawing_9001.py` ✓.

## 6. CI status on the handoff SHA (main push)

## 6. CI status on the handoff SHA (main push `3cf23cb90`)

| run | job / step | result |
|---|---|---|
| [50254872689](https://github.com/Enigmaticzain/szm_forge/actions/runs/50254872689) Repository hygiene | — | ✅ success |
| [50254872792](https://github.com/Enigmaticzain/szm_forge/actions/runs/50254872792) Integration Checks | — | ✅ success |
| [50254872714](https://github.com/Enigmaticzain/szm_forge/actions/runs/50254872714) SZM Forge Pipeline | Test Python AI Engine | ✅ success |
| | Build C++ Engine | ✅ success |
| | Build React Frontend | ❌ failure — **step 8 “Test UI (E2E)”** (= F23) |
| [50254872643](https://github.com/Enigmaticzain/szm_forge/actions/runs/50254872643) Full App Build & Release | Build Full App (Linux x86_64) | ❌ failure — **step 8 “Build and test new ui (Workshop 3D)”** (F27-adjacent); Publish verified tag release skipped |

The two failures are the **same two jobs at the same step 8** as F28’s original
failed jobs (154576803225 / 154576770415, §F28 of `DEFECTS.md:43`) and as PR #84’s
own pre-merge CI — the pre-existing **F23 / F27** defects with receiving jobs
10.003 / 10.010, not combination regressions (every other check is green;
step-level identity confirmed via the jobs API — run-log blobs remain unreachable
from this sandbox, so the failing assertion line is cited from SET_7/DEFECTS.md
rather than re-downloaded). The intermediate push `fb0344f4c` (PR #84 merge alone)
was green on hygiene / tooling / stack / physics / integration; its Full Build was
cancelled by the handoff push’s `cancel-in-progress` concurrency and superseded by
the runs above. Nothing was re-run, skipped or edited to change these results.

## 7. What stays open on this handoff (never suppressed)

- **F23** (`open-example.spec.ts:129`, File → Open → STEP) and the **F27-adjacent**
  Workshop Linux step failure remain **open product defects** with receiving jobs
  **10.003** and **10.010**; they are expected red on the handoff, exactly as SET_7
  documented for the combined product. No test was skipped, xfailed or edited to make
  checks green.
- Local-only: the 22 kernel-dependency failures of §2.3 (no OCP in this sandbox's venv).
- Acceptance records stay owner-only (`scripts/plan.py --accept/--close`); this report
  is verification evidence, not an acceptance decision. Nothing was self-approved.

## 8. How other workers use the handoff

```bash
git fetch origin
# dispatch with the combined handoff (plan.py --base is per-dispatch, no branch change):
python3 scripts/plan.py --prompt <N.XXX> --base 3cf23cb9059df6066145b50d64f2f23224df7cdf
# isolated checkout for product work:
git worktree add /tmp/szm-handoff 3cf23cb9059df6066145b50d64f2f23224df7cdf
python3 scripts/plan.py --check          # 231 jobs / 67 sets
```

PR #103 (`main`+`#87` only) and the branch-local base `8fe8c6935dee…` (10.016's
comment) are **superseded** for handoff purposes: use `3cf23cb90…`, which carries both
the drawing and the integrated product. PR #103's own 10.017 MJCF work is unaffected
and remains that session's feature PR.

## 9. Replay commands for an independent checker

```bash
git fetch origin
git worktree add /tmp/handoff-replay 3cf23cb9059df6066145b50d64f2f23224df7cdf
cd /tmp/handoff-replay
python3 -m venv .venv && .venv/bin/pip install -r cad_service/requirements.txt pytest
.venv/bin/python -B -m pytest -q tests/test_cad_drawing_9001.py     # expect 5 passed
cd "new ui" && PUPPETEER_SKIP_DOWNLOAD=1 npm ci && npx tsc --noEmit && npm test  # 379 passed
```
