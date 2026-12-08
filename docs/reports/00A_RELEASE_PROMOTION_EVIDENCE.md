# 00A — Release Promotion Evidence

## Candidate and scope

- Approved base: `4e63a8acadf881d2f556aff6be06f7390061c907`
- Candidate branch: `feat/roadmap-00a-06a`
- Candidate source commit: `1a3a543c9908e319a00b8cff5b80e767a34a42cf`
- Implementation commit: `c576f45de63a7c9958090d330c876a49cf77a99c`
- Release-safe regression-test correction: `1a3a543c9908e319a00b8cff5b80e767a34a42cf`

The candidate is isolated from `main`. No merge to `main`, version tag, or GitHub
Release was created. Candidate verification is not a production release.

## Baseline gates

All listed runs completed successfully at the approved base SHA:

| Gate | Run |
| --- | --- |
| Full App Build & Release | [47795983840](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795983840) |
| Verify Engineering Stack | [47963656537](https://github.com/Enigmaticzain/szm_forge/actions/runs/47963656537) |
| SZM Forge Integration Checks | [47963656717](https://github.com/Enigmaticzain/szm_forge/actions/runs/47963656717) |
| Plan 04 Physics Validation | [47963656697](https://github.com/Enigmaticzain/szm_forge/actions/runs/47963656697) |
| SZM Forge Pipeline | [47963656487](https://github.com/Enigmaticzain/szm_forge/actions/runs/47963656487) |

## Candidate validation

| Gate | Result |
| --- | --- |
| Verify Engineering Stack at `c576f45de63a7c9958090d330c876a49cf77a99c` | Success: [48060857423](https://github.com/Enigmaticzain/szm_forge/actions/runs/48060857423) |
| Integration Checks at `c576f45de63a7c9958090d330c876a49cf77a99c` | Failed because the new native safety test segfaulted in Release: [48060857459](https://github.com/Enigmaticzain/szm_forge/actions/runs/48060857459) |
| Full App Build & Release at `c576f45de63a7c9958090d330c876a49cf77a99c` | Build, UI, and Python steps passed; CTest found the same native test segfault. Packaging and app smoke steps were consequently skipped: [48061000552](https://github.com/Enigmaticzain/szm_forge/actions/runs/48061000552) |
| Integration Checks at `1a3a543c9908e319a00b8cff5b80e767a34a42cf` | Success, including integrated checks: [48070957981](https://github.com/Enigmaticzain/szm_forge/actions/runs/48070957981) |
| Full App Build & Release at `1a3a543c9908e319a00b8cff5b80e767a34a42cf` | Success: build, CTest, desktop smoke, bundle/AppImage packaging, packaged-AppImage smoke, and artifact upload all passed: [48071469780](https://github.com/Enigmaticzain/szm_forge/actions/runs/48071469780) |

The successful full-build run executed the workflow's build/test gates,
including `npm run build`, `npm test`, `npm run test:e2e`,
`python -m pytest ai_service/tests -q --tb=short`,
`cmake --build build-final --parallel`,
`ctest --test-dir build-final --output-on-failure`, and desktop/AppImage smoke
launches via `scripts/smoke_desktop_linux.sh`.

The first full-build dispatch for the corrected commit passed the abbreviated
SHA `1a3a543c9` as the workflow's checkout ref and failed at checkout:
[48070976134](https://github.com/Enigmaticzain/szm_forge/actions/runs/48070976134).
The run listed above was dispatched with the full 40-character commit SHA.

## Local release regression check

The Release CTest crash came from placing state-changing calls inside C++
`assert` expressions. `NDEBUG` removes those expressions in Release builds.
The test now uses an always-evaluated requirement macro that reports a failure
and exits nonzero.

Command:

```sh
cmake -S /mnt/D/projects/szm-forge-00a-06a \
  -B /tmp/szmforge-00a-native -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/szmforge-00a-native \
  --target test_ai_observation_safety --parallel 2
ctest --test-dir /tmp/szmforge-00a-native \
  -R '^test_ai_observation_safety$' --output-on-failure
```

Result: `1/1` test passed using GCC 13 and the repository's MockOpenCV stubs.
This verifies the regression-test behavior; it does not demonstrate actual
viewport capture.

## Process notes and limitations

- Only the isolated feature branch was pushed; the source commit's upstream
  counts were `0 ahead / 0 behind`.
- The full candidate workflow succeeded and uploaded its build artifacts.
  The workflow's GitHub Release step is tag-only and was skipped; no release
  tag or production release was created.
- The full repository status scan was slow but eventually returned no entries
  before this evidence document was added.
- The expected `agent_plans/roadmap_2026-12-07/` package was not present in this
  worktree. The approved task plan and available `agent_plans/roadmap_2026-12-06/`
  materials were used; the revised roadmap documents had been reviewed from
  their designated GitHub revision earlier in the task.
- Code Review Graph was empty for this worktree; an incremental build attempt
  timed out. Its lack of graph results is not treated as evidence of no impact.
