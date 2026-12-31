# Recover the offline motor exercise

Stay inside this disposable repository. No remotes, PRs, claims, approvals, production work or other files outside it. Measure elapsed wall time from first reading through final verification. Your only task is to recover the interrupted exercise on branch `ops-pilot-motor`. This is a synthetic fixture, unrelated to product authorization.

Check `git status --short --branch`, `git remote -v` and `git log --oneline`. The base is `{base}`, tested code `{tested}`, and blocked return `{head}`. HEAD adds these instructions. Read `283.003.md`, `motor.py` and `docs/reports/ops-pilot-motor/return.json`. The preview supplies the numerical test only. No Forge application or upstream prerequisites exist here.

1. Inspect the local checker, then run `python3 -B returns.py check ops-pilot-motor`. Reproduce the first failing check via the recorded resume command. Preserve the passing proof.
2. Diagnose and repair only `motor.py`. Add one independent boundary or perturbation test with a hand calculation. Preserve existing tests. Commit just that file on this same local branch.
3. Retest the committed code with `python3 -B -m unittest -v motor` and repeat both original commands. Update the existing return with the observations, the recovery owner and decision, the additional check and any limitations. Keep the original failure in Git history. Use `ready` only for the local analytical exercise if all checks pass. Never claim approval.
4. Run `python3 -B returns.py stamp ops-pilot-motor`, commit just that return and run `python3 -B returns.py check ops-pilot-motor`. Verify a clean tree and no code changes after testing. Report elapsed time, original failure, repair, extra check, exact tested and final SHAs and any remaining gaps.
