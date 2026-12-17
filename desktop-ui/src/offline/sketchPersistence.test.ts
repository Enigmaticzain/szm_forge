// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest';
import {
  decodeProjectFile,
  encodeProjectFile,
  loadPersistedProject,
  persistProject,
  restoreProjectFile,
} from './projectPersistence';
import { decodePartContract } from './partContract';
import contractFixture from '../../../tests/fixtures/005-part-contract.v1.json';

const emptyProject = {
  project: null,
  members: [],
  bodyParts: [],
  bodyJoints: [],
  parts: [],
  customMaterials: [],
};

const sketch = {
  name: 'Plate 120 × 60 mm',
  units: 'mm' as const,
  points: {
    origin: { id: 'origin', x: 0, y: 0, fixed: true },
    p1: { id: 'p1', x: 120, y: 0 },
    p2: { id: 'p2', x: 120, y: 60 },
    p3: { id: 'p3', x: 0, y: 60 },
  },
  entities: [{ id: 'edge-1', kind: 'line' as const, points: ['origin', 'p1'] }],
  constraints: [{ id: 'dim_width', kind: 'distance', refs: ['origin', 'p1'], value: 120, label: 'width' }],
  parameters: { width: 120, height: 60 },
  anchors: { origin: [0, 0] as [number, number] },
  counter: 4,
};

beforeEach(() => localStorage.clear());

describe('constrained sketch and part-contract persistence', () => {
  it('round-trips sketch identity, dimensions and the canonical part contract together', () => {
    const partContract = decodePartContract(contractFixture);
    const raw = encodeProjectFile({ ...emptyProject, partContract, sketch });
    const reopened = decodeProjectFile(raw);
    expect(reopened.sketch).toEqual(sketch);
    expect(reopened.partContract?.occurrences.map(item => item.instanceId))
      .toEqual(['occ-plate-left', 'occ-plate-right']);

    expect(persistProject({ ...emptyProject, partContract, sketch }).ok).toBe(true);
    const hydrated = loadPersistedProject().data;
    expect(hydrated?.sketch).toEqual(sketch);
    expect(hydrated?.partContract).toEqual(partContract);

    restoreProjectFile(raw);
    expect(loadPersistedProject().data?.sketch).toEqual(sketch);
    expect(loadPersistedProject().data?.partContract).toEqual(partContract);
  });

  it('rejects malformed sketch data before replacing the last saved project', () => {
    const partContract = decodePartContract(contractFixture);
    expect(persistProject({ ...emptyProject, partContract, sketch }).ok).toBe(true);
    const lastGood = localStorage.getItem('szm_forge_project_v1');
    const invalid = JSON.parse(encodeProjectFile({ ...emptyProject, partContract, sketch }));
    invalid.sketch.units = 'in';

    expect(() => restoreProjectFile(JSON.stringify(invalid))).toThrow(/Invalid sketch data/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(lastGood);
  });
});
