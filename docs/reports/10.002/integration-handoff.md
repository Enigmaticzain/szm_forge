# 10.002 integration handoff — publication candidate, not release certification

- **Date:** 2026-12-18 (UTC)
- **Branch:** `arena/e6a59288-szm-forge`
- **Integrated base:** `3cf23cb9059df6066145b50d64f2f23224df7cdf` (`origin/main`, Set 9)
- **Pre-alignment snapshot:** `261a1de03e6ca4b6011c03dc274ceebaabc72aac`
- **Recovery stash:** `stash@{0}` (`backup before aligning arena branch with origin main`)

## Status and scope

The saved work was fast-forwarded onto the updated Set 9 base and the 28 textual conflict hunks in nine files were resolved. The remaining delta preserves residual prior-set work recorded in `docs/reports/6.002/`, `7.002/`, `7.003/`, `8.001/`, and `8.002/`; it is not a claim that 10.002 is complete. Generated frontend `dist` changes and the generated-dist example deletion are intentionally excluded.

No acceptance record, qualification record, owner record, shared `main` branch, or existing pull request was changed by this handoff. Further 10.002 implementation outside the four paths declared in `agent_plans/sets/10/10.002.md` must be submitted as a proposed diff in this directory.

Semantic integration corrections retained the recovery diagnostics required by the saved project-file regression and removed duplicate blocks introduced while combining the two sides. The inspector callback now accepts the existing nullable material-density representation while retaining its explicit fallback; this repairs the prior 6.002 work's TypeScript checking, not a new 10.002 feature.

## Validation performed

Validation used a detached worktree at `/tmp/szm-integrated-review`, based on the integrated base above, with the aligned patch and all 38 untracked source/evidence files applied. Separate Python and Node dependencies were installed there.

| Check | Result |
| --- | --- |
| CAD tests excluding `tests/test_cad_plate_hole.py` | **97 passed, 8 skipped, 328 subtests passed** |
| `new ui` Vitest | **53 files / 400 tests passed** |
| `new ui` `npx tsc --noEmit` | **Passed** |
| `new ui` production build | **Passed** (Vite single-file output) |
| `webui` production build | **Passed** |
| `webui/backend` Jest | **12 tests passed** |
| Python compilation, shell syntax, conflict-marker scan, `git diff --check` | **Passed** |
| Playwright discovery | **18 tests in 9 files discovered; not executed** |

A full mesh-only CAD invocation also ran `tests/test_cad_plate_hole.py`: **14 failed, 100 passed, 17 skipped, 328 subtests passed**. Every failure reports `Datum-referenced plates require the OpenCascade backend`; this host has the mesh-only environment and no usable OpenCascade/`libGL` runtime. A separate detached control at the unmodified `origin/main` reproduced the same failures in the representative upstream-missing-input and bad-hole-edit cases, so these are baseline environment failures rather than a newly introduced regression. Those exact-kernel tests are not counted as passing or as a successful exact-geometry gate. The non-plate run above is the applicable mesh-only regression result, not exact-kernel certification.

Playwright browser installation was attempted but failed with `ECONNRESET` while downloading Chrome for Testing from `cdn.playwright.dev`. No browser E2E result is claimed. Full desktop/AppImage/package/downloaded-artifact smoke evidence was not produced in this pass; the previously missing native package prerequisites and display tooling are not replaced by the lightweight binary or frontend builds.

## Open 10.002 acceptance work

The following remain unfinished and must not be inferred from the checks above:

- exact-integrated-SHA package/build evidence, immutable artifact and bundled-UI digests, and recorded kernel configuration;
- downloaded smoke outside the source tree, offline clean-profile execution, failure traces, stale/tampered archive rejection, rollback, and startup from an unrelated directory;
- packaged M8, mixed-unit export, and malformed-storage replay, including route/platform pass/fail/skip reporting and the mesh-versus-exact-kernel distinction;
- independent acceptance of both M8 hands, a 100 mm block measuring 0.1 m in OpenUSD, malformed-JSON UI recovery, and exact-geometry gate failure without the optional kernel;
- combined-artifact repetition by the integrator and release-owner review. A worker build cannot certify the combined artifact.

The detached worktree satisfies the isolated replay step only. An independent reviewer other than the author and the required release-owner review remain pending; this handoff is not self-approval or a merge approval.
