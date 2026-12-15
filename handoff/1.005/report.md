# 1.005 — selector collision: proposed repair and evidence

**Disposition:** proposal only, for the viewport owner and an independent integrator/reviewer. The strict-mode failure was reproduced and the proposed patch passed the targeted workflow on the reviewed SHA. This does not certify the viewport, mixed-unit operations, accessibility, or the feature as a whole; do not accept or merge on this evidence alone. No downstream implementation was started.

## Inputs and revision identity

- Control branch `arena/3795c59b-szm-forge`, clean at start, HEAD and freshly fetched `origin/main` both `3d753bb174c902f7de9cc3dc02c317d8dab2e944`. `python3 -B scripts/plan.py --prompt 1.005` exited 0. Review was in detached worktree `/tmp/szm-1005-review`; no active product branch was edited.
- [PR #49](https://github.com/Enigmaticzain/szm_forge/pull/49): pinned and current head `90cefe8c4efdf56005e0a13f707a79502b4985d6`. [PR #48](https://github.com/Enigmaticzain/szm_forge/pull/48): pinned and current head `86967f4b900bfefca1635a841a4810d6dd13e23f`. Checked with `gh pr view <number> --json headRefOid` before and after testing: **zero head drift**. Repeat this check before integration.
- The two pinned PR heads are **not** the same product tree. `git diff --shortstat 86967f4b900bfefca1635a841a4810d6dd13e23f 90cefe8c4efdf56005e0a13f707a79502b4985d6` reports 410 files changed, 3,945 insertions and 44,434 deletions; merge base `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Inspect all paths using `git diff --name-status <48-sha> <49-sha>`. In particular the project-file test, `UnifiedGeometryWorkspace.tsx`, and `ViewportThree.tsx` differ; `MaterialSelectionView.tsx` does not. This is a cross-product comparison, not head drift; the proposal applies to #49 and was not validated on #48 or an integrated tree.
- Local control environment: Debian 12, Node 22.22.3, npm 10.9.8, Playwright Test 1.62.1, Chromium headless shell 152.0.7977.0 from `@sparticuz/chromium@152.0.0`. Playwright's nominal browser is Chromium 151.0.7922.34; the alternate browser is a limitation. One Playwright worker; unit script uses one fork. No physical metrology was performed.

## Observations

| Check | Expected | Observed | Exit |
| --- | --- | --- | --- |
| Unmodified #49, targeted Chromium workflow | Unique editable row can be clicked | **Failure reproduced:** line 36 `getByText('Box 1', { exact: true }).click()` resolved to **2 elements**: the scene-measurements span and a material BOM span. Strict mode rejected the click. It stopped before assignment/save/reopen. | 1 |
| #49 plus `selection.diff`, same targeted Chromium workflow | Scene measurement name visible; click only BOM row; existing workflow succeeds | **1 test passed** (16.7 s); the scoped click was unambiguous. The retained test checks undo/redo, Al 7075-T6 assignment, assembly visibility, a saved part with ID, name, size fields 100 × 100 × 100 (manual block UI uses mm) and material ID `m2`, fresh-context reopen, invalid `null` import alert, and preservation of saved body parts after rejection. These are UI/serialized-value checks, not an independent 100 mm physical measurement. | 0 |
| TypeScript `npx tsc --noEmit`, before and after patch | No type errors | No diagnostics in either run. | 0 / 0 |
| `npm test`, before and after patch | Unit suite passes | **24 files, 173 tests passed** in each run; patched run 19.74 s. jsdom printed 10 canvas `getContext` not implemented warnings; these tests do not establish real WebGL behavior. | 0 / 0 |
| Patch validation | Clean diff and reversible application | `git diff --check` and `git apply --reverse --check /tmp/szm-1005-selection.diff` passed on the patched worktree. | 0 / 0 |

The original collision is the meaningful negative case and the patched workflow is the passing control. The retained invalid-import check is an additional negative case, not a new test invented for this review. The patch names the existing overlay as a `region` and scopes by role/name, without positional selectors. It leaves all existing material, assembly, save, reopen and failure assertions intact. It does not make the pre-existing clickable `div` rows keyboard-operable; that broader accessibility issue is outside this selector-only proposal.

## Exact local procedure

From the clean control checkout (fetches only; no branch switch):

```sh
git fetch origin main refs/pull/49/head refs/pull/48/head
python3 -B scripts/plan.py --prompt 1.005
gh pr view 49 --json headRefOid,headRefName,baseRefName,url
gh pr view 48 --json headRefOid,headRefName,baseRefName,url
git worktree add --detach /tmp/szm-1005-review 90cefe8c4efdf56005e0a13f707a79502b4985d6
cd '/tmp/szm-1005-review/new ui'
PUPPETEER_SKIP_DOWNLOAD=1 npm ci --no-audit --no-fund
npx tsc --noEmit
npm test
```

The normal `npm run test:e2e -- tests/e2e/project-file.spec.ts --project=chromium --reporter=line` initially exited 1 because Playwright's browser was not installed. The sandbox's outbound restrictions prevented the usual browser installer route, and its OS also lacked NSS libraries. To perform the browser check without changing tracked project configuration, we installed the following **temporary alternate test runtime** from npm (not part of the proposal):

```sh
mkdir -p /tmp/szm-1005-browser
cd /tmp/szm-1005-browser
npm init -y
npm install --no-audit --no-fund @sparticuz/chromium@152.0.0
node --input-type=module -e "import chromium from '@sparticuz/chromium'; console.log(await chromium.executablePath())"
node -e "const fs=require('fs'),z=require('zlib');fs.createReadStream('/tmp/szm-1005-browser/node_modules/@sparticuz/chromium/bin/al2023.tar.br').pipe(z.createBrotliDecompress()).pipe(fs.createWriteStream('/tmp/szm-al.tar'))"
tar xf /tmp/szm-al.tar -C /tmp/szm-1005-browser
LD_LIBRARY_PATH=/tmp/szm-1005-browser/lib /tmp/chromium --version
```

In `/tmp/szm-1005-review/new ui`, create untracked `playwright.local.config.ts`:

```ts
import config from './playwright.config';
import { defineConfig } from '@playwright/test';
export default defineConfig({
  ...config,
  use: { ...config.use, launchOptions: { executablePath: '/tmp/chromium', args: ['--no-sandbox', '--enable-unsafe-swiftshader'] } },
});
```

Run first on untouched #49, then apply the proposal from the worktree root and rerun:

```sh
cd '/tmp/szm-1005-review/new ui'
LD_LIBRARY_PATH=/tmp/szm-1005-browser/lib npm run test:e2e -- --config=playwright.local.config.ts tests/e2e/project-file.spec.ts --project=chromium --reporter=line
cd /tmp/szm-1005-review
git apply /home/user/szm_forge/handoff/1.005/selection.diff
cd 'new ui'
LD_LIBRARY_PATH=/tmp/szm-1005-browser/lib npm run test:e2e -- --config=playwright.local.config.ts tests/e2e/project-file.spec.ts --project=chromium --reporter=line
npx tsc --noEmit
npm test
git diff --check
```

`npm ci`, browser package install, extraction, both type checks, both unit runs and the patched browser command exited 0. The untouched browser command exited 1 with the strict-mode collision above. The temporary config and browser are not included in `selection.diff` and must not be integrated. Use the repository's standard Playwright browser where available and rerun on the eventual integrated revision. No other browser, packaged application, independent reviewer, or full integration run was available/performed.

## CI and next owner

At review time #49's [Linux full-build job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199221125/job/151352534594) and [React frontend job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199236289/job/151352584609) were reported failed; their causes were not investigated here. Other checks reported success. These are upstream head checks, not results for the uncommitted proposed diff. The integrator should review and apply `selection.diff` only to the intended revision, resolve the substantial #48/#49 product differences separately, rerun browser/type/unit and integration checks, investigate CI failures, and obtain independent review before any acceptance.
