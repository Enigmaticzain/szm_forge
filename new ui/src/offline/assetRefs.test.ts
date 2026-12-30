// @vitest-environment node
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import ownedFixture from '../../../docs/reports/13.003/owned_fixture.json';
import providerFixture from '../../../docs/reports/13.003/provider_result.json';
import {
  ASSET_REFS_CONTRACT_VERSION,
  addAssetOccurrence,
  assessSolveBindings,
  assetInputBindings,
  assetRecordFromRef,
  combinedAssetInputDigest,
  createAssetRefsProject,
  createSolveBinding,
  decodeAssetRecord,
  decodeAssetRefsProject,
  encodeAssetRefsProject,
  previewProjectTransfer,
  removeAssetOccurrence,
  sha256Hex,
  type AssetRecord,
} from './assetRefs';

const ROOT = resolve(process.cwd(), '..');
const TEXTURE = 'tests/fixtures/asset_permissions/owned_texture.txt';
const EXPECTED_COMBINED_SHA = '8475173037b3231834eb0db3615a7a20eb09e87b6a5ce74567603ab6e5ec94fc';
const text = (value: string): Uint8Array => new TextEncoder().encode(value);

function payloadsFor(record: AssetRecord): Map<string, Uint8Array> {
  const result = new Map<string, Uint8Array>();
  const visit = (node: AssetRecord | AssetRecord['dependencies'][number]): void => {
    const path = resolve(ROOT, node.path);
    if (existsSync(path)) result.set(node.path, new Uint8Array(readFileSync(path)));
    for (const child of node.dependencies ?? []) visit(child);
  };
  visit(record);
  return result;
}

function allowedOwned(): AssetRecord {
  const record = structuredClone(decodeAssetRecord(ownedFixture));
  record.dependencies[0].dependencies![0].rights.redistribute = 'allowed';
  return record;
}

function projectFor(record: AssetRecord, withSolves = true) {
  return createAssetRefsProject(
    [{ id: record.package_id, record }],
    withSolves ? [
      { solveId: 'solve-left', assetId: record.package_id },
      { solveId: 'solve-right', assetId: record.package_id },
    ] : [],
  );
}

function resolverFor(
  payloads: ReadonlyMap<string, Uint8Array>,
  calls: string[] = [],
) {
  return (reference: { path: string }): Uint8Array | null => {
    calls.push(reference.path);
    return payloads.get(reference.path) ?? null;
  };
}

describe('pure SHA-256 and combined input identity', () => {
  it('matches independent Node crypto vectors including padding boundaries', () => {
    const values = ['', 'abc', 'a'.repeat(55), 'a'.repeat(56), 'a'.repeat(64), 'Zażółć gęślą jaźń'];
    for (const value of values) {
      const bytes = text(value);
      expect(sha256Hex(bytes)).toBe(createHash('sha256').update(bytes).digest('hex'));
    }
    const binary = Uint8Array.from({ length: 1000 }, (_, index) => (index * 37) % 256);
    expect(sha256Hex(binary)).toBe(createHash('sha256').update(binary).digest('hex'));
  });

  it('binds the root and every nested dependency to real owned bytes', () => {
    const project = projectFor(decodeAssetRecord(ownedFixture));
    const bindings = assetInputBindings(project.assets[0]);
    expect(bindings.map(binding => binding.path)).toEqual([...bindings.map(binding => binding.path)].sort());
    for (const binding of bindings) {
      const actual = createHash('sha256').update(readFileSync(resolve(ROOT, binding.path))).digest('hex');
      expect(binding.sha256).toBe(actual);
    }
    const canonical = JSON.stringify(bindings.map(binding => ({
      path: binding.path,
      sha256: binding.sha256,
    })));
    const expected = createHash('sha256').update(canonical, 'utf8').digest('hex');
    expect(expected).toBe(EXPECTED_COMBINED_SHA);
    expect(combinedAssetInputDigest(project.assets[0])).toBe(expected);
  });
});

describe('send-project preview', () => {
  it('keeps a restricted nested texture out of the resolver and archive preview', async () => {
    const record = decodeAssetRecord(ownedFixture);
    const project = projectFor(record);
    const payloads = payloadsFor(record);
    const calls: string[] = [];

    const preview = await previewProjectTransfer(project, resolverFor(payloads, calls));

    const texture = preview.items.find(item => item.path === TEXTURE)!;
    expect(texture.permission).toBe('denied');
    expect(texture.bundled).toBe(false);
    expect(texture.referenced).toBe(true);
    expect(calls).not.toContain(TEXTURE); // a denied node is never resolved
    expect(preview.items.find(item => item.path === record.path)!.bundled).toBe(true);
    expect(preview.bundleable).toBe(false);
    const placeholder = preview.placeholders.find(item => item.itemPath === TEXTURE)!;
    expect(placeholder.name).toBe(TEXTURE);
    expect(placeholder.pose).toEqual({
      translation_m: [0.1, 0, 0],
      rotation_xyzw: [0, 0, 0, 1],
      scale: [1, 1, 1],
    });
    expect(preview.assets[0].source).toEqual(record.source);
    expect(preview.assets[0].eligible).toEqual(record.eligible);
    expect(preview.assets[0].occurrences[0].id).toBe('occ-owned-cube');
  });

  it('restores an allowed copy by hash and invalidates every affected solve on substitution', async () => {
    const record = allowedOwned();
    const project = projectFor(record);
    const payloads = payloadsFor(record);
    const original = encodeAssetRefsProject(project);
    const originalPose = project.assets[0].occurrences[0];

    expect(assessSolveBindings(project, payloads).every(result => result.valid)).toBe(true);
    const goodPreview = await previewProjectTransfer(project, resolverFor(payloads));
    expect(goodPreview.items.find(item => item.path === TEXTURE)!.bundled).toBe(true);

    const substituted = new Map(payloads);
    substituted.set(TEXTURE, text('same-name substituted texture'));
    const invalid = assessSolveBindings(project, substituted);
    expect(invalid).toHaveLength(2);
    expect(invalid.every(result => !result.valid)).toBe(true);
    expect(invalid.every(result => result.reasons.some(reason => reason.includes('SHA-256 mismatch')))).toBe(true);
    expect(encodeAssetRefsProject(project)).toBe(original); // rejected observation is not a write

    const badPreview = await previewProjectTransfer(project, resolverFor(substituted));
    const badTexture = badPreview.items.find(item => item.path === TEXTURE)!;
    expect(badTexture.bundled).toBe(false);
    expect(badTexture.reason).toMatch(/SHA-256 mismatch/);
    const badPlaceholder = badPreview.placeholders.find(item => item.itemPath === TEXTURE)!;
    expect(badPlaceholder.pose).toEqual({
      translation_m: originalPose.translation_m,
      rotation_xyzw: originalPose.rotation_xyzw,
      scale: originalPose.scale,
    });

    expect(assessSolveBindings(project, payloads).every(result => result.valid)).toBe(true);
    const restored = await previewProjectTransfer(project, resolverFor(payloads));
    expect(restored.items.find(item => item.path === TEXTURE)!.bundled).toBe(true);
    expect(restored.assets[0].occurrences).toEqual(project.assets[0].occurrences);
  });

  it('loads a clean offline JSON profile and keeps an unavailable provider dependency visible', async () => {
    const record = decodeAssetRecord(providerFixture);
    const project = projectFor(record, false);
    const raw = encodeAssetRefsProject(project);
    const reopened = decodeAssetRefsProject(JSON.parse(raw));
    expect(reopened.contractVersion).toBe(ASSET_REFS_CONTRACT_VERSION);
    expect(reopened).toEqual(project);
    expect(assetRecordFromRef(reopened.assets[0]).package_id).toBe('provider_cube');

    const payloads = payloadsFor(record);
    const preview = await previewProjectTransfer(reopened, resolverFor(payloads));
    const missing = preview.items.find(item => item.path === 'provider/unavailable_texture.txt')!;
    expect(missing.referenced).toBe(true);
    expect(missing.reason).toMatch(/bytes unavailable/);
    const placeholder = preview.placeholders.find(item => item.itemPath === missing.path)!;
    expect(placeholder.pose?.translation_m).toEqual([0.2, 0, 0]);
    expect(placeholder.pose?.scale).toEqual([2, 1, 1]);
    expect(preview.assets[0].eligible).toEqual(record.eligible);
  });
});

describe('rejected and cancelled work preserves the last good project', () => {
  it('rejects missing units, conflicting IDs, bad transforms and future schemas', () => {
    const record = decodeAssetRecord(ownedFixture);
    const project = projectFor(record);
    const before = encodeAssetRefsProject(project);
    const missingUnits = structuredClone(record);
    delete (missingUnits.source as Partial<typeof record.source>).metres_per_unit;
    expect(() => decodeAssetRecord(missingUnits)).toThrow(/metres_per_unit/);

    const conflicting = structuredClone(record);
    conflicting.dependencies.push(structuredClone(conflicting.dependencies[0]));
    expect(() => decodeAssetRecord(conflicting)).toThrow(/conflicting/);

    const flipped = structuredClone(record);
    flipped.occurrences[0].scale = [-1, 1, 1];
    expect(() => decodeAssetRecord(flipped)).toThrow(/positive/);

    const nonUnit = structuredClone(record);
    nonUnit.occurrences[0].rotation_xyzw = [0, 0, 0, 2];
    expect(() => decodeAssetRecord(nonUnit)).toThrow(/unit quaternion/);

    const future = JSON.parse(before) as Record<string, unknown>;
    future.contractVersion = ASSET_REFS_CONTRACT_VERSION + 1;
    expect(() => decodeAssetRefsProject(future)).toThrow(/unsupported/);
    expect(encodeAssetRefsProject(project)).toBe(before);
  });

  it('normalizes reopened solve inputs and rejects a mismatched asset binding', () => {
    const record = decodeAssetRecord(ownedFixture);
    const project = projectFor(record);
    const raw = JSON.parse(encodeAssetRefsProject(project)) as {
      solves: Array<{ inputs: unknown[] }>;
    };
    raw.solves[0].inputs.reverse();
    const reopened = decodeAssetRefsProject(raw);
    expect(reopened.solves[0].inputs).toEqual(project.solves[0].inputs);
    expect(assessSolveBindings(reopened, payloadsFor(record)).every(result => result.valid)).toBe(true);
    expect(() => createSolveBinding('bad-solve', 'another-asset', project.assets[0]))
      .toThrow(/does not match/);
  });

  it('cancels before resolution without changing the persisted section', async () => {
    const record = decodeAssetRecord(ownedFixture);
    const project = projectFor(record);
    const before = encodeAssetRefsProject(project);
    const controller = new AbortController();
    controller.abort();
    const calls: string[] = [];

    await expect(previewProjectTransfer(project, resolverFor(payloadsFor(record), calls), {
      signal: controller.signal,
    })).rejects.toThrow(/cancelled/);
    expect(calls).toHaveLength(0);
    expect(encodeAssetRefsProject(project)).toBe(before);
  });
});

describe('receipt-bound placed occurrences', () => {
  const occurrence = (id: string, x = 0.1) => ({
    id,
    path: `/${id}`,
    prototype: 'owned-cube',
    parent: null,
    translation_m: [x, 0, 0] as [number, number, number],
    rotation_xyzw: [0, 0, 0, 1] as [number, number, number, number],
    scale: [1, 1, 1] as [number, number, number],
  });

  it('round-trips a receipt ID and removes only the requested occurrence', () => {
    const record = allowedOwned();
    const receiptId = 'a'.repeat(32);
    const first = addAssetOccurrence(null, record, receiptId, occurrence('occ-a'));
    const second = addAssetOccurrence(first, record, receiptId, occurrence('occ-b', 0.2));
    expect(second.assets[0].receiptId).toBe(receiptId);
    expect(second.assets[0].occurrences.map(item => item.id)).toEqual(['occ-a', 'occ-b']);
    const reopened = decodeAssetRefsProject(JSON.parse(encodeAssetRefsProject(second)));
    expect(reopened).toEqual(second);

    const removed = removeAssetOccurrence(reopened, 'occ-a');
    expect(removed?.assets[0].occurrences.map(item => item.id)).toEqual(['occ-b']);
    expect(removed?.assets[0].occurrences[0].translation_m).toEqual([0.2, 0, 0]);
    expect(removeAssetOccurrence(removed, 'occ-b')).toBeNull();
    const before = encodeAssetRefsProject(reopened);
    expect(() => addAssetOccurrence(reopened, record, 'b'.repeat(32), occurrence('occ-c')))
      .toThrow(/another receipt/);
    expect(encodeAssetRefsProject(reopened)).toBe(before);
  });
});

it('refuses cancellation even when the last resolver returns matching bytes', async () => {
  const record = allowedOwned();
  record.dependencies = [];
  const controller = new AbortController();
  await expect(previewProjectTransfer(projectFor(record), async () => {
    controller.abort();
    return payloadsFor(record).get(record.path);
  }, { signal: controller.signal })).rejects.toThrow(/cancelled/);
});

it('requires historical source identity across reopen even for equal bytes', () => {
  const record = allowedOwned();
  const project = projectFor(record);
  const payloads = payloadsFor(record);
  const assess = () => assessSolveBindings(decodeAssetRefsProject(JSON.parse(encodeAssetRefsProject(project))), payloads);
  project.assets[0].diagnostics.push('display only');
  expect(assess().every(row => row.valid)).toBe(true);
  project.assets[0].revision = 'r2';
  expect(assess().every(row => !row.valid)).toBe(true);
  project.assets[0].revision = record.revision;
  project.assets[0].source.metres_per_unit = 1;
  expect(assess().every(row => !row.valid)).toBe(true);
});
