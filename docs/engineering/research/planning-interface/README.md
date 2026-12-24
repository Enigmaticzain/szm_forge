# Read-only planning handoff

Use [MASTER_RESEARCH_MANIFEST.json](MASTER_RESEARCH_MANIFEST.json) at a **pinned Git commit** of `research/engineering-intelligence`. Get the tested commit from [the return](../../../reports/ops-engineering-intelligence/return.json). The generated file omits its own commit ID. Export below adds the clean checkout revision. For PR 156 at ce7f4c73, 384.019 maps to CAP-0015. Reject mismatches with EXP-0011 before testing a real offline reload. This is a separate opt-in format. Retain the original [eight EIL references](../manifest.json) and `catalog.py --export` for existing consumers. No annual files are generated here.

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
        print([m["sources"][s]["source"] for s in row["source_ids"]])
PY
python3 -B "$R/library.py" packet 19.003
python3 -B "$R/library.py" --json packet 139.001
python3 -B "$R/library.py" packet 'Implement parametric spur gear generation and mating validation.'
python3 -B "$R/library.py" --json show EIL-MAT-001 LIC-0001 EXP-0001
```

Expect CAP-0001 with SKL-0001, CAP-0002 with EXP-0108 and CAP-0004 with EXP-0002. To verify the issued and preview IDs without checking out the annual branch, fetch the reviewed Git object and compare.

```sh
git fetch --no-tags origin ce7f4c73d78016b098160933a731eeb0299b0002
python3 -B docs/engineering/research/library.py check --annual
```

## Minimal assignment attachment

Store the immutable research revision, capability ID and selected evidence IDs only. For example a planner considering 19.003 can choose CAP-0002, ALG-0108, EXP-0108, SRC-0209, LIC-0209 and SKL-0006. Resolve at the recorded commit. Never execute a string from a packet automatically. Recheck the actual solver inputs and output sign convention in the task's product checkout. An unmapped task or unresolved rights decision remains an open dependency. All 2027 mappings are suggestions subject to planner review.

The capability contains source, algorithm, dataset, model, material, feature, experiment, prototype, skill, reference and license ID lists. Empty lists indicate missing evidence. Join the source IDs into the top-level sources for immutable implementation URLs, symbols, hardware and commercial disposition. Request full records with `show` for dependencies, attribution, units and example interfaces. The approach, complexity and alternative describe research judgments. Review the limitations under gaps before assignment. Broad statements about material grades, standards compliance or solver suitability require separate evidence.

PR 156 at the pin above already references the EIL IDs from fb6b8b3a. The aliases table preserves continuity. PR 157 at 0b025df5 retains its four v1 owners and both requests. Its capabilities extension cites the two responses. Its scalar property prototype distinguishes absolute temperature and temperature differences, tracks source revisions and allows explicit bounds. Retain pressure, model basis and 200–5000 K fit limits when discussing the graphite point. The STEP check requires a separate identity sidecar. These are observations for the architecture owner. No production adapter was tested against that branch.
