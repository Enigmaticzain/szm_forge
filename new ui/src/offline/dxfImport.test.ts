// @vitest-environment node
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  DxfImportError,
  DxfUnitsRequiredError,
  exportDxfR12,
  parseDxfBytes,
  parseDxfText,
  profileExtents,
  profileToSketch,
  type DxfProfile,
} from './dxfImport';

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

/** Edge lengths of a closed square profile, measured from the segment list. */
function edgeLengths(points: [number, number][], closed: boolean): number[] {
  const lengths: number[] = [];
  for (let i = 0; i < points.length - 1; i++) {
    lengths.push(Math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]));
  }
  if (closed && points.length > 1) {
    const a = points[points.length - 1];
    const b = points[0];
    lengths.push(Math.hypot(b[0] - a[0], b[1] - a[1]));
  }
  return lengths;
}

describe('parseDxfText', () => {
  it('parses a closed LWPOLYLINE in mm', () => {
    const r = parseDxfText(dxf(CLOSED_SQUARE));
    expect(r.units).toBe('mm');
    expect(r.profiles).toHaveLength(1);
    expect(r.profiles[0].closed).toBe(true);
    expect(r.profiles[0].points[0]).toEqual([10, 20]);
    expect(r.warnings).toEqual([]);
    expect(r.unitInfo.source).toBe('declared');
    expect(r.unitInfo.unit).toBe('mm');
    expect(r.unitInfo.scaleToMm).toBe(1);
  });

  it('scales $INSUNITS=1 (inches) into millimetres exactly', () => {
    const inchRows: [number | string, string][] = CLOSED_SQUARE.map(
      ([c, v]) => (String(c).trim() === '70' && v === '4' ? [c, '1'] as [number | string, string] : [c, v]),
    );
    const r = parseDxfText(dxf(inchRows));
    expect(r.unitInfo.unit).toBe('in');
    expect(r.unitInfo.source).toBe('declared');
    expect(r.unitInfo.scaleToMm).toBe(25.4);
    expect(r.profiles[0].points[0][0]).toBeCloseTo(10 * 25.4, 9);
    expect(r.profiles[0].points[0][1]).toBeCloseTo(20 * 25.4, 9);
    // 100 drawing units at 1 inch/unit = 2540 mm, exactly
    expect(r.profiles[0].points[1][0] - r.profiles[0].points[0][0]).toBeCloseTo(2540, 6);
  });

  it('records an explicit assumption when $INSUNITS is absent', () => {
    const rows = [...CLOSED_SQUARE.slice(0, 2), ...CLOSED_SQUARE.slice(4)] as [number | string, string][];
    const r = parseDxfText(dxf(rows));
    expect(r.profiles[0].points[0]).toEqual([10, 20]);
    expect(r.warnings.some(w => /assuming millimetres/i.test(w))).toBe(true);
    expect(r.unitInfo.source).toBe('assumed');
    expect(r.unitInfo.reason).toBe('insunits-missing');
    expect(r.unitInfo.insunits).toBeNull();
    expect(r.unitInfo.scaleToMm).toBe(1);
  });

  it('treats $INSUNITS=0 as unitless and flags it', () => {
    const rows: [number | string, string][] = CLOSED_SQUARE.map(
      ([c, v]) => (String(c).trim() === '70' && v === '4' ? [c, '0'] as [number | string, string] : [c, v]),
    );
    const r = parseDxfText(dxf(rows));
    expect(r.unitInfo.source).toBe('assumed');
    expect(r.unitInfo.reason).toBe('insunits-unitless');
    expect(r.warnings.some(w => /unitless/i.test(w))).toBe(true);
  });

  it('flags an unsupported $INSUNITS code instead of silently converting', () => {
    const rows: [number | string, string][] = CLOSED_SQUARE.map(
      ([c, v]) => (String(c).trim() === '70' && v === '4' ? [c, '999'] as [number | string, string] : [c, v]),
    );
    const r = parseDxfText(dxf(rows));
    expect(r.unitInfo.source).toBe('assumed');
    expect(r.unitInfo.reason).toBe('insunits-unsupported');
    expect(r.warnings.some(w => /not recognised/i.test(w))).toBe(true);
  });

  it('honours a caller-supplied unit when the header has none', () => {
    const rows = [...CLOSED_SQUARE.slice(0, 2), ...CLOSED_SQUARE.slice(4)] as [number | string, string][];
    const r = parseDxfText(dxf(rows), 'unitless.dxf', { units: 'in' });
    expect(r.unitInfo.source).toBe('override');
    expect(r.unitInfo.scaleToMm).toBe(25.4);
    expect(r.profiles[0].points[0][0]).toBeCloseTo(254, 9);
    expect(r.warnings.some(w => /requested unit/i.test(w))).toBe(true);
  });

  it('never lets a caller override a unit the file declared', () => {
    const r = parseDxfText(dxf(CLOSED_SQUARE), 'mm.dxf', { units: 'in' });
    expect(r.unitInfo.source).toBe('declared');
    expect(r.unitInfo.unit).toBe('mm');
    expect(r.profiles[0].points[0]).toEqual([10, 20]);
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

  it('warns instead of pretending bulged segments are flat', () => {
    const rows: [number | string, string][] = [
      ['  9', '$INSUNITS'], [' 70', '4'],
      ['  0', 'SECTION'], ['  2', 'ENTITIES'],
      ['  0', 'LWPOLYLINE'], [' 90', '2'], [' 70', '0'],
      [' 10', '0'], [' 20', '0'], [' 42', '0.5'],
      [' 10', '50'], [' 20', '0'],
      ['  0', 'ENDSEC'],
    ];
    const r = parseDxfText(dxf(rows));
    expect(r.warnings.some(w => /bulge/i.test(w))).toBe(true);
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

describe('DxfUnitsRequiredError', () => {
  it('is exported and constructible for callers that prefer exceptions', () => {
    const error = new DxfUnitsRequiredError('a.dxf', 0, null, 'insunits-unitless');
    expect(error).toBeInstanceOf(DxfImportError);
    expect(error.message).toMatch(/choose the drawing unit/i);
  });
});

describe('profileToSketch — physical dimensions (F01)', () => {
  it('keeps authored millimetres: no viewport multiplication', () => {
    const r = parseDxfText(dxf(CLOSED_SQUARE));
    const { segments, extents } = profileToSketch(r.profiles[0]);
    expect(segments).toHaveLength(4);
    expect(extents.width).toBeCloseTo(100, 9);
    expect(extents.height).toBeCloseTo(100, 9);
    // authored coordinates preserved exactly by default
    expect(segments[0]).toEqual({ p1: [10, 20], p2: [110, 20] });
    expect(segments[3].p2).toEqual(segments[0].p1);
    for (const length of edgeLengths(r.profiles[0].points, true)) expect(length).toBeCloseTo(100, 9);
  });

  it('reports the same 100 mm edge regardless of any display size', () => {
    // The old signature took viewportWmm/viewportHmm and returned 168 mm edges
    // for every input. The conversion has no display inputs at all now.
    const r = parseDxfText(dxf(CLOSED_SQUARE));
    const a = profileToSketch(r.profiles[0]);
    const b = profileToSketch(r.profiles[0], { origin: 'centroid' });
    for (const segment of [...a.segments, ...b.segments]) {
      expect(Math.hypot(segment.p2[0] - segment.p1[0], segment.p2[1] - segment.p1[1])).toBeCloseTo(100, 9);
    }
    expect(a.extents.width).toBeCloseTo(100, 9);
    expect(b.extents.width).toBeCloseTo(100, 9);
    expect(b.extents.height).toBeCloseTo(100, 9);
  });

  it('centroid origin recentres but preserves lengths and is invertible', () => {
    const r = parseDxfText(dxf(CLOSED_SQUARE));
    const { segments, transform } = profileToSketch(r.profiles[0], { origin: 'centroid' });
    const xs = segments.flatMap(s => [s.p1[0], s.p2[0]]);
    expect(Math.max(...xs)).toBeCloseTo(50, 9);
    expect(Math.min(...xs)).toBeCloseTo(-50, 9);
    // re-export path: every sketch point maps back to the authored coordinate
    expect(transform.toAuthored(segments[0].p1)).toEqual([10, 20]);
    expect(transform.toSketch([10, 20])).toEqual(segments[0].p1);
    expect(transform.scaleToMm).toBe(1);
  });

  it('leaves open polylines without a closing segment', () => {
    const r = parseDxfText(dxf([
      ['  9', '$INSUNITS'], [' 70', '4'],
      ['  0', 'SECTION'], ['  2', 'ENTITIES'],
      ['  0', 'LWPOLYLINE'], [' 70', '0'],
      [' 10', '0'], [' 20', '0'], [' 10', '40'], [' 20', '0'], [' 10', '40'], [' 20', '30'],
      ['  0', 'ENDSEC'],
    ]));
    const { segments } = profileToSketch(r.profiles[0]);
    expect(segments).toHaveLength(2);
  });
});

describe('profileExtents', () => {
  it('measures authored extents without translating them', () => {
    const e = profileExtents([[2, 3], [3, 3], [3, 4], [2, 4]]);
    expect(e).toMatchObject({ minX: 2, minY: 3, maxX: 3, maxY: 4, width: 1, height: 1 });
  });
});

describe('exportDxfR12 — round-trip regression', () => {
  it('re-reads a millimetre profile at the same physical size', () => {
    const profiles: DxfProfile[] = [{
      points: [[0, 0], [100, 0], [100, 60], [0, 60]],
      closed: true,
    }];
    const text = exportDxfR12(profiles, 'mm');
    const r = parseDxfText(text, 'roundtrip.dxf');
    expect(r.unitInfo.unit).toBe('mm');
    expect(r.profiles[0].points).toEqual(profiles[0].points);
  });

  it('re-reads an inch-authored profile back at 25.4 mm per unit', () => {
    const profiles: DxfProfile[] = [{ points: [[0, 0], [25.4, 0], [25.4, 25.4]], closed: true }];
    const text = exportDxfR12(profiles, 'in');
    const r = parseDxfText(text, 'roundtrip-inch.dxf');
    expect(r.unitInfo.unit).toBe('in');
    expect(r.profiles[0].points[1][0]).toBeCloseTo(25.4, 9);
  });
});
