# Resume the engineering intelligence library

[Draft PR 158](https://github.com/Enigmaticzain/szm_forge/pull/158) · [Progress](PROGRESS.md) · [Research](../../engineering/research/README.md)

Use the existing research branch. Start with repository instructions, project memory and the reporting guide. Preserve local edits and confirm the upstream before pulling. Never merge or push the architecture or planner branches. Run the following from the checkout root.

```sh
git status --short --branch
git worktree list
git fetch --no-tags origin main research/engineering-intelligence
git branch --show-current
git rev-parse HEAD origin/main
git ls-remote origin refs/pull/120/head refs/pull/151/head refs/pull/154/head refs/pull/155/head refs/pull/156/head refs/pull/157/head refs/pull/158/head refs/pull/159/head refs/pull/160/head
git fetch --no-tags origin 534e4340d0a28c7eef06442cd15be605967133e0
git fetch --no-tags origin 0b025df5bba1f5231579585f610ba5debab4b39b
R=docs/engineering/research
python3 -B "$R/library.py" check --annual
python3 -B "$R/catalog.py" --architecture
python3 -B -m unittest docs.engineering.research.library_checks docs.engineering.research.lab.checks docs.engineering.research.stage_checks
python3 -B "$R/lab/run.py" --check
python3 -B "$R/library.py" packet 19.003
```

On a fresh clone select the existing remote research branch before running those checks. Compare the [return](return.json) tested field with Git history. Run the [isolated wheel setup](../../engineering/research/README.md#reproduce-the-comparisons) first for the following comparisons. Use a new environment if the requirements digest changed.

```sh
P=../szm-replay/bin/python
"$P" -IB "$R/trials/environment.py" --check
"$P" -B -m docs.engineering.research.trials.run --check
"$P" -B -m unittest docs.engineering.research.trials.assets.checks docs.engineering.research.trials.thermal.checks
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

## Third checkpoint

Read [the product review](../../engineering/research/trials/products/README.md) before comparing any new PR 160 head. The stored captures cover d460619d3, a65c9ab12, 0b1521e7, a32664bf3 and main at 87d74bdfa and 5cc2c222d. Overlay the complete research scope on a reviewed detached product tree, including this report folder and the replay skill for link checks. Do not merge or write the product branches.

```sh
git fetch --no-tags origin a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8
git fetch --no-tags origin 5cc2c222dbda18180f8c05571dd58a9a0303f378
git fetch --no-tags origin 87d74bdfa2f33cd3582ba32a1b3a93b7569efb97
git fetch --no-tags origin 0b1521e7ce6740aeac45c9090207a5701f830957
git fetch --no-tags origin a32664bf323eac3d0cce969742111b00a366c751
"$P" -B -m unittest docs.engineering.research.trials.lineage.checks
python3 -B "$R/library.py" --json packet 436.011
python3 -B "$R/library.py" --json packet W24-19
"$P" -B -m docs.engineering.research.trials.revalidate --check
OPENBLAS_NUM_THREADS=1 "$P" -B -m docs.engineering.research.trials.discovery.compare
```

1. Recheck the [mesh rejection failure](../../engineering/research/trials/products/README.md#solver-and-measurement-repair-at-a32664bf3) on the next product repair. Require refusal for each bad field and an unchanged clean result. Repeat the separate exact comparison with the product pins. CadQuery 2.7 refused all three inconsistent inputs. Keep 0b1521e7 as the solver counterexample. Its original 42 tests passed on a32664bf3.
2. For W01-01 test fork identity, immutable parent revision R7 and cycle refusal. W01-11 needs branch retention after undo. A FreeCAD abort test cannot prove that. For W04-07 test interrupted journal replay before writing a real project. W05-12 needs a signed angle through 180 degrees. Do not reuse a cosine-only residual.
3. Pursue W14-10 representability, W20-15 conservation, W37-01 certificate changes and W38-16 competing risks with independent numerical references. Select only source files actually inspected. Require observed validity ranges and a new review for each R4 or R5 decision.

## Continuing research work

1. Review [coverage gaps](../../engineering/research/planning-interface/coverage.csv) by topic and [screens](../../engineering/research/registry/screens.json) by week. Use the W20-11 packet for pressure units and W20-15 as a missing mixing reference. For W20-15 locate scalar transport and an upstream conservation test. Require inlet versus outlet scalar balance and a boundedness failure. Keep solver integration with the architecture owner.
2. For mechanical work, replay EXP-0231 and EXP-0232. Bound between-sample gear interference and flank discretization independently. Compare duplicate constraints with contradictory driving dimensions. Preserve the mesh-count conflict and restrict any fixes to separate production tasks.
3. For supplier work, use the [metadata procedure](../../engineering/research/trials/assets/README.md) on an authorized host. Start with the named 572-byte file and card. Confirm dependency rights, digest and file sizes before selectively acquiring the next reference. Request no bulk transfers. Seek permitted failure-labelled histories and calibration traces including sensor replacement. Keep synthetic controls separate.
4. Verify the drawing under independent readback after a feature edit. For visualization, compare SRC-1040 refit against brute-force picking following a rigid transform and a remesh on measured hardware. For thermal model reduction, carry setup cost and the direct formula into any new geometry benchmark. Require matching provider, base and tokenizer plus training rights before a model trial.
5. Run the [planning comparison](../../engineering/research/planning-interface/README.md) before any adoption. Preserve the frozen views and review changed architecture requests with their owner. Regenerate, check, replay, update the return and publish on PR 158. Independent review is required for R5.

## Staged targets

Use the current [completion matrix](FINAL_REPORT.md) and [inventory](INVENTORY.json). The next review should prioritize early-week gaps, at least three more code investigations, reviewed dataset rights and reproducible manufacturing and materials controls. After that, broaden the numerical studies across the 52 weeks. Reconcile prior IDs, duplicates, licenses and candidate revisions before each checkpoint. Do not reduce the evidence standard to meet a count. New compute, model runs and physical measurements need actual available resources and permissions.
