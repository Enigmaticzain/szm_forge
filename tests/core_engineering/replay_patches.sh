#!/usr/bin/env bash
# Integrator rehearsal only. Apply each candidate to a fresh copy, never the checkout.
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$PWD
report=$root/docs/reports/ops-core-architecture-2027
scratch=$(mktemp -d /tmp/forge-integration.XXXXXXXX)
mkdir -p "$scratch/new ui" "$scratch/cad_service" "$scratch/experimental/core_engineering/ui"
cp -R "new ui/src" "new ui/tsconfig.json" "$scratch/new ui/"
cp "new ui/build-identity.ts" "$scratch/new ui/"
ln -s "$root/tests" "$scratch/tests"
ln -s "$root/new ui/tests" "$scratch/new ui/tests"
cp cad_service/result_validity.py "$scratch/cad_service/"
cp experimental/core_engineering/ui/runtime.mjs "$scratch/experimental/core_engineering/ui/"
ln -s "$root/new ui/node_modules" "$scratch/new ui/node_modules"
ln -s "$root/data" "$scratch/data"
cd "$scratch"
git apply "$report/UI-01.patch" "$report/JOB-02.patch"
"new ui/node_modules/.bin/tsc" -p "new ui/tsconfig.json" --noEmit
"$root/.venv-cad/bin/python" -B - <<'PY'
from cad_service.result_validity import ResultRequestRegistry, ResultValidityError, result_is_current
doc = dict(schema_version=3, id="fixture", revision=1, unit="mm", spec={"kind":"box","length":100,"width":20,"height":10})
jobs = ResultRequestRegistry()
record = jobs.publish(doc, jobs.begin(doc, "volume"), {"volume_mm3":20000})
assert result_is_current(doc, record)
assert not result_is_current(doc, record | {"value":None})
try:
    jobs.publish(doc, jobs.begin(doc, "volume"), None)
except ResultValidityError:
    print("JOB-02 rejected null at publish and read")
else:
    raise AssertionError("null accepted")
PY
node --input-type=module <<'JS'
import assert from 'node:assert/strict';
import { withUI, uiRequire } from './experimental/core_engineering/ui/runtime.mjs';
const { JSDOM } = uiRequire('jsdom');
const { window } = new JSDOM('<body></body>', { url: 'http://localhost' });
Object.assign(globalThis, { window, document: window.document, localStorage: window.localStorage });
const { act, renderHook } = uiRequire('@testing-library/react');
await withUI(async load => {
  const { useProject, ProjectProvider } = await load('/src/store/ProjectContext.tsx');
  const { result, unmount } = renderHook(() => useProject(), { wrapper: ProjectProvider });
  const point = x => ({x, y:0, z:0});
  const body = lengthUnit => ({id:lengthUnit, type:'box', name:'A', lengthUnit,
    position:point(0), size:{x:1, y:1, z:1}});
  act(() => { result.current.openProjectFile(JSON.stringify({
    version:1, savedAt:0, bodyParts:[body('m'), body('mm')],
  })); });
  act(() => { result.current.updateOccurrenceTransform('occ-m',
    {unit:'mm',frame:'world',translation:point(150)}); });
  const reopened = JSON.parse(result.current.exportProjectFile());
  assert.deepEqual(reopened.bodyParts.map(row => row.position.x), [.15, 0]);
  assert.deepEqual(reopened.partContract.occurrences.map(row => row.revision), [2, 1]);
  console.log('UI-01 persisted 0.15 m with unchanged sibling');
  unmount();
});
window.close();
JS
