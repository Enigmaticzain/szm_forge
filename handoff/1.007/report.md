# 1.007 — Inspector placement, persistence and occurrence identity

## Result

**Reproduced a revision-contract failure; not an acceptance.** The metre-tagged inspector coordinate sequence, untouched sibling, undo/redo, autosave and fresh-provider reopen all measured correctly. The occurrence-revision check did not pass on the comparison product. The PR #49 head has no occurrence contract to inspect.

No product, plan or owner-record files were changed. The only deliverables are this report and `placement.test.ts`.

## Revisions and drift check

- **PR #49 review head:** `90cefe8c4efdf56005e0a13f707a79502b4985d6`.
- **PR #48 comparison product:** `86967f4b900bfefca1635a841a4810d6dd13e23f`.
- GitHub reported those same full head SHAs both before and after the tests. **No drift; no changed paths to report.**
- The heads are independent, sharing merge base `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`; PR #49 is not based on #48. I tested each exact tree separately and did not construct a merged/downstream implementation.

Both review heads were fetched and checked out detached in separate worktrees. The experiment used only `handoff/1.007/placement.test.ts` as an added file in those temporary worktrees.

## Fixture and exact inspector inputs

The inspector's position field is **absolute millimetres**, so the requested relative edits are entered as follows:

1. Metre-tagged target: ID `occurrence-metre-target`, `lengthUnit: "m"`, initial X = `0 m`; size = `0.1 × 0.1 × 0.1 m`.
2. Type POS X = `50 mm` (**+50 mm** from zero); expected stored X = `0.050 m`.
3. Type POS X = `25 mm` (**−25 mm** from the preceding 50 mm); expected net stored X = `+0.025 m`.
4. Untouched metre sibling: ID `occurrence-metre-sibling`, X = `0.140 m`; expected to remain unchanged.
5. Click **Undo** after the second edit; expected X = `0.050 m`. Click **Redo**; expected X = `0.025 m`.
6. Wait for autosave, unmount the provider, and mount a fresh provider using the same local-storage snapshot. Inspect IDs, units and coordinates after rehydration.
7. Manual control: `lengthUnit: "mm"`, target initial X = `0 mm`, sibling X = `140 mm`; enter POS X = `50 mm`, then `25 mm`. Expected stored/reopened target = `25 mm` (= `0.025 m`), with sibling unchanged.

The test waits for persistence after each placement input, so the `+50 mm` and `−25 mm` changes are distinct saved edits for the revision check.

## Expected versus measured

| Check | Expected | PR #49 `90cefe8…` | PR #48 `86967f4…` |
| --- | --- | --- | --- |
| Metre target after first edit | `0.050 m` | `0.050 m` | `0.050 m` |
| Metre target after second edit | net `+0.025 m` | `0.025 m` | `0.025 m` |
| Undo, then redo | `0.050 m`, then `0.025 m` | Correct | Correct |
| Saved and reopened target | same ID/unit, `0.025 m` | SceneObject ID and `0.025 m` preserved | SceneObject ID and `0.025 m` preserved |
| Untouched metre sibling | `0.140 m` throughout | `0.140 m` | `0.140 m` |
| Occurrence IDs/revisions | Stable IDs; initial rev 1 becomes rev 2 after +50, then rev 3 after −25 | **Unavailable:** `partContract` / occurrence IDs / revisions are absent from this tree and its saved project | IDs survive (`occ-occurrence-metre-target`, `occ-occurrence-metre-sibling`), but target revision measured **1 → 1 → 1**, expected **1 → 2 → 3**; sibling remains revision 1 |
| Manual `mm` control, saved/reopened | target `25 mm`; sibling `140 mm` | **Pass:** `25 mm`, `140 mm` | **Pass:** `25 mm`, `140 mm` |

### Failure interpretation

On #48, the inspector changes the body-part row and autosave reconciles the contract placement, but the changed occurrence keeps its old revision. In the tested tree, `ProjectContext.tsx` calls `reconcileContractWithBodyShapes` during autosave; in `partContract.ts` the out-of-sync placement is replaced at lines 609–614 without incrementing `occurrence.revision`. The separate `updateOccurrenceTransform` API does increment a revision, but the inspector edit path does not use it.

On #49, the row-level ID, length unit and coordinates survive save/reopen, but that commit contains no occurrence contract/revision representation. Thus the #49 test cannot establish occurrence identity/revision behavior for the #48 product. This is a real integration gap, not a passing occurrence check.

Both runs also emitted React's warning: `Cannot update a component (ComponentDesignView) while rendering a different component (ProjectProvider)`. It appears during inspector updates and the manual control. The likely trigger is the editor's state updater scheduling history state while the provider processes the `bodyParts` updater; it was not investigated or changed in this evidence-only task.

## Commands and exit codes

Plan/checkout and environment checks:

```sh
git fetch origin main && python3 -B scripts/plan.py --prompt 1.007
# exit 0

python3 scripts/forge_dev.py doctor
# exit 0; Node/npm/g++ available, CMake/CTest unavailable

git fetch --no-tags origin refs/pull/48/head
# exit 0; FETCH_HEAD = 86967f4b900bfefca1635a841a4810d6dd13e23f

git fetch --no-tags origin refs/pull/49/head
# exit 0; FETCH_HEAD = 90cefe8c4efdf56005e0a13f707a79502b4985d6
```

Temporary detached worktrees were created with:

```sh
git worktree add --detach /tmp/szm-forge-1.007-pr48 86967f4b900bfefca1635a841a4810d6dd13e23f
git worktree add --detach /tmp/szm-forge-1.007-pr49 90cefe8c4efdf56005e0a13f707a79502b4985d6
# both exit 0
```

The UI `package.json` and lockfile hashes matched between the two trees. Dependencies were installed once in the PR #49 worktree and reused in the PR #48 worktree:

```sh
PUPPETEER_SKIP_DOWNLOAD=1 npm ci --prefix 'new ui'
# exit 0; installed 264 packages; npm reported 17 audit advisories
```

For the handoff test outside `new ui/`, each temporary worktree had the test copied to `handoff/1.007/placement.test.ts` and temporary root `node_modules` links to the UI's `react`, `react-dom`, `vitest` and `@testing-library` packages. No dependency or lockfile changes were made.

From each worktree root, the full test command was:

```sh
SZM_1_007_SHA=<tested-full-SHA> npm --prefix 'new ui' test -- \
  --root .. --config 'new ui/vite.config.ts' ../handoff/1.007/placement.test.ts
```

| Tested SHA | Exit | Result |
| --- | ---: | --- |
| #49 `90cefe8c4efdf56005e0a13f707a79502b4985d6` | 1 | 1 failing metre-occurrence assertion; 1 manual-mm test passed. Failure: saved project has no occurrence identity/revision contract. Coordinates, undo/redo and reopen assertions passed before that assertion. |
| #48 `86967f4b900bfefca1635a841a4810d6dd13e23f` | 1 | 1 failing metre-occurrence assertion; 1 manual-mm test passed. Failure: revisions measured `{ afterPlus: 1, afterMinus: 1 }`, expected `{ afterPlus: 2, afterMinus: 3 }`. |

The passing control was also run independently on each SHA:

```sh
SZM_1_007_SHA=<tested-full-SHA> npm --prefix 'new ui' test -- \
  --root .. --config 'new ui/vite.config.ts' ../handoff/1.007/placement.test.ts \
  -t 'passes a manual mm-tagged control'
```

It exited **0** on both heads (1 passed, 1 filtered/skipped). The React warning above was still emitted.

## Limits and hand-back

- `placement.test.ts` uses the real `ComponentDesignView`, `ProjectProvider`, project codec, autosave and rehydration path. Only the WebGL `InteractivePartEditor` is stubbed; no real browser, mouse/gizmo, packaged desktop build or native checks were run.
- CMake and CTest were unavailable in the environment. `npm ci` reported existing audit advisories; no audit remediation was attempted and no dependency files changed.
- The evidence is tied only to #49 `90cefe8…` and #48 `86967f4…`. Do not infer acceptance of a combined product from these separate trees. The occurrence-revision failure remains open for the appropriate product owner/reviewer; this report does not approve the feature or start its downstream implementation.
