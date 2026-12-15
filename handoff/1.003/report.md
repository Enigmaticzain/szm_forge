# SZM Forge 1.003 · Verification Report: `scripts/agent_handoff.py` in Clean and Dirty Worktrees

- **Job ID:** `1.003` (Set 1 · Origin `P03`)
- **Owner:** Developer tooling tester
- **Declared scope:** `handoff/1.003` (`handoff/1.003/handoff.py`, `handoff/1.003/report.md`)
- **Control plan checkout (`origin/main`):** `3d753bb174c902f7de9cc3dc02c317d8dab2e944` (tree `46fbe5651561e8bd35a0bb8dd31aa632404b1d7b`)
- **Working branch:** `arena/ed5ec2e2-szm-forge` (branched from `3d753bb174c902f7de9cc3dc02c317d8dab2e944`)
- **Verification date (UTC):** `2026-12-15`
- **Host environment:** Linux `x86_64` (`6.1.158+`), Python `3.11.2`, Git `2.39.5`

---

## 1. Review Input & Drift Report

| Input | Pinned SHA (brief `1.003.md`) | Live Remote Head SHA (queried `2026-12-15`) | Drift | Tree SHA | `scripts/agent_handoff.py` Blob SHA | Size (`bytes` / `lines`) | SHA-256 (`scripts/agent_handoff.py`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **PR #50** (`arena/b8e94723-szm-forge`, review input) | `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d` | `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d` | **0 commits** (exact match) | `20a0567242171fcff7d573cb7b77c81c6ddae6b7` | `22d23da4bb1e2daa6e382e9598ad3b9027d60ec8` | `2,660 B` / `65 lines` | `0d795dadb47bc7370e53312c26a44e12412eba0d41eef56faafb0996c0f65e08` |
| **PR #48** (`fix/sketch-profile-closure-2026-12-13`, comparison product) | `86967f4b900bfefca1635a841a4810d6dd13e23f` | `86967f4b900bfefca1635a841a4810d6dd13e23f` | **0 commits** (exact match) | `a47ff477d175814a097c3e418a10571e999038ce` | `ce34dcfe8417a4a841632c114a760dae5c8b787d` | `1,876 B` / `55 lines` | `d05d6edb1c1c83b570d096a0951e56bb7f205fb16981ed845a23e68145be83ee` |
| **`origin/main`** (control) | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | **0 commits** (exact match) | `46fbe5651561e8bd35a0bb8dd31aa632404b1d7b` | `ce34dcfe8417a4a841632c114a760dae5c8b787d` | `1,876 B` / `55 lines` | `d05d6edb1c1c83b570d096a0951e56bb7f205fb16981ed845a23e68145be83ee` |

**Notable base-branch context:**
- Neither PR #50 nor PR #48 drifted from its pinned SHA (`0` changed paths between pinned and live heads).
- `scripts/agent_handoff.py` on `origin/main` (`3d753bb17`) is byte-identical to PR #48 (`86967f4b9`, blob `ce34dcfe8`).
- PR #50 (`e9a6a575e`) was authored against an earlier `main` (`01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`), before PR #53 (`3d753bb17`) consolidated the execution plan into `agent_plans/README.md` with dotted job IDs (`N.XXX`). Consequently, PR #50's static template line `- Roadmap plan and stable batch ID: [fill in]` now references retired roadmap terminology.
- Between PR #48 (`ce34dcfe8`) and PR #50 (`22d23da4b`), **only the static Markdown string literal changed** (`+21 / -11` lines inside `print("""...""")`, introduced in commit `e512205bee1c96bfaa46d0d48159c733dbb542a8`). **Zero lines of executable Python or Git inspection logic changed.**

---

## 2. Executive Summary & Recommendation

**Verdict (tied to `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d`):** **Do not certify** `scripts/agent_handoff.py` on PR #50 as satisfying dynamic reporting of base, target, changed paths with spaces, absent upstream, and unresolved checks.

- **Harness exit code:** `1` (reproducible discrepancies confirmed; nonzero exit propagated per `docs/engineering/VALIDATION_FRAMEWORK.md`).
- **PR #50 (`e9a6a575e`) result:** **11 PASS, 12 FAIL, 0 UNAVAILABLE** across 23 scripted checks (+ 2 environment-level UNAVAILABLE checks).
- **PR #48 (`86967f4b9`) result:** **8 PASS, 15 FAIL, 0 UNAVAILABLE** across the same 23 checks (+ 2 environment-level UNAVAILABLE checks).
- **Delta PR #50 vs PR #48:** PR #50 closes 3 static-template gaps (`A01` base prompt, `A03` target prompt, `A10` separate `Failed` and `Skipped / blocked / not run` template bullets). All 12 remaining functional, path-reporting, upstream-detection, error-handling, plan-alignment, and test-coverage discrepancies remain present on **both** PR #50 (`e9a6a575e`) and PR #48 (`86967f4b9`).

---

## 3. Exact Inputs & Reproduction Commands

All verification experiments ran in isolated throwaway repositories and linked `git worktree add` trees inside `tempfile.TemporaryDirectory()` with `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null`, and pinned commit timestamps (`2026-12-15T00:00:00Z`) yielding deterministic fixture commit SHAs (`base_sha = 0a313695e4894c65a16aeeb0d8537afe1629789e`, `ahead_sha = 45abddafc8f1...`). The host checkout `/home/user/szm_forge` was never mutated by any experiment (`git status --short` clean except for `handoff/1.003/`).

| Step | Command | Exit Code | Measured Output Summary |
| --- | --- | ---: | --- |
| 1. Fetch plan & pinned PR heads | `git fetch origin main && git fetch origin refs/pull/50/head:refs/remotes/origin/pr-50 refs/pull/48/head:refs/remotes/origin/pr-48` | `0` | `origin/main = 3d753bb17`, `pr-50 = e9a6a575e`, `pr-48 = 86967f4b9` |
| 2. Plan gate check | `python3 -B scripts/plan.py --prompt 1.003` | `0` | Issued Set 1 job `1.003`, product `86967f4b900bfefca1635a841a4810d6dd13e23f` |
| 3. Read-only diagnostics | `python3 scripts/forge_dev.py doctor` | `0` | `git`, `g++`, `node`, `npm` available; `cmake`, `ctest`, `code-review-graph`, `ccx`, `ngspice` not found |
| 4. Live PR drift inspection | `gh pr view 50 --json headRefOid,statusCheckRollup` & `gh pr view 48 --json headRefOid` | `0` | PR #50 head `e9a6a575e` (0 drift; 10 `SUCCESS`, 1 `SKIPPED` `Publish tag release`); PR #48 head `86967f4b9` (0 drift) |
| 5. Syntax check harness | `python3 -B -m py_compile handoff/1.003/handoff.py` | `0` | Clean compilation (`0 B` stdout/stderr) |
| 6. Run full reproducible harness | `python3 -B handoff/1.003/handoff.py` | `1` | PR #50: `PASS=11 FAIL=12 UNAVAILABLE=0`; PR #48: `PASS=8 FAIL=15 UNAVAILABLE=0` (~`3.3 s` wall time) |
| 7. Optional JSON export | `python3 -B handoff/1.003/handoff.py --json /tmp/szm_1003_final.json` | `1` | Deterministic across repeated runs (`same_statuses=True`, `same_expected=True`) |
| 8. Harness negative controls | `python3 -B handoff/1.003/handoff.py --rev 0000000000000000000000000000000000000000` & `--script /tmp/does_not_exist_1003.py` | `2` / `2` | Clean stderr diagnostics and exit code `2` |
| 9. Rerun on a future PR head (if PR #50 moves) | `python3 -B handoff/1.003/handoff.py --rev <NEW_SHA> --rev 86967f4b900bfefca1635a841a4810d6dd13e23f` | `0` or `1` | Directly exercises any updated commit SHA |

---

## 4. Expected vs. Measured Results (All 23 Checks + 2 Unavailable Checks)

### 4.1 Side-by-Side Comparison: PR #50 (`e9a6a575e`) vs. PR #48 (`86967f4b9`)

| ID | Cat. | Check | Expected | PR #50 (`e9a6a575e`) Measured & Exit | PR #48 (`86967f4b9`) Measured & Exit |
| --- | --- | --- | --- | --- | --- |
| **C01** | control | Clean linked worktree baseline (`wt_clean_upstream`) | `exit 0`, `stderr 0 B`, `Task`, `Branch`, exact `HEAD` SHA, `(clean)` | **PASS** · `exit 0`, `44.13 ms`, `1,523 B` (`39 lines`), `stderr 0 B` | **PASS** · `exit 0`, `45.42 ms`, `739 B` (`29 lines`), `stderr 0 B` |
| **C02** | control | Read-only & zero env-secret leakage (`SZM_TEST_SECRET_TOKEN`) | `exit 0`, `0` fs diffs, `0` env sentinel matches | **PASS** · `exit 0`, `39.19 ms`, `0` fs diffs, `0` matches | **PASS** · `exit 0`, `41.69 ms`, `0` fs diffs, `0` matches |
| **C03** | control | Absent upstream non-crash (3 variants: `--no-track`, detached, dangling) | `3/3 exit 0`, `0 B` stderr, exact `HEAD` SHA | **PASS** · `3/3` (`[0, 0, 0]`), `116.83 ms` total | **PASS** · `3/3` (`[0, 0, 0]`), `130.66 ms` total |
| **C04** | control | Dirty spaced paths (unstaged ` M`, staged `M `, renamed `R `, untracked `??`, non-ASCII `\303\251`, single-file leading space, `0` file-body leaks) | `exit 0`, `5/5` lines matched, single-file leading space intact, `0` body leaks | **PASS** · `exit 0`, `5/5` matched, leading space `True`, `0` leaks, `74.02 ms` | **PASS** · `exit 0`, `5/5` matched, leading space `True`, `0` leaks, `98.15 ms` |
| **C05** | control | **Meaningful failure:** non-Git dir (`GIT_CEILING_DIRECTORIES`) | `exit 1`, `stdout 0 B`, clear Git error on stderr | **PASS** · `exit 1`, `32.20 ms`, `stdout 0 B`, exact stderr match | **PASS** · `exit 1`, `36.09 ms`, `stdout 0 B`, exact stderr match |
| **C06** | control | **Meaningful failure:** missing required `--task` | `exit 2`, `stdout 0 B`, stderr requires `--task` | **PASS** · `exit 2`, `29.93 ms`, `stdout 0 B`, argparse error | **PASS** · `exit 2`, `43.37 ms`, `stdout 0 B`, argparse error |
| **C07** | control | Task newline injection (`1.003\nHEAD: 0000...`) | `exit 0`, JSON-escaped single `Task:` line, `1` real `HEAD:` line | **PASS** · `exit 0`, `35.91 ms`, `1` real `HEAD:` line | **PASS** · `exit 0`, `48.30 ms`, `1` real `HEAD:` line |
| **A01** | contract | Base SHA template field present | `>= 1` base SHA prompt in stdout | **PASS** · `1` matching field (`- Approved base SHA: [...]`) | **FAIL** · `0` matching fields in `29 lines` |
| **A02** | contract | Actual base SHA reported dynamically or `--base` accepted | `0a313695e489...` reported (distinct from `HEAD` `45abddafc8f1...`) or `--base` `exit 0` | **FAIL** · default `exit 0` (`base` absent); `--base` `exit 2`, `63.91 ms` | **FAIL** · default `exit 0` (`base` absent); `--base` `exit 2`, `100.18 ms` |
| **A03** | contract | Target branch template field present | `>= 1` target field in stdout | **PASS** · `2` `'target'` occurrences (`- Approved target branch: [...]`) | **FAIL** · `0` `'target'` occurrences in `29 lines` |
| **A04** | contract | Configured upstream/target (`origin/main`) reported or `--target` accepted | `'origin/main'` in stdout or `--target` `exit 0` | **FAIL** · default `'origin/main'` absent; `--target` `exit 2`, `29.66 ms` | **FAIL** · default `'origin/main'` absent; `--target` `exit 2`, `42.83 ms` |
| **A05** | contract | Absent upstream explicitly reported & distinguished from configured upstream | `> 0` differing lines (excl. `Branch:`) + absent marker | **FAIL** · `0` differing lines (`no-track` & `dangling`); marker `False` | **FAIL** · `0` differing lines (`no-track` & `dangling`); marker `False` |
| **A06** | contract | Detached HEAD labeled as detached | explicit detached-HEAD indicator | **FAIL** · prints `Branch: "HEAD"`, `0` `'detached'` matches, `37.26 ms` | **FAIL** · prints `Branch: "HEAD"`, `0` `'detached'` matches, `40.35 ms` |
| **A07** | contract | Nested untracked file inside new untracked spaced directory listed | `nested file with spaces.txt` listed | **FAIL** · `False`; collapsed to `?? "untracked dir with spaces/"` | **FAIL** · `False`; collapsed to `?? "untracked dir with spaces/"` |
| **A08** | contract | Clean worktree ahead of base reports committed spaced path | `new ui/committed spaced file.txt` reported | **FAIL** · `False`; prints only `(clean)`, `34.78 ms` | **FAIL** · `False`; prints only `(clean)`, `55.46 ms` |
| **A09** | contract | Subdirectory invocation (`cwd="new ui"`) emits canonical repo-root paths | `"new ui/app config.json"`, `0` `"../"` prefixes | **FAIL** · emits `"app config.json"` & `"../dir with spaces/..."`, `36.96 ms` | **FAIL** · emits `"app config.json"` & `"../dir with spaces/..."`, `45.26 ms` |
| **A10** | contract | Distinct `Failed` & `Skipped / blocked / not run` template bullets | both bullets present | **PASS** · both `Failed:` and `Skipped / blocked / not run:` present | **FAIL** · single undifferentiated `Tests run` bullet only |
| **A11** | contract | Dynamic unresolved checks (dirty-tree warning or `--unresolved` flag) | dirty warning in body or `--unresolved` `exit 0` | **FAIL** · clean vs dirty body diff `0 B`; `--unresolved` `exit 2`, `30.52 ms` | **FAIL** · clean vs dirty body diff `0 B`; `--unresolved` `exit 2`, `35.04 ms` |
| **A12** | contract | Blank `--task ""` / `"   "` rejected | nonzero exit code for both | **FAIL** · empty `exit 0`, whitespace `exit 0`, `76.21 ms` | **FAIL** · empty `exit 0`, whitespace `exit 0`, `91.63 ms` |
| **A13** | contract | Unborn HEAD (`git init`, 0 commits) distinguished from non-Git dir | unborn-HEAD message, not `"run inside a Git repository"` | **FAIL** · `exit 1`, `33.65 ms`, misleading `"run inside a Git repository."` | **FAIL** · `exit 1`, `34.33 ms`, misleading `"run inside a Git repository."` |
| **A14** | contract | Template aligns with single-plan job IDs (`N.XXX`) | single-plan job ID present; retired batch label absent | **FAIL** · retired `Roadmap plan and stable batch ID` present | **FAIL** · no plan/job ID field present |
| **R01** | real-checkout | Isolated sparse-index checkout of actual pinned commit (clean + dirty `"new ui/"`) | clean `HEAD=<pinned>` + `(clean)`; dirty reports both `"new ui/"` files | **PASS** · clean `exit 0` (`119.26 ms`, `1,508 B`); dirty `exit 0` (`132.92 ms`); total `405.08 ms` | **PASS** · clean `exit 0` (`133.33 ms`, `724 B`); dirty `exit 0` (`135.35 ms`); total `453.89 ms` |
| **R02** | real-checkout | Automated unittest / CI coverage of `scripts/agent_handoff.py` | unittest passes AND `>= 1` test or CI job step runs `agent_handoff.py` | **FAIL** · `29` tests pass (`exit 0`, `310.20 ms`), `0` refs in `test_forge_dev.py`, `2` workflow path-filter refs, `0` job-step executions | **FAIL** · `8` tests pass (`exit 0`, `135.42 ms`), `0` refs in `test_forge_dev.py`, `0` workflow refs |

### 4.2 Passing Controls & Meaningful Failures Summary

- **Passing controls (`C01`–`C04`, `C07`, `R01`):**
  - Clean linked worktree metadata, read-only execution (`0` filesystem mutations), zero leakage of environment secret sentinel (`TOPSECRET_ENV_1003_DO_NOT_LEAK`) and dirty file-body sentinel (`TOPSECRET_FILE_BODY_1003_DO_NOT_LEAK`), JSON escaping of newline-injection payloads in `--task`, non-crash (`exit 0`) across all three absent-upstream states, accurate quoting and column-1 leading-space preservation for modified/staged/renamed/tracked-dir-untracked/non-ASCII paths with spaces, and clean/dirty execution inside real isolated sparse-index checkouts of `e9a6a575e` and `86967f4b9`.
- **Meaningful failures (`C05`, `C06`, harness negative controls, and `A02`/`A04`–`A09`/`A11`–`A14`/`R02`):**
  - Negative controls `C05` (non-Git directory -> `exit 1`, `0 B` stdout) and `C06` (missing `--task` -> `exit 2`, `0 B` stdout) fail cleanly as designed.
  - Contract assertions `A02`, `A04`, `A05`, `A06`, `A07`, `A08`, `A09`, `A11`, `A12`, `A13`, `A14`, and `R02` reproduce concrete discrepancies on PR #50 (`e9a6a575e`), causing the harness itself to exit `1`.

---

## 5. Detailed Discrepancy Register (PR #50 `e9a6a575e`)

1. **Base SHA is static-only (`A02`, severity: high):** `scripts/agent_handoff.py` prints `- Approved base SHA: [full SHA; do not infer from a stale local ref]` without querying `merge-base HEAD @{upstream}` or accepting `--base`. Passing `--base <sha>` exits `2` (`unrecognized arguments`). While avoiding silent inference from stale local refs is a defensible policy, reporting neither an explicit `--base` input nor the local upstream merge-base leaves base reporting entirely manual.
2. **Target / upstream ref is static-only (`A04`, severity: high):** Even when a branch tracks `origin/main` (`git rev-parse --abbrev-ref --symbolic-full-name @{upstream}` -> `origin/main`), `scripts/agent_handoff.py` ignores `@{upstream}` and prints `- Approved target branch: [fill in]`. Passing `--target` exits `2`.
3. **Absent upstream is indistinguishable from configured upstream (`A05`, severity: high):** Although absent upstream does not crash (`C03`, `3/3 exit 0`), normalized stdout (excluding `Branch:`) differs by **`0 lines` (`0 bytes`)** between a tracked branch (`origin/main`), a `--no-track` local branch, and a dangling upstream config whose remote-tracking ref was deleted. A handoff reader cannot tell whether upstream is configured or absent.
4. **Detached HEAD masquerades as `Branch: "HEAD"` (`A06`, severity: medium):** Checking out a pinned commit in a separate worktree (`git worktree add --detach`, the exact workflow mandated by `agent_plans/README.md`) prints `Branch: "HEAD"` with zero detached-HEAD indication.
5. **Changed paths with spaces have three reporting blind spots (`A07`, `A08`, `A09`, severity: high):**
   - `--untracked-files=normal` collapses newly created untracked directories with spaces (`untracked dir with spaces/nested file with spaces.txt` -> `?? "untracked dir with spaces/"`), hiding individual changed files.
   - Clean worktrees with committed changes ahead of base (`new ui/committed spaced file.txt`) print only `(clean)` because `git diff --name-status <base>...HEAD` is never queried.
   - Running from a subdirectory (e.g., `cwd = "new ui"`) inherits Git's default `status.relativePaths=true`, printing `"app config.json"` and `"../dir with spaces/staged doc.md"` instead of canonical repo-root-relative paths.
6. **Unresolved checks are static boilerplate only (`A11`, severity: high):** PR #50 adds static `Failed:` and `Skipped / blocked / not run:` lines (`A10`), but clean and dirty worktrees emit byte-identical `## Tests and workflow evidence` sections (`0 B` difference). A dirty worktree never warns that checks recorded for `HEAD` do not cover uncommitted edits, and `--unresolved` exits `2`.
7. **CLI / unborn-HEAD edge cases (`A12`, `A13`, severity: low):** `--task ""` and `--task "   "` exit `0` silently; a fresh `git init` repository with zero commits fails with `exit 1` and the misleading message `"Cannot inspect Git worktree; run inside a Git repository."`
8. **Stale roadmap terminology & missing index entry (`A14`, severity: medium):** PR #50's template prompts for `- Roadmap plan and stable batch ID: [fill in]` (retired `roadmap_2026-12-07` terminology superseded by `3d753bb17` single-plan `N.XXX` job IDs). Additionally, PR #50's `scripts/README.md` omits `agent_handoff.py` from its script inventory table.
9. **Zero automated test or CI execution coverage (`R02`, severity: medium):** PR #50's `.github/workflows/developer-tooling.yml` lists `'scripts/agent_handoff.py'` in both `push.paths` and `pull_request.paths` (`2` path-filter references), yet `scripts/test_forge_dev.py` (`29` passing tests) and all workflow `jobs:` steps have `0` references to `agent_handoff.py`.

---

## 6. Unavailable Checks & Limitations

| ID | Unavailable Check | Reason / Limitation |
| --- | --- | --- |
| **U01** | Live remote GitHub Actions execution / rerun on PR #50 or PR #48 | Read-only offline local verification cannot trigger or re-run hosted workflows. Existing recorded check rollup on PR #50 (`e9a6a575e`) shows 10 `SUCCESS` and 1 `SKIPPED` (`Publish tag release`), but as proven in `R02`, none of those hosted jobs execute `scripts/agent_handoff.py`. |
| **U02** | Non-Linux path quoting (Windows CRLF / backslashes, macOS NFD Unicode) & 184,115-file non-sparse checkout | Sandbox host is Linux `x86_64`. Full checkout of `e9a6a575e` (`184,115` tracked files, including `182,421` under `codes/`) exceeded a `60 s` window in initial probing; isolated `--cone --sparse-index` checkout verified exact commits (`e9a6a575e`, `86967f4b9`) and real `"new ui/"` spaced paths in ~`405–454 ms` without mutating `/home/user/szm_forge`. |
| **U03** | Local native/desktop toolchains (`cmake`, `ctest`, `code-review-graph`, `ccx`, `ngspice`) & full shallow history on `main` | Absent in local sandbox per `forge_dev.py doctor` (`origin/main` is a shallow depth-1 clone); outside the Python/Git scope of `scripts/agent_handoff.py`. |

---

## 7. Harness Soundness Verification & Proposed Remediation Diff (Not Applied)

Per the execution rules, **no active branch or shared file outside `handoff/1.003/` was edited, and no downstream implementation was started.** To confirm that all 21 script-level assertions in `handoff/1.003/handoff.py` are mutually consistent and satisfiable without violating `scripts/agent_handoff.py`'s read-only / zero-network / zero-secret-leakage contract, the proposed diff below was tested in an isolated `/tmp` copy via:

```sh
python3 -B handoff/1.003/handoff.py --script /tmp/szm_1003_proposed/agent_handoff.py
```

- **Measured result on throwaway patched copy:** `exit 0`, **`PASS=21, FAIL=0, UNAVAILABLE=2`** (`R01`/`R02` marked `UNAVAILABLE` for standalone `--script` runs; all `C01`–`C07` and `A01`–`A14` pass).

### Proposed Unified Diff Against PR #50 (`e9a6a575e:scripts/agent_handoff.py`, blob `22d23da4b`)

```diff
--- a/scripts/agent_handoff.py
+++ b/scripts/agent_handoff.py
@@ -5,35 +5,113 @@
 import subprocess
 import sys
 
+
 def git(*args):
-    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE,
-                          stderr=subprocess.PIPE).stdout.decode("utf-8", errors="replace").rstrip("\n")
+    return subprocess.run(
+        ["git", *args],
+        check=True,
+        stdout=subprocess.PIPE,
+        stderr=subprocess.PIPE,
+    ).stdout.decode("utf-8", errors="replace").rstrip("\n")
+
+
+def git_optional(*args):
+    result = subprocess.run(
+        ["git", *args],
+        check=False,
+        stdout=subprocess.PIPE,
+        stderr=subprocess.PIPE,
+    )
+    if result.returncode != 0:
+        return None
+    return result.stdout.decode("utf-8", errors="replace").rstrip("\n")
+
 
 def main():
     parser = argparse.ArgumentParser(description=__doc__)
-    parser.add_argument("--task", required=True, help="Non-sensitive task identifier")
+    parser.add_argument("--task", required=True, help="Non-sensitive single-plan job identifier (e.g. 1.003)")
+    parser.add_argument("--base", help="Approved base commit SHA or ref (optional)")
+    parser.add_argument("--target", help="Approved target branch or ref (optional)")
+    parser.add_argument("--unresolved", action="append", default=[], help="Unresolved/skipped/blocked check note (repeatable)")
     args = parser.parse_args()
+
+    if not args.task.strip():
+        print("Task identifier must be non-empty.", file=sys.stderr)
+        return 2
+
     try:
-        branch = git("rev-parse", "--abbrev-ref", "HEAD")
-        head = git("rev-parse", "HEAD")
-        status = git("-c", "core.quotePath=true", "status", "--short", "--untracked-files=normal")
+        inside = git("rev-parse", "--is-inside-work-tree")
     except (OSError, subprocess.CalledProcessError):
         print("Cannot inspect Git worktree; run inside a Git repository.", file=sys.stderr)
         return 1
+    if inside != "true":
+        print("Cannot inspect Git worktree; run inside a Git repository.", file=sys.stderr)
+        return 1
+
+    head = git_optional("rev-parse", "--verify", "HEAD^{commit}")
+    if head is None:
+        print("Cannot inspect HEAD: Git repository has an unborn HEAD (no commits yet).", file=sys.stderr)
+        return 1
+
+    branch_ref = git("rev-parse", "--abbrev-ref", "HEAD")
+    detached = branch_ref == "HEAD"
+    branch_display = "(detached HEAD)" if detached else json.dumps(branch_ref)
+
+    upstream = None if detached else git_optional("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
+    target_display = json.dumps(args.target) if args.target else (json.dumps(upstream) if upstream else "(absent; specify --target)")
+
+    base_sha = None
+    base_source = None
+    if args.base:
+        base_sha = git_optional("rev-parse", "--verify", args.base + "^{commit}") or args.base
+        base_source = "cli --base"
+    elif upstream:
+        base_sha = git_optional("merge-base", "HEAD", upstream)
+        base_source = f"merge-base with {upstream}" if base_sha else f"unavailable for {upstream}"
+
+    base_display = f"{base_sha} ({base_source})" if base_sha else "(absent; specify --base <full-sha>)"
+
+    status = git(
+        "-c", "core.quotePath=true",
+        "-c", "status.relativePaths=false",
+        "status", "--short", "--untracked-files=all",
+    )
+    dirty_lines = status.splitlines()
+
+    committed_lines = []
+    if base_sha and git_optional("cat-file", "-e", base_sha + "^{commit}") is not None:
+        diff_out = git_optional("-c", "core.quotePath=true", "diff", "--name-status", f"{base_sha}...HEAD")
+        if diff_out:
+            committed_lines = diff_out.splitlines()
+
+    unresolved_items = [item for item in args.unresolved if item.strip()]
+    if dirty_lines:
+        unresolved_items.insert(0, "Worktree has uncommitted changes; checks tied to HEAD do not cover dirty paths.")
+
     print("# Agent handoff (LOCAL; review before sharing)")
     print("\nTask:", json.dumps(args.task))
-    print("Branch:", json.dumps(branch))
+    print("Branch:", branch_display)
     print("HEAD:", head)
+    print("Upstream:", json.dumps(upstream) if upstream else "(absent)")
+    print("Target:", target_display)
+    print("Base:", base_display)
     print("\nChanged paths (metadata only):")
-    for line in status.splitlines() or ["(clean)"]:
+    for line in dirty_lines or ["(clean)"]:
         print("    " + line)
-    print("""
+    if committed_lines:
+        print("\nCommitted paths since base (metadata only):")
+        for line in committed_lines:
+            print("    " + line)
+    unresolved_block = "\n".join(f"- Unresolved: {json.dumps(item)}" for item in unresolved_items)
+    if unresolved_block:
+        unresolved_block = "\n" + unresolved_block
+    print(f"""
 ## Assignment and integration
 - Named owner / next owner: [fill in]
-- Roadmap plan and stable batch ID: [fill in]
-- Approved base SHA: [full SHA; do not infer from a stale local ref]
-- Exact head SHA (reported above): [confirm]
-- Approved target branch: [fill in]
+- Single-plan job ID (N.XXX): {json.dumps(args.task)}
+- Approved base SHA: {base_display}
+- Exact head SHA (reported above): {head}
+- Approved target branch: {target_display}
 - Related/dependent PRs (`Depends on #NN`): [fill in]
 
 ## Objective, acceptance criteria, and write ownership
@@ -46,7 +124,7 @@
 ## Tests and workflow evidence
 - Passed: [command, exit status, exact SHA]
 - Failed: [command, exit status, safe summary]
-- Skipped / blocked / not run: [reason; do not label as passed]
+- Skipped / blocked / not run: [reason; do not label as passed]{unresolved_block}
 - CI links and artifact IDs: [fill in; never paste raw secret-bearing logs]
 
 ## Remaining steps, blockers, and exact next action
@@ -61,5 +139,6 @@
 """.rstrip())
     return 0
 
+
 if __name__ == "__main__":
     sys.exit(main())
```

Additionally, the integrator should add unit tests covering `scripts/agent_handoff.py` to `scripts/test_forge_dev.py` (or wire a dedicated test step in `.github/workflows/developer-tooling.yml`) and add `agent_handoff.py` to `scripts/README.md`.

---

## 8. Next Owner & Safe Next Action

- **Next owner:** Independent reviewer for Set 1 job `1.003` / Release owner coordinating PR #50 integration.
- **Safe next action:** Independently rerun `python3 -B handoff/1.003/handoff.py` against `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d` and `86967f4b900bfefca1635a841a4810d6dd13e23f` (and any newer PR #50 head if updated). Decide whether the integrator should incorporate the proposed `scripts/agent_handoff.py` diff and add CI test coverage before accepting PR #50's handoff tooling changes. Do not merge or update owner records from this diagnostic handoff.
