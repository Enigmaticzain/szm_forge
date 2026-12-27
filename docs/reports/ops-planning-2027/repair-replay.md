# Independent planning replay of the engineering repairs

See the [27 December replay](OPERATIONS.md) for the follow-up BOM fixes, remaining failures and exact candidate revisions. Preserve this earlier counterexample.

**24 December 2026 UTC · Local evidence for PR 156.** Keep the reservations for 70B–73B conditional. The [repair candidate](https://github.com/Enigmaticzain/szm_forge/tree/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8) improves result rejection, but a new control found that the CAD registry can still mark an inconsistent bill of materials as current. Return this case to the existing PR 160 owner for review before relying on BOM totals.

## What this replay covers

The local PR 160 object `a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8` descends from the [PR 157 baseline](https://github.com/Enigmaticzain/szm_forge/tree/0b025df5bba1f5231579585f610ba5debab4b39b) `0b025df5bba1f5231579585f610ba5debab4b39b`. The [return](https://github.com/Enigmaticzain/szm_forge/blob/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8/docs/reports/ops-core-repairs-2027/return.json) names `933a5466aff6a73547f1519f0ac8f0ae5649301a` as tested. Only reports and the [repair manifest](https://github.com/Enigmaticzain/szm_forge/blob/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8/docs/engineering/core-architecture/repair-manifest.json) changed after product `02370ffb4fc3a880b08400abec9a2974ce17e9a8`. The original architecture manifest is byte-identical at both PR revisions, SHA-256 `ac6a9841b0686fb125b3f447cebfd21ebcee3d26e0b8757662cccf00f8edb176`.

I applied Forge’s Review Changes procedure using Git diffs, source searches and focused controls because the code graph was unavailable. All inputs were synthetic. These observations concern the exported sources only. No live PR state, installed desktop, hardware, real projects, migration activation or independent maintainer approval was checked or issued.

## What the integration owner can reuse

| Reservation | Local evidence | Decision still open |
|---|---|---|
| 70B · `cad_service/part_contract.py` | Supplying the previous definition makes the shape/material revisions advance 1/1 → 1/2 on density change and 2/2 on resize. A skipped revision fails. Without prior history, the density edit still gives 2/1. The V1 codecs reject unsafe integer revisions and malformed densities. | Keep the adjacent projection opt-in. Approve the material snapshot, aliases, unit conversion and original identity map before comparing copies. |
| 71B · `cad_service/result_validity.py` | Null volume publication fails. In the experimental project, moving a 0.72 kg block from the origin by 0.1 m in X changes the Y and Z diagonal inertia terms by 0.0072 kg·m² each, within 10⁻¹² kg·m². Only its bounds and world inertia invalidate. | Resolve the BOM discrepancy below. Compare old and proposed propagation on one approved snapshot. World inertia requires pose even when local mass stays current. |
| 72B · `ai_service/solvers/jobs.py` | The experimental delivery layer invalidated a late 72,000 mm³ result after a resize to 60,000 mm³ and exposed no current value. Cancellation, interrupted jobs and incorrect worker values have separate tests. | Decide authoritative snapshot ownership, worker result retention and restart policy. Recompute unverifiable history. Replay native remesh invalidation (NAT-05) on the combined build. These tests do not validate life prediction or authenticate external workers. |
| 73B · `new ui/src/offline/projectPersistence.ts` | The separate V1 experiment below preserved the edited placement through two fresh provider processes. | Keep cold import gated on native restart (NAT-02), both occurrences and one valid joint. Test unknown required fields, backups, mixed versions, interrupted writes and restoration on approved archive copies before opt-in writes. |

Keep the original pins and compare against whatever product is actually issued. The maintainer must resolve integration order, replay the combined revision and verify recovery. I did not run the C++ suite, full application browser or installer. Native repair claims remain [the author's evidence](https://github.com/Enigmaticzain/szm_forge/blob/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8/docs/reports/ops-core-repairs-2027/README.md). Editable AI targets (CORE-03), large-project cost (PERF-01), calibration, clock quality and telemetry expiry remain open.

## Open finding for 71B

**High risk if downstream clients treat “current” as a verified total.** One 100 × 60 × 6 mm box has exactly 36,000 mm³ of volume. Both revisions accepted a BOM row with that volume and quantity one while the total was 1 mm³. The discrepancy is 35,999 mm³. Both also accepted the correct total. On PR 160, `_checked_value` in [result_validity.py](https://github.com/Enigmaticzain/szm_forge/blob/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8/cad_service/result_validity.py#L487-L498) checks the count and positivity but never compares row volumes with the total. This test supplies the payload directly to the registry. It shows a missing consistency check and does not establish that the normal assembly generator produces the bad payload.

The inconsistent total also read as current without a value digest, simulating a legacy record. For comparison, PR 157 returned current for a null volume. PR 160 refused publication with `volume requires a result object`. Both returned current for 36,000 mm³. Require the repair owner to retest both valid cases, reject the inconsistent total on publication and mark it stale on legacy read. Keep missing density explicitly unknown. Use the assembly report’s summed-volume convention and justify any rounding tolerance for noninteger inputs.

## Reproduce in scratch

Run from the repository root with both commits available locally. The paths below identify the existing environments used here. On another host, supply equivalent paths for the CAD environment and the UI installation matching the lockfile. This replay used Python 3.12.14, CadQuery 2.8.0, trimesh 5.2.2, pytest 9.2.0, Node 24.22.3 and no installation steps.

```bash
set -euo pipefail
rev=a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8
base=0b025df5bba1f5231579585f610ba5debab4b39b
product=02370ffb4fc3a880b08400abec9a2974ce17e9a8
tested=933a5466aff6a73547f1519f0ac8f0ae5649301a
git merge-base --is-ancestor "$base" "$product"
git merge-base --is-ancestor "$product" "$tested"
git merge-base --is-ancestor "$tested" "$rev"
git diff --name-only "$product" "$rev"
manifest=docs/engineering/core-architecture/ARCHITECTURE_MANIFEST.json
git diff --exit-code "$base" "$rev" -- "$manifest"
git show "$rev:$manifest" | sha256sum
run=$(mktemp -d /workspace/scratch/repair160.XXXXXXXX)
printf '%s\n' "$run"
mkdir "$run/home" "$run/tmp" "$run/source"
git archive "$rev" .data ai_service cad_kernel cad_service data docs experimental 'new ui' scripts src tests | tar -x -C "$run/source"
cd "$run/source"
ln -s /workspace/forge-exact .venv-cad
cmp 'new ui/package-lock.json' '/workspace/scratch/arch157/new ui/package-lock.json'
cp -a '/workspace/scratch/arch157/new ui/node_modules' 'new ui/'
env -i PATH="$PATH" HOME="$run/home" TMPDIR="$run/tmp" LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 bash tests/core_engineering/run.sh >"$run/output.log" 2>&1
```

The first export missed `.data/simulated_telemetry_sample.json` and exited 1 at `TwinTest.test_existing_simulated_fixture` with 323 passes. The corrected command above includes the tracked fixture in a fresh export. No changes to the tests or product were required.

**The complete corrected runner exited 0.** The Python stage passed 324 tests and 77 subtests with six Pydantic deprecation warnings. Both TypeScript checks, five Node tests, the original JOB-02 and UI-01 controls, HTTP checks and both demonstrations passed. The optional PyTorch dependency was absent and the service logged a fallback. No learned model is evaluated here.

I also ran the following restart check separately against the first export. It uses private temporary storage and loopback listeners, independent of the telemetry fixture. It exited 0. The overlapping checks count once.

```bash
env -i PATH="$PATH" HOME="$run/home" TMPDIR="$run/tmp" LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv-cad/bin/python -B tests/core_engineering/http_restart.py
```

- **JOB-01.** The 100 × 20 × 10 mm cantilever under a 10 N tip load at 200 GPa gives `I = bh³/12` and `PL³/(3EI) = 10⁻⁵ m`. The restarted service returned 1.0000000000004417 × 10⁻⁵ m, within the larger of 10⁻¹⁵ m absolute and 10⁻⁹ relative. A stale revision yielded HTTP 409. Empty outputs with failed convergence yielded HTTP 500 and `OUTPUT_VALIDATION_FAILED` with no output fields.
- **JOB-02.** The 100 × 20 × 10 mm box gave 20,000 mm³ within 10⁻⁶ mm³. After a null value was written into the temporary record the restarted service required recomputation. It preserved both request IDs and marked only the new record current.

For the additional comparison below, return to the repository root and keep the same `run` variable. The script prints observations and exits 0 on both revisions, including the inconsistent total.

```bash
set -euo pipefail
mkdir "$run/baseline"
git archive 0b025df5bba1f5231579585f610ba5debab4b39b cad_service | tar -x -C "$run/baseline"
for tree in baseline source; do
  echo "$tree"
  cd "$run/$tree"
  /workspace/forge-exact/bin/python -B - <<'PY'
from cad_service.result_validity import ResultRequestRegistry, ResultValidityError, result_is_current
r = ResultRequestRegistry()
box = dict(kind="box", length=100, width=60, height=6)
d = dict(schema_version=3, id="one", revision=1, unit="mm",
         spec=dict(kind="assembly", items=[dict(spec=box)]))
for kind, value in [
    ("volume", None),
    ("volume", {"volume_mm3": 36000}),
    *[("bom", dict(bom=[dict(quantity=1, unit_volume_mm3=36000)],
                   total=dict(count=1, volume_mm3=v, mass_kg=None, mass_complete=False)))
      for v in (36000, 1)]]:
    try:
        saved = r.publish(d, r.begin(d, kind), value)
        legacy = dict(saved)
        legacy.pop("value_sha256", None)
        print(kind, value, "current", result_is_current(d, saved),
              "legacy", result_is_current(d, legacy))
    except ResultValidityError as exc:
        print(kind, value, "refused", exc)
PY
done
```

## Separate V1 edit and two cold reads

Run in `"$run/source"` with the same shell variables. Each iteration starts a new Node process with empty local storage. The mounted React provider read the preceding export each time. All three exited 0 and preserved one definition, two occurrences and the original mass result. The left placement changed from 0 mm to 0.15 m at revision 2. Its sibling stayed at 140 mm and revision 1. This checks the store API directly. The placement is a persistence fixture with no clearance claim.

```bash
for step in move reopen reopen; do
  env -i PATH="$PATH" HOME="$run/home" TMPDIR="$run/tmp" LANG=C.UTF-8 node --input-type=module - "$step" <<'JS'
import assert from 'node:assert/strict'
import {readFileSync, writeFileSync} from 'node:fs'
import {uiRequire, withUI} from './experimental/core_engineering/ui/runtime.mjs'
const {window} = new (uiRequire('jsdom').JSDOM)('<body/>', {url:'http://localhost'})
Object.assign(globalThis, {window, document:window.document, localStorage:window.localStorage})
const {act,renderHook} = uiRequire('@testing-library/react')
const original = JSON.parse(readFileSync('tests/fixtures/005-part-contract.v1.json'))
const move = process.argv[2] === 'move'
const path = '../plate.json'
const input = move ? JSON.stringify({version:1,savedAt:0,partContract:original}) : readFileSync(path,'utf8')
await withUI(async load => {
  const {useProject,ProjectProvider} = await load('/src/store/ProjectContext.tsx')
  const {result,unmount} = renderHook(useProject, {wrapper:ProjectProvider})
  act(() => {result.current.openProjectFile(input)})
  const [left,right] = original.occurrences
  const p = {...left.placement,unit:'m',translation:{x:0.15,y:0,z:0}}
  if (move) act(() => {result.current.updateOccurrenceTransform(left.instanceId,p)})
  const saved = result.current.exportProjectFile()
  const out = JSON.parse(saved).partContract
  assert.deepEqual(out.occurrences,[{...left,revision:2,placement:p},right])
  assert.deepEqual(out.definitions,original.definitions)
  assert.deepEqual(out.results,original.results)
  assert.equal(result.current.bodyParts.length,0)
  writeFileSync(path,saved)
  console.log(process.argv[2], 'one definition, two occurrences, mass result preserved')
  unmount()
})
window.close()
JS
done
```
