# 10B.001 · Verify the merged Linux candidate

**The open checks now belong to the [Set 11 workers and 11B integrator](../../engineering/reviews/SET_11.md).** Continue on the development revision issued by current main. Use this page for evidence and replay instructions. No 10B receipt is needed to start Set 11.

[PR #114](https://github.com/Enigmaticzain/szm_forge/pull/114) contributed a [partial laptop replay](laptop-replay.md), also included in [PR #115](https://github.com/Enigmaticzain/szm_forge/pull/115). The [draft](draft.json) preserves the original 24 rows. Three had reported passes and 21 were open. All 24 still require independent verification for formal acceptance.

## Additional submissions · 20 December 2026

- [PR #141](https://github.com/Enigmaticzain/szm_forge/pull/141) · [Checkpoint](https://github.com/Enigmaticzain/szm_forge/blob/9235474ba9ed46b4ebb498e1280dea40a8982bee/docs/reports/10B.001/return.json). The agent reported a successful pinned installer, identity and rollback run. One live NVIDIA packaging manifest was retrieved. Payload access and redistribution remained locked. Preserve the permission boundary in 11.014 and the installer evidence in 11.022.
- [PR #142](https://github.com/Enigmaticzain/szm_forge/pull/142) · [Diagnostic run](https://github.com/Enigmaticzain/szm_forge/blob/b5b51e9d03be273d7362a33269456083bb12b0f8/docs/reports/10B.001/progress.md). Eight resource limits passed with a substituted Playwright version and mesh-only CAD. The run reported 19 browser passes and three skips. 11.023 and 11.024 must distinguish these diagnostics from pinned exact CAD results. Review the proposed autosave test with 11.001 before integrating. The required return was missing at capture.

## Reference build

| What to use | Exact reference |
|---|---|
| Reviewed inputs | [24 returns and source revisions](../../engineering/reviews/SET_10.md) from the Set 9 receiving base `3cf23cb9059df6066145b50d64f2f23224df7cdf` |
| Product tested by CI | `b820db30d80e690c9a2c93386ebfff835a00dc05` |
| Integrated on main | [#111](https://github.com/Enigmaticzain/szm_forge/pull/111) at `e52f2bb38d4e3036807562b2a22723689416715a` with an identical file tree. Includes #110, the mixed-unit fix from #109 and the plan from #112. |
| Package | [Download Linux x86_64](https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011/artifacts/17266345051) · [Build log](https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011/job/155425659525) · [Offline measurements](https://github.com/Enigmaticzain/szm_forge/actions/runs/50378905011/artifacts/17264208662) |
| Archive SHA-256 | `b4e4c1a6b27f3aee1590c71d85a8c5e57729e683e6362904b38ebd4e322003bd` for the tar.gz |
| AppImage SHA-256 | `1fa74423a9aa56c2812d77531769bc00b4cdf0fa6f4c6544d3f2fc62ae9cf072` |
| Workshop UI digest | `5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0` using sha256-tree-v1 |

## Verify the package on the reference laptop

Start in a clean control checkout of main with full history. Use Linux x86_64, Python 3.12, GitHub CLI and the desktop runtime dependencies in the [tested workflow](https://github.com/Enigmaticzain/szm_forge/blob/b820db30d80e690c9a2c93386ebfff835a00dc05/.github/workflows/full-build-release.yml). Check open integration PRs and the latest return before continuing. Keep the daily installation intact.

```sh
git fetch --no-tags origin main
git merge --ff-only origin/main
python3 -B scripts/plan.py --check
python3 -B scripts/plan.py --resume 11.001
```

Use your own ID in place of 11.001. Keep the worker branch at its issued base. For package replay use the **combined product** pinned above. The [replay script](replay.sh) downloads both packages into a private folder, verifies all three file digests before launch and tests identity, reinstall, damaged bytes and rollback. Keep its output directory private.

```sh
bash docs/reports/10B.001/replay.sh
```

If GitHub CLI cannot fetch the artifact, use the signed-in download link above. Extract the ZIP and pass the directory containing the three files to `bash docs/reports/10B.001/replay.sh "$EXTRACTED"`. GitHub lists the package expiry as **17 January 2027 at 20:43 UTC**. After expiry, an existing copy must pass the same trusted digest checks. If no such copy survives, request a reviewed full build on the exact product SHA with tests and AppImage enabled. Verify the actual checkout, embedded ID, clean UI digest and new artifact checksums independently. Update the pins and replay evidence together through review before using replacement bytes. Never derive expected values from an unverified download.

## Complete the missing evidence

Follow [all 24 independent replay specifications](../../../agent_plans/sets/10B/10B.001.md#independent-replays-for-this-set) including every negative case. Use a clean profile outside the source tree. Check the installed build identifier and avoid dev servers and stale services. Record OS, GPU, driver, memory, free space, exact commands, measurements, exit codes and sanitized evidence links.

| Returns | What to verify next |
|---|---|
| 10.001–10.003 | Offset pattern, persistent IDs and BOM. Export both M8 hands and a 100 mm block as 0.1 m in USD. Recheck 200 mm separation, +150 mm displayed and +0.150 m stored. Try malformed input and a missing exact kernel. |
| 10.004–10.009 | Measured assistant response, replacement mate, pose and world bounds, live and disconnected CAD, both thread hands on the solid, and interruption recovery. |
| 10.010–10.014 | Trigger a starter failure, compare double STEP readback with mesh fallback, test migration, selective invalidation, contact geometry, the 10.5 g BOM, unknown density and gearbox persistence. |
| 10.015–10.022 | Independently replay every adapter and rights check. Keep offline fixtures, permitted live access and supplier qualification separate. Record unavailable providers and any resulting unmet criterion. |
| 10.023–10.024 | Require stale UI, changed bytes and wrong SHA to fail. Compare the laptop resource results with the [prior benchmark](../7.002/README.md). Reject skipped workloads, missing fields, online execution and a 1 ms cold-start budget. |

## Replay the AppImage and budget checks

Use a separate disposable checkout at the build commit solely for this benchmark. Leave your worker checkout intact. Prepare Node 22, `npm ci` in `new ui`, Playwright Chromium, and a dedicated Python 3.12 environment with `cad_service/requirements-test.txt` and pytest as in the tested workflow. Check the resource policy before any large installs. Set `REPLAY` to the private directory printed by the successful replay and `CAD_PYTHON` to the absolute interpreter path. Start with default benchmark limits and no network-isolation overrides. The smoke test uses the verified AppImage in extraction mode, so a FUSE mount failure remains a separate limitation.

```sh
(
  set -eu
  TESTED=b820db30d80e690c9a2c93386ebfff835a00dc05
  test "$(git rev-parse HEAD)" = "$TESTED"
  test -z "$(git status --porcelain)"
  IMAGE="${REPLAY:?}/download/SZM_Forge-x86_64.AppImage"
  printf '%s  %s\n' 1fa74423a9aa56c2812d77531769bc00b4cdf0fa6f4c6544d3f2fc62ae9cf072 "$IMAGE" | sha256sum -c -
  chmod u+x "$IMAGE"
  OUT=$(mktemp -d "$REPLAY/bench.XXXXXXXX")
  echo "Private benchmark output: $OUT"
  "${CAD_PYTHON:?}" -B -m pytest -q -p no:cacheprovider scripts/test_bench_profile.py
  APPIMAGE_EXTRACT_AND_RUN=1 SZM_CAD_TEST_PYTHON="$CAD_PYTHON" SZM_REQUIRE_EXACT=1 \
    SZM_SMOKE_BENCH_OUT="$OUT" SZM_SMOKE_BENCH_ENFORCE=1 SZM_SMOKE_ARTIFACT_REVISION="$TESTED" \
    bash scripts/smoke_desktop_linux.sh "$IMAGE"
  bash scripts/smoke_desktop_linux.sh --bench-gate "$OUT/bench.json"
  status=0
  SZM_SMOKE_BENCH_MAX_COLD_MS=1 bash scripts/smoke_desktop_linux.sh --bench-gate "$OUT/bench.json" >"$OUT/control.log" 2>&1 || status=$?
  test "$status" -eq 1
  grep -F '[FAIL] cold_ready_ms:' "$OUT/control.log"
)
```

If isolation, the exact CAD service, a required workload or the negative control fails, record the first failure and keep the row open. The smoke suite covers automation. Also launch the verified package separately, save, quit, reopen and export the bolted plate. Record whether the mounted AppImage or extracted AppRun was exercised.

## What CI already measured

| Area | Observed on the tested product |
|---|---|
| Native and CAD | 15 CTest cases passed. Exact CAD passed 224 tests. Mesh CAD passed 219 with five skips. |
| Browser | Workshop, native and AppImage each passed 19 cases. The three dashboard cases skipped in those contexts passed on the extracted portable web stack. |
| Offline AppImage | 1,013 ms cold and 1,018 ms warm readiness. Scene frame p95 was 16.7 ms. Eight mounts took 5.56 ms. The measured plate was 0.0001 m³. Cancellation took 53.41 ms. The saved fixture reopened. |
| Machine editing | The gearbox stayed at 240 RPM after cancel and reached 360 RPM at 32 teeth. The reopened bill of materials measured 10.5 g. Unknown density withheld the complete total. |
| Installation | The workflow retrieved the uploaded artifact, compared the bytes, verified identity and passed moved-archive reinstall, alternate bytes, corruption refusal and rollback. |
| Limits | These timings describe the GitHub runner. The unavailable optional FEA solver returned 503. NVIDIA access was blocked in the integration environment. Neither supplies engineering or supplier qualification. |

## Current-main replay checkpoint · 20 December 2026

**Pinned package replay passed its scoped installer and identity checks; acceptance remains open.** From a clean current-main worktree, `bash docs/reports/10B.001/replay.sh` exited 0 on Linux x86_64. Artifacts from run `50378905011` matched the pinned SHA-256 values for the tar.gz (`b4e4c1a6b27f3aee1590c71d85a8c5e57729e683e6362904b38ebd4e322003bd`), checksum sidecar (`dbed09d50283add15b67f79ebbcf458552b03ff51715a37d607cf9238ccd9f6e`) and AppImage (`1fa74423a9aa56c2812d77531769bc00b4cdf0fa6f4c6544d3f2fc62ae9cf072`). The identity verifier returned `verdict=verified` for candidate/binary `b820db30d80e690c9a2c93386ebfff835a00dc05` and the declared `new ui` tree digest `5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0`. The private installer smoke passed moved-archive installation, idempotent reinstall, checksum refusal for altered archive bytes, acceptance of a separately re-hashed dashboard variant, refusal to activate a subsequently corrupted installed release, rollback to the original release and its SHA-256 manifest. No package or raw log was committed.

This adds supporting evidence only for the package/install portions of 10.002 and 10.023. Interactive M8/USD export, malformed-project recovery, missing-kernel behavior, stale-UI and wrong-candidate negative controls, the exact CAD/STEP workflow and the full laptop resource suite remain open. The replay used the host's Python 3.14; it does not satisfy the separate Python 3.12 CAD benchmark setup.

**Pinned SimReady manifest resolved on current main; rights remain unknown.** `resolve_nvidia_bearing` fetched only the pinned 572-byte packaging JSON anonymously and verified revision `653d91e182011f357cf1644013cc94ddf194d349`, SHA-256 `6aed0e20835b00224abee149ed629ed1ff318e72a51416d8a5f4addb3cc72e09`, package `simready.hf.nvidia.simready-assets.consumable_bearing_ball_a01.2026.10.08_234656699329` and declared license `CC-BY-4.0`. It returned `status=locked`; view and redistribution rights are `unknown`, every eligibility flag is false, and BOM/root/dependency payloads were not fetched. The offline adapter suite passed 33 tests with pytest 8.3.5 under Python 3.14 using a temporary test environment. This verifies adapter behavior, not supplier rights, and does not close 10.015. `python3 -B scripts/plan.py --check` passed on current main: 252 worker assignments, 57 worker batches and 48 integration handoffs.

**Extracted package UI replay · partial workflow evidence.** The pinned extracted `b820db30d80e690c9a2c93386ebfff835a00dc05` package launched on `127.0.0.1:8000` in a private profile. The UI identified itself with build `UI b820db30d`. In the Geometry module, spawning a 100 mm box produced `Box 3 · 100.0 × 100.0 × 100.0 mm · mm` and the editor showed exact dimensions of `100.0 × 100.0 × 100.0`. Browser reload retained the project as `3 PARTS LIVE` / `Mixed-Unit Example`, but this host exposed no WebGL context and the CAD kernel returned HTTP 503, so volume/mass and USD/STEP export were unavailable. The export click produced no download in this environment. This is explicit partial evidence for UI persistence and missing-capability handling, not proof of 10.002, 10.003 or exact exchange acceptance.

## Tests and fixes to preserve

- [The second package run](https://github.com/Enigmaticzain/szm_forge/actions/runs/50375494042) failed the full desktop smoke and benchmark control. The AppImage step was skipped. Use the later successful run above for package evidence. The native assembly view also needs the saved CAD bore list. Its unavailable warning collided with a global alert check for file recovery. Require a real document-list response, verify the local-only route rejects a foreign origin, then check the corruption alert inside the file dialog and confirm saved parts survive.

- For #111 use the full build that matches the latest tested head. [The original run](https://github.com/Enigmaticzain/szm_forge/actions/runs/50371989056) passed the Workshop, Python, C++ and CTest stages but failed before packaging. The benchmark sent metre coordinates to a sketch endpoint whose default is millimetres. Its 200 × 100 × 5 mm plate measured 1e-10 m³. Explicit metre units on both sketches and depths restored 0.0001 m³ for the plate and about 2.50053e-7 m³ for each of eight circular mounts using the native extrusion code. Retain the original volume tolerances.
- All 96 local adapter tests passed with the pinned Gazebo gear definition. No third-party payload was committed. The public SimReady bearing metadata request returned HTTP 403 in the integration environment and the adapter returned locked/provider_unavailable. Compare that observation with the later live manifest result in #141. Never use an offline sample as live-provider evidence.

- The initial mesh job expected exact OpenCascade output. Both mesh workflows now require mesh integration. The desktop replay still requires the exact reader. A stale listener on port 8010 now blocks the test.
- The local mesh CAD suite passed 219 tests with five skips. The corrected mesh bill of materials test retained 10.5 g after reopen and withheld the total without density.
- The previous identity reader looked for a legacy frontend path. The integrated writer records the clean build UI tree. The native marker, UI path and digest are checked offline. All 25 local identity tests passed, including a stale JavaScript rejection. A compiled resolver probe verified a small test archive.

## Record the review

1. Record the measured evidence, skipped checks and next owner in the [assigned worker return](../README.md). Keep private logs outside Git. Attach sanitized evidence and source revisions.
2. The 11B integrator reconciles [all 24 prior review rows](../../../agent_plans/sets/10B/10B.001.md#independent-replays-for-this-set) against the [Set 11 recovery map](../../engineering/reviews/SET_11.md) on the combined revision. Retain unresolved limits, independent replay results and reviewer identity. Verify the actual package again if product files change.
3. Preserve the 10B draft until formal review is complete. Publish a formal receipt only with measured evidence and actual independent review. Development continues through the normal batch sequence. Leave the release-owner ledger untouched.
