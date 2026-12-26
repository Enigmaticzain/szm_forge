---
name: asset-closure
description: Check a pinned local SimReady package or SDF scene for missing files, duplicated revisions, frame errors and unresolved rights before any engineering use.
---

# SKL-0011 · Resolve asset dependencies

Use after [SKL-0007](../asset-intake/SKILL.md) when a reviewed local package is available. This procedure tests a controlled text fixture and a single rigid-body proxy. Exclude arbitrary scenes, remote resolvers, native extensions, live actuators and unreviewed payloads. Never download an entire folder to inspect a manifest.

## Worked example

Use Python 3.12 in the [research environment](../../README.md) at the reviewed Forge revision. From the checkout root record the commit and run the two controls.

```sh
git rev-parse HEAD
python -B -m docs.engineering.research.trials.run EXP-0221
python -B -m docs.engineering.research.trials.run EXP-0222
python -B -m unittest docs.engineering.research.trials.assets.checks
```

1. Resolve DAT-0002 from its pinned [policy](../../../../../tests/fixtures/simready_manifest/policy.json). Check the manifest, both sidecars and both layers against the expected hashes. Count 1,568 bytes across five files. Reject the wrong reference and unexpected sublayer. A missing dependency view grant must prevent any payload read.
2. Follow the one direct reference in the approved text pair. Compare source frame, handedness and units. Measure the 1 × 1 square at 0.01 m per unit. Its extents are 0.01 × 0.01 × 0 m within 10⁻¹² m. The fixture name cannot establish a bearing. No engineering properties are present.
3. Inspect package, registry and per-dependency rights independently. Keep transfer locked when registry rights are absent, even though the owned package check permits redistribution. A simulated denial must override a simulated grant. Require separate evidence for commercial use.
4. For DAT-0005 compare the [SDF loader](../../../../../ai_service/assets/sdf.py) against the [oblique inertia control](../../trials/assets/README.md). Require 0.0002576965087890625 kg·m² within 10⁻¹¹ kg·m² about the selected axis through the link origin. A quarter-scale visual must leave the collision radius unchanged. Collect all three unavailable URIs, including the mesh stored on the occurrence.

## Recovery and evidence

On changed bytes, ambiguous revisions, unsupported composition or unknown terms, stop the affected import. Preserve the earlier receipt. Request a reviewed, pinned file and resolve the complete closure again in isolation. Keep repository, revision, path, digest, size, dependency edges, frame, approval source, rejected controls and unresolved actions together. Use the [existing permissions boundary](../../../../../ai_service/assets/permissions.py) for comparison. Do not write the result into an authoritative part or project. Report the asset level separately from file integrity and package licensing.
