// @vitest-environment jsdom
// Disposable-copy test copied by overlay_replay.py; not a product-scope file.
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import fixture from '../../../docs/reports/13.003/owned_fixture.json';
import {
  createAssetRefsProject,
  decodeAssetRecord,
  type AssetRefsProject,
} from './assetRefs';
import {
  decodeProjectFile,
  encodeProjectFile,
  loadPersistedProject,
  persistProject,
  restoreProjectFile,
  type PersistInput,
} from './projectPersistence';

const record = decodeAssetRecord(fixture);
const assetRefs = createAssetRefsProject(
  [{ id: record.package_id, record }],
  [{ solveId: 'overlay-solve', assetId: record.package_id }],
);
const input: PersistInput = {
  project: null,
  members: [],
  bodyParts: [],
  bodyJoints: [],
  parts: [],
  customMaterials: [],
  assetRefs,
};

beforeEach(() => localStorage.clear());
afterEach(() => localStorage.clear());

describe('13.003 isolated project-codec registration overlay', () => {
  it('round-trips asset refs through the normal project codec and storage', () => {
    const raw = encodeProjectFile(input);
    const decoded = decodeProjectFile(raw);
    expect(decoded.assetRefs).toEqual(assetRefs);
    expect(decoded.assetRefs?.assets[0]).toMatchObject({
      revision: 'r1',
      variant: 'owned-r1',
      sha256: record.sha256,
      occurrences: [{ id: 'occ-owned-cube', scale: [1, 1, 1] }],
    });
    expect(persistProject(input).ok).toBe(true);
    expect(loadPersistedProject().data?.assetRefs).toEqual(assetRefs);
    expect(restoreProjectFile(raw).assetRefs).toEqual(assetRefs);
  });

  it('rejects a future section without replacing the last good snapshot', () => {
    expect(persistProject(input).ok).toBe(true);
    const future = { ...assetRefs, contractVersion: 2 } as unknown as AssetRefsProject;
    expect(() => encodeProjectFile({ ...input, assetRefs: future })).toThrow(/unsupported/);
    expect(loadPersistedProject().data?.assetRefs).toEqual(assetRefs);
  });
});
