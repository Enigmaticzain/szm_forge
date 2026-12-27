// @vitest-environment node
// Runs in node (not jsdom): the OCCT WASM module loads from disk here, which
// lets us parse a REAL STEP file end-to-end in tests — no mocks pretending
// import works.
import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import * as THREE from 'three';
import {
  StepParseError,
  __setOcctReaderForTests,
  collectMeshNames,
  getOcctGeneration,
  looksLikeStep,
  meshJsonToGeometry,
  occtResultToParts,
  parseStepBytes,
  validateStepStructure,
  MM_TO_SCENE,
  type OcctMeshJson,
  type OcctResultJson,
} from './stepImport';

// Shared negative-case corpus, generated and self-verified by
// tests/test_step_two_pass.py (same files the python reader is judged on).
const REPLAY_DIR = join(__dirname, '../../../tests/fixtures/step_replay');
const readFixture = (name: string): Uint8Array =>
  new Uint8Array(readFileSync(join(REPLAY_DIR, name)));

const NEGATIVES: Array<[name: string, code: string]> = [
  ['empty.step', 'empty_file'],
  ['truncated.step', 'missing_exchange_footer'],
  ['syntax_garbage.step', 'syntax_error'],
  ['duplicate_id.step', 'duplicate_entity_id'],
  ['nonfinite_coord.step', 'nonfinite_number'],
  ['missing_length_unit.step', 'missing_length_unit'],
  ['ambiguous_length_unit.step', 'ambiguous_length_unit'],
];

const stepDocument = (data: string): Uint8Array =>
  new TextEncoder().encode(
    [
      'ISO-10303-21;',
      'HEADER;',
      "FILE_DESCRIPTION(('gate test'),'2;1');",
      "FILE_NAME('gate.step','','',(''),(''),'','','');",
      "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 3 1 1 }'));",
      'ENDSEC;',
      'DATA;',
      data,
      'ENDSEC;',
      'END-ISO-10303-21;',
      '',
    ].join('\n'),
  );

const cubeMesh: OcctMeshJson = {
  name: 'solid',
  attributes: {
    position: { array: [0, 0, 0, 10, 0, 0, 10, 10, 0, 0, 10, 0] },
    normal: { array: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1] },
  },
  index: { array: [0, 1, 2, 0, 2, 3] },
};

describe('meshJsonToGeometry (pure conversion)', () => {
  it('builds indexed geometry scaled mm → scene meters', () => {
    const geo = meshJsonToGeometry(cubeMesh);
    expect(geo).toBeInstanceOf(THREE.BufferGeometry);
    const pos = geo.getAttribute('position');
    expect(pos.count).toBe(4);
    expect(pos.getX(1)).toBeCloseTo(10 * MM_TO_SCENE, 6);
    expect(geo.getIndex()!.count).toBe(6);
    expect(geo.getAttribute('normal')).toBeDefined();
    expect(geo.boundingBox).not.toBeNull();
  });

  it('computes normals when absent', () => {
    const noNormals: OcctMeshJson = {
      attributes: cubeMesh.attributes,
      index: cubeMesh.index,
    };
    const geo = meshJsonToGeometry({ ...noNormals, attributes: { position: cubeMesh.attributes.position }, index: cubeMesh.index });
    expect(geo.getAttribute('normal')).toBeDefined();
  });

  it('rejects invalid position data honestly', () => {
    const bad: OcctMeshJson = {
      attributes: { position: { array: [0, 1] } },
      index: { array: [] },
    };
    expect(() => meshJsonToGeometry(bad)).toThrow(/invalid position/i);
  });
});

describe('occtResultToParts (accounting)', () => {
  it('names parts from the product tree and counts triangles', () => {
    const result: OcctResultJson = {
      success: true,
      meshes: [cubeMesh, cubeMesh],
      root: { name: '', meshes: [], children: [{ name: 'Bracket', meshes: [0, 1], children: [] }] },
    };
    const summary = occtResultToParts(result, 'import');
    expect(summary.parts).toHaveLength(2);
    expect(summary.parts[0].name).toBe('Bracket');
    expect(summary.totalTriangles).toBe(4);
    expect(summary.warnings).toEqual([]);
  });

  it('never fabricates parts from an unsuccessful read', () => {
    const summary = occtResultToParts({ success: false, meshes: [], root: { name: '', meshes: [], children: [] } }, 'x');
    expect(summary.parts).toEqual([]);
    expect(summary.warnings[0]).toMatch(/no readable solids/i);
  });

  it('collectMeshNames prefers product-node names', () => {
    const names = collectMeshNames({ name: '', meshes: [], children: [{ name: 'Hub', meshes: [2], children: [] }] });
    expect(names.get(2)).toBe('Hub');
  });
});

describe('looksLikeStep', () => {
  it('accepts ISO-10303-21 payloads and rejects others', () => {
    expect(looksLikeStep(new TextEncoder().encode('ISO-10303-21;\nHEADER;'))).toBe(true);
    expect(looksLikeStep(new TextEncoder().encode('solid ascii\nfacet'))).toBe(false);
  });
});

describe('validateStepStructure (structural gate, fails closed pre-WASM)', () => {
  it('accepts the exact replay fixture and resolves millimetres', () => {
    const gate = validateStepStructure(readFixture('plate_100x60x6_h9.step'));
    expect(gate).toEqual({ unitScaleToMm: 1, linearUnit: 'millimeter' });
  });

  it.each(NEGATIVES)('refuses %s with code %s', (name, code) => {
    let caught: unknown;
    try {
      validateStepStructure(readFixture(name));
    } catch (err) {
      caught = err;
    }
    expect(caught).toBeInstanceOf(StepParseError);
    expect((caught as StepParseError).code).toBe(code);
  });

  it('rejects a bogus (out-of-range) length-unit factor', () => {
    const bogus = stepDocument(
      '#1 = SI_UNIT(.EXA.,.METRE.);\n#2 = GLOBAL_UNIT_ASSIGNED_CONTEXT((#1));\n',
    );
    expect(() => validateStepStructure(bogus)).toThrow(
      expect.objectContaining({ code: 'unsupported_unit_factor' }),
    );
  });

  it('resolves an unambiguous metre file to the meter linear unit', () => {
    const metre = stepDocument(
      '#1 = SI_UNIT($,.METRE.);\n#2 = GLOBAL_UNIT_ASSIGNED_CONTEXT((#1));\n',
    );
    expect(validateStepStructure(metre)).toEqual({
      unitScaleToMm: 1000,
      linearUnit: 'meter',
    });
  });

  it('refuses an empty DATA section with no unit chain', () => {
    const unitless = stepDocument('');
    expect(() => validateStepStructure(unitless)).toThrow(
      expect.objectContaining({ code: 'missing_length_unit' }),
    );
  });
});

describe('parseStepBytes (real WASM + real STEP)', () => {
  it('imports the corpus cube.stp into a valid triangulated part', async () => {
    const cubePath = join(
      __dirname,
      '../../node_modules/occt-import-js/test/testfiles/simple-basic-cube/cube.stp',
    );
    const bytes = new Uint8Array(readFileSync(cubePath));
    const summary = await parseStepBytes(bytes, 'cube');
    expect(summary.parts.length).toBeGreaterThan(0);
    expect(summary.totalTriangles).toBeGreaterThan(0);
    const part = summary.parts[0];
    expect(part.name.toLowerCase()).toContain('cube');
    const pos = part.geometry.getAttribute('position');
    expect(pos.count).toBeGreaterThanOrEqual(24); // triangulated cube => 24 verts typical
    // 100 mm cube scaled to scene units (meters)
    const bbox = part.geometry.boundingBox!;
    expect(bbox.max.x - bbox.min.x).toBeLessThan(1); // not 100 units — mm scaled down
  }, 30000);

  it('refuses every negative fixture with a bounded typed error', async () => {
    for (const [name, code] of NEGATIVES) {
      await expect(parseStepBytes(readFixture(name), name)).rejects.toMatchObject({
        name: 'StepParseError',
        code,
      });
    }
  }, 30000);

  it('a truncated file cannot crash the app; the next valid import succeeds', async () => {
    // F18: bounded refusal, no partial geometry handed back, and the very
    // next import on the same module instance must work.
    await expect(
      parseStepBytes(readFixture('truncated.step'), 'truncated.step'),
    ).rejects.toMatchObject({ code: 'missing_exchange_footer' });

    const summary = await parseStepBytes(
      readFixture('plate_100x60x6_h9.step'),
      'plate_100x60x6_h9.step',
    );
    expect(summary.parts).toHaveLength(1);
    expect(summary.totalTriangles).toBeGreaterThan(0);
    const bbox = summary.parts[0].geometry.boundingBox!;
    // 100 x 60 x 6 mm expressed in scene units (mm * 0.01)
    expect(bbox.max.x - bbox.min.x).toBeCloseTo(100 * MM_TO_SCENE, 6);
    expect(bbox.max.y - bbox.min.y).toBeCloseTo(60 * MM_TO_SCENE, 6);
    expect(bbox.max.z - bbox.min.z).toBeCloseTo(6 * MM_TO_SCENE, 6);
  }, 30000);

  it('a kernel trap becomes a clean refusal and resets the instance (F18)', async () => {
    // Stub kernel whose ReadStepFile throws exactly like occt-import-js does
    // on malformed input (WebAssembly.Exception / non-Error traps).
    __setOcctReaderForTests({
      ReadStepFile() {
        throw new WebAssembly.RuntimeError('simulated OCCT trap');
      },
    });
    const genBeforeTrap = getOcctGeneration();

    await expect(
      parseStepBytes(readFixture('plate_100x60x6_h9.step'), 'trap.step'),
    ).rejects.toMatchObject({ name: 'StepParseError', code: 'reader_trap' });

    // The trap must have dropped the poisoned instance: the next import boots
    // a fresh real kernel and reads the valid fixture end-to-end.
    const summary = await parseStepBytes(
      readFixture('plate_100x60x6_h9.step'),
      'plate_100x60x6_h9.step',
    );
    expect(summary.parts).toHaveLength(1);
    expect(getOcctGeneration()).toBeGreaterThan(genBeforeTrap);
    __setOcctReaderForTests(null);
  }, 30000);
});

describe('STEP producer integrity', () => {
  it('accepts the actual Three.js vertex and index buffers without changing their units in place', () => {
    const raw = new THREE.BoxGeometry(10, 10, 10);
    const source = raw.attributes.position.array;
    const original = Array.from(source);
    const converted = meshJsonToGeometry({
      attributes: { position: { array: source } },
      index: { array: raw.index!.array },
    });
    expect(Array.from(source)).toEqual(original);
    expect(converted.boundingBox!.getSize(new THREE.Vector3()).x).toBeCloseTo(0.01, 7);
    expect(converted.index!.count).toBe(36);
    converted.dispose();
    raw.dispose();
  });

  it.each([[0, 1], [0, 1, 4], [0, -1, 2], [0, 1.5, 2], [0, NaN, 2]])(
    'refuses malformed triangle indices %s %s %s', (...indices) => {
      expect(() => meshJsonToGeometry({ ...cubeMesh, index: { array: indices } })).toThrow(/index/i);
    },
  );

  it('rejects sparse vertices and indices before numeric conversion can fill the holes', () => {
    const vertices = Array.from(cubeMesh.attributes.position.array);
    delete vertices[1];
    const indices = [0, 1, 2];
    delete indices[2];
    expect(() => meshJsonToGeometry({ ...cubeMesh, attributes: { position: { array: vertices } } }))
      .toThrow(/position/i);
    expect(() => meshJsonToGeometry({ ...cubeMesh, index: { array: indices } })).toThrow(/index/i);
  });

  it('refuses overflow in render coordinates', () => {
    const position = { array: [0, 0, 0, 1e100, 0, 0, 0, 1, 0] };
    expect(() => meshJsonToGeometry({ attributes: { position }, index: { array: [0, 1, 2] } }))
      .toThrow(/position/i);
  });

  it('rejects an incomplete multi-body import without publishing a partial assembly', async () => {
    __setOcctReaderForTests({ ReadStepFile: () => ({
      success: true, meshes: [cubeMesh, { ...cubeMesh, index: { array: [0, 1, 42] } }],
    }) });
    try {
      await expect(parseStepBytes(readFixture('plate_100x60x6_h9.step'), 'fixture.step'))
        .rejects.toMatchObject({ code: 'invalid_mesh' });
    } finally {
      __setOcctReaderForTests(null);
    }
  });
});
