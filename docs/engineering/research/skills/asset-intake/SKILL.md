---
name: asset-intake
description: Screen local SimReady package metadata and separate visual eligibility from evidence for engineering use.
---

# SKL-0007 · Screen a supplier package

Use for a bounded local index or packaging JSON. Stop at metadata if a package, network fetch or license is unapproved. This workflow cannot assign bearing ratings or authorize redistribution.

From the checkout root use Python 3.12 and the existing [parser](../../../../../ai_service/assets/simready.py). Record the Git SHA and the exact paths in DAT-0002 and DAT-0009. Start with the owned control.

```sh
python3.12 -B -m docs.engineering.research.inspect_assets package tests/fixtures/simready_manifest/owned_bearing/com.nvidia.simready.packaging.json
python3.12 -B docs/engineering/research/library.py show DAT-0009
```

Expect 523 bytes, two metadata rows and a null asset level. Save the digest and declared terms separately from any rights decision. Run the inspector in index mode only on a permitted local text file under 2 MB. Reject a duplicated submission line, traversal, a floating revision or invalid path. Keep the previous good digest, quarantine the changed input and seek corrected primary metadata. Never follow embedded paths automatically.

Check SRC-0003 and [the acquisition procedure](../../guides/assets.md) before requesting payload access. Count a named bearing as a search lead. Prove each step from V0 through V5 separately. Record scale, axes, original units, dependency closure, source, missing fields and evidence for each transition. Compare the bore against an independent measurement with stated tolerance. Keep the package outside saved projects until the owner reviews permissions and identity. Replay EXP-0003 and EXP-0014 after parser changes. A parser pass establishes only the fields tested.
