# Browser E2E and CI review — 2026-12-18

- **Tested commit:** `7d899689850e23e027fa1f98fbbc9f8d344ad75a`
- **Branch:** `arena/e6a59288-szm-forge`
- **Status:** failing evidence; not release certification and not self-approval.

## Reproduction

The first local attempt to install Playwright Chromium failed with `ECONNRESET` while downloading from `cdn.playwright.dev`. A later replay used an npm-distributed `@sparticuz/chromium@137.0.1` binary in `/tmp`, its Amazon Linux 2023 shared libraries through `LD_LIBRARY_PATH`, and a temporary Playwright configuration pointing at Vite on `127.0.0.1:3000`. The temporary configuration and browser were not added to the repository.

The replay discovered all 18 tests in 9 files and ran them with one worker:

```sh
cd "new ui"
SZM_CHROMIUM_PATH=/tmp/chromium LD_LIBRARY_PATH=/tmp/al2023/lib \
  npx playwright test --config=/tmp/szm-playwright-local.config.cjs --reporter=line
```

Result: **13 passed, 4 failed, 1 skipped**. The skipped test was the independent real-CAD-service mass check because no service was available in this lightweight local run. The other results are not a substitute for the normal installed browser/package matrix.

## First failing observations

| Test | Observed failure | Disposition |
| --- | --- | --- |
| `open-example.spec.ts:126` — mixed-unit example measure/edit/reopen | The inspector displayed `DIMENSIONS (mm — unit not recorded)` and `100000.0` for the manual block instead of `DIMENSIONS (mm)` and `100.0`. Both example objects lack an explicit `lengthUnit`. | Matches the existing F23 defect; belongs to **10.003**. |
| `open-example.spec.ts:217` — cancel/corrupt/reopen | After entering `100.05` in the displayed-mm position editor, the saved cube position was `0.10005`, not the expected value. This is the same unit-frame boundary failure. | Matches F23; belongs to **10.003**. |
| `engineering-starter.spec.ts:371` — connected starter success path | Timed out waiting for the selected part's width input. The test's `.first()` text locator selects the measured-extents span rather than the scene-object button; a direct DOM check found two exact matches and no inspector after clicking the first. F23 also leaves the example units incorrect. | Selector/connected-starter work belongs to **10.010**; do not hide it by skipping the path. |
| `engineering-starter.spec.ts:702` — reachable controls | `getByText('Box 1', { exact: true })` is ambiguous between the scene-measurements row and the Material BOM row, causing a strict-mode violation. | Scope the BOM locator in **10.010**. |

The existing defect record specifies the F23 repair: explicit units on new example objects, centres at −100 mm and +0.100 m, a displayed 200 mm separation, and a +150 mm cube edit that reopens as +0.150 m. That repair was **not** applied in this 10.002 handoff because the 10.003/10.010 owners own those paths. Legacy untagged-document warnings must remain intact.

## Remote checks at this SHA

- Full App Build & Release: run `50288799233`, job `155113415204`, failed at step 8, **Build and test new ui (Workshop 3D)**. Later package/download/release steps were skipped. The remote log and diagnostic artifact downloads ended with sandbox `EOF`, so the remote command-level error text was not recovered.
- SZM Forge Pipeline: run `50288821322`, job `155113488150`, **Build React Frontend** failed at step 8, **Test UI (E2E)**. Browser installation, the production build, and unit tests had passed. No artifact was uploaded for that run.
- Build C++ Engine, Test Python AI Engine, exact-plate, verify-stack, verify-group2, tooling, and repository-guard passed. Publish verified tag release was skipped after the full-app failure.

The local failures reproduce the known F23/F27 paths, but the inaccessible remote logs prevent claiming that every remote assertion is identical. The PR remains a draft and must not be merged or treated as an accepted release candidate.
