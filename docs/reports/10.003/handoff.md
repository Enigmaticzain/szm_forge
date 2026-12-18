# 10.003 · F23 mixed-unit example — review required

Base: `3cf23cb9059df6066145b50d64f2f23224df7cdf` (owner's Set 9 combined handoff, main). Head: this report's containing commit. Branch: `arena/afc5b296-szm-forge`. Scope: `new ui/src/offline/mixedUnitExample.ts`, its test and `new ui/tests/e2e/open-example.spec.ts`; this report is the evidence handoff. No shared-file registration diff is needed: the handoff already has the File action and existing codec, inspector and viewport hooks. **Not independently approved; Playwright proof remains blocked by missing browser libraries.**

## Trace and baseline

`IMPORT / ADD` → `ModernApp.openExampleProject` → `buildMixedUnitExample` → `encodeProjectFile` → `openProjectFile` → codec/store → `ComponentDesignView` and `viewportUnits`. The original Set 9 tree has the PR #84 producer, not a corrected F23 path. It built a manual block and a STEP mesh with no `lengthUnit`; both were treated as unknown metres. It compared raw `-100` and `+100` across different authoring frames. The inspector showed the legacy warning; the old e2e asserted `100.05` stored even though displayed mm is converted to metres. SET_7 records both browser failures on #84; they could not be locally reproduced through the browser in this environment (see below).

The smallest new failing control was run on the base before editing the producer: `vitest run ... mixedUnitExample.test.ts` with the revised expectations: **2 failed, 11 passed, 0 skipped**, first divergence `manual.lengthUnit` expected `mm`, received `undefined`. Original unmodified unit suite reported 12/12 passing because it assumed units based on type and compared unconverted positions.

## Repair and measured evidence

Manual: `lengthUnit: mm`, position x `-100`; STEP cube: `lengthUnit: m`, x `0.100`. `stepBytesToCubePart` uses existing OCCT reader, centres its local 0–10 mm vertices (otherwise x=0.100 places the mesh centre at 0.105 m), and preserves the metre extent. `assertPlacement` uses `toDisplayPart` to compare positions/bounds in metres. Codec preserves authored units. Existing inspector performs the mm-to-authored conversion; no legacy inference was added.

- Unit tests compare the viewport-projected centres: **200 mm**, widths **100 mm** and **10 mm**; centred local mesh bounds and codec round-trip units/IDs are checked. `setPartPositionMm` converts 150 mm to **0.150 m**; the existing inspector and placement-revision suites also pass. The actual File-action browser sequence is authored but not yet verified here.
- SHA-256 of both `tests/fixtures/metrology/cube_10mm.step` and `new ui/public/examples/szm-cube.step`: `469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a`. Existing fresh-ID and corrupt/wrong-size refusal unit tests pass; UI cancellation/content preservation requires browser replay.
- Unknown/untagged documents still resolve `{unit:'m', known:false}`; existing inspector tests cover warning behavior.

## Replay and results

Install dependencies with `cd 'new ui' && PUPPETEER_SKIP_DOWNLOAD=1 npm ci` (normal `npm ci` tried to download Chrome from an inaccessible host). On a machine with the matching Playwright Chromium and its OS dependencies installed:

```sh
cd 'new ui'
node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/mixedUnitExample.test.ts
node_modules/.bin/playwright test tests/e2e/open-example.spec.ts --project chromium
node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism
npx tsc --noEmit
```

Results: targeted Vitest **13 passed, 0 failed, 0 skipped**; surrounding unit suite (`mixedUnitExample`, `viewportUnits`, `projectPersistence`, `ComponentDesignView.units`) **70 passed, 0 failed, 0 skipped**; entire Vitest suite **380 passed, 0 failed, 0 skipped**, 50 files; TypeScript exit 0. React/Three/canvas warnings were emitted by the full suite. The two requested Playwright cases both failed **before test execution** (0 passed, 2 launch failures, 0 skipped): the pinned browser was absent and its download host is inaccessible. A temporary npm Chromium fallback also failed to launch for missing `libnspr4.so`, `libnss3.so`, and `libnssutil3.so`; it was not the pinned browser and does not count as proof. No browser or system dependency is committed.

## Skill and source decision

Applied `szm-feature-reconstruction` and `debug-issue`: traced command/store/codec/viewport and made a smallest red test before the change (graph tool unavailable; used `git grep`). Reused `toDisplayPart` at `assertPlacement`, `setPartPositionMm` in regression, and `parseStepBytes` in `stepBytesToCubePart`, rather than adding a competing unit system or parser. Source-ledger blobs independently verified through GitHub: Pint `UnitRegistry` at `bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703` blob `4ec3e43b7e72de293f560afb6c88be0fe574fa03` (BSD-style license); OCCT `Transfer` at `4dbfdcc448c0b3e565488afcd626c84483172db9` blob `0a86f2bed9bea3729c688dc3086c1df1334941fc` (LGPL-2.1 plus applicable OCCT exception). These are independent references only, not copied or called: Pint is Python, and OCCT `Transfer` is a STEP writer, not the existing reader. Retain existing dependency licenses; no third-party code was copied. Rejected #84's raw-frame comparison and type-based unit guessing.

## Remaining integration / review

Replay **both** Playwright cases with the pinned Chromium in a fully provisioned environment; confirm the visible 100/10 mm widths, 200 mm physical centre separation, +150 mm edit stored/reopened as +0.150 m, and unchanged saved project on cancel/corruption. Review the mesh-centering change and confirm no other consumers rely on the fixture's original local origin. Test the combined product and have a different reviewer repeat the checks from a clean checkout. Until then F23 is a repair candidate, not independently verified or accepted; do not close it on this report. Set 9 availability was resolved separately in issue #91.

## CI follow-up

GitHub Actions [SZM Forge Pipeline run 50285947662](https://github.com/Enigmaticzain/szm_forge/actions/runs/50285947662) on PR head `07e79e8be073505edd793fb5385338ce375e0d03` completed successfully. Its `Build React Frontend` job reports **Install Playwright Browsers**, **Test UI (Unit)**, and **Test UI (E2E)** steps successful. The workflow runs `npm run test:e2e` (`playwright test`) against the checked-in Chromium project, including the two unskipped `open-example.spec.ts` cases. The workflow permitted CI retries; exact per-test results and skip totals could not be independently extracted because the Actions log download failed in this sandbox. The local browser-launch limitation above remains a local limitation, not the CI result. The workflow step is useful combined-path evidence but is not a substitute for the specified clean independent reviewer replay. This documentation-only follow-up does not change the tested product or tests.
