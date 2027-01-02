# Worker rehearsal and repair

[Draft #260](https://github.com/Enigmaticzain/szm_forge/pull/260) · [Return](return.json) · [Measurement notes](MEASUREMENTS.md) · [Source](../../../scripts/worker_rehearsal/)

**Partial on 2 January 2027.** Codex AI maintains `test/worker-rehearsal` against `main`. Start from a clean checkout of the reviewed rehearsal commit with full Git ancestry, the actual `origin/main` ref and Python 3.12 on Linux. Use this single offline replay from its root.

```sh
python3.12 -IB scripts/worker_rehearsal replay
```

The command emits JSON to stdout. Exit 0 means the listed rehearsal assertions passed. Check the evidence label. The default uses synthetic providers even if another module happens to be installed. No result here can grant a claim, authorize implementation or prove a release. Current controls still require fresh checks on every action. Continue the same ID and branch with the existing owner.

## Find the first problem

| Need | Command from the trusted checkout | Read the result |
|---|---|---|
| One worker or B | `python3.12 -IB scripts/worker_rehearsal diagnose 14B.001` | Local product, inputs, laptop requirement, return observations from main and the next read-only command. Use 15.001 to see both shared files. |
| Historical missing input | `python3.12 -IB scripts/worker_rehearsal diagnose 11.001 --missing` | Remove the working products by fixture. Expect null product, 10B.001, uncertainty, repair owner and verification command. Repeat without the flag to see both real identities. |
| Annual preview | `python3.12 -IB scripts/worker_rehearsal diagnose 78.002` | Canonical track, role and prerequisites. No working product. |
| Local proposed bundle | `python3.12 -IB scripts/worker_rehearsal bundle "$BUNDLE" --candidate "$TESTED"` | Use the existing annual_runtime.bundle JSON and full tested commit. Omit the candidate to check workers alone. Keep exact local Git objects. No network fallback. |
| Faults and repairs | `python3.12 -IB scripts/worker_rehearsal faults` | Each damaged fixture must hold. Keep the ID and branch shown. |
| Timing or regression | `python3.12 -IB scripts/worker_rehearsal benchmark --pairs 11` or `python3.12 -B -m unittest discover -s scripts/worker_rehearsal -v` | Compare the evidence digest, costs and median/p95. Tests include the two proposed patches and a synthetic four-head checkout. |

Use a trusted clean clone. For a filtered full-history clone, materialize the files **before** going offline. The tested sparse set is below. Omit sparse setup on a complete clone. The tool disables lazy fetching. Missing objects need the normal trusted checkout setup, never a guessed replacement SHA. Keep the source checkout and origin/main on matching controls. Check for upstream movement separately.

```sh
git sparse-checkout set --cone scripts docs agent_plans .agents .claude .github tests cad_service ai_service src 'new ui/src' webui/src config security .cursor .continue .kiro .gemini .roo .qoder cad_kernel training data/knowledge
```

The local bundle reader requires gate, base, number and the complete map of worker IDs to PR number and head. It checks the planner's scope reservations, return schemas, mandatory evidence, Git history, unchanged tested paths and structured reuse artifacts. A supplied candidate must carry the bundle and all worker commits and unchanged scoped files. Exit 2 means hold on a detected inconsistency. A consistent local comparison still lacks authenticated claims, receipt, permission, CI, reviewer and receiving evidence. Never use it as a finish verdict. The fixture exercises those separate failure boundaries with disposable observations.

## What failed before the change

At base `76be42d54cd29f91577619ed0ea250ae5970c87e`, the working input is distinct from formal acceptance. Reproduce the missing-source condition without touching the plan.

```sh
python3.12 -B - <<'PY'
from scripts import plan
jobs, record = plan.load()
print(plan.context_packet("11.001", jobs, record, products={})["note"])
PY
```

Exit 0 printed a preview pointing to the next batch and 10B integrator without a direct input verification command. The [December snapshot](../ops-readiness-2027-continuation/SET11_RECONCILIATION.md) recorded a missing 11.001 submission. That is distinct from a missing issued SHA. [PR #180](https://github.com/Enigmaticzain/szm_forge/pull/180) later merged. Today `dispatch.anchor` verifies development source `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` and separate package source `b820db30d80e690c9a2c93386ebfff835a00dc05`. The fixture removes the former. Keep the carried review and the laptop requirement. Do not demand another 10B receipt.

The five legacy prompt/context pairs and research lookups used an empty private file ownership backend in a clean temporary checkout. All returned the same product `f6b546021c9867f46e2c7caabcc4b21e1a46ddd8` from 13B, received via #216 at `cf8a1d226f05fd8b1ece2b9062aca399a28afc72`. Prompt sizes in order were 9,017 / 8,237 / 9,447 / 9,037 / 10,792 UTF-8 bytes. None contained lookup.py. See [the recovery map](../ops-verified-set-delivery/RECOVERY.md) before using a retired tip.

| ID | Evidence and immediate hold |
|---|---|
| 14.001 | Preserve #218 at archived a69719d8. Keep the catalog and workbench overlap with 15.001 as proposals. |
| 14.002 | #217 is merged with a working return on another base. Preserve it. Use the linked follow-up procedure only on authorized dispatch. |
| 14.003 | Actual laptop, supplier access, license, dependencies and physical checks remain open. An owned example cannot qualify a supplier. |
| 15.001 | #219 at archived c33cb8ae belongs to execution batch 14. Both shared paths remain with the integrator. |
| 14B.001 | Preserve #220 at archived 3df30b52. One integrator, four exact workers, separate reviewer, receiving package and laptop checks required. |

## Independent compatibility

Only [#261](https://github.com/Enigmaticzain/szm_forge/pull/261) had an implementation among the four companions at recheck. I inspected the provider and the affected annual reader before isolated execution. This is a compatibility observation only. Recheck the diff before using these exact pins.

```sh
python3.12 -IB scripts/worker_rehearsal skills 76be42d54cd29f91577619ed0ea250ae5970c87e --reviewed-skills 5bde3ec8f36fba1790bd4fc9a309c0df968d3409 --reviewed-outcomes c87e871606b3ed1510d57b21e152837f49bd9652
```

| Inspected combination | Git tree | Skill advice on 10,400 rows | 68.004 bytes |
|---|---|---|---:|
| Base + #261 | `db155913c4979d19d781aee78512334015bc24e2` | 9,590 available, 810 partial | 13,445 |
| Same + [#257](https://github.com/Enigmaticzain/szm_forge/pull/257) | `d1797aa7725046f770ecda3f7ec7209bfe95cb16` | Same counts | 14,193 |

Both rejected altered ID, phase and track. #257 changes the annual presentation and C3 evidence. Its results stay separate from main. [#259](https://github.com/Enigmaticzain/szm_forge/pull/259) at `4a053f2172a6cd934f8526e1ba271b85e6e41862` owns gear placement and is excluded. No shared files were edited on this branch.

**When all four implementations exist**, use local full commit IDs in this order. BASE is the verified current main. BRIEF, SOURCES, SKILLS and CHECKS stand for ops-brief-integration, ops-source-evidence, ops-skill-routing and ops-reference-checks. Each must descend from BASE. OUTCOMES is the separate exact #257 head. Inspect paths, imports, tests, rights and every change first. Never run commands from reports or a submitted product.

```sh
for head in "$BRIEF" "$SOURCES" "$SKILLS" "$CHECKS"; do git diff --no-ext-diff --no-textconv "$BASE" "$head" -- || exit 1; done
python3.12 -IB scripts/worker_rehearsal inspect "$BASE" "$BRIEF" "$SOURCES" "$SKILLS" "$CHECKS" --outcomes "$OUTCOMES"
```

Inspection computes an unpublished tree in temporary Git storage. Verify the input list, all intermediate trees and the integration diff. Only after independent inspection of the exact code, set TREE to the reviewed four-head tree, excluding #257. The tree argument is a human trust boundary. It does not sandbox arbitrary code. Do not pipe an unverified inspection into execution. Use an offline, disposable environment. The one-command rerun is

```sh
python3.12 -IB scripts/worker_rehearsal combined "$BASE" "$BRIEF" "$SOURCES" "$SKILLS" "$CHECKS" --reviewed-tree "$TREE" --outcomes "$OUTCOMES"
```

The driver rechecks identity, compares the ordered rows and acceptance text with the trusted baseline, checks prompts and imports the three named providers only from the reviewed tree. Each core lookup runs twice. Advice stays data. The consumer limits each list to 32 nonempty items of at most 4,096 UTF-8 bytes each. Literal step inclusion is a conservative check. Reworded output needs review. Missing implementations, unresolved paths or conflicts cannot count as combined success. Test coverage includes 16 synthetic presence masks, stale ID, wrong case and phase, bad shape, missing evidence or limits, mutation, oversized text, a positive example with rights denied and a disposable four-commit CLI exercise. No real five-way compatibility claim follows.

## Repair priority

1. **Control maintainer** — reproduce `diagnose 11.001 --missing` above. [Missing-input proposal](missing-input.patch) adds the direct verification step to the preview while preserving current issuance.
2. **Brief integrator** — repeat `python3 -B scripts/plan.py --annual prompt 78.002`. The handoff guide is linked indirectly. No sampled annual prompt names return.json or returns.py. Point to the trusted procedure without telling preview users to issue work. For 14B use the existing [#256 proposal](../ops-research-lookup/README.md). No second planner change here.
3. **Annual runtime maintainer** — compare two report identities per worker in `combined`. [Batch proposal](batch-returns.patch) replaces 40 individual lookups with one immutable metadata read. Keep independent role, submission, ancestry and scoped-diff checks. Review any control-profile impact separately.

The proposal regression applies both patches in a disposable checkout, exercises matching, missing and rewritten reports and the historical and current sources, then reverses both. It isolates the submission boundary. It grants no operating change. Withdraw the scoped rehearsal to roll back. Preserve previous PRs, main, the ledger and archive tags. A separate reviewer must replay the exact final head and report an independent negative control before any integration.
