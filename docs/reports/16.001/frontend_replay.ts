import assert from 'node:assert/strict';
import {
  assemblyPreviewOccurrences,
  authoredThreadDisplay,
  hasThreadDefinition,
  withThreadDisplay,
} from '../../../webui/src/components/CadWorkbench.tsx';

const rod = {
  kind: 'fastener', part: 'threaded_rod', size: 'M8', length: 10, display: 'helical',
};
const original = {
  kind: 'assembly',
  items: [
    {
      id: 'bolt-a', label: 'M8 rod', spec: rod,
      x: 10, y: -20, z: 3, rx: 15, ry: -25, rz: 35,
      pattern: { mode: 'linear', count: 50, dx: 12, dy: 1, dz: 0.5 },
    },
    {
      id: 'bolt-b', label: 'M8 rod', spec: rod, x: 1000, y: 200, z: -5,
      rx: -10, ry: 20, rz: -30,
      pattern: { mode: 'polar', count: 50, radius: 75, start_deg: 15 },
    },
  ],
};

const simplified = withThreadDisplay(original, 'simplified');
const detailed = withThreadDisplay(original, 'helical');
assert.equal(original.items[0].spec.display, 'helical', 'authored spec was mutated');
assert.equal(simplified.items[0].spec.display, 'simplified');
assert.equal(simplified.items[1].spec.display, 'simplified');
assert.equal(authoredThreadDisplay(simplified), 'simplified');
assert.equal(hasThreadDefinition(original), true);
assert.equal(withThreadDisplay(simplified, 'helical').items[0].spec.display, 'helical');

const washer = { kind: 'fastener', part: 'washer', display: 'helical' };
const unthreadedBolt = {
  kind: 'fastener', part: 'hex_bolt', thread: 'none', display: 'helical',
};
assert.equal(hasThreadDefinition(washer), false);
assert.equal(hasThreadDefinition(unthreadedBolt), false);
assert.equal(authoredThreadDisplay(washer), null);
assert.equal(withThreadDisplay(washer, 'simplified').display, 'helical');
assert.equal(withThreadDisplay(unthreadedBolt, 'simplified').display, 'helical');

const detailedOccurrences = assemblyPreviewOccurrences(detailed)!;
const simplifiedOccurrences = assemblyPreviewOccurrences(simplified)!;
assert.equal(detailedOccurrences.length, 100);
assert.equal(simplifiedOccurrences.length, 100);
assert.deepEqual(
  detailedOccurrences.map(occurrence => occurrence.id),
  simplifiedOccurrences.map(occurrence => occurrence.id),
);
assert.deepEqual(
  detailedOccurrences.map(occurrence => occurrence.matrix.elements),
  simplifiedOccurrences.map(occurrence => occurrence.matrix.elements),
);
assert.equal(new Set(detailedOccurrences.map(occurrence => occurrence.id)).size, 100);

// ItemPattern's service defaults are polar/count=2 when fields are omitted.
const defaults = assemblyPreviewOccurrences({
  kind: 'assembly',
  items: [{ label: 'unnamed', spec: rod, pattern: {} }],
})!;
assert.equal(defaults.length, 2);
assert.deepEqual(defaults.map(occurrence => occurrence.id), ['occurrence-0', 'occurrence-1']);

const mixed = withThreadDisplay({
  kind: 'assembly',
  items: [
    { id: 'a', spec: { ...rod, display: 'simplified' } },
    { id: 'b', spec: rod },
  ],
}, 'helical');
assert.deepEqual(mixed.items.map((item: any) => item.spec.display), ['helical', 'helical']);

console.log(JSON.stringify({
  occurrences: detailedOccurrences.length,
  uniqueIds: new Set(detailedOccurrences.map(occurrence => occurrence.id)).size,
  idsAndTransformsPreserved: true,
  authoredDisplayUnchanged: true,
  backendPatternDefaults: true,
  fallbackIdsMatchService: true,
  mixedDisplayNormalized: true,
  detailedExportSpec: true,
  nonThreadedDisplayIgnored: true,
}));
