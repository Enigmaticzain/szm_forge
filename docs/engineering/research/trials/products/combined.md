# Combined comparison for Codex 3

## Decision

At research revision d5606278c the combined tree passed 99 controls. EXP-0231 raised "scalar-only center check missed interference". Its whole-file selector missed the repaired placement after main added 807 unrelated lines. The repaired profile now reproduces all four zero overlap metrics on this tree. The negative check displaces the driven center and requires peak intersection above 10 mm². The unmodified historical fixture still measures 15.9771 mm². A sampled sweep does not prove continuous clearance, tolerances or tooth strength.

[Profile rules](profiles.json) pair a reachable function group with a reviewed surrounding module and companion inputs. The nine gear functions include the involute, polygon cleanup, extrusion, bore, keyway and metadata helpers. The [reader](../../profiles.py) parses source without importing it. It follows referenced functions, binds their order in the module and retains initialization, imports, classes and other statements. It can ignore an unreferenced plain function without annotations or computed defaults and a simple unused literal assignment. All other changed contexts need review. The two catalogue contexts have separate reviewed signatures for each gear implementation. Sketch selection also binds the solver, errors, sketch model and HTTP adapter.

This is a conservative dispatch check for reviewed Python code, not a safety assessment of new code. Inspect changes before running. Each receipt still hashes the **entire** relevant files, selector, test definition, runners and package records. A recognized profile can select an experiment without authorizing reuse of an earlier result. Absent, ambiguous or unrecognized signatures cannot select a historical fallback. An incremental replay from a repair to a recognized historical fault reports regressed. Run the historical baseline explicitly for counterexample work. No result participates in dispatch. The index binds the original, v2 and v3 records where available and a v4 full capture per reviewed input set. New product evidence requires a separate review.

## Historical runner

The combined and owner comparisons below use research commit `e496d82018e3183c5b29e2b1a4a36f0edb0bd1c3`. All 26 recorded research input digests match that tree for the synthetic combination, PR 160 and both PR 234 inputs. The current runner uses a different input list. Preserve the recorded v4 observations. For read-only intake use the [historical checks](../../README.md#optional-historical-checks). Only use the following numerical procedures after independent review of the historical runner, product and dependencies in a full clone. Set P and X to absolute interpreter paths. Start each procedure in a new shell.

## Reconstruct the original conflict

Main ff73ca64526cb29b796ae9584efe8f7393f80638 plus PR 160 at a32664bf323eac3d0cce969742111b00a366c751 includes PR 157 at 0b025df5bba1f5231579585f610ba5debab4b39b by ancestry. [Reconstruction](combine.py) uses a private Git index and writes only unreferenced objects. It verifies four conflict regions in cad_service/main.py before preserving the plate imports, mate diagnostics, validation and revision checks. It refuses a different conflict or resulting tree. This research fixture is neither a branch nor an owner-approved conflict resolution.

From a reviewed research checkout with those objects and history available, set P to the isolated replay interpreter. Use a fresh scratch directory. Git tree 691965f599d3b6839b78db01a04bebcb4a583ca1 is the product key for this fixture only. Never fetch it as a published commit.

```sh
set -eu
R=docs/engineering/research
research=e496d82018e3183c5b29e2b1a4a36f0edb0bd1c3
tree=$(python3.12 -B "$R/trials/products/combine.py")
scratch=$(mktemp -d)
mkdir "$scratch/product"
git archive "$tree" agent_plans ai_service cad_kernel cad_service data docs/architecture 'new ui/src' src tests training | tar -xf - -C "$scratch/product"
mkdir -p "$scratch/product/docs/engineering"
git archive "$research" "$R" > "$scratch/research.tar"
tar -xf "$scratch/research.tar" -C "$scratch/product"
export GIT_DIR="$(git rev-parse --absolute-git-dir)" GIT_WORK_TREE="$scratch/product"
export SZM_CAD_DOCUMENT_DIR="$scratch/documents" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd "$scratch/product"
"$P" -IB "$R/trials/environment.py" --check
"$P" -B -m docs.engineering.research.trials.revalidate --check
"$P" -B -m docs.engineering.research.trials.revalidate --capture "$tree" --changed-from a32664bf323eac3d0cce969742111b00a366c751 > "$scratch/selective.json"
```

[Diagnostics](diagnostics.json) identify each changed path and case. In the 100-case v3 comparison, all 81 reruns plus 19 carried observations agreed with the independent 100-case capture. On current main, the six reruns were EXP-0201, EXP-0202, EXP-0232, EXP-0243, EXP-0273 and EXP-0277. The request guard and CORS update left all observations unchanged. The other 94 results were also confirmed by full replay.

## Owner resolution and independent handoff

[PR 234](https://github.com/Enigmaticzain/szm_forge/pull/234) at [58975eff2](v4/58975eff27ca11dc01a7a463d7f63740a73b70bb.json) stages PR 157 on [main](v4/ff73ca64526cb29b796ae9584efe8f7393f80638.json), reconciles the four conflicts, then carries the mesh correction through 028f6e9a5. [PR 160](https://github.com/Enigmaticzain/szm_forge/pull/160) at [18867c4ae](v4/18867c4aeb29e6c5cf91f1c3c017e1b2154c5723.json) contains that repair. The public integration revision is the authority for this comparison. Its ordering of mate resolution and validation differs from the local conflict fixture.

All 108 results in each fresh v4 comparison agreed with the corresponding incremental replay after excluding time and traced allocations. All 100 original observations and refusals were preserved across v3 and v4 on the eight shared products.

| Product | Compared with | Rerun | Carried | Full | Sum of case times |
| --- | --- | ---: | ---: | ---: | ---: |
| ff73ca645 | 5cc2c222d | 6 | 102 | 108 | 7.555 s |
| 691965f59 local tree | a32664bf3 | 89 | 19 | 108 | 7.779 s |
| 18867c4ae | a32664bf3 | 19 | 89 | 108 | 7.534 s |
| 58975eff2 | 691965f59 tree | 19 | 89 | 108 | 7.952 s |

Time sums come from concurrent host runs. The highest per-case traced Python peak at 58975eff2 was 21,014,152 bytes. Native allocations and device costs are outside that measure. The two 19-case reruns reflect assembly_report.py, main.py and measurement_validation.py. Each product's stored receipt is a full run with an empty carry list.

With the [reviewed interpreters](README.md#exact-assembly-comparison), run these checks on each owner revision in a separate disposable product checkout after overlaying the research scope. Use the product pin itself for a new capture. From the root of each reviewed owner checkout, first verify that the research directory is absent and materialize only the matching historical research files from a full control clone. Set CONTROL to its absolute path.

```sh
set -eu
research=e496d82018e3183c5b29e2b1a4a36f0edb0bd1c3
test ! -e docs/engineering/research
saved=$(mktemp -d)
git -C "$CONTROL" archive "$research" docs/engineering/research > "$saved/research.tar"
tar -xf "$saved/research.tar"
```

```sh
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export SZM_CAD_DOCUMENT_DIR="$(mktemp -d)"
"$P" -IB docs/engineering/research/trials/environment.py --check
"$P" -B -m docs.engineering.research.trials.revalidate --check
"$P" -B -m docs.engineering.research.trials.products.assembly --backend mesh
"$X" -B -m docs.engineering.research.trials.products.assembly --backend exact
for interpreter in "$P" "$X"; do
  "$interpreter" -B -m pytest -q -p no:cacheprovider -rs tests/test_measurement_integrity.py tests/test_gear_sketch_integrity.py tests/test_bom_integrity.py tests/test_part_contract.py tests/test_result_validity.py tests/test_cad_service_contract.py || exit 1
done
```

| Owner suite | Mesh runtime | CadQuery 2.7 comparison |
| --- | --- | --- |
| PR 160 at 18867c4ae | 152 passed, 1 exact-only skip | 153 passed |
| PR 234 at 58975eff2 | 157 passed, 4 exact-only skips | 161 passed |

All four probes measured 0.54 kg and 72,000 mm³ at the origin with the same inertia tensor. Each independently injected centroid, volume and mass contradiction returned HTTP 422. The older mesh response at a32664bf3 was HTTP 200. The separate exact comparison uses CadQuery 2.7.0 with OCP 7.8.1.1.post1.

**Codex 3** can now use the PR 234 receipt as the comparison point. Please verify the final owner pin, repeat with product CadQuery 2.8.0 and OCP 7.9.3.1.1, and return the pin, environments, status of all cases, gear negative control and both assembly probe outputs. Preserve any discrepancy and recheck all changed paths before adoption. Owner and independent acceptance remain pending.

## Final public owner replay at 20c50ff75

[Public owner handoff](https://github.com/Enigmaticzain/szm_forge/tree/20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98/docs/reports/ops-core-integration-2027) · [Full research capture](v4/20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98.json) · [Read-only cross-check](owner.py)

This revision supersedes 58975eff2 for combined review. Codex 3 bound contact results to the requested document, revision and resolved mate exclusions, and moved the final revision check past validation. The changed research inputs were main.py and measurement_validation.py. Rerunning 19 affected observations and retaining 89 reproduced the independent 108-case run. All original controls passed, including four zero overlap metrics and the displaced-center negative. The full run summed to 6.627 s with a highest per-case Python allocation peak of 21,036,442 bytes.

From the research checkout fetch the immutable owner commit and compare Git records without running the owner's scripts. The comparison verifies the published manifest, replay and return file digests. It matches the 112 source blobs including the documented UI test lifecycle adjustment at the owner's replay, tested and published revisions. It verifies the current product files, the 83 owner input hashes and all 100 original observations. The research closure also tracks cad_service/input_guard.py, both CAD package initializers and cad_kernel/errors.py. A failed comparison requires review. No patch, provider code or repair runner is applied by this command.

```sh
python3.12 -B docs/engineering/research/history.py --fetch
python3.12 -B -m docs.engineering.research.trials.products.owner
```

With the owner product overlay repeat the commands above using 58975eff2 as prior. Include the following eight test files in both environments.

```sh
for interpreter in "$P" "$X"; do
  "$interpreter" -B -m pytest -q -p no:cacheprovider -rs tests/test_measurement_integrity.py tests/test_gear_sketch_integrity.py tests/test_bom_integrity.py tests/test_part_contract.py tests/test_result_validity.py tests/test_cad_service_contract.py tests/test_assembly_integration_integrity.py tests/test_mate_reference_preservation.py || exit 1
done
```

This gave 170 passes and eight exact-only skips on mesh, then 178 passes on CadQuery 2.7. Both assembly probes independently refused all three contradictions. The owner separately reports a broader CadQuery 2.8 run. That evidence belongs to the owner. The research comparison did not run 2.8. Repeat on the revision actually adopted and retain changed observations. No integration or qualification follows from this evidence alone.
