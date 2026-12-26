# 14B.001 — blocked discovery checkpoint (2026-12-26)

## Gate and control revision

- Supplied task branch: `arena/540436e5-szm-forge`, not renamed or switched. It started at current `origin/main`: `46b2c62d51a19dc8f685f383682791225db6dc41` (merge of PR #217).
- The checkout was initially shallow. `git fetch --unshallow --no-tags origin main` and `git fetch --no-tags origin '+refs/heads/*:refs/remotes/origin/*'` completed; `git rev-parse --is-shallow-repository` then returned `false`.
- `python3 -B scripts/plan.py --check`: exit 0; 252 workers, 57 worker batches, 48 integrations, 105 sets.
- `python3 -B scripts/plan.py --context 14B.001`: exit 0, but `product_sha` is `null`; `approved_product_sha` is `999b7a9db195b078de492828cf5419fbb72f895f`. The latter is not an execution input. The checkpoint base is current main only, not a claim that batch 14 was issued.
- `python3 -B scripts/plan.py --launch 14B.001 --holder 'Arena integration agent' --branch arena/540436e5-szm-forge`: exit 2. Exact refusals:

  ```text
  Ownership is not activated on https://github.com/Enigmaticzain/szm_forge.git. No assignment may start, resume or be submitted as ready there. Open PRs and local files are not a substitute. The repository owner enables it with scripts/claims.py activate.
  Plan withheld. 14B.001 is not issued now. The active stage is 13. Run --next --live.
  ```

- `python3 -B scripts/claims.py doctor`: `reachable=true`, `push_authorized=true`, `activated=false`, `claims=0`, `ledger=not initialised`. No claim was acquired; the owner-only activation was not attempted.
- `python3 -B scripts/plan.py --next --live`: stage 13; identifies open 13.003 PR #193 as reporting base `7eba4da4d17e317cf725381fb25022b128dc5ca4` instead of issued `0ce7052bbedc9631c40f22b3e83373360ef70af0`. 13B PR #216 is draft and reports `DIRTY` on head `49626091ad992ff7d7ea64bb15790cba5416b7ab`.
- Existing integration search: no `14B.001` PR or issue, and no remote head `integration/batch-14-product` or `arena/540436e5-szm-forge` at discovery time. The supplied branch is preserved; no alternative branch was created.

## Worker matrix (read-only discovery)

| ID | Original/observed base | Actual worker tested head / PR head | Changes and missing work | Next owner |
| --- | --- | --- | --- | --- |
| 14.001 | merge base `4b12002cac1ae90b4ac749099442df04b650744c`; no worker return to confirm issued base | `3b04fcf4fff9c22cc396ffe74652da4194abfbb8` (PR head; no separately recorded tested revision) · [PR #218](https://github.com/Enigmaticzain/szm_forge/pull/218) | Only `cad_service/family_generator.py` (+558) and `tests/test_family_generator.py` (+146). No return/report or registration in `cad_service/standard_parts.py`, `cad_service/documents.py` or `webui/src/components/CadWorkbench.tsx`. `required-return` failed; packaging in progress when observed; no review decision. | Parametric CAD engineer: restore return and inspect catalogue/workbench registration, then combined replay. |
| 14.002 | `4b12002cac1ae90b4ac749099442df04b650744c` | tested `d423ae7fcfe0478ae1aa446086cefe9608582c16`; PR head `f33fc3e29d71584f04a539770ff7b74297c92b3a`; merged at `46b2c62d51a19dc8f685f383682791225db6dc41` · [PR #217](https://github.com/Enigmaticzain/szm_forge/pull/217) | Main contains `src/Assembly/{AttachmentManager.cpp,Definitions.hpp,Mates.hpp}`, CMake registrations and two tests. Worker return remains `working` and requests separate replay. Proposed `src/Workshop3D/AttachmentPanel.cpp` inspector hunk was not applied. | Independent mechanical reviewer; then batch-14 lead for any reviewed shared hunk. |
| 14.003 | No worker branch/report found | None found; board reports `no merged return` | No matching open/closed PR or reserved files (`new ui/tests/e2e/supplier-asset.spec.ts`, `scripts/qualify_supplier_asset.py`, `tests/test_supplier_pilot.py`) in inspected current refs. The NVIDIA package and offline/rights/geometry proof are unverified. | Supplier integration reviewer: recover under 14.003; attempt NVIDIA independently, keep any fallback separate. |
| 15.001 | `4b12002cac1ae90b4ac749099442df04b650744c` | tested `213476b1c68b67c483701a57d8d5a6bd7897b96d`; PR head `c33cb8ae99bd8b16f5c0167a49fee49e31a67c74` · [PR #219](https://github.com/Enigmaticzain/szm_forge/pull/219) | `cad_service/standard_parts.py`, `webui/src/components/CadWorkbench.tsx`, `src/Assembly/FastenerDataTypes.hpp`, and evidence. Shared/test proposals under `docs/reports/15.001/proposed/`: `main-starts-comment.patch`, `thread-record-fields.patch`, `test-cad-thread-contract.patch`, `test-thread-section.patch`. The unchanged base tests report 3 failures; worker isolated overlay reports 86 passed, 4 skipped, 327 subtests passed. GitHub packaging failed when observed; required-return passed, no review decision, still draft/working. | Fastener specialist + separate reviewer; integration lead decides/replays the exact proposed hunks. |

The planned 14.001/15.001 overlap is `cad_service/standard_parts.py` and `webui/src/components/CadWorkbench.tsx`. PR #218 currently does not change those paths; PR #219 does. Do not assume a clean overlap or silently merge the full branch. `14.002` is already present through PR #217, but its report is still `working` and not an acceptance record. No combined behavior or measurements were independently verified in this checkpoint.

## Baseline evidence and limitations

- `git diff --check origin/main...HEAD`: exit 0 at `46b2c62d51a19dc8f685f383682791225db6dc41` (no product diff then).
- `python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev`: exit 0, 57 tests OK in 30.294 s. Tooling only.
- `python3 -B scripts/forge_dev.py doctor`: exit 0. Debian 12, Python 3.11.2 (`/usr/bin/python3`), 2 logical CPUs, 4,034,452 KiB RAM; git/g++/node/npm present; cmake/ctest absent; fastapi, pytest, cadquery, httpx and `libGL.so.1` unavailable to that interpreter. No dependencies were installed; no native, Python product, CAD, Workshop build/browser, solver or end-to-end combined checks ran.
- No independent reviewer, supplier package, device, hardware or release qualification was claimed. No product code or third-party payload was copied; the only permitted changes are this checkpoint report and `return.json`.

## Exact safe resume

1. Repository owner only: `python3 -B scripts/claims.py activate --authorized-by Enigmaticzain` (once; the repository was confirmed reachable and push-authorized but unactivated).
2. `python3 -B scripts/plan.py --next --live` and resolve stage 13, including the wrong base on [13.003 PR #193](https://github.com/Enigmaticzain/szm_forge/pull/193) and the draft [13B PR #216](https://github.com/Enigmaticzain/szm_forge/pull/216). Do not start a later set ahead of the dispatcher.
3. Once 14B is issued, from the supplied branch: `git fetch --no-tags origin main && python3 -B scripts/plan.py --launch 14B.001 --holder 'Arena integration agent' --branch arena/540436e5-szm-forge` (must exit 0 before product edits).
4. `python3 -B scripts/plan.py --context 14B.001` and `python3 -B scripts/returns.py board 14 --github`. Use the real issued `product_sha`; do not substitute the owner-approved historical SHA or the checkpoint base.
5. Recover missing 14.003 and 14.001 evidence, inspect the 15.001 proposals in isolation, preserve 14.002, then replay every acceptance/negative control on one revision and request a different reviewer. Keep `blocked` or `working` until product checks and review pass; never publish a partial handoff.

Rollback: no product edits occurred. If this checkpoint is withdrawn, revert only its report commit. No PRs, branches, assets or acceptance records were closed, merged, deleted or altered by the checkpoint.
