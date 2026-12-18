# 10B.001 · Integration checkpoint

**Perform with AI on your laptop.** Keep current main for plan commands and a separate worktree for the tested product. This is the starting checkpoint. Only a verified `handoff.json` published on main advances the dispatcher.

| Input | Recorded value |
|---|---|
| Worker batch | [24 returns, source revisions and defects](../../engineering/reviews/SET_10.md) |
| Receiving base | `3cf23cb9059df6066145b50d64f2f23224df7cdf` |
| Landed separately | [#109](https://github.com/Enigmaticzain/szm_forge/pull/109) at `f10ba4b0d8c22bbe71b04f77b105edbb44d3fd19`. The candidate has identical mixed-unit edits. Keep the handoff report. |
| Combined candidate | [#111](https://github.com/Enigmaticzain/szm_forge/pull/111) at `202f25d258628d28922cb31a65456bfd4ab6eb13`. Check for newer revisions. |
| Evidence to inspect | [Linux build and download](https://github.com/Enigmaticzain/szm_forge/actions/runs/50371989056) · [Pipeline](https://github.com/Enigmaticzain/szm_forge/actions/runs/50371988958) · [PR checks](https://github.com/Enigmaticzain/szm_forge/pull/111/checks) |

## Resume without rebuilding the 24 branches

```sh
git fetch --no-tags origin main
gh pr view 111 --json state,headRefOid,mergeCommit,statusCheckRollup,url
gh run view 50371989056 --json headSha,status,conclusion,url
python3 -B scripts/plan.py --set 10B
```

If a later revision exists, use its build. If the run failed, inspect the first failed step with `gh run view RUN_ID --log-failed`. Repair that failure, repeat the control and rerun the build. For a passing run use `gh run download RUN_ID -n szm-forge-linux-x86_64 -D EMPTY_DIRECTORY`. Check the archive against the build record. Use the UI digest printed by the build and the exact workflow checkout SHA. For expired artifacts rebuild that SHA and repeat the checks.

## Tests and fixes to preserve

- The initial mesh job expected exact OpenCascade output. Both mesh workflows now require mesh integration. The desktop replay still requires the exact reader. A stale listener on port 8010 now blocks the test.
- The local mesh CAD suite passed 219 tests with five skips. The corrected mesh bill of materials test retained 10.5 g after reopen and withheld the total without density.
- The previous identity reader looked for a legacy frontend path. The integrated writer records the clean build UI tree. The native marker, UI path and digest are checked offline. All 25 local identity tests passed, including a stale JavaScript rejection. A compiled resolver probe verified a small test archive.
- Complete every row in [10B.001](../../../agent_plans/sets/10B/10B.001.md). Resolve review comments, test the downloaded package on a clean profile, measure offline budgets and demonstrate rollback. Confirm the reviewed product is part of main and repeat on the receiving revision if product files changed.

Have a separate reviewer inspect the proof. Publish the filled `python3 -B scripts/plan.py --template 10B` output through the evidence PR and refresh clean main. Run `python3 -B scripts/plan.py --next`. It should issue **11.001, 11.002 and 11.003** on one commit. If 10B still appears, check publication, fetch full history and resume this ID. Never change historical approvals to force a transition.
