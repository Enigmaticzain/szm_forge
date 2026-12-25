# Component and field evidence · 24 December 2026

[Six data records](datasets.json) · [Eight control cases](cases.json) · [Methods](algorithms.json) · [Runner](run.py) · [Worked skill](../../skills/component-evidence/SKILL.md)

## NVIDIA decision

Retain the named bearing as **unverified supplier metadata**. A repeat request for [official dataset metadata](https://huggingface.co/api/datasets/nvidia/simready-assets) returned HTTP 403 in this environment. No supplier package, root selection, layer, validation file or payload was fetched. The prior 572-byte packaging observation, its stated CC-BY-4.0 license and its unresolved dependencies remain documented in the [earlier audit](../assets/README.md#nvidia-supplier-evidence). The owned quad is an importer control only. It gives no dimensions for the bearing.

The [official NVIDIA mirror](https://github.com/NVIDIA-Omniverse/simready-central/blob/f61add3cab3424b4bbaeb8a22f0941b99ccc9cef/README.md) identifies the accepted catalogue lists and points to the separate submission repository. Its [submission index](https://github.com/NVIDIA-Omniverse/simready-central/blob/f61add3cab3424b4bbaeb8a22f0941b99ccc9cef/submissions/nvidia/simready-assets) still has Git blob `55a772c5575f9c34fa1d5635a76f69ad5ea9a53f` and 455,099 bytes. The [category tree](https://github.com/NVIDIA-Omniverse/simready-central/blob/f61add3cab3424b4bbaeb8a22f0941b99ccc9cef/namespaces/nvidia.categories.json) is blob `c835d7b7cd73875257abbe3c8b4c94ee001f65e6` with 191,404 bytes. Keep [Apache-2.0 terms](https://github.com/NVIDIA-Omniverse/simready-central/blob/f61add3cab3424b4bbaeb8a22f0941b99ccc9cef/LICENSE) for the index repository separate from supplier permissions.

Run the [bounded metadata join](catalogue.py) on approved local copies. The inspector reads only these two files after digest checks. It never follows URLs.

```sh
python -B -m docs.engineering.research.trials.supplier.catalogue ../simready-index.txt ../nvidia.categories.json
```

- 2,748 locators resolve to 2,746 names at six revisions. Preserve the repository, name and immutable revision together.
- 2,743 names have explicit categories. Industrial accounts for 1,351, residential 1,192, hospital 160 and lighting 40. Exclude the other dataset's GB300 entry and the wildcard from this count. The towel stack, jug and front coilover have no explicit category here. Four bearing-ball names are indexed. None is dimensionally qualified.
- Substituting the submission list for the category tree fails the byte ceiling. Counts establish catalogue scope only. They supply no engine benchmark, rated load, data grant or storage estimate for the underlying scenes.

The [current upstream guide](https://github.com/NVIDIA-Omniverse/simready-central/blob/f61add3cab3424b4bbaeb8a22f0941b99ccc9cef/docs/index-to-library-guide.md#L368-L397) distinguishes the package license from the USD author's license and the submitted validator run from validation embedded at authoring. Its pull command downloads entire folders. Avoid that command in a metadata review. With separate authorization compare the exact package identifier and digest, root selection, BOM, composed layers, asset license, units, frames and variants. Require per-engine validation results with versions and device evidence before accepting a simulation claim. Labels for MuJoCo, Newton or PhysX in the guide are examples. They do not establish that a given bearing supports any engine.

## Replaying the controls

Use the isolated [research environment](../../README.md#reproduce-the-comparisons) from the repository root. Each command checks one registered experiment, including its refusal. The first four and the sixth invoke existing application functions. The other three use independent analytical or stream fixtures. No external dataset is required at run time.

```sh
for id in 0261 0262 0263 0264 0265 0266 0267 0268; do
    python -B -m docs.engineering.research.trials.revalidate "EXP-$id" || exit 1
done
```

| Case | Observation | Remaining work |
|---|---|---|
| W09-07 · 0261 | 6204 measured 19.99999933 × 47 × 14 mm. The rejected 6304 violates outer diameter and width. | DAT-0013 covers a nominal 6200, not an independent 6204. Obtain a drawing and tolerance class. |
| W03-07 and W03-19 · 0262 | 2.70 g/cm³ gives 2.700 g for a 10 mm cube and −510 g for the substitution. The Forge register still flags unverified density. | Preserve alloy condition and source. Block substitution pending temperature evidence and dependent result review. |
| W03-03 and W03-20 · 0263 | A private index stages one unchanged, one new and one revised edition. A conflicting fourth row leaves the original intact. | Implement persistence and a user migration preview under the catalogue owner. |
| W51-19 · 0264 | The MJCF walker resolves two local references. A modified same-size mesh blocks two consumers. | Include the selected root in a real archive's own manifest. Verify every dependency before loading an engine. |
| W36-09 · 0265 | The clock control identifies two missing slots and no gaps for bounded jitter. | Obtain the actual sampling interval before measuring a field history. |
| W51-05 · 0266 | One denied parent excludes 100 of 300 synthetic rows. | Resolve real rights and trace multiple derivation levels before export. |
| W42-14 · 0267 | Requested 600 mm/min exceeds the example machine cap by 100 mm/min. | The simulator scenario exposes no valid flute count or chip load. Require reviewed machine and tool data. |
| W36-07 · 0268 | Two boot identities survive one retransmission. A changed payload under the same key fails. | Test persistence, reset authority and retention on recorded device data. |

## Supplier evidence boundaries

- **Editable geometry.** DAT-0013 provides nominal parameters and the Forge generator creates a mesh. No authored parametric part, editable feature history or measured fit was recovered.
- **Articulated assembly.** DAT-0015 is a separate UR5e model from the previously screened Panda. Its compiler specifies radians and an assets directory. The 20 OBJ names in the XML matched the [directory listing](https://github.com/google-deepmind/mujoco_menagerie/tree/0b8773ab17a2472e819ac366cd9f73d4df352435/universal_robots_ur5e/assets), which reports 30,983,304 bytes in total. No mesh bytes were acquired. Collision geometry was manually designed upstream. Visual fidelity, import success and actual robot accuracy remain untested.
- **Field data.** DAT-0016 has four industrial temperature labels while its description discusses three events. Preserve this discrepancy before constructing a target. DAT-0018 gives sorted inter-failure intervals for two aircraft. Their means are 108.0833 h and 64.125 h. Chronological order cannot be reconstructed from the sorted rows. Neither record provides qualified remaining-life training data.
- **Outstanding access.** The [NASA ProgPy reader](https://github.com/nasa/progpy/blob/69d625fff76f554f83b43f4f3cc55d6b59eb0f0f/src/progpy/datasets/nasa_cmapss.py) describes run-to-failure training sequences and truncated test histories. [Zenodo metadata](https://zenodo.org/records/15346912) and NIST metadata were unavailable here with HTTP 403. The loader was read as text only. No such archive or additional dataset record was taken from those locators.
