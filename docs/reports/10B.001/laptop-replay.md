# 10B.001 · Laptop replay from PR #114

**Partial evidence. Independent review remains open.** [PR #114](https://github.com/Enigmaticzain/szm_forge/pull/114) records this run, also carried by [PR #115](https://github.com/Enigmaticzain/szm_forge/pull/115). The observations below come from the [original report revision](https://github.com/Enigmaticzain/szm_forge/commit/d64e42f2f38e0590325cbe67de8cb5ca1121f922). Private paths and host identifiers have been omitted. The original author used Copilot SDK in VS Code. Private logs cannot serve as shared proof. Resume from [progress.md](progress.md).

## What the laptop agent observed

| Area | Reported observations |
|---|---|
| Host | Linux x86_64, Intel Mesa HD Graphics 4400 (HSW GT2). The FUSE mount failed during socket setup. The agent extracted the verified AppImage with `--appimage-extract` and launched AppRun in a disposable profile. The mounted launch remains untested. |
| Identity | All three pinned file checks passed. Native and candidate ID `b820db30d80e690c9a2c93386ebfff835a00dc05`. Workshop digest `5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0`. The verifier returned `verified`. |
| Installation | Moved archive install, alternate bytes, corrupt archive refusal and rollback passed. Identity JSON, reinstall log and checksum output were kept locally. |
| Mixed units | `open-example.spec.ts` ran against the extracted build’s embedded HTTP UI. The agent reported 100 mm and 10 mm objects, a 50 mm move on the metre-tagged cube, stable IDs and dimensions after reopen, cancel and corrupt-sample recovery. The served STEP and fixture both hashed to `469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a`. |
| Gearbox | `gearbox-study.spec.ts` reported 240 RPM initially, 360 RPM at 32 teeth, 180 RPM with 720 input RPM, and 57/38 N·m under displayed assumptions. Invalid efficiency was rejected. Returning to 95% restored results. Revision and ID persisted after reopen. |

## What remains open

The submitted JSON marked 10.002, 10.003 and 10.023 as passing. These reports lack the full independent controls listed in [10B.001](../../../agent_plans/sets/10B/10B.001.md#independent-replays-for-this-set). The other 21 rows were explicitly open, including the partial gearbox replay for 10.014. Machine-specific resource measurements, supplier rights and live NVIDIA access remain unverified. Preserve the distinction between live provider access and offline fixture results.

The [working draft](draft.json) retains the observations with all pass flags false and blank signoff fields. The [source map](../../engineering/reviews/SET_10.md) restores the PR head references for 10.008, 10.015, 10.016 and 10.023. The 10.005 replacement points to the receiving product because the original return was blocked. Record the actual reviewed source of each replay before issuing a final receipt.
