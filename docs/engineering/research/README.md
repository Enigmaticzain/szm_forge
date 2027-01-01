# Engineering Intelligence Library

[Searchable index](INDEX.md) · [Planning interface](planning-interface/README.md) · [Machine lab](lab/README.md) · [Checkpoint](https://github.com/Enigmaticzain/szm_forge/blob/801bf36b86515243906c2b69841bfa2b20013f2d/docs/reports/ops-engineering-intelligence/FINAL_REPORT.md)

**Find a case or capability** in the [annual case matrix](planning-interface/coverage.csv) or the [expanded manifest](planning-interface/EXPANDED_RESEARCH_MANIFEST.json). The matrix covers 1,040 case groups and all 10,400 worker IDs. The expanded view has 25 capabilities and 69 direct assignment suggestions. A case with a gap still resolves to the planning pins, owner boundary and a proposed check. Choose an existing engineering comparison, inspect the stated limits and reproduce its negative control. Production model, solver contracts and assignment issuance stay with their owners.

## Current review

- [Dispatch research](knowledge/README.md) to independent cloud workers. The [two rehearsals](knowledge/rehearsal/README.md) produced six new advisory comparisons. [Tool screens and provider limits](knowledge/tools.md) explain how to repeat acquisition.

- [Product replay](trials/products/combined.md) covers 108 experiments on eleven input sets, including main at ff73ca645, PR 160 at 18867c4ae and the combined PR 234 at 20c50ff75. Use the exact product index and review the historical counterexamples.
- [Twelve early proposals](trials/early/README.md) link revision integrity and fastener measurements to worked controls. The [remaining queue](planning-interface/remaining.csv) retains all 645 planner gaps and holds until independent review.
- [Supplier dependencies](trials/assets/README.md#supplier-dependency-review--27-december-2026) separate declared Panda mesh roles and inertias from calibrated properties, and the NVIDIA materials release from supplier scene packages.
- [Revision lineage](trials/lineage/README.md), [component evidence](trials/supplier/README.md), [rotor and calibration](trials/rotation/README.md) and [transients](trials/transients/README.md) add 50 fixtures. [Implementation reviews](trials/discovery/README.md) include a separate batch of 23 CPU comparisons.
- For W37-11 use the reviewed Modelica inertia balance under CAP-0022. For the W24 restart use EXP-0281 and EXP-0299. Read the comparator, negative control and remaining limitations on the case packet before choosing an implementation.

## Find and replay evidence

Run from the repository root with Python 3.12 and SQLite FTS5. Search builds in memory by default. Use a disposable external database to reuse the index. Rebuild it when the canonical JSON changes.

```sh
R=docs/engineering/research
python3 -B "$R/library.py" check
python3 -B "$R/library.py" packet W15-05
python3 -B "$R/library.py" --json packet 446.014
python3 -B "$R/library.py" --json show SRC-1038 EXP-0201 LIC-1038
python3 -B "$R/library.py" --db ../forge-research.sqlite build
python3 -B "$R/library.py" --db ../forge-research.sqlite update
python3 -B "$R/library.py" --db ../forge-research.sqlite search "involute gear" --kind SRC --domain B
python3 -B "$R/library.py" search --license Apache-2.0 --hardware CPU --maturity R2
python3 -B "$R/library.py" search --commercial review --kind SRC --capability CAP-0005
python3 -B "$R/library.py" search --revision e73874cf17a25447a99b1e7c22a4d5af38560e9c
python3 -B "$R/library.py" --json show SRC-0102 LIC-0102 SKL-0001 EXP-0107
python3 -B "$R/library.py" packet "Implement parametric spur gear generation and mating validation."
python3 -B "$R/library.py" --json packet 19.003
python3 -B "$R/lab/run.py" EXP-0108
python3 -B "$R/lab/run.py" --check
python3 -B -m unittest docs.engineering.research.library_checks docs.engineering.research.lab.checks docs.engineering.research.stage_checks docs.engineering.research.profile_checks docs.engineering.research.trials.early.checks
```

Search ranks matching terms and may return partial matches. Filters are combined. The revision filter matches the exact upstream pin, including inherited leads. A missing pin gives no result. For Forge revision comparisons use a checkout of the requested research commit. Select explicit IDs for decisions. Use `show` to export selected records, including reverse references. Packet text matching uses words in capability names. Ambiguous or unknown requests require an explicit capability ID. Past pins remain available in Git. Revisit the source test, dependencies and permissions after upstream changes.

## Run the extended comparisons

Use [the replay environment](#reproduce-the-comparisons) and the [trial receipts](trials/receipts.json). Before installing anything, review the binary sources, terms, direct requirements and transitive dependency set. Prefer approved local wheels and an isolated environment. The [environment snapshot](trials/environment.json) lists all 46 installed packages used in the base replay environment apart from pip, including test dependencies. Its check compares 7,696 installed files against RECORD and recorded manifest digests. It excludes generated scripts, bytecode, installer metadata and the separate drawing overlay. This detects drift on the measured platform. It does not authenticate downloads or grant permission to run them.

```sh
P=../szm-replay/bin/python
"$P" -IB docs/engineering/research/trials/environment.py --check
"$P" -B -m docs.engineering.research.trials.revalidate --check
"$P" -B -m docs.engineering.research.trials.discovery.compare
"$P" -B -m docs.engineering.research.trials.run --check
"$P" -B -m docs.engineering.research.trials.run EXP-0241
"$P" -B -m unittest docs.engineering.research.trials.assets.checks docs.engineering.research.trials.thermal.checks
```

Use [solid and mesh volume](trials/geometry/README.md), [fin prediction](trials/thermal/README.md), [asset closure](trials/assets/README.md), [assembly, life and signal controls](trials/mechanics/README.md) and [stress, pipe and through-slot checks](trials/verification/README.md) to choose a trial. Manifold and SciPy have scoped Forge demonstrations. Every source still needs its own use and distribution review.

## Choose a guide

| Work | Evidence and controls |
|---|---|
| CAD, gears, threads and manufacturing | [CAD decisions and overlap diagnostic](guides/design.md), [feature reconstruction, drawings and XR](guides/features.md) |
| Mechanics, physics, mathematics and lifecycle | [Ten reference machines](lab/README.md), [solver comparisons and mesh-count counterexample](guides/numerics.md), [advanced research](guides/advanced.md) |
| Materials and component acquisition | [Graphite observation](guides/materials.md), [supplier inspection](guides/assets.md) |
| AI, training and resource use | [Model evidence](guides/models.md), [compute profiles](guides/compute.md), [licensing](guides/licensing.md) |
| Review and maintenance | [Schema and update procedure](registry/README.md), [recovery commands](https://github.com/Enigmaticzain/szm_forge/blob/801bf36b86515243906c2b69841bfa2b20013f2d/docs/reports/ops-engineering-intelligence/CONTINUE.md) |

The [skill index](INDEX.md#skill-records) links fourteen portable SKILL.md workflows. Read them as Markdown when the host cannot load them. The native replay skill below covers the historical comparisons. Future skills should first close gaps in bearing duty, sketch and assembly constraint diagnosis, mesh quality, material selection, dataset split review, local inference, thermal calibration, drawing inspection and digital twin monitoring. Require a counterexample and owner boundary in each.

[Research manifest](manifest.json) · [Replay skill](../../../.agents/skills/szm-research-replay/SKILL.md) · [Existing source ledger](../REUSE.md)

Each stable ID describes one research reference. The assignment map points into the [canonical plan](../../../agent_plans/README.md). The planner selects technologies. The architecture owner defines shared types and interfaces. Examples here are read-only experiments and carry no project or solver authority.

## Use the metadata

From the repository root with Git and Python 3.12, validate the source or emit JSON with the current commit as `revision`. Export the file outside the research tree. The planner can set `FORGE_RESEARCH_MANIFEST` to the resulting path when using the compatible dispatcher.

```sh
python3 -B docs/engineering/research/catalog.py
python3 -B docs/engineering/research/catalog.py --export > ../szm-research.json
```

The source omits a self-referential commit hash. Use the exported revision and ID together. Keep IDs stable across corrections and issue a new ID for a different method. Each record names its dataset, replay output key, public symbol, source blob, terms, tested dependencies, inputs and outputs. A null unit marks a nonphysical field. The string `1` means dimensionless. Units describe these experiments only.

## Architecture handoff

Reviewed [PR 157 at 0b025df](https://github.com/Enigmaticzain/szm_forge/tree/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture) against its v1 manifest, research requests, geometry and job examples. The manifest maps both requests to research IDs under `architecture_review.responses` and links all four owner IDs to constraints. The prototype and the research library share baseline `d460619d3`. To compare with the reviewed objects, fetch the pinned commit once and run the read-only check.

```sh
git fetch --no-tags origin 0b025df5bba1f5231579585f610ba5debab4b39b
python3 -B docs/engineering/research/catalog.py --architecture
```

Before adoption, compare the latest architecture head with the reviewed revision. A changed manifest or request needs a new comparison. Run the owner's geometry suite on its branch before integration. This research branch does not include that prototype.

- **Material request · EIL-MAT-001.** Cantera links graphite to the NASA thermodynamic database. Its NASA7 heat-capacity fit covers 200–5000 K with a polynomial change at 1000 K. The experiment fixes pressure at 101325 Pa. Its constant-volume density of 2.16 g/cm³ converts to 2160 kg/m³. No measured density range, stiffness or Poisson ratio is supplied. Leave the beam inputs unresolved.
- **STEP request · EIL-STEP-001.** The [MIT terms](https://github.com/mozman/steputils/blob/d1e158121b0f75b6bd5023481f420c696ea3abd7/LICENSE.txt) allow redistribution with copyright and permission notices. Preserve the pyparsing MIT notice and [ANTLR runtime terms](https://github.com/antlr/antlr4/blob/4.13.2/LICENSE.txt), including its disclaimer and endorsement restriction. Review the actual bundle separately. The reader inspects assigned units and geometric entities independently of the writer. It cannot prove solid topology or volume. Keep the sidecar for identity.
- **Frame and revision checks.** The prototype box snapshot expects definition-local mm. The assembly comparison uses world m. Rotate and translate only after explicit conversion. A placement change can leave mass intact while changing world inertia. Require pose evidence for that comparison. The architecture owner decides how to represent these dependencies.

## Reproduce the comparisons

Use a disposable environment outside the checkout. Installation needs binary wheels and a compatible OpenGL runtime for the CAD bindings. The checks run offline. No application server, GPU or dataset download is required.

```sh
python3.12 -m venv ../szm-replay
../szm-replay/bin/python -m pip install --only-binary=:all: -r docs/engineering/research/requirements.txt
../szm-replay/bin/python -B -m docs.engineering.research.replay
../szm-replay/bin/python -B -m pytest -q -p no:cacheprovider docs/engineering/research/checks.py tests/test_simready_manifest.py
```

The optional research tests are explicitly selected to keep their dependencies isolated. The checks compare the installed Python files for rainflow, fatpack, trimesh, Ridge and steputils plus the graphite data file with their pinned Git blobs. The steputils wheel differs only in CRLF line endings in p21.py. The native OCCT comparison checks numerical behavior only. The pins refer to the tested release files, which may differ from the development snapshots in the [technology register](https://github.com/Enigmaticzain/szm_forge/blob/1b3172c70232afc8b42d8c09eb96dd4f125a2ad9/docs/engineering/research/REGISTER.md).

## Results and decisions

| Assignment and research IDs | Reproduced comparison | Engineering implication |
| --- | --- | --- |
| 10.011 · EIL-STEP-001 | Read 100 × 60 × 6 mm and a 4.5 mm cylinder radius from the owned plate. A separate OCCT box gave 100 × 20 × 10 mm. | Reject missing or ambiguous assigned length units even if an unused unit entity exists. Check duplicate IDs before parsing this layout because the library replaces repeated IDs. |
| 13.002 and 30.002 · EIL-MAT-001 | Graphite heat capacity at 300 K was 715.325 J/(kg·K). Central enthalpy differences agreed within 10⁻⁷ relative at 300 and 1500 K. | Guard the fit interval explicitly. This is a consistency check within one data model. |
| 14.003 · EIL-ASSET-001 | Owned bearing replay preserved a 0.1 m translation at 0.01 m per source unit. Making one dependency's transfer permission unknown blocked redistribution. Engineering properties stayed empty. | Preserve supplied SI values. Package integrity alone gives no mass or collision evidence. Supplier qualification stays pending. |
| 19.002 · EIL-MASS-001 and 002 | Two mirrored boxes gave 1.44 kg and a center within 10⁻¹² m of the origin. Solid and mesh tensors match the analytical entries within 10⁻¹² kg·m². | Compare tensors at one origin. Moving a single 0.72 kg box by 0.1 m along X adds 0.0072 kg·m² to each transverse moment about the old origin. |
| 30.007 · EIL-CYCLE-001 and 002 | The finite sequence −50, 50, −50, 50 MPa gives three half cycles of range 100 MPa. Repeating the block gives two whole cycles. An 18 MPa inner range becomes 25 or 18.75 MPa at 8 or 64 classes. | Preserve residuals and split at acquisition gaps. Require an explicit repetition assumption for block closure. |
| 42.003 · EIL-LIFE-001 | Mean absolute errors on six forecasts from two unseen machines were 28.91534744 h for Ridge, 48 h for age alone and 0 h for the constant-rate estimate. | Retain the rate baseline for this synthetic comparison. Reject model promotion. No physical reliability claim. |

**Independent controls.** For each uniform box use mass times the sum of the other two squared sides divided by 12. Rotate the diagonal tensor by +30° about Z, then add the parallel-axis term once. The combined XY entry is −0.00344118446165 kg·m². Two constant stress segments at different levels contribute zero alternating cycles. Joining them would invent an excursion. For wear, freeze A–D before hour 200 and E–F afterward. Fit the scaler and Ridge only on A–D. The synthetic construction makes age times remaining wear divided by observed wear exact. Reject overlapping serials and future training labels.

**Supplier evidence.** The NVIDIA index blob and line 373 matched the pinned URL. [PR 141's prior run](https://github.com/Enigmaticzain/szm_forge/blob/9235474ba9ed46b4ebb498e1280dea40a8982bee/docs/reports/10B.001/progress.md) reports a 572-byte manifest and locked rights. This environment returned HTTP 403 on the dataset metadata and card requests. No supplier asset was downloaded. Verify terms and digest on an eligible host before any payload trial. Never transfer the owned fixture's permissions to the supplier.

The reference environment is Linux x86-64, Python 3.12. The comparisons provide synthetic and analytical evidence only. Production integration, hardware measurements, package redistribution and independent acceptance remain outside this scope.
