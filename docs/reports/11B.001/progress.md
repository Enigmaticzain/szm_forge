# 11B.001 · Progress, repairs and how to resume

[README](README.md) · [Return](return.json) · [Replay driver](replay.sh) · [Evidence](evidence/)

**State:** `working` at `074d4221d86760e81a090548dc579f2dd58d30d5` on branch `arena/df4fd913-szm-forge`.
44 of 50 check rows are measured passes on this revision. The 6 skipped rows each need hardware or an artifact this host cannot supply; every one names its owner and command in `return.json`.

## What happened, in order

1. **Reconnaissance on current main.** Unshallowed the clone (the snapshot started as a depth-1 checkout, which made `plan.py` refuse with "Fetch full main history"), then ran `plan.py --check` (252 worker assignments verified) and `returns.py board 11 --github`. The board showed 24 open PRs and no merged return, with eight IDs carrying several candidate heads.
2. **Read every candidate head before merging.** For each ID the chosen head is the newest one that supersedes the others by its own record (`return.prior-pr*.json` or a PROVENANCE note). The superseded heads are listed in `README.md`; none were closed or deleted. Diff review found only five branches with product files (`11.001` tests, `11.002` registry/routes/tests, `11.003` starter verifier, `11.010` `scripts/test_set_cycle.py`), the rest report-only.
3. **Merged by real commits** onto current main, one merge commit per worker branch, so every worker commit and evidence file stays in the combined history.
4. **Ran the combined checks before trusting anything.** The first run reproduced four real integration failures, all of which are now fixed (D1-D3 below) or logged (D4-D5).
5. **Applied the reviewed shared hunks** the workers could not write themselves: `11.002/registration.patch` and `11.019/proposed-fix.patch`. Verified by behaviour, not by the patch: 109 routes with 6 asset-registry routes, and a dependency-only cache change now returning `valid False`.
6. **Replayed every worker harness on the combined revision** from `replay.sh`, using a clean detached worktree for the harnesses that refuse a dirty tree. 37/37 steps matched.
7. **Kept the tree at the tested revision.** Replays that rewrite their own evidence (`11.006`, `11.015`, `11.022`) and `npm run build` (which rewrites tracked `new ui/dist`) are restored at the end of the driver.

## Defect register

| ID | First affected | Expected vs observed | Severity | Status |
|---|---|---|---|---|
| D1 | 11.001 | A `ready` return must validate; observed `ValueError: 11.001 needs defects` from `returns.validate`, which made `plan.py` raise and `scripts.test_set_cycle` fail once the report was merged. Fixture: `docs/reports/11.001/return.json` as merged. | High (blocks dispatch on main) | Fixed here: `defects` filled with the reproduced measurements and `base` reset to the real branch point `912bcdfc701e4faa98054b5a3a1eec0977e51265`. Retest: `python3 -B scripts/returns.py check 11.001`, `python3 -B -m unittest scripts.test_set_cycle`. |
| D2 | 11.001 / 11.011 | Contract suite in a mesh-only runtime must skip exact-kernel cases; observed 2 failures, `503 Datum-referenced plates require the OpenCascade backend`. Fixture: `tests/test_cad_service_contract.py` with the 11.001 tests merged. | Medium | Fixed here: both tests now carry the file's existing `STEP_CAPABLE` guard. Retest: exact runtime 43 passed, mesh runtime 39 passed / 4 skipped, and 11.011's M6 case flipped from FAIL to PASS. |
| D3 | 11.023 | `git diff --check` must be clean; observed `docs/reports/11.023/controls/gate-run.txt:84: new blank line at EOF`. | Low | Fixed here (trailing blank line removed). |
| D4 | 11.022 | The declared UI digest must be reproducible from the revision; observed `2a688ecd3871c772…` versus `16838d16282349c7…` for a byte-identical frontend, because `build_time` is not pinned (`SOURCE_DATE_EPOCH`/`SZM_BUILD_TIME` appear nowhere in the build workflow). | High for release identity | Open. Owner: build workflow owner. Repair: pin the timestamp in the Full Build workflow; retest `python3 -B scripts/verify_workshop_identity.py --print-declared-digest`. Reproduced by `evidence/replay-11.022.log`. |
| D5 | 11.019 / 11.020 | A malformed dependency `sha256` should fail closed; observed it is only reported as a diagnostic (`invalid sha256 for dependency … effective_export=allowed`), and `evaluate_bundle` alone does not verify bytes without `verify_content_hash`. | Low | Open, recorded by the worker as observation K2/I4. Owner: permissions owner. |

Nothing else failed. In particular the `11.021` harness reports two items that are properties of any combined revision, not defects: its identity check wants the issued SHA (it passes when run in a clean worktree of this revision, where the product blobs still match `6515c4fb`), and its live-input correlation control reports `not-run: live inputs absent`.

## Blocked rows and the exact resume command

**The exact candidate already exists.** Full Build run [51720677573](https://github.com/Enigmaticzain/szm_forge/actions/runs/51720677573) succeeded for this PR head `17595262db7adf8ae2a820a47cc30a24401f3873` and uploaded the `szm-forge-linux-x86_64` artifact (with its `.sha256` sidecar and the installed-package verification steps the workflow already runs). This sandbox cannot fetch it: `gh run download 51720677573 -n szm-forge-linux-x86_64` fails because the artifact blob host is outside the egress allowlist (github.com, api.github.com, npm and PyPI only). A verifier on a normal host can download that artifact and replay the rows below directly.

Run these on the host named in the row; none of them can be satisfied in a sandbox without a frozen archive, an installed executable or a browser.

```sh
# Frozen package rows: 11.003 (artifact), 11.022 (installed binary), 11.023, 11.024,
# 10.002, 10.010, 10.023. Use the Full Build workflow with tests and AppImage for the
# exact candidate, then on the reference Linux laptop:
ARCHIVE=/abs/path/szm-forge-linux.tar.gz
TESTED_SHA=<full build commit of the artifact>
sha256sum "$ARCHIVE"
bash scripts/smoke_downloaded_release.sh "$ARCHIVE" "$TESTED_SHA"
DECLARED_UI_DIGEST=$(python3 -B scripts/verify_workshop_identity.py --print-declared-digest build-final/ui)
python3 -B scripts/verify_workshop_identity.py --candidate-sha "$TESTED_SHA" --build-id "$TESTED_SHA" \
  --declared-ui-digest "$DECLARED_UI_DIGEST" --package "$ARCHIVE" --extract-dir "$(mktemp -d)" --json

# Browser/WebViewer rows: 11.008, 10.003, 10.004, 10.007, plus the DOM half of 11.020.
npx playwright install chromium          # not reachable from this sandbox egress list
bash docs/reports/11.008/replay/run-replay.sh
(cd "new ui" && node docs/reports/11.020/browser-evidence.mjs)

# Live provider rows: 11.014, 10.015 and the live half of 11.021 need Hub access and a
# separately permitted asset; record the access block when it is refused rather than
# inferring a pass.
```

Re-run the whole combined battery after any product change:

```sh
git fetch --no-tags origin main && git switch <this PR head>
source scripts/bootstrap_agent_env.sh          # .venv-cad, .venv, .glstub, new ui/node_modules
.venv/bin/pip install 'mujoco>=3,<4'           # live MuJoCo layers and 7 mjcf tests
bash docs/reports/11B.001/replay.sh            # 37 steps, ~6 minutes on 2 cores
```

Reference numbers to compare against are in `evidence/summary.txt` and one log per step. If a step regresses, the log names the first failing assertion.

## Historical gap kept visible

`docs/reports/10B.001/` holds `draft.json`, `progress.md`, `laptop-replay.md` and `replay.sh`, but no `return.json` and no published `handoff.json`. 11.024's second row ("published 10B handoff present") therefore still fails; it is recorded in `return.json` rather than worked around. The issued batch-11 product `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` does exist and is what this combination started from.
