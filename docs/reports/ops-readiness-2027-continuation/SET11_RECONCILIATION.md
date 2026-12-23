# Set 11 reconciliation · 23 December 2026

Read from GitHub at 2026-12-23T11:36Z. Nothing was closed, merged, edited or deleted.

- **25 open PRs cover 21 of 24 assignments.** 11.001, 11.016 and 11.018 have none.
- **Four assignments have two PRs:** 11.004, 11.005, 11.006 and 11.010.
- **None can be integrated yet.** No return is on main and no PR passes the submission check.
- **Three PRs claim more than their evidence shows:** #135, #140 and #148.
- **One newer checkpoint has no PR:** 11.008, on `arena/432b2126-szm-forge`.

Main was `d460619d3b59452c34334a6e7846a3cb313b80fb`. The issued product is
`6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. The ownership ledger does not
exist yet, so no PR has a recorded submission.

## All 25 PRs

"Dispatch" is the state that the repaired dispatcher gives the PR. All heads
are mergeable, contain the issued product and have a return with a valid
format and history. All are drafts unless noted.

| ID | PR | Head | Return | Dispatch | Finding |
|---|---|---|---|---|---|
| 11.001 | none | | | | **Missing.** |
| 11.002 | [#150](https://github.com/Enigmaticzain/szm_forge/pull/150) | `76a8cb5b853df1c1ec9ef4a843e1b25673fcdd5e` | working | working | Reviewer row C2 not run. Edits three product files. |
| 11.003 | [#134](https://github.com/Enigmaticzain/szm_forge/pull/134) | `6322ede5cdaffec411adc5efad1ad71d7affaf0a` | blocked | blocked | Needs the downloaded package. Edits `scripts/verify_starter_package.py` and its test. |
| 11.004 | [#121](https://github.com/Enigmaticzain/szm_forge/pull/121) | `940d3da9fea9c1f136c4c4d2ab1912640fcc9cfa` | blocked | blocked | Checkpoint only, no replay. Carried into #149. |
| 11.004 | [#149](https://github.com/Enigmaticzain/szm_forge/pull/149) | `567f07fcc151427e039639bcfe6c30db30b5d95a` | working | working | C1, C3 and negative pass. C2 not run. **Recommended survivor.** |
| 11.005 | [#123](https://github.com/Enigmaticzain/szm_forge/pull/123) | `b67b346130e13e50185b1fea537e7637dff97aee` | blocked | blocked | Checkpoint only, no replay. |
| 11.005 | [#147](https://github.com/Enigmaticzain/szm_forge/pull/147) | `c28045fe7e53a2c8f5ca5ebf84380d7267d77a84` | blocked | blocked | C2 and C3 not run, no browser available. **Recommended survivor.** |
| 11.006 | [#122](https://github.com/Enigmaticzain/szm_forge/pull/122) | `e3495784973baf00de71592ef0adf1b0234c9937` | blocked | blocked | Checkpoint only, no replay. |
| 11.006 | [#146](https://github.com/Enigmaticzain/szm_forge/pull/146) | `6a72af1e9cc30b843046455d913144fe9f7d33e6` | blocked | wrong-base | C2 not run. Return uses main as its base. `verify-stack` fails. **Recommended survivor.** |
| 11.007 | [#136](https://github.com/Enigmaticzain/szm_forge/pull/136) | `b2b1b8909995d3a1118b1fc3fd51d898122653a6` | blocked | blocked | C2 not run. `prepare` fails. |
| 11.008 | [#124](https://github.com/Enigmaticzain/szm_forge/pull/124) | `ad55d5ce4879c4e8b447121504c78521207298f8` | blocked | blocked | Newer checkpoint without a PR, see below. |
| 11.009 | [#138](https://github.com/Enigmaticzain/szm_forge/pull/138) | `fa1fd7674c22b99311c21f42dea0142ee6351744` | blocked | blocked | No replay yet. |
| 11.010 | [#126](https://github.com/Enigmaticzain/szm_forge/pull/126) | `b8a568d2a937bb612bbe803cd208d284affb89e1` | blocked | blocked | Checkpoint only. Its measurements agree with #148. |
| 11.010 | [#148](https://github.com/Enigmaticzain/szm_forge/pull/148) | `4db778201d2fc92a15b27c9bf302d0347a6feb11` | ready, not draft | unowned | No recorded ownership, disputed C2, `tooling` fails. **Recommended survivor.** |
| 11.011 | [#139](https://github.com/Enigmaticzain/szm_forge/pull/139) | `252e5a0b590f1fdf9d07988227360100d4102096` | blocked | blocked | No replay yet. |
| 11.012 | [#130](https://github.com/Enigmaticzain/szm_forge/pull/130) | `876b65004e71b6b808c8f7d423293d64cff655c0` | working | working | C2 not run. `prepare` fails. |
| 11.013 | [#132](https://github.com/Enigmaticzain/szm_forge/pull/132) | `888a11000c164a362a25ea1527000a3afb342658` | blocked | blocked | No replay yet. |
| 11.014 | [#135](https://github.com/Enigmaticzain/szm_forge/pull/135) | `4f5850942725f9b46e1d435e3ce3c92d2799277e` | ready | refresh-evidence | Says ready with a skipped check. See below. |
| 11.015 | [#125](https://github.com/Enigmaticzain/szm_forge/pull/125) | `6dba3c247a71ba3e0b65b96d7f4da3f56eb8045d` | blocked | blocked | No replay. The environment lacked `httpx2`. |
| 11.016 | none | | | | **Missing.** |
| 11.017 | [#129](https://github.com/Enigmaticzain/szm_forge/pull/129) | `e681d18880ff6fb9199870666a0c3775b39a1c77` | blocked | blocked | No replay yet. |
| 11.018 | none | | | | **Missing.** |
| 11.019 | [#131](https://github.com/Enigmaticzain/szm_forge/pull/131) | `dcd4a3962bba8483516ec492a2023f64d39ba74c` | blocked | blocked | No replay yet. |
| 11.020 | [#140](https://github.com/Enigmaticzain/szm_forge/pull/140) | `83b79673a92c0458195471cb1410e180e658617d` | ready | refresh-evidence | Says ready without its brief's rows. See below. |
| 11.021 | [#127](https://github.com/Enigmaticzain/szm_forge/pull/127) | `d1f9712d56d5e6e1ea583c3817f1cf3ef03e8514` | blocked | blocked | No replay yet. |
| 11.022 | [#133](https://github.com/Enigmaticzain/szm_forge/pull/133) | `e222e421933f0ba4a26d34acf543528fa349df90` | blocked | blocked | No replay yet. |
| 11.023 | [#137](https://github.com/Enigmaticzain/szm_forge/pull/137) | `ed7aa796084a7408f96cbfb7069fde9740d80b12` | blocked | blocked | No replay yet. |
| 11.024 | [#128](https://github.com/Enigmaticzain/szm_forge/pull/128) | `61e63fbd4b5e9845c06f9162230f0c10a608c230` | blocked | blocked | No replay yet. |

Every value is in [set11_reconciliation.json](set11_reconciliation.json). To
refresh it (reads only, about 45 s):

```sh
python3 -B docs/reports/ops-readiness-2027-continuation/set11_reconciliation.py --json set11.json
```

## Duplicate assignments

In each pair the newer PR did the replay and the older one is a checkpoint
that stopped before it. This is a recommendation. The owner decides which PR
stays, and the others remain open until then.

| ID | Keep | Older PR | Before the older one is closed |
|---|---|---|---|
| 11.004 | #149 | #121 | Nothing to move. #149 holds its return as `return.prior-pr121.json` |
| 11.005 | #147 | #123 | Link #123 from #147 as history |
| 11.006 | #146 | #122 | Link #122 from #146. Replay #146 on the issued product, or have the integrator accept its base |
| 11.010 | #148 | #126 | Nothing to move. The comment on #126 already calls it superseded |

While both are open the dispatcher shows `reconcile` and keeps the batch open.

## Missing assignments

No PR carries one of these IDs in its title, open or closed. No return exists
on any of the 170 branches.

| ID | Work | Needs |
|---|---|---|
| 11.001 | Accept the bolted plate from a fresh installation | An independent product acceptance lead. It has 28 inputs, so it is the longest of the three. Its laptop part depends on the test package that expires on 17 January 2027 |
| 11.016 | Replay MuJoCo joints and mass | A MuJoCo reviewer. Input 10.017 |
| 11.018 | Replay attributed glTF previews | A glTF reviewer. Input 10.019 |

These are the first assignments to issue once ownership is active.

## Evidence problems

### #135 · 11.014

The return says `ready`. One check is `skip`: the request to Hugging Face,
which that environment cannot reach. A skipped check cannot be part of a
ready return. The rows `[C1]`, `[C2]`, `[C3]` and `[negative]` are missing.

**Repair.** Set the return to `working`. Move the live request to `remaining`
as an optional exclusion if the brief allows it, or run it where Hugging Face
is reachable. Fill the four rows from real runs.

### #140 · 11.020

The return says `ready` with 14 passing checks, but none of the four rows
from the brief is among them. It also replayed the head of PR #92
(`6d9b5a737`). That PR is still open and is not in the issued product, and it
has moved since, to `539b05b6a`. The results therefore describe different
code. The return itself names a missing issued product as the reason.

**Repair.** Set it to `working` and replay on `6515c4fb1`. If the work needs
#92, the integrator has to land that first.

### #148 · 11.010

- **C2 is not independent.** The brief asks a separate reviewer to read the
  dimensions. The return marks it `pass` with a second program run by the
  same agent, and `remaining` says that independent review is outstanding.
  The tools cannot detect this. A reviewer has to.
- **The `tooling` check fails** because `test_set_cycle.py` counts finished
  returns in the live reports (23 instead of 24). Main fails the same way with
  this return added. PR #154 passes, so merging it removes the failure. The
  patch on the #148 branch is then unnecessary.
- **It has no recorded ownership.** It is the only one of the 25 not in draft.

**Repair.** Set C2 to `not-run` and leave it for a different reviewer. After
activation, claim 11.010 for `arena/feb4a416-szm-forge` and stamp again.

## Other findings

- **11.008 has newer work without a PR.** `f98a8e269c6f503c14d715c1042dbce4721043a2`
  on `arena/432b2126-szm-forge` is blocked, with six passing checks, among
  them the offline inspector tests. #124 has not included it. The owner of #124 should
  merge it, as the comment there asks. Do not delete the branch.
- **An old blocker is still quoted.** Many blocked returns wait for a product
  revision that was not issued at the time (`product_sha=null`). It is
  `6515c4fb1` now. Those agents can start their replay.
- **#146 fails `verify-stack`** in the step that installs a C++ package. The
  push run on the same head passed, so repeat the job before changing code.

## Order of work

1. Review and merge #154 with the corrections of #155, then activate ownership.
2. Issue 11.001, 11.016 and 11.018.
3. Decide the four pairs.
4. Repair #135, #140 and #148, and include the 11.008 checkpoint in #124.
5. Resume the blocked PRs on `6515c4fb1`.
6. Each finished PR then needs a claim, a stamp and a different reviewer.
   The dispatcher issues 11B.001 when all 24 have returned.
