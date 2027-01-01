# Read-only planning handoff

PR 156 uses [MASTER_RESEARCH_MANIFEST.json](MASTER_RESEARCH_MANIFEST.json) and the [eight EIL records](../manifest.json) pinned at 21107cdfdc828a4e18b827585cb2d56a4f19cf17. Both files retain their exact bytes. The [planning review](https://github.com/Enigmaticzain/szm_forge/blob/534e4340d0a28c7eef06442cd15be605967133e0/docs/reports/ops-planning-2027/research/expanded-review.md) also cites 8b9b891d0. Keep those existing pins intact. New consumers can review [EXPANDED_RESEARCH_MANIFEST.json](EXPANDED_RESEARCH_MANIFEST.json) at the tested commit in [the return](https://github.com/Enigmaticzain/szm_forge/blob/801bf36b86515243906c2b69841bfa2b20013f2d/docs/reports/ops-engineering-intelligence/return.json). The planner must explicitly adopt a new revision and path before depending on the expansion. No plan or dispatch code is written here.

## Decisions at d396f27d5 and comparison with 3d7129215

[Planner decisions](planner-review.json) · [Remaining cases](remaining.csv) · [Targets and screened source IDs](targets.json) · [Extraction rules](../backlog.py)

The read-only queue contains all 635 planner gaps and ten held recommendations. It retains stable case IDs, first and last workers, architecture boundaries, comparisons and refusal criteria. The ten withdrawn selections remain in the decision history and are excluded from active evidence. The [original twelve proposals](../trials/early/README.md) and [six additional comparisons](../knowledge/rehearsal/README.md) still need the planner’s decision. That leaves 617 investigations, ten replacements and eighteen pending reviews. The [research coordinator](../knowledge/README.md) issues advisory research only. It checked all eight shared planner inputs, ten holds and twelve proposal criteria against 3d7129215.

The research matrix counts 395 other partial cases plus these eighteen proposals, 627 without a selected comparison and zero fully qualified. The planner still has **645 open decisions**. A partial research match cannot close a planner case. Use the packet's planner_status and hold_reason alongside its research status. The annual check reads the pinned planner source as data and verifies the projection.

Use `python3 -B docs/engineering/research/library.py check --annual --workers` to verify the pinned inputs and each of the ten phases per case. The worker check reuses the same projection for every packet and compares the worker's phase, criteria, route, selected evidence and skills with the case. It also runs offline with `--workers` alone against the checked-in data.

## Annual evidence

[Case matrix](coverage.csv) · [Coverage totals and repository joins](coverage.json) · [Pinned inputs](annual-inputs.json) · [Reviewed selections](../registry/annual.json)

Each case maps to ten consecutive sets with the same three-digit worker suffix. For example W38-14 maps from 446.014 through 455.014. The extractor verifies each of those IDs and phases separately. The 532 gates and 48 migration rows remain outside this grouping. The 47 current and 22 preview keys remain. The expanded view reassigns 436.011 from CAP-0012 to CAP-0022. For all ten workers per case, packets use only the case-specific evidence. An explicit suggestion retains its capability ID. Case-only capabilities do not issue assignments. It never grants worker authority.

```sh
python3 -B docs/engineering/research/library.py --json packet W38-14
python3 -B docs/engineering/research/library.py --json packet 446.014
python3 -B docs/engineering/research/library.py --json packet 68.001
```

- Each row identifies the weekly topic, proposed architecture owner, planning references and scoped research evidence. Resolve the owner in annual-inputs.json for the boundary and API. The proposed check is common to that week. Use the actual worker brief for acceptance.
- U pins refer to the planning review. Even when a repository matches, the file, revision and task relevance may differ. A null repository join leaves the planning reference intact. Only explicitly selected R2 or higher research sources count as implementation references.
- Partial means a related implementation or bounded experiment was identified. A gap lacks both. Full would require independent review of the whole case, including the task-specific experiments and hardware. None meets that bar. An experiment alongside a source does not imply that source ran. Check the source maturity and demonstration scope. Prototype IDs are reuse opportunities.
- Rights review flags named sources outside conditional use. Special terms highlights GPL-family, NASA and named exceptions for separate inspection. Confirm every license and every U pin, including unflagged dependencies. All cases lack target-device evidence.
- Refresh by fetching both pinned upstream objects and inspecting changed briefs. After review, update the revisions, reconstruct the inputs with annual.from_git(), review each case selection and regenerate the derived files. The offline check compares generated bytes. The annual check additionally rebuilds the projection from upstream files.

## Resolve a method

Use `packet W37-11` or `packet 436.011` to retrieve the inertia equation and rotor control. When consuming the JSON directly, apply the annual_modules selection by case and module_overrides by capability before falling back to the repository default. SRC-0209 contains both Inertia and IdealGear at the same upstream revision. Only Inertia is the rotor reference. Other modules on that repository do not inherit this comparison.

The annual_inputs projection keeps the four authored criteria and ordered U pins. It is generated from PR 156 and cannot issue or edit work. The worker route comes from the annual plan. The architecture API and proposed next step come from the PR 157 manifest. Both require a live check before relying on product behavior.

The supplemental_comparison flag points to [measured SciPy methods](../trials/discovery/science.json). The missing_experiment column counts absence of an EXP record even when a supplemental comparison exists. A packet's method-specific evidence level can be lower than the repository's highest reviewed use. Keep unverified data, compute and rights as dependencies. Never select a model on name similarity alone.

## Import and resolve

From the root of the pinned checkout run the following with Python 3.12. Inspect the JSON before using it to select technologies. The baseline is the shared product revision. Each role and task scope remains in the planner's brief.

```sh
R=docs/engineering/research
python3 -B "$R/library.py" export > ../forge-capabilities.json
python3 -B - <<'PY'
import json, subprocess
with open("../forge-capabilities.json") as f:
    m = json.load(f)
assert m["format"] == "szm-capabilities-v1"
assert m["revision"] == subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
for task in ["20.001", "19.003", "139.001"]:
    for key in m["assignments"][task]:
        row = m["capabilities"][key]
        print(task, key, row["skill_ids"], row["experiment_ids"])
        print([row.get("module_overrides", {}).get(s, m["sources"][s])["source"] for s in row["source_ids"]])
PY
python3 -B "$R/library.py" packet 19.003
python3 -B "$R/library.py" --json packet 139.001
python3 -B "$R/library.py" packet 'Implement parametric spur gear generation and mating validation.'
python3 -B "$R/library.py" --json show EIL-MAT-001 LIC-0001 EXP-0001
```

Expect CAP-0001 with SKL-0001, CAP-0002 with EXP-0108 and CAP-0004 with EXP-0002. To verify the issued and preview IDs without checking out the annual branch, fetch the reviewed Git object and compare.

```sh
git fetch --no-tags origin 38058b2bacb742c168c82451e27aac60804d7cbd 0b025df5bba1f5231579585f610ba5debab4b39b
python3 -B docs/engineering/research/library.py check --annual
```

## Minimal assignment attachment

Store the immutable research revision, capability ID and selected evidence IDs only. For example a planner considering 19.003 can choose CAP-0002, ALG-0108, EXP-0108, SRC-0209, LIC-0209 and SKL-0006. Resolve at the recorded commit. Never execute a string from a packet automatically. Recheck the actual solver inputs and output sign convention in the task's product checkout. An unmapped task or unresolved rights decision remains an open dependency. All 2027 mappings are suggestions subject to planner review.

The capability contains source, algorithm, dataset, model, material, feature, experiment, prototype, skill, reference and license ID lists. Empty lists indicate missing evidence. Join the source IDs into the top-level sources for immutable implementation URLs, symbols, hardware and commercial disposition. Request full records with `show` for dependencies, attribution, units and example interfaces. The approach, complexity and alternative describe research judgments. Review the limitations under gaps before assignment. Broad statements about material grades, standards compliance or solver suitability require separate evidence.

PR 156 at the pin above already references the EIL IDs from 21107cdf. The aliases table preserves continuity. PR 157 at 0b025df5 retains its four v1 owners and both requests. Its capabilities extension cites the two responses. Its scalar property prototype distinguishes absolute temperature and temperature differences, tracks source revisions and allows explicit bounds. Retain pressure, model basis and 200–5000 K fit limits when discussing the graphite point. The STEP check requires a separate identity sidecar. These are observations for the architecture owner. No production adapter was tested against that branch.
