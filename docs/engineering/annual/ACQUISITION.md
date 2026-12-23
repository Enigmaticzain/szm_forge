# Component acquisition and decision record

Start with [existing pinned files and terms](../REUSE.md), the [catalogue gate](QUALIFICATION.md) and [source selection](../SOURCES.md). No supplier payload acquired here. Treat source discovery, asset permission and engineering qualification as separate decisions.

## NVIDIA pilot

The [historical conveyor inspection](../../history/scene-evidence/02-physics-integration/01-SIMREADY-ASSET-INVENTORY.md) reports 2,677 items, 490 GB, Xet storage, a 285 MB conveyor_belt_a47 and CC BY 4.0 metadata. It describes a packaging JSON pointing to license, BOM, conformance and root USD metadata, USD layers under simready_usd and thumbnails. These are historical observations. A conveyor package cannot establish bearing rights. For a verified [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) work, commercial sharing and adaptation generally require attribution, license link, retained notices and disclosure of changes. Check authorship, excluded components, marks and other rights independently.

[PR 158 EIL-ASSET-001](https://github.com/Enigmaticzain/szm_forge/blob/fb6b8b3a165a2a48c326599202d5428560fbf345/docs/engineering/research/manifest.json#L133) separates the [Apache-2.0 registry entry](https://github.com/NVIDIA-Omniverse/simready-central/blob/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/submissions/nvidia/simready-assets#L373) from the [supplier bearing manifest](https://huggingface.co/datasets/nvidia/simready-assets/resolve/653d91e182011f357cf1644013cc94ddf194d349/consumable_bearing_ball_a01/com.nvidia.simready.packaging.json). Supplier metadata access returned 403 in the recorded investigation. Keep link-only. Prior reported hash, code license and conformance labels leave supplier grants unresolved. Mass, inertia, friction, joints, collision and calibrated materials remain unknown until authorized USD inspection.

When permitted, call ai_service/assets/simready.py resolve_pinned_manifest with an existing approved bounded cache. Keep the default anonymous dry-run, exact revision, 1 MiB ceiling and 10 s timeout. On denial retain locked metadata and reason. Review the resolved ID, file bytes, digest, package license and full dependency budget before requesting any further files. Use local_files_only for offline replay. Request separate approval for large or paid downloads.

## Evidence before use

For **each source below**, viewing, downloading, modification, local use, commercial use, redistribution, export, conversion, training and derived datasets are individually unresolved for candidate payloads until a reviewer records explicit applicable terms. Unknown blocks the operation. Preserve the exact upstream revision, author, acquisition conditions, terms URL and text hash, permitted purpose, notice, reviewer and date in the existing assignment evidence. Evaluate the registry, model, data, weights, fonts, textures and each referenced file separately. Apply the most restrictive decision across the closure. Never infer permission from an accessible endpoint.

The existing ai_service/assets/permissions.py:71 checks view, modify, export, redistribute and train. Hold download, local use, commercial use, conversion and derived dataset actions for separate documented review even when all five implemented checks pass. A purchase or standards subscription may cover only individual consultation. Do not mirror paywalled tables or submit restricted geometry to remote tools.

### Candidate intake order

Discovery URLs below are review leads. The cloud proxy denied live Poly Haven terms access with HTTP 403. No fresh upstream license verification is claimed.

| Candidate | Smallest useful comparison and outstanding rights |
|---|---|
| [NVIDIA Isaac Lab](https://github.com/isaac-sim/IsaacLab), [OpenUSD](https://github.com/PixarAnimationStudios/OpenUSD) | Compare one rigid-body schema and scale on an owned box. Separate framework, runtime, sample scenes and pretrained assets. Review NVIDIA PhysicalAI materials, OnRobot and Franka entries at REUSE lines 129–131 independently. |
| [ABC](https://deep-geometry.github.io/abc-dataset/), [Fusion 360 Gallery](https://github.com/AutodeskAILab/Fusion360GalleryDataset) | Compare one trimmed face against an editable construction sequence. Inspect original contributor permissions and research restrictions before using either geometry or history. |
| [DeepCAD](https://github.com/ChrisWu1997/DeepCAD), [SketchGraphs](https://github.com/PrincetonLIPS/SketchGraphs) | Test sketch constraints and extrusion reconstruction on owned controls. Trace source CAD rights through derived sequences and learning splits separately from loader code. |
| [PartNet](https://partnet.cs.stanford.edu/), [ShapeNet](https://shapenet.org/) | Compare part hierarchy and segmentation. Hold commercial integration pending access terms, annotation rights and underlying mesh grants. |
| [Objaverse](https://objaverse.allenai.org/), [Objaverse-XL](https://github.com/allenai/objaverse-xl) | Resolve one object to its original repository, individual license and texture dependencies. Filter research-only or incompatible assets before any conversion. |
| [Openverse](https://openverse.org/), [Poly Haven](https://polyhaven.com/license) | Find one surface reference. Confirm original author and asset grant separately from metadata, API limits and preview images. Never infer measured roughness from appearance. |
| [FreeCAD parts](https://github.com/FreeCAD/FreeCAD-library), FastenersWB, cq_warehouse and cq_gears | Inspect REUSE lines 40–43 and 55 for pinned generators. Compare screw pitch, bearing bore and gear tooth count. Check each dimensional table and output right separately from Apache or other code grants. |
| [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie), [Gazebo](https://github.com/osrf/gazebo_models) | Inspect Panda joint and gear collision pins at REUSE lines 132–133. Check per-robot mesh provenance, axis conventions and attachment limits. |
| [SKF](https://www.skf.com/), [TraceParts](https://www.traceparts.com/) | Request a specific bearing designation and permitted internal CAD uses. Retain links only until supplier confirms redistribution, automated retrieval and derivative use. |
| [Materials Project](https://materialsproject.org/), [NIST WebBook](https://webbook.nist.gov/chemistry/), CoolProp and pycalphad | Compare one property at a declared phase, pressure and temperature. Distinguish calculated and measured values. Check database, article and fitted parameter rights independently of engine licenses. |
| [Project Chrono](https://github.com/projectchrono/chrono), [Hugging Face datasets](https://huggingface.co/datasets) | Inspect one suspension reference or engineering data card with known parent lineage. Verify hard points, load units and experimental method. No machine-family leakage across training and evaluation. |

## Replay and promotion

From repository root the cloud environment ran **52 passing tests** with no supplier payload.

```sh
../forge-mesh/bin/python -B -m pytest -q -p no:cacheprovider tests/test_simready_manifest.py tests/test_asset_permissions.py
```

For the owned bearing read tests/fixtures/simready_manifest/policy.json, construct Submission from submission and call replay_local_package on owned_bearing with remaining policy keys. Across 30 timed repeats after warmup the local median was 1.23 ms. One owned record replayed. Redistribution was eligible while preview, collision, dynamics and manufacture were false. Tests exercise missing grants, path escape, unresolved layers, ambiguous roots and changed hashes. This measures fixture processing only.

1. Search and filter the metadata index by family, supplier revision, units, eligibility and missing fields. Preserve supplier ID plus revision and manifest digest. Group byte duplicates by hash and equivalent parts by normalized dimensions, handedness, material and interface. Keep distinct provenance and occurrence IDs.
2. Resolve approved dependencies beneath a private cache root with byte limits. Show bounds before approved geometry. Pin referenced versions, evict least recent unpinned entries, quarantine mismatches and preserve the last valid snapshot offline. Never silently resolve a newer catalogue.
3. Check handedness, up axis and metres per unit with an independent known length. Validate topology, positive volume, transforms, material provenance, collider fit, mass and positive physical inertia, joint axes and limits. Record absent properties explicitly.
4. Report visual, dimensionally verified, editable parametric, simulation-ready, physically validated and manufacturing-qualified claims separately. Require independent drawing comparison, rebuild after edit, solver checks, matched physical measurements and process-specific inspection respectively. Reject a class whenever required evidence is absent.

Publish separate totals for indexed records, imported assets, unique engineering components and verified buildable configurations. New external additions in this pass are zero in all four categories. Preserve ≥1,000 buildable choices across ≥8 families. Start with ten candidates per family using existing generator option sets and ranges. Measure unique passing configurations per reviewed hour, failures and storage across two batches. Stretch to 1,500 across ten families only if the lower observed batch rate times remaining reviewer hours covers the shortfall with 25% rework reserve. Reforecast monthly. Never project release capacity from the fixture timer or count cosmetic variants.
