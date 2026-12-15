# 1.002 · Release workflow review handoff

**Disposition: not accepted; diagnostic evidence only.** The #48 depth expression is demonstrably wrong for a second input. The two actual review inputs do not merge cleanly, so there is no clean combined build identity or releasable combined SHA to certify. See [workflows.md](workflows.md) for commands, controls, static trace and limitations.

- Owner: release tooling reviewer. Next: release/integration owner, then an independent reviewer. Scope: these two handoff files only; no product, plan or owner records changed.
- Plan/control HEAD and `origin/main`: `3d753bb174c902f7de9cc3dc02c317d8dab2e944`. `git fetch origin main refs/pull/48/head refs/pull/50/head` and `python3 -B scripts/plan.py --prompt 1.002` exited 0; the control checkout was clean. Experiments used detached worktrees and temporary fixtures.
- #48 pinned and latest head: `86967f4b900bfefca1635a841a4810d6dd13e23f`; #50 pinned and latest head: `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d`. Both OPEN; `gh pr view ... --json headRefOid,state` exited 0, last checked 2026-12-15 UTC. Drift: **none**, 0 changed paths relative to either pin. #48 is not an ancestor of #50 (`git merge-base --is-ancestor` exit 1); their merge base is `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`.
- #48 is the comparison product. #50 alone is not the combined product: its workflow and identity implementation differ substantially. The actual attempted #50 + #48 merge exited 1 with unresolved `README.md` and `agent_plans/README.md`. Git auto-merged the workflow to staged blob `46c3210c52bb25ddb2092f3f10951027cdf472f9`; this is a **partial merge result**, not a combined tree or commit. It retains the #50 corrected depth and publication gate and much of #48's identity/package workflow. Any integrator resolution must be retested, and must not reintroduce retired plans.

## Measured outcomes

| Case | Expected | Observed | Result |
| --- | --- | --- | --- |
| Empty `merge_ref`, both revisions | 1 commit depth | Expression evaluator returned `1`; shallow fixture reported `true`; clean #48 UI and native generators identified `86967f4b900bfefca1635a841a4810d6dd13e23f`, dirty false/0 | Control passes at generator level; no full build |
| Nonempty `merge_ref`, #48 | 0 = full history | Official Actions expressions library returned numeric `1`, not `0`; reproducible shallow divergent fixture merge exited **128**, `refusing to merge unrelated histories` | Failure |
| Nonempty `merge_ref`, #50 / auto-merged workflow | 0 = full history | Evaluator returned string `0`; full-history divergent fixture merge exited **0**, two parents; UI/native identity both named its merge commit, dirty false/0 | Synthetic passing control only |
| Actual `ref=e9a6a575...`, `merge_ref=fix/sketch-profile-closure-2026-12-13` | clean merge and build | Exact #50 Git fetch/merge sequence found 2 conflicting paths and exited **1**; no build ran | Failure / integration blocker |
| #48 packager, deliberately mismatched UI SHA | reject wrong UI identity | 40 zero hex digits versus product SHA; package script exited **1** at UI manifest check | Negative control passes |
| Publication | only version-tag pushes publish | #50 and partial merge statically require push + `refs/tags/v...`, successful build and `release` environment; #48 only tests the ref prefix and does not require push | #48 dispatch-on-tag is not excluded statically |

Git commit IDs and SHA-256 hashes are 40 and 64 hexadecimal characters respectively; checkout depth is in commits, `0` means full history. The fixture merge SHA is local and time-dependent. Native/UI checks exercised identity generators, not a compiled binary or shipped UI. The product packager also checks clean source, manifest hash, and invokes native `--verify-bundle`; these checks were traced, not fully executed.

## Outstanding evidence

No workflow dispatch, tag creation, release, actual hosted checkout, full desktop build, package, AppImage, artifact download, or installed replay was performed. Hosted environment protection rules, actual token permissions, action behavior and branch protections are not verified. Release gate conclusions are static, not proof of publication safety or supply-chain integrity. The actual conflicting PR merge blocks runtime evaluation of a combined commit; resolve under integrator ownership and rerun both input cases and full clean native/UI/package identity against the resulting immutable SHA. Preserve the tested #48 release and downloaded-artifact checks along with the #50 gate, and independently review any combined workflow. F13 and qualification require substantially more release evidence than this diagnostic.
