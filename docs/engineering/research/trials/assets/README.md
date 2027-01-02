# Asset closure and mechanical inspection

**Decision for CAP-0007.** The current Forge code can check a local package and retain a locked supplier record. Evidence for the named NVIDIA bearing stops at prior packaging metadata. No individual supplier asset has passed even the visual gate here. Keep the [screening controls](../../guides/assets.md) in front of any importer.

[Cases](cases.json) · [Offline experiments](run.py) · [Optional file inspector](provider.py) · [SKL-0011](../../skills/asset-closure/SKILL.md)

## Reproduction

Use Python 3.12 in the [isolated research environment](../../README.md) from the repository root. No network, paid service, new dependency or CAD renderer is needed for these experiments.

```sh
python -B -m docs.engineering.research.trials.run EXP-0221
python -B -m docs.engineering.research.trials.run EXP-0222
python -B -m unittest docs.engineering.research.trials.assets.checks
python -B -m pytest -q -p no:cacheprovider tests/test_simready_manifest.py tests/test_sdf_scene.py
```

The last command passed 52 tests and skipped four optional provider tests without a provider root. With the single reviewed Gazebo file described below, all 56 passed. Those tests and file screens add no experiment IDs beyond EXP-0221 and EXP-0222.

### EXP-0221 and PRT-0221 · Owned package

Read the [owned policy](../../../../../tests/fixtures/simready_manifest/policy.json) and [manifest](../../../../../tests/fixtures/simready_manifest/owned_bearing/com.nvidia.simready.packaging.json). The package is synthetic. The title “bearing” has no geometric authority. Follow the actual [replay_local_package](../../../../../ai_service/assets/simready.py) into [compute_effective_permissions](../../../../../ai_service/assets/permissions.py) using the [ARC-ASSET-001 boundary](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/capabilities.json). This compares main's existing functions with the documented boundary. The separate architecture prototype was not run.

- The 523-byte packaging JSON names two hashed sidecars, 147 bytes for root selection and 448 for the bill of materials. Its two reviewed text layers use 211 and 239 bytes. Exactly 450 bytes of layer payload and 1,568 bytes across the five files agree. The policy is separate.
- The root explicitly references the child mesh. The additional in-memory check matches that direct edge against the reviewed paths and refuses an unexpected nested reference. It handles this exact pair only. Generic USD composition requires a separate inspector for variants, external layers, payloads, time samples, material bindings, assets and resolver policy.
- The Z-up right-handed source has 0.01 m per unit. One four-corner face spans 0.01 × 0.01 × 0 m in its local frame. The 0.1 m placement is already in metres. The derived extent, with absolute comparison tolerance 10⁻¹² m, is a fixture calculation. No independent dimensions, closed volume, physical properties or bearing specification exist.
- An unknown child view permission stopped replay **before reading either layer**. The nominal fixture grants package redistribution. Adding the registry decision left all five combined actions unknown. A separate artificial grant passed and a child denial overrode it. The five actions are view, modify, export, redistribute and train. Check acquisition, local use, commercial distribution, conversion and derived artifacts separately before any transfer.

### EXP-0222 · SDF inertia and missing references

The offline test calls [load_scene_from_bytes](../../../../../ai_service/assets/sdf.py) on an original single-link XML control in an empty directory. The additional file inspection reproduced the result using [gear_part/model.sdf](https://github.com/osrf/gazebo_models/blob/8163eb4b5e7e21985c6591d1c0bfb56468c0093f/gear_part/model.sdf) from DAT-0005. Attribute Nathan Koenig, 2012, under the [declared CC BY 3.0 terms](https://github.com/osrf/gazebo_models/blob/8163eb4b5e7e21985c6591d1c0bfb56468c0093f/LICENSE). No mesh or material file was transferred. Keep redistribution unresolved. For a permitted read-only root with the reviewed 1,342-byte file and its notice, verify the digest with the inspector first.

```sh
python -B -m docs.engineering.research.trials.assets.provider gazebo ../gazebo/gear_part/model.sdf
SZM_SDF_PROVIDER_ROOT=../gazebo python -B -m pytest -q -p no:cacheprovider tests/test_simready_manifest.py tests/test_sdf_scene.py
```

The collision cylinder has mass 0.5 kg, radius 0.0392125 m, height 0.012 m and center offset 0.005875 m along Z. About a link-origin axis 30° from X toward Z, the cylinder reference is 0.75 × m × ((3r² + h²)/12 + d²) + 0.25 × mr²/2. Forge's imported tensor gives 0.000257696499375 kg·m² after projection and translation. The analytical reference is 0.0002576965087890625 kg·m². The discrepancy falls below the 10⁻¹¹ kg·m² tolerance for the rounded input tensor. Applying visual scale 0.25 to the collision radius, or omitting the origin shift, each exceeds this tolerance.

The [ARC-ASSEMBLY-001](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/capabilities.json) comparison needs both pose and the frame of the original tensor. An inertia match only checks consistency with the proxy. The material script and texture directory appear under `dependencies`. The third missing URI, a DAE mesh, sits under `occurrences[].display_mesh`. Collect both sets before claiming closure. No pitch, teeth, material grade or real-world load rating can be derived from the cylindrical proxy.

## NVIDIA supplier evidence

[PR 141 at line 95](https://github.com/Enigmaticzain/szm_forge/blob/9235474ba9ed46b4ebb498e1280dea40a8982bee/docs/reports/10B.001/progress.md#L95) records the anonymous retrieval of a 572-byte [packaging file](https://huggingface.co/datasets/nvidia/simready-assets/resolve/653d91e182011f357cf1644013cc94ddf194d349/consumable_bearing_ball_a01/com.nvidia.simready.packaging.json) with SHA-256 `6aed0e20835b00224abee149ed629ed1ff318e72a51416d8a5f4addb3cc72e09` and declared CC-BY-4.0. The record stayed locked, with no eligibility flags and no root, BOM or dependency retrieval. Current cloud access to Hugging Face metadata returned HTTP 403. The live provider result could not be repeated. The inspector's supplier mode is for a separately authorized local copy of that exact file. It checks the historical digest, package ID and license before listing sidecars. A positive supplier replay was unavailable here.

The [pinned upstream example](https://github.com/NVIDIA-Omniverse/simready-central/blob/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/docs/examples/index_to_library.py#L102-L130) was read as text only. Its pull operation downloads the entire asset folder and keeps the last URL by name. Do not run it for this screening. Prefer an explicitly approved pinned packaging file first. The [root layer reader](https://github.com/NVIDIA-Omniverse/simready-central/blob/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/docs/examples/index_to_library.py#L349-L362) reads `customLayerData.SimReady_Metadata`. Review USD author, asset license, units, extents, mass and selected `Variants.Physics` against sidecar profile and tool versions. Presence, values and validity of these fields for this bearing are unknown. Only after rights checks, compare every referenced file with its BOM hash, include texture and composition dependencies and cap compressed and expanded bytes. Assembly frames, joint axes, inertia, collision accuracy and calibrated material data need their own tests. No asset-level size or full storage estimate can be inferred from the 572 bytes.

## Locator identity audit

The [public submission files](https://github.com/NVIDIA-Omniverse/simready-central/tree/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/submissions) are distinct from the referenced scenes. Keep the [Apache-2.0 license](https://github.com/NVIDIA-Omniverse/simready-central/blob/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/LICENSE), notices and changes with any approved reuse of the indexes. The parser validated the following byte-limited text files. Names are case-sensitive, and revisions count distinct dataset commits per file. Only DAT-0010 and DAT-0011 extend the dataset register. The last three rows are comparison controls.

| Inspector mode | Relative path under submissions | Bytes | Locators | Names | Revisions |
|---|---|---:|---:|---:|---:|
| index · DAT-0009 | nvidia/simready-assets | 455099 | 2748 | 2746 | 6 |
| DAT-0010 | onrobot/simready-grippers | 776 | 5 | 5 | 2 |
| DAT-0011 | frankarobotics/simready-assets | 648 | 4 | 4 | 4 |
| robotiq | Robotiq-Official/simready-assets | 1641 | 10 | 4 | 10 |
| trane | TraneTechnologies/simready-assets | 680 | 4 | 4 | 4 |
| vertiv | Vertiv/simready-assets | 7262 | 47 | 47 | 47 |

For example, select one small index. The inspector checks the local digest pinned in [datasets.json](datasets.json) or [provider.py](provider.py). It never fetches the referenced URLs. Follow the [earlier guide](../../guides/assets.md) for the NVIDIA index.

```sh
curl --fail --max-filesize 776 --max-time 12 https://raw.githubusercontent.com/NVIDIA-Omniverse/simready-central/51f2dcfe905d62aa8a0e33fc4570df139e2e9de4/submissions/onrobot/simready-grippers -o ../onrobot-index.txt
python -B -m docs.engineering.research.trials.assets.provider DAT-0010 ../onrobot-index.txt
python -B -m docs.engineering.research.trials.assets.provider index ../simready-index.txt
```

NVIDIA has four ball-bearing prefixes among seven names containing “bearing”. The other three include a puller, pin and caster. Two names contain “physics”. These strings give no evidence of a physics model. Key records by **repository, asset name and revision**. Selecting only the last row for each name drops two NVIDIA locators and six Robotiq locators. The OnRobot and Franka records are still below V0. A review of an actual arm would need independent joint axes and limits, mount coordinates, mass basis and measured geometry. Keep the [V0–V5 admission criteria](../../guides/assets.md) independent of data access and permission outcomes.

## Supplier dependency review · 27 December 2026

[Machine-readable inventory](dependencies.json) · [Inspector](dependencies.py) · [Offline controls](dependency_checks.py)

```sh
python3 -B docs/engineering/research/library.py check
python3 -B -m docs.engineering.research.trials.assets.dependencies
python3 -B -m unittest docs.engineering.research.trials.assets.dependency_checks
```

For a permitted public metadata refresh, add `--refresh` to the dependencies command. It checks five fixed text objects against their byte lengths and SHA-256 values, then compares the derived listing with the stored record. Three GitHub API reads are limited to 256,000 bytes each. No redirects, credentials, archives, textures, mesh files or supplier code are needed. Keep prior data on any mismatch and inspect the changed revision before replacing it. The offline summary reads stored observations. Only a fresh comparison rechecks provider availability.

### DAT-0004 · Panda dependencies and declared dynamics

The [MuJoCo Menagerie description](https://github.com/google-deepmind/mujoco_menagerie/blob/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda/panda.xml) has 67 distinct names matching the [asset listing](https://github.com/google-deepmind/mujoco_menagerie/tree/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda/assets). They comprise 59 OBJ and eight STL references totaling 34,292,713 bytes as listed. There are 56 distinct visual files and 12 collision files. The intersection is finger_0.obj. A counter that adds the two role totals would count one file twice. Only the directory entries were inspected. Nested OBJ dependencies, mesh bytes and dimensions remain unknown.

The 14,386-byte XML describes seven hinge joints and two finger slides. Under the model's SI convention, the first hinge inherits ±2.8973 rad and each finger inherits 0 to 0.04 m. The two fingers share a tendon with coefficients of 0.5 and have an equality constraint. The controller range of 0 to 255 is a command range. Do not interpret it as finger travel. These inheritance rules apply to this one reviewed file.

Including the fixed base, 11 masses sum to 17.451901 kg. Each declared symmetric inertia tensor I passed two strict positive-definiteness checks using leading principal minors. The second tensor is trace(I) × identity / 2 − I. Its eigenvalues are half the differences between the sum of two principal moments and the third. A positive inertia matrix alone can fail that test. The negative controls include diagonal moments (3, 1, 1) and an off-diagonal violation. These necessary checks cannot validate the calibration, frame transforms or payload rating. SI units for mass, inertia and slide travel are assumptions to verify with the supplier.

**Contact discrepancy.** The [README](https://github.com/google-deepmind/mujoco_menagerie/blob/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda/README.md#L40) describes an exclusion between link7 and link8. The [XML](https://github.com/google-deepmind/mujoco_menagerie/blob/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda/panda.xml#L284) explicitly excludes link0 and link1. No body named link8 is declared. Preserve the XML pair and flag this disagreement. Reconcile the model revision, implicit parent filtering and intended contacts before a solver translation. The supplier specifies MuJoCo 2.3.3 or later and [Apache-2.0](https://github.com/google-deepmind/mujoco_menagerie/blob/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda/LICENSE). Check the upstream robot description and derived mesh rights separately.

### DAT-0020 · NVIDIA material release

The [v0.2.0 release](https://github.com/NVIDIA-Omniverse/PhysicalAI-SimReady-Materials/releases/tag/v0.2.0) maps to [the reviewed documentation](https://github.com/NVIDIA-Omniverse/PhysicalAI-SimReady-Materials/blob/8f80fbd1e5e2fe1d861a1a7589748341f216d17d/README.md). Its 15 categories total 1,705 declared materials. The 16 archive parts total 11,439,079,201 bytes. Leather has both a .z01 and a .zip part. The inventory contains the release asset IDs, sizes and supplier-provided digest labels. No downloaded archive bytes were checked. This release counts once. Its repository stays at R1.

The package expects the shared open_pbr_uber_base_class.usda file and relative texture layout. The documented stack is OpenUSD 24.08, MaterialX 1.38.10-OpenPBR and OpenPBR 1.1. The supplier declares [MIT-0](https://github.com/NVIDIA-Omniverse/PhysicalAI-SimReady-Materials/blob/8f80fbd1e5e2fe1d861a1a7589748341f216d17d/LICENSE.md) for the materials and textures. Review actual dependencies before distribution. The 609 Metal entries cannot stand in for alloy grades, heat treatments or measured constitutive properties. The advertised non-visual attributes require separate sensor calibration. No sample was imported, rendered or simulated.

Keep this metadata separate from the restricted Hugging Face asset investigation in DAT-0009. All four asset eligibility levels remain unknown for both records reviewed here. No new EXP, PRT, R2 or higher classification follows from this inspection.
