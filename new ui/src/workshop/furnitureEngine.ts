/**
 * In-browser furniture workshop — fully offline.
 */

import { getAllMaterials } from '../offline/materials';

export type FurnitureType = 'table' | 'chair' | 'ladder' | 'motor';

export interface FurniturePart {
  name: string;
  /** Stable solver input identity. Missing means the row is not safely matchable. */
  memberId?: string;
  /** Null means the authored component has no current analysis result. */
  stress_MPa: number | null;
  yield_MPa: number | null;
  stressRatio: number | null;
  status: string;
  force_N?: number;
  material?: string;
}

export type AnalysisStatus = 'CALCULATED' | 'REVIEW_REQUIRED' | 'ABOVE_YIELD' | 'UNAVAILABLE';

/** Classify a calculated utilization without turning it into a safety claim. */
export function statusForUtilization(ratio: number): Exclude<AnalysisStatus, 'UNAVAILABLE'> {
  if (ratio >= 1) return 'ABOVE_YIELD';
  if (ratio >= 0.8) return 'REVIEW_REQUIRED';
  return 'CALCULATED';
}

/** Human-readable, qualification-aware label for both current and legacy rows. */
export function analysisStatusLabel(status: string, ratio: number | null): string {
  if (status === 'UNAVAILABLE' || ratio === null) return 'Analysis unavailable';
  if (status === 'ABOVE_YIELD' || status === 'FAIL' || ratio >= 1) return 'Above yield — review required';
  if (status === 'REVIEW_REQUIRED' || status === 'WARN' || ratio >= 0.8) return 'Review required';
  // Legacy SAFE/FAIL labels are not qualification evidence. Show the measured
  // calculation and its approximation instead of repeating a safety claim.
  return 'Calculated — approximate';
}

export interface LimitSweepRow {
  loadKg: number;
  worstUtilization: number;
  criticalPart: string;
  status: string;
  parts?: FurniturePart[];
}

export interface AIInsightDto {
  title: string;
  description: string;
  /** Omitted unless a calibrated model actually supplies a numeric score. */
  confidence?: number | null;
  /** When omitted or null, no calibrated confidence claim is available. */
  confidenceStatus?: string;
  actions?: string[];
  type: string;
}

/** Authored motor-component data retained separately from structural load/results. */
export interface MotorPart {
  id: string;
  type: string;
  name?: string;
  material?: string;
  lubricant?: string;
  turns?: number;
  magneticStrength?: number;
  rpm?: number;
  torque?: number;
  direction?: 'cw' | 'ccw';
  teeth?: number;
  diameter?: number;
  x?: number;
  y?: number;
  rotation?: number;
  value?: string;
  label?: string;
  chainStartId?: string;
  chainEndId?: string;
}

export interface CircuitComponentRecord {
  id: string;
  type: string;
  x: number;
  y: number;
  rotation: number;
  value: string;
  label: string;
  rpm?: number;
  torque?: number;
  direction?: 'cw' | 'ccw';
  teeth?: number;
  diameter?: number;
  material?: string;
  turns?: number;
  magneticStrength?: number;
  lubricant?: string;
  chainStartId?: string;
  chainEndId?: string;
}

export interface CircuitWireRecord {
  id: string;
  startX: number;
  startY: number;
  endX: number;
  endY: number;
}

export interface CircuitChainRecord {
  id: string;
  startSprocketId: string;
  endSprocketId: string;
  startAngle: number;
  endAngle: number;
}

export interface CircuitProjectRecord {
  components: CircuitComponentRecord[];
  wires: CircuitWireRecord[];
  chains: CircuitChainRecord[];
}

export interface ProjectState {
  projectName: string;
  hasFurniture: boolean;
  furnitureType: FurnitureType | null;
  materialId: string;
  material: string;
  /** Structural load in kilograms; never used for motor RPM. */
  loadKg: number;
  aiImproved: boolean;
  /** Motor operating input, when the project is an authored motor assembly. */
  motorRpm?: number;
  /** Motor component records needed to reopen the circuit/motor workspace. */
  motorParts?: MotorPart[];
  /** Authored circuit topology; UI-only selection and pin state are excluded. */
  circuit?: CircuitProjectRecord;
}

export function materialOptions() {
  return getAllMaterials().map(m => ({ id: m.id, label: m.name }));
}

/** Parse explicit limit-sweep inputs; empty or malformed input stays invalid. */
export function parseLoadSamples(value: string): number[] {
  return value.trim() ? value.split(',').map(part => Number(part.trim())) : [];
}

export function validLoadSamples(values: readonly number[]): boolean {
  return values.length > 0 && values.every(value => Number.isFinite(value) && value > 0);
}
