// @vitest-environment node
/**
 * Fixture acceptance for assignment 006 / F01.
 *
 * These tests read the committed DXF fixtures (tests/fixtures/dxf) and assert
 * the physical values printed in that folder's README, so the documented table
 * cannot drift away from what the production importer produces.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { parseDxfBytes, profileExtents, profileToSketch } from './dxfImport';

const FIXTURES = join(__dirname, '..', '..', 'tests', 'fixtures', 'dxf');

function load(name: string): Uint8Array {
  return new Uint8Array(readFileSync(join(FIXTURES, name)));
}

function edgeLengthsMm(bytes: Uint8Array, fileName: string, origin: 'authored' | 'centroid' = 'authored'): number[] {
  const parsed = parseDxfBytes(bytes, fileName);
  const { segments } = profileToSketch(parsed.profiles[0], { origin });
  return segments.map(seg => Math.hypot(seg.p2[0] - seg.p1[0], seg.p2[1] - seg.p1[1]));
}

describe('DXF fixture pack', () => {
  it('square-10mm.dxf measures a 10 mm edge in both origins', () => {
    for (const origin of ['authored', 'centroid'] as const) {
      const lengths = edgeLengthsMm(load('square-10mm.dxf'), 'square-10mm.dxf', origin);
      expect(lengths).toHaveLength(4);
      for (const length of lengths) expect(length).toBeCloseTo(10, 9);
    }
  });

  it('square-100mm.dxf measures a 100 mm edge in both origins', () => {
    for (const origin of ['authored', 'centroid'] as const) {
      const lengths = edgeLengthsMm(load('square-100mm.dxf'), 'square-100mm.dxf', origin);
      expect(lengths).toHaveLength(4);
      for (const length of lengths) expect(length).toBeCloseTo(100, 9);
    }
  });

  it('keeps the 10 mm and 100 mm drawings distinct (the F01 defect collapsed both to 168 mm)', () => {
    const ten = parseDxfBytes(load('square-10mm.dxf'), 'square-10mm.dxf');
    const hundred = parseDxfBytes(load('square-100mm.dxf'), 'square-100mm.dxf');
    const tenExtents = profileExtents(ten.profiles[0].points);
    const hundredExtents = profileExtents(hundred.profiles[0].points);
    expect(tenExtents.width).toBeCloseTo(10, 9);
    expect(hundredExtents.width).toBeCloseTo(100, 9);
    expect(hundredExtents.width / tenExtents.width).toBeCloseTo(10, 9);
  });

  it('square-1inch.dxf measures 25.400 mm within 0.01 mm', () => {
    const parsed = parseDxfBytes(load('square-1inch.dxf'), 'square-1inch.dxf');
    expect(parsed.unitInfo.unit).toBe('in');
    expect(parsed.unitInfo.source).toBe('declared');
    const extents = profileExtents(parsed.profiles[0].points);
    expect(Math.abs(extents.width - 25.4)).toBeLessThan(0.01);
    expect(Math.abs(extents.height - 25.4)).toBeLessThan(0.01);
    for (const length of edgeLengthsMm(load('square-1inch.dxf'), 'square-1inch.dxf')) {
      expect(Math.abs(length - 25.4)).toBeLessThan(0.01);
    }
    // authored coordinates are preserved at the declared scale
    expect(parsed.profiles[0].points[0]).toEqual([2 * 25.4, 3 * 25.4]);
  });

  it('records the unitless fixture as an assumption, never as fact', () => {
    const parsed = parseDxfBytes(load('square-1inch-unitless.dxf'), 'square-1inch-unitless.dxf');
    expect(parsed.unitInfo.source).toBe('assumed');
    expect(parsed.unitInfo.reason).toBe('insunits-unitless');
    expect(parsed.warnings.some(w => /unitless/i.test(w))).toBe(true);
  });

  it('reads the unitless fixture as 25.4 mm once the user chooses inches', () => {
    const parsed = parseDxfBytes(load('square-1inch-unitless.dxf'), 'square-1inch-unitless.dxf', { units: 'in' });
    expect(parsed.unitInfo.source).toBe('override');
    expect(parsed.unitInfo.scaleToMm).toBe(25.4);
    const extents = profileExtents(parsed.profiles[0].points);
    expect(Math.abs(extents.width - 25.4)).toBeLessThan(0.01);
  });
});
