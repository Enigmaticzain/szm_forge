// @vitest-environment jsdom
import { describe, expect, it, beforeEach, afterEach } from 'vitest';
import * as THREE from 'three';
import {
  clearPersistedProject,
  decodeProjectFile,
  encodeProjectFile,
  findDanglingJointEndpoint,
  loadPersistedProject,
  persistProject,
  restoreProjectFile,
} from './projectPersistence';
import { contractFromSceneShapes, decodePartContract } from './partContract';
import { catalogueMaterial, type CustomMaterial } from './materials';
import { migrateLegacyProjectDocument } from './familyOccurrence';
import { createAssetRefsProject, decodeAssetRecord } from './assetRefs';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import contractFixture from '../../../tests/fixtures/005-part-contract.v1.json';
import familyFixtureJson from '../../../tests/fixtures/013-family-occurrence.v1.json';
import legacyProjectJson from '../../../tests/fixtures/013-legacy-project.v1.json';
import ownedAssetFixture from '../../../docs/reports/13.003/owned_fixture.json';

const baseObject: SceneObject = {
  id: 'obj-1',
  name: 'Sketch Extrusion 1',
  type: 'box',
  position: { x: 1, y: 2, z: 3 },
  size: { x: 0.1, y: 0.1, z: 0.05 },
  materialId: 'm1',
};

const emptyInput = {
  project: null,
  members: [],
  bodyParts: [] as SceneObject[],
  bodyJoints: [],
  parts: [],
  customMaterials: [],
};

beforeEach(() => localStorage.clear());
afterEach(() => localStorage.clear());

describe('projectPersistence', () => {
  it('returns null when nothing was saved', () => {
    const { data, warnings } = loadPersistedProject();
    expect(data).toBeNull();
    expect(warnings).toEqual([]);
  });

  it('round-trips plain scene objects', () => {
    const save = persistProject({ ...emptyInput, bodyParts: [baseObject] });
    expect(save.ok).toBe(true);
    expect(save.droppedGeometry).toEqual([]);

    const { data, warnings } = loadPersistedProject();
    expect(warnings).toEqual([]);
    expect(data?.bodyParts).toHaveLength(1);
    const restored = data!.bodyParts[0];
    expect(restored.id).toBe('obj-1');
    expect(restored.position).toEqual({ x: 1, y: 2, z: 3 });
    expect(restored.customGeometry).toBeUndefined();
  });

  it('preserves an explicit scene length unit across save and reopen', () => {
    const metrePart = { ...baseObject, lengthUnit: 'm' as const };
    const raw = encodeProjectFile({ ...emptyInput, bodyParts: [metrePart] });
    expect(decodeProjectFile(raw).bodyParts[0].lengthUnit).toBe('m');
    expect(persistProject({ ...emptyInput, bodyParts: [metrePart] }).ok).toBe(true);
    expect(loadPersistedProject().data?.bodyParts[0].lengthUnit).toBe('m');
  });

  it('round-trips custom THREE.BufferGeometry (extrusion survives reload)', () => {
    const custom: SceneObject = {
      ...baseObject,
      id: 'obj-geo',
      name: 'CSG Result',
      customGeometry: new THREE.BoxGeometry(0.2, 0.1, 0.05),
    };
    const save = persistProject({ ...emptyInput, bodyParts: [custom] });
    expect(save.ok).toBe(true);

    const { data, warnings } = loadPersistedProject();
    expect(warnings).toEqual([]);
    const restored = data!.bodyParts[0];
    expect(restored.customGeometry).toBeInstanceOf(THREE.BufferGeometry);
    const attr = restored.customGeometry!.getAttribute('position');
    expect(attr.count).toBeGreaterThan(0);
  });

  it('ignores corrupted payloads instead of crashing', () => {
    localStorage.setItem('szm_forge_project_v1', '{not json');
    const { data, warnings } = loadPersistedProject();
    expect(data).toBeNull();
    expect(warnings[0]).toMatch(/corrupted/i);
  });

  it('rejects unsupported schema versions', () => {
    localStorage.setItem('szm_forge_project_v1', JSON.stringify({ version: 999 }));
    const { data, warnings } = loadPersistedProject();
    expect(data).toBeNull();
    expect(warnings[0]).toMatch(/unsupported/i);
  });

  it('keeps the last complete snapshot byte-for-byte when quota blocks replacement', () => {
    const prior = { ...emptyInput, bodyParts: [baseObject] };
    expect(persistProject(prior).ok).toBe(true);
    const before = localStorage.getItem('szm_forge_project_v1')!;
    const custom: SceneObject = {
      ...baseObject,
      id: 'obj-next',
      customGeometry: new THREE.BoxGeometry(1, 1, 1),
    };
    const realSet = Storage.prototype.setItem;
    let attempts = 0;
    Storage.prototype.setItem = function (key, value) {
      if (++attempts === 1) throw new DOMException('quota', 'QuotaExceededError');
      realSet.call(this, key, value);
    };
    try {
      const save = persistProject({ ...emptyInput, bodyParts: [custom] });
      expect(save.ok).toBe(false);
      expect(save.error).toMatch(/quota/i);
      expect(attempts).toBe(1);
      expect(localStorage.getItem('szm_forge_project_v1')).toBe(before);
      expect(loadPersistedProject().data?.bodyParts[0].id).toBe(baseObject.id);
    } finally {
      Storage.prototype.setItem = realSet;
    }
  });

  it('rejects dangling mate references before replacing a valid recovery snapshot', () => {
    const prior = { ...emptyInput, bodyParts: [baseObject] };
    expect(persistProject(prior).ok).toBe(true);
    const before = localStorage.getItem('szm_forge_project_v1');
    const invalidJoint = {
      id: 'mate-1', partAId: baseObject.id, partBId: 'missing-part', type: 'bolt',
      position: baseObject.position, size: 0.01,
    };
    const result = persistProject({ ...prior, bodyJoints: [invalidJoint] });
    expect(result.ok).toBe(false);
    expect(result.error).toMatch(/mate-1.*missing part/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(before);
  });

  it('clearPersistedProject removes the snapshot', () => {
    persistProject({ ...emptyInput, bodyParts: [baseObject] });
    clearPersistedProject();
    expect(loadPersistedProject().data).toBeNull();
  });
});

describe('PROJ-01 portable project round trip', () => {
  it('preserves tagged lengths in files and recovery while keeping historical lengths untagged', () => {
    const mm: SceneObject = { ...baseObject, id: 'mm', lengthUnit: 'mm' };
    const m: SceneObject = { ...baseObject, id: 'm', lengthUnit: 'm' };
    const raw = encodeProjectFile({ ...emptyInput, bodyParts: [mm, m, baseObject] });
    expect(decodeProjectFile(raw).bodyParts.map(p => p.lengthUnit)).toEqual(['mm', 'm', undefined]);
    restoreProjectFile(raw);
    expect(loadPersistedProject().data?.bodyParts.map(p => p.lengthUnit)).toEqual(['mm', 'm', undefined]);
    const invalid = raw.replace('"lengthUnit":"mm"', '"lengthUnit":"unrecognised"');
    expect(() => decodeProjectFile(invalid)).toThrow(/bodyParts/);
  });

  it('rejects dangling joints before save or restore and preserves the recovery snapshot', () => {
    const secondPart = { ...baseObject, id: 'obj-2', name: 'Plate B' };
    const joint = {
      id: 'j', partAId: baseObject.id, partBId: secondPart.id, type: 'bolt',
      position: { x: 0, y: 0, z: 0 }, size: 8,
    };
    const validRaw = encodeProjectFile({
      ...emptyInput, bodyParts: [baseObject, secondPart], bodyJoints: [joint],
    });
    localStorage.setItem('szm_forge_project_v1', validRaw);
    const dangling = JSON.parse(validRaw);
    dangling.bodyParts = [baseObject];
    const incompatibleRaw = JSON.stringify(dangling);

    expect(() => decodeProjectFile(incompatibleRaw)).toThrow(/Joint "j" references missing part "obj-2"/);
    expect(() => restoreProjectFile(incompatibleRaw)).toThrow(/Joint "j" references missing part "obj-2"/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(validRaw);

    const save = persistProject({ ...emptyInput, bodyParts: [baseObject], bodyJoints: [joint] });
    expect(save.ok).toBe(false);
    expect(save.error).toMatch(/Joint "j" references missing part "obj-2"/);
    expect(() => encodeProjectFile({ ...emptyInput, bodyParts: [baseObject], bodyJoints: [joint] }))
      .toThrow(/Joint "j" references missing part "obj-2"/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(validRaw);
  });

  it('preserves IDs, SI dimensions, material, joints and the analytical box volume', () => {
    const size = { x: 0.2, y: 0.1, z: 0.05 };
    const geometry = new THREE.BoxGeometry(size.x, size.y, size.z);
    const part = { ...baseObject, size, customGeometry: geometry };
    const joint = {
      id: 'joint-1', partAId: part.id, partBId: 'obj-2', type: 'bolt',
      position: part.position, size: 0.01,
    };
    const raw = encodeProjectFile({
      ...emptyInput, bodyParts: [part, { ...baseObject, id: joint.partBId }], bodyJoints: [joint],
    });
    const reopened = decodeProjectFile(raw);
    expect(reopened.bodyParts[0]).toMatchObject({
      id: part.id, size, position: part.position, materialId: part.materialId,
    });
    expect(reopened.bodyJoints).toEqual([joint]);
    const restoredTransaction = restoreProjectFile(raw);
    expect(restoredTransaction.bodyJoints).toEqual([joint]);
    expect(JSON.parse(localStorage.getItem('szm_forge_project_v1')!).bodyJoints).toEqual([joint]);
    const mesh = reopened.bodyParts[0].customGeometry!;
    expect(mesh.groups).toEqual(geometry.groups);

    // Closed, oriented triangle mesh volume via the divergence theorem.
    const positions = mesh.getAttribute('position');
    const indices = mesh.index!;
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    let sixTimesVolume = 0;
    for (let i = 0; i < indices.count; i += 3) {
      a.fromBufferAttribute(positions, indices.getX(i));
      b.fromBufferAttribute(positions, indices.getX(i + 1));
      c.fromBufferAttribute(positions, indices.getX(i + 2));
      sixTimesVolume += a.dot(b.cross(c));
    }
    const expectedVolumeM3 = 0.001;
    expect(Math.abs(Math.abs(sixTimesVolume) / 6 - expectedVolumeM3)).toBeLessThan(1e-9);
  });

  it('rejects malformed, future and degraded portable files', () => {
    const payload = JSON.parse(encodeProjectFile({ ...emptyInput, bodyParts: [baseObject] }));
    expect(() => decodeProjectFile('null')).toThrow(/corrupted/);
    expect(() => decodeProjectFile(JSON.stringify({ ...payload, version: 2 }))).toThrow(/unsupported/);
    expect(() => decodeProjectFile(JSON.stringify({ ...payload, members: {} }))).toThrow(/members/);
    expect(() => decodeProjectFile(JSON.stringify({
      ...payload, bodyParts: [baseObject, baseObject],
    }))).toThrow(/duplicate ID/);
    expect(() => decodeProjectFile(JSON.stringify({
      ...payload, bodyParts: [{ ...baseObject, droppedCustomGeometry: true }],
    }))).toThrow(/not saved/);
  });

  it('rejects mesh buffers that are not represented as numeric arrays', () => {
    const input = {
      ...emptyInput, bodyParts: [{ ...baseObject, customGeometry: new THREE.BoxGeometry() }],
    };
    const payload = JSON.parse(encodeProjectFile(input));
    payload.bodyParts[0].customGeometryJson.data.attributes.position.array = { length: 3 };
    expect(() => decodeProjectFile(JSON.stringify(payload))).toThrow(/could not be restored/);
  });

  it('rejects invalid mesh indices before typed-array conversion can wrap them', () => {
    const input = {
      ...emptyInput, bodyParts: [{ ...baseObject, customGeometry: new THREE.BoxGeometry() }],
    };
    const payload = JSON.parse(encodeProjectFile(input));
    payload.bodyParts[0].customGeometryJson.data.index.array[0] = 0x10000;
    expect(() => decodeProjectFile(JSON.stringify(payload))).toThrow(/could not be restored/);
  });

  it('carries the part contract as an optional versioned section', () => {
    const partContract = decodePartContract(contractFixture);
    const raw = encodeProjectFile({ ...emptyInput, bodyParts: [baseObject], partContract });
    const reopened = decodeProjectFile(raw);
    expect(reopened.partContract).toBeDefined();
    expect(reopened.partContract!.contractVersion).toBe(1);
    expect(reopened.partContract!.occurrences.map(o => o.instanceId))
      .toEqual(['occ-plate-left', 'occ-plate-right']);
    // Authored numbers survive the project-file round trip untouched.
    expect(reopened.partContract!.occurrences[1].placement.translation).toEqual({ x: 140, y: 0, z: 0 });

    // A file written before the contract existed loads unchanged: the section
    // is simply absent, and the legacy adapter records the previous
    // interpretation (persisted SI metres) without touching any number.
    const legacyRaw = encodeProjectFile({ ...emptyInput, bodyParts: [baseObject] });
    const legacy = decodeProjectFile(legacyRaw);
    expect(legacy.partContract ?? undefined).toBeUndefined();
    const interpreted = contractFromSceneShapes(legacy.bodyParts);
    expect(interpreted.defaultUnit).toBe('m');
    expect(interpreted.occurrences[0].placement).toEqual({
      frame: 'world', unit: 'm', translation: { ...baseObject.position },
    });
  });

  it('refuses a future part-contract version without destroying the stored snapshot', () => {
    persistProject({ ...emptyInput, bodyParts: [baseObject] });
    const snapshotBefore = localStorage.getItem('szm_forge_project_v1')!;
    expect(snapshotBefore).toContain('obj-1');

    const future = JSON.parse(encodeProjectFile({
      ...emptyInput,
      bodyParts: [baseObject],
      partContract: decodePartContract(contractFixture),
    }));
    future.partContract.contractVersion = 99;
    const futureRaw = JSON.stringify(future);

    expect(() => decodeProjectFile(futureRaw)).toThrow(/schema v99 unsupported/);
    expect(() => restoreProjectFile(futureRaw)).toThrow(/schema v99 unsupported/);
    // Non-destructive: the previously stored project is still exactly there.
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(snapshotBefore);
  });

  it('refuses an unknown future project schema without destroying the stored snapshot', () => {
    persistProject({ ...emptyInput, bodyParts: [baseObject] });
    const snapshotBefore = localStorage.getItem('szm_forge_project_v1')!;

    const future = JSON.parse(encodeProjectFile({ ...emptyInput, bodyParts: [baseObject] }));
    future.version = 999;
    expect(() => restoreProjectFile(JSON.stringify(future))).toThrow(/unsupported/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(snapshotBefore);
  });


  it('normalizes omitted empty collections in portable v1 files', () => {
    const raw = JSON.stringify({ version: 1, savedAt: 123, bodyParts: [baseObject] });
    const restored = decodeProjectFile(raw);
    expect(restored.bodyParts[0].id).toBe(baseObject.id);
    expect(restored.project).toBeNull();
    expect(restored.members).toEqual([]);
    expect(restored.bodyJoints).toEqual([]);
    expect(restored.parts).toEqual([]);
    expect(restored.customMaterials).toEqual([]);
  });

  it('migrates legacy material records as unverified instead of inventing authored provenance', () => {
    const raw = JSON.stringify({
      version: 1, savedAt: 123, bodyParts: [],
      customMaterials: [{
        id: 'legacy-material', name: 'Legacy alloy', density: 7800,
        yieldStrength: 250, restitution: 0.2, color: '#888888', category: 'custom',
      }],
    });
    const restored = decodeProjectFile(raw);
    expect(restored.customMaterials[0]).toMatchObject({
      provenance: 'unverified',
      source: 'Legacy project material; provenance not recorded',
    });

    restoreProjectFile(raw);
    const recovered = JSON.parse(localStorage.getItem('szm_forge_project_v1')!);
    expect(recovered.customMaterials[0].provenance).toBe('unverified');
    expect(recovered.customMaterials[0].source).toContain('provenance not recorded');
  });

  it('normalizes legacy material provenance inside an existing contract before saving', () => {
    const legacy = {
      id: 'legacy-material', name: 'Legacy alloy', density: 7800,
      yieldStrength: 250, restitution: 0.2, color: '#888888', category: 'custom',
    } as unknown as CustomMaterial;
    const rows = [{ ...baseObject, materialId: legacy.id }];
    const partContract = contractFromSceneShapes(rows, { materials: [legacy] });
    const raw = encodeProjectFile({
      ...emptyInput, bodyParts: rows, customMaterials: [legacy], partContract,
    });
    const saved = JSON.parse(raw);
    const normalized = catalogueMaterial(legacy.id, saved.customMaterials);

    expect(saved.customMaterials[0]).toMatchObject({ provenance: 'unverified' });
    expect(saved.partContract.definitions[0].material.catalogueKey).toBe(normalized?.key);
    expect(decodeProjectFile(raw).partContract).toEqual(saved.partContract);
  });

  it('preserves complete authored provenance and rejects partial or invalid records', () => {
    const authored = {
      id: 'authored-material', name: 'Authored alloy', density: 2700,
      yieldStrength: 276, restitution: 0.3, color: '#aaaaaa', category: 'custom',
      source: 'User measurement notebook', provenance: 'authored' as const,
    };
    const raw = encodeProjectFile({ ...emptyInput, customMaterials: [authored] });
    expect(decodeProjectFile(raw).customMaterials[0]).toMatchObject({
      source: authored.source, provenance: 'authored',
    });

    const previous = localStorage.getItem('szm_forge_project_v1');
    const partial = JSON.stringify({
      version: 1, savedAt: 123, bodyParts: [],
      customMaterials: [{ ...authored, provenance: undefined }],
    });
    expect(() => restoreProjectFile(partial)).toThrow(/both source and provenance/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(previous);

    const invalid = JSON.stringify({
      version: 1, savedAt: 123, bodyParts: [],
      customMaterials: [{ ...authored, density: -1 }],
    });
    expect(() => decodeProjectFile(invalid)).toThrow(/Invalid material/);
  });

  it('reads historical v1 autosaves and safely warns for malformed snapshots', () => {
    localStorage.setItem('szm_forge_project_v1', JSON.stringify({
      version: 1, savedAt: 123, bodyParts: [baseObject],
    }));
    expect(loadPersistedProject().data?.bodyParts[0].id).toBe(baseObject.id);

    for (const malformed of [null, { version: 1, savedAt: 123, bodyParts: {} },
      { version: 1, savedAt: 123, bodyParts: [null] }]) {
      localStorage.setItem('szm_forge_project_v1', JSON.stringify(malformed));
      const result = loadPersistedProject();
      expect(result.data).toBeNull();
      expect(result.warnings).toHaveLength(1);
      expect(result.warnings[0]).toMatch(/corrupted|bodyParts/i);
    }
  });

  it('rejects each dangling joint endpoint with its joint ID before changing recovery bytes', () => {
    const previousRecovery = '{"known":"recovery-copy"}';
    localStorage.setItem('szm_forge_project_v1', previousRecovery);
    const validPart = { ...baseObject, id: 'part-A' };
    for (const [endpoint, missingPartId] of [['partAId', 'missing-A'], ['partBId', 'missing-B']] as const) {
      const joint = {
        id: 'joint-dangling', partAId: validPart.id, partBId: validPart.id,
        type: 'bolt', size: 0.01, position: { x: 0, y: 0, z: 0 },
        [endpoint]: missingPartId,
      };
      const raw = JSON.stringify({
        version: 1, savedAt: 123, project: null, members: [], bodyParts: [validPart],
        bodyJoints: [joint], parts: [], customMaterials: [],
      });
      expect(() => decodeProjectFile(raw)).toThrow(new RegExp(`joint-dangling.*${missingPartId}.*${endpoint}`));
      expect(() => restoreProjectFile(raw)).toThrow(new RegExp(`joint-dangling.*${missingPartId}.*${endpoint}`));
      expect(localStorage.getItem('szm_forge_project_v1')).toBe(previousRecovery);
    }
  });

  it('refuses to save or export a dangling joint and keeps the last good snapshot', () => {
    const partA = { ...baseObject, id: 'part-A' };
    const partB = { ...baseObject, id: 'part-B' };
    const joint = {
      id: 'joint-1', partAId: partA.id, partBId: partB.id, type: 'bolt' as const, size: 0.01,
      position: { x: 0, y: 0, z: 0 },
    };
    expect(persistProject({ ...emptyInput, bodyParts: [partA, partB], bodyJoints: [joint] }).ok).toBe(true);
    const lastGood = localStorage.getItem('szm_forge_project_v1')!;

    // Deleting part B leaves the joint pointing at nothing.
    const result = persistProject({ ...emptyInput, bodyParts: [partA], bodyJoints: [joint] });
    expect(result.ok).toBe(false);
    expect(result.error).toMatch(/joint-1.*part-B.*partBId/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(lastGood);
    expect(() => encodeProjectFile({ ...emptyInput, bodyParts: [partA], bodyJoints: [joint] }))
      .toThrow(/joint-1.*part-B.*partBId/);
    expect(findDanglingJointEndpoint([partA, partB], [joint])).toBeNull();
  });

  it('rejects duplicate joint IDs and non-finite joint positions', () => {
    const partA = { ...baseObject, id: 'part-A' };
    const partB = { ...baseObject, id: 'part-B' };
    const joint = {
      id: 'joint-1', partAId: partA.id, partBId: partB.id, type: 'bolt', size: 0.01,
      position: { x: 0, y: 0, z: 0 },
    };
    const valid = JSON.parse(encodeProjectFile({
      ...emptyInput, bodyParts: [partA, partB], bodyJoints: [joint],
    }));
    expect(() => decodeProjectFile(JSON.stringify({
      ...valid, bodyJoints: [joint, joint],
    }))).toThrow(/duplicate ID/);
    expect(() => decodeProjectFile(JSON.stringify({
      ...valid, bodyJoints: [{ ...joint, position: { x: 0, y: null, z: 0 } }],
    }))).toThrow(/bodyJoints/);
  });

  it('migrates a historical v1 file through restore and retains gearbox study identity and revision', () => {
    const study = {
      id: 'gearbox-historical', revision: 4, inputRpm: 720, inputTorqueNm: 10,
      efficiency: 0.95, outputTeeth: 32,
    };
    // Historical v1 snapshots can omit empty arrays and the empty project object;
    // the file-open path normalizes the same shape as autosave hydration.
    const legacy = JSON.stringify({ version: 1, savedAt: 123, gearboxStudy: study });
    const restored = restoreProjectFile(legacy);
    expect(restored).toMatchObject({
      project: null, members: [], bodyParts: [], bodyJoints: [], parts: [],
      customMaterials: [], gearboxStudy: study,
    });
    const savedAgain = JSON.parse(localStorage.getItem('szm_forge_project_v1')!);
    expect(savedAgain).toMatchObject({
      version: 1, gearboxStudy: study, members: [], bodyParts: [], bodyJoints: [], customMaterials: [],
    });
  });
});

describe('authored length units (assignment 007)', () => {
  it('round-trips mm and m tags without rewriting authored numbers', () => {
    const manual = { ...baseObject, id: 'manual', name: 'Manual', lengthUnit: 'mm' as const,
      size: { x: 100, y: 100, z: 100 }, position: { x: 50, y: 0, z: -300 } };
    const imported = { ...baseObject, id: 'imported', name: 'Imported', lengthUnit: 'm' as const,
      size: { x: 0.01, y: 0.01, z: 0.01 }, position: { x: 0, y: 0, z: 0 } };
    const reopened = decodeProjectFile(encodeProjectFile({
      project: null, members: [], bodyParts: [manual, imported], bodyJoints: [], parts: [], customMaterials: [],
    }));
    expect(reopened.bodyParts.map(p => p.lengthUnit)).toEqual(['mm', 'm']);
    expect(reopened.bodyParts[0].size).toEqual({ x: 100, y: 100, z: 100 });
    expect(reopened.bodyParts[0].position).toEqual({ x: 50, y: 0, z: -300 });
    expect(reopened.bodyParts[1].size.x).toBeCloseTo(0.01, 12);
  });

  it('keeps historical untagged rows untagged (no invented unit)', () => {
    const reopened = decodeProjectFile(encodeProjectFile({
      project: null, members: [], bodyParts: [baseObject], bodyJoints: [], parts: [], customMaterials: [],
    }));
    expect(reopened.bodyParts[0].lengthUnit).toBeUndefined();
  });

  it('rejects an invalid unit tag instead of silently coercing it', () => {
    const raw = JSON.parse(encodeProjectFile({
      project: null, members: [], bodyParts: [baseObject], bodyJoints: [], parts: [], customMaterials: [],
    }));
    raw.bodyParts[0].lengthUnit = 'inch';
    expect(() => decodeProjectFile(JSON.stringify(raw))).toThrow(/bodyParts/i);
  });
});

describe('family definitions and occurrences (assignment 13.001)', () => {
  const familyFixture = () => JSON.parse(JSON.stringify(familyFixtureJson));

  it('round-trips two instances of one bolt with different overrides', () => {
    const input = { ...emptyInput, families: familyFixture() };
    const save = persistProject(input);
    expect(save.ok).toBe(true);

    const { data, warnings } = loadPersistedProject();
    expect(warnings).toEqual([]);
    const families = data!.families!;
    expect(families.codecVersion).toBe(1);
    expect(families.families[0].familyId).toBe('FST-ISO4017-M8x30');

    // Two occurrences keep their UUIDs and poses…
    const bolts = families.occurrences.filter(row => row.familyId === 'FST-ISO4017-M8x30');
    expect(bolts).toHaveLength(2);
    expect(bolts[0].occurrenceId).not.toBe(bolts[1].occurrenceId);
    expect(bolts[0].transform.translation).toEqual({ x: 20, y: 0, z: 0 });
    expect(bolts[1].transform.translation).toEqual({ x: 140, y: 0, z: 0 });
    // …and both still resolve to the same definition revision after reopen.
    expect(bolts.map(row => row.definitionRevision)).toEqual([2, 2]);
    // Instance overrides survive; the sibling's inherited values are untouched.
    expect(bolts[0].overrides).toEqual({});
    expect(bolts[1].overrides.parameters).toEqual({ length: { value: 40, unit: 'mm' } });
    expect(bolts[1].overrides.material).toEqual({ materialId: 'm-steel-109', densityKgM3: 7850 });
  });

  it('refuses an unknown future family revision and preserves the previous snapshot', () => {
    expect(persistProject({ ...emptyInput, families: familyFixture() }).ok).toBe(true);
    const previous = localStorage.getItem('szm_forge_project_v1')!;

    const future = familyFixture();
    future.occurrences[1].definitionRevision = 9;
    const failed = persistProject({ ...emptyInput, families: future });
    expect(failed.ok).toBe(false);
    expect(failed.error).toContain(future.occurrences[1].occurrenceId);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(previous);

    // Opening such a file leaves the recovery snapshot intact too.
    const file = JSON.stringify({ ...JSON.parse(previous), families: future });
    expect(() => restoreProjectFile(file)).toThrow(/1b4e28ba|newer build|does not know/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(previous);
  });

  it('rejects a tampered content key instead of caching the wrong preview', () => {
    const tampered = familyFixture();
    tampered.families[0].contentKey = 'fk1-0000000000000000';
    const save = persistProject({ ...emptyInput, families: tampered });
    expect(save.ok).toBe(false);
    expect(save.error).toMatch(/contentKey/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBeNull();
  });

  it('opens a migrated historical project with its static geometry intact', () => {
    const migrated = migrateLegacyProjectDocument(JSON.stringify(legacyProjectJson));
    const opened = decodeProjectFile(migrated.raw);
    expect(opened.bodyParts).toHaveLength(2);
    expect(opened.bodyParts.map(part => part.id)).toEqual(['legacy-plate', 'legacy-boss']);
    expect(opened.families!.occurrences.map(row => row.familyId)).toEqual([null, null]);
    expect(opened.families!.occurrences[0].unitProvenance)
      .toEqual({ unit: 'm', source: 'legacy-persisted-si' });
    expect(opened.families!.occurrences[1].unitProvenance)
      .toEqual({ unit: 'mm', source: 'explicit-scene-length-unit' });
    expect(opened.families!.diagnostics?.length).toBe(2);
  });
});

describe('combined family and asset persistence (assignments 13.001 and 13.003)', () => {
  it('round-trips both optional sections and rejects an invalid asset section without replacing the snapshot', () => {
    const families = JSON.parse(JSON.stringify(familyFixtureJson));
    const record = decodeAssetRecord(ownedAssetFixture);
    const assetRefs = createAssetRefsProject([{ id: record.package_id, record }]);
    const input = { ...emptyInput, families, assetRefs };
    const raw = encodeProjectFile(input);
    const reopened = decodeProjectFile(raw);
    expect(reopened.families).toEqual(families);
    expect(reopened.assetRefs).toEqual(assetRefs);

    restoreProjectFile(raw);
    expect(loadPersistedProject().data?.families).toEqual(families);
    expect(loadPersistedProject().data?.assetRefs).toEqual(assetRefs);

    const invalid = JSON.parse(raw);
    invalid.assetRefs.contractVersion += 1;
    expect(() => restoreProjectFile(JSON.stringify(invalid))).toThrow(/unsupported/i);
    expect(loadPersistedProject().data?.assetRefs).toEqual(assetRefs);
    expect(loadPersistedProject().data?.families).toEqual(families);
  });
});
