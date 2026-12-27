#!/usr/bin/env bash
# The two repairs now live in production. Replay both original acceptance
# cases against the checked-out files without applying the historical hunks.
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$PWD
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
