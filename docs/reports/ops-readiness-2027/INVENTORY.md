# Repository inventory · 22 December 2026

Machine readable: [inventory.json](inventory.json) · [recovery manifest](recovery-manifest.json) · [cleanup proposal](cleanup-manifest.json). Nothing was deleted, closed or force-pushed.

- main `d460619d3b59452c34334a6e7846a3cb313b80fb`: latest runs green; no protected branches; no rulesets.
- 167 branches (125 `arena/`); 148 PRs: 41 merged, 43 closed unmerged, 64 open (51 drafts).
- Cleanup proposal: 44 branches are already on main; 42 need an archive tag first; 81 stay. 33 open PRs are duplicates, superseded or already merged.

## Open pull requests by disposition

| Disposition | Count | PRs |
|---|---:|---|
| duplicate | 5 | #121 #122 #123 #126 #141 |
| externally-blocked | 3 | #128 #134 #137 |
| integrated-verified | 2 | #48 #73 |
| needs-repair | 6 | #118 #119 #125 #131 #138 #144 |
| needs-replay | 9 | #15 #19 #39 #124 #127 #129 #132 #133 #139 |
| owner-only | 1 | #22 |
| partial | 4 | #136 #142 #147 #149 |
| ready | 4 | #120 #135 #140 #148 |
| ready-pending-review | 4 | #130 #146 #150 #151 |
| superseded | 26 | #37 #78 #79 #80 #81 #82 #83 #85 #88 #89 #90 #92 #93 #94 #95 #96 #97 #98 #99 #100 #102 #103 #104 #105 #106 #108 |

## Duplicate assignments

| ID | Canonical | Older | Why |
|---|---|---|---|
| 10B.001 | #142 | #141 | #142 keeps the unique autosave test; #141 evidence stays in its PR |
| 11.004 | #149 | #121 | #149 imports #121's return as return.prior-pr121.json |
| 11.005 | #147 | #123 | #147 imports #123's return and replay |
| 11.006 | #146 | #122 | #122 is a stopped checkpoint without measurements |
| 11.010 | #148 | #126 | #148 is ready with exact STEP readback |

## Set 11 canonical PRs

| ID | PR | State | Gap |
|---|---|---|---|
| 11.002 | #150 | ready-pending-review | C2 independent replay; registration patch for ai_service/main.py |
| 11.003 | #134 | externally-blocked | installed-build browser run; artifact host unreachable in sandbox |
| 11.004 | #149 | partial | C2 replay, browser drive, 20 environment-gap pytest failures |
| 11.005 | #147 | partial | C2 replay, C3 browser project path |
| 11.006 | #146 | ready-pending-review | C2 independent replay; its one red verify-stack run was apt exit 100 on the runner, the push run passed |
| 11.007 | #136 | partial | C2 replay, 2 browser-driven world-bounds cases |
| 11.008 | #124 | needs-replay | stopped on an obsolete 10B wait; live probes not run |
| 11.009 | #138 | needs-repair | replayed on 6515c4fb (the issued source); restamp obsolete SHA row, then review |
| 11.010 | #148 | ready | tooling red only because of F29; its C2 pass is the author's own second method, so an independent replay is still needed |
| 11.011 | #139 | needs-replay | stopped on an obsolete 10B wait; browser row not run |
| 11.012 | #130 | ready-pending-review | C2 independent replay |
| 11.013 | #132 | needs-replay | browser scenarios never ran |
| 11.014 | #135 | ready | independent review |
| 11.015 | #125 | needs-repair | 1 test fails on missing httpx2 transport; rerun in CI environment |
| 11.017 | #129 | needs-replay | stopped on an obsolete 10B wait |
| 11.019 | #131 | needs-repair | found real defect F30 (dependency hash ignored by cached approval) |
| 11.020 | #140 | ready | independent review |
| 11.021 | #127 | needs-replay | stopped on an obsolete 10B wait |
| 11.022 | #133 | needs-replay | stopped on an obsolete 10B wait |
| 11.023 | #137 | externally-blocked | needs package bytes, display server and reference laptop |
| 11.024 | #128 | externally-blocked | needs installed package on reference laptop |
| 11.001, 11.016, 11.018 | — | not started | no remote branch or PR found (11.001 may exist only on the laptop) |

## Work that exists only outside main (keep)

- #15 · Unique AI evaluation harness (ai_service/eval) is not on main. Keep; route as intake work.
- #19 · Unique mechanical library (ai_service/mechanical_library*) is not on main. Keep.
- #22 · Desktop UI move to desktop-ui/ conflicts with 34 files of later work. Owner decides; do not merge as is.
- #39 · Unique native two-plate bolted joint (src/Assembly, fixtures) is not on main. Keep.
- #118 · Presentation binaries fail repository-guard and required-return. Owner decides if marketing belongs in Git.
- #119 · Browser replay never ran and AGENTS.md change needs its own review.
- #120 · Research documents only; return is ready. Needs maintainer review.
- #142 · Canonical 10B.001 draft; carries a stricter interrupted-autosave browser test.
- #144 · Provider-neutral onboarding guide; rebase after this hardening PR and review its AGENTS.md change.
- #151 · Vendors an analysis skill under .agents/skills; CI green, return 'working'. Needs independent review and rights check.
- Branches without a PR: `arena/00e7f7dc-szm-forge`, `arena/1be7f4f2-szm-forge`, `arena/1bf771ac-szm-forge`, `arena/31110945-szm-forge`, `arena/3569a0eb-szm-forge`, `arena/4202e281-szm-forge`, `arena/432b2126-szm-forge`, `arena/53dbd695-szm-forge`, `arena/785e19f4-szm-forge`, `arena/7af0cbe0-szm-forge`, `arena/7bc4d887-szm-forge`, `arena/8e5ff406-szm-forge`, `arena/a7c07816-szm-forge`, `arena/d1bde831-szm-forge`, `arena/d82a8fe2-szm-forge`, `arena/f29572dc-szm-forge`, `arena/ff641187-szm-forge`, `feat/roadmap-00a-06a`, `integration/full-desktop-continuation`, `recovery/plan-06-grounded-ai`, `release/full-desktop-stable`, `review/set-2-qualification-2026-12-16`, `set-9-combined-handoff`. Tag before any cleanup.
