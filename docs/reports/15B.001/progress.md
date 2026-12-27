# 15B.001 · Integrate execution batch 15 — combined product integrated for 4 of 5 returns, blocked on 15.002 + review

**Owner** Integration lead (this session; single writer for `integration/batch-15-product`)
**Issued base** `46b2c62d51a19dc8f685f383682791225db6dc41` — the base every batch-15 worker return declares, and the common merge base of all four submissions. The integration branch starts at `origin/main` `5cc2c222d`, which descends from the issued input (`git merge-base --is-ancestor 46b2c62d origin/main` → yes, verified before stamping).
**Integration branch** `integration/batch-15-product` in worktree `/home/user/wt-batch15-product` (branch created from `origin/main` per the brief; the session branch was left untouched).
**Tested head** `47f46de47604a6e968cec2a1e7f7455fcaabf270` — every product check below ran at this commit. The report commit adds only `docs/reports/15B.001/` and does not change product content.
**Verdict** `blocked`. The combined product of 15.003 + 16.001 + 17.001 + 21.001 is integrated and all reachable checks pass, but 15.002 has no return anywhere, 16.001 carries its own blocked checkpoint, the mandatory independent reviewer replay has not happened, and `scripts/plan.py`, `scripts/returns.py` and `scripts/finish.py` are hard-gated by the Set 11 SOURCE ancestry control in this sandbox. Nothing is published as ready and no handoff chain is claimed.

| Command | Result |
|---|---|
| `python3 -B scripts/plan.py --check` | **GATED** — "Plan withheld. Fetch full main history with scripts/resume.sh. Cannot verify the Set 11 source." `scripts/dispatch.py` anchor() requires SOURCE `6515c4fb…` and ARCHIVE `b820db30…` to be ancestors of `origin/main`; SOURCE is not (this clone's history is already complete — `git fetch --unshallow` reports "complete repository does not make sense" — and SOURCE exists only on the old branch `origin/arena/65002786-szm-forge`). Not bypassable in-sandbox; not faked. |
| `python3 -B scripts/returns.py board 15 --github` | **GATED** (same anchor). Replaced by a manual PR/branch/report matrix — see §1. |
| `python3 -B scripts/plan.py --context 15B.001` | **GATED** (same anchor). `product_sha` could not be read from the dispatcher; `base` was taken from the four worker returns' own `base` field instead. |
| `git status` / `git fetch` / `git worktree list` / `git branch -r` / `gh pr list` | all executed at integration start; state recorded in §1. |
| `python3 -B scripts/forge_dev.py doctor` | git, g++, node, npm available; fastapi/pytest/cadquery/httpx available in the pinned venv; libGL.so.1 via the documented headless stub; cmake/ctest/ccx/ngspice/code-review-graph absent. |
| baseline tooling suite | `python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev` → `Ran 57 tests … OK` (29.022 s). |

Raw evidence: `evidence/` in this directory. Every claim below names the file that measured it.

## 1. Submission matrix (read from Git and GitHub, not from prose)

| ID | Owner (brief) | Submission | Head | Declared `status` / `tested` | Integration action |
|---|---|---|---|---|---|
| 15.002 | Library release engineer | **none** | — | — | No branch, no PR, no report on any ref (evidence/15.002-absence.txt). Only `agent_plans/sets/15/15.002.md` exists, untouched. Checkpointed and returned to owner (§5). |
| 15.003 | Assembly interaction engineer | PR #222 (open) | `72060503983eab5510e87defe7f1f85c621a7e96` | `working` / `d784646170f3c3cfb44c308b3e1d26d104e4cc65` | Merged second; conflict with 17.001 resolved (§2); native fixtures replayed (57/145/55/41 checks). |
| 16.001 | CAD rendering engineer | PR #226 (draft → mergeable) | `d726af2a2ad7b3428a9e1805ffe88eb04d11cda8` | `blocked` / `378ec94b0ac929d0b0867a6779c8d7edb3707c41` | Merged first (clean, 4462 insertions across 12 files); display-cache suite 66 passed + 274 subtests; replay.py re-run on the combined head (§3). |
| 17.001 | CAD kernel engineer | PR #224 (**merged**) | `a25497cd213dd4982f6613d7dd4620ffc49d3d42` | `working` / `2ca0e99f16b91aa9d700c90aa66033098b789b74` | Already in main = part of the integration base; mate-reference suites replayed on the combined head (pytest 11 + 147, native 25 + 41). |
| 21.001 | Library UI engineer | PR #223 (**merged**) | `5e6196ef3b16dff524112db79f1e57a3f5e4ada8` | `ready` / `e6bb6a476f15b7e904878ed534ac54084c1fdc72` | Already in main; catalogue suites replayed on the combined head (pytest 26 + 51 subtests, vitest 16). |

All four worker heads share merge base `46b2c62d`, so the deltas were mutually independent; the only overlap that survived into the integration was 15.003 × 17.001 on `src/Assembly/AssemblyGraph.*` (17.001/21.001's `cad_service` overlaps were already resolved by their merges to main before this batch started; 16.001's `webui` file does not collide with 21.001, which touched `new ui` only).

## 2. Integration mechanics

1. `git worktree add -b integration/batch-15-product /home/user/wt-batch15-product origin/main` at `5cc2c222d`.
2. `git fetch origin pull/226/head:pr-16-001 pull/222/head:pr-15-003`; merge `pr-16-001` → clean; merge `pr-15-003` → one conflict hunk in each of `src/Assembly/AssemblyGraph.cpp` (markers at 707/892/913) and `.hpp` (353/379/387).
3. Resolution (evidence/merge-conflict-resolution.txt): both sides are end-of-file method additions; git aligned `return resolved;` (17.001) against `return world;` (15.003) and shared the final `}`. Neither side was taken wholesale — both blocks kept, one closing brace per method; a brace-count check caught that marker-only deletion yields 163 closes vs 164 opens, then `g++ -fsyntax-only` and all native fixtures verified the seam. The `.hpp` needed only marker deletion (declarations).
4. Merge commit `47f46de47`; no other product file touched by the integration itself.

## 3. Combined checks (all at `47f46de47`; per-file details in evidence/)

| Check | Result |
|---|---|
| `git diff --check origin/main...HEAD` | exit 2 — four findings, **all** in `docs/reports/15.003/` evidence/patch artifacts (D15B-02, Low); product clean; originals kept |
| baseline unittests (5 modules) | 57/57 OK |
| 15.003 native fixtures | 57 + 145 + 55 + 41 = 298 checks, 0 failures |
| 17.001 native fixtures | 25 + 41 = 66 checks, 0 failures |
| 17.001 pytest (core + broad regressions) | 11 passed; 147 passed, 1 skipped, 16 subtests |
| 21.001 pytest + vitest | 26 passed + 51 subtests; 16 passed |
| 16.001 pytest + replay.py | 66 passed + 274 subtests; replay exit 0 (100 IDs/axes/transforms/BOM equal; 8.0 mm major, 1.25 mm pitch in tolerance; STEP 501 `mesh_native_definition`; peak RSS 604.7 MiB) |
| negative control (15.003 seat gate disabled) | 11/57 fixture checks fail, exit 1; restore byte-identical |
| negative controls (16.001 replay internals) | wrong tessellation + scaled pitch correctly flagged |
| `new ui` npm ci / test / build | exit 0; 527 passed, 2 expected-fail, 1 skipped; build OK |
| `new ui` tsc --noEmit | 2 TS2322 errors in `mixedUnitBaseline.test.ts` — **reproduce byte-identically on origin/main** (D15B-03, pre-existing) |
| webui npm ci / tsc / build / test:catalog | exit 0 across the board; catalog 9 pass / 0 fail |
| `git rev-parse HEAD` | `47f46de47604a6e968cec2a1e7f7455fcaabf270` |

Environment: Python 3.11.2 venv with the pinned `cad_service/requirements.txt` + pytest + `httpx>=0.27,<0.28` + networkx (D15B-05); libGL stub per `scripts/build_libgl_stub.sh`; node v22.22.3; browser downloads skipped, so Playwright e2e was not run (CI owns the browser replay).

## 4. Defect register

- **D15B-01 (High, 15.002)** — no return exists at all; see §5.
- **D15B-02 (Low, 15.003)** — `git diff --check` whitespace in worker evidence/patch artifacts only; owner should strip and re-verify `git apply --check` (passes today); original evidence intentionally unmodified.
- **D15B-03 (Medium, pre-existing on main, first affected earlier set)** — `new ui` typecheck fails on `src/offline/mixedUnitBaseline.test.ts` 20–21 on main **and** here; vitest passes; predates batch 15; recorded for the offline-baseline owner.
- **D15B-04 (Medium, 16.001)** — worker blocked checkpoint carried unchanged: `assembly_report.py` left read-only → `geometry_revisions_equal false`; OCP/Py3.12 exact-export probe not runnable here; no independent reviewer yet.
- **D15B-05 (Low, environment)** — Python 3.11.2 vs pinned-qualified 3.12.x; networkx needed ad hoc by trimesh graph paths (5 `test_cad_drawing_9001` failures without it, identical on main); cmake/ctest/ccx/ngspice absent; no Playwright browsers.
- Failed attempts kept on record: naive marker-only conflict resolution (163 closes) corrected before commit; first libGL stub build failed on the symlinked venv (`find` does not descend; fixed via `SZM_CAD_VENV`).

## 5. 15.002 checkpoint and exact resume command (brief §3 requirement)

**State**: missing. No branch, no PR (searched all states), no `docs/reports/15.002/` on any ref; the only artifact on origin is the untouched plan file. The candidate branch `origin/arena/65002786-szm-forge` predates batch 15 (it carries the Set 11 SOURCE commit and 10B.001 files only). There is nothing to reproduce, repair or replay — the failure mode is "never started".

**Returned to owner**: Library release engineer, per `agent_plans/sets/15/15.002.md` (versioned pack format with manifest + SPDX/data-grant validation, transactional install with last-good snapshot, two version fixtures and interrupted-install tests; acceptance: v1-pinned project opens with original geometry after v2 install; truncated pack and byte-changed mesh rejected before index replacement).

**Exact resume command for the owner**:
```sh
git fetch origin && git worktree add /tmp/wt-15002 -b arena/15.002 origin/main \
  && cd /tmp/wt-15002 && python3 -B scripts/plan.py --context 15.002
# implement per agent_plans/sets/15/15.002.md, replay its acceptance checks,
# write docs/reports/15.002/return.json (base=46b2c62d5…), push, open the PR.
```

**Exact resume command for the next 15B.001 integrator** (after 15.002 and the reviewer fixes exist):
```sh
git fetch origin && git worktree add /tmp/wt-15b-r2 -b integration/batch-15-product-r2 origin/main \
  && cd /tmp/wt-15b-r2 \
  && git merge --no-edit integration/batch-15-product \
  && git merge --no-edit <15.002 PR head> \
  && git diff --check origin/main...HEAD \
  && python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev \
  && python3 -B scripts/forge_dev.py doctor \
  && python3 -B -m pytest tests/test_mate_reference_preservation.py tests/test_catalogue_index.py tests/test_cad_catalog_contract.py tests/test_standard_part_display_cache.py -q \
  && (cd "new ui" && npm ci && npm test && npx tsc --noEmit && npm run build) \
  && git rev-parse HEAD
# then update the [15B.001] PR, hand-stamp the new tested commit, and (from a control
# checkout where plan.py --check passes) run scripts/finish.py NUMBER with --integrate.
```

## 6. What is still open (kept this return blocked)

1. Independent reviewer replay on `47f46de47` (never self-approve) — the PR body lists the replay matrix.
2. 15.002 execution and re-integration (D15B-01).
3. 16.001's own blocked checkpoint (D15B-04).
4. D15B-02 / D15B-03 cleanups.
5. `scripts/finish.py NUMBER` + dispatch verification (`plan.py --check`, `--next` issues batch 16) from a control checkout where the Set 11 SOURCE gate is satisfiable. `docs/reports/15B.001/handoff.json` is written as an explicitly **unpublished draft** — per the brief it may only be published with a contiguous chain and a real reviewer.

## 7. Rollback

Close the PR and `git push origin --delete integration/batch-15-product`; remove the worktree. `origin/main` is still `5cc2c222d` — nothing merged, nothing lost (17.001/21.001 remain on main; 15.003/16.001 remain at their own PR heads). The local `pr-*` refs and `/tmp` fixtures are disposable.
