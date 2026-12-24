# Resume the engineering intelligence library

[Draft PR 158](https://github.com/Enigmaticzain/szm_forge/pull/158) · [Progress](PROGRESS.md) · [Research](../../engineering/research/README.md)

Use the existing research branch. Start with repository instructions, project memory and the reporting guide. Preserve local edits and confirm the upstream before pulling. Never merge or push the architecture or planner branches. Run the following from the checkout root.

```sh
git status --short --branch
git worktree list
git fetch --no-tags origin main research/engineering-intelligence
git branch --show-current
git rev-parse HEAD origin/main
git ls-remote origin refs/pull/120/head refs/pull/151/head refs/pull/154/head refs/pull/155/head refs/pull/156/head refs/pull/157/head refs/pull/158/head refs/pull/159/head
git fetch --no-tags origin ce7f4c73d78016b098160933a731eeb0299b0002
git fetch --no-tags origin 0b025df5bba1f5231579585f610ba5debab4b39b
R=docs/engineering/research
python3 -B "$R/library.py" check --annual
python3 -B "$R/catalog.py" --architecture
python3 -B -m unittest docs.engineering.research.library_checks docs.engineering.research.lab.checks
python3 -B "$R/lab/run.py" --check
python3 -B "$R/library.py" packet 19.003
```

On a fresh clone select the existing remote research branch before running those checks. Compare the [return](return.json) tested field with Git history. Run the [isolated wheel setup](../../engineering/research/README.md#reproduce-the-comparisons) first for the following comparisons. Use a new environment if the requirements digest changed.

```sh
P=../szm-replay/bin/python
"$P" -B -m docs.engineering.research.pilots
"$P" -B -m docs.engineering.research.guides.material_check
"$P" -B -m pytest -q -p no:cacheprovider docs/engineering/research/checks.py tests/test_simready_manifest.py tests/test_thread_section.py tests/test_cad_thread_contract.py tests/test_traceable_materials.py
PYTHONPATH=ai_service "$P" -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_solvers.py
python3 -B docs/engineering/research/guides/model_checks.py
python3 -B docs/engineering/research/guides/viewport.py
python3 -B scripts/plan.py --check-plan
python3 -B -m unittest scripts.test_plan scripts.test_dispatch
```

See [drawing controls](../../engineering/research/guides/features.md) for the separate overlay. Compare receipts without the duration and traced allocation fields. Investigate numerical changes before replacing results. For fresh GitHub evidence use the [bounded checker](../../engineering/research/registry/README.md). If a network call fails, preserve the old pin and receipt, record the failure and continue offline.

## Next research work

1. Check changed architecture and planning manifests before final acceptance. Retain the eight aliases, compare owners and requests, and route differences to their owners. No production or annual work is assigned by this library.
2. Start with CAP-0001 and SKL-0001. Reproduce even and odd driven gear overlap, sweep relative phase over one pitch with independently refined sections and bound sampling error. Expand this into a regression before recommending a fix. Preserve the separate mesh-count contradiction in CAP-0002.
3. For supplier acquisition, verify card, terms and a single packaging digest if access becomes available. Keep asset levels null until observation. In parallel investigate permitted failure-labelled bearing records and an independent solid reader. Include at least one invalid or missing case for each.
4. Measure the proposed held-out thermal prediction and include the direct baseline. Gate any model trial on matching base, tokenizer and permitted training data. Reconcile old SRC inventory by repository before issuing new IDs. Consult [the backlog](PROGRESS.md).
5. Regenerate the views, review diffs, retest and update the same PR and return under the repository's current handoff rules. Do not publish commercial, physical or laptop readiness from these fixtures.
