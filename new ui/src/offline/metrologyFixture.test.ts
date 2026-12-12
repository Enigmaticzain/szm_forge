// @vitest-environment node
// Consumer-side checks: read the committed independent fixture, never import
// its generator. Optional SZM_METROLOGY_USD_OUT exports the real UI USDA for
// the external OpenUSD oracle (no output written during regular unit tests).
import { describe, expect, it } from 'vitest';
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import * as THREE from 'three';
import { parseDxfText } from './dxfImport';
import { parseStepBytes } from './stepImport';
import { sceneToUsda } from './usdExport';

const fixtures = join(__dirname, '../../../tests/fixtures/metrology');

describe('external metrology pack consumed by the shipped UI import/export paths', () => {
  it.each([
    ['square_10mm.dxf', 10],
    ['square_100mm.dxf', 100],
    ['square_1inch.dxf', 25.4],
  ])('imports %s and measures its metric side', (name, side) => {
    const parsed = parseDxfText(readFileSync(join(fixtures, name), 'utf8'), name);
    expect(parsed.warnings).toEqual([]);
    expect(parsed.profiles).toHaveLength(1);
    const p = parsed.profiles[0];
    expect(p.closed).toBe(true);
    expect(Math.max(...p.points.map(x => x[0])) - Math.min(...p.points.map(x => x[0]))).toBeCloseTo(side, 6);
  });

  it('imports a real 10 mm AP214 solid through the OCCT WASM path', async () => {
    const data = new Uint8Array(readFileSync(join(fixtures, 'cube_10mm.step')));
    const result = await parseStepBytes(data, 'cube_10mm');
    expect(result.warnings).toEqual([]);
    expect(result.parts).toHaveLength(1);
    const bb = result.parts[0].geometry.boundingBox!;
    expect(bb.max.x - bb.min.x).toBeCloseTo(0.01, 6); // scene units are metres
    expect(bb.max.y - bb.min.y).toBeCloseTo(0.01, 6);
    expect(bb.max.z - bb.min.z).toBeCloseTo(0.01, 6);
  });

  it('exports 100 mm of actual UI geometry for an optional OpenUSD cross-check', () => {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute([
      0, 0, 0, 0.1, 0, 0, 0.1, 0.1, 0, 0, 0.1, 0,
    ], 3));
    geometry.setIndex([0, 1, 2, 0, 2, 3]);
    const exported = sceneToUsda([{
      id: 'reference-square', name: 'Square_100mm', type: 'custom',
      position: { x: 0, y: 0, z: 0 }, size: { x: 0.1, y: 0.1, z: 0 }, customGeometry: geometry,
    }], { units: 'm' });
    expect(exported.partCount).toBe(1);
    expect(exported.triangleCount).toBe(2);
    expect(exported.usda).toContain('metersPerUnit = 1');
    if (process.env.SZM_METROLOGY_USD_OUT) {
      writeFileSync(process.env.SZM_METROLOGY_USD_OUT, exported.usda);
    }
  });
});
