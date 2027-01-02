# Engineering Intelligence Library

[Searchable index](INDEX.md) · [Planning interface](planning-interface/README.md) · [Machine lab](lab/README.md) · [Checkpoint](https://github.com/Enigmaticzain/szm_forge/blob/801bf36b86515243906c2b69841bfa2b20013f2d/docs/reports/ops-engineering-intelligence/FINAL_REPORT.md)

## Before implementation

Run from the control checkout with Python 3.12. Lookup reads local files only. A depth-one checkout with no tags works. No server, package install, Git object cache or supplier access is needed.

```sh
python3.12 -B docs/engineering/research/lookup.py 14.001
```

Use a worker ID, `14B.001`, or a core annual case such as `W02-02` (worker `78.002`). The command returns JSON. On Windows with a legacy default encoding, use `python3.12 -X utf8 -B docs/engineering/research/lookup.py 78.002` so that the existing annual planner readers also decode UTF-8. Start with the callers and the failure case. Read the linked brief on current main and check its issued product SHA before using an example. The four batch 14 examples use the [existing fixtures](batch14.json). For Python tests activate the [research environment](#reproduce-the-comparisons) first. For the fit test use a C++20 compiler. Review commands before running them.

| Input | What to check first |
|---|---|
| 14.001 | Follow `standard_part_build` to the bolt and washer builders. Compare U021 and U020. Check the M8 and imperial control, reject 1/4-19 and preserve the family key. |
| 14.002 | Follow `EvaluateSeatPair` to `ClassifySeatFit`. Hand subtraction gives 10–50 µm clearance. Reversing limits must block snap. Size suggestions and bearing envelope data cannot establish fit. |
| 14.003 | The owned test calls `replay_local_package` with one occurrence. It verifies a 0.1 m translation. Deny a dependency and check no payload is read. The real supplier scene remains unverified. |
| 15.001 | Check M8 × 1.25 at two angles and reverse hand. A simplified helical section cannot establish tolerance or preload. |
| 14B.001 | Check all four together. Reconcile both shared paths once. Invalidate derived geometry after pitch edits. Preserve supplier holds independently of geometry success. |

Other worker briefs return the plan's scope, reuse and proof instructions where available. Set 1 keeps its historical review links. Scope may include planned paths. Only batch 14 has the curated caller and test walkthroughs above. For annual cases the current reconstruction index selects the comparator. `adjacent_test` is a regression pointer. An empty source list means use the independent procedure. A scoped comparison may coexist with an earlier rejection. Read the reason before choosing a method.

**When product files change.** The lookup reads metadata from the reviewed reference in `replay.reference`. It compares all 108 experiment inputs with this checkout and lists stale or unavailable controls in `replay.affected`. Affected observations carry no current credit. The references and independent controls remain searchable after edits. Missing callers, mismatched research pins or damaged receipts require investigation. The library checks and experiment replay still require an exact input match.

**No automatic credit.** A source or data ID is a comparison lead. Treat unknown rights as a hold for that action. Confirm code, data, assets, nested dependencies, weights and notices separately. To check already authorized local bytes use `python3.12 -B docs/engineering/research/lookup.py --verify U021 a57bb7a24762d367d66369f280a24c38a64e73dd PATH`. Matching the revision, length, Git blob and SHA-256 grants no permission. A result needs input hashes, installed versions, units, tolerances, expectation, observation, error, rejection and independent replay on the candidate. The recorded environment excludes product qualification.

- Use [technology trials](TECHNOLOGIES.md) for the original #120 selection rationale, licenses, model cards, synthetic controls and alternatives. The [register](REGISTER.md) retains the original line references. Search the consolidated library by name or inspect individual IDs below.
- Run `python3.12 -B docs/engineering/research/lookup.py --queue` for the 645 unresolved decisions with reasons and individual tests. Start with W01-12 and W01-18 for persistent identity and atomic edits, then W03-02 and W03-08 for supplier equivalence and specimen limits. The [historical matrix](planning-interface/coverage.csv) counts 413 partial studies. The current plan keeps 395 partial choices, 12 candidates, 10 holds and 623 gaps. Six gaps have later [advisory comparisons](knowledge/rehearsal/README.md), leaving 617 investigations. None of the 1,040 cases gains implementation, hardware, permission or approval credit here.
- Run `python3.12 -B docs/engineering/research/lookup.py --check` to compare every case and worker with the existing registry. Run `python3.12 -B -m unittest docs.engineering.research.lookup_checks` for negative controls. Research metadata follows the [review procedure](trials/products/README.md) if product inputs change.

## Optional historical checks

Use a trusted Forge remote named `origin` and Git with `--no-lazy-fetch` support. A full-history checkout can omit the first command. A partial clone with full ancestry is also supported. On a clone filtered with `tree:0`, setup may request missing tree metadata while listing historical paths. Keep the promisor remote pointed at the trusted Forge origin. The setup reads tags, verifies their exact IDs before fetching, checks the two older #158 commits and caches data for the existing tools. A conflicting tag must be investigated. Keep the archive unchanged.

```sh
git fetch --no-tags --unshallow origin main:refs/remotes/origin/main   # shallow clones only
python3.12 -B docs/engineering/research/history.py --fetch
```

Repeat offline from the same checkout. A missing pin or blob must stop the historical check. Inspect the indicated input and rerun the setup while connected. Do not substitute HEAD.

```sh
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1 GIT_ALLOW_PROTOCOL=none
R=docs/engineering/research
X=docs/reports/ops-planning-2027/reconstruction
python3.12 -B "$R/history.py"
python3.12 -B "$R/library.py" check --annual --workers
python3.12 -B "$R/catalog.py" --architecture
python3.12 -B -m docs.engineering.research.knowledge check-plan
python3.12 -B -m docs.engineering.research.trials.products.owner
python3.12 -B "$X/index.py" --history --check
python3.12 -B "$X/register.py" --check
python3.12 -B "$X/resolve.py" --check
```

Use a new shell for connected work. These checks inspect data only. #158 contains both the 8b9b891d0 comparison and the 694cb7d66 intake. #234 at 20c50ff75 is a **closed historical candidate**. Its gear fix and duplicate-constraint report are absent from the reviewed main inputs at 71da76675, a975aeca1 and fd7b0af6e. EXP-0231 and EXP-0232 pass on those inputs by reproducing the original counterexamples. See the [recovery report](../../reports/ops-research-lookup/README.md) for changed paths and evidence.

For a fresh numerical replay of the current checkout use `trials.revalidate --check` below. Historical product execution is separate. Review all product code and its dependencies independently first. In a full, clean checkout with all blobs present, the isolated runner requires an explicit `--reviewed-product FULL_SHA` for one inspected [receipt](trials/products/index.json) and its [matching runner](trials/products/README.md#matching-the-runner). Follow [the replay environment setup](#reproduce-the-comparisons) and set `P=../szm-replay/bin/python` from the control root. Run `"$P" -B -m docs.engineering.research.knowledge.reproduce --reviewed-product FULL_SHA` only after that review. It verifies recorded input bytes before extracting and executing that product. The synthetic conflict tree also requires [reconstruction](trials/products/combined.md) on the reviewed inputs. The old continuation guide records history. Its branch instructions have expired.

**Find a case or capability** in the [annual case matrix](planning-interface/coverage.csv) or the [expanded manifest](planning-interface/EXPANDED_RESEARCH_MANIFEST.json). The matrix covers 1,040 case groups and all 10,400 worker IDs. The expanded view has 25 capabilities and 69 direct assignment suggestions. A case with a gap still resolves to the planning pins, owner boundary and a proposed check. Choose an existing engineering comparison, inspect the stated limits and reproduce its negative control. Production model, solver contracts and assignment issuance stay with their owners.

## Archived research and controls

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
python3.12 -B "$R/library.py" check
python3.12 -B "$R/library.py" packet W15-05
python3.12 -B "$R/library.py" --json packet 446.014
python3.12 -B "$R/library.py" --json show SRC-1038 EXP-0201 LIC-1038
python3.12 -B "$R/library.py" --db ../forge-research.sqlite build
python3.12 -B "$R/library.py" --db ../forge-research.sqlite update
python3.12 -B "$R/library.py" --db ../forge-research.sqlite search "involute gear" --kind SRC --domain B
python3.12 -B "$R/library.py" search --license Apache-2.0 --hardware CPU --maturity R2
python3.12 -B "$R/library.py" search --commercial review --kind SRC --capability CAP-0005
python3.12 -B "$R/library.py" search --revision e73874cf17a25447a99b1e7c22a4d5af38560e9c
python3.12 -B "$R/library.py" --json show SRC-0102 LIC-0102 SKL-0001 EXP-0107
python3.12 -B "$R/library.py" packet "Implement parametric spur gear generation and mating validation."
python3.12 -B "$R/library.py" --json packet 19.003
python3.12 -B "$R/lab/run.py" EXP-0108
python3.12 -B "$R/lab/run.py" --check
python3.12 -B -m unittest docs.engineering.research.library_checks docs.engineering.research.lab.checks docs.engineering.research.stage_checks docs.engineering.research.profile_checks docs.engineering.research.trials.early.checks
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
python3.12 -B docs/engineering/research/catalog.py
python3.12 -B docs/engineering/research/catalog.py --export > ../szm-research.json
```

The source omits a self-referential commit hash. Use the exported revision and ID together. Keep IDs stable across corrections and issue a new ID for a different method. Each record names its dataset, replay output key, public symbol, source blob, terms, tested dependencies, inputs and outputs. A null unit marks a nonphysical field. The string `1` means dimensionless. Units describe these experiments only.

## Architecture handoff

Reviewed [PR 157 at 0b025df](https://github.com/Enigmaticzain/szm_forge/tree/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture) against its v1 manifest, research requests, geometry and job examples. The manifest maps both requests to research IDs under `architecture_review.responses` and links all four owner IDs to constraints. The prototype and the research library share baseline `d460619d3`. To compare with the reviewed objects, fetch the pinned commit once and run the read-only check.

```sh
git fetch --no-tags origin 0b025df5bba1f5231579585f610ba5debab4b39b
python3.12 -B docs/engineering/research/catalog.py --architecture
```

Before adoption, compare the latest architecture head with the reviewed revision. A changed manifest or request needs a new comparison. Run the owner's geometry suite on its branch before integration. Compare the current main prototype separately.

- **Material request · EIL-MAT-001.** Cantera links graphite to the NASA thermodynamic database. Its NASA7 heat-capacity fit covers 200–5000 K with a polynomial change at 1000 K. The experiment fixes pressure at 101325 Pa. Its constant-volume density of 2.16 g/cm³ converts to 2160 kg/m³. No measured density range, stiffness or Poisson ratio is supplied. Leave the beam inputs unresolved.
- **STEP request · EIL-STEP-001.** The [MIT terms](https://github.com/mozman/steputils/blob/d1e158121b0f75b6bd5023481f420c696ea3abd7/LICENSE.txt) allow redistribution with copyright and permission notices. Preserve the pyparsing MIT notice and [ANTLR runtime terms](https://github.com/antlr/antlr4/blob/4.13.2/LICENSE.txt), including its disclaimer and endorsement restriction. Review the actual bundle separately. The reader inspects assigned units and geometric entities independently of the writer. It cannot prove solid topology or volume. Keep the sidecar for identity.
- **Frame and revision checks.** The prototype box snapshot expects definition-local mm. The assembly comparison uses world m. Rotate and translate only after explicit conversion. A placement change can leave mass intact while changing world inertia. Require pose evidence for that comparison. The architecture owner decides how to represent these dependencies.

## Reproduce the comparisons

For exact package replay use CPython 3.12.14 on Linux x86-64 in a disposable environment outside the checkout. Installation needs binary wheels and a compatible OpenGL runtime for the CAD bindings. The checks run offline. No application server, GPU or dataset download is required.

```sh
python3.12 -m venv ../szm-replay
P=../szm-replay/bin/python
"$P" -c 'import json; print("\n".join(k+"=="+v["version"] for k,v in json.load(open("docs/engineering/research/trials/environment.json"))["packages"].items()))' > ../szm-replay/pins.txt
"$P" -m pip install --only-binary=:all: -r ../szm-replay/pins.txt
"$P" -IB docs/engineering/research/trials/environment.py --check
export SZM_CAD_DOCUMENT_DIR="$(mktemp -d)" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
. ../szm-replay/bin/activate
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
