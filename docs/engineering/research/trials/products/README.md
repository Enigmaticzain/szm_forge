# Revalidate a product revision

[Reviewed product index](index.json) · [Selector](../../evidence.py) · [Replay CLI](../revalidate.py) · [Product diagnostics](diagnostics.json)

Use a disposable checkout of the **reviewed** product. Overlay only the research tree, its report directory and the replay skill from the research commit. Keep the candidate's own production code intact. Check the diff, tests and dependency acquisition before running any changed code. A pass here describes a fixture with the recorded inputs. It does not qualify a build or authorize distribution.

See the [combined replay and Codex 3 handoff](combined.md) for the current comparison.

## Matching the runner

Use this research revision with `fd7b0af6e0d18a51817e7f49275c2eb738b3c6b3` for isolated replay. The [updated receipt](v5/fd7b0af6e0d18a51817e7f49275c2eb738b3c6b3.json) adds CAD route imports and the token-based STEP duplicate check. Use research commit `57d4065473184953b2d655250b8b28b34ba8208a` for this product’s earlier runner. Its [first receipt](v4/fd7b0af6e0d18a51817e7f49275c2eb738b3c6b3.json) uses the same product inputs as a975aeca1. Only the sketch selector changed. Dispatch now rejects exception and pattern targets that can replace or remove the adapter bindings. All 108 stable outcomes matched on fresh replay.

For isolated replay of `a975aeca154ea2b882ef85c6f719e2340abcc841` use research revision `b53384860fd3507f3e67728ddcaba0b50ee402d1`. The [v6 receipt](v6/a975aeca154ea2b882ef85c6f719e2340abcc841.json) covers the permission validator, thermal linear solver and related package inputs. It also checks the independent checkpoint tolerance and rejects sketch adapter overrides. The prior research revision for v5 is `534c826eeb84e9de9fbd2006874c8bff211c27e5`.

The [v5 receipt](v5/a975aeca154ea2b882ef85c6f719e2340abcc841.json) includes the ambiguous STEP file, plate, policy and five owned package files. Both EXP-0003 and EXP-0221 require every bearing input. The earlier [v4 receipt](v4/a975aeca154ea2b882ef85c6f719e2340abcc841.json) at research commit `ccd63eb3ea4791e88d54218c11c6f7e49c688e90` missed the package dependency for EXP-0221 and remains historical evidence only. Both the machine reader and the dependency inventory changed. All 108 experiments ran afresh in the pinned environment. None of the stable outcomes changed.

For the earlier `71da76675ea926429ab34105c7ba4279c8820445` receipt the matching research revision is `e496d82018e3183c5b29e2b1a4a36f0edb0bd1c3`. Preserve the old input list as recorded. Older #158 receipts use earlier runners. Treat them as historical data. Never run a historical checkout without independent review of its code, dependencies and product inputs. Use the [historical setup](../../README.md#optional-historical-checks) for read-only comparisons.

## Procedure

Use the [isolated environment](../../README.md#run-the-extended-comparisons). Set P to its absolute Python path. In the combined checkout, set PRODUCT to the full product commit and PRIOR to a key from the index.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
R=docs/engineering/research
export SZM_CAD_DOCUMENT_DIR="$(mktemp -d)"
PRIOR=d460619d3b59452c34334a6e7846a3cb313b80fb
PRODUCT=$(git rev-parse HEAD)
"$P" -IB "$R/trials/environment.py" --check
"$P" -B -m docs.engineering.research.trials.revalidate --status "$PRIOR"
"$P" -B -m docs.engineering.research.trials.revalidate EXP-0251
"$P" -B -m docs.engineering.research.trials.revalidate --capture "$PRODUCT" --changed-from "$PRIOR" > ../candidate-evidence.json
"$P" -B -m docs.engineering.research.trials.revalidate --capture "$PRODUCT" > ../full-evidence.json
```

Status is an offline comparison with **stored** outcomes. Live dependency readiness requires the environment check and replay. The CLI checks each declared product file against the claimed Git object at capture. A wrong pin, unapproved environment or missing required product file prevents a publishable capture. A command failure must never replace accepted evidence.

| State | Meaning and action |
| --- | --- |
| valid | The case definition, declared input hashes and stored assertions agree. Incremental mode may carry this observation with its original timing. |
| outdated | A definition, runner, declared product path or dependency manifest changed, or a case was added. Review the diff and rerun. |
| failed | An assertion, numerical bound, required output or rejection failed. Isolate the difference before revising a comparator. |
| unavailable | Replay could not import a dependency or open a required runtime file. Restore the measured environment and retry. |
| unqualified | No unique reviewed comparator. Do not run a fallback. |
| regressed | A reviewed repair was replaced by a historical defect. Do not carry the result. |
| incompatible | A declared boundary is absent. Find the replacement with its owner and review the contract. Never clear the path to get a pass. |

The dependency map is explicit. Review indirect imports and dynamic dispatch on every change. Use a full capture whenever the closure is uncertain. A match selects a **tested input set**, even when the surrounding checkout contains unrelated changes. It conveys no evidence for those other changes. For an already reviewed product run `python -B -m docs.engineering.research.trials.revalidate --check` for a fresh replay. Make a new, independently justified variant for a real change in behavior. Compare observations, rejections and units with the old case. Review CPU cost and traced allocation separately. Only after review store a new product JSON with its SHA-256 and the decision in the index. Preserve each previous entry, receipt and digest. Version the revised input boundary separately. The index also binds historical v2 and v3 files. The three earlier captures at this directory root remain protected by prior_digest in the index. Keep historical files and their tested Git revisions available.

## Reviewed owner revisions

See [combined evidence](combined.md) for the owner resolution and the refreshed six main observations. The former mesh rejection failure at a32664bf3 was absent on PR 160 at 18867c4ae and PR 234 at 58975eff2. Use the [separate exact environment](#exact-assembly-comparison) only for the supplementary checks.

## Boundaries that moved

- At research commit 8b9b891d0 on repair a65c9ab12 the legacy check stopped at trial runner or boundary drift. The original 42-input table changed at five paths. The CAD entry point affects EXP-0201, 0202, 0232 and 0243. The part contract affects 0203. Jobs and its tests affect 0211 and 0212. Telemetry affects 0236. Including the pilot and machine boundaries brings in 0004, 0006, 0116 and 0117. All 50 historical numerical results reproduced. The expanded inventory marked 23 of 100 cases outdated, including new lineage controls.
- On 0b1521e7 the old machine check stopped earlier at the changed mechanics solver. Of the 50 old expectations 48 held. The prior gear check required measurable interference and the prior sketch check expected zero reported duplicates. Both are retained at the baseline. The review below explains the two revision-specific changes. Across 100 cases the incremental path reran 82, carried 18 and agreed with a full independent replay on every actual value.
- EXP-0231 originally found 15.977104 mm² peak overlap. Fixing only the wheel center left 0.016138 mm². The repair rotates around each shaft and changes root transitions. [Sampled sections](mesh.py) for 20/60 at 80 mm centers and 20/59 at 79 mm showed zero projected intersection. Reintroducing the displaced center exceeded 10 mm². Keep clearance unverified. Require continuous phase bounds, physical tolerances and undercut screening.
- EXP-0232 now reports one redundant distance. Adding a 12 mm distance to two 10 mm constraints still gives a maximum residual of 4/3 mm. The HTTP response can be successful for an unsolved system. Require a successful solve with acceptable residuals and retain the prior coordinates on failure.
- EXP-0241 uses a 120 N/m load over 1 m. Equilibrium and tip displacement pass even when one element misses the root stress by 1/6. The repair reports a separate accuracy gate, rejecting the coarse field and accepting 16 elements at 0.0651% error. Keep the 0.1% budget distinct from the equilibrium result.
- EXP-0201 gives a 0.612907 mm³ service excess over independent STEP volume. Label the approximation, revision, segment count and convergence. EXP-0262 preserves the unverified density flag. Keep alloy condition, operating temperature and provenance attached to downstream mass claims.

## Independent product diagnostics

Run the [temporary spool and box probe](compare.py) with `base` on the baseline or `repair` on a reviewed repair. Compile the [telemetry probe](telemetry.cpp) from the same checkout.

```sh
"$P" -B -m docs.engineering.research.trials.products.compare repair
g++ -std=c++20 -pthread -Isrc -I'codes/code 7/src/3rdParty/json/single_include' "$R/trials/products/telemetry.cpp" src/DigitalTwin/SensorTelemetry.cpp -o "$SZM_CAD_DOCUMENT_DIR/clock"
"$SZM_CAD_DOCUMENT_DIR/clock"
PYTHONPATH=ai_service "$P" -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_jobs.py ai_service/tests/test_plan04_integrity.py ai_service/tests/test_plan04_solvers.py
```

Changing a persisted 10 N result to 12 N survived the baseline reader. The first two repairs refused it without overwriting the file. Equivalent millimetre and metre boxes gave 20,000 mm³ and 0.156 kg. Telemetry prints the latest temperature after a late arrival, latest at a tied time, earliest returned timestamp and row count. Repair changed `310 321 12 4` to `320 321 7 3` and rejected the nonfinite observation.

**Earlier solver failure at 0b1521e7.** The last command on that revision gave 43 passes and 34 failures. The integrity file alone gave eight passes and the same 34 failures. Nineteen modified outputs and thirteen missing or inconsistent evidence checks failed to raise. In the compound test the mesh-count contradiction was refused, then a negative absolute temperature survived. A valid digest did not exclude physically inconsistent data. For example a 1000 N/m spring at 0.02 m accepted an injected 8000 N instead of requiring 20 N. Validate conservation, units, field scope and constitutive relations on both publication and restore. The research probes and these owner tests cover different failure modes. Rerun the original owner tests before any acceptance.

## Main after the rights and catalogue changes

Testing [87d74bdfa](https://github.com/Enigmaticzain/szm_forge/commit/87d74bdfa2f33cd3582ba32a1b3a93b7569efb97) with research 150812dfa found 23 stale cases. The permission and SimReady modules changed alongside standard parts, document storage and the CAD service. The full replay passed 98 fixtures. EXP-0221 supplied structured attribution to a field now requiring text and omitted the evidence path. EXP-0266 supplied two synthetic grant fields without identifying the synthetic source. The evaluator correctly withheld permission. The [failure inventory](diagnostics.json) records both outcomes.

The revised owned-package comparison serializes the original attribution, carries its license and cites the actual fixture policy. It still grants no registry rights. Synthetic series now carry explicit ownership, content digest and a named fixture. The new controls verify that missing attribution or grants without identity cannot authorize use on the new boundary. Decisions remain unknown for the owned transfer and 100 of 300 synthetic rows remain excluded.

The second capture also tracks the solver package initializer, registry and new CAD family module when present. This increases conservative invalidation. The solver change exposes external engine capabilities. No external engine was invoked. The expanded check reran 81 cases and carried 19 from the reviewed baseline. Every numerical observation matched the full main replay. A separate run of the four main suites for the asset manifest, permissions, part source rights and catalogue passed 381 tests.

This main commit does not contain the reviewed PR 160 corrections. The baseline gear overlap and unreported duplicate still reproduce there. Test the actual combined code again after integration.

## Assembly reference update on main

[5cc2c222d](https://github.com/Enigmaticzain/szm_forge/commit/5cc2c222dbda18180f8c05571dd58a9a0303f378) changed two tracked inputs relative to 87d74bdfa. The edit to documents.py describes storage policy. The [CAD response](https://github.com/Enigmaticzain/szm_forge/blob/5cc2c222dbda18180f8c05571dd58a9a0303f378/cad_service/main.py#L3085) computes a mate report after reading an assembly. Both full and incremental runs of research 5df0758ee initially failed EXP-0273 on strict response equality. No authored field changed.

The revised [transaction test](../lineage/run.py) requires an exact match against the reopened record plus the one specified computed view. For this assembly there are no rules, so its counts must be zero and it must make no verification claim. Writing the report to storage is a separate error. [Mutation tests](../lineage/checks.py) reject omitted and unexpected fields, type changes, altered verification status and stale revisions. Prior captures remain retrievable at the immutable research commit and digest in each previous_capture entry. All five full captures reproduced the previous numerical observations. Incremental replay against 87d74bdfa retained 89 cases and reran 11 with identical results.

Run the following in the reviewed 5cc2c222d overlay.

```sh
python -B -m unittest docs.engineering.research.trials.lineage.checks
python -B -m pytest -q -p no:cacheprovider -rs tests/test_mate_reference_preservation.py
```

The four research mutations passed. Seven product checks passed and four exact plate checks needed the unavailable service kernel. In the [tube wall case](https://github.com/Enigmaticzain/szm_forge/blob/5cc2c222dbda18180f8c05571dd58a9a0303f378/tests/test_mate_reference_preservation.py#L254), a wall identifier alone leaves two candidates and no selected evidence. Adding the 9 mm diameter selects the inner wall. Use this refusal behavior when planning W11-13. Keep that case open until deleting a shaft shoulder, previewing a 2 mm substitution and obtaining explicit confirmation have all been demonstrated. W01-12 still requires identity across suppression and restoration.

## Solver and measurement repair at a32664bf3

[This PR 160 revision](https://github.com/Enigmaticzain/szm_forge/commit/a32664bf323eac3d0cce969742111b00a366c751) adds [publication and read checks](https://github.com/Enigmaticzain/szm_forge/blob/a32664bf323eac3d0cce969742111b00a366c751/ai_service/solvers/integrity.py) and independent measurement checks. The selector includes the new solver imports, CAD measurement validator and BOM validator when present. Relative to 0b1521e7, 12 product paths changed the inputs of 76 experiments. The [diagnostics](diagnostics.json) list those paths and cases. The other 24 observations were reusable. All 100 matched a fresh capture, including the two earlier gear and sketch changes. The index preserves the preceding five digests under archived_captures at research revision 80afc17e8.

The first full run failed EXP-0279. The [document reader](https://github.com/Enigmaticzain/szm_forge/blob/a32664bf323eac3d0cce969742111b00a366c751/cad_service/documents.py) now checks authored units before reconstructing the legacy schema. It refused inches earlier. The [migration control](../lineage/run.py) accepts only the two reviewed messages for this inch record, requires DocumentError and checks the original bytes. The 10 mm plate still projects to 0.01 m with revision 7 across a second process. The [mutation test](../lineage/checks.py) rejects a successful read, wrong reason, wrong unit, wrong kernel unit and destructive write.

Run the independent diagnostics above again in this overlay. For comparison, export the reviewed integrity test from the earlier product to a temporary directory. Its 42 cases passed, including all 34 former failures. All 99 current jobs, integrity and solver tests passed. These selections overlap. The persisted force, box and telemetry probes reproduced the earlier repair results.

```sh
scratch=$(mktemp -d)
git show 0b1521e7ce6740aeac45c9090207a5701f830957:ai_service/tests/test_plan04_integrity.py > "$scratch/test_original_integrity.py"
PYTHONPATH=ai_service "$P" -B -m pytest -q -p no:cacheprovider "$scratch/test_original_integrity.py"
"$P" -B -m pytest -q -p no:cacheprovider -rs tests/test_measurement_integrity.py tests/test_gear_sketch_integrity.py tests/test_bom_integrity.py tests/test_part_contract.py tests/test_result_validity.py tests/test_cad_service_contract.py
"$P" -B -m docs.engineering.research.trials.products.assembly
```

**Historical CAD failure at a32664bf3.** The product selection had 127 passes, one failure and one skip for missing service OpenCascade. On the mesh fallback, [the owner test](https://github.com/Enigmaticzain/szm_forge/blob/a32664bf323eac3d0cce969742111b00a366c751/tests/test_measurement_integrity.py#L146) expects HTTP 422. The separate [probe](assembly.py) exits 1 while the service returns 200. It measures two 100 × 60 × 6 mm plates at x = ±60 mm with density 7,500 kg/m³. Substituting a local center of 1,100 mm, volume of 1 mm³ or mass of 80 kg independently produced the same full JSON as the clean request. Each substitution reached the cached producer once. The [aggregator](https://github.com/Enigmaticzain/szm_forge/blob/a32664bf323eac3d0cce969742111b00a366c751/cad_service/assembly_report.py#L82) uses full-precision mesh properties here. The result retained the correct 72,000 mm³, 0.54 kg and origin center.

The CAD owner should enforce consistency before caching a producer report, allow for documented mesh rounding and keep aggregation at full precision. Rerun each injection separately against mesh and exact representations, including the clean control. The unchanged mesh result provides no evidence about the exact branch. The research suite leaves the failing owner assertion intact.

## Exact assembly comparison

A separate local environment added 26 preinstalled distributions to the 46-package [replay snapshot](../environment.json). The [additional package records](cadquery27.json) identify 3,452 files checked against installed manifests. The combined check matched 11,148 files under Python 3.12. Package manifests document what ran. They cannot establish supplier authenticity or redistribution rights. Keep the original replay environment unchanged. The product requirements specify CadQuery 2.8.0 and OCP 7.9.3.1.1. This comparison used CadQuery 2.7.0 and OCP 7.8.1.1.post1.

Use an independently reviewed, isolated environment X for the comparison. Compare installed records before importing any test packages. Stop on a mismatch. Preserve new results separately for different package versions.

```sh
set -eu
R=docs/engineering/research
scratch=$(mktemp -d)
export SZM_CAD_DOCUMENT_DIR="$scratch/store" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
"$X" -IB "$R/trials/environment.py" > "$scratch/observed.json"
python3.12 -IB - "$R/trials" "$scratch/observed.json" <<'PY'
import json, sys
from pathlib import Path
root, observed = map(Path, sys.argv[1:])
expected = json.loads((root / "environment.json").read_text())
extra = json.loads((root / "products/cadquery27.json").read_text())
if expected["packages"].keys() & extra.keys():
    raise SystemExit("supplement overwrites a replay package")
expected["packages"].update(extra)
if expected != json.loads(observed.read_text()):
    raise SystemExit("unreviewed comparison environment")
PY
# In the a32664bf3 overlay
"$X" -B -m docs.engineering.research.trials.products.assembly --backend exact
"$X" -B -m pytest -q -p no:cacheprovider -rs tests/test_measurement_integrity.py tests/test_gear_sketch_integrity.py tests/test_bom_integrity.py tests/test_part_contract.py tests/test_result_validity.py tests/test_cad_service_contract.py
# In the 5cc2c222d overlay
"$X" -B -m pytest -q -p no:cacheprovider -rs tests/test_mate_reference_preservation.py
```

| Observation on a32664bf3 | Mesh | Exact B-Rep |
| --- | --- | --- |
| 1,100 mm center | 200, clean response | 422, centroid outside solid bounds |
| 1 mm³ volume | 200, clean response | 422, inconsistent box volume |
| 80 kg mass | 200, clean response | 422, inconsistent mass |
| Selected CAD tests | 127 passed, 1 failed, 1 skipped | 129 passed |

The two clean reports agree on volume, mass and center. For each cuboid of mass m, the moment about x is m(y² + z²)/12. Apply cyclic permutations and add m(0.06 m)² to each plate's y and z moments for the parallel-axis shift. The system diagonal was 0.00016362, 0.00239562 and 0.002556 kg·m² with zero cross terms. The [probe](assembly.py) checks all nine terms to 10⁻¹² kg·m² and requires the requested representation. All 11 main mate reference checks also passed under CadQuery 2.7, including the four previously unavailable cases. The two environments exercise overlapping tests. This comparison adds no new registered experiments.
