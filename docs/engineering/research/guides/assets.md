# Asset evidence before acquisition

Start with [SKL-0007](../skills/asset-intake/SKILL.md), [DAT-0009](../registry/resources.json) and [the NVIDIA submission index](https://github.com/NVIDIA-Omniverse/simready-central/blob/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/submissions/nvidia/simready-assets#L373). The 455,099-byte index has 2,748 distinct submitted locators spanning six revisions. Prefixes include handTool (97), equipment (57), engineComponent (52) and consumable (77). They are labels. Overlapping revisions may describe the same physical object. No item has earned V0 from a URL.

To repeat the count, compare the index Git blob with SRC-0003 using the link verifier. Save only the permitted public index externally for inspection. Use the pinned path without its line anchor. Avoid repository-wide downloads.

```sh
curl --fail --max-filesize 2000000 --max-time 30 https://raw.githubusercontent.com/NVIDIA-Omniverse/simready-central/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/submissions/nvidia/simready-assets -o ../simready-index.txt
git hash-object ../simready-index.txt
python3 -B -m docs.engineering.research.inspect_assets index ../simready-index.txt
```

Require blob `55a772c5575f9c34fa1d5635a76f69ad5ea9a53f`. The bearing submission pins a repository revision, asset folder and com.nvidia.simready.packaging.json. PR 141 recorded a 572-byte packaging file. A fresh metadata and card request here returned HTTP 403. Package size, payload closure, download and expanded storage, supplier permissions and all engineering properties remain unknown. The Apache license for the submission index cannot settle them. The owned sample demonstrates metadata parsing, policy checks and a 0.1 m translation with no engineering properties. It grants no supplier rights.

## Admission procedure

1. Record the card, terms, exact revision, package digest, creator, use, territory, attribution and nested rights. If access is unavailable or ambiguous, stop. Check the local two-megabyte metadata cap before parsing. Never execute a supplier script. Keep a read-only cache keyed by repository, revision, object ID and digest.
2. If authorized, allowlist one packaging file, then inspect only the referenced metadata and a complete dependency inventory. Include USD layers, variants, payloads, relative references, collision proxies, textures and material definitions. Reject unbounded recursion, absolute or escaping paths, network references and symlinks. Count shared objects once by digest. Require a byte budget for both transfer and expanded storage before any payload trial. Retest with networking disabled.
3. **V0** requires an inspected rendering and its provenance. **V1** needs a geometry report including representation, watertightness where relevant, transforms, axis convention, extents, mesh resolution and visual versus collision geometry. Check authored metres per unit and up axis. Leave ambiguous frames unresolved.
4. **V2** needs independent calibrated dimensions, tolerance and revision. For a bearing, measure bore, outer diameter, width and seat geometry and reconstruct parameters separately. **V3** needs a traceable specification for properties such as mass tensor, grade, clearance, load and operating limits. Keep appearance separate from physical material.
5. **V4** adds a named, bounded simulation model with inertia frame, joint origins, limits, articulation, contact assumptions, boundary conditions, units, convergence and negative controls. **V5** needs independent validation over the specific use range with uncertainty and expert review. Store evidence at each stage. The helper only checks consecutive nonempty evidence pointers. A reviewer must verify their contents.

For comparison, DAT-0004 exposes MJCF joint defaults and explicit inertials. DAT-0005 has an SDF collision cylinder and differently scaled visual mesh. DAT-0006 covers glTF material extensions. DAT-0007 exercises authored USD scale and composition. Compare one transformed bound, dependency closure and joint frame before selecting any example. DAT-0008 is thermal time-series data and preserves a step at duplicate timestamps. These are metadata screens. No supplier payload has engineering clearance.
