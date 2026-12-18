/**
 * Pure kinematic comparison helpers for two output-gear (G4) tooth counts
 * on SZM Forge's compound gear-train model.
 *
 * Reuses `gearTrainModel.ts` and `gearboxOperatingPoint.ts` with zero DOM
 * dependencies. Sign conventions are traced against two independent pinned
 * references (no upstream source copied):
 * - Project Chrono `ChShaftsGear` (70b583c6, BSD-3-Clause):
 *   `t = w_2 / w_1`, `t * (phi_1 - phase_1) - (phi_2 - phase_2) = 0`,
 *   so an external spur mesh has `t = -N_driver / N_driven` (negative = reversal).
 * - Modelica Standard Library `IdealGear` (7ac7a113, BSD-3-Clause):
 *   `ratio = phi_a / phi_b`, `0 = ratio * tau_a + tau_b` (reciprocal of `t`).
 *
 * Note: `shaftRPMs` in `gearTrainModel.ts` returns unsigned magnitudes; this
 * module pairs those magnitudes with the sign of `shaftAngles(model, 1)` so
 * direction reversals (such as the intermediate shaft) stay explicit.
 */
import {
  OUTPUT_GEAR_TEETH_RANGE,
  computeReduction,
  gearPositions,
  shaftAngles,
  shaftRPMs,
  withOutputGearTeeth,
  type GearTrainModel,
} from './gearTrainModel';
import { calculateGearboxOperatingPoint, type GearboxResult } from './gearboxOperatingPoint';

export type ShaftRole = 'input' | 'intermediate' | 'output';
export type RotationDirection = 'same' | 'reverse';

export interface ShaftKinematics {
  shaft: number;
  role: ShaftRole;
  label: string;
  gearLabels: string[];
  /** Unsigned rotational speed from `shaftRPMs` (RPM). */
  magnitudeRpm: number;
  /** Direction relative to the input shaft. */
  direction: RotationDirection;
  /** +1 same sense as input, -1 reversed relative to input (Chrono sign). */
  directionSign: 1 | -1;
  /** Signed rotational speed relative to the input shaft (RPM, never -0). */
  signedRpm: number;
  /** Chrono cumulative ratio `t = omega_shaft / omega_input`. */
  chronoRatio: number;
  /** Modelica cumulative ratio `i = phi_input / phi_shaft`. */
  modelicaRatio: number;
  /** Pitch-centre X coordinate in model units (mm at module 4). */
  positionX: number;
}

export interface GearTrainSnapshot {
  outputTeeth: number;
  model: GearTrainModel;
  inputRpm: number;
  /** Overall positive reduction ratio from `computeReduction`. */
  reduction: number;
  /** Signed Chrono overall ratio `t = omega_out / omega_in`. */
  chronoOverallRatio: number;
  /** Signed Modelica overall ratio `i = phi_in / phi_out`. */
  modelicaOverallRatio: number;
  /** Stage 2 pitch-centre distance (G3 to G4) in model units. */
  stage2CenterDistance: number;
  /** Total span from input shaft to output shaft in model units. */
  totalSpan: number;
  /** Pitch module (`2 * radius / teeth`) of the output gear G4. */
  module: number;
  shafts: ShaftKinematics[];
  operatingPoint: Extract<GearboxResult, { ok: true }> | null;
}

export interface MetricDelta {
  baseline: number;
  candidate: number;
  delta: number;
  percentChange: number | null;
}

export interface GearRatioComparison {
  ok: true;
  baseline: GearTrainSnapshot;
  candidate: GearTrainSnapshot;
  changed: boolean;
  outputTeeth: MetricDelta;
  reduction: MetricDelta;
  chronoOverallRatio: MetricDelta;
  stage2CenterDistance: MetricDelta;
  shaftSignedRpm: MetricDelta[];
  shaftMagnitudeRpm: MetricDelta[];
  idealOutputTorqueNm: MetricDelta | null;
  outputTorqueNm: MetricDelta | null;
  intermediateReverses: { baseline: boolean; candidate: boolean };
  outputDirection: { baseline: RotationDirection; candidate: RotationDirection };
  /** Deterministic, timestamp-free canonical input fingerprint. */
  fingerprint: string;
  summary: string;
}

export type GearRatioComparisonResult =
  | GearRatioComparison
  | { ok: false; field: 'baseline' | 'candidate' | 'inputRpm'; error: string };

export const OUTPUT_TEETH_ERROR =
  `Enter a whole output tooth count from ${OUTPUT_GEAR_TEETH_RANGE.min} to ${OUTPUT_GEAR_TEETH_RANGE.max}.`;

export const KINEMATIC_DISCLAIMER =
  'Kinematic display only — ideal rigid ratios and schematic geometry. Carries no tooth strength, contact, backlash, clearance, or meshing qualification.';

const numberFormatters = new Map<number, Intl.NumberFormat>();

function getFormatter(maxDecimals: number): Intl.NumberFormat {
  let fmt = numberFormatters.get(maxDecimals);
  if (!fmt) {
    fmt = new Intl.NumberFormat('en-US', { maximumFractionDigits: maxDecimals });
    numberFormatters.set(maxDecimals, fmt);
  }
  return fmt;
}

function normalizeZero(value: number): number {
  return value === 0 ? 0 : value;
}

function makeDelta(baseline: number, candidate: number): MetricDelta {
  const cleanBase = normalizeZero(baseline);
  const cleanCand = normalizeZero(candidate);
  const delta = normalizeZero(cleanCand - cleanBase);
  const percentChange = cleanBase === 0 ? null : normalizeZero((delta / Math.abs(cleanBase)) * 100);
  return { baseline: cleanBase, candidate: cleanCand, delta, percentChange };
}

/**
 * Strictly parse a user-entered output gear tooth count (G4).
 * Rejects blank strings, decimals (e.g. "20.5" or "32.0"), signs, scientific
 * notation, non-numeric text, and counts outside `OUTPUT_GEAR_TEETH_RANGE`.
 */
export function parseOutputGearTeeth(raw: string): number | null {
  const trimmed = raw.trim();
  if (!/^\d+$/.test(trimmed)) return null;
  const parsed = Number(trimmed);
  if (!Number.isSafeInteger(parsed)) return null;
  return withOutputGearTeeth(parsed) ? parsed : null;
}

export function formatNumber(value: number, maxDecimals = 2): string {
  return getFormatter(maxDecimals).format(normalizeZero(value));
}

export function formatSigned(value: number, maxDecimals = 2): string {
  const clean = normalizeZero(value);
  const formatted = getFormatter(maxDecimals).format(Math.abs(clean));
  if (clean > 0) return `+${formatted}`;
  if (clean < 0) return `-${formatted}`;
  return '0';
}

export function formatDeltaWithPercent(metric: MetricDelta, unit = '', maxDecimals = 2): string {
  const suffix = unit ? ` ${unit}` : '';
  const base = `${formatSigned(metric.delta, maxDecimals)}${suffix}`;
  if (metric.delta === 0 || metric.percentChange === null) return base;
  return `${base} (${formatSigned(metric.percentChange, 1)}%)`;
}

function shaftRoleFor(index: number, count: number): { role: ShaftRole; label: string } {
  if (index === 0) return { role: 'input', label: `Input (S${index + 1})` };
  if (index === count - 1) return { role: 'output', label: `Output (S${index + 1})` };
  return { role: 'intermediate', label: `Intermediate (S${index + 1})` };
}

/** Build a complete kinematic snapshot for a valid G4 tooth count and input speed. */
export function snapshotGearTrain(
  outputTeeth: number,
  inputRpm: number,
  load?: { inputTorqueNm: number; efficiency: number },
): GearTrainSnapshot | null {
  if (!Number.isFinite(inputRpm) || inputRpm < 0) return null;
  const model = withOutputGearTeeth(outputTeeth);
  if (!model) return null;

  const reduction = computeReduction(model);
  const rpms = shaftRPMs(model, inputRpm);
  const unitAngles = shaftAngles(model, 1);
  const positions = gearPositions(model);
  const shaftCount = unitAngles.length;

  const shafts: ShaftKinematics[] = [];
  for (let s = 0; s < shaftCount; s++) {
    const unitAngle = unitAngles[s];
    const directionSign: 1 | -1 = unitAngle < 0 ? -1 : 1;
    const magnitudeRpm = normalizeZero(Math.abs(rpms[s] ?? 0));
    const signedRpm = normalizeZero(directionSign * magnitudeRpm);
    const gearIndices = model.gears
      .map((gear, index) => (gear.shaft === s ? index : -1))
      .filter(index => index >= 0);
    const { role, label } = shaftRoleFor(s, shaftCount);
    shafts.push({
      shaft: s,
      role,
      label,
      gearLabels: gearIndices.map(index => model.gears[index].label),
      magnitudeRpm,
      direction: directionSign < 0 ? 'reverse' : 'same',
      directionSign,
      signedRpm,
      chronoRatio: normalizeZero(unitAngle),
      modelicaRatio: unitAngle === 0 ? Infinity : normalizeZero(1 / unitAngle),
      positionX: normalizeZero(gearIndices.length ? positions[gearIndices[0]].x : 0),
    });
  }

  const lastMesh = model.meshes[model.meshes.length - 1];
  const stage2DriverPos = positions[lastMesh.from];
  const stage2DrivenPos = positions[lastMesh.to];
  const outputGear = model.gears[lastMesh.to];
  const outputAngle = unitAngles[outputGear.shaft];

  let operatingPoint: Extract<GearboxResult, { ok: true }> | null = null;
  if (load) {
    const evaluated = calculateGearboxOperatingPoint(model, {
      inputRpm,
      inputTorqueNm: load.inputTorqueNm,
      efficiency: load.efficiency,
    });
    if (evaluated.ok) operatingPoint = evaluated;
  }

  return {
    outputTeeth,
    model,
    inputRpm: normalizeZero(inputRpm),
    reduction,
    chronoOverallRatio: normalizeZero(outputAngle),
    modelicaOverallRatio: outputAngle === 0 ? Infinity : normalizeZero(1 / outputAngle),
    stage2CenterDistance: normalizeZero(Math.abs(stage2DrivenPos.x - stage2DriverPos.x)),
    totalSpan: normalizeZero(Math.abs(stage2DrivenPos.x - positions[0].x)),
    module: (2 * outputGear.radius) / outputGear.teeth,
    shafts,
    operatingPoint,
  };
}

/** Compare a candidate G4 tooth count against a pinned baseline G4 tooth count. */
export function compareGearRatios(params: {
  baselineTeeth: number;
  candidateTeeth: number;
  inputRpm: number;
  inputTorqueNm?: number;
  efficiency?: number;
}): GearRatioComparisonResult {
  const { baselineTeeth, candidateTeeth, inputRpm, inputTorqueNm, efficiency } = params;
  if (!Number.isFinite(inputRpm) || inputRpm < 0) {
    return { ok: false, field: 'inputRpm', error: 'Enter a finite, nonnegative input speed in RPM.' };
  }

  const load = inputTorqueNm !== undefined && efficiency !== undefined
    ? { inputTorqueNm, efficiency }
    : undefined;

  const baseline = snapshotGearTrain(baselineTeeth, inputRpm, load);
  if (!baseline) {
    return { ok: false, field: 'baseline', error: OUTPUT_TEETH_ERROR };
  }

  const candidate = snapshotGearTrain(candidateTeeth, inputRpm, load);
  if (!candidate) {
    return { ok: false, field: 'candidate', error: OUTPUT_TEETH_ERROR };
  }

  const changed = baseline.outputTeeth !== candidate.outputTeeth;
  const outputTeeth = makeDelta(baseline.outputTeeth, candidate.outputTeeth);
  const reduction = makeDelta(baseline.reduction, candidate.reduction);
  const chronoOverallRatio = makeDelta(baseline.chronoOverallRatio, candidate.chronoOverallRatio);
  const stage2CenterDistance = makeDelta(baseline.stage2CenterDistance, candidate.stage2CenterDistance);
  const shaftSignedRpm = baseline.shafts.map((shaft, index) =>
    makeDelta(shaft.signedRpm, candidate.shafts[index].signedRpm),
  );
  const shaftMagnitudeRpm = baseline.shafts.map((shaft, index) =>
    makeDelta(shaft.magnitudeRpm, candidate.shafts[index].magnitudeRpm),
  );

  const idealOutputTorqueNm = baseline.operatingPoint && candidate.operatingPoint
    ? makeDelta(baseline.operatingPoint.idealOutputTorqueNm, candidate.operatingPoint.idealOutputTorqueNm)
    : null;
  const outputTorqueNm = baseline.operatingPoint && candidate.operatingPoint
    ? makeDelta(baseline.operatingPoint.outputTorqueNm, candidate.operatingPoint.outputTorqueNm)
    : null;

  const midBase = baseline.shafts[1];
  const midCand = candidate.shafts[1];
  const outBase = baseline.shafts[baseline.shafts.length - 1];
  const outCand = candidate.shafts[candidate.shafts.length - 1];

  const [g1, g2, g3] = baseline.model.gears;
  const loadKey = load && baseline.operatingPoint
    ? `,torque=${load.inputTorqueNm},eff=${load.efficiency}`
    : '';
  const fingerprint =
    `g1=${g1.teeth},g2=${g2.teeth},g3=${g3.teeth},g4_base=${baseline.outputTeeth},g4_cmp=${candidate.outputTeeth},m=${baseline.module},rpm=${baseline.inputRpm}${loadKey}`;

  let summary: string;
  if (!changed) {
    summary = 'Preview matches the pinned baseline (no change).';
  } else {
    const outMagDelta = shaftMagnitudeRpm[shaftMagnitudeRpm.length - 1];
    const speedPhrase = baseline.inputRpm === 0
      ? 'Output stays stationary at 0 RPM'
      : outMagDelta.delta > 0
      ? `Faster output: ${formatDeltaWithPercent(outMagDelta, 'RPM')}`
      : `Slower output: ${formatDeltaWithPercent(outMagDelta, 'RPM')}`;
    const reductionPhrase = reduction.delta < 0
      ? `lower reduction (${formatSigned(reduction.delta, 3)}:1)`
      : `higher reduction (${formatSigned(reduction.delta, 3)}:1)`;
    const torquePhrase = idealOutputTorqueNm
      ? `, ideal torque ${formatSigned(idealOutputTorqueNm.delta, 2)} N·m`
      : '';
    const midPhrase = midCand?.direction === 'reverse'
      ? ` ${midCand.label} reverses (${formatSigned(midCand.signedRpm, 2)} RPM); ${outCand.label} stays ${outCand.direction === 'same' ? 'same as input' : 'reversed'}.`
      : '';
    summary = `${speedPhrase}, ${reductionPhrase}${torquePhrase}, S2–S3 center distance ${formatSigned(stage2CenterDistance.delta, 2)} mm.${midPhrase}`;
  }

  return {
    ok: true,
    baseline,
    candidate,
    changed,
    outputTeeth,
    reduction,
    chronoOverallRatio,
    stage2CenterDistance,
    shaftSignedRpm,
    shaftMagnitudeRpm,
    idealOutputTorqueNm,
    outputTorqueNm,
    intermediateReverses: {
      baseline: midBase?.direction === 'reverse',
      candidate: midCand?.direction === 'reverse',
    },
    outputDirection: {
      baseline: outBase.direction,
      candidate: outCand.direction,
    },
    fingerprint,
    summary,
  };
}
