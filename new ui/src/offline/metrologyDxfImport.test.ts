// @vitest-environment node
/**
 * Product check for assignment 006 against the independent assignment 002 pack.
 *
 * The metrology DXFs (tests/fixtures/metrology) were authored separately from
 * the importer and its own fixtures. Reading them through the production
 * importer must give the oracle's physical sizes: 10 mm, 100 mm and 1 inch
 * (25.4 mm), at the authored position (0,0) with the expected areas.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { parseDxfBytes, profileExtents } from './dxfImport';

const METROLOGY = join(__dirname, '..', '..', '..', 'tests', 'fixtures', 'metrology');

const CASES: ReadonlyArray<[file: string, edgeMm: number, areaMm2: number]> = [
  ['square_10mm.dxf', 10, 100],
  ['square_100mm.dxf', 100, 10_000],
  ['square_1inch.dxf', 25.4, 645.16],
];

function polygonArea(points: [number, number][]): number {
  let twice = 0;
  for (let i = 0; i < points.length; i += 1) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[(i + 1) % points.length];
    twice += x1 * y2 - x2 * y1;
  }
  return Math.abs(twice) / 2;
}

describe('assignment 002 metrology DXFs through the production importer', () => {
  for (const [file, edgeMm, areaMm2] of CASES) {
    it(`${file} imports as a ${edgeMm} mm square`, () => {
      const parsed = parseDxfBytes(new Uint8Array(readFileSync(join(METROLOGY, file))), file);
      expect(parsed.profiles).toHaveLength(1);
      const points = parsed.profiles[0].points;
      const extents = profileExtents(points);
      expect(extents.width).toBeCloseTo(edgeMm, 6);
      expect(extents.height).toBeCloseTo(edgeMm, 6);
      expect(extents.minX).toBeCloseTo(0, 6);
      expect(extents.minY).toBeCloseTo(0, 6);
      // Closed profiles may repeat the first vertex; the shoelace area is unaffected.
      expect(polygonArea(points)).toBeCloseTo(areaMm2, 4);
    });
  }

  it('keeps 10 mm and 100 mm distinct (F01 collapsed them to one viewport size)', () => {
    const size = (file: string) => profileExtents(
      parseDxfBytes(new Uint8Array(readFileSync(join(METROLOGY, file))), file).profiles[0].points,
    ).width;
    expect(size('square_100mm.dxf') / size('square_10mm.dxf')).toBeCloseTo(10, 9);
  });
});
