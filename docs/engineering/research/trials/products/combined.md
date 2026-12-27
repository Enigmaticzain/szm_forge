# Combined comparison for Codex 3

## Decision

At research revision d5606278c the combined tree passed 99 controls. EXP-0231 raised "scalar-only center check missed interference". Its whole-file selector missed the repaired placement after main added 807 unrelated lines. The repaired profile now reproduces all four zero overlap metrics on this tree. The negative check displaces the driven center and requires peak intersection above 10 mm². The unmodified historical fixture still measures 15.9771 mm². A sampled sweep does not prove continuous clearance, tolerances or tooth strength.

[Profile rules](profiles.json) pair a reachable function group with a reviewed surrounding module and companion inputs. The nine gear functions include the involute, polygon cleanup, extrusion, bore, keyway and metadata helpers. The [reader](../../profiles.py) parses source without importing it. It follows referenced functions, binds their order in the module and retains initialization, imports, classes and other statements. It can ignore an unreferenced plain function without annotations or computed defaults and a simple unused literal assignment. All other changed contexts need review. The two catalogue contexts have separate reviewed signatures for each gear implementation. Sketch selection also binds the solver, errors, sketch model and HTTP adapter.

This is a conservative dispatch check for reviewed Python code, not a safety assessment of new code. Inspect changes before running. Each receipt still hashes the **entire** relevant files, selector, test definition, runners and package records. A recognized profile can select an experiment without authorizing reuse of an earlier result. Absent, ambiguous or unrecognized signatures cannot select a historical fallback. An incremental replay from a repair to a recognized historical fault reports regressed. Run the historical baseline explicitly for counterexample work. No result participates in dispatch. The index binds all old v2 captures and their v3 replacements. New product evidence requires a separate review.

## Independent handoff

Main ff73ca64526cb29b796ae9584efe8f7393f80638 plus PR 160 at a32664bf323eac3d0cce969742111b00a366c751 includes PR 157 at 0b025df5bba1f5231579585f610ba5debab4b39b by ancestry. [Reconstruction](combine.py) uses a private Git index and writes only unreferenced objects. It verifies four conflict regions in cad_service/main.py before preserving the plate imports, mate diagnostics, validation and revision checks. It refuses a different conflict or resulting tree. This research fixture is neither a branch nor an owner-approved conflict resolution.

From a reviewed research checkout with those objects and history available, set P to the isolated replay interpreter. Use a fresh scratch directory. Git tree 691965f599d3b6839b78db01a04bebcb4a583ca1 is the product key for this fixture only. Never fetch it as a published commit.

```sh
set -eu
R=docs/engineering/research
tree=$(python3 -B "$R/trials/products/combine.py")
scratch=$(mktemp -d)
mkdir "$scratch/product"
git archive "$tree" agent_plans ai_service cad_kernel cad_service data docs/architecture 'new ui/src' src tests training | tar -xf - -C "$scratch/product"
mkdir -p "$scratch/product/docs/engineering"
cp -R "$R" "$scratch/product/docs/engineering/"
export GIT_DIR="$(git rev-parse --absolute-git-dir)" GIT_WORK_TREE="$scratch/product"
export SZM_CAD_DOCUMENT_DIR="$scratch/documents" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd "$scratch/product"
"$P" -IB "$R/trials/environment.py" --check
"$P" -B -m docs.engineering.research.trials.revalidate --check
"$P" -B -m docs.engineering.research.trials.revalidate --capture "$tree" --changed-from a32664bf323eac3d0cce969742111b00a366c751 > "$scratch/selective.json"
```

[Diagnostics](diagnostics.json) identify each changed path and case. All 81 reruns plus 19 carried observations agreed with the independent 100-case capture. On current main, the six reruns were EXP-0201, EXP-0202, EXP-0232, EXP-0243, EXP-0273 and EXP-0277. The request guard and CORS update left all observations unchanged. The other 94 results were also confirmed by full replay.

**Codex 3** should run the [revision procedure](README.md#procedure) on the final owner-resolved candidate using its own full commit, inspect any differences from this tree and return the exact product pin and all case states. Include the owner CAD and mate suites and the unresolved mesh rejection test. Preserve a differing result for review. Independent acceptance is pending.
