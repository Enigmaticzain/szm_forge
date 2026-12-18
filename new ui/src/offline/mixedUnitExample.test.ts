// @vitest-environment node
// Runs in node so the OCCT WASM reader parses the REAL packaged sample
// end-to-end — no mocked geometry — and node:fs can hash the fixture files.
import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import * as THREE from 'three';
import {
  CUBE_EXTENT_SCENE,
  EXAMPLE_PROJECT_NAME,
  EXAMPLE_STEP_SHA256,
  EXAMPLE_STEP_URL,
  IMPORTED_CUBE_MM,
  IMPORTED_CUBE_NAME,
  IMPORTED_CUBE_POSITION,
  MANUAL_BLOCK_MM,
  MANUAL_BLOCK_NAME,
  MANUAL_BLOCK_POSITION,
  buildMixedUnitExample,
  buildManualBlock,
  fetchExampleStepBytes,
  stepBytesToCubePart,
  type ExampleFetch,
} from './mixedUnitExample';
import { MM_TO_SCENE } from './stepImport';
import { decodeProjectFile } from './projectPersistence';
import { toDisplayPart, measureDisplayDistanceMm, setPartPositionMm, resolveLengthUnit } from './viewportUnits';

// new ui/src/offline → repository root is three levels up.
const REPO_ROOT = join(__dirname, '../../..');
const PACKAGED_PATH = join(__dirname, '../../public/examples/szm-cube.step');
const FIXTURE_PATH = join(REPO_ROOT, 'tests/fixtures/metrology/cube_10mm.step');
// The product reader's own corpus cube (100 mm) — a valid STEP that must NOT
// pass the example's 10 mm measurement gate.
const WRONG_SIZE_STEP = join(
  __dirname,
  '../../node_modules/occt-import-js/test/testfiles/simple-basic-cube/cube.stp',
);

const sha256 = (bytes: Uint8Array) => createHash('sha256').update(bytes).digest('hex');

const respondWith = (bytes: Uint8Array | null, status = 200): ExampleFetch => async url => {
  if (url !== EXAMPLE_STEP_URL || !bytes) return { ok: false, status, arrayBuffer: async () => new ArrayBuffer(0) };
  const copy = Uint8Array.from(bytes);
  return { ok: true, status, arrayBuffer: async () => copy.buffer as ArrayBuffer };
};

const packagedBytes = () => new Uint8Array(readFileSync(PACKAGED_PATH));

/** Physical axis extents of a stored body part in millimetres, per its own frame. */
function physicalMm(size: { x: number; y: number; z: number }, frame: 'mm' | 'm') {
  const factor = frame === 'm' ? 1000 : 1;
  return { x: size.x * factor, y: size.y * factor, z: size.z * factor };
}

describe('packaged sample integrity', () => {
  it('matches the recorded SHA-256 and is byte-identical to the owned fixture', () => {
    const packaged = readFileSync(PACKAGED_PATH);
    const fixture = readFileSync(FIXTURE_PATH);
    expect(sha256(packaged)).toBe(EXAMPLE_STEP_SHA256);
    expect(sha256(fixture)).toBe(EXAMPLE_STEP_SHA256);
    expect(packaged.equals(fixture)).toBe(true);
  });

  it('keeps its millimetre source units in the file itself', () => {
    const text = readFileSync(PACKAGED_PATH, 'utf8');
    expect(text).toContain('ISO-10303-21');
    expect(text).toContain('SI_UNIT(.MILLI.,.METRE.)');
  });

  it('is served under the URL the builder fetches', () => {
    expect(EXAMPLE_STEP_URL).toBe('/examples/szm-cube.step');
  });
});

describe('buildMixedUnitExample', () => {
  it('builds a valid v1 project holding a 100 mm block and a 10 mm STEP cube', async () => {
    const { raw, manual, imported } = await buildMixedUnitExample({
      fetchImpl: respondWith(packagedBytes()),
    });
    const decoded = decodeProjectFile(raw);

    // One project, two occurrences, the names the user sees carry the units.
    expect(decoded.project?.projectName).toBe(EXAMPLE_PROJECT_NAME);
    expect(decoded.bodyParts).toHaveLength(2);
    expect(manual.name).toBe(MANUAL_BLOCK_NAME);
    expect(imported.name).toBe(IMPORTED_CUBE_NAME);
    expect(manual.id).not.toBe(imported.id);

    // Manual block: the normal primitive recipe, authored in millimetres.
    expect(manual.type).toBe('box');
    expect(manual.lengthUnit).toBe('mm');
    expect(imported.lengthUnit).toBe('m');
    expect(manual.size).toEqual({ x: MANUAL_BLOCK_MM, y: MANUAL_BLOCK_MM, z: MANUAL_BLOCK_MM });
    const manualPhysical = physicalMm(manual.size, 'mm');
    expect(manualPhysical).toEqual({ x: 100, y: 100, z: 100 });

    // Imported cube: reader output in scene metres. Three.js BoxGeometry is
    // the independent dimension reference (MIT, pinned in REUSE.md).
    expect(imported.type).toBe('custom');
    const geometry = imported.customGeometry!;
    geometry.computeBoundingBox();
    const bbox = geometry.boundingBox!;
    expect((bbox.min.x + bbox.max.x) / 2).toBeCloseTo(0, 8);
    expect((bbox.min.y + bbox.max.y) / 2).toBeCloseTo(0, 8);
    expect((bbox.min.z + bbox.max.z) / 2).toBeCloseTo(0, 8);
    const extent = {
      x: bbox.max.x - bbox.min.x,
      y: bbox.max.y - bbox.min.y,
      z: bbox.max.z - bbox.min.z,
    };
    const reference = new THREE.BoxGeometry(CUBE_EXTENT_SCENE, CUBE_EXTENT_SCENE, CUBE_EXTENT_SCENE);
    reference.computeBoundingBox();
    const refBox = reference.boundingBox!;
    const refExtent = {
      x: refBox.max.x - refBox.min.x,
      y: refBox.max.y - refBox.min.y,
      z: refBox.max.z - refBox.min.z,
    };
    // Both sides are float32-backed, so compare within tessellation noise.
    expect(extent.x).toBeCloseTo(refExtent.x, 8);
    expect(extent.y).toBeCloseTo(refExtent.y, 8);
    expect(extent.z).toBeCloseTo(refExtent.z, 8);
    expect(imported.size).toEqual(extent);
    const cubePhysical = physicalMm(imported.size, 'm');
    expect(cubePhysical.x).toBeCloseTo(10, 5);
    expect(cubePhysical.y).toBeCloseTo(10, 5);
    expect(cubePhysical.z).toBeCloseTo(10, 5);
    expect(MANUAL_BLOCK_MM / IMPORTED_CUBE_MM).toBe(10); // physical 10:1 pair

    // Compare only after projecting both authored frames into metres.
    expect(manual.position).toEqual({ x: -100, y: 0, z: 0 });
    expect(imported.position).toEqual({ x: 0.1, y: 0, z: 0 });
    expect(measureDisplayDistanceMm(toDisplayPart(manual), toDisplayPart(imported))).toBeCloseTo(200, 8);
    expect(toDisplayPart(manual).position.x + toDisplayPart(manual).size.x / 2)
      .toBeLessThan(toDisplayPart(imported).position.x - toDisplayPart(imported).size.x / 2);
    expect(setPartPositionMm(imported, { x: 150, y: 0, z: 0 }).position.x).toBeCloseTo(0.15, 12);

    // The decoded copy preserves IDs, positions, sizes and geometry.
    const decodedManual = decoded.bodyParts.find(part => part.id === manual.id)!;
    const decodedImported = decoded.bodyParts.find(part => part.id === imported.id)!;
    expect(decodedManual.lengthUnit).toBe('mm');
    expect(decodedImported.lengthUnit).toBe('m');
    expect(decodedManual.position).toEqual(manual.position);
    expect(decodedManual.size).toEqual(manual.size);
    expect(decodedImported.position).toEqual(imported.position);
    expect(decodedImported.size).toEqual(imported.size);
    // The codec turns the stored geometry JSON back into live geometry.
    expect(decodedImported.customGeometry).toBeInstanceOf(THREE.BufferGeometry);
  }, 30_000);

  it('mints fresh occurrence IDs on every open and never touches the sample', async () => {
    const before = sha256(packagedBytes());
    const first = await buildMixedUnitExample({ fetchImpl: respondWith(packagedBytes()) });
    const second = await buildMixedUnitExample({ fetchImpl: respondWith(packagedBytes()) });

    expect(first.manual.id).not.toBe(second.manual.id);
    expect(first.imported.id).not.toBe(second.imported.id);
    expect(sha256(packagedBytes())).toBe(before);

    // Everything except occurrence IDs and the save timestamp is identical —
    // the sample content itself is immutable across opens.
    const stripVolatile = (raw: string) => {
      const doc = JSON.parse(raw);
      doc.savedAt = 0;
      for (const part of doc.bodyParts) {
        delete part.id;
        // THREE assigns a random UUID per geometry instance on every build.
        if (part.customGeometryJson) delete part.customGeometryJson.uuid;
      }
      return doc;
    };
    expect(stripVolatile(first.raw)).toEqual(stripVolatile(second.raw));
  }, 30_000);

  it('refuses a missing sample without producing a project', async () => {
    await expect(
      buildMixedUnitExample({ fetchImpl: respondWith(null, 404) }),
    ).rejects.toThrow(/HTTP 404/);
  });

  it('refuses corrupt bytes that are not a STEP file', async () => {
    const junk = new TextEncoder().encode('definitely not a STEP payload');
    await expect(
      buildMixedUnitExample({ fetchImpl: respondWith(junk) }),
    ).rejects.toThrow(/ISO-10303-21/);
  });

  it('refuses a valid STEP that does not measure the promised 10 mm', async () => {
    const wrongSize = new Uint8Array(readFileSync(WRONG_SIZE_STEP));
    await expect(stepBytesToCubePart(wrongSize, 'occ_probe')).rejects.toThrow(/expected 10 mm/);
  }, 30_000);

  it('rejects a fetch that fails at the network layer', async () => {
    await expect(
      buildMixedUnitExample({
        fetchImpl: async () => {
          throw new TypeError('Failed to fetch');
        },
      }),
    ).rejects.toThrow(/Example STEP unavailable: Failed to fetch/);
  });
});

describe('fetchExampleStepBytes', () => {
  it('returns the packaged bytes when the server serves the real file', async () => {
    const bytes = await fetchExampleStepBytes(respondWith(packagedBytes()));
    expect(sha256(bytes)).toBe(EXAMPLE_STEP_SHA256);
  });
});

describe('stepBytesToCubePart', () => {
  it('measures the owned sample as the 10 mm cube through the real reader', async () => {
    const part = await stepBytesToCubePart(packagedBytes(), 'occ_probe');
    expect(part.name).toBe(IMPORTED_CUBE_NAME);
    expect(part.type).toBe('custom');
    // Source frame after the reader's mm → m conversion: 0.01 scene units.
    expect(part.size.x).toBeCloseTo(10 * MM_TO_SCENE, 8);
    expect(part.size.y).toBeCloseTo(10 * MM_TO_SCENE, 8);
    expect(part.size.z).toBeCloseTo(10 * MM_TO_SCENE, 8);
    expect(part.position).toEqual({ ...IMPORTED_CUBE_POSITION });
  }, 30_000);
});

describe('buildManualBlock', () => {
  it('follows the normal primitive recipe', () => {
    const block = buildManualBlock('occ_manual_probe');
    expect(block).toEqual({
      id: 'occ_manual_probe',
      name: MANUAL_BLOCK_NAME,
      type: 'box',
      lengthUnit: 'mm',
      position: { ...MANUAL_BLOCK_POSITION },
      size: { x: 100, y: 100, z: 100 },
      bendAngle: 0,
    });
  });
});

it('keeps genuinely untagged documents unknown', () => {
  expect(resolveLengthUnit({})).toEqual({ unit: 'm', known: false });
});
