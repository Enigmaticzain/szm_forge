# P01 evidence report · routing.diff

**Job:** P01 (`Tools` · review `#50` · return `routing.diff`) from [PARALLEL.md](https://github.com/Enigmaticzain/szm_forge/blob/docs/parallel-review-2026-12-14/agent_plans/75-day-plan/PARALLEL.md), coordination branch `docs/parallel-review-2026-12-14`.
**Status: PASS** for the narrow check on the pinned review head. The diff is a *proposal for the architecture owner of #50*; nothing was pushed to #50, to main, or to any shared checkout. Only the owner may record acceptance.

## 1. Exact input SHAs (all verified with Git in an isolated clone)

| Role | SHA | Verification |
| --- | --- | --- |
| Approved product (#48) | `86967f4b900bfefca1635a841a4810d6dd13e23f` | `git cat-file -t` → `commit` |
| Pinned review head (#50) | `e4df09db1e44cf8d3b82e22f50e53faf4570fec7` | `git cat-file -t` → `commit` |
| Coordination plan head (job source) | `6cc26c449ba58fa3313b8d367e790d21e7272c4b` | `parallel.py --brief P01` runs from this head |
| Recorded decisions (carried forward) | `62c65fc68bfc74d971c2d8df0ee62d724863c758` → `4c0b9d0ebecd404f4de0540a3bc0aec50d0c5570` | plan copy matches source (INTEGRATION_REVIEW §1) |
| #50 head at job start (advanced) | `bd4ac0bed5150f51601d0b1298efea584fae38ad` | `gh pr view 50` headRefOid |
| #50 head during job (advanced again) | `9f66fe9a04206c78d641039db5a2a5e6cc097819` | `gh pr view 50` headRefOid, updated 2026-12-14T06:00:30Z |

Brief obtained with `python3 -B agent_plans/75-day-plan/parallel.py --brief P01` in the coordination checkout (exit 0).

## 2. Head-movement delta (common rule 1 — refreshed job requested before attribution)

- `e4df09db1 → bd4ac0bed`: **4 commits, 40 files, +900 / −281** — `c0539659f docs: organize repository navigation and current status`, `393ae7a44 fix: repair source aliases and imported-code verification`, `41aecdd30 test: validate repository navigation links safely`, `bd4ac0bed fix: support Plan 04 summaries outside the repository`.
- `bd4ac0bed → 9f66fe9a0`: **2 commits, 149 files, +662 / −608** — `58567d116 refactor: organize repository paths and retained assets`, `9f66fe9a0 docs: refresh repository status and branch inventory`.
- **Relevance to P01 (checked, not assumed):** the `task_readiness`/`roadmap_task_cards` body is **byte-identical** across `e4df09db1`, `bd4ac0bed` and `9f66fe9a0` (`diff` of the function region → no output), and the four task tests are **byte-identical** across all three. `git apply --check routing.diff` succeeds against all three heads.
- Per the rule, results are attributed only to the **pinned head `e4df09db1`**. Informational reruns at both advanced heads are included in §7; formal attribution to a moving head requires a refreshed job.

## 3. Tool versions / environment

Python 3.11.2 (`/usr/bin/python3`) · Git 2.39.5 · Linux 6.1.158+ x86_64. Standard library only (no installs). No builds were executed; unittest runs were sequential (well under the two-build limit). No network access was used beyond `git fetch` of this repository's refs and `gh pr view`.

## 4. Minimal input (rerunnable construction)

```sh
git clone --filter=blob:none --single-branch \
  --branch docs/parallel-review-2026-12-14 \
  https://github.com/Enigmaticzain/szm_forge.git coord
cd coord
git fetch origin 86967f4b900bfefca1635a841a4810d6dd13e23f \
  e4df09db1e44cf8d3b82e22f50e53faf4570fec7 \
  bd4ac0bed5150f51601d0b1298efea584fae38ad \
  9f66fe9a04206c78d641039db5a2a5e6cc097819

# A — #50 pinned alone (no dispatch.py):
mkdir A && git archive e4df09db1 scripts agent_plans/roadmap_2026-12-07 | tar -x -C A
# B — combined tree, coordination plan (recorded decisions, approved_base set):
mkdir B && git archive e4df09db1 scripts agent_plans/roadmap_2026-12-07 | tar -x -C B
cp -a agent_plans/75-day-plan B/agent_plans/
# C — combined tree, plan from product #48 (approved_base null / HOLD):
mkdir C && git archive e4df09db1 scripts agent_plans/roadmap_2026-12-07 | tar -x -C C
git archive 86967f4b9 agent_plans/75-day-plan | tar -x -C C
```

Extract integrity: `diff` of `B/scripts/forge_dev.py` and `B/scripts/test_forge_dev.py` against `git show e4df09db1:…` → **no output** (byte-identical).

## 5. Defect reproduction — deliberately failing case (pre-fix)

Four task tests (`python3 -B -m unittest scripts.test_forge_dev.ForgeDevTests.<name>` for `test_task_readiness_reads_current_roadmap_batch_without_claiming_it`, `test_task_listing_reports_planned_ids`, `test_task_readiness_delegates_to_existing_dispatcher`, `test_task_readiness_does_not_infer_when_registry_is_absent`):

| Scenario | Without dispatch.py (A) | With dispatch.py, coord plan (B) | With dispatch.py, product plan (C) |
| --- | --- | --- | --- |
| Pre-fix result | **4/4 OK, exit 0** | **FAILED (failures=2), exit 1** | **FAILED (failures=2), exit 1** |
| Failing assertions | — | `task_readiness(ROOT, card="00B")` → `2 != 0`; listing → `'00A' not found in ''` | same two |
| Passing | all four | `…delegates_to_existing_dispatcher`, `…does_not_infer_when_registry_is_absent` | same two |

CLI pre-fix in B (defect, matches INTEGRATION_REVIEW):

- `python3 -B scripts/forge_dev.py tasks --card 00B` → `Dispatch withheld: Choose a three-digit ID from 001 to 150` — **exit 2** (expected 0, roadmap batch display).
- `python3 -B scripts/forge_dev.py tasks` (unqualified) → dispatcher format `Approved base: 86967f4b9… / 14 Accepted · 3 Blocked · 3 In review · 130 Waiting` — exit 0, but the roadmap listing format (with `00A`) is gone.

Missing-registry baseline in A (before and after the fix — unchanged):

- `tasks` → roadmap listing, **exit 0** (39 batches, first row `00A`).
- `tasks --card 00B` → `Roadmap batch 00B — Plan 00: Release Integration and Repository Quality` … `does not establish an owner` — **exit 0**.
- `tasks --card 016` → `Unknown roadmap batch ID: 016` — **exit 2** (fail closed, no inference).
- `tasks --prompt 015` → `Unknown roadmap batch ID: 015` — **exit 2**.

## 6. The smallest diff and the coexistence regression

`routing.diff` (sha256 `c1b86a0ff3deb03acde7eb2053b97bb4912e070239c230702924712bc907c1ca`, 79 lines) touches exactly two files:

1. `scripts/forge_dev.py` — one line, using the existing `re` import, exactly the change proposed in INTEGRATION_REVIEW.md:

   ```diff
   -    if dispatcher.is_file():
   +    if dispatcher.is_file() and re.fullmatch(r"[0-9]{3}", card or prompt or ""):
   ```

   Three-digit IDs go to the existing numeric registry; roadmap batch IDs (`00A`/`00B`/…), the unqualified listing and missing-registry fallback stay on the roadmap path.

2. `scripts/test_forge_dev.py` — new coexistence regression `test_task_readiness_coexists_registries_and_dispatcher` (synthetic root with **both** registries present): unqualified listing stays roadmap-shaped and never calls the dispatcher; `00B` stays addressable without the dispatcher; `016` and `--prompt 015` route to the dispatcher; invalid `999` is handed to the registry and refused (exit 2); after removing the dispatcher, numeric requests fail closed (exit 2) while the listing still works.

Regression test as its own failing/passing pair: against original code → **FAILED** at `run.assert_not_called()` (`Called 1 times … dispatch.py` — the listing hijack); with the fix → **OK, exit 0**.

## 7. Post-fix verification — passing controls

All commands from the scenario root; `EXIT` is the command's own exit code.

| Check | Expected | Observed | Exit |
| --- | --- | --- | --- |
| B: four task tests | 4 pass | `Ran 4 tests … OK` | 0 |
| B: full `scripts.test_forge_dev` module | no regressions | `Ran 26 tests … OK` | 0 |
| B: `tasks --card 00B` | roadmap batch display | `Roadmap batch 00B — Plan 00: Release Integration and Repository Quality` + `does not establish an owner` | 0 |
| B: `tasks --card 016` | registry state | `016 Verify mass properties and units against analytic shapes — In review` | 0 |
| B: `tasks --prompt 015` | refusal | `Dispatch withheld: 015 is Blocked. Unaccepted inputs: none. Check the schedule.` | 2 |
| B: `tasks` (unqualified) | roadmap listing | `Current roadmap batches (planned scope only; assignment state is not inferred):` … `00A` … (39 rows) | 0 |
| B: `dispatch.py` (unqualified, coexistence) | dispatcher listing | `Approved base: 86967f4b9…` / `14 Accepted · 3 Blocked · 3 In review · 130 Waiting` / `Blocked: 007, 015, 020` | 0 |
| B: `tasks --card 999` (invalid ID) | registry refuses | `Dispatch withheld: Choose a three-digit ID from 001 to 150` | 2 |
| F: `git apply --check routing.diff` on pristine #50 | applies | `APPLY_CHECK=OK` | 0 |
| F: four tests + full module after apply | pass | `Ran 4 … OK`; `Ran 26 tests … OK` | 0 |
| F: missing registry (dispatcher hidden): `tasks --card 016` | fail closed | `Unknown roadmap batch ID: 016` | 2 |
| C (product plan, HOLD release): four tests / `00B` / `016` / `--prompt 015` | pass / 0 / 0 / 2 | `OK` / roadmap display / `Approved base: HOLD` + card line / `Dispatch withheld: 015 is Blocked…` | 0 / 0 / 0 / 2 |
| A-equivalent J (patched, **no** dispatcher): listing and `00B` vs unpatched A | byte-identical | `LISTING_IDENTICAL_TO_UNPATCHED`, `00B_OUTPUT_IDENTICAL_TO_UNPATCHED`; four tests `OK` | 0 |

**Rule-3 pairs:** passing control = every post-fix row above; deliberately failing case = §5 pre-fix table and the pre-fix regression-test failure. No stub, skip or unavailable dependency was counted as a pass.

## 8. Informational runs at the advanced heads (attribution withheld, see §2)

- `bd4ac0bed` + plan: pre-fix four tests → 2 failures (exit 1); with fix → `Ran 4 … OK` (exit 0).
- `9f66fe9a0` + plan: `git apply --check` → OK; pre-fix → 2 failures (exit 1); with fix → four tests OK, CLI `00B` exit 0, `--prompt 015` exit 2. Full module after adding `docs/history/imported_code/` (needed by the pre-existing `test_archived_bundle_analyzer_resolves_repository_relative_inputs`, whose expected files exist in the real tree at this head) → **`Ran 30 tests … OK`, exit 0**. In a minimal extract without those docs that one test fails identically with and without the patch (extract artifact, 3 failures pristine vs 1 patched — the other two being the routing defect).

## 9. Sources and licenses

All inputs are files of this repository (`Enigmaticzain/szm_forge`); the one-line fix is quoted from `agent_plans/75-day-plan/INTEGRATION_REVIEW.md` in the same repository, which records it as "Smallest tested change in a disposable copy". No root `LICENSE` file exists at the pinned heads. No third-party code, packages, datasets or models were introduced; dispatch/forge_dev use only the Python standard library. No status file, assignment row, release record or shared branch was modified.

## 10. Reproduction summary (one block)

```sh
# in extract B (§4), before the patch:
python3 -B -m unittest scripts.test_forge_dev.ForgeDevTests.test_task_readiness_reads_current_roadmap_batch_without_claiming_it \
  scripts.test_forge_dev.ForgeDevTests.test_task_listing_reports_planned_ids \
  scripts.test_forge_dev.ForgeDevTests.test_task_readiness_delegates_to_existing_dispatcher \
  scripts.test_forge_dev.ForgeDevTests.test_task_readiness_does_not_infer_when_registry_is_absent   # → FAILED (failures=2), exit 1
python3 -B scripts/forge_dev.py tasks --card 00B   # → exit 2, "Choose a three-digit ID from 001 to 150"

# apply the proposal, then:
git apply routing.diff
python3 -B -m unittest scripts.test_forge_dev      # → Ran 26 tests … OK, exit 0
python3 -B scripts/forge_dev.py tasks --card 00B   # → Roadmap batch 00B …, exit 0
python3 -B scripts/forge_dev.py tasks --card 016   # → 016 … — In review, exit 0
python3 -B scripts/forge_dev.py tasks --prompt 015 # → Dispatch withheld: 015 is Blocked …, exit 2
```

**Final: PASS** (narrow check, pinned head `e4df09db1`). Acceptance of the parent assignment belongs to an independent reviewer; recording it belongs to the owner.
