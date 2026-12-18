/**
 * dxfImport.ts — ASCII DXF → 2D polylines, zero-dependency, offline-first.
 *
 * DXF (AutoCAD Drawing Interchange Format) ASCII files are alternating lines
 * of group-code / value pairs. We extract planar profiles from:
 *
 *   - LWPOLYLINE entities (vertex pairs 10/20, closed flag 70 bit 1)
 *   - POLYLINE + VERTEX … SEQEND sequences (classic form, closed flag 70 bit 1)
 *
 * Physical-scale contract (assignment 006 / mistakes register F01):
 *   - Unit conversion happens exactly ONCE, here, at the import boundary.
 *     Every value this module returns is millimetres.
 *   - Nothing here knows about viewports, zoom, or fit-to-view. The previous
 *     implementation multiplied sketch coordinates by a 360 × 240 "viewport"
 *     fit factor, which made a 10 mm and a 100 mm square both measure 168 mm.
 *     Display fitting now belongs to the sketch camera (see `sketchView.ts`).
 *   - Authored DXF coordinates are preserved by default (`origin: 'authored'`);
 *     the returned transform can invert any recentring for re-export.
 *
 * Drawing sheets additionally report:
 *
 *   - DIMENSION entities (group 42 actual measurement → mm, group 1 text
 *     override, group 70 dimension type, group 8 layer) so a reopened sheet
 *     can be checked against the model it was generated from
 *   - CIRCLE entities (10/20/40 → centre + radius in mm), e.g. holes
 *
 * Honesty rules (USER_WORKFLOW_FINDINGS doctrine):
 *   - Binary DXF ("AutoCAD Binary DXF" magic) is REJECTED with guidance —
 *     we never guess at a binary stream.
 *   - Splines / ellipses are not flattened here; files containing none of our
 *     supported curve groups yield explicit warnings, not silent drops
 *     disguised as success.
 *   - Units come from $INSUNITS. When the header is missing, unitless ($INSUNITS
 *     = 0) or names a unit we do not convert, the parse still returns geometry
 *     *and* records a structured `unitInfo` entry with
 *     `source: 'assumed'`, so the caller can prompt or visibly record the
 *     assumption before geometry is created (`prepareDxfSketchImport` refuses
 *     to guess on the UI path).
 *
 * Reference: ezdxf units concepts, https://ezdxf.readthedocs.io/en/stable/concepts/units.html
 */

export interface DxfProfile {
  /** Vertex loop in millimetres, DXF y-up orientation preserved (caller may flip). */
  points: [number, number][];
  closed: boolean;
}

/** Units we can convert to millimetres from `$INSUNITS`. */
export type DxfUnitLabel =
  | 'unitless'
  | 'in'
  | 'ft'
  | 'mi'
  | 'mm'
  | 'cm'
  | 'm'
  | 'km'
  | 'microinch'
  | 'mil'
  | 'yd'
  | 'angstrom'
  | 'nm'
  | 'um'
  | 'dm'
  | 'dam'
  | 'hm'
  | 'gm'
  | 'au'
  | 'ly'
  | 'pc'
  | 'us-ft'
  | 'us-in'
  | 'us-yd'
  | 'us-mi';

/** `$INSUNITS` table → { label, millimetres per drawing unit }. */
const INSUNITS_TABLE: Record<number, { label: DxfUnitLabel; mm: number }> = {
  1: { label: 'in', mm: 25.4 },
  2: { label: 'ft', mm: 304.8 },
  3: { label: 'mi', mm: 1609344 },
  4: { label: 'mm', mm: 1 },
  5: { label: 'cm', mm: 10 },
  6: { label: 'm', mm: 1000 },
  7: { label: 'km', mm: 1_000_000 },
  8: { label: 'microinch', mm: 25.4e-6 },
  9: { label: 'mil', mm: 0.0254 },
  10: { label: 'yd', mm: 914.4 },
  11: { label: 'angstrom', mm: 1e-7 },
  12: { label: 'nm', mm: 1e-6 },
  13: { label: 'um', mm: 1e-3 },
  14: { label: 'dm', mm: 100 },
  15: { label: 'dam', mm: 10_000 },
  16: { label: 'hm', mm: 100_000 },
  17: { label: 'gm', mm: 1e12 },
  18: { label: 'au', mm: 1.495978707e14 },
  19: { label: 'ly', mm: 9.4607304725808e18 },
  20: { label: 'pc', mm: 3.0856775814913673e19 },
  // US survey units: 1 survey foot = 1200/3937 m exactly (NIST SP 811).
  21: { label: 'us-ft', mm: (1200 / 3937) * 1000 },
  22: { label: 'us-in', mm: (1200 / 3937) * 1000 / 12 },
  23: { label: 'us-yd', mm: (1200 / 3937) * 1000 * 3 },
  24: { label: 'us-mi', mm: (1200 / 3937) * 1000 * 5280 },
};

/** Millimetres per drawing unit for a caller-supplied unit. */
const UNIT_TO_MM: Record<DxfUnitLabel, number> = {
  unitless: 1,
  in: 25.4,
  ft: 304.8,
  mi: 1609344,
  mm: 1,
  cm: 10,
  m: 1000,
  km: 1_000_000,
  microinch: 25.4e-6,
  mil: 0.0254,
  yd: 914.4,
  angstrom: 1e-7,
  nm: 1e-6,
  um: 1e-3,
  dm: 100,
  dam: 10_000,
  hm: 100_000,
  gm: 1e12,
  au: 1.495978707e14,
  ly: 9.4607304725808e18,
  pc: 3.0856775814913673e19,
  'us-ft': (1200 / 3937) * 1000,
  'us-in': (1200 / 3937) * 1000 / 12,
  'us-yd': (1200 / 3937) * 1000 * 3,
  'us-mi': (1200 / 3937) * 1000 * 5280,
};

export const DXF_UNIT_TO_MM: Readonly<Record<DxfUnitLabel, number>> = Object.freeze({ ...UNIT_TO_MM });

/** Human-readable scale for warnings and UI copy. */
export function dxfUnitLabelText(unit: DxfUnitLabel): string {
  switch (unit) {
    case 'in': return 'inches';
    case 'ft': return 'feet';
    case 'mi': return 'miles';
    case 'mm': return 'millimetres';
    case 'cm': return 'centimetres';
    case 'm': return 'metres';
    case 'km': return 'kilometres';
    case 'microinch': return 'microinches';
    case 'mil': return 'mils';
    case 'yd': return 'yards';
    case 'angstrom': return 'ångström';
    case 'nm': return 'nanometres';
    case 'um': return 'micrometres';
    case 'dm': return 'decimetres';
    case 'dam': return 'decametres';
    case 'hm': return 'hectometres';
    case 'gm': return 'gigametres';
    case 'au': return 'astronomical units';
    case 'ly': return 'light years';
    case 'pc': return 'parsecs';
    case 'us-ft': return 'US survey feet';
    case 'us-in': return 'US survey inches';
    case 'us-yd': return 'US survey yards';
    case 'us-mi': return 'US survey miles';
    case 'unitless': return 'unitless';
  }
}

/** How the millimetre scale for one file was decided. */
export interface DxfUnitInfo {
  /** Raw `$INSUNITS` value, or null when the header variable is absent. */
  insunits: number | null;
  /** `$MEASUREMENT` (0 = imperial, 1 = metric) when present, else null. */
  measurement: 0 | 1 | null;
  /** Unit the geometry was converted from. */
  unit: DxfUnitLabel;
  /** Unit declared by the file header, when it declared a usable one. */
  declaredUnit: DxfUnitLabel | null;
  /** 'declared' = header; 'override' = caller supplied; 'assumed' = we guessed. */
  source: 'declared' | 'override' | 'assumed';
  /** Why the header did not supply a unit, when `source !== 'declared'`. */
  reason?: 'insunits-missing' | 'insunits-unitless' | 'insunits-unsupported' | 'caller-override';
  /** Millimetres per drawing unit that was applied to every coordinate. */
  scaleToMm: number;
}

/**
 * One DIMENSION entity reopened from a drawing sheet.
 * `measurement` is the DXF group-42 actual measurement scaled to millimetres —
 * the real model size, independent of the view scale the sheet was drawn at.
 */
export interface DxfDimension {
  measurement: number | null;
  /** Text override (group 1) when the writer set one, else ''. */
  text: string;
  /** DXF dimtype (group 70 low bits): 0 = linear, 3 = diameter, 4 = radius … */
  dimtype: number;
  layer: string;
}

/** One CIRCLE entity (e.g. a hole on a drawing sheet), scaled to millimetres. */
export interface DxfCircle {
  center: [number, number];
  radius: number;
  layer: string;
}

export interface DxfImportResult {
  profiles: DxfProfile[];
  warnings: string[];
  /** Units after scaling — always 'mm'. */
  units: 'mm';
  /** Structured record of the single unit conversion applied at this boundary. */
  unitInfo: DxfUnitInfo;
  /** DIMENSION entities found in the ENTITIES section (empty for plain sketches). */
  dimensions: DxfDimension[];
  /** CIRCLE entities found in the ENTITIES section (empty for plain sketches). */
  circles: DxfCircle[];
}

export interface DxfParseOptions {
  /**
   * Explicit unit for the drawing when the header is missing, unitless or
   * unsupported. Overrides `$INSUNITS` only when it cannot be used.
   */
  units?: DxfUnitLabel;
}

const BINARY_MAGIC = 'AutoCAD Binary DXF';

export class DxfImportError extends Error {}

/** Raised when a file does not declare units and the caller supplied none. */
export class DxfUnitsRequiredError extends DxfImportError {
  readonly fileName: string;
  readonly insunits: number | null;
  readonly measurement: 0 | 1 | null;
  readonly reason: 'insunits-missing' | 'insunits-unitless' | 'insunits-unsupported';

  constructor(fileName: string, insunits: number | null, measurement: 0 | 1 | null,
    reason: 'insunits-missing' | 'insunits-unitless' | 'insunits-unsupported') {
    super(
      reason === 'insunits-unitless'
        ? `${fileName}: the DXF declares $INSUNITS=0 (unitless). Choose the drawing unit before creating geometry.`
        : reason === 'insunits-unsupported'
          ? `${fileName}: $INSUNITS=${insunits ?? '?'} is not a unit this importer converts. Choose the drawing unit before creating geometry.`
          : `${fileName}: the DXF has no $INSUNITS header. Choose the drawing unit before creating geometry.`,
    );
    this.name = 'DxfUnitsRequiredError';
    this.fileName = fileName;
    this.insunits = insunits;
    this.measurement = measurement;
    this.reason = reason;
  }
}

/** Resolve the millimetre scale for a file from `$INSUNITS`/`$MEASUREMENT` plus an optional override. */
function resolveUnits(
  insunits: number | null,
  measurement: 0 | 1 | null,
  override: DxfUnitLabel | undefined,
  warnings: string[],
): DxfUnitInfo {
  const declared = insunits === null ? null : INSUNITS_TABLE[insunits] ?? null;

  if (declared) {
    return {
      insunits,
      measurement,
      unit: declared.label,
      declaredUnit: declared.label,
      source: 'declared',
      scaleToMm: declared.mm,
    };
  }

  const reason: DxfUnitInfo['reason'] =
    insunits === null ? 'insunits-missing' : insunits === 0 ? 'insunits-unitless' : 'insunits-unsupported';

  if (override && override !== 'unitless') {
    const factor = UNIT_TO_MM[override];
    warnings.push(
      `$INSUNITS ${insunits === null ? 'missing' : `=${insunits}`} — using the requested unit: ${dxfUnitLabelText(override)}`,
    );
    return {
      insunits,
      measurement,
      unit: override,
      declaredUnit: null,
      source: 'override',
      reason: 'caller-override',
      scaleToMm: factor,
    };
  }

  warnings.push(
    reason === 'insunits-missing'
      ? '$INSUNITS not set — assuming millimetres'
      : reason === 'insunits-unitless'
        ? '$INSUNITS=0 (unitless) — assuming millimetres'
        : `$INSUNITS=${insunits} not recognised — assuming millimetres`,
  );
  if (reason !== 'insunits-missing') {
    // the missing-header warning above already records this; keep the codes visible
    warnings.push(`Unit assumption recorded: drawings units are millimetres (${reason})`);
  }
  if (measurement === 0) {
    warnings.push('$MEASUREMENT=0 suggests an imperial drawing — confirm the assumed millimetre unit');
  }
  return {
    insunits,
    measurement,
    unit: 'mm',
    declaredUnit: null,
    source: 'assumed',
    reason,
    scaleToMm: 1,
  };
}

/** Read a header variable's numeric value (`$INSUNITS`, `$MEASUREMENT`, …). */
function readHeaderInt(
  pairs: { code: number; value: string }[],
  variable: string,
): number | null {
  for (let i = 0; i < pairs.length - 1; i++) {
    if (pairs[i].code !== 9 || pairs[i].value.trim() !== variable) continue;
    // Header integers are group 70 (and some are 62/1070); accept any non-name code.
    const next = pairs[i + 1];
    if (next.code === 9 || next.code === 0) return null;
    const parsed = parseInt(next.value.trim(), 10);
    return Number.isNaN(parsed) ? null : parsed;
  }
  return null;
}

/** Parse AC1009+ ASCII DXF text. Pure function — testable in node. */
export function parseDxfText(
  text: string,
  fileName = 'file.dxf',
  options: DxfParseOptions = {},
): DxfImportResult {
  if (text.startsWith(BINARY_MAGIC)) {
    throw new DxfImportError(
      'Binary DXF is not supported. Re-export as an ASCII DXF (R12 or later) and try again.'
    );
  }

  const warnings: string[] = [];
  const lines = text.split(/\r\n|\r|\n/);

  // ---- pass 1: group-code / value stream ----
  interface Pair { code: number; value: string; }
  const pairs: Pair[] = [];
  for (let i = 0; i + 1 < lines.length; i += 2) {
    const code = parseInt(lines[i].trim(), 10);
    if (Number.isNaN(code)) {
      i -= 1; // tolerate odd padding lines without poisoning the stream
      continue;
    }
    pairs.push({ code, value: lines[i + 1] });
  }
  if (pairs.length === 0) {
    throw new DxfImportError('No DXF group-code pairs found — is this really an ASCII DXF?');
  }

  // ---- header units: the single conversion boundary ----
  const insunits = readHeaderInt(pairs, '$INSUNITS');
  const measurementRaw = readHeaderInt(pairs, '$MEASUREMENT');
  const measurement: 0 | 1 | null = measurementRaw === 0 || measurementRaw === 1 ? measurementRaw : null;
  const unitInfo = resolveUnits(insunits, measurement, options.units, warnings);
  const unitMmFactor = unitInfo.scaleToMm;

  // ---- entities ----
  const profiles: DxfProfile[] = [];
  const dimensions: DxfDimension[] = [];
  const circles: DxfCircle[] = [];
  let sawUnsupportedCurve = false;
  let sawBulge = false;
  let inEntities = false;
  let i = 0;

  const flushVertex = (
    pending: { x: number | null; y: number | null },
    onPoint: (pt: [number, number]) => void,
  ) => {
    if (pending.x !== null && pending.y !== null) onPoint([pending.x, pending.y]);
    pending.x = null;
    pending.y = null;
  };

  while (i < pairs.length) {
    const { code, value } = pairs[i];
    const v = value.trim();

    // section tracking
    if (code === 2 && v === 'ENTITIES' && pairs[i - 1]?.code === 0 && pairs[i - 1]?.value.trim() === 'SECTION') {
      inEntities = true; i++; continue;
    }
    if (code === 0 && v === 'ENDSEC' && inEntities) { inEntities = false; i++; continue; }
    if (code === 0 && v === 'EOF') break;

    if (!inEntities) { i++; continue; }

    // entity starts are always group 0
    if (code === 0 && v === 'LWPOLYLINE') {
      const pts: [number, number][] = [];
      let closed = false;
      let px: number | null = null;
      i++;
      while (i < pairs.length && pairs[i].code !== 0) {
        const c = pairs[i].code; const val = pairs[i].value.trim();
        if (c === 70) closed = (parseInt(val, 10) & 1) === 1;
        else if (c === 42 && parseFloat(val) !== 0) sawBulge = true;
        else if (c === 10) px = parseFloat(val);
        else if (c === 20 && px !== null) { pts.push([px, parseFloat(val)]); px = null; }
        i++;
      }
      if (pts.length >= 2) profiles.push({ points: pts.map(scalePt(unitMmFactor)), closed });
      continue;
    }

    if (code === 0 && v === 'POLYLINE') {
      const pts: [number, number][] = [];
      let closed = false;
      let vertexOpen = false;
      const pending = { x: null as number | null, y: null as number | null };
      i++;
      while (i < pairs.length) {
        const c = pairs[i].code; const val = pairs[i].value.trim();
        if (c === 0 && val === 'SEQEND') { flushVertex(pending, pt => pts.push(pt)); i++; break; }
        if (c === 0 && val === 'VERTEX') {
          flushVertex(pending, pt => pts.push(pt));
          vertexOpen = true; i++; continue;
        }
        if (c === 0) break; // next entity without SEQEND — be lenient
        if (vertexOpen) {
          if (c === 10) pending.x = parseFloat(val);
          else if (c === 20) pending.y = parseFloat(val);
        } else if (c === 70) {
          closed = (parseInt(val, 10) & 1) === 1;
        }
        i++;
      }
      if (pts.length >= 2) profiles.push({ points: pts.map(scalePt(unitMmFactor)), closed });
      continue;
    }

    if (code === 0 && v === 'DIMENSION') {
      // Drawing-sheet dimension: keep the group-42 actual measurement (the
      // real model size, independent of view scale) plus its text override.
      let measurement: number | null = null;
      let text = '';
      let dimtype = 0;
      let layer = '0';
      i++;
      while (i < pairs.length && pairs[i].code !== 0) {
        const c = pairs[i].code;
        const val = pairs[i].value.trim();
        if (c === 42) {
          const parsed = parseFloat(val);
          measurement = Number.isFinite(parsed) ? parsed : null;
        } else if (c === 1) text = val;
        else if (c === 70) dimtype = (parseInt(val, 10) || 0) & 7; // low bits = dimension type
        else if (c === 8) layer = val;
        i++;
      }
      dimensions.push({
        measurement: measurement === null ? null : measurement * unitMmFactor,
        text,
        dimtype,
        layer,
      });
      continue;
    }

    if (code === 0 && v === 'CIRCLE') {
      let cx: number | null = null;
      let cy: number | null = null;
      let radius: number | null = null;
      let layer = '0';
      i++;
      while (i < pairs.length && pairs[i].code !== 0) {
        const c = pairs[i].code;
        const val = pairs[i].value.trim();
        if (c === 10) cx = parseFloat(val);
        else if (c === 20) cy = parseFloat(val);
        else if (c === 40) radius = parseFloat(val);
        else if (c === 8) layer = val;
        i++;
      }
      if (cx !== null && cy !== null && radius !== null
          && Number.isFinite(cx) && Number.isFinite(cy) && Number.isFinite(radius)) {
        circles.push({
          center: [cx * unitMmFactor, cy * unitMmFactor],
          radius: radius * unitMmFactor,
          layer,
        });
      }
      continue;
    }

    if (code === 0 && (v === 'SPLINE' || v === 'ELLIPSE')) {
      sawUnsupportedCurve = true;
      i++;
      while (i < pairs.length && pairs[i].code !== 0) i++;
      continue;
    }

    i++;
  }

  if (sawUnsupportedCurve) {
    warnings.push('SPLINE/ELLIPSE entities ignored — only polyline outlines are imported');
  }
  if (sawBulge) {
    warnings.push('Bulged polyline segments were straightened — arc segments are not flattened on import');
  }
  if (profiles.length === 0) {
    throw new DxfImportError(
      `${fileName}: no planar polylines found (LWPOLYLINE/POLYLINE). ` +
      'Explode splines or arcs in your CAD tool before export.'
    );
  }
  if (profiles.length > 1) {
    // deterministically keep the largest by bounding-box area first; we still
    // RETURN all so the caller decides, but the count is part of the contract.
    profiles.sort((a, b) => bboxArea(b.points) - bboxArea(a.points));
    warnings.push(`${profiles.length} profiles found — importing the largest; review the sketch`);
  }

  return { profiles, warnings, units: 'mm', unitInfo, dimensions, circles };
}

function scalePt(factor: number) {
  return (pt: [number, number]): [number, number] => [pt[0] * factor, pt[1] * factor];
}

function bboxArea(points: [number, number][]): number {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const [x, y] of points) {
    if (x < minX) minX = x; if (y < minY) minY = y;
    if (x > maxX) maxX = x; if (y > maxY) maxY = y;
  }
  const w = maxX - minX; const h = maxY - minY;
  return Number.isFinite(w * h) ? w * h : 0;
}

/** Decode bytes as ASCII DXF text (DXF is an ASCII format; NUL bytes betray binary). */
export function parseDxfBytes(
  bytes: Uint8Array,
  fileName = 'file.dxf',
  options: DxfParseOptions = {},
): DxfImportResult {
  // cheap binary sniff before decoding
  if (bytes.length >= BINARY_MAGIC.length) {
    const prefix = new TextDecoder('ascii').decode(bytes.subarray(0, BINARY_MAGIC.length));
    if (prefix === BINARY_MAGIC) throw new DxfImportError(
      'Binary DXF is not supported. Re-export as an ASCII DXF (R12 or later) and try again.'
    );
  }
  const text = new TextDecoder().decode(bytes);
  return parseDxfText(text, fileName, options);
}

/** Axis-aligned extents of a profile in millimetres. */
export interface DxfExtents {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
  width: number;
  height: number;
}

export function profileExtents(points: [number, number][]): DxfExtents {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const [x, y] of points) {
    if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  }
  if (!Number.isFinite(minX)) {
    return { minX: 0, minY: 0, maxX: 0, maxY: 0, width: 0, height: 0 };
  }
  return { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY };
}

export interface SketchSegment {
  p1: [number, number];
  p2: [number, number];
}

/**
 * Mapping between sketch model coordinates (mm) and the authored DXF drawing
 * coordinates (drawing units). `toAuthored` inverts the import transform so an
 * edited sketch can be written back to the original drawing frame.
 */
export interface SketchImportTransform {
  /** Millimetres per authored drawing unit (1 for millimetre drawings). */
  scaleToMm: number;
  /** Translation applied to authored coordinates, in mm. Zero keeps authored data. */
  offset: [number, number];
  /** Sketch model point (mm) → authored drawing coordinate (drawing units). */
  toAuthored: (point: [number, number]) => [number, number];
  /** Authored drawing coordinate → sketch model point (mm). */
  toSketch: (point: [number, number]) => [number, number];
}

export interface ProfileToSketchOptions {
  /**
   * 'authored' (default) keeps the drawing's own coordinates in millimetres, so
   * re-export reproduces the authored frame exactly. 'centroid' recentres the
   * profile on the sketch origin and records the offset in the transform.
   */
  origin?: 'authored' | 'centroid';
  /** Millimetres per authored drawing unit (1 for a millimetre drawing). */
  scaleToMm?: number;
}

export interface ProfileSketchConversion {
  segments: SketchSegment[];
  transform: SketchImportTransform;
  extents: DxfExtents;
}

/**
 * Map a DXF profile (already millimetres, y-up) into SKETCH MODEL coordinates
 * (millimetres, y-up). No viewport factor is applied: model coordinates are the
 * physical drawing, full stop. Callers fit the camera, not the geometry.
 */
export function profileToSketch(
  profile: DxfProfile,
  options: ProfileToSketchOptions = {},
): ProfileSketchConversion {
  const pts = profile.points;
  const extents = profileExtents(pts);
  let offset: [number, number] = [0, 0];
  if (options.origin === 'centroid' && pts.length > 0) {
    offset = [-(extents.minX + extents.maxX) / 2, -(extents.minY + extents.maxY) / 2];
  }

  const scaleToMm = options.scaleToMm && options.scaleToMm > 0 ? options.scaleToMm : 1;
  const toSketch = (pt: [number, number]): [number, number] => [pt[0] + offset[0], pt[1] + offset[1]];
  const toAuthored = (pt: [number, number]): [number, number] => [
    (pt[0] - offset[0]) / scaleToMm,
    (pt[1] - offset[1]) / scaleToMm,
  ];
  const transform: SketchImportTransform = { scaleToMm, offset, toAuthored, toSketch };

  const segments: SketchSegment[] = [];
  for (let k = 0; k < pts.length - 1; k++) {
    segments.push({ p1: toSketch(pts[k]), p2: toSketch(pts[k + 1]) });
  }
  if (profile.closed && pts.length > 1) {
    segments.push({ p1: toSketch(pts[pts.length - 1]), p2: toSketch(pts[0]) });
  }
  return { segments, transform, extents };
}

/** Segments-only view of `profileToSketch`, kept for small call sites. */
export function profileToSketchSegments(
  profile: DxfProfile,
  options: ProfileToSketchOptions = {},
): SketchSegment[] {
  return profileToSketch(profile, options).segments;
}

/**
 * Write profiles back to a minimal R12 ASCII DXF so an import can be re-read,
 * re-measured and compared (round-trip regression fixture). Coordinates are
 * authored drawing units; `units` sets `$INSUNITS` so the round trip can be
 * verified in either direction.
 */
export function exportDxfR12(
  profiles: DxfProfile[],
  unit: DxfUnitLabel = 'mm',
): string {
  const insunits = Object.entries(INSUNITS_TABLE).find(([, v]) => v.label === unit)?.[0] ?? '4';
  const factor = DXF_UNIT_TO_MM[unit] || 1;
  const rows: string[] = [];
  const row = (code: number, value: string | number) => {
    rows.push(String(code).padStart(3, ' '), String(value));
  };

  row(0, 'SECTION'); row(2, 'HEADER');
  row(9, '$ACADVER'); row(1, 'AC1009');
  row(9, '$INSUNITS'); row(70, insunits);
  row(0, 'ENDSEC');
  row(0, 'SECTION'); row(2, 'ENTITIES');
  for (const profile of profiles) {
    rows.push(String(0).padStart(3, ' '), 'POLYLINE');
    row(8, '0');
    row(66, 1);
    row(70, profile.closed ? 1 : 0);
    for (const [x, y] of profile.points) {
      row(0, 'VERTEX');
      row(8, '0');
      row(10, Number((x / factor).toFixed(9)));
      row(20, Number((y / factor).toFixed(9)));
      row(30, 0);
    }
    row(0, 'SEQEND');
  }
  row(0, 'ENDSEC');
  row(0, 'EOF');
  return rows.join('\n') + '\n';
}
