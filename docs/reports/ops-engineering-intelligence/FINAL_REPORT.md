# Engineering Intelligence Library · 24 December 2026

**Ready for independent review of the second checkpoint.** The [library](../../engineering/research/README.md) now resolves every 2027 worker to a reviewed case or an explicit gap. The larger research program, production adoption and physical qualification remain open.

[Draft PR 158](https://github.com/Enigmaticzain/szm_forge/pull/158) uses `research/engineering-intelligence`. [The return](return.json) names the exact tested revision and baseline. Report-only commits can follow the tested revision. [Inventory](INVENTORY.json) · [Progress](PROGRESS.md) · [Continuation and targets](CONTINUE.md)

## What changed

| Category | Evidence |
|---|---|
| Software | 108 unique repositories after resolving two Safetensors URLs to GitHub repository 540033828. SRC-1019 remains an alias of SRC-0302. All 75 prior leads screened. |
| Maturity | R0 0, R1 61, R2 38, R3 7, R4 2, R5 0. In total 47 implementation reviews or better. |
| Research tools | 317 indexed records, 21 capabilities, 33 algorithms, 14 portable specialist skills plus one native replay skill. |
| Trials | 50 registered and reproduced, comprising 15 pilots, 19 machine cases and 16 new trials. 17 isolated comparisons at application boundaries. Ten reference machines. |
| Data and AI | 12 dataset records including four local fixtures and eight external file or index records. Eight inherited model identities with four architecture or pipeline reviews. Zero verified model inference runs. |
| Product research | Three feature studies and one material model. No separately verified count toward 100 professional application studies. |

## Decisions for implementers

- **Keep mesh and exact claims separate.** [Manifold](../../engineering/research/trials/geometry/README.md) reproduced a half-volume intersection and a watertight through-bore at the Forge mesh boundary. The bore volume exceeded the independent STEP result by 0.612907 mm³. Reusing a stale slot depth after a thickness edit left 1,200 mm³ of material. R4 covers the scoped mesh demonstration only.
- **Check fields separately from solver success.** The [beam control](../../engineering/research/trials/verification/README.md) passed equilibrium and tip tests with 16.67% relative root stress error on one element. Refining to 16 reduced this to 0.0651%. For turbulent pipe loss the independent Darcy calculation agreed at 15,063.99 Pa. The OpenFOAM tutorial uses kinematic pressure. Convert differences using density and check the datum.
- **Use the direct uniform-fin formula.** [SciPy DOP853](../../engineering/research/trials/thermal/README.md) compared with a persisted Forge job at R4. The finite volume profile missed the reference by at most 0.000097 K. The reduced predictor reached 0.001546 K maximum error on five withheld cases but took about 3.3 times the direct time including setup for 1,000 queries.
- **Inspect the actual result.** The [gear sweep](../../engineering/research/trials/mechanics/README.md) measured peak projected overlap of 15.9771 mm² in 64 samples. Correcting center placement left 0.0161 mm². Contradictory sketch lengths returned HTTP 200 with solved false. Preserve the existing [mesh-count discrepancy](../../engineering/research/guides/numerics.md), stale drawing dimensions and [incompatible training and provider defaults](../../engineering/research/guides/models.md) as follow-up defects.
- **Keep supplier import locked.** [NVIDIA evidence](../../engineering/research/trials/assets/README.md) covers 2,748 locators, 2,746 names and six revisions. The earlier 572-byte manifest observation remains unconfirmed here because provider metadata returned HTTP 403. No supplier scene, verified dimensions, physics variant or validation data were obtained. The owned fixture resolved two sidecars but contained a zero-thickness quad and no physical properties. The Gazebo SDF comparison exposed three unresolved references including a mesh outside the dependency list. OnRobot and Franka add screened indexes only.
- **Review each use.** Of 47 code decisions, 27 are conditional and 20 require review. Check GPL obligations for Gmsh, OpenFOAM and sdynpy, OCCT exceptions, ProgPy algorithm terms, OpenUSD terms and separate data licenses. Noncommercial flags on I-JEPA, LeJEPA and CAD-Recode v1.5 preclude the proposed commercial use. No model downloads, training, large supplier transfers or unreviewed third-party execution.

## Handoff to the planner and architecture owner

Read the [expanded manifest](../../engineering/research/planning-interface/EXPANDED_RESEARCH_MANIFEST.json) and [case matrix](../../engineering/research/planning-interface/coverage.csv) at the tested revision. All 10,400 worker IDs resolve across 1,040 cases. Keep the 532 gates and 48 migrations separate. There are 531 partial cases, 509 gaps and zero fully qualified cases. Of the 1,040 cases, 590 lack selected implementation references, 714 lack experiments, 142 have flagged rights reviews and 120 have prototype opportunities. All lack target-device evidence. The categories overlap. Preserve the planner's 76 used upstream pins separately from these judgments.

PR 156 currently pins 21107cdf. Its existing manifest bytes, eight EIL aliases and 69 direct suggestions remain available. Review the expanded path and commit explicitly before adoption. PR 157 supplied 14 architecture boundaries. Production implementation, the annual registry and shared contracts remain with their owners.

## Verification and resources

The [trial receipts](../../engineering/research/trials/receipts.json) total 13.811 s with a maximum of 61,002,515 traced bytes for one case. Previous pilot and machine receipts total 1.171 s and 0.330 s respectively. These are Python allocations and measured case durations. They exclude native memory, installation and most import costs. The isolated Linux x86-64 environment used Python 3.12.14 and about 1.1 GiB of installed packages. Its [46 package manifests](../../engineering/research/trials/environment.json) matched. Large simulations, inference, XR latency and low-end laptop performance still require appropriate hardware.

221 distinct local tests passed across the selected suites. Four provider checks initially skipped and then passed with the reviewed Gazebo file. Deprecation warnings remain in the test client and drawing dependencies. Commands and limits are in [the return](return.json). The local selection excludes the packaged desktop and complete UI suite. The [next milestones](CONTINUE.md) prioritize missing implementation and experiment evidence.
