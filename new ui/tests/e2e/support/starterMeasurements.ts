/**
 * 7.003 · Starter-workflow measurement helpers.
 *
 * Pure parsers, expectation math and a small recorder used by
 * `engineering-starter.spec.ts` so every replayed value (widths, masses,
 * speeds, pitches) is derived from what the product actually displayed —
 * never from injected store values. The recorder writes a JSON measurement
 * log next to the test output so the human walkthrough
 * (`docs/development/ENGINEERING_STARTER.md`) can be filled with the real
 * before/after numbers from a run.
 */

import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';

export interface StarterMeasurement {
  /** Workflow step id, e.g. "S4". */
  step: string;
  /** Human-readable name of the observation. */
  name: string;
  /** Value read from the product, already formatted for display. */
  value: string;
  unit: string;
  /** Independent expectation when one exists (same units as `value`). */
  expected?: string;
  /** Where the value came from: locator or endpoint. */
  source: string;
}

/** First number in a displayed string: "1,432.57 W" → 1432.57, "240 RPM" → 240. */
export function parseNumeric(text: string): number {
  const match = text.replace(/−/g, '-').match(/-?\d[\d,]*(?:\.\d+)?/);
  if (!match) throw new Error(`no numeric value in "${text}"`);
  return Number(match[0].replace(/,/g, ''));
}

/** Parse a displayed speed such as "240 RPM" and return the number. */
export function parseRpm(text: string): number {
  const value = parseNumeric(text);
  if (!/rpm/i.test(text)) throw new Error(`"${text}" is not an RPM readout`);
  return value;
}

/** Parse a displayed length such as "100.0" or "10 mm" and return millimetres. */
export function parseMm(text: string): number {
  return parseNumeric(text);
}

/**
 * Inspector width inputs show millimetres; a raw metre-authored value below 1
 * (e.g. 0.01 for the imported cube) is converted so ratios are physical.
 */
export function widthMm(displayed: number): number {
  return displayed > 0 && displayed < 1 ? displayed * 1000 : displayed;
}

/** Physical width ratio between two edges, larger first. */
export function widthRatio(aMm: number, bMm: number): number {
  const larger = Math.max(aMm, bMm);
  const smaller = Math.min(aMm, bMm);
  if (smaller <= 0) throw new Error(`non-positive width in ratio: ${aMm} × ${bMm}`);
  return larger / smaller;
}

/**
 * Analytic mass in grams for a rectangular volume in mm³ and a density in
 * kg/m³: 1 mm³ = 1e-9 m³, 1 kg = 1000 g → g = mm³ × kg/m³ × 1e-6.
 */
export function expectedMassG(volumeMm3: number, densityKgM3: number): number {
  if (volumeMm3 <= 0 || densityKgM3 <= 0) {
    throw new Error(`invalid mass inputs: volume=${volumeMm3} mm³, density=${densityKgM3} kg/m³`);
  }
  return volumeMm3 * densityKgM3 * 1e-6;
}

/** Relative difference between observed and expected, for tolerance checks. */
export function relativeError(observed: number, expected: number): number {
  if (expected === 0) return observed === 0 ? 0 : Number.POSITIVE_INFINITY;
  return Math.abs(observed - expected) / Math.abs(expected);
}

/** Recorded gear ratios required by the brief: G4 = 48 and 32 teeth at 1440 RPM. */
export const GEAR_BASELINE = {
  inputRpm: 1440,
  baselineTeeth: 48,
  baselineReduction: 6,
  baselineOutputRpm: 240,
  previewTeeth: 32,
  previewReduction: 4,
  previewOutputRpm: 360,
} as const;

/** M8 coarse thread required by the brief. */
export const M8_SECTION = {
  size: 'M8',
  pitchMm: 1.25,
} as const;

/** Collects every observation of one replay run. */
export class StarterMeasurements {
  private readonly items: StarterMeasurement[] = [];

  record(measurement: StarterMeasurement): void {
    this.items.push(measurement);
  }

  list(): readonly StarterMeasurement[] {
    return this.items;
  }

  /** Serialise the log; called with the playwright output path or evidence dir. */
  async write(path: string): Promise<void> {
    await mkdir(dirname(path), { recursive: true });
    await writeFile(path, `${JSON.stringify({ recordedAt: new Date().toISOString(), measurements: this.items }, null, 2)}\n`, 'utf8');
  }

  /** Convenience: write under a directory with a fixed file name. */
  async writeTo(dir: string, name = 'starter-measurements.json'): Promise<string> {
    const path = join(dir, name);
    await this.write(path);
    return path;
  }
}
