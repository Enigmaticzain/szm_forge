// @vitest-environment node
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { DxfImportError, parseDxfBytes, parseDxfText, profileToSketchSegments } from './dxfImport';

/** Fixture sheets exported by cad_service /cad/drawing/export (plan 9.001). */
const sheetPath = (name: string) =>
  fileURLToPath(new URL(`../../../tests/fixtures/drawing/${name}`, import.meta.url));

/** Assemble an ASCII DXF from raw (code, value) rows. */
function dxf(rows: [number | string, string][]): string {
  return rows.map(([c, v]) => `${String(typeof c === 'number' ? c : c.toString()).padStart(3, ' ')}\n${v}`).join('\n') + '\n  0\nEOF\n';
}

const CLOSED_SQUARE: [number | string, string][] = [
  ['  9', '$ACADVER'], ['  1', 'AC1009'],
  ['  9', '$INSUNITS'], [' 70', '4'], // mm
  ['  0', 'SECTION'], ['  2', 'ENTITIES'],
  ['  0', 'LWPOLYLINE'],
  [' 90', '4'], [' 70', '1'], // closed
  [' 10', '10'], [' 20', '20'],
  [' 10', '110'], [' 20', '20'],
  [' 10', '110'], [' 20', '120'],
  [' 10', '10'], [' 20', '120'],
  ['  0', 'ENDSEC'],
];

describe('parseDxfText', () => {
  it('parses a closed LWPOLYLINE in mm', () => {
    const r = parseDxfText(dxf(CLOSED_SQUARE));
    expect(r.units).toBe('mm');
    expect(r.profiles).toHaveLength(1);
    expect(r.profiles[0].closed).toBe(true);
    expect(r.profiles[0].points[0]).toEqual([10, 20]);
    expect(r.warnings).toEqual([]);
  });

  it('scales $INSUNITS=1 (inches) into millimetres', () => {
    const rows = CLOSED_SQUARE.map(([c, v]) =>
      c === 70 && v === '4' && String(c) === ' 70' ? [c, v] : [c, v],
    ) as [number | string, string][];
    const inchRows: [number | string, string][] = rows.map(([c, v], i) =>
      i === 3 ? [' 70', '1'] : [c, v],
    );
    const r = parseDxfText(dxf(inchRows));
    expect(r.profiles[0].points[0][0]).toBeCloseTo(10 * 25.4, 5);
    expect(r.profiles[0].points[0][1]).toBeCloseTo(20 * 25.4, 5);
  });

  it('warns when $INSUNITS is absent and assumes mm', () => {
    const rows = [...CLOSED_SQUARE.slice(0, 2), ...CLOSED_SQUARE.slice(4)] as [number | string, string][];
    const r = parseDxfText(dxf(rows));
    expect(r.profiles[0].points[0]).toEqual([10, 20]);
    expect(r.warnings.some(w => /assuming millimetres/i.test(w))).toBe(true);
  });

  it('parses classic POLYLINE/VERTEX/SEQEND (open)', () => {
    const rows: [number | string, string][] = [
      ['  9', '$INSUNITS'], [' 70', '4'],
      ['  0', 'SECTION'], ['  2', 'ENTITIES'],
      ['  0', 'POLYLINE'], [' 70', '0'],
      ['  0', 'VERTEX'], [' 10', '0'], [' 20', '0'],
      ['  0', 'VERTEX'], [' 10', '50'], [' 20', '0'],
      ['  0', 'VERTEX'], [' 10', '50'], [' 20', '30'],
      ['  0', 'SEQEND'],
      ['  0', 'ENDSEC'],
    ];
    const r = parseDxfText(dxf(rows));
    expect(r.profiles[0].closed).toBe(false);
    expect(r.profiles[0].points).toEqual([[0, 0], [50, 0], [50, 30]]);
  });

  it('throws an honest error for a file with no polylines', () => {
    const rows: [number | string, string][] = [
      ['  0', 'SECTION'], ['  2', 'ENTITIES'],
      ['  0', 'CIRCLE'], [' 10', '0'], [' 20', '0'], [' 40', '25'],
      ['  0', 'ENDSEC'],
    ];
    expect(() => parseDxfText(dxf(rows))).toThrowError(/no planar polylines/i);
  });

  it('warns when unsupported curve entities are skipped', () => {
    const rows: [number | string, string][] = [
      ...CLOSED_SQUARE.slice(0, 6), // header + SECTION ENTITIES
      ['  0', 'SPLINE'], [' 70', '8'],
      ...CLOSED_SQUARE.slice(6),
    ];
    const r = parseDxfText(dxf(rows as [number | string, string][]));
    expect(r.warnings.some(w => /spline/i.test(w))).toBe(true);
    expect(r.profiles).toHaveLength(1);
  });

  it('orders largest profile first and warns about extras', () => {
    const small: [number | string, string][] = [
      ['  0', 'LWPOLYLINE'], [' 70', '1'],
      [' 10', '0'], [' 20', '0'], [' 10', '1'], [' 20', '0'], [' 10', '1'], [' 20', '1'],
    ];
    const rows = [...CLOSED_SQUARE.slice(0, 6), ...small, ...CLOSED_SQUARE.slice(6)] as [number | string, string][];
    const r = parseDxfText(dxf(rows));
    expect(r.profiles).toHaveLength(2);
    expect(r.profiles[0].points[0]).toEqual([10, 20]); // the big profile comes first
    expect(r.warnings.some(w => /2 profiles/i.test(w))).toBe(true);
  });
});

describe('dimensioned drawing sheet readback (9.001)', () => {
  it('reopens the exported 1:1 plate sheet: units, views, hole and dimensions', () => {
    const text = readFileSync(sheetPath('plate_100x60x6.dxf'), 'utf8');
    const r = parseDxfText(text, 'plate_100x60x6.dxf');
    expect(r.units).toBe('mm');
    expect(r.warnings.some(w => /assuming millimetres/i.test(w))).toBe(false);

    // real model measurements read back from group 42, sorted for comparison
    const measurements = r.dimensions
      .map(d => d.measurement)
      .filter((m): m is number => m !== null)
      .sort((a, b) => a - b);
    expect(measurements).toEqual([6, 9, 30, 50, 60, 100]);
    expect(r.dimensions.every(d => d.layer === 'DIMENSIONS')).toBe(true);
    const diameter = r.dimensions.find(d => d.dimtype === 3);
    expect(diameter?.measurement).toBe(9);

    // central hole circle: ⌀9 at (50, 30)
    expect(r.circles).toHaveLength(1);
    expect(r.circles[0].center[0]).toBeCloseTo(50, 6);
    expect(r.circles[0].center[1]).toBeCloseTo(30, 6);
    expect(2 * r.circles[0].radius).toBeCloseTo(9, 6);

    // top view 100 × 60 and side silhouette 100 × 6 (largest profiles first)
    const bbox = (pts: [number, number][]) => {
      const xs = pts.map(p => p[0]);
      const ys = pts.map(p => p[1]);
      return [Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)];
    };
    expect(bbox(r.profiles[0].points)).toEqual([100, 60]);
    expect(bbox(r.profiles[1].points)).toEqual([100, 6]);
    expect(r.warnings.some(w => /profiles found/i.test(w))).toBe(true);
  });

  it('reopens the 10 mm bore sheet after the edit: ⌀9 is gone, ⌀10 present', () => {
    const text = readFileSync(sheetPath('plate_100x60x6_hole10.dxf'), 'utf8');
    const r = parseDxfText(text, 'plate_100x60x6_hole10.dxf');
    const measurements = r.dimensions
      .map(d => d.measurement)
      .filter((m): m is number => m !== null);
    expect(measurements).toContain(10);
    expect(measurements).not.toContain(9);
    expect(2 * r.circles[0].radius).toBeCloseTo(10, 6);
  });

  it('keeps the real measurement on a 1:2 sheet while geometry is half size', () => {
    const rows: [number | string, string][] = [
      ['  9', '$INSUNITS'], [' 70', '4'],
      ['  0', 'SECTION'], ['  2', 'ENTITIES'],
      ['  0', 'LWPOLYLINE'], [' 90', '4'], [' 70', '1'],
      [' 10', '0'], [' 20', '0'], [' 10', '50'], [' 20', '0'],
      [' 10', '50'], [' 20', '30'], [' 10', '0'], [' 20', '30'],
      ['  0', 'DIMENSION'], ['  8', 'DIMENSIONS'], [' 70', '0'],
      [' 10', '0'], [' 20', '30'], [' 11', '0'], [' 21', '30'],
      ['  1', '100'], [' 42', '100'],
      ['  0', 'ENDSEC'],
    ];
    const r = parseDxfText(dxf(rows));
    expect(r.dimensions).toHaveLength(1);
    expect(r.dimensions[0].measurement).toBe(100); // group 42 = real size
    expect(r.dimensions[0].text).toBe('100');
    expect(r.dimensions[0].dimtype).toBe(0);
    const xs = r.profiles[0].points.map(p => p[0]);
    expect(Math.max(...xs)).toBe(50); // drawn at 1:2
  });

  it('scales dimension measurements with $INSUNITS like every other value', () => {
    const rows: [number | string, string][] = [
      ['  9', '$INSUNITS'], [' 70', '1'], // inches
      ['  0', 'SECTION'], ['  2', 'ENTITIES'],
      ['  0', 'LWPOLYLINE'], [' 90', '3'], [' 70', '1'],
      [' 10', '0'], [' 20', '0'], [' 10', '4'], [' 20', '0'], [' 10', '4'], [' 20', '1'],
      ['  0', 'DIMENSION'], [' 42', '4'], [' 70', '0'], ['  1', ''],
      ['  0', 'ENDSEC'],
    ];
    const r = parseDxfText(dxf(rows));
    expect(r.dimensions[0].measurement).toBeCloseTo(4 * 25.4, 6);
  });
});

describe('parseDxfBytes', () => {
  it('rejects binary DXF honestly', () => {
    const bytes = new TextEncoder().encode('AutoCAD Binary DXF\r\n\x1a\x00garbage');
    expect(() => parseDxfBytes(bytes, 'bin.dxf')).toThrowError(DxfImportError);
    expect(() => parseDxfBytes(bytes, 'bin.dxf')).toThrowError(/Binary DXF/);
  });

  it('decodes ascii text bytes', () => {
    const r = parseDxfBytes(new TextEncoder().encode(dxf(CLOSED_SQUARE)));
    expect(r.profiles).toHaveLength(1);
  });
});

describe('profileToSketchSegments', () => {
  it('recentres, keeps mm scale ratio, closes the loop, preserves handedness', () => {
    const r = parseDxfText(dxf(CLOSED_SQUARE));
    const segs = profileToSketchSegments(r.profiles[0], 360, 240); // 0.7*240/100 = 1.68 scale
    expect(segs).toHaveLength(4);
    // square is 100x100mm centred at (60,70) → span s=(0.7*240/100)=1.68 → 168x168mm centred 0,0
    const xs = segs.flatMap(s => [s.p1[0], s.p2[0]]);
    const ys = segs.flatMap(s => [s.p1[1], s.p2[1]]);
    expect(Math.max(...xs)).toBeCloseTo(84, 3);
    expect(Math.min(...xs)).toBeCloseTo(-84, 3);
    expect(Math.max(...ys)).toBeCloseTo(84, 3);
    expect(Math.min(...ys)).toBeCloseTo(-84, 3);
    // closed loop: last segment returns to first point
    expect(segs[3].p2).toEqual(segs[0].p1);
    // no y-flip: first DXF point (10,20) → model (−84,−84) — bottom-left stays bottom-left
    expect(segs[0].p1[0]).toBeCloseTo(-84, 3);
    expect(segs[0].p1[1]).toBeCloseTo(-84, 3);
  });

  it('leaves open polylines without a closing segment', () => {
    const r = parseDxfText(dxf([
      ['  9', '$INSUNITS'], [' 70', '4'],
      ['  0', 'SECTION'], ['  2', 'ENTITIES'],
      ['  0', 'LWPOLYLINE'], [' 70', '0'],
      [' 10', '0'], [' 20', '0'], [' 10', '40'], [' 20', '0'], [' 10', '40'], [' 20', '30'],
      ['  0', 'ENDSEC'],
    ]));
    const segs = profileToSketchSegments(r.profiles[0], 360, 240);
    expect(segs).toHaveLength(2);
  });
});
