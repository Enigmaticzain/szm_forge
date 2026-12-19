# 10B.001 · Verify the merged Linux candidate

**Perform with AI on your laptop.** The integration and Linux CI replay have passed. Reuse this download. The remaining work is the independent local check and the handoff for the three Set 11 agents. Keep this assignment open until all mandatory evidence is available.

| What to use | Exact reference |
|---|---|
| Reviewed inputs | [24 returns and source revisions](../../engineering/reviews/SET_10.md) from the Set 9 receiving base `3cf23cb9059df6066145b50d64f2f23224df7cdf` |
| Product tested by CI | `b820db30d80e690c9a2c93386ebfff835a00dc05` |
| Integrated on main | [#111](https://github.com/Enigmaticzain/szm_forge/pull/111) at `e52f2bb38d4e3036807562b2a22723689416715a` with an identical file tree. Includes #110, the mixed-unit fix from #109 and the plan from #112. |
| Package | [Download Linux x86_64](https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011/artifacts/17266345051) · [Build log](https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011/job/155425659525) · [Offline measurements](https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011/artifacts/17264208662) |
| Archive SHA-256 | `b4e4c1a6b27f3aee1590c71d85a8c5e57729e683e6362904b38ebd4e322003bd` for the tar.gz |
| AppImage SHA-256 | `1fa74423a9aa56c2812d77531769bc00b4cdf0fa6f4c6544d3f2fc62ae9cf072` |
| Workshop UI digest | `5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0` using sha256-tree-v1 |

## Run the laptop check

Use a clean Linux x86_64 checkout with full Git history, Python 3.12, GitHub CLI and the desktop runtime dependencies. Preserve the daily installation. The [replay script](replay.sh) uses a private temporary directory, checks all three file digests before launching any downloaded code, verifies the compiled ID and UI digest, then repeats the isolated reinstall, corruption refusal and rollback. It never publishes a decision.

```sh
git fetch --no-tags origin main
git merge --ff-only origin/main
python3 -B scripts/plan.py --check
bash docs/reports/10B.001/replay.sh
```

If GitHub CLI cannot download the artifact, use the linked GitHub ZIP while signed in. Extract it and pass the directory containing the three files to `bash docs/reports/10B.001/replay.sh /absolute/path/to/extracted-files`. GitHub currently lists expiry on 17 January 2027. After expiry, rebuild the exact tested SHA through the full workflow with tests and AppImage enabled. Re-establish its own digests and replay evidence before updating the pin. Never replace expected hashes with values copied from an unverified download.

Then launch the verified AppImage from the private download folder with a disposable profile. Verify the displayed commit and save, quit, reopen and export the bolted plate. Check M8 handedness, mixed units, recovery, the live CAD inspector and service-off behavior. Repeat the [individual checks](../../../agent_plans/sets/10B/10B.001.md#independent-replays-for-this-set) with a separate reviewer. Keep a sanitized record of machine, test commands, outputs, negative cases and limitations. Where a real provider is unavailable, report that limitation separately from an offline pass.

## What CI already measured

| Area | Observed on the tested product |
|---|---|
| Native and CAD | 15 CTest cases passed. Exact CAD passed 224 tests. Mesh CAD passed 219 with five skips. |
| Browser | Workshop, native and AppImage each passed 19 cases. The three dashboard cases skipped in those contexts passed on the extracted portable web stack. |
| Offline AppImage | 1,013 ms cold and 1,018 ms warm readiness. Scene frame p95 was 16.7 ms. Eight mounts took 5.56 ms. The measured plate was 0.0001 m³. Cancellation took 53.41 ms. The saved fixture reopened. |
| Machine editing | The gearbox stayed at 240 RPM after cancel and reached 360 RPM at 32 teeth. The reopened bill of materials measured 10.5 g. Unknown density withheld the complete total. |
| Installation | The workflow retrieved the uploaded artifact, compared the bytes, verified identity and passed moved-archive reinstall, alternate bytes, corruption refusal and rollback. |
| Limits | These timings describe the GitHub runner. The unavailable optional FEA solver returned 503. NVIDIA access was blocked in the integration environment. Neither supplies engineering or supplier qualification. |

## Tests and fixes to preserve

- [The second package run](https://github.com/Enigmaticzain/szm_forge/actions/runs/50375494042) passed the corrected benchmark. The native assembly view also needs the saved CAD bore list. Its unavailable warning collided with a global alert check for file recovery. Require a real document-list response, verify the local-only route rejects a foreign origin, then check the corruption alert inside the file dialog and confirm saved parts survive.

- For #111 use the full build that matches the latest tested head. The original run 50371989056 passed the Workshop, Python, C++ and CTest stages but failed before packaging. The benchmark sent metre coordinates to a sketch endpoint whose default is millimetres. Its 200 × 100 × 5 mm plate measured 1e-10 m³. Explicit metre units on both sketches and depths restored 0.0001 m³ for the plate and about 2.50053e-7 m³ for each of eight circular mounts using the native extrusion code. Retain the original volume tolerances.
- All 96 local adapter tests passed with the pinned Gazebo gear definition. No third-party payload was committed. The public SimReady bearing metadata request returned HTTP 403 in the integration environment and the adapter returned locked/provider_unavailable. Repeat the single-manifest request from an eligible host. Never use an offline sample as live-provider evidence.

- The initial mesh job expected exact OpenCascade output. Both mesh workflows now require mesh integration. The desktop replay still requires the exact reader. A stale listener on port 8010 now blocks the test.
- The local mesh CAD suite passed 219 tests with five skips. The corrected mesh bill of materials test retained 10.5 g after reopen and withheld the total without density.
- The previous identity reader looked for a legacy frontend path. The integrated writer records the clean build UI tree. The native marker, UI path and digest are checked offline. All 25 local identity tests passed, including a stale JavaScript rejection. A compiled resolver probe verified a small test archive.
- Complete every row in [10B.001](../../../agent_plans/sets/10B/10B.001.md). Resolve review comments, test the downloaded package on a clean profile, measure offline budgets and demonstrate rollback. Confirm the reviewed product is part of main and repeat on the receiving revision if product files changed.

## Advance to Set 11

Run `python3 -B scripts/plan.py --template 10B`. Use the Set 9 base above, the tested product for both `product` and `package.built_from`, and the tar.gz digest for `package.sha256`. The replay URL must include independent laptop results. Record the receiving commit for any replacement repair. Resolve failures before setting any pass flag. Publish the reviewed `docs/reports/10B.001/handoff.json` through an evidence PR. Keep the release-owner ledger separate.

From refreshed main, `python3 -B scripts/plan.py --next` should issue **11.001, 11.002 and 11.003** on one working revision. Give each ID to a separate agent. Run `--set 11B` after their returns.
