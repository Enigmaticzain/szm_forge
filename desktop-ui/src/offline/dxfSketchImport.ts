/**
 * dxfSketchImport.ts — the single UI-facing boundary for "DXF file → sketch".
 *
 * Two responsibilities, kept together so the unit decision and the geometry
 * decision cannot drift apart:
 *
 *  1. `prepareDxfSketchImport` parses the file and decides the physical scale.
 *     If the file declares no usable `$INSUNITS` and the caller has not chosen a
 *     unit, it returns `status: 'needs-unit'` and creates NO geometry, so the
 *     user is asked (or a recorded assumption is made) before anything appears
 *     in the sketch.
 *  2. `buildSketchImportPayload` turns the parsed result into the segment list
 *     the sketch receives, plus the authored-coordinate transform used for
 *     re-export.
 *
 * Assignment 006 acceptance: model-space edge lengths survive import, camera
 * fit, extrusion and reopen; viewport size never scales geometry.
 */

import {
  DXF_UNIT_TO_MM,
  DxfImportError,
  dxfUnitLabelText,
  parseDxfBytes,
  parseDxfText,
  profileExtents,
  profileToSketch,
  type DxfExtents,
  type DxfImportResult,
  type DxfUnitInfo,
  type DxfUnitLabel,
  type SketchImportTransform,
  type SketchSegment,
} from './dxfImport';

export interface DxfUnitPrompt {
  fileName: string;
  /** `$INSUNITS` value, or null when the header variable is absent. */
  insunits: number | null;
  /** `$MEASUREMENT` hint (0 = imperial, 1 = metric). */
  measurement: 0 | 1 | null;
  reason: 'insunits-missing' | 'insunits-unitless' | 'insunits-unsupported';
  question: string;
  /** Suggested choices, most likely first. */
  choices: DxfUnitLabel[];
  /** Unit used if the user accepts the default. */
  suggested: DxfUnitLabel;
}

export type DxfSketchImport =
  | {
    status: 'ready';
    fileName: string;
    parsed: DxfImportResult;
    profileIndex: number;
    segments: SketchSegment[];
    transform: SketchImportTransform;
    extents: DxfExtents;
    /** Authored-coordinate extents in drawing units. */
    authoredExtents: DxfExtents;
    /** One-line, human-readable record of the unit decision. */
    unitNote: string;
    /** Explicit assumption recorded when the header had no usable units. */
    assumedUnit: DxfUnitLabel | null;
    warnings: string[];
  }
  | {
    status: 'needs-unit';
    fileName: string;
    prompt: DxfUnitPrompt;
    warnings: string[];
  }
  | {
    status: 'error';
    fileName: string;
    message: string;
  };

/** Preferred unit choices for the prompt, ordered by likelihood. */
function unitChoices(measurement: 0 | 1 | null): DxfUnitLabel[] {
  return measurement === 0
    ? ['in', 'ft', 'mm', 'cm', 'm']
    : ['mm', 'cm', 'm', 'in', 'ft'];
}

export function unitPromptFor(
  fileName: string,
  insunits: number | null,
  measurement: 0 | 1 | null,
  reason: DxfUnitPrompt['reason'],
): DxfUnitPrompt {
  const choices = unitChoices(measurement);
  const suggested = measurement === 0 ? 'in' : 'mm';
  const detail = reason === 'insunits-missing'
    ? 'has no $INSUNITS header'
    : reason === 'insunits-unitless'
      ? 'declares $INSUNITS=0 (unitless)'
      : `declares $INSUNITS=${insunits ?? '?'}, which this importer does not convert`;
  return {
    fileName,
    insunits,
    measurement,
    reason,
    question: `${fileName} ${detail}. What unit are its coordinates in?`,
    choices: choices.includes(suggested) ? choices : [suggested, ...choices],
    suggested: suggested as DxfUnitLabel,
  };
}

export interface PrepareOptions {
  /** Unit chosen by the caller when the header cannot supply one. */
  units?: DxfUnitLabel;
  /**
   * 'ask' (default) returns `needs-unit` instead of guessing. 'assume-mm'
   * records an explicit millimetre assumption and continues.
   */
  unknownUnits?: 'ask' | 'assume-mm';
  /** Which profile to draw; defaults to the largest (index 0 after sorting). */
  profileIndex?: number;
  origin?: 'authored' | 'centroid';
}

/** Parse DXF bytes and decide whether geometry may be created yet. */
export function prepareDxfSketchImport(
  bytes: Uint8Array,
  fileName = 'file.dxf',
  options: PrepareOptions = {},
): DxfSketchImport {
  let parsed: DxfImportResult;
  try {
    parsed = parseDxfBytes(bytes, fileName, { units: options.units });
  } catch (error) {
    return {
      status: 'error',
      fileName,
      message: error instanceof Error ? error.message : String(error),
    };
  }
  return finalizeDxfSketchImport(parsed, fileName, options);
}

/** Same decision path for already-decoded text (tests, pasted content). */
export function prepareDxfSketchImportFromText(
  text: string,
  fileName = 'file.dxf',
  options: PrepareOptions = {},
): DxfSketchImport {
  try {
    return finalizeDxfSketchImport(parseDxfText(text, fileName, { units: options.units }), fileName, options);
  } catch (error) {
    return {
      status: 'error',
      fileName,
      message: error instanceof Error ? error.message : String(error),
    };
  }
}

function finalizeDxfSketchImport(
  parsed: DxfImportResult,
  fileName: string,
  options: PrepareOptions,
): DxfSketchImport {
  const unitInfo = parsed.unitInfo;
  const profileIndex = Math.min(Math.max(options.profileIndex ?? 0, 0), parsed.profiles.length - 1);
  const profile = parsed.profiles[profileIndex];
  const conversion = profileToSketch(profile, {
    origin: options.origin ?? 'authored',
    scaleToMm: unitInfo.scaleToMm,
  });

  if (unitInfo.source === 'assumed' && (options.unknownUnits ?? 'ask') === 'ask') {
    return {
      status: 'needs-unit',
      fileName,
      prompt: unitPromptFor(fileName, unitInfo.insunits, unitInfo.measurement, unitInfo.reason as DxfUnitPrompt['reason']),
      warnings: parsed.warnings,
    };
  }

  const authoredExtents = scaleExtents(conversion.extents, unitInfo);
  const assumedUnit = unitInfo.source === 'assumed' ? unitInfo.unit : null;
  const unitNote = describeUnitDecision(unitInfo);
  const warnings = [...parsed.warnings];
  if (assumedUnit) {
    warnings.push(`Assumption recorded: ${fileName} has no declared unit — read as ${dxfUnitLabelText(assumedUnit)}`);
  }

  return {
    status: 'ready',
    fileName,
    parsed,
    profileIndex,
    segments: conversion.segments,
    transform: conversion.transform,
    extents: conversion.extents,
    authoredExtents,
    unitNote,
    assumedUnit,
    warnings,
  };
}

function scaleExtents(extents: DxfExtents, unitInfo: DxfUnitInfo): DxfExtents {
  const f = unitInfo.scaleToMm || 1;
  return {
    minX: extents.minX / f,
    minY: extents.minY / f,
    maxX: extents.maxX / f,
    maxY: extents.maxY / f,
    width: extents.width / f,
    height: extents.height / f,
  };
}

/** One-line audit string of how the physical scale was decided. */
export function describeUnitDecision(unitInfo: DxfUnitInfo): string {
  if (unitInfo.source === 'declared') {
    return `Units: $INSUNITS=${unitInfo.insunits} (${dxfUnitLabelText(unitInfo.unit)}) → ×${formatFactor(unitInfo.scaleToMm)} to millimetres`;
  }
  if (unitInfo.source === 'override') {
    return `Units: no usable $INSUNITS — user chose ${dxfUnitLabelText(unitInfo.unit)} → ×${formatFactor(unitInfo.scaleToMm)} to millimetres`;
  }
  return `Units: no usable $INSUNITS — ${dxfUnitLabelText(unitInfo.unit)} assumed (×${formatFactor(unitInfo.scaleToMm)})`;
}

export function formatFactor(factor: number): string {
  return Number.isInteger(factor) ? String(factor) : String(Number(factor.toFixed(9)));
}

/** Convert a ready import into the handoff payload the sketch/project store stores. */
export function sketchImportPayloadFrom(result: Extract<DxfSketchImport, { status: 'ready' }>): {
  name: string;
  segments: SketchSegment[];
  warnings: string[];
  unitNote: string;
  sourceUnit: string;
  extentsMm: DxfExtents;
  originOffsetMm: [number, number];
} {
  return {
    name: result.fileName,
    segments: result.segments,
    warnings: result.warnings,
    unitNote: result.unitNote,
    sourceUnit: result.assumedUnit ?? result.parsed.unitInfo.unit,
    extentsMm: result.extents,
    originOffsetMm: result.transform.offset,
  };
}

/**
 * Unit options the UI may offer. Kept small on purpose: the common CAD units,
 * all converted with exact definitions (1 in = 25.4 mm).
 */
export const DXF_UNIT_CHOICES: DxfUnitLabel[] = ['mm', 'cm', 'm', 'in', 'ft'];

export function unitLabel(unit: DxfUnitLabel): string {
  return dxfUnitLabelText(unit);
}

export function unitFactor(unit: DxfUnitLabel): number {
  return DXF_UNIT_TO_MM[unit];
}

export { DxfImportError, profileExtents };
