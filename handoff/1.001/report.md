# 1.001 · Check the architecture CLI against the single plan

**Owner:** Architecture owner · **Brief:** [agent_plans/sets/1/1.001.md](../../agent_plans/sets/1/1.001.md) · **Scope:** `handoff/1.001`
**Deliverables:** `handoff/1.001/routing.diff` (225 lines, 13 259 bytes, sha256 `0f1b17d380bcb5e08735279a780fdcad887dd5b5abd5573cb89dc9aa74a8ede3`) and this report.
**Status:** proposed diff validated on a disposable copy only. Nothing under `scripts/`, `agent_plans/`, `docs/` or `.github/` was modified in the repository; the branch contains only the two files in `handoff/1.001/`.

## 1. Inputs, revisions and head drift

| Role | Revision | Tree | Note |
| --- | --- | --- | --- |
| Pinned review head (#50) | `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d` | `20a0567242171fcff7d573cb7b77c81c6ddae6b7` | `git ls-remote origin refs/pull/50/head` |
| #50 live head at test time | `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d` | — | `gh api .../compare/e9a6a575...refs/pull/50/head` → `status: identical, ahead_by: 0, behind_by: 0, total_commits: 0` — **no drift** |
| Approved product (#48) | `86967f4b900bfefca1635a841a4810d6dd13e23f` | `a47ff477d175814a097c3e418a10571e999038ce` | comparison product |
| Earlier P01 pinned head | `e4df09db1e44cf8d3b82e22f50e53faf4570fec7` | `0ce1aa215254c2ce9f726746a8e218862712d83a` | head the [earlier P01 review](https://github.com/Enigmaticzain/szm_forge/blob/c915f6f61682f7e34b8810bcbffb35d114f50b39/agent_plans/75-day-plan/P01/report.md) tested |
| P01 evidence commit | `c915f6f61682f7e34b8810bcbffb35d114f50b39` | — | holds only `agent_plans/75-day-plan/P01/{report.md,routing.diff}`; `routing.diff` sha256 `c1b86a0ff3deb03acde7eb2053b97bb4912e070239c230702924712bc907c1ca`, 79 lines |
| Current default branch (plan checkout) | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | `46fbe5651561e8bd35a0bb8dd31aa632404b1d7b` | PR #53, merge of `01ec46730` + `ea23d807b`; supplies `scripts/plan.py` and `agent_plans/` |

### Drift `e4df09db1 → e9a6a575e` (the pinned head vs the head P01 tested)

8 commits, 174 paths changed, +1 447 / −760 (`git diff --stat e4df09db1 e9a6a575e`). Per commit:

| Commit | Message | Files | +/- |
| --- | --- | --- | --- |
| `c0539659f` | docs: organize repository navigation and current status | 27 | +817 / −252 |
| `393ae7a44` | fix: repair source aliases and imported-code verification | 10 | +71 / −27 |
| `41aecdd30` | test: validate repository navigation links safely | 2 | +7 / −1 |
| `bd4ac0bed` | fix: support Plan 04 summaries outside the repository | 1 | +5 / −1 |
| `58567d116` | refactor: organize repository paths and retained assets | 147 | +519 / −165 |
| `9f66fe9a0` | docs: refresh repository status and branch inventory | 2 | +143 / −443 |
| `4803ba57e` | docs: update final repository inventory snapshot | 2 | +55 / −43 |
| `e9a6a575e` | docs: record latest PR check results | 1 | +8 / −6 |

Changed paths by area: `new ui` 91, `docs` 33, `scripts` 16, `assets` 12, `external_projects` 6, `external` 4, `tests` 3, plus README.md, AGENTS.md, agent_plans/README.md, old_versions, root media scripts and `codes/README.md`. Only `scripts/forge_dev.py` (+8 / −1) and `scripts/test_forge_dev.py` (+44 / −2) touch the CLI.

**Relevance to 1.001 (checked, not assumed):** the task-routing code is unchanged by the drift. AST-extracted `roadmap_task_cards` (1 077 chars) and `task_readiness` (2 715 chars) are byte-identical between `e4df09db1` and `e9a6a575e`, and the four task tests (`test_task_readiness_delegates_to_existing_dispatcher`, `test_task_readiness_does_not_infer_when_registry_is_absent`, `test_task_readiness_reads_current_roadmap_batch_without_claiming_it`, `test_task_listing_reports_planned_ids`) are byte-identical. The drift added four unrelated tests (brace diagnostic, archived bundle analyzer, bundle integrator, markdown lambda capture) and two `CANONICAL_MARKDOWN` entries plus a regex fix. All measurements below are on the pinned `e9a6a575e`.

### Structural facts about the two checkouts

- `e9a6a575e` (#50) does **not** contain `scripts/plan.py`, `scripts/test_plan.py`, `agent_plans/record.json` or `agent_plans/sets/`; it keeps the dated roadmap `agent_plans/roadmap_2026-12-07/files/Plan_*.md` (39 `00A`-style cards) and the 66 legacy `agent_plans/Plan_*.md` files.
- `3d753bb17` (main) does **not** contain `agent_plans/roadmap_2026-12-07/`, `agent_plans/75-day-plan/` or any `.planning/` tree; its `scripts/forge_dev.py` is identical to #48's (`a738936c…`, 4 708 bytes, `doctor`/`check` only — no `tasks` subcommand).
- #50's `task_readiness` still has two stale branches: `agent_plans/75-day-plan/dispatch.py` (never present on #50 or main) and the dated-roadmap fallback (`agent_plans/roadmap_2026-12-07/files/Plan_*.md`, present on #50 but absent on main).
- On main, `agent_plans/` is the single plan only: `README.md` (rendered index), `record.json`, `sets/<n>/N.NNN.md`.

## 2. Comparison with the earlier P01 review

P01 (at `c915f6f61`) tested #50 at `e4df09db1` and found: with a checkout providing `agent_plans/75-day-plan/dispatch.py` (registry present), `forge_dev.py tasks` delegated everything to it, so `--card 00B` exited 2 (`Choose a three-digit ID from 001 to 150`) and the unqualified listing lost the roadmap shape; without the dispatcher, `00B` and the listing worked on the dated roadmap. P01's proposal was a one-line coexistence rule: route only three-digit IDs (`[0-9]{3}`) to `dispatch.py`, keep `00B` and the listing on the roadmap.

That is a **two-registry** policy (`75-day-plan/dispatch.py` plus `roadmap_2026-12-07`). It predates consolidation: on main `3d753bb17` neither registry exists, and the canonical surface is `scripts/plan.py` + `agent_plans/{README.md,record.json,sets}`. P01's diff still `git apply --check`s on #50 `e9a6a575e` (exit 0) because the functions it touches are unchanged, but it would route three-digit IDs to a file that no longer exists and preserve a fallback to a roadmap that is gone.

**Policy replaced here:** every `forge_dev.py tasks` invocation delegates to `scripts/plan.py` in the same checkout; there is no dated-roadmap fallback and no `dispatch.py` branch. `scripts/plan.py` itself decides what is a valid/current/future ID and prints its own `Plan withheld. …` refusal with exit 2, which `forge_dev.py` propagates unchanged. If `scripts/plan.py` is absent the command fails closed (exit 2) instead of falling back.

## 3. Inputs reused from P01's test cases

P01's test ideas kept, adapted to the single plan:

1. unqualified call is the delegated listing and never runs an unrelated registry (P01: listing stays roadmap-shaped; here: listing comes from `plan.py`, exit 0, byte-identical to `plan.py`);
2. a current numeric ID routes to the registry (P01: `016`→`dispatch.py`; here: `1.001`→`plan.py --prompt 1.001`, for both `--card` and `--prompt`);
3. invalid/refused IDs go to the registry and the refusal code is propagated (P01: `999`→exit 2; here: `00B`, `P01`, `007`, `2.001`, `1.025` → exit 2, and a mocked refusal `returncode=2` is propagated unchanged);
4. missing registry fails closed (P01: numeric request fails closed while listing still works; here, with the single plan as the only source, **everything** including the listing fails closed with exit 2 naming `scripts/plan.py`, and a planted dated roadmap `00A` is never printed);
5. roadmap-format IDs (`00B`) are not addressable (P01 kept them; consolidation removes them, per the brief "Remove the dated-roadmap fallback").

## 4. Proposed diff (`handoff/1.001/routing.diff`)

Base: #50 at `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d`. `git apply --check handoff/1.001/routing.diff` on pristine #50 files → exit 0. `git diff --check` → exit 0.

| File | Before blob | After blob | Change |
| --- | --- | --- | --- |
| `scripts/forge_dev.py` | `f17d3da` (42 154 B) | `409ce9b` (sha256 `daa400ea2904deafaa1b3104cb1a313ddb586fd4e549f37b7041992fddbcc074`) | removes `roadmap_task_cards` (23 lines) and the whole dispatch.py + dated-roadmap body of `task_readiness`; replaces it with a 15-line delegate; updates `tasks` parser help/arguments |
| `scripts/test_forge_dev.py` | `8434fb8` (15 150 B) | `8d2d926` (sha256 `ffbce9825142eeb6f0cff6f9095b4df48450373ce5805e60d3728f8d3a260524`) | replaces the four dated-roadmap/dispatcher task tests with four single-plan tests; all other 25 tests untouched |

The delegate:

```python
def task_readiness(root: Path = ROOT, card: str | None = None, prompt: str | None = None) -> int:
    """Delegate task listing and prompts to the single plan; fail closed without scripts/plan.py."""
    plan = root / "scripts" / "plan.py"
    if not plan.is_file():
        print("Plan withheld. scripts/plan.py is missing; use the current main control checkout "
              "for the single plan.", file=sys.stderr)
        return 2
    argv = [sys.executable, "-B", str(plan)]
    requested = card if card is not None else prompt
    if requested is not None:
        argv += ["--prompt", requested]
    try:
        result = subprocess.run(argv, cwd=root, text=True, capture_output=True)
    except OSError as exc:
        print(f"Cannot run the single plan: {exc}", file=sys.stderr)
        return 2
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode
```

Design notes:

- `plan.py` has one selection switch (`--prompt N.XXX`), so both `--card ID` and `--prompt ID` map to `plan.py --prompt ID`. The brief's rule ("Only the current dotted ID may produce an agent prompt") is satisfied; `--card` remains a CLI alias so the architecture owner's existing CLI surface is not broken. `plan.py --prompt` prints the header packet plus the brief, which is the agent prompt.
- stdout/stderr from `plan.py` are passed through unchanged, and its return code (0/2) is returned as-is, so refusal codes propagate.
- `plan.py`'s own `verify_checkout()` requires `origin/main` and that `agent_plans/` and `scripts/plan.py` match it; in the demonstration checkout that precondition holds, and if it does not, `plan.py`'s `Plan withheld. …` (exit 2) is propagated the same way.
- The existing architecture owner's work (`validate_repo`, markdown/link parsing, GitHub inventory, `doctor`, `check`, `inventory`, 25 other tests) is kept verbatim.

## 5. Environment and reproduction

Linux 6.1.158+ x86_64 · Python 3.11.2 · Git 2.39.5 · standard library only, no installs, no network beyond the repo's own refs.

Disposable worktrees (removed afterwards):

```sh
# A — #50 full tree (control for #50's own suite and CLI)
git worktree add --detach /tmp/szm-1.001/full50 e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d

# B — combined "plan checkout": main plan files + #50 scripts, sparse
git worktree add --detach --no-checkout /tmp/szm-1.001/final 3d753bb174c902f7de9cc3dc02c317d8dab2e944
git -C /tmp/szm-1.001/final sparse-checkout set scripts agent_plans docs
git -C /tmp/szm-1.001/final checkout HEAD
git archive e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d scripts docs/history/imported_code \
  | tar -x -C /tmp/szm-1.001/final
# precondition verified: agent_plans/ and scripts/plan.py byte-identical to origin/main
git -C /tmp/szm-1.001/final diff --quiet origin/main -- agent_plans scripts/plan.py   # exit 0

# C — missing-plan bait: patched forge_dev.py + a dated roadmap 00A file, no scripts/plan.py
mkdir -p /tmp/szm-1.001/missingplan/scripts \
         /tmp/szm-1.001/missingplan/agent_plans/roadmap_2026-12-07/files
cp /tmp/szm-1.001/final/scripts/forge_dev.py /tmp/szm-1.001/missingplan/scripts/
printf '# Plan 00 — Release Integration and Repository Quality\n\n- **00A:** Dated roadmap fallback bait.\n' \
  > /tmp/szm-1.001/missingplan/agent_plans/roadmap_2026-12-07/files/Plan_00_Release.md

# apply / test / CLI in B
cd /tmp/szm-1.001/final
git apply --check /tmp/szm-1.001/routing.diff && git apply /tmp/szm-1.001/routing.diff
python3 -B -m unittest scripts.test_forge_dev
python3 -B -m unittest scripts.test_plan
python3 -B scripts/forge_dev.py tasks
python3 -B scripts/forge_dev.py tasks --card 1.001
python3 -B scripts/forge_dev.py tasks --prompt 1.001
python3 -B scripts/forge_dev.py tasks --card 00B
python3 -B scripts/forge_dev.py tasks --prompt P01
python3 -B scripts/forge_dev.py tasks --prompt 007
python3 -B scripts/forge_dev.py tasks --prompt 2.001
python3 -B scripts/forge_dev.py tasks --prompt 1.025
```

File hashes in B after apply: `forge_dev.py` `daa400ea2904deafaa1b3104cb1a313ddb586fd4e549f37b7041992fddbcc074`, `test_forge_dev.py` `ffbce9825142eeb6f0cff6f9095b4df48450373ce5805e60d3728f8d3a260524`, `plan.py` `d8632aa3c0c5a45847fa5f15ecb7abe723247a6786235f35fa2ff42acabcc78d` (= `git show main:scripts/plan.py`).

## 6. Red and green test output

### 6.1 Green control — #50 alone (`e9a6a575e`, full tree)

```
$ python3 -B -m unittest scripts.test_forge_dev
Ran 29 tests in 0.172s
OK                                    # exit 0
$ python3 -B scripts/forge_dev.py validate
Repository validation: 23 canonical Markdown files, 227 relative links, 12 JSON configs, 23 pinned GitHub Action references.
Repository policy checks passed (no network, install, or Git mutation).   # exit 0
```

#50's own suite is green because its dated-roadmap files are present there.

### 6.2 Red — combined plan checkout, pre-patch (`forge_dev.py` `8ff5f793…`, tests `1c1f9d5c…`)

```
$ python3 -B -m unittest scripts.test_forge_dev
FAIL: test_task_listing_reports_planned_ids
  AssertionError: '00A' not found in 'Current roadmap batches (planned scope only; assignment state is not inferred):\n  No batch IDs found in the current roadmap files.\n…'
FAIL: test_task_readiness_reads_current_roadmap_batch_without_claiming_it
  self.assertEqual(forge_dev.task_readiness(forge_dev.ROOT, card="00B"), 0)
  AssertionError: 2 != 0
Ran 29 tests in 0.145s
FAILED (failures=2)                   # exit 1
```

This is the reproduced defect on the consolidated layout: the two dated-roadmap tests rely on files that only exist on #50, and the CLI cannot produce a prompt for a current dotted ID (see §7 pre-fix row).

### 6.3 Red — the four new tests against the unpatched `e9a6a575e` `forge_dev.py`

```
$ python3 -B -m unittest scripts.test_forge_dev      # new tests (ffbce982…) + old forge_dev (8ff5f793…)
ERROR: test_task_readiness_delegates_to_single_plan            AttributeError: 'NoneType' object has no attribute 'args'
ERROR: test_task_readiness_propagates_single_plan_refusals (requested='00B'|'P01'|'007'|'2.001')   (same)
FAIL: test_task_listing_and_prompt_come_from_the_single_plan  AssertionError: 'Set 1 · 24 remaining' not found in 'Current roadmap batches…'
FAIL: test_task_readiness_fails_closed_without_the_single_plan (requested=None)   AssertionError: 0 != 2
FAIL: … (requested='00B')   AssertionError: 'scripts/plan.py' not found in 'Unknown roadmap batch ID: 00B…'
FAIL: … (requested='1.001')   AssertionError: 'scripts/plan.py' not found in 'Unknown roadmap batch ID: 1.001…'
Ran 29 tests in 0.148s
FAILED (failures=4, errors=5)         # exit 1  — 9 failing items across the 4 new tests
```

### 6.4 Green — combined plan checkout, post-patch

```
$ python3 -B -m unittest scripts.test_forge_dev
Ran 29 tests in 0.178s
OK                                    # exit 0
$ python3 -B -m unittest scripts.test_plan
Ran 9 tests in 0.665s
OK                                    # exit 0
$ python3 -B -m unittest scripts.test_forge_dev scripts.test_plan
Ran 38 tests in 0.863s
OK                                    # exit 0
```

Minimal checkout `validate` is **not** clean and not affected by the diff: `python3 -B scripts/forge_dev.py validate` exits 1 with 17 issues both before and after the patch (identical output; missing unrelated canonical docs because worktree B is sparse). On the full #50 tree validate passes (§6.1).

## 7. CLI demonstration matrix

Combined plan checkout B (`agent_plans/` + `scripts/plan.py` from main `3d753bb17`, `scripts/` from #50 `e9a6a575e`). `plan.py` direct output is shown for comparison.

| Case | Command | Expected | Pre-patch measured | Post-patch measured (stdout / stderr) | Exit (post) |
| --- | --- | --- | --- | --- | --- |
| Default list | `forge_dev.py tasks` | single-plan listing (24 jobs, Set 1) | roadmap header + `No batch IDs found in the current roadmap files.` (exit 0 — wrong source) | 25 lines, 1 488 bytes, sha256 `47c2dcdd32eea755…`, first line `Set 1 · 24 remaining · product 86967f4b900bfefca1635a841a4810d6dd13e23f`; **byte-identical to `python3 -B scripts/plan.py`** | 0 |
| Current dotted ID, prompt | `forge_dev.py tasks --prompt 1.001` | agent prompt | `Unknown roadmap batch ID: 1.001` (exit 2 — defect) | 33 lines, 3 116 bytes, sha256 `658380dee314fa5a…`, first line `Work only on SZM Forge 1.001 in set 1. No other set may run concurrently.`; **byte-identical to `python3 -B scripts/plan.py --prompt 1.001`** | 0 |
| Current dotted ID, card | `forge_dev.py tasks --card 1.001` | agent prompt (alias) | `Unknown roadmap batch ID: 1.001` (exit 2) | identical bytes to `--prompt 1.001` (sha256 `658380dee314fa5a…`), stderr empty | 0 |
| Earlier-format ID `00B` (card) | `forge_dev.py tasks --card 00B` | refusal, no prompt | `Unknown roadmap batch ID: 00B` (exit 2) | 0 B stdout · stderr `Plan withheld. Choose a dotted ID listed in the single plan, for example 1.001` | 2 |
| Earlier-format ID `00B` (prompt) | `forge_dev.py tasks --prompt 00B` | refusal | `Unknown roadmap batch ID: 00B` (exit 2) | 0 B stdout · same `Plan withheld. Choose a dotted ID…` | 2 |
| Earlier-format ID `P01` | `forge_dev.py tasks --prompt P01` | refusal | `Unknown roadmap batch ID: P01` (exit 2) | 0 B stdout · `Plan withheld. Choose a dotted ID listed in the single plan, for example 1.001` | 2 |
| Earlier-format ID `007` | `forge_dev.py tasks --prompt 007` | refusal | `Unknown roadmap batch ID: 007` (exit 2) | 0 B stdout · `Plan withheld. Choose a dotted ID listed in the single plan, for example 1.001` | 2 |
| Future ID (locked set 2) | `forge_dev.py tasks --prompt 2.001` (also `--card 2.001`) | refusal, locked | `Unknown roadmap batch ID: 2.001` (exit 2 — wrong reason) | 0 B stdout · stderr `Plan withheld. 2.001 locked. Only set 1 can run.` | 2 |
| Nonexistent current-set ID | `forge_dev.py tasks --prompt 1.025` | refusal | `Unknown roadmap batch ID: 1.025` (exit 2) | 0 B stdout · `Plan withheld. Choose a dotted ID listed in the single plan, for example 1.001` | 2 |
| Missing plan (no `scripts/plan.py`, dated roadmap bait `00A` present in C) | `forge_dev.py tasks` / `--card 1.001` / `--prompt 00B` | fail closed, no fallback | (patched code in C) | 0 B stdout · stderr `Plan withheld. scripts/plan.py is missing; use the current main control checkout for the single plan.`; never prints `00A` | 2 |

**Only `1.001` produced an agent prompt.** All earlier-format IDs, the future ID and the missing-plan case produced no stdout and propagated `plan.py`'s own exit 2. The refusal codes are `plan.py`'s (`2`), returned unchanged by `forge_dev.py`; the unit test `test_task_readiness_propagates_single_plan_refusals` also verifies a mocked `returncode=2` is returned unchanged.

Bare #50 (`e9a6a575e`) CLI, for the record: `tasks` prints 44 lines of dated-roadmap cards (`00A…`), `--card 00B` exits 0 with `Roadmap batch 00B — Plan 00: …`, `--prompt 00B` exits 0 printing a roadmap prompt, `--card 1.001` and `--prompt 1.001` exit 2 `Unknown roadmap batch ID: 1.001`.

## 8. Meaningful failure on the receiving checkout

Running main's `scripts/plan.py` (`d8632aa3…`) inside a full #50 tree at `e9a6a575e` is refused before any delegation happens:

```
$ python3 -B scripts/plan.py --prompt 1.001        # in a full e9a6a575e checkout with main's plan.py
Plan withheld. Retired planning entry found: .planning/ROADMAP.md    # exit 2
```

#50 still carries retired planning entries that `plan.py:load()` explicitly rejects: `.planning/ROADMAP.md`, `.planning/phases/01-visualization/01-01-PLAN.md`, `02-01-PLAN.md`, `03-01-PLAN.md`, `docs/Phase6/INTEGRATION_ROADMAP_PHASE6.md`, `docs/reports/INTEGRATION_ROADMAP_PHASE6.md`, `docs/reports/PHASE3_ROADMAP.md`, `docs/reports/PHASE4_ROADMAP.md` (glob `docs/reports/*_ROADMAP*.md`), `.kiro/specs/expanded-shape-library/tasks.md`; plus the dated `agent_plans/roadmap_2026-12-07/` and 66 `Plan_*.md` files. In that same combined full tree, `scripts/test_plan.py` fails 9/9 at `setUp` with `ValueError: Retired planning entry found: .planning/ROADMAP.md`, and `forge_dev.py tasks --prompt 1.001` returns 2 through the new delegation (correct propagation, but the plan itself refuses).

This is a migration/integration condition of #50 (adjacent to 1.004), not a defect in this diff: the delegation correctly surfaces `plan.py`'s refusal instead of masking it with a dated fallback. #50 cannot be adopted as the plan checkout until those retired entries are removed or explicitly ruled on; the proposed diff assumes the receiving plan checkout (`agent_plans/` + `scripts/plan.py`) is the consolidated main layout.

## 9. Unavailable checks and limits

- `scripts/forge_dev.py validate` could not be shown clean on the combined sparse checkout (17 pre-existing issues from files the sparse checkout omitted; output byte-identical pre/post). It is clean on #50 alone (exit 0, §6.1) and is unaffected by this diff.
- No GitHub Actions rerun was triggered for the proposed diff; `gh pr checks 50` on `e9a6a575e` shows the existing `tooling` job as `success` (context only, does not cover this diff). `gh api .../commits/e9a6a575.../check-runs` reports 11 runs: 10 `success`, 1 `skipped` (`Publish tag release`).
- Full tree #50 + main plan artifacts cannot pass `plan.py` (retired entries, §8); testing the full combination is left to the integrator.
- Native/UI/desktop builds were not run: the diff touches only Python developer tooling and its unit tests; `python3 -B -m unittest scripts.test_forge_dev scripts.test_plan` (38 tests) and the CLI matrix cover it.
- `#48` product behavior was not re-run; it is identical in `scripts/forge_dev.py` and `scripts/test_forge_dev.py` to main (`a738936c…`, `e6fa9f89…`) and has no `tasks` subcommand, so this diff targets #50's CLI surface as briefed.
- The plan-checkout prerequisite of `plan.py` (`origin/main` present and `agent_plans/` + `scripts/plan.py` equal to it) must hold for the delegated prompt to print; otherwise the command propagates `plan.py`'s stale-plan refusal (exit 2). Verified in B: `git diff --quiet origin/main -- agent_plans scripts/plan.py` → 0.

## 10. Conclusion and next owner

The proposed `handoff/1.001/routing.diff` makes `scripts/forge_dev.py tasks` a thin delegate to the single plan at `scripts/plan.py`: default listing and current dotted-ID prompts match `plan.py` byte-for-byte, earlier-format (`00B`, `P01`, `007`), future (`2.001`) and invalid (`1.025`) IDs are refused with propagated exit 2 and no prompt, a missing `plan.py` fails closed with no dated-roadmap fallback, and the existing architecture owner's validation/inventory work and 25 other tests are untouched (29/29 green, red/green pairs in §6). It replaces P01's two-registry coexistence routing (`c1b86a0f…`) on the consolidated layout and is attributed only to the tested head `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d` (no drift from the pinned head at test time). Integration also needs the retired-plan cleanup from §8 before #50 can host `scripts/plan.py`. Acceptance and recording belong to the independent reviewer and the release owner; this diff was not applied to any shared branch.
