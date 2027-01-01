# First two execution weeks

[Eight cases and controls](cases.json) · [Algorithms](algorithms.json) · [Local runners](run.py) · [Source review](src.json) · [Supplier records](external.json)

These are twelve proposals for the [open planner queue](../../planning-interface/remaining.csv). Each observation uses a synthetic fixture. The eight software reviews establish relevance by reading primary source and tests. Local experiments implement the comparisons independently. They do not establish upstream execution, adoption or physical qualification.

Use the [replay environment](../../README.md#run-the-extended-comparisons) and a disposable document store. Run from the checkout root.

```sh
export SZM_CAD_DOCUMENT_DIR="$(mktemp -d)" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for i in 0311 0312 0313 0314 0315 0316 0317 0318; do
  "$P" -B -m docs.engineering.research.trials.revalidate EXP-"$i" || exit 1
done
python3 -B -m unittest docs.engineering.research.trials.early.checks
python3 -B docs/engineering/research/library.py --json packet 68.001
```

| Case | Observed result | What would still invalidate reuse |
| --- | --- | --- |
| W01-01 · EXP-0311 | At parent R8, archived R7 still gives 6 mm. A self-parent is refused. | SRC-1231 checks topology. Existence and durability need storage evidence. |
| W01-03 · EXP-0312 | One reorder and a separate −0.25 mm pitch delta. | SRC-1232 applies a known move. Reject ambiguous identity and infer no author intent. |
| W01-11 · EXP-0313 | C branches from root. A → B remains, redo of B from C fails. | SRC-1233 checks conditional publication. A crash between writes needs a recovery test. |
| W01-20 · EXP-0314 | With 24 MiB pinned, 56 MiB fits the 64 MiB limit. Reject a new 48 MiB entry until release. | SRC-1234 measures eviction costs. Pins, concurrent access, GPU memory and aliases need separate checks. |
| W02-11 · EXP-0315 | A 4 mm hex recess in a flat 5 mm head leaves 1 mm. Zero floor and breakthrough fail. | Repeat on a real head with fillets and compare signed distance to the local wall. |
| W02-14 · EXP-0316 | The 7.13–7.17 mm interval straddles the 7.16 mm limit. Decision is indeterminate. | The band is an invented test fixture. Require gauge calibration and the governing decision rule. |
| W02-15 · EXP-0317 | A uniform radial 12 µm finish gives 8.024 mm by cylinder volume. | A thread flank needs a different model. |
| W02-20 · EXP-0318 | Three coarse, one fine. The fourth tap disagrees. The old section fails even when relabelled. | Demonstrate drawing regeneration and independent readback. |

Use the [fork procedure](../../skills/fork-and-reorder/SKILL.md) and [fastener inspection](../../skills/fastener-inspection/SKILL.md) for the worked examples. Every candidate in src.json names the revision, method, link to tests, dependency manifest, license and limits. Require an isolated dependency review before an upstream run.

## Four additional implementation references

Run `"$P" -B -m docs.engineering.research.trials.early.references` with the same 46-package interpreter. [Reference checks](references.py) compare local code with simple independent expectations. The placement check verifies the exact Forge source bytes first. All four records remain R2 and the four cases still lack registered experiments. No new prototype is counted.

| Case and source | Result | Integration limit |
| --- | --- | --- |
| W01-05 · SRC-1235 pytransform3d | Forge bounds and the [two-landmark procedure](../../skills/rigid-frame-chain/SKILL.md) agreed within 6.13 × 10⁻¹⁶ mm. Inverse error was 4.45 × 10⁻¹⁶ mm or less. Reversing composition erred by 14.1421 mm. | Explicitly check singularity, orthogonality and handedness at the import boundary. A forward reference is needed even when an inverse succeeds. |
| W01-06 · SRC-1236 OmegaConf | Both widths changed to 90 mm. Only B retained the 8 mm override. The cyclic graph failed. | Store authored overrides separately from resolved snapshots. The local plate check uses numeric scalar fields only. The general merge primitive needs an external cycle check. |
| W01-14 · SRC-1237 MessagePack | The opaque seven-byte record and warning survived a width edit. A mandatory record and truncated bytes stopped the change. | A decoder can retain the payload while changing its framing. Preserve the entire optional record. The local test never calls a vendor hook. |
| W01-15 · SRC-1238 Library of Congress BagIt | Three resources resolved to plate revision 7. Replacing D8 by D9 preserves length but withholds the hole and tap. A foreign revision was refused. | Require full content checks. An authenticated manifest and the actual dependency graph must come from the owning system. |

## Refresh without executing provider code

Run `python3 -B -m docs.engineering.research.trials.early.refresh` with approved public network access. Save stdout as a separate review file. [Refresh](refresh.py) joins the numeric GitHub repository ID and registered slug, compares the default-branch revision and license label, and verifies pinned file bytes. It records errors without editing accepted evidence. A new revision requires new source and license review. A missing file, redirect or failed digest blocks that comparison. Never authorize a dependency from the metadata label.

On 27 December 2026 all 41 file roles matched across the eight software sources. BagIt uses its README for both documentation and the CC0 indication. GitHub returned NOASSERTION for NetworkX, Dulwich and MessagePack. Primary terms indicate BSD-3-Clause, a choice of Apache-2.0 or GPL-2.0-or-later, and Apache-2.0 respectively. BagIt had no provider license label and remains under review. Resolve the chosen path and notices before reuse. The NIST and NASA checks covered five and four files respectively.

- DAT-0019 uses only two small [NIST simulation tables](https://github.com/usnistgov/exp_and_sim_pod/tree/584045383e9bc7c2375a4f7bab8f0030dfbf6deb/data). Twenty rows each, widths 11 and 8. Each has five missing entries in the three voxel columns. Multiply column three by 0.00004 mm³ per count to recover 0.028 and 0.032 mm³ on the first rows. Preserve missing values and separate simulation runs from experimental specimens. No detection probability was estimated.
- MOD-0009 identifies the [NASA hybrid battery model](https://github.com/nasa/Li-ion-Battery-Prognosis-Based-on-Hybrid-Bayesian-PINN/tree/418d800a307c0c2f1ad6827ad434e56b6fc08ffc). Review the update rule separately from hard-coded training paths and pickle-enabled input. Rights, parameters, compatible data and a measured voltage baseline remain unresolved. No model files loaded.
- [Eigen metadata](https://gitlab.com/api/v4/projects/libeigen%2Feigen) resolved to project 15462818 and [AM-Bench](https://github.com/usnistgov/ambench) exposed a release code directory. Neither observation adds a review or a dataset. Direct catalog probes for Zenodo, data.nasa.gov, data.nist.gov, NIST regression data and [SimReady](https://huggingface.co/api/datasets/nvidia/simready-assets) returned HTTP 403 here. This describes access from this environment. Preserve the [bounded supplier procedure](../assets/README.md) for a permitted host.
