// A fresh JS process, provider, storage namespace and module cache. Hydrate
// only the previous process's exported project and interact with the real tree.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { uiRequire, withUI } from '../../../experimental/core_engineering/ui/runtime.mjs';

const { JSDOM } = uiRequire('jsdom');
const { window } = new JSDOM('<body></body>', { url: 'http://localhost' });
const raw = readFileSync(0, 'utf8');
Object.assign(globalThis, { window, document: window.document, localStorage: window.localStorage });
localStorage.setItem('szm_forge_project_v1', raw);
const { createElement } = uiRequire('react');
const { render, fireEvent } = uiRequire('@testing-library/react');
await withUI(async load => {
  const { useProject, ProjectProvider } = await load('/src/store/ProjectContext.tsx');
  const { ProjectHierarchy } = await load('/src/components/ProjectHierarchy.tsx');
  let store;
  function BrowserTree() {
    store = useProject();
    return createElement(ProjectHierarchy, {
      selectedNode: store.selectedOccurrenceId, setSelectedNode: store.selectOccurrence,
    });
  }
  const page = render(createElement(ProjectProvider, null, createElement(BrowserTree)));
  try {
    assert.equal(store.persistStatus.restored, true);
    assert.equal(store.bodyParts.length, 0);
    assert.equal(store.occurrences.length, 2);
    fireEvent.click(page.getByText('Plate right · 2/2'));
    assert.equal(store.selectedOccurrenceId, 'occ-plate-right');
    assert.deepEqual(JSON.parse(store.exportProjectFile()).partContract, JSON.parse(raw).partContract);
    const right = store.inspect({ occurrenceId: store.selectedOccurrenceId });
    assert.equal(right.definitionId, 'def-bolted-plate');
    assert.ok(Math.abs(right.world.min.x - 0.110) < 1e-12 && Math.abs(right.world.max.x - 0.170) < 1e-12);
    assert.deepEqual(store.bomRows.map(row => row.quantity), [2]);
    assert.ok(Math.abs(store.bomRows[0].totalMassKg - 1.13328) < 1e-12);
  } finally {
    page.unmount();
    window.close();
  }
});
