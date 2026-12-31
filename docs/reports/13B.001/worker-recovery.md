# Set 13 worker recovery on the original PRs

**Completed. Do not claim or stamp either worker again for this recovery.** The worker sessions submitted [#190 at 595d22ec](https://github.com/Enigmaticzain/szm_forge/commit/595d22ec92157e129283091f9d31ee81db66f8b8) then [#193 at a7649f10](https://github.com/Enigmaticzain/szm_forge/commit/a7649f1029bb8448a7f245ea44f0390b9fed27fe). Both released. Both branch heads are ancestors of `53ff83260eba509e84698eaa6aa8f28847a1c0e7`. The independent reviewer should use the [combined procedures](review-candidate.md). The commands below document the prior handover from blocked submissions. Their original head guards are intentionally stale.

Use the [handover procedure](../../engineering/TRANSFERABLE_ASSIGNMENTS.md) and [rehearsal on #156](https://github.com/Enigmaticzain/szm_forge/blob/b624142bc6eb05c150ae5959508129865453cd45/docs/reports/ops-planning-2027/legacy/TRANSITION.md). The rehearsal is guidance, not authorization. This record does not assign a worker or authorize a release. The owner must confirm the pause and name each returning worker. Read current main and the shared ledger twice, including at the handoff. An earlier reservation is neither a receipt nor permission to take over.

| Order | PR | Worker branch | Last observed blocked head | Recorded base |
| --- | --- | --- | --- | --- |
| 1 | [#190](https://github.com/Enigmaticzain/szm_forge/pull/190) | arena/64f9eae6-szm-forge | 1c6595c9ca16fec671c3733aaf64ad22ee420059 | 0ce7052bbedc9631c40f22b3e83373360ef70af0 |
| 2 | [#193](https://github.com/Enigmaticzain/szm_forge/pull/193) | arena/1c4cd734-szm-forge | d2b77084f3e12c5391f723b68d95f7f38f58a4ab | 7eba4da4d17e317cf725381fb25022b128dc5ca4 |

## Reserve one worker (historical procedure)

Only the integrator can checkpoint and release their own 13B.001 session. A worker starts after that release and explicit designation. Wait for #190 submission and release before #193. Use separate full-history clones with the real GitHub origin and separate private credentials. Do not share keyrings. If the ID is already held, stop for the documented prepare/transfer procedure. Stop on changed input, conflicting claim, unexpected branch or moving head and reconcile with the named owner. Do not create a new PR.

In a clean main checkout, set `HOLDER` to the actual authorized worker and `ID` to that worker's one ID. Set `TASK_DIR` to the existing original branch worktree or a fresh path. Review the printed live state before claiming.

```bash
set -eu
export CONTROL="$PWD"
issued=0ce7052bbedc9631c40f22b3e83373360ef70af0
case "${ID:?use the assigned ID}" in
  13.002) pr=190; branch=arena/64f9eae6-szm-forge; prior=1c6595c9ca16fec671c3733aaf64ad22ee420059 ;;
  13.003) pr=193; branch=arena/1c4cd734-szm-forge; prior=d2b77084f3e12c5391f723b68d95f7f38f58a4ab ;;
  *) exit 2 ;;
esac
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)"
git fetch --no-tags origin main "$branch" arena/491067c5-szm-forge
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
test "$(git rev-parse "origin/$branch")" = "$prior"
test "$(gh pr view "$pr" --json headRefOid --jq .headRefOid)" = "$prior"
test "$(gh pr view "$pr" --json headRefName --jq .headRefName)" = "$branch"
python3 -B scripts/plan.py --check
python3 -B scripts/returns.py board 13 --github
python3 -B scripts/claims.py list
python3 -B scripts/returns.py criteria "$ID"
```

Confirm the issued input, current main, original fork identity, open PR targeting main and no live overlap. After explicit assignment, use the returned-ID recovery command with default exclusions. Do not override its paths. Preserve the session ID privately for heartbeat and release.

```bash
python3 -B scripts/claims.py claim "$ID" --holder "${HOLDER:?}" --branch "$branch" --pr "$pr" --base-sha "$issued"
python3 -B scripts/claims.py show "$ID"
# Only when the worktree is absent and the local branch is not checked out
if [ ! -e "${TASK_DIR:?}" ]; then git worktree add "$TASK_DIR" "$branch"; fi
cd "$TASK_DIR"
test "$(git branch --show-current)" = "$branch"
test "$(git rev-parse HEAD)" = "$prior"
test -z "$(git status --porcelain)"
git merge-base --is-ancestor "$issued" HEAD
cat "docs/reports/$ID/return.json"
```

## Prove the worker result

Use the checks in the original worker brief and return. Run the commands below from the corresponding worker root with its locked npm packages and isolated Python 3.12 interpreters. Set `COMBINED` to a clean detached worktree at the verified #216 product and install its own dependencies. Verify that commit includes the worker's tested history. Rerun the [combined checks](review-candidate.md) there. Do not reapply either proposed patch on the combined tree.

**#190 materials.** From the original branch run the following and the focused overlay in [the worker evidence](../13.002/evidence.md). Verify the actual binding in Workshop, distinct occurrence overrides, range refusal, inherited density, source revision and persistence on the combined checkout. Reproduce the cube on both backends and the CAD-backed browser workflow.

```bash
export PYTHONPATH=.:ai_service
"$MESH" -B docs/reports/13.002/replay.py "$scratch/cube.json"
node docs/reports/13.002/replay.mjs "$scratch/cube.json"
(cd "$COMBINED" && "$EXACT" -B docs/reports/13B.001/replay_mass.py exact && "$MESH" -B docs/reports/13B.001/replay_mass.py mesh)
(cd "$COMBINED/new ui" && npm test -- src/offline/materialBinding src/store/ProjectContext.persistence && npx tsc --noEmit)
(cd "$COMBINED/new ui" && SZM_CAD_TEST_PYTHON="$MESH" SZM_REQUIRE_MESH=1 bash ../scripts/with_cad_service.sh npm run test:e2e -- --retries=0)
```

The earlier extra [integration] row also asks for independent review and a verified main merge. Neither has happened. Preserve the failed attempt. Distinguish measured worker acceptance from downstream integration in the current evidence with the responsible owner. Never mark a future merge as passed. If that combined requirement remains unresolved, keep the submission blocked.

**#193 assets.** Preserve the recorded report-only publication as the base. Check the original registration patch on its original branch. Replay archive restoration by digest, nested denial, changed bytes, solve invalidation with placement retained, transaction rollback and separate-process reopening.

```bash
export PYTHONPATH=.:ai_service
git apply --check docs/reports/13.003/registration.patch
"$MESH" -B -m pytest -q tests/test_asset_bundle.py tests/test_asset_permissions.py tests/test_asset_registry.py
(cd "new ui" && npm test -- src/offline/assetRefs src/offline/projectPersistence && npx tsc --noEmit)
"$MESH" -B docs/reports/13.003/overlay_replay.py
(cd "$COMBINED" && "$MESH" -B docs/reports/13B.001/replay_asset_overlay.py && "$MESH" -B docs/reports/13B.001/replay_staged_transfer.py)
```

The different-reviewer [C2] row stays not-run for the worker. The reviewer must perform it on the resulting combined candidate. Only main's approved receiving controls may authorize the narrow publication exception.

## Submit and hand back

After every required worker check, commit any scoped implementation and supporting evidence first. Test that commit and fill the worker's own return. Keep earlier evidence in history. Only a valid ready stamp creates a submission receipt. An unresolved worker must checkpoint as blocked. Before the one-hour lease ends use `python3 -B "$CONTROL/scripts/claims.py" heartbeat "$ID" --session-id "$SESSION"` with this worker's own session. Check live ownership again immediately before stamping.

```bash
python3 -B "$CONTROL/scripts/claims.py" show "$ID"
python3 -B "$CONTROL/scripts/returns.py" stamp "$ID"
python3 -B "$CONTROL/scripts/returns.py" check "$ID"
git add -- "docs/reports/$ID/return.json"
git commit -m "[$ID] Record worker replay on the original branch" -- "docs/reports/$ID/return.json"
git diff --check "$prior" HEAD
python3 -B "$CONTROL/scripts/repo_guard.py" --base "$prior" --head HEAD --scope "docs/reports/$ID"
python3 -B "$CONTROL/scripts/agent_handoff.py" --task "$ID" --base "$issued" --target main
test "$(gh pr view "$pr" --json headRefOid --jq .headRefOid)" = "$prior"
git push origin "HEAD:refs/heads/$branch"
test "$(gh pr view "$pr" --json headRefOid --jq .headRefOid)" = "$(git rev-parse HEAD)"
python3 -B "$CONTROL/scripts/claims.py" receipts
python3 -B "$CONTROL/scripts/claims.py" release "$ID" --session-id "${SESSION:?}"
```

That guard assumes report-only recovery. For additional approved changes declare each authorized path. Verify receipt, branch, tested SHA and PR head and route to a distinct reviewer. A failed push requires reconciliation on this same branch. Do not merge either worker separately.

## Resume the gate

When both authentic histories are available and worker claims are released, refresh main, recheck the board, then run `python3 -B scripts/plan.py --resume 13B.001 --live` and reserve `arena/491067c5-szm-forge` using the current printed command. Verify every adopted control and actual worker head. Merge the verified worker histories into #216 preserving ancestry. Keep the #191 report blob `3fdca93a7daca4e00628875fb28e945aebc03fb6` and its review unchanged. Require the 12B input, worker receipts and all three worker reports at the tested commit. Repeat the entire combined replay, check the actual receiving tree, stamp the gate and renew independent review on the exact final head. Run `python3 -B "$CONTROL/scripts/finish.py" 216`. Only a delegated integrator after acceptance and green checks may integrate with `--integrate "$REVIEWED_HEAD" --watch` and the trusted independent `--replay` record where required. Verify DONE, receiving main, checks and the next eligible ID with `--next --live`. No annual launch or separate #234 merge is included.
