# SZM Forge operations readiness · 22 December 2026

[PR #152](https://github.com/Enigmaticzain/szm_forge/pull/152) (draft) on main `d460619d3`. Data: [inventory](INVENTORY.md) · [benchmark](bench-results.json) · [return](return.json) · [laptop prompt](LAPTOP_PROMPT.md).

**Do first:** the Set 11 test package expires on **17 January 2027, 20:43 UTC**. See L.

## A. Verdict

Delivery is not ready to scale on `main`. PR #152 fixes the faults below, but none of it is merged yet.

- **Would stall work:** Set 11 returns turn the tooling check red (F29), ready work cannot be marked ready (F31), and dispatch starts one Git process per return (F32).
- **Unsafe:** asset rights allowed things they should not (F30, F33), and closing dev mode killed unrelated processes (F34).
- **Still open after #152:** batches run strictly one at a time, assignments cannot be claimed, `main` is unprotected, and 21 of 64 open PRs conflict with it.

Nothing was merged, closed or deleted.

## B. Scope and method

- Analysed all 148 PRs and 167 branches by script. Read the working agreement, delivery scripts, workflows and the Set 7, 10 and 11 reviews.
- Reproduced faults before fixing them. Simulated Sets 11 and 12 as published. Timed the real dispatch code on a synthetic plan.
- Not covered: whether each open PR's product claims are true, vendored `codes/`, secrets in Git history, and running the desktop (this sandbox has no display or GL headers).

Three departures from the request:

1. One draft PR with one revertable commit per fix, instead of separate PRs, because the session is bound to one branch.
2. Product code in `ai_service/assets/` and `src/WebViewer/` changed, because those faults were unsafe.
3. The A–P section list was not available in the workspace, so these headings are mine.

## C. Baseline at `d460619d3`

- Public repository. Merge and squash only. No branch protection, rulesets or releases. Latest `main` runs green.
- 167 branches (125 `arena/`). 148 PRs: 41 merged, 43 closed unmerged, 64 open (51 drafts).
- 184,735 tracked files, 182,420 of them vendored in `codes/` (3.8 GB). `.git` is 1.7 GB.
- The plan holds 252 worker assignments. Set 11 is active.

## D. How delivery works, and where it binds

`plan.py` issues a brief → the agent commits `docs/reports/ID/return.json` on a draft PR → ready → an independent replay on that exact head → `finish.py` merges. PRs pass `developer-tooling`, `repository-hygiene`, `integration`, `szm_forge_pipeline` and `required-return`.

Limits this PR does not change:

- The next batch waits for every worker and the lead's `{n}B.001` on `main`.
- A batch holds at most 24 jobs. 10,400 assignments make 433 batches in series, so finishing within a year needs more than one full batch a day, each with an independent replay per job.
- No claim or lease exists. Five assignments already have two PRs each.
- Batch numbers and SHAs are hard-coded in `check_jobs`, `set_cycle.py` and `dispatch.py`.
- `finish.py --watch` polls every 40 s with no backoff.

## E. Backlog

| Disposition of the 64 open PRs | Count |
|---|---:|
| superseded or already on main | 28 |
| duplicate | 5 |
| ready, or ready pending review | 8 |
| partial, or needs repair | 10 |
| needs replay | 9 |
| externally blocked | 3 |
| owner only | 1 |

Cleanup proposal: 44 branches are already on `main`, 42 need an archive tag first and 81 stay. 33 PRs can be closed. See [cleanup-manifest.json](cleanup-manifest.json); [recovery-manifest.json](recovery-manifest.json) records the SHAs. **Nothing was executed.**

## F. Work that exists only outside main

Keep these before any cleanup:

- #15 AI evaluation harness, #19 mechanical library, #39 native two-plate bolted joint.
- #22 moves the desktop UI to `desktop-ui/` and conflicts with later work. Do not merge as is.
- #120 research documents, #142 interrupted-autosave browser test, #144 onboarding guide, #151 vendored analysis skill.
- #118 presentation binaries, which fail the repository guard.
- Branches without a PR, listed in [INVENTORY.md](INVENTORY.md). `arena/432b2126-szm-forge` holds an 11.008 return.

## G. Set 11

| State | Jobs (canonical PR) |
|---|---|
| ready | 11.010 (#148), 11.014 (#135), 11.020 (#140) |
| waiting only for review, or nearly | 11.002 (#150), 11.006 (#146), 11.012 (#130) |
| partial | 11.004 (#149), 11.005 (#147), 11.007 (#136) |
| needs repair | 11.009 (#138), 11.015 (#125), 11.019 (#131) |
| needs replay | 11.008 (#124), 11.011 (#139), 11.013 (#132), 11.017 (#129), 11.021 (#127), 11.022 (#133) |
| externally blocked | 11.003 (#134), 11.023 (#137), 11.024 (#128) |
| not started on GitHub | 11.001, 11.016, 11.018 |

#148's `[C2]` row was passed by its own author, so it still needs a real independent replay. #146 and #150 are held by the reviewer row alone; #130 also has an unrun package check.

## H. Faults fixed in #152

Details and close criteria are in [DEFECTS.md](../../engineering/DEFECTS.md).

| Fault | Fix | Commit |
|---|---|---|
| F29: two tooling tests read live reports, so publishing Set 11 work fails CI (already red on #148) | isolated report tree | `303639aa5` |
| F30: cached asset approval survived a changed or added dependency | fingerprint covers the whole closure and its rights | `8d55eb8e0` |
| F31: a ready return needed the reviewer's row, but review starts after ready | that row may stay `not-run`; the replay record must name it | `29da3a782` |
| F32: one `git show` per published return | one `git cat-file --batch` | `f595d7a40` |
| F33: unreadable dependencies were dropped and the asset allowed | they now block every action | `8d55eb8e0` |
| F34: exit ran `pkill -f 'vite'` | signals only the server the app started | `6a547035a` |

Also: no workflow ran the asset-rights tests (`05a24a9b8`); the release build executed a floating `continuous` linuxdeploy (`8755e3630`); the plan README had batch placeholders (`de42ee161`); four required checks now use a sparse checkout (`3c531d091`).

## I. Scale

Synthetic plan of 10,400 assignments, 2 vCPU, GitHub calls stubbed:

| Measure | main | #152 |
|---|---:|---:|
| Check published returns | 140.8 s, 11,639 processes | 12.5 s, 1,295 processes |
| Cold schedule (433 batches) | 2.4 s | unchanged |
| Render 24 prompts | 2.9 s | unchanged |
| Peak memory | 72 MB | 70 MB |

Not measured: live GitHub API limits, `check_jobs` and `handoff.json` receipts.

## J. CI cost

| Job | Before (total / checkout) | With sparse checkout |
|---|---|---|
| tooling | 123 s / 77 s | 39–56 s total |
| repository-guard | 65 s / 62 s | 8–9 s total |
| required-return | 59 s / 54 s | 6–7 s total |
| verify-stack | 344 s total | 302–307 s total, 4 s checkout |

The 45-minute-limit full build (usually 22–27 minutes) still runs on every push to `main`, `arena/**` and `integration/**`. It needs the full checkout.

## K. Security, rights and supply chain

- Asset rights now fail closed. No service calls `check_cached_approval` yet; 11.019 should wire and replay it.
- linuxdeploy is pinned to `1-alpha-20251107-1` and checked by SHA-256.
- A pattern scan of current tracked files found no real credential. The only hits are base64 data inside committed UI builds, and private-key blocks inside vendored `codes/`. History was not scanned.
- **`main` has no protection**, so anyone with write access can bypass every gate.
- The two `owner-*-2026-12-16` workflows keep `contents: write`. Their guards make them inert; delete them when convenient.
- #118 (marketing binaries) and #151 (third-party skill) need an owner decision on rights.

## L. Desktop and laptop

- Set 11 tests the package built from `b820db30` in [run 50378905011](https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011). After the expiry above, only an existing copy or a reviewed rebuild will do.
- An earlier laptop replay on Intel HD 4400 passed identity, reinstall, damaged-archive and rollback checks. The AppImage mount failed there, so it was extracted instead.
- The desktop forwards CAD requests to `127.0.0.1:8010` but does not start that service.
- Older launch scripts hard-code `/mnt/D/…` paths or skip rebuilding after `new ui/` changes. Use [QUICKSTART §4](../../development/QUICKSTART.md).
- [LAPTOP_PROMPT.md](LAPTOP_PROMPT.md) is self-contained.

## M. Verification

| Check | Result |
|---|---|
| Tooling suite in a sparse checkout | 75 passed (`f595d7a40`) |
| Sets 11 and 12 simulated as published | 64 passed in each stage; 2 failed before the F29 fix |
| Asset-rights tests | 69 passed; 16 new ones fail on the old module |
| F31 and F32 | new tests; altered, extended, removed and unfetched returns still refused |
| F34 `g++` harness | unrelated process survives (the original code killed it); Ctrl+C still stops the server |
| linuxdeploy checksum | a substituted file is refused before it runs |
| CI on `238913c2b`, the last code or workflow state | all 10 passed, including CTest and desktop and AppImage launch |

Not done: independent review of #152, a desktop run of F34, and any laptop check.

## N. What #152 contains

Each fix is one commit; `git revert` it to back it out. Use a merge commit so this stays true.

**Needs maintainer review:** `29da3a782` (delivery policy) and the workflow changes `3c531d091`, `05a24a9b8`, `8755e3630`. `required-return` runs the base branch's `returns.py`, so the new F31 rule takes effect only after merge.

Other commits: `7e4950d45` (audit), `303639aa5`, `f595d7a40`, `de42ee161`, `8d55eb8e0`, `6a547035a`, plus report updates.

## O. Decisions for the owner

1. Review and merge #152, or say which commits to drop.
2. Protect `main` and require the checks above.
3. Approve or edit the cleanup proposal.
4. Decide #22, #118 and #151.
5. Keep the full build on every `arena/**` push?
6. Move vendored `codes/` and root clutter (such as the 22 MB pitch deck) out of Git? Removing them from history would need a rewrite, which current rules forbid.

## P. Next steps, in order

1. **Before 17 January:** copy the package to the laptop and run the replay (laptop prompt, step 2).
2. Have a different agent or person replay #152 against the close criteria for F29–F34.
3. Merge #152.
4. Get reviewer replays for #146, #148 and #150, then run `finish.py`.
5. Repair or replay the remaining Set 11 jobs, then 11B.
6. Then tackle claims/leases and batch overlap, which limit scale the most.
