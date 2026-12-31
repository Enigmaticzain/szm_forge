// @vitest-environment node
// Separate-process replay copied by overlay_replay.py.
import { readFileSync, writeFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import fixture from '../../../docs/reports/13.003/owned_fixture.json';
import { createAssetRefsProject, decodeAssetRecord } from './assetRefs';
import { decodeProjectFile, encodeProjectFile, type PersistInput } from './projectPersistence';

const rawPath = process.env.SZM_13003_RAW;
const mode = process.env.SZM_13003_MODE;
const record = decodeAssetRecord(fixture);
const assetRefs = createAssetRefsProject(
  [{ id: record.package_id, record }],
  [{ solveId: 'process-solve', assetId: record.package_id }],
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

describe('13.003 separate-process project JSON replay', () => {
  it('writes and reads the project in this process', () => {
    if (!rawPath || (mode !== 'write' && mode !== 'read')) {
      throw new Error('overlay_replay.py must set SZM_13003_RAW and SZM_13003_MODE');
    }
    if (mode === 'write') {
      const raw = encodeProjectFile(input);
      writeFileSync(rawPath, raw, 'utf8');
      expect(decodeProjectFile(raw).assetRefs).toEqual(assetRefs);
    } else {
      const raw = readFileSync(rawPath, 'utf8');
      const reopened = decodeProjectFile(raw);
      expect(reopened.assetRefs).toEqual(assetRefs);
      expect(reopened.assetRefs?.assets[0].revision).toBe('r1');
      expect(reopened.assetRefs?.assets[0].variant).toBe('owned-r1');
      expect(reopened.assetRefs?.assets[0].occurrences[0].translation_m).toEqual([0.1, 0, 0]);
      expect(reopened.assetRefs?.assets[0].occurrences[0].scale).toEqual([1, 1, 1]);
      const future = JSON.parse(raw) as { assetRefs: { contractVersion: number } };
      future.assetRefs.contractVersion = 2;
      expect(() => decodeProjectFile(JSON.stringify(future))).toThrow(/unsupported/);
    }
  });
});
