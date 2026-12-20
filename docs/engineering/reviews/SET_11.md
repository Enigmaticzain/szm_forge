# Set 11 recovery map · 20 December 2026

[Current plan](../../../agent_plans/README.md) · [How to record work](../../reports/README.md) · [Prior source map](SET_10.md) · [Linux package and measurements](../../reports/10B.001/progress.md)

This snapshot locates previous work. The dispatcher on current main determines what to run. **Continue the assigned ID even if an old checkpoint says to wait for a 10B receipt.** Check the latest branch head, review comments, local changes and outstanding checks before editing.

## Resume one worker

From the clean current main control checkout run the following, replacing the ID for other workers.

```sh
python3 -B scripts/plan.py --resume 11.001
```

Use the issued `product_sha` for the task worktree. The 20 original PRs share source base `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. The Linux artifact was built at `b820db30d80e690c9a2c93386ebfff835a00dc05`. The application source trees matched across these commits. Preserve the actual build ID for installed-package checks. Never substitute a PR head, a newer control checkout or a release approval for the worker base.

**11.001 may have a local-only report.** No remote ref or PR was visible for this tab at the snapshot. Check the original workspace before starting over. Preserve local edits and update any existing `docs/reports/11.001/return.json` in place. Push a checkpoint before switching agents. If a laptop is unavailable, finish the independent checks that can run and leave the specific hardware cases for the laptop reviewer.

## Reuse the existing submissions

At capture 17 returns said blocked and three were ready for review. All 20 PRs were drafts targeting main. Each PR link identifies the earlier submission. The short SHA records the snapshot. A blank history means no matching PR was found at capture. Always check for a newer return. Jobs 11.004–11.024 are report-only.

| Brief | Previous PR and head | Return | Next independent check |
|---|---|---|---|
| [11.001](../../../agent_plans/sets/11/11.001.md) | — | Check local work | Preserve any local checkpoint. Reopen the packaged plate and 10 mm witness. Check both M8 hands, dimensions, mass, mates, drawing and USD export. |
| [11.002](../../../agent_plans/sets/11/11.002.md) | — | Check local work | Connect the provider registry. Reimport owned USD, SDF and MJCF fixtures, deduplicate bytes, retain occurrences and reject a missing dependency. |
| [11.003](../../../agent_plans/sets/11/11.003.md) | [#134](https://github.com/Enigmaticzain/szm_forge/pull/134) · `6322ede5cd` | Blocked | Reuse the starter verifier and tests. Inspect F18 and F20–F28 on the pinned installation. Reject wrong identity, stale results, skipped mandatory steps and false solver success. |
| [11.004](../../../agent_plans/sets/11/11.004.md) | [#121](https://github.com/Enigmaticzain/szm_forge/pull/121) · `940d3da9fe` | Blocked | Confirm 90° pattern spacing, 40 to 45 mm pitch edit and one remaining item after suppression with stable IDs. |
| [11.005](../../../agent_plans/sets/11/11.005.md) | [#123](https://github.com/Enigmaticzain/szm_forge/pull/123) · `b67b346130` | Blocked | Measure 100 mm and 10 mm as 0.1 m and 0.01 m in USD. Confirm a 50 mm edit moves the same ID by 0.05 m. |
| [11.006](../../../agent_plans/sets/11/11.006.md) | [#122](https://github.com/Enigmaticzain/szm_forge/pull/122) · `e349578497` | Blocked | Edit and remove a mate. Reject wrong hand and orphan references. Check undo and reopened endpoint IDs and pose. |
| [11.007](../../../agent_plans/sets/11/11.007.md) | [#136](https://github.com/Enigmaticzain/szm_forge/pull/136) · `dec4ba3e1b` | Ready for review | Review the measured 110 mm combined span for boxes 100 mm apart. Check nonfinite placement refusal. |
| [11.008](../../../agent_plans/sets/11/11.008.md) | [#124](https://github.com/Enigmaticzain/szm_forge/pull/124) · `ad55d5ce48` | Blocked | Exercise CAD both connected and disconnected. Verify health, active document, freshness and suppression of stale responses. |
| [11.009](../../../agent_plans/sets/11/11.009.md) | [#138](https://github.com/Enigmaticzain/szm_forge/pull/138) · `fa1fd7674c` | Blocked | Recover the last valid revision after corruption or interruption. Reject delayed output from an older revision. |
| [11.010](../../../agent_plans/sets/11/11.010.md) | [#126](https://github.com/Enigmaticzain/szm_forge/pull/126) · `b8a568d2a9` | Blocked | Read the second STEP export independently. Verify 100 × 60 × 6 mm, 9 mm hole and 35,618.296493 mm³ within the brief’s tolerances. |
| [11.011](../../../agent_plans/sets/11/11.011.md) | [#139](https://github.com/Enigmaticzain/szm_forge/pull/139) · `252e5a0b59` | Blocked | Exercise mesh fallback with the exact kernel absent. Confirm an occupied port cannot impersonate the CAD sidecar. |
| [11.012](../../../agent_plans/sets/11/11.012.md) | [#130](https://github.com/Enigmaticzain/szm_forge/pull/130) · `d3a2d5fec6` | Blocked | Change the BOM total from 15.6 to 10.5 g. Remove density and confirm no complete total is presented. |
| [11.013](../../../agent_plans/sets/11/11.013.md) | [#132](https://github.com/Enigmaticzain/szm_forge/pull/132) · `888a11000c` | Blocked | Verify 1,440 RPM at ratio 6 gives 240 RPM. Confirm 360 RPM at 32 teeth and unchanged state on cancel. |
| [11.014](../../../agent_plans/sets/11/11.014.md) | [#135](https://github.com/Enigmaticzain/szm_forge/pull/135) · `4f58509427` | Ready for review | Compare the pinned manifest digest with #141. Separate live metadata, offline fixtures and unavailable payload rights. |
| [11.015](../../../agent_plans/sets/11/11.015.md) | [#125](https://github.com/Enigmaticzain/szm_forge/pull/125) · `6dba3c247a` | Blocked | Verify USD hierarchy, transforms and instances against an independent reader within 0.01 mm. |
| [11.016](../../../agent_plans/sets/11/11.016.md) | — | Check local work | Verify MuJoCo tip travel from (100, 0) to (0, 100) mm within 0.01 mm and count mass once. |
| [11.017](../../../agent_plans/sets/11/11.017.md) | [#129](https://github.com/Enigmaticzain/szm_forge/pull/129) · `e681d18880` | Blocked | Check the SDF 0.1 m offset after a 90° rotation. Distinguish visual, collision and inertia data and report missing fields. |
| [11.018](../../../agent_plans/sets/11/11.018.md) | — | Check local work | Measure a 0.1 m glTF node at scale 2 as 200 mm. Keep attribution and prevent preview-only simulation. |
| [11.019](../../../agent_plans/sets/11/11.019.md) | [#131](https://github.com/Enigmaticzain/szm_forge/pull/131) · `dcd4a3962b` | Blocked | Reject unknown nested permissions. Refresh notices on replacement and invalidate cache on changed bytes. |
| [11.020](../../../agent_plans/sets/11/11.020.md) | [#140](https://github.com/Enigmaticzain/szm_forge/pull/140) · `83b79673a9` | Ready for review | Verify 2.7 g at 2,700 kg/m³. Removing engineering material must leave mass unknown despite the texture. |
| [11.021](../../../agent_plans/sets/11/11.021.md) | [#127](https://github.com/Enigmaticzain/szm_forge/pull/127) · `d1f9712d56` | Blocked | Match both gripper catalogues to provider, revision, package and rights. Flag conflicting IDs. |
| [11.022](../../../agent_plans/sets/11/11.022.md) | [#133](https://github.com/Enigmaticzain/szm_forge/pull/133) · `e222e42193` | Blocked | Compare installed binary and UI to the trusted build. Exercise stale UI, wrong build ID, corrupt bytes and rollback. |
| [11.023](../../../agent_plans/sets/11/11.023.md) | [#137](https://github.com/Enigmaticzain/szm_forge/pull/137) · `ed7aa79608` | Blocked | Recheck #142 under pinned conditions. Record isolated cold, warm and cancellation results. A 1 ms limit must fail. |
| [11.024](../../../agent_plans/sets/11/11.024.md) | [#128](https://github.com/Enigmaticzain/szm_forge/pull/128) · `61e63fbd4b` | Blocked | Review interrupted-save recovery and the proposed autosave test from #142. Missing resource fields must fail the budget check. |

## Complete the combined review once

After all 24 workers return or stop, give `python3 -B scripts/plan.py --set 11B` to one integrator. Use the [11B instructions](../../../agent_plans/sets/11B/11B.001.md). Match every [10B replay row](../../../agent_plans/sets/10B/10B.001.md#independent-replays-for-this-set) to an observed result or a named residual check. Include the measured assistant mass, selective invalidation and contact geometry alongside the plate checks. Reuse valid evidence. Repeat changed, missing or disputed cases on the combined candidate. Confirm the asset registry, installed build and hardware limits separately.

A merged ready integration return supplies the next development base. Refresh current main and run `python3 -B scripts/plan.py --next`. Keep unresolved qualification and independent review visible. An issued development revision grants no product acceptance or release authorization.
