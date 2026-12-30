# Set 13 independent replay on PR #216

The [independent review](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346) remains the decision on the earlier submission. It does not apply to the repaired submission. Obtain a fresh independent replay on the exact submitted head.

## Follow-up review of aa32f33e

In `new ui` run `npx vitest run --maxWorkers=1 src/components/BodyDesign/partEvidenceView.test.tsx src/offline/viewportUnits.test.ts`. For a negative control on the original calculations, copy the preceding drag setup, Euler replacement and local-box bounds into the corresponding helper in a disposable checkout. The material duplication cases run directly against the old editor. Check every caller as well as the numerical tests.

| Discussion | Reproduction and deciding observation |
| --- | --- |
| [Duplicate](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5098343678) | Duplicate an explicit override, an explicit clear and a definition selection. Previously all three copies had undefined overrides. Check the exported selection and receipt before and after Undo and Redo. Preserve the original and exclude its historical solves. |
| [Joint motion](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5098343686) | A 90° Z rest angle lost its Y projection at zero motion. A 60° Y rest angle followed by 30° motor motion sent +X to Z = −0.5 instead of −1. Repeat the same frame and return to zero. Verify world composition and the 10 mm pivot. |
| [Snap](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5098343699) | Start two drags using the same ghost. A 100 × 10 × 10 mm box at scale X = 2 and 90° Z must span 0.2 m on Y. The old preview spanned 0.01 m. The next unrotated drag must reset to 0.01 m. |
| [Density labels](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5098343712) | Test quality. Use the visible labels within the form to enter all six values. The intervening 7,999 kg/m³ sibling edit must survive Redo. |
| [Heatmap](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5098343723) | Translate the unscaled rotated box 20 mm up. Old bounds were 0.015 to 0.025 m. Stress and thermal height must use −0.03 to 0.07 m. This checks display bounds only. |

## Inherited density and BOM replay

1. Run `ProjectContext.persistence.test.tsx` and `partEvidenceView.test.tsx` with Vitest. For three 10 mm cubes A, B and C, use inherited m1, inherited m2 and an explicit 2,700 kg/m³ override of m1. Bind all three synthetic studies. Changing a display name and colour must preserve all three. Change only m1 density from 7,870 to 3,520 kg/m³, save and reopen. A must change from 0.00787 to 0.00352 kg and go stale. B and C must stay current at 0.00281 and 0.00270 kg. A second reopen must preserve the revisions. Reject 0 and −1 kg/m³ before changing recovery.
2. For m1 boxes of 10 × 10 × 10 and 20 × 10 × 10 mm verify 0.02361 kg total. Give the long box an explicit m2 selection of 2,800 kg/m³ and reopen. The inspector must show 0.00560 kg and the Material BOM must show Al 7075-T6. Clear the override to explicit null. Expect Unassigned and no mass.

The scene adapter now records the effective inherited density and a key for source and other engineering properties on the existing material reference. A decoded historical ID alone cannot authenticate the current catalogue. Explicit occurrence selections remain independent of recipe changes. Catalogue numbers here are test estimates.

## Catalogue-only recovery

At `9b545ecc`, a catalogue alone could be lost. Add a custom alloy in an otherwise empty project and wait for autosave. Reopen, save to file, open the example and cancel the prompt. Reload again. Verify the custom material is present, that no example bodies were added, and that a density-only edit under an existing ID also activates Save. The untouched defaults must leave recovery alone. Use `ProjectContext.persistence.test.tsx` and the material catalogue case in `project-file.spec.ts`. Repeat the cases below as well. The tested and submitted revisions are separate.

## Replay after independent review of 538da86c

The [prior submission](evidence/return-538da86c.json) passed C2 but failed combined review. Check the latest submitted revision independently. Run the procedures below on that SHA. Keep old measurements with their original revisions.

1. Run the Workshop project-file browser tests with Chromium and no retries. Open each single-section document, export it with the visible Save button, inspect the exported section, choose the example and cancel. The stored recovery bytes must be unchanged. Reload and check the stored project. An empty Workshop still disables Save and opens the example without a confirmation.
2. Run the Python and TypeScript family suites. An explicit material override replaces the whole selection, including an override with no density. After saving and reopening, update the parent from 7,870 to 7,999 kg/m³. Check missing density stays absent for a cleared, different or explicitly selected ID. An explicit 2,700 kg/m³ stays fixed. Refuse zero or negative values on definitions and overrides without changing the previous document.
3. Recheck earlier findings including first inspection, sibling redo, staged transfer, C2 and current-main worker verification. Verify #190 and #193 remain ancestors and the published #191 evidence is byte-identical. Record the tested commit and the report-only submitted head separately.

## Current replay after receiving adoption

Use the latest head of this PR. The reviewed maintenance merges are #236, #235 and #247. The [previous return](evidence/return-3c6b6ba2.json) preserves the earlier failed and unrun observations verbatim. The earlier hashes and measurements below describe those checkpoints. Keep the original worker submissions and both ledger receipts intact.

The [second independent review](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8177083221) found that the server accepted a changed nested hash, duplicate solves, unknown asset IDs and incorrect input digests. Reproduce its six cases on the original head and the current candidate. Expect only valid and retry to read three blobs. The other cases must raise before the first read. Run the focused tests and the live staged transfer below. Check both HTTP endpoints for 422 on each malformed request and 200 on the unchanged retry. Check that two placements can still share a receipt and client rights cannot authorize the restricted mesh.

## Independent checks for the data integrity repair

The audited head was `0694217bbef534ad255565e99a968381119d3de2`. Its [return](evidence/return-0694217b.json) preserves earlier results and limitations. The sibling redo and legacy inspection repairs are at `0c7e77e8a5bdea3b06a38737d535f88fbd1e072f`. Read the current `tested` and submitted SHA separately. The integration lead owns these repairs. This checklist supplies reproduction instructions for a different reviewer on the submitted head.

### Findings on the audited candidate

Use the new targeted tests with the audited implementation in a disposable checkout to see the failing assertions. Run the same cases on the candidate. The original red run included six Workshop state and cancellation failures, two editor and catalogue failures, five Node failures and 20 failures in the expanded Python selection. Some Python assertions also required the new state field. The three positive verdicts on absent proof were reproduced separately by inspecting `valid`.

| #216 thread | Observed risk and affected work | Deciding replay and expected result |
|---|---|---|
| [1](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573259) | High, 13.003. Missing inputs, digest or both gave `valid=True`. Same bytes hid changed revision and package. | `test_asset_bundle.py::test_historical_proof` uses the actual three owned files. The nine controls below distinguish missing proof, missing files, corruption and legitimate restoration. |
| [2](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573268) | High, 13.003. A rejected 101-asset preview reached receipt lookup. | `test_asset_transfer.py` checks the envelope before the lookup loop, including invalid versions and list shapes. |
| [3](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573282) | High, 13.003. A repeated script in a real SDF was rejected as a duplicate path. | Stage repeated visuals and require one dependency. Differing siblings or different ancestry must still reject conflicting paths. |
| [4](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573293) | High, 13.003. Structured SDF diagnostics violated the string contract. | Round-trip a diagnostic using JSON, keeping the original in the immutable receipt. |
| [5](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573301) | Medium, 13B.001. A completed receiving repair appeared in the next actions. | Current-main worker verification succeeds. The old checkpoint still fails. See [progress](progress.md) for the historical boundary. |
| [6](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573311) | High, 13B.001. The replay could inherit the user's dashboard state directory. | Inspect the child environment in `replay_staged_transfer.py`. Run it with an isolated parent. The child uses temporary storage and disables persistent state. |
| [7](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573320) | High, 13.003. A relative path could select a different file or finish in a new project. | Stage two same-name candidates from different roots in `test_asset_transfer.py`. Reject traversal. In `LibraryShelf.test.tsx` switch catalogue or project before the stage returns. Verify zero late insertions. |
| [8](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573331) | High, 13.002. An old 7,999 kg/m³ selection survived a recipe change. | `partEvidenceView.test.tsx` shows 2,700 kg/m³ immediately. Preserve intentional instance replacements and clear inherited evidence on a changed definition. |
| [9](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573343) | High, 13.002. A typed density survived the change of material. | The editor test changes the material and occurrence in turn. Both new forms must start without the previous draft. |
| [10](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573352) | High, 13.003. A cancelled final resolver could return a successful preview. | `assetRefs.test.ts` aborts before the resolver returns matching bytes. Require cancellation. Check delayed project responses in `ProjectTransferPreview.test.tsx`. |
| [11](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573360) | High, 13.001 and 13.003. Scene X moved, stored translation remained zero. | Exercise the actual POS X, rotation and Undo/Redo controls in `partEvidenceView.test.tsx` and the assembly move in `ProjectContext.persistence.test.tsx`. Require 0.1 m, an unchanged sibling and matching restored orientation. |
| [12](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573372) | High, 13.003. The last reference reappeared from recovery. | In the persistence tests advance 500 ms after deletion. Verify failed writes retain the old bytes, deliberate removal survives remount and an untouched mount does not write. |
| [13](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573388) | High, 13.003. A preset retained a proxy without its receipt. | Drop that occurrence, related joints and binding together. Preserve the unrelated solid. Reject reopening a marked proxy stripped of its receipt. |
| [14](https://github.com/Enigmaticzain/szm_forge/pull/216#discussion_r5085573396) | High, 13B.001. Unlisted origins reached the local proxy. | `server.test.js` sends simple requests and preflights. Denied origins get 403 with zero forwards. Allow default local UIs, the packaged loopback port, and services without Origin. A comma-separated `SZM_AI_CORS_ORIGINS` replaces defaults. Only a sole `*` opts in to all origins. Use explicit trusted origins in deployment. |

### Follow-up from independent review of c618f957

The independent AI reviewer reproduced C2 on the submitted head and withheld approval after two additional high-severity failures. Both are now dedicated regressions. Repeat them without advancing autosave timers first.

1. In `partEvidenceView.test.tsx` duplicate A, undo the duplication, edit B's occurrence density to 7,999 kg/m³ and redo. Before repair, B lost its override. Verify the duplicate and receipt reappear while the complete live B record remains equal. Scene history now restores only removed bindings, keeping live records for the other rows.
2. In `ProjectContext.persistence.test.tsx` bind a synthetic result to a 10 mm cube at 7,999 kg/m³. Change only the older file's scene to X size 100 mm and clear material. The first inspection used to return 7,999 kg/m³, 0.07999 kg and a current result. Require unavailable density and mass and a stale result both on file open and on recovery. Assert a single revision increment. Decode and validate scene-linked definitions before first use. Keep standalone CAD definitions intact.

The [withheld submission](https://github.com/Enigmaticzain/szm_forge/blob/c618f957f8a7b16e7d19afa84b2e1d5e97742fae/docs/reports/13B.001/return.json) remains historical evidence. Never reuse its verdict. An independent reviewer must repeat the current product proof before the combined stamp and repeat C2 on the report-only submission. The structured record on current main requires a `criteria` array with `tag` equal to `C2`, `procedure`, `expected`, `observed` and `verdict`.

### Historical result proof

Start with `docs/reports/13.003/owned_fixture.json` and `create_solve_binding`. Only complete, matching proof and restored approved bytes are current. These are results from the application helper, not physical simulation claims.

| Change | Expected assessment |
|---|---|
| Full proof and approved bytes | `current` |
| Remove `inputs`, remove `input_digest`, or remove both | `recompute` in all three runs, missing fields stay absent |
| Substitute the nested texture | `stale` |
| Remove the nested texture | `missing_inputs` |
| Advance the approved asset revision without changing bytes | `stale` |
| Modify the historical input list without changing its digest | `invalid_evidence` |
| Restore the original approved bytes with the original binding | `current` |

The ordered byte digest stays compatible with the archive. Separate historical identity includes package, provider, source path, revision, variant, unit scale, up axis, handedness and dependency edges with revisions. Byte-only legacy records lack proof of revision. They require recomputation. Never fill the history from today's catalogue. Malformed or unsupported contract versions are refused before replacement. A transfer preview checks permissions and integrity. It does not qualify a solver.

### Three fresh Workshop processes and both CAD representations

Run the two `replay_workflow.py` commands below. Each run queries, inspects and stages an approved synthetic SDF in a new registry, repeats staging with the same receipt, measures a matching 10 mm CAD box, and exercises the real Workshop provider and file codec in separate processes. The replay supplies explicit 10 mm scene rows for this known geometry. The general shelf renders a placement proxy and does not derive qualified geometry from supplier files. Browser insertion, saving, reopening, denial and failed refresh are exercised separately in `asset-shelf.spec.ts`.

* Reference volume is (0.01 m)³ = 1,000 mm³. Both triangulated and exact B-Rep runs returned 1,000 mm³. At 7,850 and 2,700 kg/m³ the two masses were 0.00785 and 0.00270 kg. At 7,800 kg/m³ only the left mass changed, to 0.00780 kg. A separate replay checks 7.85 g/cm³, unavailable density and HTTP 422 on invalid density.
* A 100 mm displacement gives (0.1, 0, 0) m. A positive quarter-turn around Z maps +X to +Y and yields xyzw (0, 0, √½, √½), checked to 12 decimal places. Assembly movement separately checks (0.1, −0.02, 0.005) m and a non-unit axis.
* A display rename leaves both bindings current. Change geometry, placement, mesh, boundary, integration step or imported evidence on one occurrence and require only that result to go stale. A shared load change invalidates both. Missing study evidence cannot verify either. Replace one material, recompute only its synthetic binding and compare the sibling binding exactly.
* Preview the exported project, build the permitted payload archive, remove the local payload, restore by SHA-256 `cf6341c284b95d1dfe69dd27cb797daddd9588eadf17da4629c99d48b5bdbf1c`, then open the project JSON with those bytes. The ZIP contains the manifest and SDF. Keep the project JSON alongside it. Remove both occurrences, autosave and remount. Verify no proxies, references or contract occurrences remain.
* Repeat `replay_staged_transfer.py` for the denied/unknown child case. The restored allowed SDF hashes to `eea2e89e3cf1e22004bf28b0434ef2e513fe6daece020769995b8856cb4a74c2`. The unknown mesh must be absent. Independently repeat the nested texture and same-name substitution checks in the owned fixture for **13.003 [C2]**.

### Separate proposal for the #234 reviewer

Current persisted asset bindings prove source and dependency identity. For a scoped occurrence study, Workshop also checks the part definition and shape revision, legacy shape fingerprint, units, frame, effective material evidence, placement, solver/version and a study-owner-supplied manifest digest. The manifest must cover solver inputs, configuration, boundary conditions, mesh and imports. This synthetic fixture exercises that contract. The primitive descriptor alone does not identify arbitrary mesh vertices. A missing study context requires recomputation. No universal solver adapter or data migration is included.

In [#234](https://github.com/Enigmaticzain/szm_forge/pull/234), review producer identity and the late revision check alongside the existing shared revision graph. Proposed follow-up for that owner is to derive the manifest at each solver boundary from actual inputs, including exact mesh and import hashes, and verify the producer and revision again on publication. Reject unsupported evidence formats. Use the missing-context and changed-manifest controls in `workflow.test.tsx` as the executable acceptance cases. Review this separately before any general adoption.

A disposable `git merge-tree --write-tree` against `20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98` found overlaps in `ModernApp.tsx`, `partContract.ts`, `ProjectContext.tsx` and `ProjectContext.inspection.test.tsx`. Preserve the geometry fingerprint changes, occurrence material handling, and unknown-mass checks when reconciling #234. The earlier clean tree hashes below are historical. #234 is outside the receiving combination for #216.

### Primary references and rights

Consulted for concepts only. No external implementation, new package or provider payload was imported by this repair. The original workers' notices and source inventories remain in force.

| Primary reference | Relevant concept and project terms |
|---|---|
| [FreeCAD DocumentObject](https://github.com/FreeCAD/FreeCAD/blob/main/src/App/DocumentObject.h) | Touched state and dependency recomputation. LGPL-2.1-or-later for this header. |
| [Open CASCADE BRepGProp](https://dev.opencascade.org/doc/refman/html/class_b_rep_g_prop.html) and [CadQuery Shape](https://cadquery.readthedocs.io/en/latest/classreference.html) | Closed-solid volume and separate density. OCCT LGPL-2.1 with exception, CadQuery Apache-2.0. |
| [build123d locations](https://build123d.readthedocs.io/en/latest/explanation/location_arithmetic.html) and [OpenUSD instancing](https://openusd.org/release/api/_usd__page__scenegraph_instancing.html) | Local placement versus shared prototypes. Apache-2.0 and [OpenUSD license](https://github.com/PixarAnimationStudios/OpenUSD/blob/release/LICENSE.txt), respectively. |
| [KiCad project backups](https://docs.kicad.org/9.0/en/kicad/kicad.html) and [SQLite atomic commit](https://www.sqlite.org/atomiccommit.html) | Keep prior valid bytes until a complete replacement succeeds. KiCad application GPL-3.0-or-later, SQLite public domain. Browser storage uses one validated write and provides no database crash guarantee. |
| [React keyed state](https://react.dev/learn/preserving-and-resetting-state) | Tie form lifetime to occurrence and material identity. React MIT. |
| [Hypothesis state machines](https://hypothesis.readthedocs.io/en/latest/stateful.html) and [Playwright contexts](https://playwright.dev/docs/browser-contexts) | Deterministic sequences of edits, cancellation and independent profile recovery. MPL-2.0 and Apache-2.0 respectively. |

## Identify the candidate

| Input | Revision | Use |
| --- | --- | --- |
| Current main | `56e54fc069c4c68642a409c432d8a64d0ad6f5e5` | Receiving and control checkout for the repair |
| Issued 13B input | `0ce7052bbedc9631c40f22b3e83373360ef70af0` | Remains the integration base |
| Historical receiver | `ff73ca64526cb29b796ae9584efe8f7393f80638` | Includes #227 and subsequent controls |
| Earlier #216 | `49626091ad992ff7d7ea64bb15790cba5416b7ab` | Preserved parent of the main merge |
| Failing tree | `c72d95a23408d1a5a88a657786d5130a939644f1` | Main plus the earlier #216 |
| Earlier permission and recovery repair | `f0cb4272b4c2e10eeb9d3a1442282790afc8f034` | Tree `f63b364b43281ee1b315b04a0af09f58fcf57a9b` |
| Plate fixture product | `2640a7074234a2143b89106f2df12637a23f9a79` | Tree `718d4458690aa38c6d4ad1cfc0f2a7b6b36669df` |
| Combined product and worker histories | `53ff83260eba509e84698eaa6aa8f28847a1c0e7` | Tree `02395cc1189e35ea8aea3bcf8374070d806b13d9` |
| Complete #191 evidence restored | `e7fe9a801061dad7b246957d3afa51b4b9444b8b` | Same application, tests and worker returns as the combined replay |
| #234 | `20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98` | Disposable combination only |
| Earlier repair plus #234 | `b8faa2b78096217c36764ab9aba6a8c8facde891` | Reproducible Git tree, no manual resolution |
| Plate fixture product plus #234 | `91cc3a6cc1ca880b9d4f7b3817cf519068044dcd` | Merge-tree check only |
| Combined product plus #234 | `567d129b081d056c1d0607ffbe34fd6cb87eb726` | Disposable tree only |
| #236 | `364353a95621fe79927d197e252227661a716b80` | Proposed control only |
| #158 | `801bf36b86515243906c2b69841bfa2b20013f2d` | Unmodified research files, disposable export only |
| #156 and #235 | `b624142bc6eb05c150ae5959508129865453cd45` and `7e08cd0c855d67b1e683a99923334b4b0b10ecdc` | Planning and ownership context only |

For the ready submission, fetch current main and the PR head in a clean full-history checkout. The product anchor includes the family and catalogue fixes. The tested commit may add reports. Only the return may change between testing and submission. Use a detached checkout of the latter. Record the actual remote head and compare it again before recording a decision. Stop if the tested product changed.

```bash
set -eu
git fetch origin main arena/491067c5-szm-forge
product=402de148d54cf2f8dbf17ef67478ae0d9efc8a3f
arch=20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98
lib=801bf36b86515243906c2b69841bfa2b20013f2d
head=$(git rev-parse origin/arena/491067c5-szm-forge)
tested=$(git show "$head:docs/reports/13B.001/return.json" | python3 -c 'import sys,json; print(json.load(sys.stdin)["tested"])')
git merge-base --is-ancestor "$product" "$tested"
git merge-base --is-ancestor "$tested" "$head"
git diff --exit-code "$product" "$tested" -- . ':(exclude)docs/reports/13B.001/**'
git diff --exit-code "$tested" "$head" -- . ':(exclude)docs/reports/13B.001/return.json'
git diff --check origin/main..."$head"
git diff --exit-code origin/main "$head" -- docs/reports/13.001
test "$(git rev-parse "$head:docs/reports/13.001")" = 9049c46727d0d96bf61681e70af8aae1f80f1ddb
test "$(git rev-parse "$head:docs/reports/13.001/return.json")" = 3fdca93a7daca4e00628875fb28e945aebc03fb6
git merge-tree --write-tree origin/main "$head"
```

Inspect the receiving tree. If main has moved, rebuild and replay the receiving revision. Preserve tested ancestry. Do not reuse a review after any product change.

## Plate history and receipt checks

Use the actual head in a clean worktree. Run the Bash blocks separately. On current main the genuine worker diagnostic must now return 0. The historical negative control is described below. Compare the full selection on both runtimes. From the same repository, replay the baseline in a separate worktree at `c89d4d75de0dfed71af9950aab5ab4522a39ad76`. Its mesh plate file must first fail at HTTP 422 instead of 201. Confirm that the same input still refuses geometry validation on mesh after the fixture repair. Inspect all thirteen patches, the unchanged GET after each rejection and the missing extrusion chain. On exact, check STEP solids, both circular edges and independently fitted STL rims.

Verify the published #191 bytes and review. Recheck #190 and #193 with verify_workers.py below. The [worker handover](worker-recovery.md) is complete. The pre-adoption replay reproduced the publication discrepancy. Current main includes #236. Use it to check worker bases, Git history and negative controls. Run `python3 -B -m unittest scripts.test_returns.ReceivingInputTests` there too. Neither a local trial nor an author replay supplies 13.003 C2. A different reviewer must replay the combined product from clean state, record actual values and units, the denial/substitution trace and reopening proof, and identify the exact reviewed head. A changed head needs another review.

## Defects and retest

| First affected work | Failure and cause | Correction and negative control |
| --- | --- | --- |
| 13.003, high | The reviewer tree produced 5 failures and 4 passes. The root lacked mandatory provenance and child nodes were evaluated as independent roots. HTTP staging accepted caller rights. | Evaluate each child under its real root, retain all ancestor denials and separate registry decisions. Inject reviewed model and registry declarations on the server, bound to provider, package, revision and SHA-256. No wildcard approvals. Missing metadata, changed bytes and invented browser credit cannot promote unknown rights. |
| 13.003, high | Duplicate asset ID returned 200. The old server began resolving bytes before it knew whether the project was valid. | Validate every reference and placement before any blob lookup. Reject duplicate asset IDs, package/path aliases, duplicate project occurrence IDs, malformed receipts and incompatible versions. Test the recovery snapshot, family placements, permissions, solve bindings and deterministic last-good archive. |
| 13.003, high | The browser fixture returned a constant receipt. A real second stage usually issues a different ID. | Request reuse only for the matching definition. Reinspect the source, permission restrictions and required file hashes against the stored receipt. A changed mesh must return 422. Two placements retain distinct poses and one receipt. |
| 13.002 and shared STEP adapter, high | Mixed-unit baseline lines 20 and 21 raised TS2322. A material revision could increment past the safe integer limit. | Reuse the exact STEP adapter and tests from #234. Validate numeric values before conversion. Check every increment with requireRevision, including occurrence overrides. The shared definition and sibling stay unchanged on failure. |
| Shared recovery, high | Chromium saw two writes after one failed autosave. A deterministic fake-timer test reproduced two calls where one was expected. Reconciling the legacy body rows scheduled the second write. | Suppress only the matching reconciliation update. A later edit can save. The test preserves the complete earlier snapshot and verifies recovery of the next deliberate edit. |
| Receiving controls, blocking | The ready worker copies lacked authenticated ownership and #191 was already published. Discovery and final validation disagree on a report-only base. | Preserve the submitted bytes, recompute in isolation and route the mismatch to Codex 1. No worker signature or receipt is inferred. |

## Independent procedures

### Reproduce the recovered worker checks

The first combined product with the two authenticated worker histories was `53ff83260eba509e84698eaa6aa8f28847a1c0e7`. Refresh the remote-tracking refs in a full-history clone of this repository. Export CONTROL as the absolute path to a separate clean main checkout. The new head also restores the full #191 directory, checked against the main tree. Run the checker from the control root, with the explicit path to the report from the candidate worktree. It reads the live ledger, checks the original branches, compares published bytes and runs the selected checkout's receiving policy. No reservation, approval or stamp occurs.

```bash
candidate="$PWD"
(cd "$CONTROL" &&
git fetch --no-tags origin main arena/491067c5-szm-forge arena/64f9eae6-szm-forge arena/1c4cd734-szm-forge &&
head=$(git rev-parse origin/arena/491067c5-szm-forge) &&
tested=$(git show "$head:docs/reports/13B.001/return.json" | python3 -c 'import sys,json; print(json.load(sys.stdin)["tested"])') &&
PYTHONPATH=. python3 -B "$candidate/docs/reports/13B.001/verify_workers.py" "$tested" &&
PYTHONPATH=. python3 -B "$candidate/docs/reports/13B.001/verify_workers.py" "$head")
```

On the historical control `ff73ca645` expect exit 1 after verifying both receipts, with “Wrong input for 13.001” and “Wrong input for 13.003”. On main containing #236 and #235 verify all three inputs and reject the unfinished 947f2248 checkpoint. A diagnostic trial can use a disposable detached worktree at the combined product. Merge the pinned #236 and #235 there, then run the same check from that root. The trial accepts all three rows. Supplying the old `947f2248` checkpoint instead rejects unfinished 13.002. Never push the trial, issue work from it or substitute it for the receiving branch.

### Reproduce the environments

Use Bash on Linux x86-64. The [version inventory](evidence/plate-retest.json) records exact installed distributions and hashes of the initial local builds. The optional test environment extends the exact set in a separate venv. Gmsh was used only in local tests. No packages, models or supplier assets are redistributed. Use a new scratch directory and run from the combined product root. The following uses uv and CPython 3.12.14.

```bash
export scratch=$(mktemp -d)
export PYTHONPATH=.:ai_service OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
python3 -B - "$scratch" <<'PY'
import json, pathlib, sys
versions = json.loads(pathlib.Path('docs/reports/13B.001/evidence/plate-retest.json').read_text())['python_distributions']
versions['option'] = dict(versions['exact'], **versions['option'])
for name, pins in versions.items():
    (pathlib.Path(sys.argv[1]) / (name + '.txt')).write_text(''.join(f'{k}=={v}\n' for k, v in pins.items()))
PY
for v in mesh exact ai option; do
  uv venv --python 3.12.14 "$scratch/$v"
  uv pip install --python "$scratch/$v/bin/python" -r "$scratch/$v.txt"
  uv pip check --python "$scratch/$v/bin/python"
done
export MESH="$scratch/mesh/bin/python" EXACT="$scratch/exact/bin/python"
"$scratch/ai/bin/python" -B -c 'import ai_service.main as ai; print(len(ai.app.routes))'
HF_HUB_OFFLINE=1 HF_HOME="$scratch/hf" "$scratch/option/bin/python" -B -m pytest -q -rs ai_service/tests
for d in 'new ui' webui webui/backend; do (cd "$d" && PUPPETEER_SKIP_DOWNLOAD=1 npm ci); done
(cd 'new ui' && npx playwright install chromium)
```

Run the Python transfer, adapter and overlay commands below with the mesh interpreter. Run the control replay with the checkout on PYTHONPATH. Keep separate document directories. The capability CLI must exit 2 in the mesh environment and 0 on exact. The mesh report must deny STEP and exact B-Rep. The CAD commands exercise identical files with each environment.

### Product suites

The optional cross-owner research procedure uses a separate `RESEARCH` interpreter. Use CPython 3.12, Linux, the service requirements, optional adapter dependencies and separate CAD environments. The exact run used CadQuery 2.8.0 and OCP 7.9.3.1.1. The mesh environment used requirements-mesh-test.txt, pytest, networkx 3.2 and ezdxf. Use Pint 0.25.2 and CoolProp for the material reference. Networkx and ezdxf were required by additional drawing checks. Keep checkout-relative imports on PYTHONPATH. Install the locked dependencies in new ui, webui and webui/backend. Use local temporary storage for each run.

```bash
r=docs/reports/13B.001
export SZM_CAD_DOCUMENT_DIR="$scratch/cad-docs" PERSIST_STATE=0 SZM_FORGE_DATA_DIR="$scratch/state"
export PYTHONPATH=.:ai_service OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$MESH" -B -m pytest -q tests/test_asset_bundle.py tests/test_asset_transfer.py
"$MESH" -B -m pytest -q -rs tests/test_asset*.py tests/test_{supplier_index,usd_scene,sdf_scene,simready_manifest,mjcf_scene,family_occurrence,traceable_materials}.py tests/security
"$MESH" -B "$r/replay_staged_transfer.py"
"$MESH" -B "$r/replay_asset_overlay.py"
"$MESH" -B "$r/replay_workflow.py"
"$EXACT" -B "$r/replay_workflow.py"
python3 -B "$r/replay_receiver.py"
python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev
"$EXACT" -B -m cad_service.capability
if "$MESH" -B -m cad_service.capability; then exit 1; else test "$?" = 2; fi
"$EXACT" -B "$r/replay_mass.py" exact
"$MESH" -B "$r/replay_mass.py" mesh
"$MESH" -B "$r/replay_mesh_history.py"
"$MESH" -B docs/reports/13.002/replay.py "$scratch/cube.json"
node docs/reports/13.002/replay.mjs "$scratch/cube.json"
unset SZM_REQUIRE_EXACT
"$MESH" -B -m pytest -q -rs tests/test_cad_plate_hole.py
SZM_REQUIRE_EXACT=1 "$EXACT" -B -m pytest -q -rs tests/test_cad_plate_hole.py
cad_files=(tests/test_{cad_*,plate_extrusion,sketch_plate_013,exact_primitive_exports,open_sketch_mass,family_occurrence,part_contract,mate_reference_preservation,contact_classification}.py)
SZM_CAD_DOCUMENT_DIR="$scratch/exact-docs" SZM_REQUIRE_EXACT=1 "$EXACT" -B -m pytest -q -rs "${cad_files[@]}"
SZM_CAD_DOCUMENT_DIR="$scratch/mesh-docs" "$MESH" -B -m pytest -q -rs "${cad_files[@]}"
(cd webui && npm run test:catalog && npx tsc --noEmit && npm run build -- --outDir "$scratch/dashboard")
(cd webui/backend && npm test -- --runInBand)
(cd 'new ui' && npx tsc --noEmit && npm test && npm run build -- --outDir "$scratch/workshop")
(cd 'new ui' && SZM_CAD_TEST_PYTHON="$MESH" SZM_REQUIRE_MESH=1 bash ../scripts/with_cad_service.sh npm run test:e2e -- --retries=0)
```

Replay the native commands in the #191 report. Compare the 10 mm cube at 7.85 g/cm³ and 7850 kg/m³, the density change to 2700, missing density and the 422 negative control. Check that the live ZIP restores the SDF by digest without mesh bytes. Repeat the failed import and interrupted autosave from a clean browser profile and reopen in a separate process.

### Packaged dashboard and native checks

After building both web packages above, run the separate dashboard cases from the repository root. Use an unused local port and a disposable document directory. This session used system Chromium 156.0.8078.79 via `SZM_CHROMIUM_PATH` and a temporary Playwright launch option. The documented invocation uses the Playwright browser installed for the lockfile.

```bash
for py in "$MESH" "$EXACT"; do
  (
    export SZM_DASHBOARD_DIST="$scratch/dashboard" SZM_WORKSHOP3D_DIST="$scratch/workshop"
    export SZM_FORGE_DATA_DIR=$(mktemp -d) HOST=127.0.0.1 PORT=18331
    export SZM_DASHBOARD_URL=http://127.0.0.1:18331 CAD_SERVICE_URL=http://127.0.0.1:8010
    node webui/backend/server.js >"$scratch/dashboard-server.log" 2>&1 &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    cd 'new ui'
    SZM_CAD_TEST_PYTHON="$py" bash ../scripts/with_cad_service.sh npm run test:e2e -- --reporter=list --retries=0 world-bounds.spec.ts
  )
done
g++ -std=c++20 -Wall -Wextra -I src src/Assembly/AssemblyGraph.cpp src/Data/SceneGraph.cpp src/Mechanical/{Library,Ports,Compatibility}.cpp tests/test_assembly_family_occurrence.cpp -o "$scratch/family"
"$scratch/family"
g++ -std=c++20 -I src -I "codes/code 7/src/3rdParty/json/single_include" src/Mechanical/{Ports,Compatibility,Json,Library}.cpp tests/test_mechanical_library.cpp -o "$scratch/mech"
"$scratch/mech"
cmake -S . -B "$scratch/native" -G Ninja -DSZM_BUILD_WEBUI=OFF -DBUILD_TESTING=ON
cmake --build "$scratch/native" --parallel 2 --target $(ctest -N --test-dir "$scratch/native" | awk '/Test *#/{print $NF}')
ctest --test-dir "$scratch/native" --output-on-failure
```

Use the repository's tracked EnTT checkout, X11 development files, GLM and Eigen. The local default native profile used Debian development headers in a user-local prefix, the system X11 library, the configured OpenCV fallback and CMake's pinned downloads. The full Linux desktop build runs separately in GitHub Actions. Neither is a device test.

### Optional cross-owner trial

This historical recipe predates the four merge conflicts identified above. Do not apply this trial to the receiving branch. Full research measurements below come from the earlier inputs and confer no credit on this revision. Use another clean disposable directory for the combined tree. Use the separate 46-package interpreter from #158. The research head advanced from `febc50c87879c2da950b908efec2d9b30ccaf668` during testing. The repeated capture and 26 library checks used the later pin in the table. The capture command checks every declared product input against Git. No registered research receipt or migration changes in this procedure.

```bash
tree=$(git merge-tree --write-tree "$product" "$arch")
test "$tree" = 58d17253159d52c15479453d351b7aa611471a66
git worktree add --detach "$scratch/combined" "$product"
cd "$scratch/combined"
git merge --no-commit --no-ff "$arch"
test "$(git write-tree)" = "$tree"
git archive "$lib" docs/engineering/research | tar -xf -
"$RESEARCH" -IB docs/engineering/research/trials/environment.py --check
"$RESEARCH" -B -m unittest docs.engineering.research.knowledge.checks docs.engineering.research.trials.early.checks
"$RESEARCH" -B -m docs.engineering.research.trials.revalidate --capture "$tree" >"$scratch/capture.json"
for mode in exact mesh; do
  py=$EXACT
  if test "$mode" = mesh; then py=$MESH; fi
  export SZM_CAD_DOCUMENT_DIR="$scratch/combined-$mode"
  "$py" -B docs/engineering/research/trials/products/assembly.py --backend "$mode"
  "$py" -B -m pytest -q -rs tests/test_{measurement_integrity,assembly_integration_integrity,bom_integrity,result_validity,cad_service_contract,gear_sketch_integrity,part_contract,mate_reference_preservation,contact_classification,family_occurrence,cad_document_*,cad_mass_properties,cad_thread_contract,part_source_rights,asset_permissions}.py
done
"$EXACT" -B -m pytest -q ai_service/tests/test_plan04*.py ai_service/tests/test_telemetry_integrity.py tests/security/test_service_boundaries.py tests/core_engineering tests/test_step_two_pass.py
(cd 'new ui' && npm ci && npx tsc --noEmit && npm test -- src/offline/partContract src/offline/materialBinding src/offline/assetRefs src/offline/stepImport src/offline/mixedUnitBaseline src/store/ProjectContext.persistence src/offline/projectPersistence src/offline/familyOccurrence src/components/assets)
```

### Landing order and owners

1. **Completed on main.** #236 and #235 resolved [the receiver discrepancy](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8145539114). Compare dispatch.base_accepted, returns.carried, returns.require_batch and finish.candidate. Require the same verified report-only ancestry everywhere. Retain rejection of any product delta or unverified lineage. The authenticated #190 and #193 histories are now in the combined product. Use the verified receipts from current main.
2. **An independent reviewer** should replay #216 on the exact receiving revision, including C2 on 13.003. Keep reviewer evidence outside the PR until the integrator validates it. Any new commit requires fresh review. Preserve #190 and #193 until accepted integration is verified.
3. **The delegated integrator** can land #216 with tested history intact only after approval and green checks. Recheck the product on main. Then refresh #234 against that exact main, repeat both kernels, solver checks, typed arrays, geometry fingerprints, occurrence material override and research replay. Obtain separate authorization for its landing. Do not activate migrations or dispatch a batch as part of this replay.
4. If #234 lands first, repeat the receiving merge in isolation before updating #216. In either order the shared STEP files must match exactly. The combined part contract must retain both geometry imports, material selection, all checked increments and the new recovery guard. Any changed input reopens verification.
