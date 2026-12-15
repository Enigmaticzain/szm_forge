# 1.004 · Repository navigation reviewer — diagnostic return

**Hold navigation import.** Main dispatch worked. Architecture still serves a retired prompt; product still instructs agents to use old cards. Independent reviewer pending; release owner to verify a combined candidate before acceptance. Only `handoff/1.004/{navigation,report}.md` proposed on arena/4f7fb763-szm-forge. No owner decisions.

| Input | Tested SHA | Drift |
|---|---|---|
| Clean control / branch base / fetched main | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | 0 changed paths |
| #50 architecture | `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d` | head equals pin; 0 changed paths |
| #48 product | `86967f4b900bfefca1635a841a4810d6dd13e23f` | head equals pin; 0 changed paths |

## Reproduction

Initial branch clean, one worktree. Detached control and two detached partial source worktrees; Git tree scans read complete committed objects, not sparse filesystem contents. Commands below exit 0 except where noted. Use empty destinations; stop if fetched hashes differ. Copy guard from navigation.md first.

```bash
git status -sb
git worktree list
git fetch origin main
git rev-parse origin/main
for n in 48 50; do gh pr view $n --json headRefOid; done
git worktree add -q --detach /tmp/nav origin/main
cd /tmp/nav
python3 -B scripts/plan.py
python3 -B scripts/plan.py --prompt 1.004
python3 -B scripts/plan.py --prompt 2.001 # 2
git fetch --depth=1 origin refs/pull/50/head refs/pull/48/head
for n in 48 50; do
  r=86967f4b; [ $n = 50 ] && r=e9a6a575
  git worktree add -q --no-checkout --detach /tmp/nav$n $r
  git -C /tmp/nav$n restore --source=HEAD --staged --worktree README.md AGENTS.md scripts docs/development
done
git -C /tmp/nav50 restore --source=HEAD --staged --worktree agent_plans
git diff --name-status HEAD e9a6a575 -- scripts .github docs/development
for r in HEAD e9a6a575 86967f4b; do
  git grep -inE 'agent_plans|roadmap|forge_dev.py tasks|generate_plans|AGENTS.md|batch ID|--card|plan\.py' $r -- README.md AGENTS.md CONTRIBUTING.md CLAUDE.md GEMINI.md .agent-skills.md .continue .cursor .cursorrules .github .kiro .qoder .roo .windsurfrules docs/README.md docs/architecture docs/development docs/reports/CURRENT_STATUS.md scripts generate_plans.py
  python3 /tmp/checknav $r # 0,1,1 respectively
done
cd /tmp/nav50
python3 -B scripts/forge_dev.py tasks --prompt 02A
```

| Probe | Required | Observed | Exit |
|---|---|---|---|
| Main list | Set 1, 24 jobs | 24 remaining, product #48 pin | 0 |
| Current | 1 brief | 1.004 navigation brief, correct main URL and product SHA | 0 |
| Future | 0 briefs, refusal | `Plan withheld. 2.001 locked. Only set 1 can run.` | 2 |
| Required index routes + layout | 5 routes, 0 violations | main 5/5, 0; #50 1/5, 82; #48 0/5, 248 (counts include missing routes and forbidden files) | 0,1,1 |
| Architecture legacy ID | 0 prompts, nonzero | 1 roadmap batch 02A, Professional CAD and Parametric Geometry | 0 |

Checkpoint: failure reproduced before proposals. No second head to retest. Guard covers literal Markdown routes and tracked filenames, not semantic correctness, dynamic links or all future adapters. Manual line audit supplements it. No merged tree, hosted CI run or editor clients tested. Did not run writers, product dispatcher, builds or CAD probes; no downstream work authorized. Recheck both heads, negative CLI case, filters and fresh prompts after integration. This is not feature certification.

## Pre-push verification

Repeated fetch and PR head queries: no drift. In a second detached control (`git worktree add -q --detach /tmp/review004 origin/main`), repeated both prompt commands redirecting stdout to `/tmp/1.004` and `/tmp/2.001`. `grep -c '^# ' FILE` counted 1 and 0 brief headings respectively (grep exits 0 and 1; prompt exits 0 and 2). Ran the extended guard from navigation.md as `python3 /tmp/extended004 REV` for HEAD, e9a6a575 and 86967f4b. Expected zero violations for a clean integration. Observed 0, 112 and 262 rule violations (exits 0, 1, 1), including 0, 30 and 14 additional route flags. Counts are rule hits, not unique defects. Historical trees serve as negative controls, not proposed replacement trees.
