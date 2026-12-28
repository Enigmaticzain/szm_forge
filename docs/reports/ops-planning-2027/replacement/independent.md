# Replacement operator replay · 28 December 2026 UTC

I started with the [annual guide](../../../../agent_plans/annual/guide.md), then checked the working agreement, [operations](../OPERATIONS.md), live board, [transition ledger](../legacy/TRANSITION.md) and GitHub discussion. I used Python 3.12.14 and Git 2.56.1 on Linux. This was a read-only planning drill. I assumed no assignment, opened no claim and issued no work.

## 42.A, 42.C and 42.D · Who should do what next?

**Hold 13B.001 on draft [#216](https://github.com/Enigmaticzain/szm_forge/pull/216).** The existing batch 13B integrator reported the blocked checkpoint on `arena/491067c5-szm-forge`. Preserve 13.001 (#191) and recover 13.002 (#190) and 13.003 (#193) through that integration. The first live read stopped with `Plan withheld. Refresh #156` during a planning update. After checking the PR and branch head I repeated the read successfully at `4b32d9df499d445e236307d2fc40ce1b1aa3d31e`. The 01:21 UTC recheck on `04fcaffda0d4b817f7e71765ccc264f1fdec4702` confirmed the same decision.

| Read | Finding |
|---|---|
| Main control | `ff73ca64526cb29b796ae9584efe8f7393f80638`. [Hosted build](https://github.com/Enigmaticzain/szm_forge/actions/runs/52073874108/job/161014645205) succeeded. Installed bytes remain unverified. |
| 12B working product | `0ce7052bbedc9631c40f22b3e83373360ef70af0`. The diff to `7eba4da4d17e317cf725381fb25022b128dc5ca4` contains only `docs/reports/12B.001/return.json`. The receiving validator still needs the separately reviewed correction described in the ledger. |
| Earlier work | 11.008 uses `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. Retain its published return, #124, #179 and alternate `arena/432b2126-szm-forge`. The package source is `b820db30d80e690c9a2c93386ebfff835a00dc05`. |
| Authority | Ledger `e007bdd6b53ad14374e99e73c0623db563efbc90` had no active claims. Main was unprotected. Verify ownership or arrange an authorized transfer before resumption. Preserve the #231 receipt for 24.001, whose working SHA is still null. |

The [coordinator](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8113800719) identified the shared Workshop and persistence patches. The subsequent [failed independent replay](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346) covers head `49626091ad992ff7d7ea64bb15790cba5416b7ab`, checkpoint `f7a465eb40999f49bbabb1d38fdc0a6663d806de` and trial merge tree `c72d95a23408d1a5a88a657786d5130a939644f1`. I read both comments and found zero formal reviews. The reviewer reported five receiving asset failures, a duplicate asset reference getting HTTP 200 and a TypeScript error also on main. Keep main's permission checks, supply server receipt metadata, reject duplicate identities and repeat the combined checks and independent review on the repaired head. These are the reviewer's results. I did not rerun the product.

After verifying the authorized owner, resume on trusted current main with `python3 -B scripts/plan.py --resume 13B.001 --live`. Keep 14 closed until verified publication. The board showed zero eligible annual IDs and zero of 48 signed handoffs. 68.001 has no annual product. Protected ownership, qualification through 57B and separate owner migration remain outstanding.

## 42.T · Cold recovery

All 534 generated files matched the committed SHA-256 digests. At `4b32d9df4`, [cold.py](cold.py) exported the compiler, guides, input sources and checks from one committed tree. Inside scratch it removed all pages, registry and calendar, regenerated 19,424,869 bytes and verified 10,980 unique IDs. Corrupting `library/68.md` and `registry.jsonl` separately caused each verification to exit 2 with the affected filename. Each rebuild restored every hash. The final verification changed zero files and the disabled board remained identical. Registry SHA-256 was `419f6c9e2ad66bd53eaeb4c3f8b937b30d9e6fcdc91e35d7e1468a7ba8056f49`. The complete path and digest map hashed to `5abc5c46a910fc4d9ca114ff2bb54c150693112850558cbee41db569bcd80af1`. The run took 51.8 seconds. A repeat at `04fcaffda` took 38.6 seconds and reproduced both digests. Live ownership transfer and production recovery remain untested.

## 41.9 · Recovering a single brief

I recovered all 10,980 assignment briefs from the committed library and linked records. At `04fcaffda`, [briefs.py](briefs.py) read Markdown, the registry and the linked protocols independently of the compiler. It isolated 10,400 core and 48 monthly rows with their inputs, scope, action, stage evidence, expected result and failure control. For each of 532 B rows it used the registry scope and the entire worker matrix. Recovery comes from the shared protocol and B instructions. The consumer rejected 66,944 in-memory deletions of required fields or recovery instructions. For 599B.001 I found four input reports, report-only scope and a stale candidate manifest challenge. These checks establish retrieval. They cannot establish engineering applicability to a future revision.

## 41.22 · Portable skills

All 19 guides produced offline evidence. I used the [index](../reconstruction/index.py) and [portable controls](../reconstruction/portable.txt) as plain files. [skills.py](skills.py) prints the source, step, observations and recovery for each guide. The ten existing guides cover thread travel, digest handover, gear direction, rights, lineage, adapters, conflicting dimensions, document ancestry, reorder and reviewer separation. The nine specialists cover journal recovery, volume, shaft constraints, axial response, grounded answers, telemetry gaps, inspection uncertainty, scene scale and delivery. The real package verifier returned verified, mismatch and verified after changing one served byte and restoring it under the same archive name. The serial exercise took 1.23 seconds with 60,188 KiB peak child RSS.

These are synthetic controls and source traces. The roles and sealed spring example are simulated. No native skill loader, graph service, provider access, model weights or physical hardware were required. Real application replay, model reload, independent engineering sign-off, device alignment and installation remain with the relevant specialists.

## Reproduce from the repository root

Use a full checkout for the live command. The first two checks read committed HEAD, ignoring local edits. All other offline checks use the checkout. The three unit tests passed on the clean export, covering missing or wrong bridges, duplicate or stale ownership and a stale UI package.

```sh
r=docs/reports/ops-planning-2027
python3 -B "$r/replacement/cold.py" --check
python3 -B "$r/replacement/briefs.py" --check
python3 -B "$r/replacement/briefs.py" --show 599B.001
python3 -B "$r/reconstruction/index.py" --check
python3 -B "$r/replacement/skills.py" --check
python3 -B -m unittest scripts.test_annual_runtime.Operator.test_authority_requires_bridge_complete_index_and_matching_registry scripts.test_annual_runtime.Operator.test_duplicate_stale_claim_draft_and_missing_receipt_source scripts.test_workshop_identity.WorkshopIdentityTests.test_stale_ui_under_correct_filename_fails
python3 -B scripts/plan.py --annual operate
python3 -B scripts/plan.py --annual operate --task 11.008
python3 -B scripts/plan.py --annual operate --task 24.001
python3 -B scripts/plan.py --annual operate --task 13B.001 --live
```
