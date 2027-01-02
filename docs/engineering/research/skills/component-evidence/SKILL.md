---
name: component-evidence
description: Compare a mechanical envelope, catalogue revision, material condition and nested dependency evidence before adopting a component.
---

# SKL-0016 · Verify a component across revisions

Start with the exact interface constraint and downstream use. Record the product revision, component key, source URL, immutable edition, units, license scope and dependency list. For a downloaded table inspect its header and a bounded row as data. Check the pinned Git blob and publisher evidence in [datasets.json](../../trials/supplier/datasets.json). Preserve notices and check data and mesh rights separately before any extraction or distribution. Do not run a supplier script, install a model or follow references automatically.

## Worked example

The shaft requires a nominal 20 mm bore, a housing no larger than 48 mm and a width no larger than 14 mm. In a reviewed [replay environment](../../README.md#reproduce-the-comparisons) run from the checkout root

```sh
python -B -m docs.engineering.research.trials.revalidate EXP-0261
python -B -m docs.engineering.research.trials.revalidate EXP-0263
python -B -m docs.engineering.research.trials.revalidate EXP-0264
python -B -m docs.engineering.research.trials.revalidate EXP-0266
```

1. Inspect [build_bearing](../../../../../cad_service/standard_parts.py). Compare the 6204 envelope against the annual 20 × 47 × 14 mm fixture. Independently measure twice the minimum vertex radius and the three mesh extents. Require closed geometry and absolute errors below 0.00001 mm. The 6304 exceeds both the housing and width limits. A voltage unit fails before selection. DAT-0013 supplies a separate 10 × 30 × 9 mm cross-check for the 6200 only. Seek an independent 6204 drawing before making a fit claim.
2. Preview the batch in a private copy of [SupplierIndex](../../../../../ai_service/assets/supplier_index.py). Expect one unchanged, one new and one revised item. A later bore change from 20 to 22 mm leaves the original key resolvable. Abort the entire batch on different content with the same revision. An identical duplicate cannot raise the count.
3. Check every include and mesh in the [fixture](../../trials/supplier/run.py). An equal-length changed mesh invalidates both consumers. Refuse conflicting paths, unknown ancestry and incomplete bytes. In the separate synthetic lineage check expect 200 of 300 rows exportable under the fixture rules only. Preserve both the denied parent and its 100 excluded descendants in the audit.
4. Save command, machine, runtime, peak allocation, source digests, acceptances and refusals. Compare repetitions on the same device. Inspect [asset closure](../asset-closure/SKILL.md) separately for USD and nested supplier rights. Escalate unresolved material, calibration, load rating, simulation or legal evidence to the respective owner before integration.
